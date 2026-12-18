# 项目 01：AI-Researcher 使用指南

AI-Researcher 将参考文献、研究想法、代码实验与论文写作串联起来。本项目适合研究代理流程阅读与小规模复现，不是安装后即可保证产出正确论文的工具。

[课程任务](COURSE.md) · [课程总说明](../../README.md) · [上游原始 README](README.original.md) · [上游仓库](https://github.com/HKUDS/AI-Researcher)

## 1. 使用前准备

- 推荐 Linux，或 Windows 下的 WSL2/Linux 环境；准备 Python 3.11、uv 和已启动的 Docker。
- 需要可用的模型服务账户、API Key、模型名称及网络连接；默认模板使用 OpenRouter。
- GPU 是否必需取决于所选实验。无 GPU 不代表能够运行全部示例。
- 本课程副本为兼容 Windows 修改过 182 个资源文件名，见 前次整理记录（当前目录不含名称对照文件）。若按原名读取资源失败，应按表适配；也可在 Linux 下解压课程目录旁备份中的原始压缩包，使用原名版本。

以下命令使用 **Linux/WSL Bash**，从课程根目录开始；不要直接粘贴到 PowerShell。四个项目的虚拟环境应相互独立。

## 2. 安装依赖

推荐在 Python 3.11 的独立环境中安装完整宿主机依赖。

```bash
conda activate ai-security-p01
python -m pip install -r requirements-full.txt
python -m playwright install --with-deps chromium
python scripts/prepare_models.py
```

`requirements-full.txt` 包含原项目声明的 Python 依赖及已检查的兼容版本。
宿主机使用 CPU 版 PyTorch 处理文档和向量，Docker 实验环境使用 CUDA 版 PyTorch。
浏览器二进制与 Playwright 版本配套，升级 Playwright 后需重新安装 Chromium。

先安装并启动 Docker Engine，配置 NVIDIA Container Toolkit，再构建实验镜像。

```bash
docker build -f docker/Dockerfile.torch -t ai-researcher-local:cu116 docker
docker build -f docker/Dockerfile.full -t ai-researcher-local:full docker
```

本机已存在兼容的 `ai-researcher-local:cu116` 时可以复用。
将本地 `.env` 的 `BASE_IMAGES` 设为 `ai-researcher-local:full`。
完整镜像包含 Python 3.10、PyTorch 1.13.1/CUDA 11.6、编译工具、
Git、PyG、OCR、FFmpeg 和文档处理工具。GPU 需要宿主机驱动和容器运行时支持。

`bash scripts/install_dependencies.sh` 可按上述顺序安装宿主机依赖、下载模型、
构建镜像并执行预检。脚本使用当前 Python 环境，并通过 sudo 安装系统软件。
Docker Engine 和 NVIDIA 运行时需要预先配置。

```bash
python check_environment.py --full
```

完整预检会实际验证本地向量检索、OCR、PDF/HTML/DOCX/PPTX 解析、
媒体解码、代码解析、GPU 和两个科研入口的初始化。使用临时文件和容器，
在首次模型调用前结束。

模型权重存放于用户缓存目录，准备脚本在本地 `.env` 中记录
`LOCAL_EMBEDDING_MODEL` 和 `DOCLING_ARTIFACTS_PATH`。
可使用 `HF_ENDPOINT` 配置 Hugging Face 兼容下载地址，OCR 镜像下载会核对官方校验值。

仅启动网页和离线论文核对时，可以安装
`python -m pip install -r requirements-web.txt -r requirements-review.txt`，
选择 **Matched-Budget Paper Review (Offline)**。此模式使用四个环境和已有论文资料，
忽略 Prompt 与 Reference，无需 Docker 或模型服务。

## 3. 配置模型与实验

首次配置时复制模板（已有 `.env` 时不要覆盖）：

```bash
cp .env.template .env
```

公开仓库检索可匿名使用 GitHub API。空值或模板凭据不会发送认证头，凭据返回 401 时自动匿名重试。GitHub 代码搜索、私有仓库和写入操作仍需要有效凭据，匿名访问也受 GitHub 频率限制。

编辑 `.env`，重点检查以下字段：

| 字段 | 如何填写 |
| --- | --- |
| `OPENROUTER_API_KEY` | 自己的密钥；如果更换模型服务，按 LiteLLM 对应服务配置 |
| `OPENROUTER_API_BASE` | 所选服务地址，模板为 OpenRouter 地址 |
| `COMPLETION_MODEL`、`CHEEP_MODEL` | 当前账户可用且代码支持的模型标识；`CHEEP_MODEL` 是源码原有拼写 |
| `BASE_IMAGES` | 与已拉取的镜像一致，模板为 `tjbtech1/airesearcher:v1` |
| `GPUS` | 按模板注释选择 GPU；无 GPU 需使用模板支持的无 GPU 设置，并选择适用实验 |
| `CATEGORY`、`INSTANCE_ID` | 与 `benchmark/final/<CATEGORY>/<INSTANCE_ID>.json` 对应 |
| `CONTAINER_NAME` | 容器名称，多人同机使用时避免重名 |
| `PORT` | 实验代理服务端口，模板为 7020；这不是网页端口 |
| `MAX_ITER_TIMES` | 保留并理解上游参数语义后再调整，不能把 0 当成通用的禁用开关 |

模板中的模型名称可能已过时，运行前确认服务仍提供该模型。不要把示例密钥占位符当成真实配置。

## 4. 启动与首次使用

```bash
python web_ai_researcher.py
```

在本机打开 **http://127.0.0.1:7039**，以终端实际输出为准。当前入口默认仅监听本机，不创建公共分享链接。

1. 在界面检查环境设置，确认模型、容器和任务配置。
2. 选择已有的小规模示例，或输入研究想法及参考论文。
3. 选择详细想法模式或基于参考文献的构思模式，启动任务。网页任务自动重新执行已有缓存阶段，不显示终端选择菜单；直接在交互式命令行运行时保留原来的缓存确认菜单。
4. 观察终端与界面的阶段日志；先验证一个任务，再增加实验规模。
5. 检查代码、实验记录与论文内容，不以生成成功代替结果正确。

工作区和缓存位置受 `.env` 中 `WORKPLACE_NAME`、`DOCKER_WORKPLACE_NAME`、`CACHE_PATH` 等设置影响，查看任务日志中的实际路径。`examples/` 是上游示例，不是本次运行结果。

## 5. 停止与常见问题

在启动终端按 Ctrl+C 停止网页程序；实验容器可能继续运行，可用 `docker ps` 检查，只停止属于本次任务的容器。

| 现象 | 检查方式 |
| --- | --- |
| 无法连接 Docker | 确认 Docker 服务、WSL 集成及容器权限 |
| 模型报 401/403 或不存在 | 检查密钥、余额、模型标识和模型服务地址 |
| 网页打不开 | 确认进程未退出、7039 端口无冲突，勿把 7020 当作网页地址 |
| 提示模板文件不存在 | 对照原始压缩包与当前资源名称，确认代码与资源名称一致 |
| GPU 或显存错误 | 核对 GPU 映射、容器 GPU 支持与实验需求 |

## 6. 课程交付与版本

在个人分支提交改动，报告写清输入、配置（不含密钥）、运行步骤、实验结果与局限。分支和 PR 流程见课程总说明。本课程源码整理时的上游版本为 `f9a6f8480860c193afff600eeffe3defcee8a978`。本次依据源码整理文档，未安装依赖或完成运行验证；本版上游根目录无独立 LICENSE，使用与分发前核实授权。