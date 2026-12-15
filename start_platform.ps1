param(
    [string]$BindHost = "127.0.0.1",
    [int]$Port = 8080
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$P04Root = Join-Path $RepoRoot "projects\project-04-Intelligence Gathering"
$P02Root = Join-Path $RepoRoot "projects\project-02-ai-scientist-v2"
$VenvPython = Join-Path $P04Root ".venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Error "未找到项目虚拟环境: $VenvPython，请先按 project-04 README 安装依赖。"
    exit 1
}

$env:AI_SCIENTIST_ROOT = $P02Root
$env:PYTHONUTF8 = "1"

Write-Host "==================================================================" -ForegroundColor Cyan
Write-Host "  西电 AI 安全科研自动化一体平台 (Research OS v2.0)" -ForegroundColor Cyan
Write-Host "  访问地址: http://$BindHost`:$Port" -ForegroundColor Green
Write-Host "==================================================================" -ForegroundColor Cyan

Push-Location $P04Root
try {
    & $VenvPython -m uvicorn api.main:app --host $BindHost --port $Port
} finally {
    Pop-Location
}
