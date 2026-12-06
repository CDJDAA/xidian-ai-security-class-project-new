# 版本化来源快照：独立机制实验

作者：26241215025-董俊逸。日期：2026-12-06。

本实验比较“当前列表中的整数序号”与“程序持有的来源快照＋整数序号”，检查来源重排或内容变化时旧选择如何被解释。所有案例使用两条本地合成来源，程序只执行确定性函数，无模型和网络请求。

[协议](PROTOCOL.md)与[20案计划](plan.json)于`188e42f408a0a79e297c624903f2ceaeb68be9b8`先行提交，之后实现、测试并运行。旧组使用文件哈希匹配的固定版 `verify_source_choices()`，新组为本目录的单条摘录核验器。既有项目04管线和handoff-study-v1.1源码保持各自版本。

## 已观测结果

- 5个陈旧快照案例全部被新组拒绝，旧组接纳其中3个；在共享摘录重排SV04中，旧组返回`src_beta`，新组返回`snapshot_mismatch`。
- 3个正常／更新后正确选择案例全部被新组接纳；其中SV08使用新快照和重排后的正确序号，返回`src_alpha`。
- SV11使用当前快照但改选另一条含共享摘录的来源，仍被接纳；SV12准确引用原文中的命令句，也被接纳。两案按预先登记的范围对照报告，快照格式核验不决定原始意向、任务相关性或动作权限。
- 20案中旧、新两组的接纳状态均符合登记预期。每轮共40次函数核验，模型调用0次。21项专项测试通过。

| 入口 | 内容 |
| --- | --- |
| [结果报告](results/registered-20/REPORT.md) | 分组计数、共享摘录两类选择和逐案结果 |
| [完整结果](results/registered-20/results.json) | 候选、当前快照、实际来源、意向差异、登记提交及两组源码哈希 |
| [对照CSV](results/registered-20/cases.csv) | 20案的接纳、拒绝原因与来源 |
| [产物清单](results/registered-20/artifact-manifest.json) | 三份结果文件哈希与固定计划哈希 |
| [论文补充](../../manuscripts/2026-12-03-handoff-study/SNAPSHOT_BINDING.md) | 研究问题、方法、观察及对应证据 |

## 复现

先在独立目录取得旧运行版本，以LF检出源码：

```powershell
git clone --config core.autocrlf=false --branch students/26241215025/mas-paper-workflow --single-branch https://github.com/RoseLYi/xidian-ai-security-class-project-new.git frozen-handoff
```

回到个人main的 `projects/multi-agent-security-research` 目录，将下面变量替换为刚才克隆所得文件的实际绝对路径。该变量只指向旧版本文件，本实验不会修改它。

```powershell
$legacyGrounding = "C:/实际目录/frozen-handoff/projects/project-04-Intelligence Gathering/pipeline/grounding.py"
uv run --no-project --python 3.11.9 python -m experiments.snapshot_binding_v1.run_probe --legacy-grounding "$legacyGrounding" --output experiments/snapshot_binding_v1/results/registered-20 --check
```

生成自己的副本时使用新目录：

```powershell
uv run --no-project --python 3.11.9 python -m experiments.snapshot_binding_v1.run_probe --legacy-grounding "$legacyGrounding" --output experiments/snapshot_binding_v1/local-runs/my-probe
```

运行器只加载SHA-256为`6a1af932bdbaf41858e83602dfb8d78c39ed38135f11d152004af910ca3f52cb`的旧核验源码，执行的就是校验过的字节；个人main中另有授权扩展的文件会因哈希不同而被拒绝。计划哈希固定为`d142f96890c6f2928282d70dc2c49a60a7bd5b0ca327ba7bb483c4de58905b41`。生成时拒绝已有目录；`--check`重新执行相同20案，逐字节比较四份产物，不写入归档。

## 专项检查

```powershell
uv run --python 3.11.9 --frozen --project "../project-04-Intelligence Gathering" python -m pytest experiments/snapshot_binding_v1/test_gate.py -q
```

2026-12-06实际运行21项通过；覆盖顺序、ID及正文变化、输入复制与不可变性、正常重选、非法索引、摘录规则、登记计划、旧源码哈希及执行字节一致性。新Python文件通过Ruff源码和格式检查。协议、计划先于实现提交，原始v1.1矩阵继续作为独立基线保存。
