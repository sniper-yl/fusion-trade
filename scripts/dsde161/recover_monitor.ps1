# DS-DE-161 R-2 恢复演练监控（修正进程名=python.exe；pythoncore.exe 过滤是此前误判根因）
# 用法: powershell -NoProfile -ExecutionPolicy Bypass -File recover_monitor.ps1 <kill_epoch_seconds> <out_json>
param(
    [Parameter(Mandatory=$true)][double]$KillEpoch,
    [Parameter(Mandatory=$true)][string]$OutJson
)
$timeline = @()
$killDt = [DateTimeOffset]::FromUnixTimeSeconds([int64]$KillEpoch).LocalDateTime
Write-Output ("kill 时刻(传入): " + $killDt.ToString('o'))
for ($k=0; $k -lt 20; $k++) {
    $now = Get-Date
    # 关键修正：Name 用 python.exe（真实进程名），命令行匹配 rt_realtime_poll.py
    $procs = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
               Where-Object { $_.Name -match '^python(core)?\.exe$' -and $_.CommandLine -match 'rt_realtime_poll\.py' })
    $elapsed = [math]::Round(($now - $killDt).TotalSeconds, 1)
    $line = [pscustomobject]@{
        t = $now.ToString('o')
        elapsed_s = $elapsed
        recovered = ($procs.Count -gt 0)
        pids = @($procs | ForEach-Object { $_.ProcessId })
        task_state = (Get-ScheduledTask -TaskName 'FusionTrader-RealtimePoll' -ErrorAction SilentlyContinue).State.ToString()
        task_last_run = (Get-ScheduledTaskInfo -TaskName 'FusionTrader-RealtimePoll' -ErrorAction SilentlyContinue).LastRunTime.ToString('o')
    }
    $timeline += $line
    Write-Output ("[" + $now.ToString('HH:mm:ss') + "] +$elapsed`s | procs=" + $procs.Count +
                  " pids=" + ($line.pids -join ',') + " task=" + $line.task_state)
    if ($procs.Count -gt 0) {
        Write-Output ("RECOVERED at " + $now.ToString('o') + " elapsed=" + $elapsed + "s")
        break
    }
    Start-Sleep -Seconds 15
}
$timeline | ConvertTo-Json -Depth 5 | Set-Content -Path $OutJson -Encoding UTF8
Write-Output ("时间线写入: " + $OutJson + " 记录数=" + $timeline.Count)
