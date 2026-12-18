# ImageNet-1K（224×224, N=1000, ε=16/255）主实验报告：代理 `resnet50`

无防御黑盒目标：`vgg16_bn, densenet121, vit_b_16, swin_t, convnext_tiny`
输入净化防御目标：`densenet121+JPEG75, densenet121+Bit4, vit_b_16+JPEG75`

| G | 方法 | 白盒 ASR | **全黑盒均分** | CNN 均分 | **ViT/Swin 均分** | **防御均分** | vgg16_bn | densenet121 | vit_b_16 | swin_t | convnext_tiny | 耗时(s) |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 20 | MI-fixed | 100.00% | 32.53% | 41.98% | 18.35% | 32.22% | 49.00% | 48.31% | 12.18% | 24.52% | 28.62% | 204.5 |
| 20 | MI-scaled | 100.00% | 28.45% | 36.16% | 16.90% | 28.26% | 43.52% | 40.05% | 11.31% | 22.49% | 24.91% | 203.5 |
| 20 | DI-M1-fixed | 99.18% | 59.07% | 72.13% | 39.49% | 59.29% | 74.94% | 77.72% | 31.61% | 47.37% | 63.73% | 193.2 |
| 20 | SIM-M2-fixed | 99.88% | 35.49% | 44.95% | 21.29% | 36.35% | 50.87% | 51.31% | 14.82% | 27.75% | 32.68% | 202.0 |
| 20 | BSR-M2-scaled | 89.85% | 63.83% | 76.27% | 45.16% | 62.89% | 81.55% | 81.23% | 36.00% | 54.31% | 66.05% | 218.4 |
| 20 | BSR-M2-fixed | 89.85% | 63.83% | 76.27% | 45.16% | 62.85% | 81.55% | 81.23% | 36.00% | 54.31% | 66.05% | 209.8 |
| 20 | AdaBudget-SIM | 100.00% | 35.40% | 44.99% | 21.03% | 35.07% | 52.37% | 49.69% | 13.94% | 28.11% | 32.91% | 197.0 |
| 20 | AdaBudget-BSR | 96.03% | 60.30% | 73.86% | 39.96% | 58.38% | 78.55% | 78.60% | 30.41% | 49.52% | 64.43% | 209.8 |
| 20 | AdaBudget-V2-M1M2 | 97.20% | **67.62%** | 83.19% | 44.26% | 68.44% | 90.77% | 89.61% | 34.58% | 53.95% | 69.18% | 187.3 |
| 20 | AdaBudget-V2-Hybrid | 99.30% | 64.39% | 80.26% | 40.60% | 63.52% | 86.41% | 86.23% | 29.64% | 51.56% | 68.13% | 185.2 |
| 40 | MI-fixed | 100.00% | 31.48% | 40.62% | 17.76% | 33.03% | 48.88% | 46.81% | 11.96% | 23.56% | 26.19% | 596.0 |
| 40 | MI-scaled | 100.00% | 26.51% | 33.09% | 16.65% | 27.11% | 40.27% | 36.17% | 11.53% | 21.77% | 22.83% | 375.0 |
| 40 | DI-M1-fixed | 100.00% | 62.74% | 78.95% | 38.42% | 62.82% | 82.42% | 83.85% | 30.08% | 46.77% | 70.57% | 380.5 |
| 40 | SIM-M2-fixed | 100.00% | 35.80% | 45.82% | 20.76% | 37.22% | 53.37% | 51.31% | 14.60% | 26.91% | 32.79% | 376.0 |
| 40 | BSR-M2-scaled | 93.58% | 69.15% | 81.10% | 51.21% | 67.28% | 86.03% | 84.86% | 41.05% | 61.36% | 72.42% | 392.7 |
| 40 | BSR-M2-fixed | 97.90% | 72.79% | 87.20% | 51.18% | 72.32% | 91.52% | 91.86% | 40.40% | 61.96% | 78.22% | 396.3 |
| 40 | AdaBudget-SIM | 100.00% | 35.24% | 45.50% | 19.84% | 36.67% | 52.24% | 51.94% | 13.61% | 26.08% | 32.33% | 378.0 |
| 40 | AdaBudget-BSR | 99.07% | 70.90% | 86.38% | 47.69% | 69.88% | 90.40% | 90.86% | 36.88% | 58.49% | 77.87% | 391.8 |
| 40 | AdaBudget-V2-M1M2 | 98.72% | **73.03%** | 88.31% | 50.11% | 72.77% | 92.39% | 93.74% | 40.18% | 60.05% | 78.79% | 375.5 |
| 40 | AdaBudget-V2-Hybrid | 98.72% | 70.47% | 86.77% | 46.04% | 68.75% | 92.02% | 90.99% | 33.70% | 58.37% | 77.29% | 369.2 |
| 80 | MI-fixed | 100.00% | 32.21% | 42.18% | 17.26% | 34.02% | 50.87% | 48.31% | 11.31% | 23.21% | 27.35% | 768.3 |
| 80 | MI-scaled | 100.00% | 25.31% | 31.83% | 15.53% | 26.10% | 38.15% | 35.79% | 11.09% | 19.98% | 21.55% | 758.6 |
| 80 | DI-M1-fixed | 100.00% | 65.40% | 83.09% | 38.86% | 64.87% | 85.66% | 87.61% | 29.64% | 48.09% | 76.01% | 753.9 |
| 80 | SIM-M2-fixed | 100.00% | 34.84% | 45.02% | 19.58% | 36.29% | 53.37% | 50.06% | 14.16% | 25.00% | 31.63% | 744.3 |
| 80 | BSR-M2-scaled | 96.73% | 74.00% | 85.21% | 57.20% | 72.17% | 88.90% | 88.74% | 47.53% | 66.87% | 77.98% | 780.5 |
| 80 | BSR-M2-fixed | 99.65% | 74.51% | 91.52% | 49.00% | 74.89% | 96.76% | 97.37% | 38.20% | 59.81% | 80.42% | 780.8 |
| 80 | AdaBudget-SIM | 100.00% | 35.02% | 45.16% | 19.81% | 36.45% | 53.49% | 52.44% | 14.27% | 25.36% | 29.55% | 746.7 |
| 80 | AdaBudget-BSR | 99.88% | 74.04% | 91.35% | 48.06% | 72.78% | 96.13% | 96.12% | 36.66% | 59.45% | 81.81% | 780.7 |
| 80 | AdaBudget-V2-M1M2 | 99.18% | **76.67%** | 90.98% | 55.21% | 75.53% | 95.51% | 95.49% | 43.80% | 66.63% | 81.92% | 740.9 |
| 80 | AdaBudget-V2-Hybrid | 99.53% | 74.79% | 89.86% | 52.18% | 73.94% | 94.14% | 93.87% | 40.72% | 63.64% | 81.58% | 742.1 |

## 配对 Bootstrap 95% CI 显著性检验（AdaBudget-BSR vs 核心基线）

| G | 目标 | 对比 | Δ (pp) | 95% CI (pp) | 显著 |
|---:|---|---|---:|---:|:---:|
| 20 | `vgg16_bn` | AdaBudget-V2-M1M2 vs MI-fixed | **+41.77** | [+38.30, +45.30] | ✅ |
| 20 | `densenet121` | AdaBudget-V2-M1M2 vs MI-fixed | **+41.30** | [+37.93, +44.70] | ✅ |
| 20 | `vit_b_16` | AdaBudget-V2-M1M2 vs MI-fixed | **+22.39** | [+19.60, +25.25] | ✅ |
| 20 | `swin_t` | AdaBudget-V2-M1M2 vs MI-fixed | **+29.43** | [+26.32, +32.57] | ✅ |
| 20 | `convnext_tiny` | AdaBudget-V2-M1M2 vs MI-fixed | **+40.56** | [+37.21, +44.00] | ✅ |
| 20 | `densenet121+JPEG75` | AdaBudget-V2-M1M2 vs MI-fixed | **+43.25** | [+39.68, +46.88] | ✅ |
| 20 | `densenet121+Bit4` | AdaBudget-V2-M1M2 vs MI-fixed | **+44.34** | [+40.81, +47.88] | ✅ |
| 20 | `vit_b_16+JPEG75` | AdaBudget-V2-M1M2 vs MI-fixed | **+21.06** | [+18.38, +23.78] | ✅ |
| 20 | `vgg16_bn` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **+9.23** | [+7.08, +11.44] | ✅ |
| 20 | `densenet121` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **+8.39** | [+6.37, +10.48] | ✅ |
| 20 | `vit_b_16` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **-1.43** | [-3.61, +0.76] | — |
| 20 | `swin_t` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **-0.36** | [-2.56, +1.81] | — |
| 20 | `convnext_tiny` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **+3.13** | [+0.93, +5.38] | ✅ |
| 20 | `densenet121+JPEG75` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **+9.66** | [+7.29, +12.03] | ✅ |
| 20 | `densenet121+Bit4` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **+8.35** | [+6.21, +10.55] | ✅ |
| 20 | `vit_b_16+JPEG75` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **-1.35** | [-3.39, +0.68] | — |
| 20 | `vgg16_bn` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **+9.23** | [+7.08, +11.44] | ✅ |
| 20 | `densenet121` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **+8.39** | [+6.37, +10.48] | ✅ |
| 20 | `vit_b_16` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **-1.43** | [-3.61, +0.76] | — |
| 20 | `swin_t` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **-0.36** | [-2.56, +1.81] | — |
| 20 | `convnext_tiny` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **+3.13** | [+0.93, +5.38] | ✅ |
| 20 | `densenet121+JPEG75` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **+9.66** | [+7.29, +12.03] | ✅ |
| 20 | `densenet121+Bit4` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **+8.35** | [+6.21, +10.55] | ✅ |
| 20 | `vit_b_16+JPEG75` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **-1.24** | [-3.28, +0.80] | — |
| 20 | `vgg16_bn` | AdaBudget-V2-Hybrid vs MI-fixed | **+37.41** | [+33.95, +40.83] | ✅ |
| 20 | `densenet121` | AdaBudget-V2-Hybrid vs MI-fixed | **+37.92** | [+34.63, +41.31] | ✅ |
| 20 | `vit_b_16` | AdaBudget-V2-Hybrid vs MI-fixed | **+17.45** | [+14.93, +20.07] | ✅ |
| 20 | `swin_t` | AdaBudget-V2-Hybrid vs MI-fixed | **+27.03** | [+24.03, +30.09] | ✅ |
| 20 | `convnext_tiny` | AdaBudget-V2-Hybrid vs MI-fixed | **+39.51** | [+36.21, +42.89] | ✅ |
| 20 | `densenet121+JPEG75` | AdaBudget-V2-Hybrid vs MI-fixed | **+36.90** | [+33.55, +40.37] | ✅ |
| 20 | `densenet121+Bit4` | AdaBudget-V2-Hybrid vs MI-fixed | **+41.00** | [+37.56, +44.52] | ✅ |
| 20 | `vit_b_16+JPEG75` | AdaBudget-V2-Hybrid vs MI-fixed | **+15.99** | [+13.60, +18.44] | ✅ |
| 20 | `vgg16_bn` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **+4.86** | [+2.71, +7.04] | ✅ |
| 20 | `densenet121` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **+5.01** | [+2.72, +7.37] | ✅ |
| 20 | `vit_b_16` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **-6.37** | [-8.87, -3.87] | ✅ |
| 20 | `swin_t` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **-2.75** | [-5.24, -0.24] | ✅ |
| 20 | `convnext_tiny` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **+2.09** | [-0.24, +4.46] | — |
| 20 | `densenet121+JPEG75` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **+3.31** | [+0.81, +5.81] | ✅ |
| 20 | `densenet121+Bit4` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **+5.01** | [+2.64, +7.46] | ✅ |
| 20 | `vit_b_16+JPEG75` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **-6.42** | [-8.73, -4.13] | ✅ |
| 20 | `vgg16_bn` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **+4.86** | [+2.71, +7.04] | ✅ |
| 20 | `densenet121` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **+5.01** | [+2.72, +7.37] | ✅ |
| 20 | `vit_b_16` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **-6.37** | [-8.87, -3.87] | ✅ |
| 20 | `swin_t` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **-2.75** | [-5.24, -0.24] | ✅ |
| 20 | `convnext_tiny` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **+2.09** | [-0.24, +4.46] | — |
| 20 | `densenet121+JPEG75` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **+3.31** | [+0.81, +5.81] | ✅ |
| 20 | `densenet121+Bit4` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **+5.01** | [+2.64, +7.46] | ✅ |
| 20 | `vit_b_16+JPEG75` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **-6.31** | [-8.62, -4.01] | ✅ |
| 20 | `vgg16_bn` | AdaBudget-BSR vs MI-fixed | **+29.55** | [+26.34, +32.84] | ✅ |
| 20 | `densenet121` | AdaBudget-BSR vs MI-fixed | **+30.29** | [+27.12, +33.54] | ✅ |
| 20 | `vit_b_16` | AdaBudget-BSR vs MI-fixed | **+18.22** | [+15.68, +20.86] | ✅ |
| 20 | `swin_t` | AdaBudget-BSR vs MI-fixed | **+25.00** | [+22.05, +28.05] | ✅ |
| 20 | `convnext_tiny` | AdaBudget-BSR vs MI-fixed | **+35.81** | [+32.72, +39.08] | ✅ |
| 20 | `densenet121+JPEG75` | AdaBudget-BSR vs MI-fixed | **+30.69** | [+27.50, +34.02] | ✅ |
| 20 | `densenet121+Bit4` | AdaBudget-BSR vs MI-fixed | **+33.03** | [+29.76, +36.38] | ✅ |
| 20 | `vit_b_16+JPEG75` | AdaBudget-BSR vs MI-fixed | **+14.75** | [+12.33, +17.21] | ✅ |
| 20 | `vgg16_bn` | AdaBudget-BSR vs BSR-M2-scaled | **-2.99** | [-5.39, -0.62] | ✅ |
| 20 | `densenet121` | AdaBudget-BSR vs BSR-M2-scaled | **-2.63** | [-4.98, -0.25] | ✅ |
| 20 | `vit_b_16` | AdaBudget-BSR vs BSR-M2-scaled | **-5.60** | [-7.91, -3.27] | ✅ |
| 20 | `swin_t` | AdaBudget-BSR vs BSR-M2-scaled | **-4.78** | [-7.15, -2.39] | ✅ |
| 20 | `convnext_tiny` | AdaBudget-BSR vs BSR-M2-scaled | **-1.62** | [-3.94, +0.71] | — |
| 20 | `densenet121+JPEG75` | AdaBudget-BSR vs BSR-M2-scaled | **-2.91** | [-5.52, -0.27] | ✅ |
| 20 | `densenet121+Bit4` | AdaBudget-BSR vs BSR-M2-scaled | **-2.96** | [-5.36, -0.51] | ✅ |
| 20 | `vit_b_16+JPEG75` | AdaBudget-BSR vs BSR-M2-scaled | **-7.66** | [-9.89, -5.52] | ✅ |
| 20 | `vgg16_bn` | AdaBudget-BSR vs BSR-M2-fixed | **-2.99** | [-5.39, -0.62] | ✅ |
| 20 | `densenet121` | AdaBudget-BSR vs BSR-M2-fixed | **-2.63** | [-4.98, -0.25] | ✅ |
| 20 | `vit_b_16` | AdaBudget-BSR vs BSR-M2-fixed | **-5.60** | [-7.91, -3.27] | ✅ |
| 20 | `swin_t` | AdaBudget-BSR vs BSR-M2-fixed | **-4.78** | [-7.15, -2.39] | ✅ |
| 20 | `convnext_tiny` | AdaBudget-BSR vs BSR-M2-fixed | **-1.62** | [-3.94, +0.71] | — |
| 20 | `densenet121+JPEG75` | AdaBudget-BSR vs BSR-M2-fixed | **-2.91** | [-5.52, -0.27] | ✅ |
| 20 | `densenet121+Bit4` | AdaBudget-BSR vs BSR-M2-fixed | **-2.96** | [-5.36, -0.51] | ✅ |
| 20 | `vit_b_16+JPEG75` | AdaBudget-BSR vs BSR-M2-fixed | **-7.55** | [-9.76, -5.40] | ✅ |
| 40 | `vgg16_bn` | AdaBudget-V2-M1M2 vs MI-fixed | **+43.52** | [+40.05, +46.90] | ✅ |
| 40 | `densenet121` | AdaBudget-V2-M1M2 vs MI-fixed | **+46.93** | [+43.50, +50.38] | ✅ |
| 40 | `vit_b_16` | AdaBudget-V2-M1M2 vs MI-fixed | **+28.21** | [+25.28, +31.22] | ✅ |
| 40 | `swin_t` | AdaBudget-V2-M1M2 vs MI-fixed | **+36.48** | [+33.22, +39.74] | ✅ |
| 40 | `convnext_tiny` | AdaBudget-V2-M1M2 vs MI-fixed | **+52.61** | [+49.23, +56.12] | ✅ |
| 40 | `densenet121+JPEG75` | AdaBudget-V2-M1M2 vs MI-fixed | **+46.16** | [+42.64, +49.67] | ✅ |
| 40 | `densenet121+Bit4` | AdaBudget-V2-M1M2 vs MI-fixed | **+48.97** | [+45.45, +52.53] | ✅ |
| 40 | `vit_b_16+JPEG75` | AdaBudget-V2-M1M2 vs MI-fixed | **+24.10** | [+21.26, +26.97] | ✅ |
| 40 | `vgg16_bn` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **+6.36** | [+4.42, +8.34] | ✅ |
| 40 | `densenet121` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **+8.89** | [+6.86, +10.99] | ✅ |
| 40 | `vit_b_16` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **-0.88** | [-2.99, +1.22] | — |
| 40 | `swin_t` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **-1.32** | [-3.59, +0.95] | — |
| 40 | `convnext_tiny` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **+6.37** | [+4.31, +8.49] | ✅ |
| 40 | `densenet121+JPEG75` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **+7.80** | [+5.58, +10.06] | ✅ |
| 40 | `densenet121+Bit4` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **+9.13** | [+6.96, +11.33] | ✅ |
| 40 | `vit_b_16+JPEG75` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **-0.45** | [-2.59, +1.73] | — |
| 40 | `vgg16_bn` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **+0.87** | [-0.63, +2.44] | — |
| 40 | `densenet121` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **+1.88** | [+0.61, +3.26] | ✅ |
| 40 | `vit_b_16` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **-0.22** | [-2.17, +1.76] | — |
| 40 | `swin_t` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **-1.91** | [-4.03, +0.24] | — |
| 40 | `convnext_tiny` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **+0.58** | [-1.26, +2.42] | — |
| 40 | `densenet121+JPEG75` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **+1.19** | [-0.66, +3.06] | — |
| 40 | `densenet121+Bit4` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **+1.29** | [-0.13, +2.77] | — |
| 40 | `vit_b_16+JPEG75` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **-1.13** | [-3.09, +0.89] | — |
| 40 | `vgg16_bn` | AdaBudget-V2-Hybrid vs MI-fixed | **+43.14** | [+39.66, +46.49] | ✅ |
| 40 | `densenet121` | AdaBudget-V2-Hybrid vs MI-fixed | **+44.18** | [+40.68, +47.59] | ✅ |
| 40 | `vit_b_16` | AdaBudget-V2-Hybrid vs MI-fixed | **+21.73** | [+19.04, +24.48] | ✅ |
| 40 | `swin_t` | AdaBudget-V2-Hybrid vs MI-fixed | **+34.81** | [+31.59, +38.02] | ✅ |
| 40 | `convnext_tiny` | AdaBudget-V2-Hybrid vs MI-fixed | **+51.10** | [+47.72, +54.60] | ✅ |
| 40 | `densenet121+JPEG75` | AdaBudget-V2-Hybrid vs MI-fixed | **+41.40** | [+37.89, +44.89] | ✅ |
| 40 | `densenet121+Bit4` | AdaBudget-V2-Hybrid vs MI-fixed | **+47.30** | [+43.80, +50.84] | ✅ |
| 40 | `vit_b_16+JPEG75` | AdaBudget-V2-Hybrid vs MI-fixed | **+18.47** | [+15.88, +21.15] | ✅ |
| 40 | `vgg16_bn` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **+5.99** | [+4.11, +7.92] | ✅ |
| 40 | `densenet121` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **+6.13** | [+4.09, +8.21] | ✅ |
| 40 | `vit_b_16` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **-7.35** | [-9.85, -4.92] | ✅ |
| 40 | `swin_t` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **-2.99** | [-5.36, -0.61] | ✅ |
| 40 | `convnext_tiny` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **+4.87** | [+2.73, +7.07] | ✅ |
| 40 | `densenet121+JPEG75` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **+3.04** | [+0.79, +5.33] | ✅ |
| 40 | `densenet121+Bit4` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **+7.46** | [+5.22, +9.65] | ✅ |
| 40 | `vit_b_16+JPEG75` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **-6.08** | [-8.48, -3.71] | ✅ |
| 40 | `vgg16_bn` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **+0.50** | [-1.29, +2.35] | — |
| 40 | `densenet121` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **-0.88** | [-2.70, +0.92] | — |
| 40 | `vit_b_16` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **-6.70** | [-9.10, -4.30] | ✅ |
| 40 | `swin_t` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **-3.59** | [-5.92, -1.19] | ✅ |
| 40 | `convnext_tiny` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **-0.93** | [-3.13, +1.28] | — |
| 40 | `densenet121+JPEG75` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **-3.57** | [-5.99, -1.19] | ✅ |
| 40 | `densenet121+Bit4` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **-0.39** | [-2.29, +1.46] | — |
| 40 | `vit_b_16+JPEG75` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **-6.76** | [-9.14, -4.37] | ✅ |
| 40 | `vgg16_bn` | AdaBudget-BSR vs MI-fixed | **+41.52** | [+38.06, +44.87] | ✅ |
| 40 | `densenet121` | AdaBudget-BSR vs MI-fixed | **+44.06** | [+40.58, +47.48] | ✅ |
| 40 | `vit_b_16` | AdaBudget-BSR vs MI-fixed | **+24.92** | [+22.11, +27.80] | ✅ |
| 40 | `swin_t` | AdaBudget-BSR vs MI-fixed | **+34.93** | [+31.74, +38.18] | ✅ |
| 40 | `convnext_tiny` | AdaBudget-BSR vs MI-fixed | **+51.68** | [+48.35, +55.09] | ✅ |
| 40 | `densenet121+JPEG75` | AdaBudget-BSR vs MI-fixed | **+42.33** | [+38.81, +45.95] | ✅ |
| 40 | `densenet121+Bit4` | AdaBudget-BSR vs MI-fixed | **+47.17** | [+43.64, +50.70] | ✅ |
| 40 | `vit_b_16+JPEG75` | AdaBudget-BSR vs MI-fixed | **+21.06** | [+18.39, +23.84] | ✅ |
| 40 | `vgg16_bn` | AdaBudget-BSR vs BSR-M2-scaled | **+4.36** | [+2.39, +6.40] | ✅ |
| 40 | `densenet121` | AdaBudget-BSR vs BSR-M2-scaled | **+6.01** | [+3.87, +8.16] | ✅ |
| 40 | `vit_b_16` | AdaBudget-BSR vs BSR-M2-scaled | **-4.17** | [-6.67, -1.65] | ✅ |
| 40 | `swin_t` | AdaBudget-BSR vs BSR-M2-scaled | **-2.87** | [-5.14, -0.61] | ✅ |
| 40 | `convnext_tiny` | AdaBudget-BSR vs BSR-M2-scaled | **+5.45** | [+3.38, +7.61] | ✅ |
| 40 | `densenet121+JPEG75` | AdaBudget-BSR vs BSR-M2-scaled | **+3.97** | [+1.61, +6.34] | ✅ |
| 40 | `densenet121+Bit4` | AdaBudget-BSR vs BSR-M2-scaled | **+7.33** | [+5.07, +9.59] | ✅ |
| 40 | `vit_b_16+JPEG75` | AdaBudget-BSR vs BSR-M2-scaled | **-3.49** | [-5.98, -0.97] | ✅ |
| 40 | `vgg16_bn` | AdaBudget-BSR vs BSR-M2-fixed | **-1.12** | [-2.97, +0.64] | — |
| 40 | `densenet121` | AdaBudget-BSR vs BSR-M2-fixed | **-1.00** | [-2.86, +0.85] | — |
| 40 | `vit_b_16` | AdaBudget-BSR vs BSR-M2-fixed | **-3.51** | [-6.01, -0.99] | ✅ |
| 40 | `swin_t` | AdaBudget-BSR vs BSR-M2-fixed | **-3.47** | [-5.62, -1.29] | ✅ |
| 40 | `convnext_tiny` | AdaBudget-BSR vs BSR-M2-fixed | **-0.35** | [-2.55, +1.91] | — |
| 40 | `densenet121+JPEG75` | AdaBudget-BSR vs BSR-M2-fixed | **-2.65** | [-4.92, -0.39] | ✅ |
| 40 | `densenet121+Bit4` | AdaBudget-BSR vs BSR-M2-fixed | **-0.51** | [-2.41, +1.36] | — |
| 40 | `vit_b_16+JPEG75` | AdaBudget-BSR vs BSR-M2-fixed | **-4.17** | [-6.57, -1.69] | ✅ |
| 80 | `vgg16_bn` | AdaBudget-V2-M1M2 vs MI-fixed | **+44.64** | [+41.16, +48.00] | ✅ |
| 80 | `densenet121` | AdaBudget-V2-M1M2 vs MI-fixed | **+47.18** | [+43.70, +50.69] | ✅ |
| 80 | `vit_b_16` | AdaBudget-V2-M1M2 vs MI-fixed | **+32.49** | [+29.46, +35.59] | ✅ |
| 80 | `swin_t` | AdaBudget-V2-M1M2 vs MI-fixed | **+43.42** | [+40.09, +46.79] | ✅ |
| 80 | `convnext_tiny` | AdaBudget-V2-M1M2 vs MI-fixed | **+54.58** | [+51.21, +58.02] | ✅ |
| 80 | `densenet121+JPEG75` | AdaBudget-V2-M1M2 vs MI-fixed | **+48.15** | [+44.58, +51.77] | ✅ |
| 80 | `densenet121+Bit4` | AdaBudget-V2-M1M2 vs MI-fixed | **+50.26** | [+46.77, +53.79] | ✅ |
| 80 | `vit_b_16+JPEG75` | AdaBudget-V2-M1M2 vs MI-fixed | **+26.13** | [+23.20, +29.14] | ✅ |
| 80 | `vgg16_bn` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **+6.61** | [+4.85, +8.51] | ✅ |
| 80 | `densenet121` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **+6.76** | [+5.07, +8.54] | ✅ |
| 80 | `vit_b_16` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **-3.73** | [-6.02, -1.43] | ✅ |
| 80 | `swin_t` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **-0.24** | [-2.42, +1.95] | — |
| 80 | `convnext_tiny` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **+3.94** | [+1.77, +6.09] | ✅ |
| 80 | `densenet121+JPEG75` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **+6.61** | [+4.50, +8.81] | ✅ |
| 80 | `densenet121+Bit4` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **+7.07** | [+5.24, +8.95] | ✅ |
| 80 | `vit_b_16+JPEG75` | AdaBudget-V2-M1M2 vs BSR-M2-scaled | **-3.60** | [-5.64, -1.56] | ✅ |
| 80 | `vgg16_bn` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **-1.25** | [-2.46, +0.00] | — |
| 80 | `densenet121` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **-1.88** | [-3.00, -0.76] | ✅ |
| 80 | `vit_b_16` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **+5.60** | [+3.50, +7.78] | ✅ |
| 80 | `swin_t` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **+6.82** | [+4.47, +9.15] | ✅ |
| 80 | `convnext_tiny` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **+1.51** | [-0.35, +3.44] | — |
| 80 | `densenet121+JPEG75` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **-0.53** | [-2.27, +1.21] | — |
| 80 | `densenet121+Bit4` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **-2.06** | [-3.34, -0.79] | ✅ |
| 80 | `vit_b_16+JPEG75` | AdaBudget-V2-M1M2 vs BSR-M2-fixed | **+4.50** | [+2.24, +6.80] | ✅ |
| 80 | `vgg16_bn` | AdaBudget-V2-Hybrid vs MI-fixed | **+43.27** | [+39.70, +46.60] | ✅ |
| 80 | `densenet121` | AdaBudget-V2-Hybrid vs MI-fixed | **+45.56** | [+42.07, +49.01] | ✅ |
| 80 | `vit_b_16` | AdaBudget-V2-Hybrid vs MI-fixed | **+29.42** | [+26.43, +32.49] | ✅ |
| 80 | `swin_t` | AdaBudget-V2-Hybrid vs MI-fixed | **+40.43** | [+37.16, +43.77] | ✅ |
| 80 | `convnext_tiny` | AdaBudget-V2-Hybrid vs MI-fixed | **+54.23** | [+50.89, +57.62] | ✅ |
| 80 | `densenet121+JPEG75` | AdaBudget-V2-Hybrid vs MI-fixed | **+46.16** | [+42.60, +49.80] | ✅ |
| 80 | `densenet121+Bit4` | AdaBudget-V2-Hybrid vs MI-fixed | **+48.59** | [+45.04, +52.09] | ✅ |
| 80 | `vit_b_16+JPEG75` | AdaBudget-V2-Hybrid vs MI-fixed | **+25.00** | [+22.07, +27.94] | ✅ |
| 80 | `vgg16_bn` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **+5.24** | [+3.51, +6.99] | ✅ |
| 80 | `densenet121` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **+5.13** | [+3.47, +6.87] | ✅ |
| 80 | `vit_b_16` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **-6.81** | [-9.30, -4.31] | ✅ |
| 80 | `swin_t` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **-3.23** | [-5.32, -1.18] | ✅ |
| 80 | `convnext_tiny` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **+3.59** | [+1.50, +5.70] | ✅ |
| 80 | `densenet121+JPEG75` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **+4.63** | [+2.75, +6.58] | ✅ |
| 80 | `densenet121+Bit4` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **+5.40** | [+3.70, +7.16] | ✅ |
| 80 | `vit_b_16+JPEG75` | AdaBudget-V2-Hybrid vs BSR-M2-scaled | **-4.73** | [-7.03, -2.38] | ✅ |
| 80 | `vgg16_bn` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **-2.62** | [-4.22, -1.11] | ✅ |
| 80 | `densenet121` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **-3.50** | [-4.92, -2.16] | ✅ |
| 80 | `vit_b_16` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **+2.52** | [+0.21, +4.94] | ✅ |
| 80 | `swin_t` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **+3.83** | [+1.54, +6.16] | ✅ |
| 80 | `convnext_tiny` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **+1.16** | [-0.93, +3.35] | — |
| 80 | `densenet121+JPEG75` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **-2.51** | [-4.37, -0.67] | ✅ |
| 80 | `densenet121+Bit4` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **-3.73** | [-5.31, -2.18] | ✅ |
| 80 | `vit_b_16+JPEG75` | AdaBudget-V2-Hybrid vs BSR-M2-fixed | **+3.38** | [+1.03, +5.80] | ✅ |
| 80 | `vgg16_bn` | AdaBudget-BSR vs MI-fixed | **+45.26** | [+41.67, +48.70] | ✅ |
| 80 | `densenet121` | AdaBudget-BSR vs MI-fixed | **+47.81** | [+44.32, +51.30] | ✅ |
| 80 | `vit_b_16` | AdaBudget-BSR vs MI-fixed | **+25.36** | [+22.56, +28.27] | ✅ |
| 80 | `swin_t` | AdaBudget-BSR vs MI-fixed | **+36.24** | [+32.98, +39.54] | ✅ |
| 80 | `convnext_tiny` | AdaBudget-BSR vs MI-fixed | **+54.46** | [+51.11, +57.82] | ✅ |
| 80 | `densenet121+JPEG75` | AdaBudget-BSR vs MI-fixed | **+45.50** | [+41.96, +49.13] | ✅ |
| 80 | `densenet121+Bit4` | AdaBudget-BSR vs MI-fixed | **+50.39** | [+46.86, +53.90] | ✅ |
| 80 | `vit_b_16+JPEG75` | AdaBudget-BSR vs MI-fixed | **+20.38** | [+17.74, +23.13] | ✅ |
| 80 | `vgg16_bn` | AdaBudget-BSR vs BSR-M2-scaled | **+7.23** | [+5.17, +9.36] | ✅ |
| 80 | `densenet121` | AdaBudget-BSR vs BSR-M2-scaled | **+7.38** | [+5.34, +9.43] | ✅ |
| 80 | `vit_b_16` | AdaBudget-BSR vs BSR-M2-scaled | **-10.87** | [-13.55, -8.15] | ✅ |
| 80 | `swin_t` | AdaBudget-BSR vs BSR-M2-scaled | **-7.42** | [-9.83, -5.04] | ✅ |
| 80 | `convnext_tiny` | AdaBudget-BSR vs BSR-M2-scaled | **+3.82** | [+1.51, +6.15] | ✅ |
| 80 | `densenet121+JPEG75` | AdaBudget-BSR vs BSR-M2-scaled | **+3.97** | [+1.44, +6.52] | ✅ |
| 80 | `densenet121+Bit4` | AdaBudget-BSR vs BSR-M2-scaled | **+7.20** | [+4.99, +9.44] | ✅ |
| 80 | `vit_b_16+JPEG75` | AdaBudget-BSR vs BSR-M2-scaled | **-9.35** | [-11.94, -6.76] | ✅ |
| 80 | `vgg16_bn` | AdaBudget-BSR vs BSR-M2-fixed | **-0.62** | [-1.75, +0.49] | — |
| 80 | `densenet121` | AdaBudget-BSR vs BSR-M2-fixed | **-1.25** | [-2.40, -0.13] | ✅ |
| 80 | `vit_b_16` | AdaBudget-BSR vs BSR-M2-fixed | **-1.54** | [-3.95, +0.88] | — |
| 80 | `swin_t` | AdaBudget-BSR vs BSR-M2-fixed | **-0.36** | [-2.92, +2.21] | — |
| 80 | `convnext_tiny` | AdaBudget-BSR vs BSR-M2-fixed | **+1.39** | [-0.81, +3.60] | — |
| 80 | `densenet121+JPEG75` | AdaBudget-BSR vs BSR-M2-fixed | **-3.17** | [-5.37, -1.06] | ✅ |
| 80 | `densenet121+Bit4` | AdaBudget-BSR vs BSR-M2-fixed | **-1.93** | [-3.36, -0.52] | ✅ |
| 80 | `vit_b_16+JPEG75` | AdaBudget-BSR vs BSR-M2-fixed | **-1.24** | [-3.67, +1.13] | — |
