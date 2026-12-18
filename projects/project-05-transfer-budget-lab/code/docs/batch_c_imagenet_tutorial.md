# Batch C 实验执行教程：ImageNet-1K 跨架构（CNN + ViT + Swin + ConvNeXt）与防御主实验

本批实验完成 CCF-B 论文的**决定性大图主验证（Exp 7 & Exp 8）**：
- **数据集**：真实 **ImageNet-1K (ILSVRC2012) 224×224** 验证集子集（`imagenette2-320`，每类 50 张共 500 张高清真图，严格映射官方 1,000 类 ImageNet 标签；也可传 `--num-images 1000` 跑满 1,000 张）；
- **6 个跨架构官方预训练模型**：`ResNet-50`、`VGG-16-BN`、`DenseNet-121`、**`ViT-B/16`**、**`Swin-T`**、**`ConvNeXt-Tiny`** + **3 组输入净化防御**（`JPEG-75` / `BitDepth-4bit`）；
- **标准设定**：$\epsilon = 16/255$，$G \in \{20, 40, 80\}$，`batch_size = 8`（6GB GTX 1660 Ti 显存稳稳不爆，且自带每任务轻量 JSON 断点缓存，不占硬盘空间！）。

---

## 第 1 步：在 **Windows PowerShell** 中离线下载全部 ImageNet 数据与权重（约 2～4 分钟）

使用 Windows 原生 `curl.exe` 下载（避开 Python 3.11 SSL 握手问题），下载完直接保存在本目录，WSL2 零拷贝直接离线读取：

```powershell
cd C:\Users\32483\Desktop\transfer-budget-lab\transfer-budget-lab
powershell -ExecutionPolicy Bypass -File scripts\download_imagenet_assets_win.ps1
```

> 预期输出：依次下载 `imagenette2-320.tgz`（~94 MB）并解压，随后下载 6 个 `.pth` 权重文件到 `cache\imagenet\weights\`，最后提示 `全部 ImageNet 离线资产就绪！`。

---

## 第 2 步：切回 **WSL2 终端**，纯离线运行 Exp 7 与 Exp 8

```bash
cd /mnt/c/Users/32483/Desktop/transfer-budget-lab/transfer-budget-lab
source .venv/bin/activate
```

### 2.1 运行 **Exp 7：ResNet-50 代理主实验**（8 个方法 × 3 预算 × 500 张图，预计 ~2 小时）

```bash
python scripts/run_exp7_8_imagenet.py \
  --source resnet50 \
  --num-images 500 \
  --budgets 20,40,80 \
  --seeds 42,142 \
  --batch-size 8
```

### 2.2 运行 **Exp 8：VGG-16-BN 第二代理跨架构验证**（5 个核心方法，预计 ~1.5 小时）

```bash
python scripts/run_exp7_8_imagenet.py \
  --source vgg16_bn \
  --num-images 500 \
  --budgets 20,40,80 \
  --seeds 42,142 \
  --batch-size 8 \
  --compact
```

> 💡 **也可以睡前一键连跑 Exp 7 + Exp 8（共 ~3.5 小时，任意中断重跑自动续传）**：
> ```bash
> python scripts/run_exp7_8_imagenet.py --source resnet50 --num-images 500 --budgets 20,40,80 --seeds 42,142 --batch-size 8 \
>   && python scripts/run_exp7_8_imagenet.py --source vgg16_bn --num-images 500 --budgets 20,40,80 --seeds 42,142 --batch-size 8 --compact
> ```
> （如果你想再加一组 **ViT → CNN** 双向跨架构亮点，有空还可以加跑 `--source vit_b_16 --compact`！）

---

## 跑完后的产出文件

- Exp 7：`../experiment/runs/imagenet_resnet50_n500/imagenet_report.md`、`imagenet_summary.csv`、`imagenet_comparisons.csv`
- Exp 8：`../experiment/runs/imagenet_vgg16_bn_n500/imagenet_report.md`、`imagenet_summary.csv`、`imagenet_comparisons.csv`

全部跑完回来告诉我 **“ImageNet 跑完了”**，我就直接帮你：
1. **自动化生成全套论文高清矢量图（PDF/SVG）与 LaTeX 表格**；
2. **搭建完整的 Web 交互式攻防评测与诊断系统（答辩演示用）**；
3. **撰写完整 CCF-B 双栏 LaTeX 论文**！
