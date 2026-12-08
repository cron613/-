<#
.SYNOPSIS
  MIA 를 "처음 받은 상태"로 되돌린다 — 실행 흔적·캐시를 지운다. Windows PowerShell 5.1 이상.

.DESCRIPTION
  기본으로 지우는 것 (MIA 에 관한 것만)
    - 게임 기록: %APPDATA%\RenPy\MIA-gamong  (저장, 영구 기록, 편지, 예비본, 소리 조정, 관찰 오류.txt)
    - 프로젝트 안 캐시: __pycache__, *.pyc, game\cache, *.rpyc, *.rpymc, game\saves, traceback.txt, errors.txt, log.txt
    - 임시 파일: %TEMP%\MIA 메모장 오류.txt, %TEMP%\MIA_lint.txt
  고르면 더 지우는 것 (MIA 밖에도 영향이 있어서 따로)
    -Go       Go 빌드·시험 캐시 (go clean -cache -testcache) — 다른 Go 프로젝트도 다음 빌드가 처음부터
    -Python   pip 내려받기 캐시 (pip cache purge)
    -Release  만들어 둔 배포판 폴더 (프로젝트 옆 MIA_배포)
  지우지 않는 것: 브라우저·Windows 검색 기록, 다른 게임의 기록, 소스 파일.
  (정말 아무 흔적 없는 Windows 가 필요하면 Windows 샌드박스에서 시험하세요 — 켤 때마다 새 Windows)

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File tools\mia_clean.ps1
  powershell -ExecutionPolicy Bypass -File tools\mia_clean.ps1 -Go -Python -Release
#>
param([switch]$Go, [switch]$Python, [switch]$Release, [switch]$Yes)

$ErrorActionPreference = 'Continue'
$Project = Split-Path -Parent $PSScriptRoot
$targets = New-Object System.Collections.Generic.List[string]

function Add-Target([string]$p) { if ($p -and (Test-Path -LiteralPath $p)) { $targets.Add($p) } }

Add-Target (Join-Path $env:APPDATA 'RenPy\MIA-gamong')
Add-Target (Join-Path $Project 'game\cache')
Add-Target (Join-Path $Project 'game\saves')
foreach ($n in @('traceback.txt', 'errors.txt', 'log.txt')) { Add-Target (Join-Path $Project $n) }
Add-Target (Join-Path $env:TEMP 'MIA 메모장 오류.txt')
Add-Target (Join-Path $env:TEMP 'MIA_lint.txt')
Get-ChildItem -LiteralPath $Project -Recurse -Force -Directory -Filter '__pycache__' -ErrorAction SilentlyContinue |
    ForEach-Object { $targets.Add($_.FullName) }
Get-ChildItem -LiteralPath $Project -Recurse -Force -File -Include '*.pyc', '*.rpyc', '*.rpymc' -ErrorAction SilentlyContinue |
    Where-Object { $_.FullName -notlike '*\__pycache__\*' } | ForEach-Object { $targets.Add($_.FullName) }
if ($Release) { Add-Target (Join-Path (Split-Path -Parent $Project) 'MIA_배포') }

Write-Host 'MIA 를 처음 상태로 되돌립니다. 지울 것:' -ForegroundColor White
if ($targets.Count -eq 0) { Write-Host '  (지울 파일 없음)' }
$targets | Select-Object -First 30 | ForEach-Object { Write-Host ('  ' + $_) }
if ($targets.Count -gt 30) { Write-Host ('  … 그 밖에 {0}개' -f ($targets.Count - 30)) }
if ($Go) { Write-Host '  + Go 빌드·시험 캐시 (go clean -cache -testcache)' }
if ($Python) { Write-Host '  + pip 캐시 (pip cache purge)' }
Write-Host '게임 기록을 지우면 저장, 보존된 관찰 기록, 남겨진 편지가 모두 사라집니다. 되돌릴 수 없습니다.' -ForegroundColor Yellow

if (-not $Yes) {
    $answer = Read-Host '계속하려면 「지우기」를 입력하세요'
    if ($answer -ne '지우기') { Write-Host '그만둡니다. 아무것도 지우지 않았습니다.'; exit 1 }
}

$failed = 0
foreach ($t in $targets) {
    try { Remove-Item -LiteralPath $t -Recurse -Force -ErrorAction Stop }
    catch { $failed++; Write-Host ('  못 지움: ' + $t + ' — ' + $_.Exception.Message) -ForegroundColor Red }
}
if ($Go) {
    $g = Get-Command go -ErrorAction SilentlyContinue
    if ($g) { & $g.Source clean -cache -testcache; Write-Host '  Go 캐시를 비웠습니다.' } else { Write-Host '  Go 가 없어 건너뜀.' }
}
if ($Python) {
    $py = Get-Command python -ErrorAction SilentlyContinue
    if (-not $py) { $py = Get-Command py -ErrorAction SilentlyContinue }
    if ($py) { & $py.Source -m pip cache purge; Write-Host '  pip 캐시를 비웠습니다.' } else { Write-Host '  파이썬이 없어 건너뜀.' }
}
if ($failed -eq 0) { Write-Host '완료. 이제 처음 받은 것처럼 시험할 수 있습니다.' -ForegroundColor Green; exit 0 }
Write-Host ('{0}개를 지우지 못했습니다(실행 중인 게임·메모장을 닫고 다시 해 보세요).' -f $failed) -ForegroundColor Red
exit 1
