# INDEX · 记忆（二级）

| id | L | 类型 | keywords | 路径 | w | 访问 | 状态 |
|---|---|---|---|---|---|---|---|
|---|---|---|---|---|---|---|
| M001 | L2 | topic | 能力边界,WorkBuddy,对比,差异,常驻,智能层 | `memory/longterm/capability-boundary.md` | 9 | D0 | active |
| M002 | L1 | reference | 沙盒,网络,403,github,读取,git,clone,实测 | `memory/longterm/sandbox-facts.md` | 10 | D0 | pinned |
| M003 | L1 | feedback | 设计教训,错误,纠正,反馈,检索,失效 | `memory/longterm/feedback.md` | 10 | D0 | pinned |
| M004 | L2 | topic | 记忆架构,三层,索引,delta,蒸馏,自举 | `memory/longterm/memory-arch.md` | 9 | D0 | active |
| M005 | L1 | user | 用户,画像,称呼,用户,元公子,技术水平,偏好,沟通 | `memory/longterm/profile.md` | 7 | D0 | active |
| M006 | L1 | topic | 约定,规则,称呼,安全边界,隔离,协作,Bot | `memory/longterm/conventions.md` | 8 | D0 | pinned |
| M007 | L2 | reference | DeepSeek++,参考,项目,MCP,Skill | `memory/longterm/reference.md` | 8 | D0 | active |
| M008 | L2 | topic | 决策,理由,否决,备选,为什么 | `memory/longterm/decisions.md` | 6 | D0 | active |
| M009 | L0 | topic | 当前任务,进行中,下一步,阻塞 | `memory/working/current.md` | 10 | D0 | pinned |

## 衰减
命中 → 访问归 D0，weight = min(w+1,10)
w<4 且 D>30 → decay → 连续 2 轮未命中 → archived（**保留 id 行**）
pinned 永不衰减
| D010 | L2 | reference | 打包,脱敏,公开,隐私,屏蔽,凭证 | `memory/longterm/decisions-d010.md` | 8 | D0 | active |
| D011 | L2 | reference | 交付,git,仓库,打包,必须带 | `memory/longterm/decisions-d011.md` | 9 | D0 | active |
| M010 | L1 | reference | 用法,怎么用,加载,自举,复用,给别人用 | `memory/longterm/usage.md` | 10 | D0 | active |
| M011 | L1 | reference | 持久化,沙盒,探针,跨会话,TTL,销毁,验证,user_persistent_data | `memory/longterm/sandbox-persistence.md` | 10 | D0 | pinned |
| M012 | L1 | reference | 沙盒,网络,重测,codeload,api,时区,UTC,挂载,推翻 | `memory/longterm/sandbox-facts-20260901.md` | 9 | D0 | active |
| M013 | L1 | reference | push,推送,github,写,api,401,token,凭据,ssh,403 | `memory/longterm/github-push-facts.md` | 9 | D0 | active |
| M017 | L1 | reference | 核查,旧库,198,翻页,上限50,base64,明文,沙盒,空间,云,df,du,配额 | `memory/longterm/audit-20260901.md` | 9 | D0 | active |
