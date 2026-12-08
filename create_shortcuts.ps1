$baseDir = if ($PSScriptRoot) { $PSScriptRoot } else { "C:\Users\JoeSo\OneDrive\Área de Trabalho\Instante\IA Projects\Seguindo Dinheiro Público" }
$targetExe = Join-Path (Join-Path $baseDir "dist") "SDP.exe"
$workingDir = Join-Path $baseDir "dist"
$iconLocation = Join-Path $baseDir "app_icon.ico"
$shortcutName = "S.D.P.lnk"

# 1. Desktop (Área de Trabalho)
$desktopPath = [Environment]::GetFolderPath("Desktop")
if (-not (Test-Path $desktopPath)) {
    $desktopPath = "C:\Users\JoeSo\OneDrive\Área de Trabalho"
}

# 2. Taskbar Pinned (Barra de Tarefas)
$taskbarPath = "$env:APPDATA\Microsoft\Internet Explorer\Quick Launch\User Pinned\TaskBar"
if (-not (Test-Path $taskbarPath)) {
    New-Item -ItemType Directory -Path $taskbarPath -Force | Out-Null
}

# 3. Start Menu (Menu Iniciar)
$startMenuPath = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs"

$wshShell = New-Object -ComObject WScript.Shell

$locations = @($desktopPath, $taskbarPath, $startMenuPath)

foreach ($loc in $locations) {
    if (Test-Path $loc) {
        $shortcutFile = Join-Path $loc $shortcutName
        $shortcut = $wshShell.CreateShortcut($shortcutFile)
        $shortcut.TargetPath = $targetExe
        $shortcut.WorkingDirectory = $workingDir
        if (Test-Path $iconLocation) {
            $shortcut.IconLocation = "$iconLocation,0"
        } else {
            $shortcut.IconLocation = "$targetExe,0"
        }
        $shortcut.Description = "S.D.P — Seguindo Dinheiro Público"
        $shortcut.Save()
        Write-Output "Criado: $shortcutFile"
    }
}
try { & ie4uinit.exe -ClearIconCache 2>$null } catch {}
try { & ie4uinit.exe -show 2>$null } catch {}
