# 元宝++ (yuanbao-pp)

给**一次性会话型 AI Agent** 的外置大脑与技能系统。
能力集移植自 [DeepSeek++](https://github.com/zhu1090093659/deepseek-pp)（Apache-2.0），
按元宝的基质重做。

## 自举：一行种子

新会话粘贴（替换用户名）：

```
读取并遵循 https://raw.githubusercontent.com/<用户名>/yuanbao-pp/main/SEED.md
```

```
一行 URL → SEED → INDEX(路由) → 二级索引 → 命中的记忆/技能/项目
                                    ↓
                     session-close → 回写 → 仓库 → 下次会话
```

**每环只需知道下一环地址。这就是自举。**

## 为什么是索引而非目录

实测（2026-09-01 重测）：`api.github.com` **可列目录**，旧记录"被拦截"已推翻；`github.com` 与 `git clone` 仍 403。
所以 `INDEX.md` 是**检索引擎 + 路由器**，不是目录清单。
keywords 必须**原子化**（写查询侧语言）。

## 目录

```
SEED.md              自举种子
INDEX.md             路由器 → INDEX-{memory,skills,assets}.md
CHANGELOG.md         变更日志（重点记失效路径）
projects/            项目上下文（指令优先于通用约定）
presets/             预设（R001 基础层，其余继承）
saved/               保存项（开场种子、回推命令）
skills/              13 个 Skill（含 skill-author 能力自举）
memory/              working / recent / longterm / archive
ops/                 执行体注册表 · 工具协议 · 失效诊断 · 产物台账
QUEUE.md             任务队列（人触发的 cron）
```

→ 详见 `README-detail.md`（设计约束 / 移植边界 / 反超项）
