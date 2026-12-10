# Script de compilação e atualização automática do S.D.P
$ErrorActionPreference = "Stop"

$baseDir = if ($PSScriptRoot) { $PSScriptRoot } else { "C:\Users\JoeSo\OneDrive\Área de Trabalho\Instante\IA Projects\Seguindo Dinheiro Público" }

Write-Host "=== 1. Compilando executavel com PyInstaller ===" -ForegroundColor Cyan
Set-Location $baseDir
Stop-Process -Name "SDP" -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 600
$distExe = Join-Path $baseDir "dist\SDP.exe"
if (Test-Path $distExe) { Remove-Item $distExe -Force }
$workDir = Join-Path $env:TEMP "sdp_pyinstaller_build"
$distTemp = Join-Path $env:TEMP "sdp_pyinstaller_dist"
python -m PyInstaller Monitoramento_Pirapora.spec --noconfirm --clean --workpath "$workDir" --distpath "$distTemp"
if ($LASTEXITCODE -ne 0) { throw "Falha ao compilar SDP.exe com PyInstaller." }
New-Item -ItemType Directory -Path (Join-Path $baseDir "dist") -Force | Out-Null
Copy-Item (Join-Path $distTemp "SDP.exe") $distExe -Force

Write-Host "`n=== 2. Higienizando pasta dist (removendo executaveis antigos) ===" -ForegroundColor Cyan
$distDir = Join-Path $baseDir "dist"
Get-ChildItem -Path $distDir -Filter "*.exe" | Where-Object { $_.Name -ne "SDP.exe" } | ForEach-Object {
    Write-Host "Removendo executavel legado: $($_.Name)" -ForegroundColor Yellow
    Remove-Item $_.FullName -Force
}

Write-Host "`n=== 3. Atualizando atalhos (Área de Trabalho e Barra de Tarefas) ===" -ForegroundColor Cyan
& ".\create_shortcuts.ps1"

Write-Host "`n=== Concluido com sucesso! Executavel mantido: SDP.exe ===" -ForegroundColor Green
