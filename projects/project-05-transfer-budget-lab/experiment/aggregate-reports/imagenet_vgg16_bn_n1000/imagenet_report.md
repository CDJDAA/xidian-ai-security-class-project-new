# ImageNet-1K（224×224, N=1000, ε=16/255）主实验报告：代理 `vgg16_bn`

无防御黑盒目标：`resnet50, densenet121, vit_b_16, swin_t, convnext_tiny`
输入净化防御目标：`densenet121+JPEG75, densenet121+Bit4, vit_b_16+JPEG75`

| G | 方法 | 白盒 ASR | **全黑盒均分** | CNN 均分 | **ViT/Swin 均分** | **防御均分** | resnet50 | densenet121 | vit_b_16 | swin_t | convnext_tiny | 耗时(s) |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 20 | MI-fixed | 99.25% | 37.24% | 47.30% | 22.15% | 40.13% | 44.92% | 55.94% | 12.95% | 31.34% | 41.02% | 359.0 |
| 20 | SIM-M2-fixed | 99.50% | 43.38% | 55.00% | 25.97% | 47.07% | 52.04% | 66.83% | 15.81% | 36.12% | 46.12% | 361.9 |
| 20 | BSR-M2-scaled | 99.63% | **62.00%** | 77.09% | 39.36% | 64.99% | 78.18% | 89.36% | 26.56% | 52.15% | 63.73% | 367.1 |
| 20 | BSR-M2-fixed | 99.63% | **62.00%** | 77.09% | 39.36% | 64.99% | 78.18% | 89.36% | 26.56% | 52.15% | 63.73% | 367.7 |
| 20 | AdaBudget-BSR | 99.25% | 59.11% | 74.00% | 36.77% | 61.58% | 73.16% | 86.61% | 22.83% | 50.72% | 62.22% | 368.4 |
| 20 | AdaBudget-V2-M1M2 | 99.75% | 58.74% | 74.54% | 35.03% | 62.00% | 76.08% | 86.36% | 23.05% | 47.01% | 61.18% | 352.4 |
| 20 | AdaBudget-V2-Hybrid | 99.13% | 56.45% | 71.16% | 34.38% | 57.72% | 69.54% | 82.98% | 20.31% | 48.44% | 60.95% | 350.8 |
| 40 | MI-fixed | 99.25% | 37.48% | 47.93% | 21.81% | 38.31% | 45.16% | 54.82% | 12.51% | 31.10% | 43.80% | 716.8 |
| 40 | SIM-M2-fixed | 99.50% | 43.65% | 55.78% | 25.46% | 45.85% | 51.34% | 65.71% | 15.04% | 35.89% | 50.29% | 715.8 |
| 40 | BSR-M2-scaled | 99.50% | **66.51%** | 82.62% | 42.34% | 67.69% | 83.90% | 91.99% | 28.10% | 56.58% | 71.96% | 736.8 |
| 40 | BSR-M2-fixed | 99.63% | 65.08% | 81.11% | 41.04% | 66.53% | 82.96% | 90.61% | 27.66% | 54.43% | 69.76% | 738.0 |
| 40 | AdaBudget-BSR | 99.25% | 63.88% | 79.26% | 40.80% | 65.04% | 78.76% | 89.61% | 26.34% | 55.26% | 69.41% | 744.3 |
| 40 | AdaBudget-V2-M1M2 | 99.38% | 63.92% | 80.53% | 39.01% | 65.77% | 82.26% | 90.49% | 24.92% | 53.11% | 68.83% | 700.5 |
| 40 | AdaBudget-V2-Hybrid | 99.25% | 63.18% | 78.89% | 39.62% | 63.89% | 78.30% | 88.86% | 23.49% | 55.74% | 69.52% | 701.6 |
| 80 | MI-fixed | 99.38% | 38.50% | 49.38% | 22.18% | 38.60% | 46.21% | 55.69% | 12.18% | 32.18% | 46.23% | 1497.7 |
| 80 | SIM-M2-fixed | 99.50% | 43.71% | 56.29% | 24.83% | 44.53% | 51.58% | 64.46% | 13.17% | 36.48% | 52.84% | 1494.4 |
| 80 | BSR-M2-scaled | 99.38% | **69.17%** | 85.15% | 45.20% | 68.59% | 86.93% | 92.74% | 29.64% | 60.77% | 75.78% | 1557.6 |
| 80 | BSR-M2-fixed | 99.63% | 67.68% | 84.71% | 42.14% | 67.02% | 87.16% | 92.24% | 25.91% | 58.37% | 74.74% | 1499.8 |
| 80 | AdaBudget-BSR | 99.38% | 68.19% | 84.31% | 44.00% | 66.94% | 85.18% | 91.74% | 27.00% | 61.00% | 76.01% | 1542.1 |
| 80 | AdaBudget-V2-M1M2 | 99.38% | 68.15% | 84.77% | 43.23% | 68.20% | 85.18% | 92.99% | 28.21% | 58.25% | 76.13% | 1406.5 |
| 80 | AdaBudget-V2-Hybrid | 99.25% | 68.84% | 84.76% | 44.96% | 67.73% | 84.36% | 92.62% | 28.43% | 61.48% | 77.29% | 1406.4 |

## 配对 Bootstrap 95% CI 显著性检验（AdaBudget-BSR vs 核心基线）

| G | 目标 | 对比 | Δ (pp) | 95% CI (pp) | 显著 |
|---:|---|---|---:|---:|:---:|
| 20 | `resnet50` | AdaBudget-V2-M1M2 vs MI-fixed | **+31.16** | [+27.86, +34.54] | ✅ |
| 20 | `densenet121` | AdaBudget-V2-M1M2 vs MI-fixed | **+30.41** | [+27.09, +33.82] | ✅ |
| 20 | `vit_b_16` | AdaBudget-V2-M1M2 vs MI-fixed | **+10.10** | [+7.75, +12.47] | ✅ |
| 20 | `swin_t` | AdaBudget-V2-M1M2 vs MI-fixed | **+15.67** | [+12.71, +18.64] | ✅ |
| 20 | `convnext_tiny` | AdaBudget-V2-M1M2 vs MI-fixed | **+20.16** | [+16.96, +23.38] | ✅ |
| 20 | `densenet121+JPEG75` | AdaBudget-V2-M1M2 vs MI-fixed | **+26.46** | [+23.11, +29.84] | ✅ |
| 20 | `densenet121+Bit4` | AdaBudget-V2-M1M2 vs MI-fixed | **+30.59** | [+27.19, +34.06] | ✅ |
| 20 | `vit_b_16+JPEG75` | AdaBudget-V2-M1M2 vs MI-fixed | **+8.56** | [+6.38, +10.81] | ✅ |
| 20 | `resnet50` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **-2.10** | [-4.34, +0.12] | — |
| 20 | `densenet121` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **-3.00** | [-4.76, -1.26] | ✅ |
| 20 | `vit_b_16` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **-3.51** | [-5.46, -1.55] | ✅ |
| 20 | `swin_t` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **-5.14** | [-7.47, -2.82] | ✅ |
| 20 | `convnext_tiny` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **-2.55** | [-4.89, -0.12] | ✅ |
| 20 | `densenet121+JPEG75` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **-3.44** | [-5.67, -1.30] | ✅ |
| 20 | `densenet121+Bit4` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **-2.83** | [-4.90, -0.78] | ✅ |
| 20 | `vit_b_16+JPEG75` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **-2.70** | [-4.81, -0.67] | ✅ |
| 20 | `resnet50` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **-2.10** | [-4.34, +0.12] | — |
| 20 | `densenet121` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **-3.00** | [-4.76, -1.26] | ✅ |
| 20 | `vit_b_16` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **-3.51** | [-5.46, -1.55] | ✅ |
| 20 | `swin_t` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **-5.14** | [-7.47, -2.82] | ✅ |
| 20 | `convnext_tiny` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **-2.55** | [-4.89, -0.12] | ✅ |
| 20 | `densenet121+JPEG75` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **-3.44** | [-5.67, -1.30] | ✅ |
| 20 | `densenet121+Bit4` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **-2.83** | [-4.90, -0.78] | ✅ |
| 20 | `vit_b_16+JPEG75` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **-2.70** | [-4.81, -0.67] | ✅ |
| 20 | `resnet50` | AdaBudget-V2-Hybrid vs MI-fixed | **+24.62** | [+21.66, +27.69] | ✅ |
| 20 | `densenet121` | AdaBudget-V2-Hybrid vs MI-fixed | **+27.03** | [+23.82, +30.26] | ✅ |
| 20 | `vit_b_16` | AdaBudget-V2-Hybrid vs MI-fixed | **+7.35** | [+5.18, +9.55] | ✅ |
| 20 | `swin_t` | AdaBudget-V2-Hybrid vs MI-fixed | **+17.11** | [+14.13, +20.07] | ✅ |
| 20 | `convnext_tiny` | AdaBudget-V2-Hybrid vs MI-fixed | **+19.93** | [+17.07, +22.82] | ✅ |
| 20 | `densenet121+JPEG75` | AdaBudget-V2-Hybrid vs MI-fixed | **+19.44** | [+16.24, +22.69] | ✅ |
| 20 | `densenet121+Bit4` | AdaBudget-V2-Hybrid vs MI-fixed | **+26.35** | [+23.17, +29.62] | ✅ |
| 20 | `vit_b_16+JPEG75` | AdaBudget-V2-Hybrid vs MI-fixed | **+6.98** | [+4.89, +9.10] | ✅ |
| 20 | `resnet50` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **-8.63** | [-11.32, -5.98] | ✅ |
| 20 | `densenet121` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **-6.38** | [-8.62, -4.20] | ✅ |
| 20 | `vit_b_16` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **-6.26** | [-8.49, -4.03] | ✅ |
| 20 | `swin_t` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **-3.71** | [-6.48, -0.96] | ✅ |
| 20 | `convnext_tiny` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **-2.78** | [-5.50, +0.00] | — |
| 20 | `densenet121+JPEG75` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **-10.45** | [-13.24, -7.69] | ✅ |
| 20 | `densenet121+Bit4` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **-7.07** | [-9.58, -4.58] | ✅ |
| 20 | `vit_b_16+JPEG75` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **-4.28** | [-6.43, -2.16] | ✅ |
| 20 | `resnet50` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **-8.63** | [-11.32, -5.98] | ✅ |
| 20 | `densenet121` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **-6.38** | [-8.62, -4.20] | ✅ |
| 20 | `vit_b_16` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **-6.26** | [-8.49, -4.03] | ✅ |
| 20 | `swin_t` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **-3.71** | [-6.48, -0.96] | ✅ |
| 20 | `convnext_tiny` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **-2.78** | [-5.50, +0.00] | — |
| 20 | `densenet121+JPEG75` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **-10.45** | [-13.24, -7.69] | ✅ |
| 20 | `densenet121+Bit4` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **-7.07** | [-9.58, -4.58] | ✅ |
| 20 | `vit_b_16+JPEG75` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **-4.28** | [-6.43, -2.16] | ✅ |
| 20 | `resnet50` | AdaBudget-BSR vs MI-fixed | **+28.24** | [+25.17, +31.33] | ✅ |
| 20 | `densenet121` | AdaBudget-BSR vs MI-fixed | **+30.66** | [+27.49, +33.96] | ✅ |
| 20 | `vit_b_16` | AdaBudget-BSR vs MI-fixed | **+9.88** | [+7.79, +12.02] | ✅ |
| 20 | `swin_t` | AdaBudget-BSR vs MI-fixed | **+19.38** | [+16.42, +22.36] | ✅ |
| 20 | `convnext_tiny` | AdaBudget-BSR vs MI-fixed | **+21.21** | [+18.21, +24.14] | ✅ |
| 20 | `densenet121+JPEG75` | AdaBudget-BSR vs MI-fixed | **+24.21** | [+21.08, +27.44] | ✅ |
| 20 | `densenet121+Bit4` | AdaBudget-BSR vs MI-fixed | **+31.36** | [+28.18, +34.69] | ✅ |
| 20 | `vit_b_16+JPEG75` | AdaBudget-BSR vs MI-fixed | **+8.78** | [+6.74, +10.84] | ✅ |
| 20 | `resnet50` | AdaBudget-BSR vs BSR-M2-scaled | **-5.02** | [-7.42, -2.67] | ✅ |
| 20 | `densenet121` | AdaBudget-BSR vs BSR-M2-scaled | **-2.75** | [-4.62, -0.99] | ✅ |
| 20 | `vit_b_16` | AdaBudget-BSR vs BSR-M2-scaled | **-3.73** | [-5.86, -1.72] | ✅ |
| 20 | `swin_t` | AdaBudget-BSR vs BSR-M2-scaled | **-1.44** | [-3.98, +1.06] | — |
| 20 | `convnext_tiny` | AdaBudget-BSR vs BSR-M2-scaled | **-1.51** | [-4.11, +1.06] | — |
| 20 | `densenet121+JPEG75` | AdaBudget-BSR vs BSR-M2-scaled | **-5.69** | [-8.33, -3.24] | ✅ |
| 20 | `densenet121+Bit4` | AdaBudget-BSR vs BSR-M2-scaled | **-2.06** | [-4.20, +0.00] | — |
| 20 | `vit_b_16+JPEG75` | AdaBudget-BSR vs BSR-M2-scaled | **-2.48** | [-4.54, -0.45] | ✅ |
| 20 | `resnet50` | AdaBudget-BSR vs BSR-M2-fixed | **-5.02** | [-7.42, -2.67] | ✅ |
| 20 | `densenet121` | AdaBudget-BSR vs BSR-M2-fixed | **-2.75** | [-4.62, -0.99] | ✅ |
| 20 | `vit_b_16` | AdaBudget-BSR vs BSR-M2-fixed | **-3.73** | [-5.86, -1.72] | ✅ |
| 20 | `swin_t` | AdaBudget-BSR vs BSR-M2-fixed | **-1.44** | [-3.98, +1.06] | — |
| 20 | `convnext_tiny` | AdaBudget-BSR vs BSR-M2-fixed | **-1.51** | [-4.11, +1.06] | — |
| 20 | `densenet121+JPEG75` | AdaBudget-BSR vs BSR-M2-fixed | **-5.69** | [-8.33, -3.24] | ✅ |
| 20 | `densenet121+Bit4` | AdaBudget-BSR vs BSR-M2-fixed | **-2.06** | [-4.20, +0.00] | — |
| 20 | `vit_b_16+JPEG75` | AdaBudget-BSR vs BSR-M2-fixed | **-2.48** | [-4.54, -0.45] | ✅ |
| 40 | `resnet50` | AdaBudget-V2-M1M2 vs MI-fixed | **+37.11** | [+33.76, +40.50] | ✅ |
| 40 | `densenet121` | AdaBudget-V2-M1M2 vs MI-fixed | **+35.67** | [+32.26, +39.10] | ✅ |
| 40 | `vit_b_16` | AdaBudget-V2-M1M2 vs MI-fixed | **+12.40** | [+9.91, +14.90] | ✅ |
| 40 | `swin_t` | AdaBudget-V2-M1M2 vs MI-fixed | **+22.01** | [+18.86, +25.15] | ✅ |
| 40 | `convnext_tiny` | AdaBudget-V2-M1M2 vs MI-fixed | **+25.03** | [+21.68, +28.42] | ✅ |
| 40 | `densenet121+JPEG75` | AdaBudget-V2-M1M2 vs MI-fixed | **+33.20** | [+29.60, +36.73] | ✅ |
| 40 | `densenet121+Bit4` | AdaBudget-V2-M1M2 vs MI-fixed | **+38.82** | [+35.39, +42.34] | ✅ |
| 40 | `vit_b_16+JPEG75` | AdaBudget-V2-M1M2 vs MI-fixed | **+10.36** | [+8.02, +12.77] | ✅ |
| 40 | `resnet50` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **-1.63** | [-3.45, +0.12] | — |
| 40 | `densenet121` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **-1.50** | [-2.99, -0.12] | ✅ |
| 40 | `vit_b_16` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **-3.18** | [-5.07, -1.31] | ✅ |
| 40 | `swin_t` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **-3.47** | [-5.91, -1.08] | ✅ |
| 40 | `convnext_tiny` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **-3.13** | [-5.64, -0.70] | ✅ |
| 40 | `densenet121+JPEG75` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **-1.59** | [-3.58, +0.39] | — |
| 40 | `densenet121+Bit4` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **-1.93** | [-3.46, -0.51] | ✅ |
| 40 | `vit_b_16+JPEG75` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **-2.25** | [-4.38, -0.11] | ✅ |
| 40 | `resnet50` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **-0.70** | [-2.48, +1.04] | — |
| 40 | `densenet121` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **-0.13** | [-1.80, +1.53] | — |
| 40 | `vit_b_16` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **-2.74** | [-4.72, -0.77] | ✅ |
| 40 | `swin_t` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **-1.32** | [-3.62, +0.96] | — |
| 40 | `convnext_tiny` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **-0.93** | [-3.26, +1.36] | — |
| 40 | `densenet121+JPEG75` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **-0.93** | [-2.86, +0.95] | — |
| 40 | `densenet121+Bit4` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **+0.00** | [-1.73, +1.72] | — |
| 40 | `vit_b_16+JPEG75` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **-1.35** | [-3.46, +0.78] | — |
| 40 | `resnet50` | AdaBudget-V2-Hybrid vs MI-fixed | **+33.14** | [+29.89, +36.39] | ✅ |
| 40 | `densenet121` | AdaBudget-V2-Hybrid vs MI-fixed | **+34.04** | [+30.69, +37.42] | ✅ |
| 40 | `vit_b_16` | AdaBudget-V2-Hybrid vs MI-fixed | **+10.98** | [+8.62, +13.36] | ✅ |
| 40 | `swin_t` | AdaBudget-V2-Hybrid vs MI-fixed | **+24.64** | [+21.53, +27.77] | ✅ |
| 40 | `convnext_tiny` | AdaBudget-V2-Hybrid vs MI-fixed | **+25.72** | [+22.62, +28.85] | ✅ |
| 40 | `densenet121+JPEG75` | AdaBudget-V2-Hybrid vs MI-fixed | **+31.22** | [+27.79, +34.62] | ✅ |
| 40 | `densenet121+Bit4` | AdaBudget-V2-Hybrid vs MI-fixed | **+36.63** | [+33.20, +40.05] | ✅ |
| 40 | `vit_b_16+JPEG75` | AdaBudget-V2-Hybrid vs MI-fixed | **+8.90** | [+6.65, +11.20] | ✅ |
| 40 | `resnet50` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **-5.60** | [-7.87, -3.39] | ✅ |
| 40 | `densenet121` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **-3.13** | [-4.92, -1.48] | ✅ |
| 40 | `vit_b_16` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **-4.61** | [-6.93, -2.28] | ✅ |
| 40 | `swin_t` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **-0.84** | [-3.47, +1.82] | — |
| 40 | `convnext_tiny` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **-2.43** | [-5.09, +0.24] | — |
| 40 | `densenet121+JPEG75` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **-3.57** | [-5.94, -1.21] | ✅ |
| 40 | `densenet121+Bit4` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **-4.11** | [-6.00, -2.33] | ✅ |
| 40 | `vit_b_16+JPEG75` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **-3.72** | [-6.03, -1.36] | ✅ |
| 40 | `resnet50` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **-4.67** | [-7.08, -2.33] | ✅ |
| 40 | `densenet121` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **-1.75** | [-3.67, +0.12] | — |
| 40 | `vit_b_16` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **-4.17** | [-6.37, -2.02] | ✅ |
| 40 | `swin_t` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **+1.32** | [-1.30, +3.94] | — |
| 40 | `convnext_tiny` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **-0.23** | [-2.94, +2.54] | — |
| 40 | `densenet121+JPEG75` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **-2.91** | [-5.22, -0.66] | ✅ |
| 40 | `densenet121+Bit4` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **-2.19** | [-4.12, -0.38] | ✅ |
| 40 | `vit_b_16+JPEG75` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **-2.82** | [-4.95, -0.67] | ✅ |
| 40 | `resnet50` | AdaBudget-BSR vs MI-fixed | **+33.61** | [+30.45, +36.85] | ✅ |
| 40 | `densenet121` | AdaBudget-BSR vs MI-fixed | **+34.79** | [+31.44, +38.11] | ✅ |
| 40 | `vit_b_16` | AdaBudget-BSR vs MI-fixed | **+13.83** | [+11.40, +16.32] | ✅ |
| 40 | `swin_t` | AdaBudget-BSR vs MI-fixed | **+24.16** | [+20.98, +27.39] | ✅ |
| 40 | `convnext_tiny` | AdaBudget-BSR vs MI-fixed | **+25.61** | [+22.51, +28.70] | ✅ |
| 40 | `densenet121+JPEG75` | AdaBudget-BSR vs MI-fixed | **+32.14** | [+28.84, +35.49] | ✅ |
| 40 | `densenet121+Bit4` | AdaBudget-BSR vs MI-fixed | **+37.15** | [+33.76, +40.58] | ✅ |
| 40 | `vit_b_16+JPEG75` | AdaBudget-BSR vs MI-fixed | **+10.92** | [+8.68, +13.24] | ✅ |
| 40 | `resnet50` | AdaBudget-BSR vs BSR-M2-scaled | **-5.13** | [-7.39, -2.97] | ✅ |
| 40 | `densenet121` | AdaBudget-BSR vs BSR-M2-scaled | **-2.38** | [-4.12, -0.75] | ✅ |
| 40 | `vit_b_16` | AdaBudget-BSR vs BSR-M2-scaled | **-1.76** | [-4.03, +0.54] | — |
| 40 | `swin_t` | AdaBudget-BSR vs BSR-M2-scaled | **-1.32** | [-3.96, +1.31] | — |
| 40 | `convnext_tiny` | AdaBudget-BSR vs BSR-M2-scaled | **-2.55** | [-5.18, +0.00] | — |
| 40 | `densenet121+JPEG75` | AdaBudget-BSR vs BSR-M2-scaled | **-2.65** | [-5.02, -0.40] | ✅ |
| 40 | `densenet121+Bit4` | AdaBudget-BSR vs BSR-M2-scaled | **-3.60** | [-5.49, -1.82] | ✅ |
| 40 | `vit_b_16+JPEG75` | AdaBudget-BSR vs BSR-M2-scaled | **-1.69** | [-3.93, +0.56] | — |
| 40 | `resnet50` | AdaBudget-BSR vs BSR-M2-fixed | **-4.20** | [-6.50, -1.91] | ✅ |
| 40 | `densenet121` | AdaBudget-BSR vs BSR-M2-fixed | **-1.00** | [-2.93, +0.89] | — |
| 40 | `vit_b_16` | AdaBudget-BSR vs BSR-M2-fixed | **-1.32** | [-3.52, +0.87] | — |
| 40 | `swin_t` | AdaBudget-BSR vs BSR-M2-fixed | **+0.84** | [-1.79, +3.44] | — |
| 40 | `convnext_tiny` | AdaBudget-BSR vs BSR-M2-fixed | **-0.35** | [-2.96, +2.29] | — |
| 40 | `densenet121+JPEG75` | AdaBudget-BSR vs BSR-M2-fixed | **-1.98** | [-4.22, +0.13] | — |
| 40 | `densenet121+Bit4` | AdaBudget-BSR vs BSR-M2-fixed | **-1.67** | [-3.62, +0.13] | — |
| 40 | `vit_b_16+JPEG75` | AdaBudget-BSR vs BSR-M2-fixed | **-0.79** | [-2.94, +1.35] | — |
| 80 | `resnet50` | AdaBudget-V2-M1M2 vs MI-fixed | **+38.97** | [+35.59, +42.42] | ✅ |
| 80 | `densenet121` | AdaBudget-V2-M1M2 vs MI-fixed | **+37.30** | [+33.98, +40.75] | ✅ |
| 80 | `vit_b_16` | AdaBudget-V2-M1M2 vs MI-fixed | **+16.03** | [+13.40, +18.76] | ✅ |
| 80 | `swin_t` | AdaBudget-V2-M1M2 vs MI-fixed | **+26.08** | [+22.88, +29.30] | ✅ |
| 80 | `convnext_tiny` | AdaBudget-V2-M1M2 vs MI-fixed | **+29.90** | [+26.58, +33.26] | ✅ |
| 80 | `densenet121+JPEG75` | AdaBudget-V2-M1M2 vs MI-fixed | **+35.98** | [+32.50, +39.48] | ✅ |
| 80 | `densenet121+Bit4` | AdaBudget-V2-M1M2 vs MI-fixed | **+40.10** | [+36.75, +43.56] | ✅ |
| 80 | `vit_b_16+JPEG75` | AdaBudget-V2-M1M2 vs MI-fixed | **+12.73** | [+10.14, +15.33] | ✅ |
| 80 | `resnet50` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **-1.75** | [-3.52, +0.00] | — |
| 80 | `densenet121` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **+0.25** | [-1.12, +1.55] | — |
| 80 | `vit_b_16` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **-1.43** | [-3.36, +0.54] | — |
| 80 | `swin_t` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **-2.51** | [-4.83, -0.35] | ✅ |
| 80 | `convnext_tiny` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **+0.35** | [-1.95, +2.56] | — |
| 80 | `densenet121+JPEG75` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **-1.59** | [-3.53, +0.27] | — |
| 80 | `densenet121+Bit4` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **+0.77** | [-0.77, +2.33] | — |
| 80 | `vit_b_16+JPEG75` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **-0.34** | [-2.37, +1.69] | — |
| 80 | `resnet50` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **-1.98** | [-3.82, -0.12] | ✅ |
| 80 | `densenet121` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **+0.75** | [-0.64, +2.18] | — |
| 80 | `vit_b_16` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **+2.31** | [+0.33, +4.25] | ✅ |
| 80 | `swin_t` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **-0.12** | [-2.47, +2.27] | — |
| 80 | `convnext_tiny` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **+1.39** | [-0.71, +3.54] | — |
| 80 | `densenet121+JPEG75` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **+1.59** | [-0.27, +3.46] | — |
| 80 | `densenet121+Bit4` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **+2.19** | [+0.64, +3.80] | ✅ |
| 80 | `vit_b_16+JPEG75` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **-0.23** | [-2.10, +1.69] | — |
| 80 | `resnet50` | AdaBudget-V2-Hybrid vs MI-fixed | **+38.16** | [+34.83, +41.55] | ✅ |
| 80 | `densenet121` | AdaBudget-V2-Hybrid vs MI-fixed | **+36.92** | [+33.59, +40.30] | ✅ |
| 80 | `vit_b_16` | AdaBudget-V2-Hybrid vs MI-fixed | **+16.25** | [+13.72, +18.90] | ✅ |
| 80 | `swin_t` | AdaBudget-V2-Hybrid vs MI-fixed | **+29.31** | [+26.00, +32.65] | ✅ |
| 80 | `convnext_tiny` | AdaBudget-V2-Hybrid vs MI-fixed | **+31.05** | [+27.84, +34.35] | ✅ |
| 80 | `densenet121+JPEG75` | AdaBudget-V2-Hybrid vs MI-fixed | **+35.45** | [+31.99, +38.90] | ✅ |
| 80 | `densenet121+Bit4` | AdaBudget-V2-Hybrid vs MI-fixed | **+38.43** | [+35.08, +41.93] | ✅ |
| 80 | `vit_b_16+JPEG75` | AdaBudget-V2-Hybrid vs MI-fixed | **+13.51** | [+11.01, +16.08] | ✅ |
| 80 | `resnet50` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **-2.57** | [-4.55, -0.60] | ✅ |
| 80 | `densenet121` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **-0.13** | [-1.60, +1.37] | — |
| 80 | `vit_b_16` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **-1.21** | [-3.49, +1.10] | — |
| 80 | `swin_t` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **+0.72** | [-1.81, +3.31] | — |
| 80 | `convnext_tiny` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **+1.51** | [-0.91, +3.89] | — |
| 80 | `densenet121+JPEG75` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **-2.12** | [-4.12, -0.13] | ✅ |
| 80 | `densenet121+Bit4` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **-0.90** | [-2.60, +0.78] | — |
| 80 | `vit_b_16+JPEG75` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **+0.45** | [-1.78, +2.70] | — |
| 80 | `resnet50` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **-2.80** | [-4.90, -0.71] | ✅ |
| 80 | `densenet121` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **+0.38** | [-1.25, +1.98] | — |
| 80 | `vit_b_16` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **+2.52** | [+0.22, +4.89] | ✅ |
| 80 | `swin_t` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **+3.11** | [+0.36, +5.87] | ✅ |
| 80 | `convnext_tiny` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **+2.55** | [+0.11, +5.06] | ✅ |
| 80 | `densenet121+JPEG75` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **+1.06** | [-1.24, +3.43] | — |
| 80 | `densenet121+Bit4` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **+0.51** | [-1.43, +2.43] | — |
| 80 | `vit_b_16+JPEG75` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **+0.56** | [-1.69, +2.90] | — |
| 80 | `resnet50` | AdaBudget-BSR vs MI-fixed | **+38.97** | [+35.60, +42.34] | ✅ |
| 80 | `densenet121` | AdaBudget-BSR vs MI-fixed | **+36.05** | [+32.75, +39.42] | ✅ |
| 80 | `vit_b_16` | AdaBudget-BSR vs MI-fixed | **+14.82** | [+12.25, +17.42] | ✅ |
| 80 | `swin_t` | AdaBudget-BSR vs MI-fixed | **+28.83** | [+25.63, +32.06] | ✅ |
| 80 | `convnext_tiny` | AdaBudget-BSR vs MI-fixed | **+29.78** | [+26.53, +33.06] | ✅ |
| 80 | `densenet121+JPEG75` | AdaBudget-BSR vs MI-fixed | **+34.66** | [+31.26, +38.10] | ✅ |
| 80 | `densenet121+Bit4` | AdaBudget-BSR vs MI-fixed | **+37.40** | [+34.03, +40.91] | ✅ |
| 80 | `vit_b_16+JPEG75` | AdaBudget-BSR vs MI-fixed | **+12.95** | [+10.52, +15.45] | ✅ |
| 80 | `resnet50` | AdaBudget-BSR vs BSR-M2-scaled | **-1.75** | [-3.85, +0.23] | — |
| 80 | `densenet121` | AdaBudget-BSR vs BSR-M2-scaled | **-1.00** | [-2.64, +0.62] | — |
| 80 | `vit_b_16` | AdaBudget-BSR vs BSR-M2-scaled | **-2.63** | [-5.00, -0.33] | ✅ |
| 80 | `swin_t` | AdaBudget-BSR vs BSR-M2-scaled | **+0.24** | [-2.29, +2.83] | — |
| 80 | `convnext_tiny` | AdaBudget-BSR vs BSR-M2-scaled | **+0.23** | [-2.21, +2.64] | — |
| 80 | `densenet121+JPEG75` | AdaBudget-BSR vs BSR-M2-scaled | **-2.91** | [-5.17, -0.79] | ✅ |
| 80 | `densenet121+Bit4` | AdaBudget-BSR vs BSR-M2-scaled | **-1.93** | [-3.80, -0.13] | ✅ |
| 80 | `vit_b_16+JPEG75` | AdaBudget-BSR vs BSR-M2-scaled | **-0.11** | [-2.48, +2.25] | — |
| 80 | `resnet50` | AdaBudget-BSR vs BSR-M2-fixed | **-1.98** | [-4.12, +0.12] | — |
| 80 | `densenet121` | AdaBudget-BSR vs BSR-M2-fixed | **-0.50** | [-2.24, +1.23] | — |
| 80 | `vit_b_16` | AdaBudget-BSR vs BSR-M2-fixed | **+1.10** | [-1.31, +3.46] | — |
| 80 | `swin_t` | AdaBudget-BSR vs BSR-M2-fixed | **+2.63** | [+0.00, +5.43] | — |
| 80 | `convnext_tiny` | AdaBudget-BSR vs BSR-M2-fixed | **+1.27** | [-1.27, +3.82] | — |
| 80 | `densenet121+JPEG75` | AdaBudget-BSR vs BSR-M2-fixed | **+0.26** | [-2.02, +2.55] | — |
| 80 | `densenet121+Bit4` | AdaBudget-BSR vs BSR-M2-fixed | **-0.51** | [-2.65, +1.58] | — |
| 80 | `vit_b_16+JPEG75` | AdaBudget-BSR vs BSR-M2-fixed | **+0.00** | [-2.34, +2.38] | — |
