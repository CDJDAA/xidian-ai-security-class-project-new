# 论文流程本轮核验与修复

本轮核对的是已有文件交接及隔离样例，不执行付费模型调用，不把离线测试称为真实论文的全流程验收。

## 已存在的环节

- 04 的 pilot_experiments 保存小规模实验记录，但不证明任何其他外部实验都能自动接入。
- Obsidian 报告与 selected_evidence、审阅版本、章节版本及整稿版本已有哈希和父版本约束。
- 02 的 expand_obsidian.py 是独立分节扩写入口；04 的 chapter_drafts 是另一实现。两者不应在汇报中混为同一条自动链路。
- 人工修订、人工选择合稿和明确确认仍是必要操作。
- 04 已有 Markdown/Word 导出与版本检查；并非完整图片、公式和表格排版器。

## 本轮修改

1. pilot 实验导出增加 evidence_gate，记录能否作为已观察的试运行结果。未完成、记录不全、计数不一致、失败输出或非有限值不会获准。合法负结果仍可保留；所有 pilot 均禁止据此宣称正式效果。
2. Word 导出后立即读取实际 DOCX 文本并与导出 Markdown 对照；缺失正文或不一致时拒绝继续。
3. 新增 GET /api/literature-reviews/reports/{report_id}/manuscript-exports/{export_id}/review-packet，返回实际 Word 文本、报告编号、提纲运行编号、整稿版本编号和文件哈希。该接口只准备再次审阅输入，不执行审阅，不伪造通过状态。
4. 04 导出区增加“检查 Word 内容并准备再次审阅输入”入口。用户在 Word 外部修改后，已有文件哈希会失效，应保存新版本后重新导出；不能直接沿用旧审阅。

## 验证

在 04 项目目录运行：

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_manuscript_export.py tests/test_manuscript_versions.py tests/test_workflow_acceptance.py tests/test_chapter_drafts.py tests/test_review_bridge.py tests/test_pilot_experiments.py tests/test_manuscript_auto_revision.py tests/test_manuscript_outline.py tests/test_workflow_overview.py tests/test_research_planning.py -q
```

前端在 webui 目录执行 npm run build。重启 04 后端并刷新网页才会加载新接口及导出入口。

## 尚需后续工作的范围

外部实验到 Obsidian 的通用证据导入协议、Word 人工编辑后的重新导入、真正调用 02 的 Word 再次审阅任务，以及贯穿真实模型和真实实验的端到端验证，尚未由本轮实现。当前接口提供明确交接，不将“已准备”视作“已审阅”。跨节语义检查仍依赖已有可选模型检查和人工复核，本文本对照不证明语义或排版正确。总费用预算和跨工具自动恢复也不能仅凭本轮测试宣称已统一完成。
