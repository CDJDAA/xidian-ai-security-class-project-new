# TransitionGuard 课程交付

本次交付包含论文、对应版本的实验代码和三位成员的工作流使用心得。论文研究如何在智能体写入长期记忆前，利用候选规则找回遗漏的历史证据，降低规则过度泛化带来的风险。

| 材料 | 文件 |
| --- | --- |
| 论文 | [TransitionGuard: Looking Back Before Committing Agent Memory](paper.pdf) |
| 实验代码 | [GitHub 仓库](https://github.com/kunkunhaoea/memform-code) · [v4 固定提交](https://github.com/kunkunhaoea/memform-code/tree/b77f4d21fbac217da6333b07ea9ab75249f47d09) · [同版本代码包](memform-code-v4-b77f4d2.zip) |
| 工作流使用心得 | [鲁坤、石翀、何嘉泰的个人心得](workflow-reflections.md) |

## 实验代码复现

代码包由提交 `b77f4d21fbac217da6333b07ea9ab75249f47d09` 导出，解压后进入 `memform-code/`。运行环境为 Python 3.11，依赖安装、数据准备、离线预检和正式实验的参数见 [实验代码 README](https://github.com/kunkunhaoea/memform-code/blob/b77f4d21fbac217da6333b07ea9ab75249f47d09/README.md)。P4 数据和 P3 的源案例随包提供。P3 历史数据由代码中的生成器重建，论文汇总 CSV 位于代码包内的 `paper/`。

## 工作流与论文的关系

[个人科研工作台](../../workbench/README.md)已接入项目 04 的资料收集、分析和想法生成，以及项目 03 的文献讨论和文件归档。项目 01 和 02 用于内部实验与优化。论文的正式实验在独立的 MemForm 实验仓库运行，论文正文由团队成员撰写。

| 成员 | 学号 | 论文分工 | 课程项目 |
| --- | --- | --- | --- |
| 鲁坤 | 26241215069 | 全量实验、数据整理与绘图 | 03 DeepTutor、04 Intelligence Gathering |
| 石翀 | 26241215501 | 论文撰写 | 02 AI-Scientist-v2 |
| 何嘉泰 | 26241215290 | 研究想法构思与初步验证 | 01 AI-Researcher |
