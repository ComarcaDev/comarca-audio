<#
  Compila Comarca Audio y genera en .\release:
    ComarcaAudio-<versión>-Setup.exe     (instalador)
    ComarcaAudio-<versión>-Portable.zip  (versión portátil)
    SHA256SUMS.txt
  Uso (desde la raíz del proyecto):  powershell -ExecutionPolicy Bypass -File scripts\build.ps1
#>
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

# --- versión (fuente única: src\comarca_audio\__init__.py)
$Version = (Select-String -Path "src\comarca_audio\__init__.py" -Pattern '__version__ = "(.+)"').Matches[0].Groups[1].Value
Write-Host "== Comarca Audio $Version ==" -ForegroundColor Cyan

# --- entorno de compilación
$Py = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Py)) {
    python -m venv .venv
    & $Py -m pip install --upgrade pip
}
& $Py -m pip install -q -r requirements-build.txt

# --- ffmpeg a empaquetar
$Ffmpeg = $env:COMARCA_FFMPEG
if (-not $Ffmpeg) { $Ffmpeg = (Get-Command ffmpeg -ErrorAction SilentlyContinue).Source }
if (-not $Ffmpeg -or -not (Test-Path $Ffmpeg)) { throw "No encuentro ffmpeg.exe. Instálalo (winget install Gyan.FFmpeg) o define COMARCA_FFMPEG." }
$env:COMARCA_FFMPEG = $Ffmpeg
Write-Host "ffmpeg: $Ffmpeg"

# --- metadatos de versión del .exe
New-Item -ItemType Directory -Force build | Out-Null
$v = ($Version.Split('.') + @('0','0','0'))[0..3] -join ', '
@"
VSVersionInfo(
  ffi=FixedFileInfo(filevers=($v), prodvers=($v), mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[StringFileInfo([StringTable('040A04B0', [
    StringStruct('CompanyName', 'La Comarca Digital'),
    StringStruct('FileDescription', 'Comarca Audio - Video a MP3 y transcripción'),
    StringStruct('FileVersion', '$Version'),
    StringStruct('InternalName', 'Comarca Audio'),
    StringStruct('OriginalFilename', 'Comarca Audio.exe'),
    StringStruct('ProductName', 'Comarca Audio'),
    StringStruct('ProductVersion', '$Version')])]),
  VarFileInfo([VarStruct('Translation', [1034, 1200])])]
)
"@ | Set-Content -Encoding utf8 build\version_info.txt

# --- PyInstaller
& $Py -m PyInstaller --noconfirm --clean --distpath dist --workpath build\pyinstaller comarca-audio.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller falló" }

# --- versión portátil
New-Item -ItemType Directory -Force release | Out-Null
$Portable = "build\portable\Comarca Audio $Version"
Remove-Item -Recurse -Force build\portable -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $Portable | Out-Null
Copy-Item -Recurse "dist\Comarca Audio\*" $Portable
"Este archivo activa el modo portátil: los modelos y ajustes se guardan en la carpeta data\ junto al programa." |
    Set-Content -Encoding utf8 "$Portable\portable.txt"
Copy-Item docs\LEEME-PORTABLE.txt "$Portable\LÉEME.txt"
$Zip = "release\ComarcaAudio-$Version-Portable.zip"
Remove-Item $Zip -ErrorAction SilentlyContinue
Compress-Archive -Path "build\portable\Comarca Audio $Version" -DestinationPath $Zip -CompressionLevel Optimal

# --- instalador (Inno Setup 6)
$Iscc = @(
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
    "$env:LOCALAPPDATA\LaComarca\BuildTools\InnoSetup6\ISCC.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $Iscc) { throw "No encuentro Inno Setup 6 (winget install JRSoftware.InnoSetup)." }
& $Iscc /Q "/DAppVersion=$Version" installer\ComarcaAudio.iss
if ($LASTEXITCODE -ne 0) { throw "Inno Setup falló" }

# --- sumas de verificación
$files = Get-ChildItem release -File | Where-Object { $_.Name -like "ComarcaAudio-$Version-*" }
$files | ForEach-Object { "{0}  {1}" -f (Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower(), $_.Name } |
    Set-Content -Encoding ascii release\SHA256SUMS.txt

Write-Host "`nListo:" -ForegroundColor Green
Get-ChildItem release -File | Select-Object Name, @{n = 'MB'; e = { [math]::Round($_.Length / 1MB, 1) } } | Format-Table -AutoSize
