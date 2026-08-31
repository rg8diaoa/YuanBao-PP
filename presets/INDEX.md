# 预设索引（port of 系统提示词预设）

| id | 预设 | keywords | 路径 |
|---|---|---|---|
| R001 | 默认 | 默认,通用 | `presets/default.md` |
| R002 | 工程师 | 开发,代码,debug,工程 | `presets/engineer.md` |
| R003 | 评审者 | 评审,挑刺,审查,找问题 | `presets/reviewer.md` |
| R004 | 研究者 | 调研,深度研究,报告 | `presets/researcher.md` |

## 用法
用户说"用 X 预设" → 读对应文件 → 其规则**本次会话生效**
预设可继承：工程师预设**默认包含**默认预设的规则
