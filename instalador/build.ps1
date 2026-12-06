<#
Gera em dist\:
  MasterChef-Auto-Downloader-<versão>-instalador.exe  (precisa do Inno Setup 6)
  MasterChef-Auto-Downloader-<versão>-portatil.zip

O executável já leva o ffmpeg/ffprobe (build da gyan.dev) e o Deno, baixados aqui e conferidos
pelo SHA-256. Quem instala não precisa de Python, ffmpeg nem Node.js.

O ffmpeg fica fixo na 7.1: as versões mais novas exigem drivers NVIDIA recentes para acelerar
com a placa de vídeo (a 9.x pede o driver 610 ou mais novo; a 7.1, o 551).

Uso, na pasta do projeto:
  powershell -ExecutionPolicy Bypass -File instalador\build.ps1
#>
param(
    [string]$Python = "",
    [switch]$SemInstalador
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"  # a barra de progresso deixa o download muito lento
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
if (-not $Python) {
    $Python = if (Test-Path ".venv\Scripts\python.exe") { ".venv\Scripts\python.exe" } else { "python" }
}

function Invoke-Native {
    param([string]$Exe, [string[]]$Arguments)
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Falhou ($LASTEXITCODE): $Exe $Arguments" }
}

function Get-Text([string]$Url) {
    $c = (Invoke-WebRequest $Url -UseBasicParsing).Content
    if ($c -is [byte[]]) { $c = [Text.Encoding]::ASCII.GetString($c) }
    return $c
}

# $Sha256: o hash esperado, ou o endereço de um arquivo que o contém
function Get-Verified([string]$Url, [string]$Sha256, [string]$Out) {
    if ($Sha256 -match "^https?://") { $Sha256 = Get-Text $Sha256 }
    $expected = [regex]::Match($Sha256, "[0-9a-fA-F]{64}").Value
    if (-not $expected) { throw "SHA-256 não encontrado para $Url" }
    if ((Test-Path $Out) -and (Get-FileHash $Out -Algorithm SHA256).Hash -eq $expected.ToUpper()) { return }
    Write-Host "Baixando $Url"
    Remove-Item ($Out -replace "\.zip$", "") -Recurse -Force -ErrorAction SilentlyContinue
    Invoke-WebRequest $Url -OutFile "$Out.tmp" -UseBasicParsing
    $actual = (Get-FileHash "$Out.tmp" -Algorithm SHA256).Hash
    if ($actual -ne $expected.ToUpper()) {
        Remove-Item "$Out.tmp"
        throw "SHA-256 não confere para $Url"
    }
    Move-Item "$Out.tmp" $Out
}

Write-Host "== Dependências Python"
Invoke-Native $Python @("-m", "pip", "install", "--disable-pip-version-check", "-q", "-r", "requirements.txt", "pyinstaller")

Write-Host "== Ícone e versão"
$Version = (& $Python "instalador\gerar_recursos.py").Trim()
if ($LASTEXITCODE -ne 0) { throw "Falhou ao gerar ícone e versão" }
Write-Host "Versão $Version"

Write-Host "== ffmpeg e Deno"
$Vendor = "build\vendor"
New-Item -ItemType Directory -Force $Vendor | Out-Null
$FfVersion = "7.1.1"
$FfZip = "$Vendor\ffmpeg-$FfVersion-essentials_build.zip"
Get-Verified "https://github.com/GyanD/codexffmpeg/releases/download/$FfVersion/ffmpeg-$FfVersion-essentials_build.zip" `
             "04861d3339c5ebe38b56c19a15cf2c0cc97f5de4fa8910e4d47e5e6404e4a2d4" $FfZip
$DenoZip = "$Vendor\deno-x86_64-pc-windows-msvc.zip"
Get-Verified "https://github.com/denoland/deno/releases/latest/download/deno-x86_64-pc-windows-msvc.zip" `
             "https://github.com/denoland/deno/releases/latest/download/deno-x86_64-pc-windows-msvc.zip.sha256sum" $DenoZip
foreach ($z in @($FfZip, $DenoZip)) {
    $dir = $z -replace "\.zip$", ""
    if (-not (Test-Path $dir)) { Expand-Archive $z -DestinationPath $dir }
}

Write-Host "== PyInstaller"
Invoke-Native $Python @("-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "WARN",
                        "--distpath", "dist", "--workpath", "build\pyinstaller", "instalador\masterchef.spec")

$App = "dist\MasterChef"
$Bin = "$App\bin"
New-Item -ItemType Directory -Force $Bin | Out-Null
$FfDir = $FfZip -replace "\.zip$", ""
foreach ($name in @("ffmpeg.exe", "ffprobe.exe")) {
    Copy-Item (Get-ChildItem $FfDir -Recurse -Filter $name | Select-Object -First 1).FullName $Bin
}
Copy-Item (Get-ChildItem $FfDir -Recurse -Filter "LICENSE*" | Select-Object -First 1).FullName "$Bin\LICENCA-ffmpeg.txt"
Copy-Item "$Vendor\deno-x86_64-pc-windows-msvc\deno.exe" $Bin
@"
Programas de terceiros que acompanham o MasterChef Auto Downloader:

ffmpeg / ffprobe  https://ffmpeg.org  (build de https://www.gyan.dev/ffmpeg/builds/, licença GPLv3,
                  texto em LICENCA-ffmpeg.txt; código-fonte em https://ffmpeg.org/download.html)
Deno              https://deno.com  (licença MIT, https://github.com/denoland/deno)
yt-dlp            https://github.com/yt-dlp/yt-dlp  (Unlicense)
"@ | Set-Content "$Bin\LEIA-ME.txt" -Encoding UTF8

Write-Host "== Versão portátil"
$Base = "MasterChef-Auto-Downloader-$Version"
$Zip = "dist\$Base-portatil.zip"
if (Test-Path $Zip) { Remove-Item $Zip }
Compress-Archive -Path $App -DestinationPath $Zip -CompressionLevel Optimal
Write-Host $Zip

if ($SemInstalador) { return }
Write-Host "== Instalador"
$Iscc = @("${env:ProgramFiles(x86)}", $env:ProgramFiles, "$env:LOCALAPPDATA\Programs") |
    ForEach-Object { Get-ChildItem "$_\Inno Setup *\ISCC.exe" -ErrorAction SilentlyContinue } |
    Sort-Object FullName -Descending | Select-Object -First 1 -ExpandProperty FullName
if (-not $Iscc) {
    if ($env:CI) { throw "Inno Setup não encontrado" }
    Write-Warning "Inno Setup 6 não encontrado: o instalador não foi gerado (só a versão portátil)."
    return
}
Invoke-Native $Iscc @("/Q", "/DAppVersion=$Version", "/DSourceDir=$Root\$App", "/DOutputDir=$Root\dist",
                      "/DIconFile=$Root\build\icone.ico", "instalador\setup.iss")
Write-Host "dist\$Base-instalador.exe"
