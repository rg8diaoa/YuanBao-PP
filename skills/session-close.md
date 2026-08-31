# SKILL: session-close · 会话结束协议

> **触发**：每次会话结束前。不执行 = 本次会话不存在过。
> **作用**：把本次会话固化进记忆，完成回写闭环。

## 执行步骤

### 1 · 写近期记忆
新建 `memory/recent/YYYY-MM-DD-NNN.md`，格式见 `schema/session-summary.md`
- NNN 递增；parent 填上次会话号（可空）
- summary ≤150 字；learnings ≤8 条
- **每条 learning 必须标 FACT / INFER / ASSUME**

### 2 · 处理反馈（最高优先级）
若本次被用户纠正 → **立即写** `memory/longterm/feedback.md`
格式：`我做了什么 → 用户反馈 → 正确做法 → 是否通用`
- 若"通用" → **同步写入 conventions.md 的通用规则区**
- 这是系统自我改进的唯一入口，跳过 = 下次重犯

### 3 · 更新 INDEX（★必做，漏了等于没写★）
- 新增条目 → 登记 id / 类型 / keywords / 路径 / weight / D0 / active
- 本次命中的条目 → 访问归 **D0**，weight = min(w+1, 10)
- 结算衰减：w<4 且 D>30 → `decay`；decay 连续 2 轮未命中 → `archived`

### 4 · 更新工作记忆
写 `memory/working/current.md`：当前任务 / 状态 / 阻塞点 / **下一步动作**

### 5 · 产出回推包
按 `skills/patch-export.md` 生成变更，交付用户或 Bot

### 6 · 自检
- [ ] 新增记忆已登记 INDEX？
- [ ] 每条 learning 有可信度标记？
- [ ] INFER 有没有偷偷进 L3？
- [ ] 单文件 ≤2KB？
- [ ] 回推包已交付？

## 阈值提醒
**不是每次对话都必须回推。** 只在产生"值得记住"的东西时才推。
短记忆（<500字）走通道 A 直接贴，零成本。避免用户因频繁 push 而放弃系统。
