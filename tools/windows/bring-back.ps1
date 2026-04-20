param(
    [string]$ProcessName = "",
    [switch]$Maximize
)

Add-Type -AssemblyName System.Windows.Forms
Add-Type @'
using System;
using System.Text;
using System.Runtime.InteropServices;

public struct RECT { public int Left; public int Top; public int Right; public int Bottom; }

public static class Win32 {
    public delegate bool EnumWindowsProc(IntPtr hWnd, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumWindowsProc cb, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern int GetWindowTextLength(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern int GetWindowText(IntPtr hWnd, StringBuilder text, int maxCount);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hWnd, out RECT rect);
    [DllImport("user32.dll")] public static extern bool MoveWindow(IntPtr hWnd, int X, int Y, int W, int H, bool repaint);
    [DllImport("user32.dll")] public static extern bool ShowWindowAsync(IntPtr hWnd, int cmd);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint pid);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
}
'@

$SW_RESTORE = 9
$SW_MAXIMIZE = 3

# Force internal display first to avoid virtual display interference.
try {
    Start-Process "$env:WINDIR\System32\DisplaySwitch.exe" "/internal" -WindowStyle Hidden -ErrorAction Stop | Out-Null
    Start-Sleep -Milliseconds 800
} catch {}

$allScreens = [System.Windows.Forms.Screen]::AllScreens
$primary = [System.Windows.Forms.Screen]::PrimaryScreen.WorkingArea

$targetW = [Math]::Min(1280, $primary.Width)
$targetH = [Math]::Min(900, $primary.Height)
$targetX = $primary.X + [Math]::Max(0, [int](($primary.Width - $targetW) / 2))
$targetY = $primary.Y + [Math]::Max(0, [int](($primary.Height - $targetH) / 2))

$procNorm = $ProcessName.Trim()
if ($procNorm.ToLower().EndsWith(".exe")) {
    $procNorm = [IO.Path]::GetFileNameWithoutExtension($procNorm)
}

$matched = 0
$fixed = 0
$last = [IntPtr]::Zero

$cb = [Win32+EnumWindowsProc]{
    param([IntPtr]$hWnd, [IntPtr]$lParam)

    if (-not [Win32]::IsWindowVisible($hWnd)) { return $true }

    $len = [Win32]::GetWindowTextLength($hWnd)
    if ($len -lt 1) { return $true }

    $procId = 0
    [void][Win32]::GetWindowThreadProcessId($hWnd, [ref]$procId)
    try { $pname = (Get-Process -Id $procId -ErrorAction Stop).ProcessName } catch { return $true }

    if ($script:procNorm -and ($pname -ine $script:procNorm)) { return $true }

    $script:matched++

    $r = [RECT]::new()
    [void][Win32]::GetWindowRect($hWnd, [ref]$r)
    $wr = New-Object System.Drawing.Rectangle($r.Left, $r.Top, [Math]::Max(1, $r.Right - $r.Left), [Math]::Max(1, $r.Bottom - $r.Top))

    $onAnyScreen = $false
    foreach ($s in $script:allScreens) {
        if ($wr.IntersectsWith($s.WorkingArea)) { $onAnyScreen = $true; break }
    }

    if (-not $onAnyScreen -or $wr.Width -lt 120 -or $wr.Height -lt 120) {
        [void][Win32]::ShowWindowAsync($hWnd, $script:SW_RESTORE)
        [void][Win32]::MoveWindow($hWnd, $script:targetX, $script:targetY, $script:targetW, $script:targetH, $true)
        if ($script:Maximize) { [void][Win32]::ShowWindowAsync($hWnd, $script:SW_MAXIMIZE) }
        $script:fixed++
    } else {
        [void][Win32]::ShowWindowAsync($hWnd, $script:SW_RESTORE)
        if ($script:Maximize) { [void][Win32]::ShowWindowAsync($hWnd, $script:SW_MAXIMIZE) }
    }

    $script:last = $hWnd
    return $true
}

[void][Win32]::EnumWindows($cb, [IntPtr]::Zero)
if ($last -ne [IntPtr]::Zero) { [void][Win32]::SetForegroundWindow($last) }

Write-Host "Matched windows: $matched ; moved: $fixed"
