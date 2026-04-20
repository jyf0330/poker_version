$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$backupRoot = Join-Path $projectRoot 'backups\context_menu'
New-Item -ItemType Directory -Path $backupRoot -Force | Out-Null

$candidates = @(
    'Registry::HKEY_CLASSES_ROOT\*\shellex\ContextMenuHandlers\sgshellext',
    'Registry::HKEY_CLASSES_ROOT\*\shellex\ContextMenuHandlers\115ContextMenuExt',
    'Registry::HKEY_CLASSES_ROOT\*\shellex\ContextMenuHandlers\cloudmusic',
    'Registry::HKEY_CLASSES_ROOT\*\shellex\ContextMenuHandlers\MailMaster',
    'Registry::HKEY_CLASSES_ROOT\*\shellex\ContextMenuHandlers\MyUploadTo115ContextMenuExt',
    'Registry::HKEY_CLASSES_ROOT\*\shellex\ContextMenuHandlers\Open With kwpsshellext',
    'Registry::HKEY_CLASSES_ROOT\*\shellex\ContextMenuHandlers\Open With qingshellext',
    'Registry::HKEY_CLASSES_ROOT\*\shellex\ContextMenuHandlers\PicExt',
    'Registry::HKEY_CLASSES_ROOT\*\shellex\ContextMenuHandlers\QingNseContextMenu',
    'Registry::HKEY_CLASSES_ROOT\*\shellex\ContextMenuHandlers\SourceGearDiffMergeShellExtension32',
    'Registry::HKEY_CLASSES_ROOT\*\shellex\ContextMenuHandlers\SourceGearDiffMergeShellExtension64',
    'Registry::HKEY_CLASSES_ROOT\*\shellex\ContextMenuHandlers\TortoiseGit',
    'Registry::HKEY_CLASSES_ROOT\Directory\shellex\ContextMenuHandlers\sgshellext',
    'Registry::HKEY_CLASSES_ROOT\Directory\shellex\ContextMenuHandlers\115ContextMenuExt',
    'Registry::HKEY_CLASSES_ROOT\Directory\shellex\ContextMenuHandlers\HRShredShell',
    'Registry::HKEY_CLASSES_ROOT\Directory\shellex\ContextMenuHandlers\MyUploadTo115ContextMenuExt',
    'Registry::HKEY_CLASSES_ROOT\Directory\shellex\ContextMenuHandlers\Open With kwpsshellext',
    'Registry::HKEY_CLASSES_ROOT\Directory\shellex\ContextMenuHandlers\Open With qingshellext',
    'Registry::HKEY_CLASSES_ROOT\Directory\shellex\ContextMenuHandlers\PicExt',
    'Registry::HKEY_CLASSES_ROOT\Directory\shellex\ContextMenuHandlers\QingNseContextMenu',
    'Registry::HKEY_CLASSES_ROOT\Directory\shellex\ContextMenuHandlers\qkdesktopshellext',
    'Registry::HKEY_CLASSES_ROOT\Directory\shellex\ContextMenuHandlers\SourceGearDiffMergeShellExtension32',
    'Registry::HKEY_CLASSES_ROOT\Directory\shellex\ContextMenuHandlers\SourceGearDiffMergeShellExtension64',
    'Registry::HKEY_CLASSES_ROOT\Directory\shellex\ContextMenuHandlers\TortoiseGit',
    'Registry::HKEY_CLASSES_ROOT\Folder\shellex\ContextMenuHandlers\115ContextMenuExt',
    'Registry::HKEY_CLASSES_ROOT\Folder\shellex\ContextMenuHandlers\MyUploadTo115ContextMenuExt',
    'Registry::HKEY_CLASSES_ROOT\Folder\shellex\ContextMenuHandlers\PicExt',
    'Registry::HKEY_CLASSES_ROOT\Folder\shellex\ContextMenuHandlers\QQShellExt',
    'Registry::HKEY_CLASSES_ROOT\Folder\shellex\ContextMenuHandlers\TortoiseGit'
)

$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$backupDir = Join-Path $backupRoot "context_menu_backup_$stamp"
New-Item -ItemType Directory -Path $backupDir -Force | Out-Null

$removed = @()
$skipped = @()

foreach ($path in $candidates) {
    if (-not (Test-Path -LiteralPath $path)) {
        continue
    }

    $key = Get-Item -LiteralPath $path
    $value = $key.GetValue('')
    $clsidPath = if ($value) { "Registry::HKEY_CLASSES_ROOT\CLSID\$value" } else { $null }
    $hasClsid = [bool]($clsidPath -and (Test-Path -LiteralPath $clsidPath))

    if ($hasClsid) {
        $skipped += [pscustomobject]@{
            Path = $path
            Value = $value
            Status = 'kept_existing_clsid'
        }
        continue
    }

    $nativePath = $path -replace '^Registry::', ''
    $safeName = (($nativePath -replace '[\\/:*?"<>| ]', '_') + '.reg')
    $backupFile = Join-Path $backupDir $safeName
    & reg.exe export "$nativePath" "$backupFile" /y | Out-Null
    & reg.exe delete "$nativePath" /f | Out-Null

    $removed += [pscustomobject]@{
        Path = $path
        Value = $value
        Backup = $backupFile
        Status = if ($value) { 'removed_missing_clsid' } else { 'removed_empty_default' }
    }
}

Get-Process explorer -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Process explorer.exe

[pscustomobject]@{
    BackupDir = $backupDir
    RemovedCount = $removed.Count
    SkippedCount = $skipped.Count
} | Format-List

if ($removed.Count -gt 0) {
    'Removed:'
    $removed | Sort-Object Path | Format-Table -AutoSize
}

if ($skipped.Count -gt 0) {
    'Kept:'
    $skipped | Sort-Object Path | Format-Table -AutoSize
}
