# 会话记忆增量 · 格式定义

    session_id      YYYY-MM-DD-NNN
    parent          父会话号（可空）
    type            user/feedback/topic/reference
    task            一句话
    outcome         success | partial | failed
    summary         ≤150 字
    artifacts       [{path, desc}]
    learnings       ≤8 条 / 每条 ≤40 字 / 必带 FACT|INFER|ASSUME
    feedback        [{did, should}]   被纠正时必填
    open_questions  []
    memory_delta    {add, modify, deprecate}
    index_updates   {new: [], hit: []}   ★必填

## 上限（实测约束，非风格偏好）
| 字段 | 约束 |
|---|---|
| summary | ≤150 字 |
| learnings | ≤8 条 |
| 单文件 | ≤2KB / 60 行 |

读取侧对大文件做摘要提取 → 细节丢失。
小、结构化、分片 → 才能被精确读取而非被概括。
