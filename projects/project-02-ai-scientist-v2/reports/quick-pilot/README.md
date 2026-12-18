# 最小实验记录

Idea、攻击实现、模型定义、预训练权重、固定 CIFAR-10 子集和结果都在本目录。运行时只需 Python、PyTorch、torchvision 和 NumPy，不访问其他工作区路径，也不训练模型。权重和图像随项目约 10 MB。

| 梯度预算 | 单视图动量 | 双视图 BSR |
| --- | ---: | ---: |
| G=20 | 6/8 | 6/8 |
| G=40 | 6/8 | 7/8 |

每种方法每张图使用精确匹配的梯度次数，最大扰动不超过 $8/255$。样本量为 8，单 seed、单代理-目标对，仅用于确认代码能运行并留下一组结果，不作统计结论。

在项目根目录启用已有 `ai-security-p02` 环境后运行。

```bash
conda run -n ai-security-p02 python reports/quick-pilot/run_pilot.py
```

模型定义和权重来自公开项目 [pytorch-cifar-models](https://github.com/chenyaofo/pytorch-cifar-models)，源码固定于提交 `786c16252c0fc58ee9adac063f8337cc4a7a497a`。模型源码及其 BSD-3-Clause 许可证随附在 `vendor/pytorch_cifar_models/`。数据是 CIFAR-10 官方测试集中的 8 张固定图像，已打包在 `assets/data/cifar10_pilot_subset.npz`。权重与数据文件 SHA-256 记录在 `assets/SHA256SUMS`。

MI-FGSM 和 BSR 是既有攻击方法，本实验代码是本目录内的小型实现，不主张方法新颖性。BSR 背景见 Wang et al., “Boosting Adversarial Transferability by Block Shuffle and Rotation,” CVPR 2024。
