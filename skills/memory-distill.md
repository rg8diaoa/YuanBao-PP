# SKILL: memory-distill · 蒸馏与归档

> **触发**：L2 近期记忆 >5 条，或 INDEX 出现 decay 条目时
> **原则**：**蒸馏，不是删除**。信息不丢，密度提高。

## 触发条件
- `memory/recent/` 文件数 > 5
- 或 INDEX 中 `decay` 状态条目 ≥1

## 蒸馏流程

### 1 · 提炼稳定模式
读近期 5 条，找**跨会话重复出现**的：
- 反复用到的环境事实 → `longterm/sandbox-facts.md`
- 反复出现的纠正 → `longterm/feedback.md`
- 稳定下来的决策 → `longterm/decisions.md`
- 反复引用的外部资源 → `longterm/reference.md`

### 2 · 标记来源
每条蒸馏结果保留**时间戳 + 来源会话号**，便于回溯

### 3 · 归档原件
- 移入 `memory/archive/YYYY-MM/`
- **INDEX 保留 id 行**，状态改 `archived`（不删行，留痕）

### 4 · 更新 INDEX
- 蒸馏出的新条目登记，weight 初始化为命中次数
- 归档条目状态改 `archived`

## 分片检查
蒸馏后若某文件 >2KB → **按主题再分片**
（读取侧会摘要化大文件，超限等于细节丢失）

## 禁止
- 硬删除任何记忆（只归档）
- 把未确认的 INFER 蒸馏进 L3
