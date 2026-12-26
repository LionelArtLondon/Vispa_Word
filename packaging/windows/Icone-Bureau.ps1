# Applique l'icône Vispa Word au raccourci du Bureau « Vispa Word.lnk ».
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$Icon = Join-Path $Root "assets\icons\vispa_word.ico"
if (-not (Test-Path $Icon)) {
    throw "Icône introuvable : $Icon"
}

$Desktop = [Environment]::GetFolderPath("Desktop")
$ShortcutPath = Join-Path $Desktop "Vispa Word.lnk"
$Launcher = Join-Path $Root "Lancer Vispa Word.cmd"
$Shell = New-Object -ComObject WScript.Shell
$Shortcut = $Shell.CreateShortcut($ShortcutPath)

if (-not (Test-Path $ShortcutPath)) {
    if (-not (Test-Path $Launcher)) {
        throw "Raccourci introuvable et lanceur absent : $Launcher"
    }
    $Shortcut.TargetPath = $Launcher
    $Shortcut.WorkingDirectory = $Root
    $Shortcut.WindowStyle = 1
    $Shortcut.Description = "Vispa Word"
}

$Shortcut.IconLocation = "$Icon,0"
$Shortcut.Save()

Write-Host "Le raccourci du Bureau utilise maintenant l'icône Vispa Word :"
Write-Host "  $ShortcutPath"
Write-Host "  $Icon"
