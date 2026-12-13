# 项目 03 结课说明与个人贡献

## 任务与分工

- 本人负责 DeepTutor 主题知识库导入、问答核验、指定完整值保护的实现与测试。规则读取和清洗逻辑见 [field_protection.py](../../../../deeptutor/services/rag/field_protection.py)，[绑定代码](../../../../deeptutor/services/rag/field_protection_binding.py) 接入 RAG 检索入口，工具回退来源使用清洗后的查询。
- 项目 04 同学整理了三份摘要笔记。本人接收入库，检查单篇问答、跨篇对照与缺失信息回答。
- 项目 01 提供 Healthcare Basic RAG 课程论文及审计记录。本人负责提取文本、建立独立知识库、设计五题并核对回答。原论文数据来自项目 01，未重新执行其模型实验。
- 结课阶段新增网页证据和复核记录。中文回复通过已有设置调整，未修改生成模型或训练参数。保留上游 DeepTutor 的 Apache-2.0 许可证和版权。

## 复现字段保护与中文复测

使用课程代码 94ba0db，Windows、DeepTutor 1.6.13、Python 3.11.15、Node.js 24.19.0。完整依赖和启动方法见[复现说明](../../field_protection/README.md)。在已安装依赖的项目 03 根目录运行以下命令。

~~~powershell
$env:DEEPTUTOR_HOME = (Get-Location).Path
$demo = 'coursework/26241215112/field_protection/manage_demo.py'
./.venv/Scripts/python.exe -m unittest discover -s tests/services/rag -p 'test*field_protection.py'
./.venv/Scripts/python.exe $demo status
~~~

12 月 13 日重跑 42 项离线检查，全部通过。离线检查使用模拟检索结果，网页观察另行记录。

1. 仅将 [三份虚构资料](../../field_protection/fixtures/) 导入“字段保护_虚构项目测试库”。使用 LlamaIndex、FAISS 和 BAAI/bge-m3（1024 维）。保持同一后端进程和索引，普通聊天选择 gpt-6.1-sol。
2. 模型输出语言为 English 时，执行 `./.venv/Scripts/python.exe $demo disable`，用 status 核对。逐题新建对话，只选演示库，发送[固定题](../../field_protection/固定测试题_不要导入知识库.txt)，保留首答。
3. 将 disable 换成 enable 并用 status 确认。重复八题，对照 [A、B 组截图](field.pdf)。在 [24 条记录](answers24.json) 中按题号核对完整码数量和公开要点。
4. 保持保护开启，在设置的常规页将模型输出语言改为简体中文，应用并刷新。另开八个对话，核对 [C 组截图](language.pdf)。B 与 C 的中文首答由 5/8 增至 8/8。

## 项目 01 交接验收

获取有权使用的项目 01 交接材料，按[文件摘要](sources.json)核对版本。将 paper.pdf 按页提取为 P01_paper.txt，将 claim_audit.json 按审计条目转成 P01_claim_audit.txt，保留原文及条目标识。只将这两份文本导入“项目01交接_Healthcare检索深度”，不导入参考答案或测试报告。使用相同问答模型和嵌入模型，每题新建对话，仅选交接库。

按[题目与记录](handoff.json)的 H1 至 H5 复测。H0 为建库，H6 是第四题首次连接失败，均不另计为题目。首次完成 4/5，原会话重试一次后，五题关键结论均与材料相符。详见[验收报告](handoff.pdf)。

最能体现交叉核验的是 H3。论文表 1 中 k=5、10 均为 19/30，审计条目 F01-QA-PAIR 则显示两档都一致 17 题，各自独有 2 题，都不一致 9 题。总数不变掩盖了四题的变化。H5 正确指出自适应策略尚无独立验证结果。

## 边界与后续工作

当前规则只处理配置的完整值，不追溯旧会话，不改写文档或索引。拆分、变形、语义推断和非聊天读取路径不在本次保证范围。五题交接测试只验证资料问答，不能据此证明成员推断防御有效。后续可在独立样本上重复测试并分别统计误遮挡、漏遮挡和回答质量。

在本说明所在目录执行 python verify.py，可离线核对三组题干、完整码数量与已标注的中文首答数。公开事实是否正确仍需对照三份虚构资料判断。
