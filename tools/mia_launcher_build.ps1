<#
.SYNOPSIS
  MIA 런처(launcher.exe) 를 다시 만든다. tools\mia_release.ps1 로 먼저 만든
  Windows 전용 배포판(MIA_축제_Windows만.zip)을 런처 안에 통째로 넣는다(go:embed).

.DESCRIPTION
  launcher.exe 는 네트워크를 쓰지 않는다 — 실행하면 자기 안에 들어 있는 게임을 옆
  "MIA" 폴더에 풀고(진짜 압축 풀기 진행률을 보여 준다), 다 되면 MIA.exe 를 바로 띄운다.
  현장에서 파일 하나만 전달하면 되는 배포용("현장 즉시 배포").

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File tools\mia_launcher_build.ps1 -Zip "..\MIA_배포\MIA_축제_Windows만.zip"
#>
param(
    [string]$Zip = (Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) 'MIA_배포\MIA_축제_Windows만.zip'),
    [string]$Out = ''
)

$ErrorActionPreference = 'Stop'
$Project = Split-Path -Parent $PSScriptRoot
$src = Join-Path $Project 'tools\mia_launcher_go'
if (-not $Out) { $Out = Join-Path $Project 'launcher.exe' }

if (-not (Test-Path -LiteralPath $Zip)) {
    Write-Host ("실패: 배포판을 찾을 수 없습니다: " + $Zip) -ForegroundColor Red
    Write-Host '  먼저 tools\mia_release.ps1 로 Windows 배포판을 만드세요.' -ForegroundColor Yellow
    exit 1
}

Write-Host 'MIA 런처 만들기' -ForegroundColor White
Write-Host ('  담을 배포판: ' + $Zip)
Copy-Item -LiteralPath $Zip -Destination (Join-Path $src 'game.zip') -Force

$saved = @{ GOOS = $env:GOOS; GOARCH = $env:GOARCH; CGO_ENABLED = $env:CGO_ENABLED }
try {
    $env:GOOS = 'windows'; $env:GOARCH = 'amd64'; $env:CGO_ENABLED = '0'
    Push-Location $src
    try {
        & go build -buildvcs=false -trimpath -ldflags '-H windowsgui' -o $Out .
    } finally { Pop-Location }
} finally {
    $env:GOOS = $saved.GOOS; $env:GOARCH = $saved.GOARCH; $env:CGO_ENABLED = $saved.CGO_ENABLED
}
if ($LASTEXITCODE -ne 0) {
    Write-Host '실패: 런처 빌드' -ForegroundColor Red
    exit 1
}

$size = (Get-Item -LiteralPath $Out).Length / 1MB
Write-Host ('  만듦: ' + $Out + (' ({0:N1} MB)' -f $size)) -ForegroundColor Green
