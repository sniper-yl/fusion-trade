<#
.SYNOPSIS
    DS-DE-155 · 注册 FusionTrader TDX 本地数据每日定期更新机制 Windows 计划任务
.DESCRIPTION
    注册 dsde155_main.py --once 为交易日 16:30 触发的短进程计划任务。
    交易日判定：用 data/de030/trade_calendar_hist.json（非 weekday<5，避免调休上班日误报）。
    触发方式：注册每日 16:30 触发器 + 任务脚本内自查「今日是否交易日」（非交易日则 no-op）。
    不改既有业务任务（RealtimePoll/DSDE116/DSDE118/DSDE119/DE152-Monitor 一律不动）。
.PARAMETER Unregister
    卸载本机制计划任务（不卸业务任务）。
.EXAMPLE
    .\register_dsde155_task.ps1
    .\register_dsde155_task.ps1 -Unregister
#>

param(
    [Parameter(Mandatory=$false)]
    [switch]$Unregister,

    [Parameter(Mandatory=$false)]
    [switch]$Force
)

# 常量
$TaskName = "FusionTrader-DE155-TdxDailyUpdate"
$ProjectRoot = Split-Path -Parent (Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path))
$MainScript = Join-Path $ProjectRoot "scripts\dsde155\dsde155_main.py"
$PythonExe = "C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe"
$WorkDir = $ProjectRoot
$LogDir = Join-Path $ProjectRoot "data\dsde155"
$LogDirOut = Join-Path $LogDir "schedule"

# ---- 工具函数 ----
function Write-Info { param($msg) Write-Host "[INFO] $msg" -ForegroundColor Cyan }
function Write-Warn { param($msg) Write-Host "[WARN] $msg" -ForegroundColor Yellow }
function Write-Err  { param($msg) Write-Host "[ERR]  $msg" -ForegroundColor Red }

function Test-PythonPath {
    if (-not (Test-Path $PythonExe)) {
        Write-Err "Python 解释器不存在: $PythonExe"
        exit 1
    }
}

function Test-ScriptExists {
    if (-not (Test-Path $MainScript)) {
        Write-Err "主脚本不存在: $MainScript"
        exit 1
    }
}

# ---- 卸载 ----
if ($Unregister) {
    Write-Info "卸载 $TaskName ..."
    $task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if ($task) {
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        Write-Info "已卸载 $TaskName"
    } else {
        Write-Warn "任务不存在: $TaskName"
    }
    # 不卸业务任务（RealtimePoll/DSDE116/DSDE118/DSDE119/DE152-Monitor）
    exit 0
}

# ---- 注册 ----
Test-PythonPath
Test-ScriptExists
if (-not (Test-Path $LogDir)) { New-Item -ItemType Directory -Path $LogDir | Out-Null }
if (-not (Test-Path $LogDirOut)) { New-Item -ItemType Directory -Path $LogDirOut | Out-Null }

$existing = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
if ($existing -and -not $Force) {
    Write-Warn "任务已存在: $TaskName（-Force 覆盖）"
    exit 0
}

# 动作：短进程触发 --once（非交易日脚本内 no-op）
$action = New-ScheduledTaskAction -Execute $PythonExe `
    -Argument ($MainScript + " --once") `
    -WorkingDirectory $WorkDir

# 触发器：每日 16:30（脚本内自查交易日历，非交易日 no-op）
$trigger = New-ScheduledTaskTrigger -Daily -At 16:30

# 设置：不等待、不无限重试
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 2)

if ($Force -and $existing) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
}
Register-ScheduledTask -TaskName $TaskName `
    -Action $action -Trigger $trigger -Settings $settings `
    -Description "DS-DE-155 TDX 本地数据每日定期更新入库 + 未更新检测（交易日 16:30 触发，短进程）" `
    -Force:$Force | Out-Null

# 验证
$task = Get-ScheduledTask -TaskName $TaskName
$info = Get-ScheduledTaskInfo -TaskName $TaskName
Write-Info "已注册 $TaskName"
Write-Info "  触发器: 每日 16:30（脚本内自查交易日历，非交易日 no-op）"
Write-Info "  动作: $PythonExe $MainScript --once"
Write-Info "  工作目录: $WorkDir"
Write-Info "  日志: $LogDirOut/"
Write-Info "  LastRun: $([string]$info.LastRunTime)"
Write-Info "  业务任务未动（RealtimePoll/DSDE116/DSDE118/DSDE119/DE152-Monitor 触发器不变）"
Write-Info "✅ 注册完成。计划任务是环境变更，须 PM/用户确认后实际生效。"
exit 0
