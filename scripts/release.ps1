<#
  Publica la versión actual en GitHub: etiqueta vX.Y.Z + release con el instalador,
  el ZIP portátil y SHA256SUMS.txt. Ejecuta antes scripts\build.ps1.
  Uso:  powershell -ExecutionPolicy Bypass -File scripts\release.ps1
#>
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$Version = (Select-String -Path "src\comarca_audio\__init__.py" -Pattern '__version__ = "(.+)"').Matches[0].Groups[1].Value
$Tag = "v$Version"
$Assets = @(
    "release\ComarcaAudio-$Version-Setup.exe",
    "release\ComarcaAudio-$Version-Portable.zip",
    "release\SHA256SUMS.txt"
)
foreach ($a in $Assets) { if (-not (Test-Path $a)) { throw "Falta $a. Ejecuta primero scripts\build.ps1." } }
if (git status --porcelain) { throw "Hay cambios sin confirmar. Haz commit antes de publicar." }

# Notas: la sección de esta versión en CHANGELOG.md
$log = Get-Content -Raw -Encoding utf8 CHANGELOG.md
$m = [regex]::Match($log, "(?s)## \[$([regex]::Escape($Version))\][^\n]*\n(.*?)(?=\n## \[|\z)")
$notes = "release\notes-$Version.md"
@"
## Comarca Audio $Version

$($m.Groups[1].Value.Trim())

### Descargas
- **ComarcaAudio-$Version-Setup.exe**: instalador (recomendado).
- **ComarcaAudio-$Version-Portable.zip**: versión portátil, sin instalar.

La primera vez la app descarga el modelo de transcripción y las librerías de la GPU (unos 3 GB). Si Windows muestra «Windows protegió su PC», pulsa *Más información → Ejecutar de todas formas*.
"@ | Set-Content -Encoding utf8 $notes

git push origin HEAD
if (-not (git tag -l $Tag)) { git tag -a $Tag -m "Comarca Audio $Version" }
git push origin $Tag
gh release create $Tag @Assets --title "Comarca Audio $Version" --notes-file $notes --latest
Write-Host "Release $Tag publicada." -ForegroundColor Green
