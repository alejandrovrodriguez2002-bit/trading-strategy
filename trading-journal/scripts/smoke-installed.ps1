# Instala la aplicación y comprueba que arranca, abre la base y no deja procesos vivos.
$ErrorActionPreference = "Stop"
$installer = Get-ChildItem "$PSScriptRoot/../src-tauri/target/release/bundle/nsis/*-setup.exe" | Select-Object -First 1
Start-Process $installer.FullName -ArgumentList "/S" -Wait

$root = Join-Path $env:LOCALAPPDATA "Trading Intelligence Journal"
$app = Join-Path $root "trading-journal.exe"
$env:TIJ_SERVICE_EXE = Join-Path $root "service/tij-service.exe"
foreach ($file in $app, $env:TIJ_SERVICE_EXE) { if (-not (Test-Path $file)) { throw "Falta $file" } }

cargo test --manifest-path "$PSScriptRoot/../src-tauri/Cargo.toml" --test windows_seed -- --ignored
if ($LASTEXITCODE -ne 0) { throw "No se pudo preparar el journal de prueba" }

function Wait-Service([bool]$Running, [int]$Seconds) {
    for ($i = 0; $i -lt $Seconds * 4; $i++) {
        if ([bool](Get-Process tij-service -ErrorAction SilentlyContinue) -eq $Running) { return }
        Start-Sleep -Milliseconds 250
    }
    throw "Se esperaba servicio activo = $Running"
}

function Start-App {
    $process = Start-Process $app -PassThru
    Wait-Service $true 40
    Start-Sleep 8
    if ($process.HasExited) { throw "La aplicación se cerró sola" }
    $process.Refresh()
    return $process
}

$process = Start-App
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$bounds = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$bitmap = New-Object System.Drawing.Bitmap $bounds.Width, $bounds.Height
[System.Drawing.Graphics]::FromImage($bitmap).CopyFromScreen($bounds.Location, [System.Drawing.Point]::Empty, $bounds.Size)
$bitmap.Save("$PSScriptRoot/../installed-app.png")

if (-not $process.CloseMainWindow()) { throw "La ventana no aceptó el cierre" }
if (-not $process.WaitForExit(15000)) { throw "La aplicación no se cerró" }
Wait-Service $false 5
Write-Host "Cierre normal: sin procesos vivos"

$process = Start-App
Stop-Process -Id $process.Id -Force
Wait-Service $false 10
Write-Host "Cierre forzado: sin procesos vivos"
