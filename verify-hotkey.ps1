# Verify the hotkey resident helper: process alive / Run key written / window enumerable + hidden.
# No keystrokes are injected (that would disturb the user). -Toggle instead posts WM_HOTKEY to the
# helper's own message window, which exercises the same toggle path as the real hotkey.
# Usage: powershell -ExecutionPolicy Bypass -File verify-hotkey.ps1 [-Stop] [-Toggle]
# ASCII only: Windows PowerShell 5.1 reads .ps1 as ANSI, non-ASCII strings can break parsing.
param([switch]$Stop, [switch]$Toggle)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

Add-Type -TypeDefinition @"
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;
public class WinEnum {
    public delegate bool EnumProc(IntPtr hWnd, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr p);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowTextW(IntPtr h, StringBuilder s, int n);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetClassNameW(IntPtr h, StringBuilder s, int n);
    [DllImport("user32.dll")] public static extern bool PostMessageW(IntPtr h, uint m, IntPtr w, IntPtr l);
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
    public static string Rect(IntPtr h) {
        RECT r; if (!GetWindowRect(h, out r)) return "?";
        return string.Format("{0}x{1}", r.R - r.L, r.B - r.T);
    }
    public static bool IsForeground(IntPtr h) { return GetForegroundWindow() == h; }
    public static IntPtr FindClass(uint target, string cls) {
        IntPtr found = IntPtr.Zero;
        EnumWindows(delegate(IntPtr h, IntPtr l) {
            uint pid; GetWindowThreadProcessId(h, out pid);
            if (pid == target) {
                var c = new StringBuilder(256); GetClassNameW(h, c, 256);
                if (c.ToString() == cls) { found = h; return false; }
            }
            return true;
        }, IntPtr.Zero);
        return found;
    }
    public static List<string> ForPid(uint target) {
        var rows = new List<string>();
        EnumWindows(delegate(IntPtr h, IntPtr l) {
            uint pid; GetWindowThreadProcessId(h, out pid);
            if (pid == target) {
                var t = new StringBuilder(256); GetWindowTextW(h, t, 256);
                var c = new StringBuilder(256); GetClassNameW(h, c, 256);
                rows.Add(string.Format("hwnd=0x{0:X} visible={1,-5} class={2} title={3}",
                    h.ToInt64(), IsWindowVisible(h), c, t));
            }
            return true;
        }, IntPtr.Zero);
        return rows;
    }
}
"@

function Get-HotkeyProcs {
    Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" |
        Where-Object { $_.CommandLine -like '*workshop*' -or $_.CommandLine -like '*hotkey-launcher*' }
}

$running = Get-HotkeyProcs
if ($Stop) {
    if ($running) {
        $running | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
        "stopped: $($running.ProcessId -join ',')"
    } else { "no hotkey process running" }
    exit 0
}

if (-not $running) {
    $p = Start-Process -FilePath 'pythonw' -ArgumentList '-m','workshop','hotkey' -WorkingDirectory $root -PassThru
    Start-Sleep -Seconds 4
    $running = Get-HotkeyProcs
}

if (-not $running) { "FAIL: no 'pythonw -m workshop hotkey' process"; exit 1 }

foreach ($proc in $running) {
    "process: pid=$($proc.ProcessId) exe=$(Split-Path -Leaf $proc.ExecutablePath)"
    "cmdline: $($proc.CommandLine)"
}

$run = (Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run' -Name WorkshopHotkey -ErrorAction SilentlyContinue).WorkshopHotkey
"run_key: " + ($(if ($run) { $run } else { '(missing)' }))

$hidden = 0; $visible = 0
foreach ($proc in $running) {
    "[windows of pid $($proc.ProcessId)]"
    foreach ($row in [WinEnum]::ForPid([uint32]$proc.ProcessId)) {
        "  $row"
        if ($row -match 'visible=True') { $visible++ } else { $hidden++ }
    }
}
"windows_hidden=$hidden windows_visible=$visible"

$logPath = Join-Path $env:LOCALAPPDATA 'WorkshopZh\hotkey.log'
if (Test-Path $logPath) {
    "--- hotkey.log (tail) ---"
    Get-Content $logPath -Tail 8 -Encoding UTF8
}

if ($Toggle) {
    $proc = $running | Select-Object -First 1
    $sink = [WinEnum]::FindClass([uint32]$proc.ProcessId, 'WorkshopZhHotkeySink')
    $tk = [WinEnum]::FindClass([uint32]$proc.ProcessId, 'TkTopLevel')
    if ($sink -eq [IntPtr]::Zero -or $tk -eq [IntPtr]::Zero) { "FAIL: sink or Tk window not found"; exit 1 }
    "toggle: PostMessage WM_HOTKEY -> 0x$($sink.ToString('X'))"
    [void][WinEnum]::PostMessageW($sink, 0x0312, [IntPtr]0x5753, [IntPtr]0)
    Start-Sleep -Milliseconds 900
    "after 1st: visible=$([WinEnum]::IsWindowVisible($tk)) size=$([WinEnum]::Rect($tk)) foreground=$([WinEnum]::IsForeground($tk))"
    [void][WinEnum]::PostMessageW($sink, 0x0312, [IntPtr]0x5753, [IntPtr]0)
    Start-Sleep -Milliseconds 900
    "after 2nd: visible=$([WinEnum]::IsWindowVisible($tk))"
    "expect: after 1st visible + about 520x360 + foreground; after 2nd not visible"
}
