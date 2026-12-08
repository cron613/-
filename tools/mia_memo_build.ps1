<#
.SYNOPSIS
  MIA 메모장 실행 파일 7개를 다시 만든다. (메모장 빌드는 이 파일 한 곳에서만 — release.ps1 도 이것을 부른다)

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File tools\mia_memo_build.ps1
  powershell -ExecutionPolicy Bypass -File tools\mia_memo_build.ps1 -Go "C:\go1.20\bin\go.exe"   # Windows 7·8 도 돌게
#>
param([string]$Go = 'go')

$ErrorActionPreference = 'Stop'
$Project = Split-Path -Parent $PSScriptRoot
$src = Join-Path $Project 'tools\mia_memo_go'
$builds = Join-Path $Project 'tools\memo_builds'
New-Item -ItemType Directory -Force -Path $builds | Out-Null

# 운영체제, CPU, ARM 버전, 결과 파일, GitHub Releases 에 올리는 이름(mia_memo_get.ps1 이 받는 이름)
$targets = @(
    @('windows', 'amd64', '',  (Join-Path $Project 'MIA 메모장.exe'),                      'mia-memo-windows-amd64.exe'),
    @('linux',   'amd64', '',  (Join-Path $Project 'MIA 메모장'),                          'mia-memo-linux-amd64'),
    @('windows', '386',   '',  (Join-Path $builds 'MIA 메모장 - Windows 32비트.exe'),      'mia-memo-windows-386.exe'),
    @('windows', 'arm64', '',  (Join-Path $builds 'MIA 메모장 - Windows ARM.exe'),         'mia-memo-windows-arm64.exe'),
    @('linux',   '386',   '',  (Join-Path $builds 'MIA 메모장 - Linux 32비트'),            'mia-memo-linux-386'),
    @('linux',   'arm',   '6', (Join-Path $builds 'MIA 메모장 - Linux ARM 라즈베리파이'),  'mia-memo-linux-armv6'),
    @('linux',   'arm64', '',  (Join-Path $builds 'MIA 메모장 - Linux ARM64'),             'mia-memo-linux-arm64')
)
$saved = @{ GOOS = $env:GOOS; GOARCH = $env:GOARCH; GOARM = $env:GOARM; CGO_ENABLED = $env:CGO_ENABLED }
$failed = 0
try {
    foreach ($t in $targets) {
        $env:GOOS = $t[0]; $env:GOARCH = $t[1]; $env:GOARM = $t[2]; $env:CGO_ENABLED = '0'
        # Windows 판은 기호 정보를 남긴다(-s -w 빼기): 백신이 Go 프로그램을 잘못 막는 일을 줄이려고
        $flags = if ($t[0] -eq 'windows') { '-H windowsgui' } else { '-s -w' }
        Push-Location $src
        # -buildvcs=false: git 커밋 번호·시각을 실행 파일에 넣지 않는다 → 같은 소스·같은 Go 면 언제 빌드해도 같은 바이트
        #   (tools\memo_sha256.txt 와 맞춰 볼 수 있고, 커밋할 때마다 실행 파일이 바뀌지 않는다)
        try { & $Go build -buildvcs=false -trimpath -ldflags $flags -o $t[3] . } finally { Pop-Location }
        if ($LASTEXITCODE -ne 0) { $failed++; Write-Host ('  실패  ' + (Split-Path -Leaf $t[3])) -ForegroundColor Red }
        else { Write-Host ('  만듦  ' + (Split-Path -Leaf $t[3])) }
    }
} finally {
    foreach ($k in $saved.Keys) {
        if ($null -eq $saved[$k]) { Remove-Item -Path ('env:' + $k) -ErrorAction SilentlyContinue }
        else { Set-Item -Path ('env:' + $k) -Value $saved[$k] }
    }
}
# 받기(mia_memo_get.ps1)가 맞춰 볼 SHA-256 — 빌드한 것으로 다시 쓴다
if ($failed -eq 0) {
    $lines = @('# MIA 메모장 실행 파일의 SHA-256 — tools/mia_memo_build.ps1 이 빌드할 때 다시 쓴다. 받기(mia_memo_get.ps1)가 맞춰 본다.')
    foreach ($t in $targets) { $lines += ((Get-FileHash -Algorithm SHA256 -LiteralPath $t[3]).Hash.ToLower() + '  ' + $t[4]) }
    [System.IO.File]::WriteAllText((Join-Path $PSScriptRoot 'memo_sha256.txt'), (($lines -join "`n") + "`n"), (New-Object System.Text.UTF8Encoding $false))
    Write-Host '  tools\memo_sha256.txt 를 새로 썼어요. GitHub Releases 에 올렸다면 tools\memo_release.txt 의 판 이름도 바꾸세요.'
}
$v = (& $Go version)
Write-Host ('  ' + $v)
if ($v -match 'go1\.(\d+)' -and [int]$Matches[1] -ge 21) {
    Write-Host '  ※ Go 1.21 이상으로 만든 Windows 판은 Windows 10 이상에서만 돌아요. (Ren''Py 8.4+ 도 같은 조건)' -ForegroundColor DarkYellow
}
if ($failed -gt 0) { exit 1 }
exit 0
