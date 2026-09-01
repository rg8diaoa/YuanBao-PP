# INDEX · 路由（一级）

> 我是**路由器**，不是总表。总表太大读取时会被摘要化（实测约束）。
> 按需进入二级索引，**不要全读**。

## 二级索引
| 索引 | keywords | 路径 |
|---|---|---|
| 记忆 | 记忆,事实,教训,决策,画像,约定 | `INDEX-memory.md` |
| 技能 | Skill,技能,流程,怎么做,导入 | `INDEX-skills.md` |
| 资产 | 项目,预设,保存项,执行体 | `INDEX-assets.md` |

## 速取（最高频，直接给路径，省一次跳转）
| 短址 | keywords | 路径 |
|---|---|---|
| M002 | 沙盒,网络,403,github,实测 | `memory/longterm/sandbox-facts.md` |
| M003 | 错误,纠正,反馈,教训 | `memory/longterm/feedback.md` |
| M009 | 当前任务,下一步,阻塞 | `memory/working/current.md` |
| S001 | 会话结束,收尾,回写 | `skills/session-close.md` |
| S009 | 产物,交付,下载 | `skills/artifact-manager.md` |
| V001 | 开场,种子,URL | `saved/seed-prompt.md` |
| M011 | 持久化,探针,跨会话,TTL | `memory/longterm/sandbox-persistence.md` |

## ★keywords 写法（原子化）★
写**用户会怎么问**，不写"文件叫什么"。
- ❌ `WorkBuddy对比` → ✅ `WorkBuddy` + `对比`
- 每条 3-6 个**原子词**

## 维护
1. 新增 → 登记对应二级索引
2. 命中 → 访问归 D0，weight = min(w+1, 10)
3. w<4 且 D>30 → decay；连续 2 轮未命中 → archived（**保留 id 行**）
4. pinned 永不衰减
