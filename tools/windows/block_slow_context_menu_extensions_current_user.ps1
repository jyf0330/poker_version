$ErrorActionPreference = 'Stop'

$blockedPath = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Shell Extensions\Blocked'
New-Item -Path $blockedPath -Force | Out-Null

$items = @(
    @{ Clsid = '{7BCE96FA-77AF-4288-9E16-2388A50EC807}'; Name = 'Sogou Input shell extension' },
    @{ Clsid = '{3D1975AF-48C6-4f8e-A182-BE0E08FA86A9}'; Name = 'NVIDIA desktop context menu' },
    @{ Clsid = '{AF1D7D2F-6AE8-4BAA-ABFA-738201F4871C}'; Name = 'WPS Open With shell extension' },
    @{ Clsid = '{AA147FFB-0B1F-4BB1-9B1E-8D062B35C146}'; Name = 'WPS Qing context menu' },
    @{ Clsid = '{99D4E39A-EA7F-453E-9488-58C56BBF7B98}'; Name = 'Quark AI context menu' },
    @{ Clsid = '{6D85624F-305A-491d-8848-C1927AA0D790}'; Name = 'Baidu Netdisk shell extension' },
    @{ Clsid = '{2A535B11-6CFC-4E85-A75F-0E397B1584CF}'; Name = 'MailMaster shell extension' },
    @{ Clsid = '{FA60785B-B582-410F-B6B1-B8BDA43D8E56}'; Name = '2345 PicExt shell extension' }
)

$restorePath = Join-Path $PSScriptRoot 'unblock_context_menu_extensions_current_user.ps1'
$restoreLines = @(
    '$blockedPath = ''HKCU:\Software\Microsoft\Windows\CurrentVersion\Shell Extensions\Blocked'''
)

foreach ($item in $items) {
    New-ItemProperty -Path $blockedPath -Name $item.Clsid -Value '' -PropertyType String -Force | Out-Null
    $restoreLines += "Remove-ItemProperty -Path `'$blockedPath`' -Name `'$($item.Clsid)`' -ErrorAction SilentlyContinue"
}

$restoreLines += @(
    'Get-Process explorer -ErrorAction SilentlyContinue | Stop-Process -Force',
    'Start-Process explorer.exe'
)

Set-Content -LiteralPath $restorePath -Value ($restoreLines -join [Environment]::NewLine) -Encoding utf8

Get-Process explorer -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Process explorer.exe

[pscustomobject]@{
    BlockedCount = $items.Count
    BlockedPath = $blockedPath
    RestoreScript = $restorePath
} | Format-List

'Blocked extensions:'
$items | Format-Table -AutoSize
