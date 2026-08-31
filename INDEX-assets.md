# INDEX · 资产（二级：项目 / 预设 / 保存项 / 执行体）

## 项目
| id | L | 项目 | keywords | 路径 | 状态 |
|---|---|---|---|---|---|
|---|---|---|---|---|
| P001 | L2 | 元宝++ | 记忆系统,自举,Skill,移植 | `projects/yuanbao-pp.md` | active |

## 预设（R001 为基础层，其余继承）
| id | L | 预设 | keywords | 路径 |
|---|---|---|---|---|
|---|---|---|---|
| R001 | L2 | 默认 | 默认,通用,基础 | `presets/default.md` |
| R002 | L2 | 工程师 | 开发,代码,debug,工程 | `presets/engineer.md` |
| R003 | L2 | 评审者 | 评审,挑刺,审查,找问题 | `presets/reviewer.md` |
| R004 | L2 | 研究者 | 调研,深度,研究,报告 | `presets/researcher.md` |

## 保存项
| id | L | 名称 | keywords | 路径 |
|---|---|---|---|---|
|---|---|---|---|
| V001 | L2 | 开场种子 | 开场,启动,种子,URL | `saved/seed-prompt.md` |
| V002 | L2 | 回推命令 | push,补丁,命令,git | `saved/push-commands.md` |

## 外部执行体
| id | L | 名称 | keywords | 路径 | 状态 |
|---|---|---|---|---|---|
|---|---|---|---|---|
| X001 | L2 | OpenClaw Bot | Bot,push,外部执行,私有读取 | `ops/executors.md` | 待测 |

## 规则
- 项目指令**优先级高于**通用约定（更具体者胜出）
- 预设可继承：工程师预设默认含默认预设规则
| X002 | L1 | reference | 规范,标准,架构,代码,测试,版本 | `PROJECT-STANDARDS.md` | 9 | D0 | active |
| T002 | L2 | reference | 脱敏,打包,公开版,sanitize,隐私 | `tools/sanitize.py` | 8 | D0 | active |
| X003 | L0 | reference | 凭证,配置,file_id,私有,模板 | `CREDENTIALS.md` | 10 | D0 | active |
