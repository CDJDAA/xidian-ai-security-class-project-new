# 人工智能安全 · 对抗样本论文知识库

> 本知识库由 **`D:/work/smart_security/zips/人工智能安全日常汇报`** 目录下的「中文汇报 PPT + 对应论文 PDF」整理而成。
> 共 **9 组论文**，主题围绕**图像领域的对抗样本（adversarial examples）**，覆盖三个方向：
> **① 攻击（迁移攻击）→ ② 防御 → ③ 检测 / 感知理论**。

## 目录

1. [全局导读](#一全局导读)
2. [BSR（CVPR 2024，迁移攻击）](#二bsr-cvpr-2024)
3. [Checkpoints（CVPR 2025，迁移攻击）](#三checkpoints-cvpr-2025)
4. [LPAA（CVPR 2026，迁移攻击）](#四lpaa-cvpr-2026)
5. [PR（Discover Computing 2026，迁移攻击）](#五pr-discover-computing-2026)
6. [RaPA（CVPR 2026，定向迁移攻击）](#六rapa-cvpr-2026)
7. [AntiStyler（CVPR 2026，补丁防御）](#七antistyler-cvpr-2026)
8. [Doppelgangers / 双生图（CVPR 2025，感知理论）](#八doppelgangers-双生图-cvpr-2025)
9. [Perturbation Forgery / 扰动伪造（CVPR 2025，对抗检测）](#九perturbation-forgery-扰动伪造-cvpr-2025)
10. [TTC（CVPR 2025，测试时防御）](#十ttc-cvpr-2025)
11. [九篇对比与脉络](#十一九篇对比与脉络)
12. [统一术语表](#十二统一术语表)
13. [可继续追问的问题](#十三可继续追问的问题)

---

## 一、全局导读

### 1.1 九篇论文一览

| 论文 | 会议/期刊 | 研究方向 | 核心操作 | 变化发生在哪 |
|------|-----------|----------|----------|--------------|
| **BSR**（Boosting Adversarial Transferability by Block Shuffle and Rotation） | CVPR 2024 | 迁移攻击 | 分块 + 打乱 + 旋转图像 | 输入图像视图 |
| **Checkpoints**（Enhancing Adversarial Transferability with Checkpoints of a Single Model's Training） | CVPR 2025 | 迁移攻击 | 用同一模型多个训练存档集成 | 模型版本来源 |
| **LPAA**（Improving Adversarial Transferability with Local Perturbation Augmentation） | CVPR 2026 | 迁移攻击 | 随机保留部分扰动并增强 | 当前扰动 |
| **PR**（Transferable adversarial attacks on ViTs via Patches Restructuring） | Discover Computing 2026 | 迁移攻击 | 打乱 ViT 内部图块表示 | 模型内部图块表示 |
| **RaPA**（Enhancing Transferable Targeted Attacks via Random Parameter Pruning） | CVPR 2026 | 定向迁移攻击 | 随机屏蔽源模型部分参数 | 源模型参数 |
| **AntiStyler**（Defending Object Detection Against Adversarial Patch Attacks Using Style Removal） | CVPR 2026 | 补丁防御 | 风格移除 + 掩码遮挡 | 输入图像（检测任务） |
| **Doppelgangers**（Doppelgangers and Adversarial Vulnerability） | CVPR 2025 | 感知/理论 | 用感知拓扑刻画"人分不清" | 理论框架 |
| **Perturbation Forgery**（Detecting Adversarial Data Using Perturbation Forgery） | CVPR 2025 | 对抗检测 | 伪造扰动分布训练检测器 | 训练数据（检测任务） |
| **TTC**（CLIP is Strong Enough to Fight Back） | CVPR 2025 | 测试时防御 | 测试时反击（counterattack） | 输入图像（CLIP） |

### 1.2 三条主线

1. **攻击线（迁移攻击）**——BSR → Checkpoints → LPAA → PR → RaPA：都在缓解**对抗样本对源模型的"过度适配（overfitting to surrogate）"**。攻击在源模型上迭代，扰动逐渐利用源模型特有弱点，换模型就失效；五篇的解法都是"**引入多样性/随机性，减少对单一固定路径的依赖**"，区别只在多样性作用在哪个对象上。

2. **防御线**——AntiStyler（目标检测补丁防御）、TTC（CLIP 测试时防御）：从"接收图片的一方"出发，识别并抵消攻击。

3. **检测/感知线**——Perturbation Forgery（识别图片是否被改过）、Doppelgangers（从人眼感知角度重新审视"对抗样本"的定义与存在性）。

### 1.3 说明：本知识库的阅读约定

1. 每页解读都区分 **【直接写明】**（PPT/论文原文明确给出的内容）与 **【解释/推论】**（基于材料的补充说明），后者已标注，不可当作论文原话引用。
2. 图表只描述能从附件确认的信息；坐标轴数值、图中文字看不清的一律标注 **"无法从当前材料确认"**，不做猜测。
3. 所有英文缩写统一在第十二节解释并保留英文全称；正文首次出现时也会标注。
4. 实验数值均来自论文表格（Table）或 PPT 中的转载，非本知识库推算。

---
## 二、BSR（CVPR 2024）

**文件名**：`BSR_CVPR2024.pptx`（中文汇报，25 页）、`Wang_CVPR2024_BSR.pdf`（论文，11 页）

**论文信息**：Kunyu Wang, Xuanran He, Wenxuan Wang, Xiaosen Wang. *Boosting Adversarial Transferability by Block Shuffle and Rotation*. CVPR 2024, pp. 24336–24346. 代码 https://github.com/Trustworthy-AI-Group/BSR

**一句话**：把图像**分块、打乱、旋转**构造多个变换视图，再汇总梯度，提升对抗样本迁移性。

### 逐页解读（按 PPT 页码）

| PPT页 | 标题 | 核心结论 | 对应论文 |
|-------|------|----------|----------|
| 1 | 论文信息 | 论文主题：通过分块打乱与旋转提升对抗攻击迁移能力；作者、会议、页码 | 论文首页 |
| 2 | 方向介绍·基本概念 | 对抗样本 = 原图 x + 受限扰动 δ，诱导模型误分类（Goodfellow et al., ICLR 2015 为概念来源） | §3.1 |
| 3 | 噪声与攻击 | 对抗扰动与普通噪声的区别在于**构造目标**：对抗扰动针对模型/攻击目标设计，明确追求误分类 | —（概念整理） |
| 4 | 常见分类 | 攻击按「掌握信息（白盒/黑盒）」「希望结果（非定向/定向）」「作用场景（数字/物理）」分类；BSR 属数字、非定向、迁移攻击 | §2.1 |
| 5 | 评价方法 | 评价安全性需同时看：干净准确率、攻击成功率（ASR）、扰动与成本、防御评价 | §4 |
| 6 | 衔接论文 | 迁移攻击研究问题：只掌握源模型时，如何提升对未知目标模型的攻击效果 | §1 |
| 7 | 摘要解读 | 问题→观察（注意力热图不一致）→方法（分块打乱旋转汇总梯度）→证据（ImageNet 多模型+防御） | 论文 Abstract |
| 8 | 背景与问题 | "迁移性"= 源模型生成的对抗样本也能让其他模型误分类；与正常识别准确率是两个问题 | §1 |
| 9 | 威胁模型 | 攻击者知道源模型结构/参数/梯度；生成时不访问目标模型；成功条件=非定向误分类 | §1、§3.1 |
| 10 | 引言解读 | 白盒攻击强但迁移有限；动量、集成、输入变换是已有路线；本文切入点：单源模型 + 改变输入视图 | §1 |
| 11 | 必要基础 | FGSM：x_adv = x + ε·sign(∇ₓL(x,y))；I-FGSM 多次小步；MI-FGSM 累计历史梯度（动量） | §3.1，式(2)(3)(4) |
| 12 | 动机与图示 | Grad-CAM 热图：打乱图块会改变模型关注位置；据此假设"多种关注模式下优化扰动可改善迁移" | 论文 Fig.1，§3.2 |
| 13 | 方法总览 | 流程：构造视图（分块→打乱→旋转）→源模型求梯度→平均+动量→更新扰动（回到原布局） | §3.3 |
| 14 | 分块与打乱 | 随机划分为 n×n 块并打乱；实际可实现不等大随机分块 | §3.3 |
| 15 | 局部旋转 | 在 −τ~+τ 随机旋转局部图块（τ=24°）；超出边界裁掉、空隙补零 | §3.3 |
| 16 | 梯度平均 | g_avg = (1/N)Σᵢ grad_x L(Tᵢ(x), y)，N=20；平均后归一化+动量 | §3.3，式(6) |
| 17 | 容易误解处 | 内部变换视图 ≠ 最终对抗图；最终输出是原布局 + 受限扰动 | §3.3 |
| 18 | 实验设置 | ImageNet 验证集 1000 张；4 标准模型+3 对抗训练模型；ε=16/255，T=10，α=1.6/255；BSR：n=2，N=20，τ=24° | §4.1 |
| 19 | 主要结果一 | 源 Inc-v3 时，BSR 对 Inc-v4/IncRes-v2/Res-101 分别 96.2%/94.7%/90.5%，均高于 Admix（+14.0/+13.6/+16.7 pp） | Table 1 |
| 20 | 主要结果二 | 对抗训练模型上 BSR 也有提升（如 Inc-v3 ens3 55.0% vs Admix 38.7%），但不同模型成功率差别大 | Table 1 |
| 21 | 兼容性结果 | BSR 可与 SIM 等组合（BSR-SIM 在 Inc-v4 达 99.4%） | Table 1、2 |
| 22 | 组件作用 | 消融：BS（只打乱）、BR（只旋转）均改善迁移，组合 BSR 最好 | Fig.3，§4.6 |
| 23 | 参数与开销 | n=2 适中；N 增大更稳但更贵；τ=24° 适中；课程复现可只测 N=5/10/20 | Fig.4，§4.6 |
| 24 | 局限与讨论 | 计算开销大；热图观察≠鲁棒性证明；结论限于 ImageNet 分类 | §5 |
| 25 | 参考资料 | 论文 arXiv、代码仓库 | — |

### 方法与公式（论文 §3）

- **威胁模型**（§3.1）：攻击者生成 x_adv，使 ‖x_adv − x‖ₚ ≤ ε 且 f(x_adv;θ) ≠ f(x;θ)=y。本文用 ℓ∞ 距离。
- **基础攻击**：
  - FGSM（式 2）：x_adv = x + ε·sign(∇ₓJ(x,y;θ))
  - I-FGSM（式 3）：x_adv^t = x_adv^{t−1} + α·sign(∇ₓJ(x_adv^{t−1},y;θ))
  - MI-FGSM（式 4）：引入动量 g_t = μ·g_{t−1} + ∇J/‖∇J‖₁
- **BSR 核心**（§3.3）：变换 T(x,n,τ) 随机分块打乱并旋转；平均梯度（式 6）：
  ḡ = (1/N) Σᵢ ∇_{x_adv} J(T(x_adv,n,τ), y; θ)
  再按式(5)动量更新 x_adv^t = x_adv^{t−1} + α·sign(g_t)。

### 关键缩写（BSR 论文）

- **BSR** = Block Shuffle and Rotation（分块打乱与旋转）
- **FGSM** = Fast Gradient Sign Method（快速梯度符号法）
- **I-FGSM** = Iterative FGSM（迭代版）
- **MI-FGSM** = Momentum Iterative FGSM（动量迭代版）
- **DIM** = Diverse Input Method（多样性输入法）；**TIM** = Translation-Invariant Method（平移不变法）；**SIM** = Scale-Invariant Method（尺度不变法）；**Admix**、**PAM** = Path-Augmented Method（路径增强法）
- **Grad-CAM** = Gradient-weighted Class Activation Mapping（梯度加权类激活映射），可视化注意力
- **RLFAT** = Robust Local Features for Adversarial Training（鲁棒局部特征对抗训练），BSR 与其区分见 §3.4

### 主要实验结论（§4）

- 单源模型（Inc-v3）设置下，BSR 在标准训练模型上平均 ASR **93.8%**，超 Admix 至少 6.5%；对抗训练模型上平均 **56.2%**，超 PAM 11.0%。
- 与已有输入变换组合，ASR 提升 16.7%~52.0%（Table 2）。
- 集成设置下，BSR-SI-TI-DIM 在对抗训练模型上平均 98.4%（Table 3）。
- 防御评估中，BSR-SI-TI-DIM 平均 94.1%，超过 PAM-TI-DIM 2.5%（Table 4）。

### 局限性（§5 + PPT 24）

1. 每轮需处理 N=20 个变换视图，计算开销大。
2. 注意力热图是解释性工具，不能单独证明"热图一致"是迁移提升的唯一原因。
3. 证据主要来自 ImageNet 分类和特定模型，未覆盖检测、物理攻击等场景。

---

---

## 三、Checkpoints（CVPR 2025）

**文件名**：`Checkpoints_CVPR2025_中文汇报.pptx`（25 页）、`Checkpoints_CVPR2025.pdf`（10 页）

**论文信息**：Shixin Li, Chaoxiang He, Xiaojing Ma, Bin Benjamin Zhu, Shuo Wang, Hongsheng Hu, Dongmei Zhang, Linchen Yu. *Enhancing Adversarial Transferability with Checkpoints of a Single Model's Training*. CVPR 2025, pp. 20685–20694.

**一句话**：不训练多个异构模型，而用**同一个模型训练轨迹上的多个检查点（checkpoint）**做集成，提升迁移性。

### 逐页解读（按 PPT 页码）

| PPT页 | 标题 | 核心结论 | 对应论文 |
|-------|------|----------|----------|
| 1 | 论文信息 | 一个模型的多个训练存档也能帮助攻击迁移；CVPR 2025 主会，CCF A 类 | 论文首页 |
| 2 | 方向回顾 | 对抗样本=有意让模型认错的输入；本文研究非定向攻击 | §2–3 |
| 3 | 方向回顾 | 迁移=同一张图也让另一个模型认错；源模型生成阶段可用，目标模型不用于生成 | §2–3 |
| 4 | 和前文的联系 | 与 RaPA 衔接：RaPA 临时屏蔽参数得到变体，本文用训练过程实际保存的版本 | §4 |
| 5 | 问题背景 | 传统集成用不同结构模型；作者问：同一模型的多个存档能否提供有用变化 | §2.1–2.2 |
| 6 | 核心概念 | checkpoint=训练中保存的参数快照；网络结构相同，参数/判断方式不同 | §3 |
| 7 | 原文图解 | 传统集成（多结构）vs 本文（同一 ResNet-18 多存档），最终都生成一张对抗图 | Fig.1 |
| 8 | 方法动机 | 模型学到任务规律 + 训练数据特有细节；假设"较少依赖数据特有细节的存档更有助迁移" | §4 |
| 9 | 方法第一步 | 先筛掉验证准确率低于阈值 α 的存档（"至少得会做题"） | §4.3 |
| 10 | 方法第二步 | accuracy gap = 训练准确率 − 验证准确率；差距小≈过拟合少，优先入选 | §4.1–4.2 |
| 11 | 方法第三步 | 按重要性分数选存档，累计重要性达 K% 即止；入选后平均各版本梯度 | §4.2–4.3 |
| 12 | 选择依据 | Fig.2：蓝线累计重要性、红线平均成功率；红线先升后降（加不合适存档会冲淡方向） | Fig.2 |
| 13 | 方法总览 | 三步：得多个版本→筛/选→综合梯度更新同一张图 | §3–4 |
| 14 | 实验设置 | ImageNet-compatible + CIFAR-10；I-FGSM；ε=16/255，T=10 | §5.1 |
| 15 | 实验结果 | 同类架构中存档集成强：ResNet-18 源，CNN 目标 89.1%（vs LGV 85.2%） | Table 1 |
| 16 | 实验结果 | 反例：CNN→ViT 单源仍落后（ResNet-18 源 ViT 目标 33.3% < Ens 37.6%）；加 ViT-Tiny 源后 61.8% | Table 1 |
| 17 | 实验结果 | CIFAR-10：同样 40 版本时本文 99.9%，超 Ens+（40 版）1.7 pp | Table 8 |
| 18 | 实验结果 | 选法对比：按重要性选（89.1%/33.3%）> Uniform（80.8%/27.8%）> Random（68.5%/20.2%） | Table 6 |
| 19 | 实验结果 | 可组合：I-FGSM 89.1% → MI-FGSM 95.2% → DIM-FGSM 97.4%（CNN 目标平均） | Table 5 |
| 20 | 实验结果 | 少用存档省内存但降效果：每轮 4 存档时 82.1%（CNN）/26.8%（ViT） | Table 1、7 |
| 21 | 补充实验 | 数据重叠/不重叠/分布不同 三组：99.9%/98.4%/98.2% | Table 4 |
| 22 | 实验结果 | 带防御目标：四目标平均本文 90.3% 最高；但 GAL 列 AdaEA 略高 | Table 3 |
| 23 | 讨论 | 强项+限制+边界（见下"局限性"） | §5–6 |
| 24 | 总结 | 三句话：存档从哪来、怎么挑、何时有效 | §4–6 |
| 25 | 参考资料 | 术语：checkpoint/ensemble/accuracy gap/ASR | — |

### 方法与公式（论文 §4）

- **两个核心概念**（§4）：训练中模型学到两类知识——**task-intrinsic**（任务内在，可跨模型迁移）与 **task-irrelevant**（任务无关，绑定特定数据/结构，阻碍迁移）。
- **准确率差距**（式 1）：accG_t = accT_t − accV_t（训练准确率 − 验证准确率），作为过拟合指标。
- **检查点重要性**（式 2）：p_t = e^{−k·accG_t} / Σ_{j=1}^N e^{−k·accG_j}，差距越小权重越高（k 为缩放因子）。
- **选择策略**（式 3）：先剔除验证准确率 < α 的存档，再按重要性降序选，直到累计重要性达 K%。论文设 k=1，K=98%，α=60%×最终性能。
- **算法 1**：多轮集成攻击——每轮对选中检查点求梯度取平均，再 sign 更新并 clip 到 ε 球内。

### 关键缩写（Checkpoints 论文）

- **ASR** = Attack Success Rate（攻击成功率）
- **LGV** = Large Geometric Vicinity（大几何邻域，一种单模型多变体集成方法）
- **AdaEA** = Adaptive Ensemble Attack（自适应集成攻击）
- **Ens** = Ensemble（集成，指 Liu et al. 的多模型集成攻击）
- **I-FGSM / MI-FGSM / DIM-FGSM** 见第八节
- **ADP / GAL / DVERGE**：三种集成防御（ens3-RN-20 的多样性训练方案）
- **SVRE** = Stochastic Variance Reduced Ensemble（随机方差缩减集成）

### 主要实验结论（§5）

- 同类架构（CNN→CNN、ViT→ViT）迁移性强；跨架构（CNN↔ViT）迁移弱，但组合异构源可显著提升。
- ImageNet：ResNet-18 源，CNN 目标平均 89.1%（超 LGV 3.9%，超 Ens/AdaEA 约 37%）；ViT 目标 33.3%。
- CIFAR-10：本文 99.9%，超 Ens/AdaEA/LGV 分别 8.2%/7.0%/37.6%。
- 防御目标：平均 90.3%，超 Ens/AdaEA/LGV 5.5%/5.1%/3.6%。
- 实用场景：用 CIFAR-10 仅 10%（5000 张）训练源模型，平均 ASR 仍 98.4%。

### 局限性（PPT 23 + 论文 §5–6）

1. 只有最终权重、缺少中间存档时无法使用。
2. 同时用多个版本增加计算和内存开销（虽可用"垂直集成"每轮只取 4 个缓解）。
3. 单源跨架构不总占优；accuracy gap 只是过拟合的线索，非严格证明。
4. 结论限于论文所测图像分类任务。

---

---

## 四、LPAA（CVPR 2026）

**文件名**：`LPAA_CVPR2026_中文汇报.pptx`（27 页）、`LPAA_CVPR2026.pdf`（11 页）

**论文信息**：Jian-Xun Mi, Xuanhui Zhong, Weisheng Li（重庆邮电大学）. *Improving Adversarial Transferability with Local Perturbation Augmentation*. CVPR 2026, pp. 20639–20649.

**一句话**：每轮**随机保留部分扰动并增强**，构造多个局部子空间汇总梯度，加上**两阶段扰动初始化**，提升迁移性。

### 逐页解读（按 PPT 页码）

| PPT页 | 标题 | 核心结论 | 对应论文 |
|-------|------|----------|----------|
| 1 | 论文信息 | 从"完整扰动一条路径"到"多个局部扰动共同方向"；CVPR 2026，重庆邮电大学 | 论文首页 |
| 2 | 方向介绍 | 对抗样本=有目的地修改输入；本文研究数字图像小扰动、非定向攻击 | §1–3 |
| 3 | 方向介绍 | 迁移=源模型生成、目标模型误分类；提高跨模型效果是研究目标 | §1–3 |
| 4 | 摘要解读 | 问题（迭代过度适配源模型局部梯度）+ 设计一 LPA + 设计二 PI + 证据 | Abstract |
| 5 | 研究动机 | 迭代攻击过度利用源模型特有弱点→换模型失效；LPAA 让每轮参考多个局部扰动视角 | §1–3 |
| 6 | 基础方法 | 扰动更新 δ_new = δ_old + α×sign(更新方向)；动量累计历史方向 | §3.1，式(1) |
| 7 | 相关工作 | 已有路线：方向稳定（MI-FGSM）、邻域采样（GRA、PGN）、输入变换（DIM/SIM/Admix）；本文关注扰动本身 | §2 |
| 8 | 方法总览 | PI 准备起点 → LPA（掩码×扰动×增强）→ 平均+动量 → 更新扰动 | §3、Algorithm 1 |
| 9 | 随机掩码 | 掩码 M 与扰动同尺寸，0/1；p=0.95 即平均保留约 5% 扰动分量 | §3.2，式(3)(4) |
| 10 | 扰动增强 | x_sample = x + β×(δ⊙M)，β=35 放大保留分量（只影响求梯度位置，不放最终预算） | §3.2，式(5)(6) |
| 11 | 梯度汇总 | 每轮 N=20 个子空间求梯度取平均 | §3.2 |
| 12 | 方法图解 | 二维示意：(a)直接更新 (b)(c)只保留X/Y方向 (d)汇总；高维对应随机选像素/通道 | Fig.2 |
| 13 | 扰动初始化 | δ=0 时 LPA 无效；两阶段 PI：GMI PI（全局动量预攻方向）+ LPA PI（再增强匹配） | §3.3，式(7)(8) |
| 14 | 算法细节 | PI 得初始化扰动→算第一次梯度后清零→正式更新；主攻 10 轮 | Algorithm 1 |
| 15 | 方法比较 | 与 BSR 对比：BSR 处理输入图像布局，LPAA 处理扰动部分维度 | §3 |
| 16 | 直观证据 | Grad-CAM 例子：GRA+LPAA、PGN+LPAA、LPAA 导致误分类，单 GRA/PGN 没有 | Fig.1 |
| 17 | 实验设置 | ImageNet/ILSVRC 2012 验证集 1000 张；5 CNN+6 ViT；T=10，ε=16/255，α=1.6/255，μ=1；N=20，p=0.95，β=35 | §4.1 |
| 18 | 主要结果一 | 源 RN-50，CNN 目标上 LPAA 更强（如 CNX-T 84.6% vs PGN 80.9%，+3.7 pp） | Table 1 |
| 19 | 主要结果二 | 跨架构也提升：RN-50→ViT-B 58.3%（+4.1）、ViT-B→RN-50 85.2%（+11.0）等 | Table 1 |
| 20 | 主要结果三 | 防御上 LPAA 提高：IncRes-v2 ens 77.4%（+7.3 pp vs PGN）等 | Table 2 |
| 21 | 兼容性结果 | 与 DIM/TIM/SIM/Admix 组合大幅提升（如 DIM 22.1%→LPAA+DIM 72.8%） | Table 3 |
| 22 | 组件作用 | +PI、+PI+LPA 通常都提升；但 VMI-FGSM 加 LPA 后 ViT-B/PiT-B 略降 | Table 4 |
| 23 | 消融实验 | 随机噪声初始化无提升（64.5% vs 无初始化 64.6%）；GMI PI+LPA PI 最佳 87.2%（CNN） | Table 5 |
| 24 | 参数分析 | p 与 β 联合作用；p=0.99 时效果下降；最终 p=0.95、β=35 | Fig.4、§4.5.2 |
| 25 | 局限与讨论 | 计算成本（约 200 次梯度评估/10轮）；参数依赖；限于 ImageNet 分类 | §3–4 |
| 26 | 总结 | 局部扰动多视角 + 有用初始化改善迁移 | §3–5 |
| 27 | 参考资料 | 缩写表：LPAA/LPA、PI、ASR、CNN/ViT/ATM | — |

### 方法与公式（论文 §3）

- **问题建模**（式 1）：I-FGSM 迭代 δ_t = δ_{t−1} + α·sign(∇ₓ L(f_θ(x+δ_{t−1}), y))，δ_0=0，α=ε/T。
- **LPA 核心**（式 3–6）：
  - 掩码：u_{t−1} = sign(g(x + δ_{t−1} ⊙ M_{t−1}))，M 元素以概率 p 取 0。
  - 平均梯度（式 4/5）：ḡ = (1/N) Σᵢ g_{i−1}(x + δ_{t−1} ⊙ M_{i−1} · β)，β 为增强系数。
  - 更新（式 6）：δ_t = δ_{t−1} + α·sign(平均梯度)。
- **PI 初始化**（式 7–8）：δ_M = Π_{[−ηα,ηα]}(M(x))（GMI PI），再 δ_0 = Π(I(x+δ_M))（LPA PI）；初始化只作方向先验，后续独立更新。
- 关键参数：T=10、ε=16/255、α=1.6/255、μ=1、N=20、p=0.95、β=35、LPA PI 用 T=5、α=3.2/255、η=3。

### 关键缩写（LPAA 论文）

- **LPAA** = Local Perturbation Augmentation Attack（局部扰动增强攻击）
- **LPA** = Local Perturbation Augmentation（局部扰动增强，LPAA 的核心模块）
- **PI** = Perturbation Initialization（扰动初始化）
- **GMI** = Global Momentum Initialization（全局动量初始化）
- **GRA** = Gradient Relevance Attack（梯度相关性攻击）；**PGN** = 通过梯度范数相关约束找平坦局部高损失区域（Penalizing Gradient Norm）
- **GAA** = Gradient Aggregation Attack（梯度聚合攻击）；**VMI-FGSM** = Variance tuning MI-FGSM（方差调谐）
- **ANDA / MuMoDIG / SIA** 见 §2 与第八节

### 主要实验结论（§4）

- 源 RNX-50 时平均 ASR **86.5%**，超第二 PGN 4.3%；源 ViT-B 时 **91.5%**，超第二 SIA 5.7%（Table 1）。
- 防御：源 RN-50 平均 76.6%，超 PGN 70.9%（Table 2）。
- 与输入变换组合平均提升近 50%（Table 3）；PI 使现有方法整体提升约 7.75%，LPA 再提约 3.2%（Table 4）。
- 初始化消融：GMI PI + LPA PI 最佳（CNN 87.2% / ViT 72.7% / ATM 79.7%）。

### 局限性（PPT 25 + 论文）

1. 每轮 20 个采样梯度，10 轮约 200 次梯度评估 + 初始化开销，计算成本高。
2. 初始化、屏蔽比例 p、增强系数 β 都影响结果，论文参数非对所有模型最优。
3. 证据主要来自 ImageNet 分类与数字扰动，未覆盖物理环境、目标检测等。

---


---

## 五、PR（Discover Computing 2026）

**文件名**：`PR_2026_中文汇报.pptx`（26 页）、`PR_2026.pdf`（21 页）

**论文信息**：Yuhang Zhao, Huipeng Zhou, Qing Fan, Hongyu Xie, Zijie Pan, Yajie Wang, Yu-An Tan, Zuobin Ying, Wanlei Zhou. *Transferable adversarial attacks on vision transformers via Patches Restructuring*. Discover Computing, 29, 824 (2026). DOI: 10.1007/s10791-026-10735-4.

**一句话**：在 ViT 源模型的注意力计算前，**按概率随机打乱内部图块（patch token）表示**，提升对抗样本迁移性。

### 逐页解读（按 PPT 页码）

| PPT页 | 标题 | 核心结论 | 对应论文 |
|-------|------|----------|----------|
| 1 | 论文信息 | 把"打乱图块"的思路放进模型内部；2026 年 10 月 28 日 | 论文首页 |
| 2 | 基础回顾 | 对抗样本=有目的让模型认错；非定向攻击 | §1–3 |
| 3 | 基础回顾 | 迁移性：源模型 A 生成、目标模型 B 认错；与 BSR、LPAA 同目标 | §1–3 |
| 4 | 衔接 BSR | BSR 打乱输入图片视图；PR 把变化放进模型内部 | BSR 方法；PR §3 |
| 5 | 新增概念 | ViT 把图片分块成 patch token（图块表示） | §2.1、§3.1 |
| 6 | 直观示意 | 图片区域 → 内部图块表示；PR 操作的是右边这串表示 | §3 |
| 7 | 方法解释 | 注意力让图块互相参考；攻击可能过度依赖源模型固定图块关系 | §1、§3 |
| 8 | 方法解释 | PR=Patches Restructuring；注意力前按概率打乱图块表示 | §3.3 |
| 9 | 直观示意 | 一次重排：A B C D → C A D B；保留 class token | §3.3 |
| 10 | 方法解释 | 概率 P 是触发开关的概率（如 0.3=30%），非"只打乱 30% 图块" | §3.3、§4.7 |
| 11 | 方法动机 | 随机重排引入变化，减轻局部图块过度适配（作者解释） | §1、§3 |
| 12 | 方法流程 | 重排求方向 → 回到原图更新扰动 | §3.3 |
| 13 | 易错点 | 内部重排 ≠ 最终图片；攻击仍修改输入像素 | §3.3 |
| 14 | 实验证据 | 与 BSR 比较：操作相似、发生位置不同（图像视图 vs 内部表示） | BSR + PR |
| 15 | 实验准备 | MIM（动量）、DIM（输入多样性）、TIM（平移）、MITIDIM（组合） | §2.2、§4.1.3 |
| 16 | 实验设置 | ImageNet 验证集 1000 张；8 ViT + 4 CNN + 4 MLP + 4 防御；50 轮；ε=16 | §4.1 |
| 17 | 主要结果一 | T2T-vit-24 → ViT-B/16：MITIDIM 25.40% → +PR 42.50%（+17.10 pp） | Table 1、§4.3.1 |
| 18 | 主要结果二 | T2T-vit-24 → ResNet50：45.10% → 79.50%（+34.40 pp，跨架构） | Table 2、§4.3.2 |
| 19 | 主要结果三 | T2T-vit-24 → MixerMLP-L/16：23.70% → 52.20%（+28.50 pp） | Table 2、§4.3.2 |
| 20 | 组合结果 | 可与 SE、PNA 组合；但非每种组合都提升（如 DIM+PNA 对 Swin-L 下降） | §4.4 |
| 21 | 参数分析 | 概率 P 先升后降；0.15–0.5 适中；不同 ViT 敏感度不同 | §4.7、Fig.6 |
| 22 | 证据阅读 | 扰动图/特征图/热图是机制线索，非因果证明 | §4.2、§4.6–4.7 |
| 23 | 评价补充 | 用 MS-SSIM 衡量图像质量；与 ASR 是两回事 | §4.1.5、§4.6 |
| 24 | 局限 | 概率需适中；主要针对 ViT；随机性带来波动 | §5 |
| 25 | 总结 | 把"打乱"思路用在模型内部 | §3–6 |
| 26 | 参考资料 | PR/ViT/patch token/ASR 术语 | — |

### 方法与公式（论文 §3）

- **ViT 分块**（§3.1）：ViT 把图片切分为 image patches，映射为 embedded patch tokens。
- **注意力机制**（§3.2）：多头自注意力 Q/K/V，注意力图 A* = softmax(QKᵀ/√d_k)（式 2）。
- **PR 核心**（§3.3）：对第 l 个块的 token 序列 O_{l−1} = [o_cls, o_1, …, o_N]，以概率 P 随机打乱 patch token 顺序（s_l = Shuffle(1,…,N)），得到 Ō；class token 保持不变。P ∈ [0,1]，每层注意力判断一次。
- 关键点：PR 不改位置编码、层归一化、MLP、残差连接，只改变 patch token 参与注意力计算的顺序。

### 关键缩写（PR 论文）

- **PR** = Patches Restructuring（图块重排）
- **ViT** = Vision Transformer（视觉 Transformer）
- **MIM** = Momentum Iterative Method（动量迭代，即 MI-FGSM 类）；**DIM** = Diverse Input Method；**TIM** = Translation-Invariant Method；**MITIDIM** = MIM+TIM+DIM 组合
- **SE** = Self-Ensemble（自集成）；**PNA** = Pay No Attention（跳过注意力梯度）；**TR** = Token Refine
- **MS-SSIM** = Multi-Scale Structural Similarity Index（多尺度结构相似度，衡量图像质量）

### 主要实验结论（§4）

- 源 T2T-vit-24：MITIDIM+PR 对 ViT-B/16 42.50%、ResNet50 79.50%、MixerMLP-L/16 52.20%，均大幅超基线。
- 跨 ViT/CNN/MLP 均改善（Table 1、2）；对防御模型同样有效（Table 4，如 Adv-EfficientNetb0 95.80%）。
- 组合 SE/PNA 多数提升，但存在个别负面组合（DIM+PNA 对 Swin-L）。

### 局限性（PPT 24 + §5）

1. 重排概率 P 需适中，且主要针对 ViT 源模型。
2. 主要验证数字图像分类，未覆盖物理拍摄、目标检测等。
3. 随机重排带来多次运行波动，作者未做系统性统计评估。

---

## 六、RaPA（CVPR 2026）

**文件名**：`RaPA_CVPR2026_中文汇报.pptx`（28 页）、`RaPA_CVPR2026.pdf`（11 页）

**论文信息**：Tongrui Su, Qingbin Li, Shengyu Zhu, Wei Chen, Xueqi Cheng（中国科学院计算技术研究所/中国科学院大学）. *RaPA: Enhancing Transferable Targeted Attacks via Random Parameter Pruning*. CVPR 2026, pp. 6538–6548. 代码 https://github.com/molarsu/RaPA.

**一句话**：**随机屏蔽源模型部分参数**（DropConnect 式掩码）构造多个临时变体，提升**定向**对抗攻击迁移性。

### 逐页解读（按 PPT 页码）

| PPT页 | 标题 | 核心结论 | 对应论文 |
|-------|------|----------|----------|
| 1 | 论文信息 | 临时屏蔽少量参数，减少攻击对固定连接的依赖 | 论文首页 |
| 2 | 方向介绍 | 对抗样本=有目的修改输入；RaPA 研究定向攻击 | §1–3 |
| 3 | 关键概念 | 定向攻击：必须错成指定类别才算成功 | §1、§2.1 |
| 4 | 威胁模型 | 迁移攻击：源模型生成、目标模型测试；"目标模型"≠"目标类别" | §1–3 |
| 5 | 摘要解读 | 参数依赖过强 → 随机剪枝减轻依赖 | Abstract |
| 6 | 研究动机 | 攻击可能只利用源模型少数特有弱点 | §1、§3.1 |
| 7 | 动机证据 | 剪掉最高 0.5% 重要参数，攻击明显失效（BSR 98.5%→36.7%） | Table 1 |
| 8 | 设计选择 | 准确评估重要性需二阶导数、开销大；随机删小部分更平衡 | §3.1–3.2 |
| 9 | 参数掩码 | 参数乘 0/1 掩码，临时关闭部分连接 | §3.2，式(5)(6) |
| 10 | 作用位置 | 主要处理线性层和归一化层；卷积层默认不处理 | §3.2、§4.1 |
| 11 | 方法总览 | 多个随机模型变体共同决定一次图像更新（主实验 S=5） | Algorithm 1 |
| 12 | 原文图解 | 同一模型提供多种参数配置（FC/BN 为处理对象） | Fig.1 |
| 13 | 方法直觉 | 自集成（self-ensemble）：一张图适应多种变体 | §3.3 |
| 14 | 理论直觉 | 二阶泰勒展开，随机剪枝≈加参数重要性正则项 | §3.2，式(4) |
| 15 | 机制证据 | Gini 系数越低越均匀；RaPA 依赖更均匀 | Table 2 |
| 16 | 方法比较 | 与 BSR/LPAA 衔接：随机变化作用在不同对象 | §3 |
| 17 | 实验设置 | ImageNet-compatible（NIPS 2017）；定向攻击，Logit 损失；ε=16/255；T=1000，S=5 | §4.1 |
| 18 | 主要结果一 | CNN→Transformer：RN50 源平均 45.0%（FTM 33.3%），DN121 源 40.3% | Table 3 |
| 19 | 主要结果二 | 逐个目标看提升，但 CLIP 上仍只有 15.6% | Table 3 |
| 20 | 主要结果三 | 其他迁移方向也更强（Incv3→VGG16 41.9% 等） | Table 4 |
| 21 | 防御评估 | ensIR 43.2%、HGD 25.7%；但 Diffpure 仅 4.0% | Table 6 |
| 22 | 消融实验 | 仅 FC 41.1% 低；BN+FC 72.4% 最好；加卷积 69.2% | Table 5 |
| 23 | 参数分析 | 剪枝概率 p（屏蔽概率）：RN50 0.05、DN121 0.04、Incv3 0.02、ViT 0.01 | §4.1、§4.3 |
| 24 | 计算量分析 | 更多迭代和变体带来收益，但增长趋缓 | Fig.2 |
| 25 | 计算成本 | T×S：主实验约 5000 次梯度评估；无需训练≠无成本 | Fig.3、§4.3 |
| 26 | 讨论与局限 | 操作简单、解释有边界 | §3–4 |
| 27 | 总结 | 让定向攻击少依赖固定连接 | §3–5 |
| 28 | 参考资料 | 缩写表：RaPA/ASR/FC/BN/LN/T/S/p | — |

### 方法与公式（论文 §3）

- **参数重要性**（式 3，OBD 框架）：I(θᵢ) = (∂²L/∂θᵢ²) × θᵢ²，衡量参数对损失的贡献。
- **期望损失的二阶泰勒近似**（式 4）：
  E_M[L(f(x_adv; M⊙θ))] ≈ L(f(x_adv;θ)) + [p(1−p)/2] Σᵢ (∂²L/∂θᵢ²) θᵢ²
  ——即原始损失 + 参数重要性惩罚项（importance-equalization regularizer）。
- **掩码**（式 5、6）：M_w ∼ Bernoulli(1−p_w)、M_b ∼ Bernoulli(1−p_b)；W_M = M_w ⊙ W、b_M = M_b ⊙ b。p 为屏蔽概率。
- **算法 1**：每轮对选定层（线性层 + 归一化层）重新采样掩码，生成 S 个变体，求梯度取平均，用 MI-FGSM 类方法更新并投影到 ε 球内。

### 关键缩写（RaPA 论文）

- **RaPA** = Random Parameter Pruning Attack（随机参数剪枝攻击）
- **DropConnect**：对连接参数施加随机掩码的机制
- **OBD** = Optimal Brain Damage（最优脑损伤，参数重要性度量框架）
- **Gini coefficient**（基尼系数）：衡量参数重要性分布的不均匀程度
- **FC / BN / LN** = 全连接层 / 批归一化 / 层归一化
- **DI / RDI / SI / SIA / ODI / Admix / BSR / CFM / FTM / MUP / DWP / SE-ViT**：见术语表
- **MI-TI** = Momentum + Translation-Invariant 组合

### 主要实验结论（§4）

- CNN→Transformer（更难的定向迁移）：RN50 源平均 ASR 45.0%（超 FTM 11.7pp），DN121 源 40.3%（超 17.5pp）（Table 3）。
- 十个 CNN 目标：Incv3 源 VGG16 41.9%（+14.6）、MBv2 48.5%（+20.7）；ViT 源平均 51.2%（Table 4）。
- 防御：ensIR 43.2%（超第二 29.4pp）、HGD 25.7%（超 10.5pp）；但 Diffpure 仅 4.0%（Table 6）。
- 与训练型方法 DSM/SASD-WS 组合：DSM 20.6%→DSM-RaPA 58.3%（Table 7）。

### 局限性（PPT 26 + 论文）

1. 二阶展开是近似解释，不能独立证明所有情况有效；模型变体非任意独立模型。
2. 证据主要来自图像分类、指定预算和较高计算量（T=1000）。
3. 对物理场景、其他任务、不同预算需另行验证。

---

---

## 七、AntiStyler（CVPR 2026）

**文件名**：`AntiStyler_CVPR2026_中文汇报.pptx`（28 页）、`AntiStyler_CVPR2026.pdf`（10 页）

**论文信息**：Idan Yankelev, Edita Grolman, Yarin Yerushalmi Levi, Amit Giloni, Omer Hofman, Toshiya Shimizu, Yuval Elovici, Asaf Shabtai（Ben-Gurion University / Fujitsu）. *AntiStyler: Defending Object Detection Models Against Adversarial Patch Attacks Using Style Removal*. CVPR 2026, pp. 27936–27945. 代码 https://github.com/IdanYankelev/AntiStyler.

**一句话**：把风格迁移（style transfer）改造为**风格移除（style removal）**，定位并遮挡目标检测中的对抗补丁。

> 注：本篇属于**防御**方向，保护对象是**目标检测（object detection, OD）**模型，与前面五篇"图像分类迁移攻击"不同。

### 逐页解读（按 PPT 页码）

| PPT页 | 标题 | 核心结论 | 对应论文 |
|-------|------|----------|----------|
| 1 | 论文信息 | 找出异常纹理区域、遮住补丁、保留正常内容 | 论文首页 |
| 2 | 方向介绍 | 目标检测需定位+分类；对抗补丁可导致漏检/误检/错分类 | §1 |
| 3 | 方向介绍 | 对抗补丁=局部可见图案；约束涉及面积/位置/可打印性，不能沿用微扰预算比较 | §1、§5.1 |
| 4 | 研究问题 | 防御需同时回答：攻击下能否恢复、正常图是否误伤、运行时延迟 | §1 |
| 5 | 摘要解读 | 利用异常风格定位补丁→遮挡；数字/打印/物理/自适应攻击评价 | 摘要、§4–5 |
| 6 | 直观示例 | 正常图少改变、攻击图遮住可疑区域 | Fig.1 |
| 7 | 方法解释 | 处理前后差异可暴露异常区域；选"随机风格移除"作探测 | §1、§4、§6 |
| 8 | 方法解释 | 内容与纹理可分别描述；用预训练 CNN 特征相关性描述风格 | §2 |
| 9 | 方法解释 | Gram 矩阵记录特征共同出现程度，衡量纹理统计差异 | §2，式(1)–(3) |
| 10 | 核心方法 | 最小化 L_SR = α·内容损失 − β·风格损失（负号=增大与随机风格差异） | §4，式(5) |
| 11 | 方法总览 | 四阶段：移除风格→提取差异→清理掩码→遮挡原图 | Fig.2 |
| 12 | 方法解释 | 第一步：加随机像素边框，保护正常图片 | §4.2 |
| 13 | 方法解释 | 第二步：阈值化生成初始掩码（差异 ≥ τ×最大差异） | §4.3，式(6)–(8) |
| 14 | 方法解释 | 第三步：空间滤波（膨胀→腐蚀→平滑阈值→再膨胀） | §4.4 |
| 15 | 方法解释 | 第四步：原图×反向掩码遮挡，而非输出重绘图 | §4.4、§5.3、§6 |
| 16 | 方法解释 | 无需训练=用预训练 VGG-19，不需用补丁重训；内容:风格权重 1:1000 | §5.1 |
| 17 | 实验证据 | 数字（COCO、INRIA）+物理（APRICOT、Superstore）；Faster R-CNN、DETR；mAP@IoU=0.5 | §5.1–5.2 |
| 18 | 实验证据 | Faster R-CNN/Google 攻击：受攻 mAP 16.6→32.5（+15.9 pp），正常保持 51.6 | Table 1 |
| 19 | 实验证据 | 不同攻击下正常表现"基本保持"（DPatch 49.4→48.9 略降） | Table 1 |
| 20 | 实验证据 | DETR：三列均提升，但 M-PGD/DPatch 上非每列最好 | Table 1 |
| 21 | 实验证据 | 速度约 10–12 FPS（92.7ms，RTX 3090），远快于 PAD/DIFFender | Table 1 |
| 22 | 实验证据 | 消融：不加随机边框 UP 正常 mAP 38.8（明显降）；完整 51.6 | Table 3 |
| 23 | 实验证据 | 自然补丁：P2 上接近 PAD，P3 上差距大（随机纹理线索并非对所有外观有效） | Table 4 |
| 24 | 实验证据 | 自适应攻击（黑/灰/白盒）三设置均改善 mAP，白盒 +5.2 pp | §5.4、Table 5 |
| 25 | 物理场景 | APRICOT/Faster R-CNN：ASR 无防御 28.26% → AntiStyler 7.24%（PAD 2.89% 更低） | Fig.4 |
| 26 | 局限与讨论 | 遮住补丁也可能遮住有用内容；误遮挡与漏检需权衡 | §6 |
| 27 | 总结 | 风格移除找线索 + 掩码完成防御 | §4–7 |
| 28 | 参考资料 | 术语：OD/ST/SR/mAP/ASR/FPS | — |

### 方法与公式（论文 §2、§4）

- **风格迁移基础**（§2）：
  - 内容损失（式 1）：L_C(X_O, X_C) = Σ_{l∈CL} MSE(F_l(X_O), F_l(X_C))
  - Gram 矩阵（式 2）：G^l_{i,j}(X) = Σ_k F^l_{i,k}(X)·F^l_{j,k}(X)
  - 风格损失（式 3）：L_S(X_O, X_S) = Σ_{l∈SL} MSE(G^l(X_O), G^l(X_S))
  - 风格迁移损失（式 4）：L_ST = αL_C + βL_S
- **风格移除**（§4，式 5）：L_SR(X_O, X_C, X_S) = αL_C(X_O,X_C) − βL_S(X_O,X_S)——把风格项符号取反，使输出远离随机风格而保留内容。
- **四阶段流程**（§4.1–4.4）：
  1. **Style Removal**：输入加随机像素边框，用 AntiStyle 模型（预训练 VGG-19）移除随机风格。
  2. **Filter**：Diff[i,j]=|AntiStyled[i,j]−PaddedInput[i,j]|（式 6），阈值 τ×最大变化生成原始掩码（式 8）。
  3. **Enhancement**：膨胀→腐蚀→平滑阈值→再膨胀，清理掩码。
  4. **Mask**：反向掩码应用到原图，交给检测器。
- **关键参数**（§5.1）：内容:风格权重 α=1:β=1000，优化 1 步，padding size=10，VGG-19 前 5 层为风格层、第 4 层为内容层。

### 关键缩写（AntiStyler 论文）

- **OD** = Object Detection（目标检测）；**ST** = Style Transfer（风格迁移）；**SR** = Style Removal（风格移除）
- **mAP** = mean Average Precision（平均精度均值，越高越好）；**IoU** = Intersection over Union（交并比）
- **ASR** = Attack Success Rate（攻击成功率，防御评价中越低越好）；**FPS** = Frames Per Second（每秒帧数）
- **VGG-19 / ResNet-50 / EfficientNetV2**：风格移除骨架
- 对比防御：**PAD**、**DIFFender**、**NutNet**、**KDAT**、**ObjectSeeker**
- 攻击：**M-PGD**（Masked PGD）、**DPatch**、**Google patch**、**TSEA**

### 主要实验结论（§5）

- Faster R-CNN（COCO）：Google 攻击受攻 mAP 16.6→32.5（+15.9 pp），正常 51.6 不变；平均改善约 15 mAP%。
- DETR：三攻击均提升，平均约 +10 mAP%，但 M-PGD/DPatch 上非每列最优。
- 处理速度 80–90ms（约 10–12 FPS），明显快于 PAD（55098ms）、DIFFender（7606ms）。
- 消融：随机边框保护正常表现（UP 变体正常 mAP 38.8）；各阶段需配合。
- 自然补丁（INRIA）：P2 接近 PAD，P3 差距大；说明随机纹理线索并非对所有外观有效。
- 自适应攻击（黑/灰/白盒）均改善，白盒 +5.2 pp。
- 物理攻击（APRICOT）：ASR 28.26%→7.24%，但 PAD 2.89% 更低（PAD 更慢）。

### 局限性（PPT 26 + §6）

1. 补丁遮挡重要区域时，掩码会连内容一起遮挡，无法恢复被挡信息。
2. 复杂正常纹理也可能被误判；阈值与滤波需在漏检与误遮挡间权衡。
3. 图像修复（inpainting）可解决部分问题但增加耗时，不符合实时要求。

---

## 八、Doppelgangers / 双生图（CVPR 2025）

**文件名**：汇报 PPT 对应论文为《Doppelgängers and Adversarial Vulnerability》，作者 George Kamberov（阿拉斯加大学安克雷奇分校），CVPR 2025 主会，pp. 10244–10254。

**一句话**：这篇是 9 篇中唯一偏「理论/认知」的论文——它把「人眼分不清、模型却给出不同标签」的对抗现象命名为「对抗性双生图（Adversarial Doppelgängers, AD）」，用拓扑/感知理论论证：**有些分类问题在感知上是「无良定义的」，任何分类器都必然存在双生图，稳健训练也救不了**。

### 逐页解读（PPT 共 18 页）

| 页码 | 标题 | 核心结论 |
|------|------|----------|
| 1 | 论文信息 | 从一道看图题开场：人眼分不清的两张猫图，模型却给出两个答案。 |
| 2 | 读原图 | 原文 Fig.1 两张猫图：多数人难以区分，模型却给了不同类别。 |
| 3 | 问题起点 | MobileNetV2 把左图判为「虎斑猫(taby)」、右图判为「波斯猫(persian)」。只凭两个输出无法断定谁对，但引出一个新评价角度：**成对检查答案是否一致**。 |
| 4 | 方向回顾 | 与上一篇 Perturbation Forgery 联系：上次给单图打可疑分，这次看两张图在人眼与模型眼里各有多大意义。 |
| 5 | 读原图 | 原文 Fig.2 狗图：左判拉布拉多(Labrador)、右判魏玛犬(Weimeraner)；作者特别关注「人难以分辨」的猫图情形。 |
| 6 | 核心概念 | 给出「双生图」定义的两个条件（见下）。 |
| 7 | 判断练习 | 三格判断表：只有「人分不清 + 模型给不同标签」才符合本文定义。 |
| 8 | 感知语境 | 「分不清」要说明是谁、在什么条件下比较；观察情境被纳入定义。 |
| 9 | 感知距离 | 像素差值与「人能否看出来」是两回事；单看像素差不能推断人的感受。 |
| 10 | 课堂示意 | 灰度色块链：相邻每对都小到分不清，但首尾可能明显不同 → 「分不清」关系**不具传递性**。 |
| 11 | 推理第一步 | 若首尾必须一个「深灰」一个「浅灰」，顺着色块必能找到第一对「相邻却跨分类边界」的色块。 |
| 12 | 推理第二步 | 反过来，若要求每对邻居同标签，则同标签可逐对传递，与「首尾不同标签」冲突。冲突根源：**同标签可传递、人眼的「分不清」不可传递**。 |
| 13 | 适用条件 | 把所有能经「难分辨邻居」连通的输入归为一组；若组数少于任务所需类别数，分类器无法同时满足所有要求。 |
| 14 | 评价指标 | 准确率高不代表无双生图：一张图占比很小，也可能恰好落在感知边界。 |
| 15 | 联系与讨论 | 双生图只能确定「感知与分类出现分歧」，要追查经过什么修改还需其他信息。 |
| 16 | 证据与结论 | 猫图展示现象，推理说明它在什么条件下难以避免；**论文没给出该问题在所有照片中的发生率**。 |
| 17 | 汇报小结 | 看到「对抗图让模型改口」，追问一句：相同观看条件下，人能分辨改动前后吗？ |
| 18 | 参考资料 | 论文出处 + 阅读顺序建议。 |

### 方法与核心定义（§2–§7）

**核心概念链**（这是本文的理论骨架，均直接来自论文）：

1. **不可分辨（indiscriminability）**：定义 1（引 Williamson）——两个输入 x、y 在时刻 t 对某主体「不可分辨」，当且仅当该主体此时无法激活「x 与 y 不同」的相关知识。它是一个**自反、对称但不传递**的二元关系（`≈_δ`）。
2. **现象邻域（phenomenal neighborhood）**：定义 2——输入 x 的邻域 `Δ_δ(x) = { y : y ≈_δ x }`；其中 y≠x 的 y 称为 x 的「双生图(Doppelgänger)」。由这些邻域生成「**感知拓扑** `τ_δ`」。
3. **感知蜕变（perceptual metamorphy）**：定义 3——`≈_δ` 的**传递闭包**记作 `~_σ`，即存在有限条「双生图链」x=x₀≈x₁≈…≈xₙ=y。其等价类叫「感知基本集(elementary sets)」。
4. **感知距离**：定义 4——用判别图(discrimination graph)定义扩展距离 d_∞，再压缩为 `d_w = d_∞/(1+d_∞)`（式 2）。**关键**：d_w 不生成感知拓扑，也不是任何 ℓ_p 或流形距离。
5. **对抗性双生图（Adversarial Doppelgänger）**：定义 5——x 对分类器 R 是「对抗性双生图」，当且仅当存在 y∈Δ_δ(x) 使 `label_R(x)≠label_R(y)`。若分类器不存在这样的 x，称为「**感知正则(perceptually regular)**」。
6. **良定义问题**：若存在「满标注(full populated) 且感知正则」的 m 类分类器，则称该 m 类分类问题是「良定义(well defined)」的，否则「无良定义」。

**两个核心观察（Observation 1–2）**（§4，直接写明）：

- **Observation 1**：若传递闭包 `~_σ` 平凡（所有输入两两可连），则任何 ≥2 类的满标注分类器都必然存在对抗性双生图——**没有任何标签是安全的**。
- **Observation 2**：设基本集个数 p = card(X/~_σ)，则 2 ≤ m ≤ p 时存在感知正则分类器；m > p 时任何 m 类满标注分类器都必有双生图。正则分类器数目恰为第二类 Stirling 数 S(p;m)，每个类别都是基本集的并集（式 5）。

**准确率与双生图（§5）**：

- 准确率定义式 6，召回率定义式 7。
- **Observation 3**（§5.2）：召回率过低（< 1/λ_k(ρ)）时，**每个被正确分类的输入都有双生图** → 牺牲准确率可能反而增加遭遇双生图的概率，**不存在「准确率-稳健性权衡」**。
- **Observation 4**：召回率足够高时，**每个被分错的输入都是对抗性双生图**。
- **Definition 6（超敏行为 hypersensitive）**：分类器的「每一个错误都是双生图」称为超敏行为；此时提升稳健性**等价于**提升准确率（消错即可）。

**其他结构概念（§6–§7）**：

- **Definition 7–8（原型 prototype / 边缘 fringe）**：用相似度尺度 s 定义亲和度 P(x;D)（式 12），原型是亲和度上确界点（式 13），边缘是下确界点（式 14）。说明「核心/边缘」结构来自出现频率与显著度的权衡。
- **概念熵（conceptual entropy）**：定义在标签分布 p_j(x)（式 17）上的熵 H_R(x)（式 18），H_R(x)>0 即 R 在 x 处「概念模糊」。
- **概念模糊区域（region of conceptual ambiguity）**：A(R)（式 16），其外测度给 fooling rate 上界（式 19）。
- **Definition 9 / Observation 5**：对抗性双生图攻击的 fooling rate F_R(â)；若 R 处处概念模糊，则存在 fooling rate = 1 的双生图攻击。

### 关键缩写 / 术语（Doppelgängers 论文）

- **AD** = Adversarial Doppelgängers（对抗性双生图）；**ML** = Machine Learning
- **RBR** = Reflexive Binary Relation（自反二元关系）
- **indiscriminability** = 不可分辨；**indiscernibility** = 不可辨别（论文专门区分二者：只有当 `≈_δ` 传递时两者才等价）
- **elementary set** = 感知基本集（`~_σ` 的等价类）；**metamorphic** = 蜕变（可经双生图链连通）
- **hypersensitive** = 超敏（每个错误都是双生图）
- **prototype / fringe** = 原型 / 边缘；**conceptual entropy** = 概念熵

### 主要结论（直接写明）

1. 对抗性双生图与常见对抗样本「质的不同」：前者人无法区分、后者（如 FGSM 狗图）人一眼就能分辨。
2. 大多数分类器都对 AD 脆弱；**「稳健性-准确率权衡」在很多场景下并不成立**（Observation 3、4）。
3. 若底层类别本身在感知上是模糊的，则**根本不存在** AD 稳健的分类器（Observation 1）。
4. 传统用 ℓ_p 或流形/测地距离刻画感知差异是错的：感知拓扑极少是度量拓扑，双生图在感知距离 d_w 下很近，但 d_w 不是流形距离、也不生成感知拓扑。
5. 作者指出人工神经网络（feedforward/RNN/ResNet）的不可分辨关系是传递的，而人类的不可分辨关系在很多情境下**不传递**——这是人机感知的关键分歧。

### 局限性 / 证据边界

1. 这是一篇**理论/认知分析**论文，几乎没有大规模实验验证；猫图/狗图是**现象例证**，论文明确没有给出双生图在所有照片中的发生率。
2. 感知拓扑、不可分辨关系等核心对象依赖「主体、时刻、观察情境」，难以直接计算；论文没有给出可操作的度量或训练算法。
3. 「稳健性-准确率无权衡」等结论建立在较强的概率假设（双生图集合测度为正）之上。

---

## 九、Perturbation Forgery / 扰动伪造（CVPR 2025）

**文件名**：汇报 PPT 对应论文为《Detecting Adversarial Data Using Perturbation Forgery》，作者 Qian Wang（华中科技大学）、Chen Li、Yuchen Luo、Hefei Ling、Shijuan Huang、Ruoxi Jia（弗吉尼亚理工）、Ning Yu（Netflix），CVPR 2025 主会，pp. 13917–13926。代码开源（github.com/cc13qq/PFD）。

**一句话**：这是一篇「**对抗样本检测**」方法论文——它发现不同对抗攻击的噪声分布在度量空间里是「邻近(proximal)」的，于是从一种常见攻击（FGSM）的噪声出发，通过「伪造」出一整族邻近分布来训练一个二元检测器，让它能检测**从未见过的**梯度型、生成式乃至物理攻击。

### 逐页解读（PPT，页码跳号说明）

> 说明：PPT 页码从 Slide 15 直接跳到 Slide 23（编号 16–18 对应的视觉页仍在，但幻灯片编号跳变），内容连续无缺。下表按实际页码标注。

| 页码 | 标题 | 核心结论 |
|------|------|----------|
| 1 | 论文信息 | 用模拟扰动训练检测器，识别没见过的对抗样本。 |
| 2 | 方向回顾 | 同一张猫图可问两个问题：分类器判类别（可能报错）、检测器判可疑程度（打分数）。检测≠分类。 |
| 3 | 前后联系 | 与上一篇 Checkpoints 衔接：上次是「攻击迁移」，这次是「换到接收方」——图片送来时未必知道经过哪种攻击。 |
| 4 | 研究问题 | 只见过一种改图方式（同一种「斑点」），考试时改动换了位置/纹理，旧线索就不够用。 |
| 5 | 基本概念 | 改前改后像素相减得「噪声图」；从 FGSM 得到一批噪声图作为起点。 |
| 6 | 方法直觉 | 一批噪声图揭示「哪里常变、哪里一起变」；用多元高斯分布近似，可抽新噪声样例。 |
| 7 | 看原文图 | Fig.1：左=一种已知噪声作起点；右=在起点附近生成许多略不同的分布，争取覆盖未知变化。 |
| 8 | 方法一 | 每批对均值/协方差做小幅扰动（式 3–4），解决「噪声长什么样」。 |
| 9 | 方法二 | 某些生成式攻击改动不均匀（集中在高频/显著区），需标记噪声该出现在哪里。 |
| 10 | 方法二 | 稀疏掩膜 = 两道筛子：显著区∪GradCAM区 → 再取 Sobel 边缘点，得到只开少数孔的模板。 |
| 11 | 方法三 | 合成「伪对抗」练习图：抽噪声→盖掩膜→加到原图；不要求每张都先骗过分类器。 |
| 12 | 看原文图 | Fig.2 从左到右 = 整个训练流程；检测器关注的是像素变化线索，不是物体类别。 |
| 13 | 训练与使用 | 训练时看成对类别（自然/伪对抗），使用时只给一张图打分；检测器独立于被保护分类器。 |
| 14 | 实验设计 | FGSM 初始化噪声分布，在 ImageNet100 等上测其他攻击；同时看自然图低分、对抗图高分。 |
| 15 | 指标读法 | AUROC≈随机配对的排序正确率；0.92≈92% 配对排对，0.5=随机。 |
| 23 | 讨论与边界 | 去掉边缘筛选后，对一种扩散攻击检测从 0.92 降到 0.52（接近随机）→ 位置信息至关重要。 |
| 24 | 结论 | 不同攻击噪声统计规律相近；练习图变化既要多样也要位置合适。 |
| 25 | 参考资料 | 论文出处 + 图表来源。 |

### 方法与公式（§3–§4，直接写明）

**核心思想**（§3）：把对抗噪声建模为多元高斯分布，证明所有 adv-noise 分布在 Wasserstein 距离意义下「邻近」，并推导出存在一个**开覆盖(open covering)**——训练检测器去区分「这个开覆盖」与自然数据分布，即可泛化到未见攻击。

- **对抗样本生成**（式 1）：`x̂ = argmax_{x̂∈B(x,ε)} L(f(x̂), y)`，其中 B(x,ε) 是 ℓ_p 球；记为 `x̂ = x + η`。
- **邻近噪声分布**（Definition 1）：分布 P、Q 在度量 d 下满足 `d(P,Q)<ε` 即「ε-邻近」。
- **Theorem 1**：所有同 ℓ_p 范数下的 adv-noise 分布互相邻近（条件是均值 ∥μᵢ−μⱼ∥<ε_μ 且 |σᵢ−σⱼ|<ε_σ）。
- **推论**：① 与已知分布 p(η) 邻近的所有分布构成以 p(η) 为心的 ε-开球 P_ε；② P_a ⊂ P_ε；③ P_ε 的任意子集都存在开覆盖。

**三个方法组件（§4）**：

1. **噪声分布扰动（Noise Distribution Perturbation，§4.1）**：
   - 用 FGSM 生成噪声特征 z_k = η_k（式 2），估计均值 μ̂ 与协方差 Σ̂（式 3）。
   - 每批扰动：`μ̂ᵢ = μ̂ + αᵢ·mᵢ`，`Σ̂ᵢ = Σ̂ + βᵢ·Vᵢ`（式 4），其中 mᵢ、Vᵢ 是随机向量/矩阵，αᵢ、βᵢ 是均匀采样的尺度。n→∞ 时得到开覆盖 P_c。
2. **稀疏掩膜生成（Sparse Mask Generation，§4.2）**：
   - Mask₁ = 显著检测(BASNet) ∪ GradCAM 的阈值化（式 5–6）；Mask₂ = Sobel 边缘的阈值化（式 7）；最终 `Mask = Mask₁ ∩ Mask₂`（式 8）。
   - 作用：把全局噪声「稀疏化」到高频/显著区域，模仿生成式攻击的局部、各向异性噪声。
3. **伪对抗数据生产（Pseudo-Adversarial Data Production，§4.3）**：
   - 从扰动分布采样噪声 ẑᵢ,k（式 9–10，含低似然阈值 γ_p），反展平（式 9）。
   - `x̂ᵢ,k = xᵢ,k + η̂ᵢ,k ⊗ Mask(xᵢ,k)`（式 11，⊗ 为 Hadamard 积）——把局部噪声加到原图。
   - 每批把一半自然图换成伪对抗图，用交叉熵训练二元检测器（Algorithm 1）。骨干为 XceptionNet。

### 关键缩写 / 术语（Perturbation Forgery 论文）

- **adv-noise** = adversarial noise（对抗噪声）；**pseudo-adv-data** = 伪对抗数据
- **AUROC** = Area Under the Receiver Operating Characteristic curve（ROC 曲线下面积，衡量检测排序能力，越接近 1 越好）
- **FGSM** = Fast Gradient Sign Method（快速梯度符号法，用作「已知攻击」起点）；**PGD** = Projected Gradient Descent；**BIM / MIM / DIM / NIM** = 迭代攻击变体
- **GAN** = Generative Adversarial Network（生成对抗网络）；**M3D / CDA / TTP / Diff-Attack / Diff-PGD** = 生成式攻击
- **GradCAM** = Gradient-weighted Class Activation Mapping（梯度加权类激活图）；**BASNet** = 边界感知显著目标检测；**Sobel** = Sobel 边缘算子
- **Wasserstein distance** = 推土机距离（衡量分布差异的度量）

### 主要实验结论（§5，直接写明）

- **梯度型攻击（Table 2，ImageNet100，ε=4/255）**：本文 AUROC 普遍 0.986–0.994（MIM 0.9931、MM 0.9944），逼近 EPSAD（0.99+），明显优于 LID/LiBRe。
- **生成式攻击（Table 3）**：本文 CDA 0.9878、TTP 0.9678、M3D 0.9364、Diff-Attack 0.9223、Diff-PGD 0.9223，全面领先各基线（EPSAD 对扩散攻击仅 0.47/0.15，几乎失效）。
- **人脸攻击（Table 4）**：TIPIM 0.9885，物理攻击 Adv-Sticker/Adv-Glasses/Adv-Mask 均 0.9999。
- **消融（Table 5）**：去掉 Sobel 稀疏化后，除 CDA 外检测大幅下降（Diff-Attack 0.5231、Diff-PGD 0.5547）→ **Sobel 边缘筛选是关键**；去掉显著检测或 GradCAM 影响较小（二者互补）。
- **白盒攻击（Table 6，CIFAR-10）**：平均 AUROC 0.9092，抗白盒能力强。
- **数据规模（Table 7）**：仅需 ≥500 样本估计噪声分布即可，<500 显著变差。
- **时间开销（Table 1）**：本文 100 样本仅 4.85s，远快于 EPSAD（396.81s）、SPAD（4.56s 但能力弱），且是模型无关（Model-Agnostic）的。

### 局限性

1. 报警只说明「图片可疑」，图里是什么仍需另行分类判断（检测≠分类）。
2. 噪声分布「邻近」是高斯假设下的近似，对完全偏离该族分布的未知攻击理论上仍有盲区。
3. 检测阈值（报警门槛）需人工设定，实际拦截率取决于门槛选择。
4. 白盒下仍可能被针对检测器本身的自适应攻击削弱（论文已在 Table 6 考察并报告 0.9092）。

---

## 十、TTC / 测试时反击（CVPR 2025）

**文件名**：汇报 PPT 对应论文为《CLIP is Strong Enough to Fight Back: Test-time Counterattacks towards Zero-shot Adversarial Robustness of CLIP》，作者 Songlong Xing、Zhengyu Zhao、Nicu Sebe（意大利特伦托大学 / 西安交通大学），CVPR 2025 主会，pp. 15172–15182，DOI 10.1109/CVPR52734.2025.01413。

**一句话**：这篇是「**CLIP 测试时防御**」方法论文——它发现「最大化分类损失」的对抗攻击会让图片在隐空间里呈现「虚假稳定(false stability)」，于是用 CLIP 自己预训练的视觉编码器在推理时「反击」：把图片推离它被陷阱困住的 embedding，无需任何微调。

### 逐页解读（PPT 共 18 页）

| 页码 | 标题 | 核心结论 |
|------|------|----------|
| 1 | 论文信息 | 模型在给类别前先检查对输入的反应；方法叫测试时反击（Test-time Counterattacks, TTC）。 |
| 2 | 方向回顾 | 与上一篇双生图衔接：这次换到「接收图片的时刻」，手上只有收到的图和候选类别。 |
| 3 | 先认识模型 | CLIP 用图像编码器+文本编码器算余弦相似度选最匹配描述；「零样本」=直接用类别描述出题。 |
| 4 | 原文图解 | Fig.1：CLIP 起初选「螺丝刀(screwdriver)」，加扰动后选「打火机(lighter)」，加防御调整后又选回螺丝刀。 |
| 5 | 系统总览 | 全流程：接收图→记最初特征→加随机噪声→比较特征变化→按变化量分支（直接分类或继续调整）。 |
| 6 | 方法动机 | 观察到反常「稳定」：迭代攻击样本加小幅随机噪声后特征反而几乎不变 → 称为「虚假稳定(false stability)」。 |
| 7 | 工作流 1 | 同一编码器读两次：原图读一次，加轻随机噪声后再读一次。 |
| 8 | 工作流 2 | τ = 两次特征距离 ÷ 最初特征长度（式 4）；τ 越小越「稳定」。 |
| 9 | 工作流 3 | 阈值分支：τ≥阈值（论文设 0.2）→ 停止调整；τ<阈值 → 继续算防御调整量。 |
| 10 | 工作流 4 | 让特征离开当前位置：视觉编码器指出在允许小改范围内怎样让特征明显离开起点（式 3）。 |
| 11 | 工作流 5 | 合并几次调整（式 5–6），后几步占更大权重；处理过头可能损害原本正确的判断。 |
| 12 | 串起工作流 | 猫图走一遍：τ=0.10<0.2 → 调整→让特征离开→重新图文匹配→输出最高分。 |
| 13 | 联系已有方法 | 与 Perturbation Forgery 对比：检测器输出「可疑分」，TTC 输出「最终类别」→ 评价要看是否分对。 |
| 14 | 实验设计 | 16 个下游数据集；对抗图准确率（抗扰）+ 普通图准确率（查副作用）。 |
| 15 | 主要结果 | 平均：对抗图 2.70%→39.17%（+36.47pp），普通图 61.51%→59.75%（−1.76pp）；只加随机噪声几乎无提升。 |
| 16 | 适用边界 | 每张图至少多做一次特征比较；步数太少甩不掉错误位置、太多破坏有用特征。 |
| 17 | 课堂小结 | 先测特征反应，必要时调整图片，再让 CLIP 认一遍。 |
| 18 | 参考资料 | 论文出处 + 阅读顺序。 |

### 方法与公式（§3，直接写明）

**零样本分类（§3.1）**：CLIP 对比预训练在 4 亿图文对上；给定候选类别文本 c₁,…,c_K，用模板 T（通常「a photo of [CLASS]」）计算相似度 `s_i = f_θ(x)^T g_φ(T(c_i)) / (‖f_θ(x)‖·‖g_φ(T(c_i))‖)`（式 1），softmax 后取最高者为预测类别。

**对抗攻击（§3.1）**：`δ_a = argmax_δ L(x+δ, t_c), s.t. ‖δ‖_p ≤ ε_a`（式 2），可用 PGD 近似。

**测试时反击（§3.2，核心）**：

- 以原图 embedding `f_θ(x)` 为**锚点(anchor)**，构造反击扰动 δ_ttc，最大化 L₂ 距离：
  `δ_ttc = argmax_δ ‖f_θ(x+δ) − f_θ(x)‖, s.t. ‖δ‖_p ≤ ε_ttc`（式 3）。
- 反击在**测试时由用户执行**，故无需不可感知；实验用 ε_ttc=4/255 即可显著提升稳健性。视觉编码器权重 θ 全程冻结。

**τ-阈值加权反击（§3.3，核心）**：

- 定义 τ（式 4）：`τ = ‖f_θ(x+n) − f_θ(x)‖ / ‖f_θ(x)‖`，其中 n ~ U(−ε_random, ε_random)。τ 是「加随机噪声后隐空间漂移的相对比例」。
- **虚假稳定（false stability）**：最大化分类损失的对抗图，加**小**随机噪声时 τ 异常小（被陷阱困住），加**大**噪声时 τ 才不成比例地上升（Fig.4）。
- **Algorithm 1（τ-阈值加权反击）**：
  1. δ₀_ttc ~ U(−ε_ttc, ε_ttc)，按式 4 算 τ；
  2. 若 τ ≥ τ_thres（论文设 0.2）→ 不是虚假稳定，停止，返回 δ₀_ttc（仅加随机噪声，保护干净图）；
  3. 否则（τ < τ_thres）→ 迭代 N 步 PGD 最大化式 3，每步 `δᵢ_ttc = Π(δ^{i-1}_ttc + α∇_δ‖f_θ(x+δ^{i-1}_ttc)−f_θ(x)‖)`；
  4. 加权合并：`w_j = exp(β·j) / Σ exp(β·j)`（式 5），`δ_ttc = Σ w_j·δ^j_ttc`（式 6），β=2.0，N=2（ε_a=1/255 时）。

### 关键缩写 / 术语（TTC 论文）

- **TTC** = Test-time Counterattacks（测试时反击）；**CLIP** = Contrastive Language-Image Pre-training（对比语言-图像预训练）
- **VLM** = Vision-Language Model（视觉-语言模型）；**zero-shot** = 零样本（不训练直接分类）
- **PGD** = Projected Gradient Descent（投影梯度下降）；**CW** = Carlini & Wagner 攻击
- **AFT** = Adversarial Fine-Tuning（对抗微调，如 TeCoA、PMG-AFT、FARE）；**APT** = Adversarial Prompt Tuning（对抗提示调优）
- **false stability** = 虚假稳定（对抗图对小噪声异常稳定）
- **HD** = Hedge Defense（最相关的测试时防御基线）；**TTE** = Test-time Transformation Ensembling（测试时变换集成）；**RN** = Random Noise（随机噪声基线）
- **anchor** = 锚点（原图 embedding）；**τ_thres** = τ 阈值

### 主要实验结论（§4，直接写明）

- **ε_a=1/255（Table 1，16 数据集平均）**：TTC 对抗准确率 2.70%→39.17%（+36.47pp），干净准确率 61.51%→59.75%（−1.76pp）。RN 仅 3.86%（几乎无用，尽管噪声强度 4 倍于攻击）；TTE 33.28% 但方差大、不稳；Anti-adv 12.01%、HD 13.81%。
- **ε_a=4/255（Table 2）**：TTC 平均 20.63%（+20.54pp），干净 55.99%（−5.52pp）；此时 Anti-adv/HD 几乎无效。
- **对抗微调模型 + TTC（Table 3）**：TeCoA+TTC +2.48pp、PMG-AFT+TTC +2.03pp、FARE+TTC +13.89pp（无监督微调更保留表达能力）。
- **步数 N 消融（Fig.5）**：ε_a=1/255 时 ≤3 步即可；步数过多会损害干净图（SUN397/OxfordPets/StanfordCars/ImageNet 对 N 敏感）。
- **关键洞察**：对抗微调会**降低 CLIP 的像素级敏感度、损害表达能力**，故对大规模预训练模型应谨慎使用对抗微调。

### 局限性（§5，直接写明）

1. 对抗微调模型（TeCoA/PMG-AFT）上增益不明显——因对抗微调削弱了 CLIP 表达能力。
2. 推理时需额外计算（每张图至少一次额外特征比较，触发分支还要多步 PGD）。
3. 反击步数 N 需与未知攻击强度 ε_a 匹配，攻击强度未知时难调（作者建议未知时 ≤3 步）。
4. 测试时防御**可能被针对防御流程的自适应攻击(adaptive attack)绕过**（论文在附录 §12 讨论了最坏情形）。

---

## 十一、九篇对比与脉络

### 11.1 三条主线定位

| 主线 | 论文 | 核心问题 | 方法性质 |
|------|------|----------|----------|
| **攻击（怎么做出对抗样本）** | BSR、Checkpoints、LPAA、PR、RaPA | 如何提升迁移攻击成功率 / 定向攻击 | 生成对抗样本的方法 |
| **防御（怎么顶住攻击）** | AntiStyler、TTC | 如何检测/消除对抗补丁、如何让模型在测试时自愈 | 检测/净化/反击 |
| **检测与感知（怎么看穿攻击/定义攻击）** | Perturbation Forgery、Doppelgangers | 如何识别被改过的图、攻击的本质是什么 | 检测器训练 / 理论分析 |

### 11.2 攻击线的演进

- **BSR（Block Shuffle and Rotation）**：图像分块打乱旋转作为扰动，增强迁移性。
- **Checkpoints**：用同一模型训练轨迹的多个检查点做集成，构造更可迁移的对抗样本。
- **LPAA（Local Perturbation Augmentation Attack）**：局部扰动增强 + 扰动初始化 PI，聚焦局部区域。
- **PR（Patches Restructuring）**：打乱 ViT 内部 patch token 的顺序，破坏自注意力对位置关系的依赖。
- **RaPA（Random Parameter Pruning Attack）**：随机屏蔽源模型参数，针对「定向攻击」场景，对抗集成防御。

### 11.3 防御与检测线的定位

- **AntiStyler**：面向**目标检测**的对抗补丁防御——用风格迁移去除补丁的「风格痕迹」，属「净化 + 掩码」路线。
- **TTC**：面向 **CLIP 零样本分类**的测试时反击——用预训练编码器把图片推出「虚假稳定」陷阱，属「输入净化」路线，无需训练。
- **Perturbation Forgery**：面向**通用分类**的对抗检测——伪造扰动分布训练二元检测器，属「检测器」路线，模型无关。

### 11.4 贯穿性主题

1. **「迁移」是攻击侧的持续主题**：BSR/Checkpoints/LPAA/PR/RaPA 都在问「换一个未知模型还灵不灵」，即黑盒迁移性。
2. **「未见攻击」是防御/检测侧的持续主题**：Perturbation Forgery 和 TTC 都强调对「训练时没见过」的攻击的泛化。
3. **「感知 vs 模型」的分歧**：Doppelgangers 从理论层面指出，人眼「分不清」不可传递，而神经网络不可分辨关系是传递的——这是所有对抗脆弱性的认知根源之一。
4. **「检测≠分类」「报警≠识别」**：Perturbation Forgery（打可疑分）与 TTC（给类别）在 PPT 中被反复对照，提醒防御链路上不同环节的职责边界。

---

## 十二、统一术语表（英文全称 + 中文）

> 按主题归类，统一 9 篇论文中出现的核心缩写。凡论文给出全称的均已标明；未在材料中确认全称的缩写不臆造。

### 攻击方法类

| 缩写 | 英文全称 | 中文 |
|------|----------|------|
| FGSM | Fast Gradient Sign Method | 快速梯度符号法 |
| PGD | Projected Gradient Descent | 投影梯度下降 |
| BIM | Basic Iterative Method | 基础迭代法 |
| MIM | Momentum Iterative Method | 动量迭代法 |
| DIM | Diverse Inputs Method | 多样性输入法 |
| NIM | Nesterov Iterative Method | Nesterov 迭代法 |
| BSR | Block Shuffle and Rotation | 分块打乱旋转 |
| LPAA | Local Perturbation Augmentation Attack | 局部扰动增强攻击 |
| PI | Perturbation Initialization | 扰动初始化 |
| PR | Patches Restructuring | 补丁重构（打乱 patch token） |
| RaPA | Random Parameter Pruning Attack | 随机参数剪枝攻击 |
| M-PGD | Masked PGD | 掩码 PGD |
| CW | Carlini & Wagner Attack | C&W 攻击 |
| AA | AutoAttack | 自动攻击 |
| MM | Minimum-Margin Attack | 最小间隔攻击 |
| BPDA+EOT | Backward Pass Differentiable Approximation + Expectation Over Transformation | 反向可微近似 + 变换期望 |

### 生成式 / 物理攻击类

| 缩写 | 英文全称 | 中文 |
|------|----------|------|
| GAN | Generative Adversarial Network | 生成对抗网络 |
| CDA | Cross-Domain Attack | 跨域攻击 |
| TTP | Transferable Targeted Perturbations | 可迁移定向扰动 |
| M3D | Minimizing Maximum Model Discrepancy | 最小化最大模型差异 |
| Diff-Attack / Diff-PGD | Diffusion-based Attack / Diffusion-based PGD | 基于扩散模型的攻击 |
| AdvMakeup / AMT-GAN | Adversarial Makeup / Adversarial Makeup Transfer GAN | 对抗妆容攻击 |
| Adv-Sticker / Adv-Glasses / Adv-Mask | Adversarial Sticker / Glasses / Mask | 对抗贴纸/眼镜/口罩（物理攻击） |
| TIPIM | Toward face encryption by generating adversarial Identity Masks | 对抗身份掩码 |

### 防御 / 检测类

| 缩写 | 英文全称 | 中文 |
|------|----------|------|
| AD | Adversarial Doppelgängers | 对抗性双生图 |
| TTC | Test-time Counterattacks | 测试时反击 |
| AFT | Adversarial Fine-Tuning | 对抗微调 |
| APT | Adversarial Prompt Tuning | 对抗提示调优 |
| HD | Hedge Defense | 对冲防御 |
| TTE | Test-time Transformation Ensembling | 测试时变换集成 |
| RN | Random Noise | 随机噪声 |
| LID | Local Intrinsic Dimensionality | 局部固有维度 |
| LiBRe | (Bayesian) adversarial detection | 贝叶斯对抗检测 |
| SPAD | Self-Perturbation Adversarial Detection | 自扰动对抗检测 |
| EPSAD | Expected Perturbation Score Adversarial Detection | 期望扰动分数检测 |
| DIRE | Diffusion Reconstruction Error | 扩散重建误差检测 |
| PAD / DIFFender / NutNet / KDAT / ObjectSeeker | — | 目标检测对抗补丁防御（对比基线） |

### 模型 / 结构类

| 缩写 | 英文全称 | 中文 |
|------|----------|------|
| ViT | Vision Transformer | 视觉 Transformer |
| CLIP | Contrastive Language-Image Pre-training | 对比语言-图像预训练 |
| VLM | Vision-Language Model | 视觉-语言模型 |
| CNN | Convolutional Neural Network | 卷积神经网络 |
| VGG / ResNet | — | 图像分类骨干网络 |
| GradCAM | Gradient-weighted Class Activation Mapping | 梯度加权类激活图 |
| BASNet | Boundary-Aware Salient object detection | 边界感知显著目标检测 |
| Sobel | Sobel operator | Sobel 边缘算子 |
| XceptionNet | — | 检测器骨干网络 |

### 评价指标 / 数学概念类

| 缩写 | 英文全称 | 中文 |
|------|----------|------|
| ASR | Attack Success Rate | 攻击成功率 |
| AUROC | Area Under the Receiver Operating Characteristic curve | ROC 曲线下面积 |
| mAP | mean Average Precision | 平均精度均值 |
| IoU | Intersection over Union | 交并比 |
| FPS | Frames Per Second | 每秒帧数 |
| MS-SSIM | Multi-Scale Structural Similarity | 多尺度结构相似度 |
| Gini 系数 | Gini coefficient | 基尼系数（参数重要性不均匀度） |
| Gram 矩阵 | Gram matrix | 格拉姆矩阵（风格特征相关性） |
| Wasserstein distance | — | 推土机距离（分布差异度量） |
| ℓ_p 范数 / ε 球 | ℓ_p norm / ε-ball | 扰动约束范数/球 |
| Hadamard 积 | Hadamard product (⊗) | 逐元素乘积 |

---

## 十三、可继续追问的问题

### 关于攻击迁移性（BSR / Checkpoints / LPAA / PR / RaPA）

1. BSR 的「分块打乱旋转」对 ViT 和 CNN 的迁移效果是否一致？旋转角度/块大小的最优取值与图像分辨率有关吗？
2. Checkpoints 集成中，取多少个检查点、间隔多远是性价比最高的？早停检查点是否比最终检查点更可迁移？
3. LPAA 的「局部扰动增强」如何自动决定哪些局部区域最值得攻击？PI 初始化对最终 ASR 的贡献有多大？
4. PR 打乱 patch token 时，是否破坏了 ViT 的位置编码语义？被重构的图像在人眼看来是否明显异常？
5. RaPA 随机屏蔽参数的比例如何选择？屏蔽过多是否反而降低攻击成功率？它针对的是哪类集成防御？

### 关于防御与检测（AntiStyler / Perturbation Forgery / TTC）

6. AntiStyler 的风格移除对「未知风格」的补丁是否仍有效？其 80–90ms 延迟在真实视频流上是否满足实时？
7. Perturbation Forgery 的「噪声分布邻近」假设在什么攻击上会失效？检测阈值如何自适应设定？
8. TTC 的 τ 阈值 0.2 是否随数据集/攻击强度需要重调？自适应攻击在附录中如何绕过 TTC？
9. Perturbation Forgery（打可疑分）与 TTC（给类别）能否组合成一个「先检测再分类」的完整链路？

### 关于理论（Doppelgangers）

10. 「感知拓扑不可度量」的结论，对现有所有基于 ℓ_p 距离的对抗稳健性研究意味着什么？是否说明这些研究的方向有根本局限？
11. 论文声称某些分类问题「无良定义」，如何在实际任务中判断一个分类问题是否良定义？
12. 概念熵、概念模糊区域能否被具体计算并用于指导训练更稳健的分类器？

### 关于整体脉络

13. 这 9 篇论文中，哪些方法之间可以直接组合（例如迁移攻击 + 检测防御），哪些在假设上互斥？
14. 从「攻击→防御→理论」三线看，目前对抗样本领域最薄弱的环节是哪一个？哪篇论文最接近实际部署？

---

> **文档完**。全篇共覆盖 9 组论文（5 篇攻击方法 + 2 篇防御 + 1 篇检测 + 1 篇理论），逐页解读、方法公式、关键缩写、实验结论、局限性与追问问题均已整理，可直接按目录检索。
