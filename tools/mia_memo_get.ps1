<#
.SYNOPSIS
  MIA 메모장 실행 파일 7개를 GitHub Releases 에서 받는다. (Go 가 없는 컴퓨터용 — Go 가 있으면 tools\memo_build.bat)

  실행 파일은 git 에 넣지 않는다(빌드할 때마다 저장소가 커져서). 대신 저장소의 GitHub Releases 에 올려 두고,
  어떤 판을 받을지(tools\memo_release.txt)와 각 파일의 SHA-256(tools\memo_sha256.txt)은 저장소에 적어 둔다.
  받은 파일이 적어 둔 SHA-256 과 다르면 버린다.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File tools\mia_memo_get.ps1
#>
$ErrorActionPreference = 'Stop'
$Project = Split-Path -Parent $PSScriptRoot
$builds = Join-Path $Project 'tools\memo_builds'
New-Item -ItemType Directory -Force -Path $builds | Out-Null
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12   # Windows PowerShell 5.1

$tag = (Get-Content -LiteralPath (Join-Path $PSScriptRoot 'memo_release.txt') -Encoding UTF8 | Where-Object { $_ -and -not $_.StartsWith('#') } | Select-Object -First 1).Trim()
$sums = @{}
Get-Content -LiteralPath (Join-Path $PSScriptRoot 'memo_sha256.txt') -Encoding UTF8 | ForEach-Object {
    if ($_ -match '^([0-9a-f]{64})\s+(\S+)$') { $sums[$Matches[2]] = $Matches[1] }
}

# 받은 이름(ASCII) → 놓을 자리
$targets = [ordered]@{
    'mia-memo-windows-amd64.exe' = (Join-Path $Project 'MIA 메모장.exe')
    'mia-memo-linux-amd64'       = (Join-Path $Project 'MIA 메모장')
    'mia-memo-windows-386.exe'   = (Join-Path $builds 'MIA 메모장 - Windows 32비트.exe')
    'mia-memo-windows-arm64.exe' = (Join-Path $builds 'MIA 메모장 - Windows ARM.exe')
    'mia-memo-linux-386'         = (Join-Path $builds 'MIA 메모장 - Linux 32비트')
    'mia-memo-linux-armv6'       = (Join-Path $builds 'MIA 메모장 - Linux ARM 라즈베리파이')
    'mia-memo-linux-arm64'       = (Join-Path $builds 'MIA 메모장 - Linux ARM64')
}

Write-Host ("MIA 메모장 받기: " + $tag)
$base = "https://github.com/cron613/-/releases/download/$tag/"
$failed = 0
foreach ($name in $targets.Keys) {
    $dest = $targets[$name]
    $tmp = $dest + '.download'
    try {
        Invoke-WebRequest -UseBasicParsing -Uri ($base + $name) -OutFile $tmp
        $got = (Get-FileHash -Algorithm SHA256 -LiteralPath $tmp).Hash.ToLower()
        if (-not $sums.Contains($name) -or $got -ne $sums[$name]) {
            Remove-Item -LiteralPath $tmp -Force
            throw "SHA-256 이 tools\memo_sha256.txt 와 다릅니다"
        }
        Move-Item -LiteralPath $tmp -Destination $dest -Force
        Write-Host ('  받음  ' + (Split-Path -Leaf $dest))
    } catch {
        $failed++
        Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue
        Write-Host ('  실패  ' + (Split-Path -Leaf $dest) + ' — ' + $_.Exception.Message) -ForegroundColor Red
    }
}
if ($failed -gt 0) { exit 1 }
exit 0
