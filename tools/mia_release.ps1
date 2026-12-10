<#
.SYNOPSIS
  MIA 축제용 배포판을 한 번에 만든다. Windows PowerShell 5.1 이상.

.DESCRIPTION
  1. (파이썬이 있으면) 편지 검사          tools/check_letter.py
  2. (파이썬이 있으면) 대사 점검          tools/mia_dialogue.py check
  3. (-BuildMemo 일 때) MIA 메모장 다시 빌드   Go 필요. -Go 로 go.exe 경로를 주면 그것을 쓴다(Windows 7·8 이면 Go 1.20)
  4. Ren'Py 스크립트 오류 검사(lint)       -SkipLint 로 건너뜀
  5. Ren'Py 배포판 빌드 (PC: Windows and Linux)
  6. 배포판 압축을 풀고 학교용 Windows 메모장을 넣은 뒤 무결성 기준을 만들고 검사
  7. 축제 컴퓨터로 옮길 압축파일 하나(MIA_축제.zip)를 만든다

  하나라도 실패하면 거기서 멈추고 무엇이 실패했는지 알려 준다.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File tools\mia_release.ps1 -RenPy "C:\renpy-8.5.3-sdk\renpy.exe"
  powershell -ExecutionPolicy Bypass -File tools\mia_release.ps1 -RenPy "C:\renpy\renpy.exe" -BuildMemo -Go "C:\go1.20\bin\go.exe"
  (tools\release.bat 을 두 번 눌러도 된다. 그때 Ren'Py 경로는 환경 변수 MIA_RENPY 에서 읽는다)
#>
param(
    [string]$RenPy = $env:MIA_RENPY,          # renpy.exe 경로
    [string]$Out = '',                         # 결과 폴더 (기본: 프로젝트 옆 "MIA_배포")
    [switch]$BuildMemo,                        # MIA 메모장 7개를 다시 빌드
    [string]$Go = 'go',                        # go.exe 경로
    [string]$Zig = 'zig',                      # zig.exe 경로(학교판 검증 도구 mia_verify 빌드용)
    [switch]$SkipLint
)

$ErrorActionPreference = 'Stop'
$Project = Split-Path -Parent $PSScriptRoot
if (-not $Out) { $Out = Join-Path (Split-Path -Parent $Project) 'MIA_배포' }
$step = 0

function Step([string]$title) {
    $script:step++
    Write-Host ''
    Write-Host ("[{0}] {1}" -f $script:step, $title) -ForegroundColor Cyan
}
function Fail([string]$msg) {
    Write-Host ''
    Write-Host ("실패: " + $msg) -ForegroundColor Red
    exit 1
}
function Q([string]$s) { return '"' + $s + '"' }   # 공백·한글이 든 경로를 따옴표로 감싼다

function Run-Exe([string]$exe, [string[]]$arguments, [string]$workDir = $Project) {
    $p = Start-Process -FilePath $exe -ArgumentList ($arguments -join ' ') -WorkingDirectory $workDir `
                       -NoNewWindow -Wait -PassThru
    return $p.ExitCode
}

Write-Host "MIA 배포판 만들기" -ForegroundColor White
Write-Host ("  프로젝트: " + $Project)
Write-Host ("  결과 폴더: " + $Out)

if (-not $RenPy -or -not (Test-Path -LiteralPath $RenPy)) {
    Fail ("Ren'Py 를 찾을 수 없습니다. -RenPy 로 renpy.exe 경로를 주거나 환경 변수 MIA_RENPY 를 설정하세요.")
}
$goCommand = Get-Command $Go -CommandType Application -ErrorAction SilentlyContinue
if (-not $goCommand) { Fail "학교용 메모장을 빌드할 Go 실행 파일을 찾을 수 없습니다: $Go" }
$zigCommand = Get-Command $Zig -CommandType Application -ErrorAction SilentlyContinue
if (-not $zigCommand) { Fail "학교판 검증 도구(mia_verify)를 빌드할 Zig 실행 파일을 찾을 수 없습니다: $Zig" }

$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) { $python = Get-Command py -ErrorAction SilentlyContinue }

# ---------- 1·2. 파이썬 검사 ----------
if ($python) {
    Step '편지 검사 (파이썬 · Go)'
    & $python.Source (Join-Path $Project 'tools\check_letter.py')
    if ($LASTEXITCODE -ne 0) { Fail '편지 검사가 실패했습니다.' }

    Step '대사 점검'
    & $python.Source (Join-Path $Project 'tools\mia_dialogue.py') check
    if ($LASTEXITCODE -ne 0) { Write-Host '  대사 점검에 걸린 것이 있습니다(빌드는 계속).' -ForegroundColor Yellow }
} else {
    Write-Host ''
    Write-Host '  파이썬이 없어 편지 검사·대사 점검은 건너뜁니다.' -ForegroundColor DarkYellow
}

# ---------- 3. 메모장 빌드 ----------
if ($BuildMemo) {
    Step 'MIA 메모장 빌드'
    & (Join-Path $PSScriptRoot 'mia_memo_build.ps1') -Go $Go
    if ($LASTEXITCODE -ne 0) { Fail '메모장 빌드에 실패했습니다.' }
}

# ---------- 4. lint ----------
if (-not $SkipLint) {
    Step "Ren'Py 스크립트 오류 검사"
    $lintFile = Join-Path $env:TEMP 'MIA_lint.txt'
    if (Test-Path -LiteralPath $lintFile) { Remove-Item -LiteralPath $lintFile -Force }
    $code = Run-Exe $RenPy @((Q $Project), 'lint', (Q $lintFile), '--error-code')
    if (Test-Path -LiteralPath $lintFile) {
        $lint = Get-Content -LiteralPath $lintFile -Encoding UTF8
        $lint | Select-Object -Last 15 | ForEach-Object { Write-Host ('  ' + $_) }
    }
    if ($code -ne 0) { Fail ("스크립트 오류 검사에서 문제가 나왔습니다. 전체 결과: " + $lintFile) }
}

# ---------- 5. 배포판 빌드 ----------
Step "Ren'Py 배포판 빌드 (PC)"
$dist = Join-Path $Out '_renpy'
New-Item -ItemType Directory -Force -Path $dist | Out-Null
Get-ChildItem -LiteralPath $dist -Filter '*-pc.zip' -ErrorAction SilentlyContinue | Remove-Item -Force
# renpy.exe 는 창 프로그램이라 진행 글이 안 보인다 → SDK 의 콘솔용 python.exe + renpy.py 로 돌려 글이 보이게
$sdk = Split-Path -Parent $RenPy
$sdkPy = Join-Path $sdk 'lib\py3-windows-x86_64\python.exe'
$sdkMain = Join-Path $sdk 'renpy.py'
if ((Test-Path -LiteralPath $sdkPy) -and (Test-Path -LiteralPath $sdkMain)) {
    # 'launcher' 는 SDK 폴더 기준이라 SDK 폴더에서, 전체 경로로 넘긴다
    Push-Location $sdk
    try {
        & $sdkPy $sdkMain (Join-Path $sdk 'launcher') distribute $Project --package pc --destination $dist
        $code = $LASTEXITCODE
    } finally { Pop-Location }
} else {
    $code = Run-Exe $RenPy @('launcher', 'distribute', (Q $Project), '--package', 'pc', '--destination', (Q $dist))
}
$zip = Get-ChildItem -LiteralPath $dist -Filter '*-pc.zip' -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if ($code -ne 0 -or -not $zip) {
    $dlog = Join-Path $sdk ('tmp\' + (Split-Path -Leaf $Project) + '\distribute.txt')
    if (Test-Path -LiteralPath $dlog) {
        Write-Host '  Ren''Py 빌드 기록(마지막 25줄):' -ForegroundColor Yellow
        Get-Content -LiteralPath $dlog -Encoding UTF8 | Select-Object -Last 25 | ForEach-Object { Write-Host ('    ' + $_) }
        Write-Host ('  전체: ' + $dlog)
    }
    Fail "배포판 빌드에 실패했습니다. 위의 기록을 그대로 보내 주세요."
}
Write-Host ("  " + $zip.Name)

# ---------- 6. 풀기 + 무결성 ----------
Step '압축 풀기 · 무결성 기준 만들기 · 검사'
$unpack = Join-Path $Out ([System.IO.Path]::GetFileNameWithoutExtension($zip.Name))
if (Test-Path -LiteralPath $unpack) { Remove-Item -LiteralPath $unpack -Recurse -Force }
Expand-Archive -LiteralPath $zip.FullName -DestinationPath $Out -Force
if (-not (Test-Path -LiteralPath $unpack)) {
    # 압축 안의 맨 위 폴더 이름이 파일 이름과 다를 때
    $unpack = (Get-ChildItem -LiteralPath $Out -Directory | Where-Object { $_.Name -ne '_renpy' } |
               Sort-Object LastWriteTime -Descending | Select-Object -First 1).FullName
}

# Keep the developer memo binaries in the repository for tooling and tests.
# The school archive always receives the native, restricted build.
$memoRoot = Join-Path $Project 'tools\mia_memo_go'
$schoolMemoPath = Join-Path $unpack 'MIA 메모장.exe'
$memoBuildEnv = @{ GOOS = $env:GOOS; GOARCH = $env:GOARCH; CGO_ENABLED = $env:CGO_ENABLED }
try {
    $env:GOOS = 'windows'; $env:GOARCH = 'amd64'; $env:CGO_ENABLED = '0'
    Push-Location -LiteralPath $memoRoot
    try {
        & $goCommand.Source build -tags mia_school -buildvcs=false -trimpath -ldflags '-H windowsgui' -o $schoolMemoPath .
        if ($LASTEXITCODE -ne 0) { Fail '학교용 메모장 빌드에 실패했습니다.' }
    } finally { Pop-Location }
} finally {
    $env:GOOS = $memoBuildEnv.GOOS; $env:GOARCH = $memoBuildEnv.GOARCH; $env:CGO_ENABLED = $memoBuildEnv.CGO_ENABLED
}
foreach ($devMemoName in @('MIA 메모장', 'MIA 메모장 브라우저로 열기.bat')) {
    $devMemoPath = Join-Path $unpack $devMemoName
    if (Test-Path -LiteralPath $devMemoPath -PathType Leaf) { Remove-Item -LiteralPath $devMemoPath -ErrorAction Stop }
}

# 학교판 메모장이 부르는 독립 검증 도구(Zig) — 배포 무결성(아래 integrity make 가 만드는
# 기준 그대로 재사용)과 .mia 머리말 형식만 본다. 무결성 기준을 만들기 전에 넣어야
# mia_verify.exe 자기 자신도 그 기준에 포함된다.
$verifyRoot = Join-Path $Project 'tools\mia_verify_zig'
$verifyPath = Join-Path $unpack 'mia_verify.exe'
Push-Location -LiteralPath $verifyRoot
try {
    & $zigCommand.Source build-exe (Join-Path $verifyRoot 'src\main.zig') -OReleaseSafe --name mia_verify "-femit-bin=$verifyPath"
    if ($LASTEXITCODE -ne 0) { Fail 'mia_verify(Zig 검증 도구) 빌드에 실패했습니다.' }
} finally { Pop-Location }
$verifyPdb = Join-Path $unpack 'mia_verify.pdb'
if (Test-Path -LiteralPath $verifyPdb) { Remove-Item -LiteralPath $verifyPdb }

$integrity = Join-Path $PSScriptRoot 'mia_integrity.ps1'
& $integrity make $unpack
if ($LASTEXITCODE -ne 0) { Fail '무결성 기준을 만들지 못했습니다.' }
& $integrity check $unpack
if ($LASTEXITCODE -ne 0) { Fail '방금 만든 배포판의 무결성 검사가 실패했습니다.' }

# ---------- 7. 옮길 압축파일 ----------
Step '축제 컴퓨터로 옮길 압축파일'
$final = Join-Path $Out 'MIA_축제.zip'
if (Test-Path -LiteralPath $final) { Remove-Item -LiteralPath $final -Force }
Compress-Archive -LiteralPath $unpack -DestinationPath $final
Write-Host ("  " + $final)

Write-Host ''
Write-Host '완료.' -ForegroundColor Green
Write-Host ('  배포판 폴더: ' + $unpack)
Write-Host ('  옮길 파일:   ' + $final)
Write-Host '  축제 컴퓨터에서 풀고 MIA.exe 실행 → 설정 › 기록 › 「파일 검사」' -ForegroundColor Gray
exit 0
