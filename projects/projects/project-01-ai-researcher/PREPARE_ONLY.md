# Prepare 阶段小规模复现

1. 停止旧的网页服务，使用项目虚拟环境重新启动 `python web_ai_researcher.py`。
2. 打开 `http://127.0.0.1:7039`，选择 **Detailed Idea Description**。
3. 填写本次研究的 Prompt 和 Reference，勾选 **仅运行 Prepare 阶段（选择仓库后保存并结束）**，点击 Run。
4. 相同任务的 `load_instance`、`github_search` 检索缓存可以选择 Yes。Prepare 的空缓存会自动忽略；非空缓存仍按终端提示选择 Yes、Resume 或 No。选择 Yes 表示复用已有结果，不代表本轮重新调用了模型。
5. 等待状态显示“Prepare 阶段已完成”。界面和日志会给出结果及复现记录的绝对路径。

输出位于 `research_agent/workplace_paper/task_<instance>_<model>/<workplace>/prepare_runs/<本次唯一编号>/`：

- `prepare_result.json`：校验后的仓库、路径和论文三个列表。
- `run_record.json`：输入、检索元数据、候选仓库、Prepare 消息、结果和缓存路径。

AgentModule 的缓存仍保存到原来的 `cache_<instance>_<model>/agents/prepare_agent.json`。每次成功运行的复现记录使用独立目录，不覆盖上次记录。

此选项会在 Prepare 结构校验和保存之后返回，不运行论文源码下载、研究规划、训练实验或论文生成。仍需 Docker；Prepare 自己的仓库下载和代码查看操作会照常执行。默认不勾选，保留完整流程。

这只是结构检查，不保证所选仓库的相关性、可运行性或研究质量。复现记录可能包含本地路径和模型消息，分享前请检查内容。离线控制流测试不等于真实网络、模型、Docker 的端到端验证。
