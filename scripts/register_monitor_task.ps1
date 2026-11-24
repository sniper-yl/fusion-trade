<#
.SYNOPSIS
    DS-DE-152 · 注册 FusionTrader 监控任务 Windows 计划任务
.DESCRIPTION
    注册监控脚本为 Windows 计划任务，支持单次执行与守护模式。
    不常驻进程；由 Windows 任务计划程序定时触发。
    不改业务代码、不写库、不装包。
.PARAMETER Mode
    运行模式：once（单次检查）或 daemon（守护模式，按间隔轮询）
.PARAMETER Interval
    daemon 模式下的检查间隔（秒），默认 60
.EXAMPLE
    .\register_monitor_task.ps1
    .\register_monitor_task.ps1 -Mode daemon -Interval 120
    .\register_monitor_task.ps1 -Unregister
#>

param(
    [Parameter(Mandatory=$false)]
    [ValidateSet("once", "daemon")]
    [string]$Mode = "once",

    [Parameter(Mandatory=$false)]
    [int]$Interval = 60,

    [Parameter(Mandatory=$false)]
    [switch]$Unregister,

    [Parameter(Mandatory=$false)]
    [switch]$Force
)

# 常量
$TaskName = "FusionTrader-DE152-Monitor"
$ProjectRoot = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$MonitorScript = Join-Path $ProjectRoot "scripts\monitor_tasks.py"
$PythonExe = "C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe"
$WorkDir = $ProjectRoot

# ---- 工具函数 ----
function Write-Info { param($msg) Write-Host "[INFO] $msg" -ForegroundColor Cyan }
function Write-Warn { param($msg) Write-Host "[WARN] $msg" -ForegroundColor Yellow }
function Write-Err  { param($msg) Write-Host "[ERR]  $msg" -ForegroundColor Red }

function Test-PythonPath {
    if (-not (Test-Path $PythonExe)) {
        Write-Err "Python 解释器不存在: $PythonExe"
        Write-Err "请安装 Python 3.14 或修正路径"
        exit 1
    }
    $ver = & $PythonExe --version 2>&1
    Write-Info "Python: $ver"
}

function Test-MonitorScript {
    if (-not (Test-Path $MonitorScript)) {
        Write-Err "监控脚本不存在: $MonitorScript"
        exit 1
    }
    Write-Info "监控脚本: $MonitorScript"
}

function Get-TaskCommand {
    # 构造命令行参数
    if ($Mode -eq "once") {
        $args = "--once"
    } else {
        $args = "--daemon --interval $Interval"
    }
    return "`"$PythonExe`" `"$MonitorScript`" $args"
}

function Unregister-MonitorTask {
    Write-Info "注销计划任务: $TaskName"
    $task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if ($task) {
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        Write-Info "已注销"
    } else {
        Write-Warn "任务不存在，无需注销"
    }
}

function Register-OnceTask {
    <#
    单次执行模式：注册为"启动时触发"的任务（系统启动后跑一次）
    适用场景：开机后自动检查一次
    #>
    $command = Get-TaskCommand
    $action = New-ScheduledTaskAction -Execute "powershell.exe" `
        -Argument "-NoProfile -NonInteractive -WindowStyle Hidden -Command $command" `
        -WorkingDirectory $WorkDir

    $trigger = New-ScheduledTaskTrigger -AtStartup
    $settings = New-ScheduledTaskSettingsSet `
        -AllowStartIfOnBatteries `
        -DontStopIfGoingOnBatteries `
        -StartWhenAvailable `
        -ExecutionTimeLimit (New-TimeSpan -Hours 1) `
        -RestartCount 3 `
        -RestartInterval (New-TimeSpan -Minutes 5)

    $principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType S4U -RunLevel Highest

    Register-ScheduledTask `
        -TaskName $TaskName `
        -Action $action `
        -Trigger $trigger `
        -Settings $settings `
        -Principal $principal `
        -Description "DS-DE-152 监控任务（单次执行）" `
        -Force:$Force

    Write-Info "单次执行任务已注册"
}

function Register-DaemonTask {
    <#
    守护模式：注册为定时触发（每 N 分钟执行一次，短进程模式）
    Windows 任务计划程序会终止前一个实例再启动新实例
    不常驻进程，符合红线约束
    #>
    $command = Get-TaskCommand
    
    # 使用 --once 模式（每次触发跑一轮）
    $command = "`"$PythonExe`" `"$MonitorScript`" --once"
    
    $action = New-ScheduledTaskAction -Execute "powershell.exe" `
        -Argument "-NoProfile -NonInteractive -WindowStyle Hidden -Command $command" `
        -WorkingDirectory $WorkDir

    # 每 5 分钟触发一次
    $trigger = New-ScheduledTaskTrigger -Once -At (Get-Date) `
        -RepetitionInterval (New-TimeSpan -Minutes $Interval) `
        -RepetitionDuration (New-TimeSpan -Days 365)

    $settings = New-ScheduledTaskSettingsSet `
        -AllowStartIfOnBatteries `
        -DontStopIfGoingOnBatteries `
        -StartWhenAvailable `
        -ExecutionTimeLimit (New-TimeSpan -Minutes 10) `
        -MultipleInstances IgnoreNew `
        -RestartCount 3 `
        -RestartInterval (New-TimeSpan -Minutes 1)

    $principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType S4U -RunLevel Highest

    Register-ScheduledTask `
        -TaskName $TaskName `
        -Action $action `
        -Trigger $trigger `
        -Settings $settings `
        -Principal $principal `
        -Description "DS-DE-152 监控任务（守护模式，每 $Interval 分钟轮询）" `
        -Force:$Force

    Write-Info "守护模式任务已注册（每 $Interval 分钟轮询）"
}

function Get-MonitorTaskStatus {
    Write-Info "查询任务状态..."
    $task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if ($task) {
        $info = $task | Get-ScheduledTaskInfo
        Write-Host "任务名称: $TaskName"
        Write-Host "状态: $($task.State)"
        Write-Host "最后运行: $($info.LastRunTime)"
        Write-Host "最后结果: $($info.LastTaskResult)"
        Write-Host "下次运行: $($info.NextRunTime)"
        Write-Host "操作: $($task.Actions[0].Execute) $($task.Actions[0].Argument)"
    } else {
        Write-Warn "任务不存在"
    }
}

# ---- 主流程 ----
Write-Host "=== DS-DE-152 监控任务注册器 ===" -ForegroundColor Green

# 检查管理员权限
$isAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Write-Warn "当前非管理员权限，部分操作可能失败"
}

Test-PythonPath
Test-MonitorScript

if ($Unregister) {
    Unregister-MonitorTask
    exit 0
}

switch ($Mode) {
    "once" {
        Register-OnceTask
    }
    "daemon" {
        Register-DaemonTask
    }
    default {
        Write-Err "未知模式: $Mode"
        exit 1
    }
}

Get-MonitorTaskStatus
Write-Host ""
Write-Info "完成。可使用以下命令管理："
Write-Host "  查看状态: Get-ScheduledTask -TaskName '$TaskName'"
Write-Host "  手动触发: Start-ScheduledTask -TaskName '$TaskName'"
Write-Host "  注销:     .\$($MyInvocation.MyCommand.Name) -Unregister"