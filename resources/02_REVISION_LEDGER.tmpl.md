# {{PROJECT_NAME}} Master Revision Ledger (`02_REVISION_LEDGER.md`)

> Single source of truth for all manuscript revision items across chapters. Never delete or overwrite historical rows; update `状态` and `决策理由` in place.
> Status values: `OPEN` (pending human review/decision) | `LOCKED` (approved and landed) | `REJECTED` (refuted or declined — keep to prevent rework).

| ID | 章节(S0/S1/S2/S3/S4/App) | 类别(科学/方法/逻辑/语言/格式) | 位置/段落号 | 人工/审阅意见 | AI 意见 | 状态(OPEN/LOCKED/REJECTED) | 决策理由 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| L-001 | S0 | 格式 | `[P001]` | 初始建账：迁入唯一活跃主稿并运行 `sync-mirror` 生成 `[P###]` 段落定位 | 镜像生成后按章节逐条追加具体修改意见，避免把分散的临时笔记散落在多份文档 | OPEN | 工作区初始化占位项，首次同步镜像后更新 |
