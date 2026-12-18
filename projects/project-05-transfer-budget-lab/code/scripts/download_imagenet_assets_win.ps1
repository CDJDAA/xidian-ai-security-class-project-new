# Windows PowerShell downloader for Batch C (ImageNet Exp 7 & Exp 8)
# Uses native curl.exe (handles Windows TLS/proxy cleanly without Python urllib SSL EOF bugs).
# Run from: C:\Users\32483\Desktop\transfer-budget-lab\transfer-budget-lab

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$DataDir = Join-Path $Root "data"
$WeightsDir = Join-Path $Root "cache\imagenet\weights"
New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
New-Item -ItemType Directory -Force -Path $WeightsDir | Out-Null

function Download-File {
    param(
        [string]$Url,
        [string]$Dest,
        [string[]]$FallbackUrls = @()
    )
    if (Test-Path $Dest) {
        $sizeMB = [math]::Round((Get-Item $Dest).Length / 1MB, 1)
        if ($sizeMB -gt 1) {
            Write-Host "  [cached] $(Split-Path -Leaf $Dest) ($sizeMB MB)" -ForegroundColor Green
            return
        }
    }
    $allUrls = @($Url) + $FallbackUrls
    foreach ($u in $allUrls) {
        Write-Host "  [download] $u" -ForegroundColor Cyan
        $part = "$Dest.part"
        if (Test-Path $part) { Remove-Item -Force $part }
        & curl.exe -L --fail --retry 3 --retry-delay 2 --connect-timeout 20 -o $part $u
        if ($LASTEXITCODE -eq 0 -and (Test-Path $part) -and ((Get-Item $part).Length -gt 100000)) {
            Move-Item -Force $part $Dest
            $sizeMB = [math]::Round((Get-Item $Dest).Length / 1MB, 1)
            Write-Host "  [OK] $(Split-Path -Leaf $Dest) ($sizeMB MB)" -ForegroundColor Green
            return
        }
        if (Test-Path $part) { Remove-Item -Force $part }
        Write-Host "  [retry next mirror] failed: $u" -ForegroundColor Yellow
    }
    throw "Failed to download $(Split-Path -Leaf $Dest) from all sources."
}

Write-Host "`n=== 1. 下载 ImageNet-1K 真实高分辨率验证子集 (Imagenette2-320, ~94MB) ===" -ForegroundColor Magenta
$TgzPath = Join-Path $DataDir "imagenette2-320.tgz"
Download-File `
    -Url "https://s3.amazonaws.com/fast-ai-imageclas/imagenette2-320.tgz" `
    -Dest $TgzPath `
    -FallbackUrls @(
        "https://hf-mirror.com/datasets/frgfm/imagenette/resolve/main/imagenette2-320.tgz"
    )

$ExtractDir = Join-Path $DataDir "imagenette2-320\val"
if (-not (Test-Path $ExtractDir)) {
    Write-Host "  [extract] 解压 imagenette2-320.tgz 到 data\ ..." -ForegroundColor Cyan
    & tar -xzf $TgzPath -C $DataDir
    if ($LASTEXITCODE -ne 0) { throw "tar extraction failed" }
    Write-Host "  [OK] 解压完成: $ExtractDir" -ForegroundColor Green
} else {
    Write-Host "  [cached] 已解压: $ExtractDir" -ForegroundColor Green
}

Write-Host "`n=== 2. 下载 6 个 ImageNet 跨架构官方预训练权重 (CNN + ViT + Swin + ConvNeXt) ===" -ForegroundColor Magenta
$Models = @(
    @{ Name = "resnet50-11ad3fa6.pth";      Url = "https://download.pytorch.org/models/resnet50-11ad3fa6.pth" },
    @{ Name = "vgg16_bn-6c64b313.pth";      Url = "https://download.pytorch.org/models/vgg16_bn-6c64b313.pth" },
    @{ Name = "densenet121-a639ec97.pth";   Url = "https://download.pytorch.org/models/densenet121-a639ec97.pth" },
    @{ Name = "vit_b_16-c867db91.pth";      Url = "https://download.pytorch.org/models/vit_b_16-c867db91.pth" },
    @{ Name = "swin_t-704ceda3.pth";        Url = "https://download.pytorch.org/models/swin_t-704ceda3.pth" },
    @{ Name = "convnext_tiny-983f1562.pth"; Url = "https://download.pytorch.org/models/convnext_tiny-983f1562.pth" }
)

foreach ($m in $Models) {
    $dest = Join-Path $WeightsDir $m.Name
    Download-File -Url $m.Url -Dest $dest
}

Write-Host "`n=== 全部 ImageNet 离线资产就绪！现在可以切回 WSL2 纯离线跑 Exp 7 & Exp 8 ===" -ForegroundColor Green
