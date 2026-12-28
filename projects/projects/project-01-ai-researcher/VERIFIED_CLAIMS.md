# 经核验主张清单（第一版）

每次生成或修订报告自动产生 verified_claims.json，不继承父版核验。普通报告初始 review 为 null；默认的结构化原文证据流程会记录单独模型调用的复核，reviewer 标为 independent_model_review，作者仍待确认。见 [结构化写作流程](STRUCTURED_WRITING.md)。

清单记录主张、原证据摘录、来源、定位、类型、适用条件与快照哈希。核验以 reviewer 和 verification_scope 记录的范围为准；不能把机器复核称为作者认可，不能把笔记核验称为 PDF 核验。不得手工更改 basis 后保留旧核验。

逐条核验使用 manage_verified_claims.py。例子（路径以实际文件为准）：

```powershell
python manage_verified_claims.py verified_claims.json --output reviewed-v1.json --claim C1 --verdict supported --reviewer 作者 --reason "主张与摘录条件相符" --scope "仅核验笔记摘录，未核验PDF"
```

结论选择 supported / partial / insufficient / conflict。每次输出必须是新文件，旧版本保留。不是支持的条目不能进入事实章节输入。假设/建议不作为已核验事实，留在研究议程中单独处理。

生成章节的显式可选配置（默认先执行结构化原文证据核验）：

```text
OBSIDIAN_VERIFIED_CLAIMS_FILE=完整清单路径
OBSIDIAN_CHAPTER_CLAIMS=C1,C2
```

证据包哈希必须匹配，选定主张必须全部核验为支持、链接完整且快照未变化。补充 Reference 会被拒绝，防止绕过事实范围。修改配置后重启01。

也可不运行模型，仅导出章节提示：

```powershell
python manage_verified_claims.py reviewed-v1.json --output chapter-prompt.txt --chapter-claims C1 C2 --bundle 当前证据包路径
```

第一版界面尚未增加逐条核验按钮，使用上述命令；自动检查和作者支持记录均不代替原始PDF核验。生成章节仍需逐段核验，支持条目也可能被模型误读。
