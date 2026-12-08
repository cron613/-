<#
.SYNOPSIS
  MIA 무결성 검사 (PowerShell 판). 파이썬 없이 돈다. Windows PowerShell 5.1 이상.

.DESCRIPTION
  make  : 폴더의 모든 파일 지문(SHA-256)을 "MIA_무결성.json" 으로 남긴다.
  check : 그 기준과 지금 파일을 비교한다 (없어진 파일 / 바뀐 파일 / 기준에 없던 파일).
  게임 안 「파일 검사」(game/mia_integrity.rpy) 와 같은 형식·같은 규칙. (무결성 도구는 이 둘뿐)

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File tools\mia_integrity.ps1 make  "D:\MIA_배포\MIA-3.29-pc"
  powershell -ExecutionPolicy Bypass -File tools\mia_integrity.ps1 check "D:\MIA_배포\MIA-3.29-pc"
#>
param(
    [Parameter(Mandatory = $true, Position = 0)]
    [ValidateSet('make', 'check')]
    [string]$Action,

    [Parameter(Position = 1)]
    [string]$Folder = (Split-Path -Parent $PSScriptRoot)
)

$ErrorActionPreference = 'Stop'
$Name      = 'MIA_무결성.json'
$SkipDirs  = @('saves', 'cache', '__pycache__', '.git', 'tmp', 'backups')
$SkipFiles = @($Name, 'log.txt', 'errors.txt', 'traceback.txt', 'files.txt')
$SkipExt   = @('.rpyc', '.rpymc', '.rpyb', '.pyc', '.tmp', '.bak')

$root = (Resolve-Path -LiteralPath $Folder).Path.TrimEnd('\', '/')
$refPath = Join-Path $root $Name

function Get-RelPath([string]$full) {
    return $full.Substring($root.Length + 1).Replace('\', '/')
}

function Get-MiaFiles {
    foreach ($f in (Get-ChildItem -LiteralPath $root -Recurse -File -Force | Sort-Object FullName)) {
        $rel = Get-RelPath $f.FullName
        $parts = $rel.Split('/')
        $skip = $false
        for ($i = 0; $i -lt $parts.Count - 1; $i++) {
            if ($SkipDirs -contains $parts[$i]) { $skip = $true; break }
        }
        if ($skip) { continue }
        if ($SkipFiles -contains $f.Name) { continue }
        if ($SkipExt -contains $f.Extension.ToLower()) { continue }
        $f
    }
}

function Get-Sha([string]$path) {
    return (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLower()
}

if ($Action -eq 'make') {
    $files = [ordered]@{}
    foreach ($f in Get-MiaFiles) {
        $files[(Get-RelPath $f.FullName)] = [ordered]@{ size = $f.Length; sha256 = (Get-Sha $f.FullName) }
    }
    $data = [ordered]@{
        made  = (Get-Date -Format 'yyyy-MM-dd HH:mm:ss')
        count = $files.Count
        files = $files
    }
    $json = $data | ConvertTo-Json -Depth 6
    # BOM 없는 UTF-8 로 쓴다 (게임·파이썬이 그대로 읽게)
    [System.IO.File]::WriteAllText($refPath, $json, (New-Object System.Text.UTF8Encoding($false)))
    Write-Host ("기준을 만들었습니다: {0} (파일 {1}개)" -f $refPath, $files.Count) -ForegroundColor Green
    exit 0
}

# ---------- check ----------
if (-not (Test-Path -LiteralPath $refPath)) {
    Write-Host ("기준 파일({0})이 없습니다. 먼저 make 를 하세요." -f $Name) -ForegroundColor Yellow
    exit 2
}
$ref = [System.IO.File]::ReadAllText($refPath, [System.Text.Encoding]::UTF8) | ConvertFrom-Json
$have = @{}
foreach ($f in Get-MiaFiles) { $have[(Get-RelPath $f.FullName)] = $f }

$missing = New-Object System.Collections.Generic.List[string]
$changed = New-Object System.Collections.Generic.List[string]
$wantNames = @{}
foreach ($p in $ref.files.PSObject.Properties) {
    $rel = $p.Name
    $wantNames[$rel] = $true
    if (-not $have.ContainsKey($rel)) { $missing.Add($rel); continue }
    $f = $have[$rel]
    if ($f.Length -ne [int64]$p.Value.size -or (Get-Sha $f.FullName) -ne $p.Value.sha256) { $changed.Add($rel) }
}
$extra = @($have.Keys | Where-Object { -not $wantNames.ContainsKey($_) } | Sort-Object)

function Show-List([string]$title, $rows, [string]$color) {
    if ($rows.Count -gt 0) {
        Write-Host ("{0} {1}개" -f $title, $rows.Count) -ForegroundColor $color
        $rows | Select-Object -First 40 | ForEach-Object { Write-Host ("    " + $_) }
    }
}
Show-List '없어진 파일' $missing 'Red'
Show-List '바뀐 파일' $changed 'Red'
Show-List '기준에 없던 파일(참고)' $extra 'DarkYellow'

if ($missing.Count -eq 0 -and $changed.Count -eq 0) {
    Write-Host ("이상 없음. (파일 {0}개)" -f $wantNames.Count) -ForegroundColor Green
    exit 0
}
Write-Host '문제가 있습니다. 위 파일을 다시 복사하세요.' -ForegroundColor Red
exit 1
