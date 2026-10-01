# 来源、实现与许可证说明

本目录将原工作区中的自定义 MI-FGSM／BSR 受控实验、统计和绘图流程整理为独立 Python 包。原来存放在项目文件夹中，不表示运行实验调用了 AI-Scientist；本包运行时不导入其研究代理、想法生成、实验树搜索或论文生成模块。

## 方法与实现来源

- MI-FGSM 为已有的动量迭代攻击方法。本系统使用固定扰动边界、零起点及非定向交叉熵，并记录两种步长日程。
- BSR 来源于 Kunyu Wang、Xuanran He、Wenxuan Wang、Xiaosen Wang 的论文 [Boosting Adversarial Transferability by Block Shuffle and Rotation](https://arxiv.org/abs/2308.10299)，发表于 CVPR 2024。
- 作者代码为 [Trustworthy-AI-Group/BSR](https://github.com/Trustworthy-AI-Group/BSR)，其链接的 PyTorch 实现位于 [TransferAttack](https://github.com/Trustworthy-AI-Group/TransferAttack)。本系统的攻击核心为对应机制的 CIFAR 小图实现，保留来源说明；非空分块处理、32×32 图像设置及默认参数均有适配，不等同于完整复现原论文的 ImageNet 实验。
- 独立打包不将 MI-FGSM、BSR 或公开模型算法声明为新提出的方法。

## 预训练模型与预处理

模型定义和公开预训练权重来自 [chenyaofo/pytorch-cifar-models](https://github.com/chenyaofo/pytorch-cifar-models)，固定源码提交为 `786c16252c0fc58ee9adac063f8337cc4a7a497a`。资产准备命令核验完整源码与权重哈希，模型源码保留原作者版权声明。

模型代码的 BSD-3-Clause 许可证保存在 [licenses/pytorch-cifar-models.BSD-3-Clause.txt](licenses/pytorch-cifar-models.BSD-3-Clause.txt)，离线资产中的上游源码目录也保留其 `LICENSE`。

归一化参数依据作者的训练配置，固定预处理配置提交为 `610e6523ab462351700aaf629e6c739a9a30e903`。本系统在模型包装器内部归一化，攻击边界仍定义在原始 `[0,1]` 像素空间。

## 数据来源

数据为 [CIFAR-10](https://www.cs.toronto.edu/~kriz/cifar.html)。使用其官方 Python 格式压缩包，资产命令核验官方 MD5 与固定完整 SHA256；备用下载地址提供同一个经核验的文件。数据和公开权重的来源信息记录在资产清单中。

所附编号清单复用原 1,000 张测试图片和相应分区，以保持研究对照一致。示例预测已经被用于探索，不应把这些图片再次称为从未看过的确认集。

## 原工作区记录

原工作区随附的 The AI Scientist Source Code License 原文保存在 [licenses/original-workspace-license.txt](licenses/original-workspace-license.txt)，作为来源记录保留。不同组件的许可证按各自原文保存，本次整理没有将它们统一改写为 MIT。

分享本包时请一并保留本文件、`licenses/`、模型源码中的版权声明，以及结果所用配置和数据来源。Python、PyTorch、torchvision、NumPy、SciPy、Matplotlib、Pillow 等依赖由各自项目提供，依赖环境通过 requirements 安装。
