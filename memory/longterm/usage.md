# M010 · 项目用法（★新会话先看★）

> 回答三个问题：**怎么用 / 怎么加载 / 代码怎么复用**

## 1 · 怎么用

| 我想… | 怎么做 |
|---|---|
| CLI 检索记忆 | `YBPP_ROOT=. node packages/cli/src/index.js find "关键词"` |
| 生成注入包 | `... inject` |
| 检查分片红线 | `... lint` |
| 同步腾讯文档 | `python3 tools/tdocs-sync.py ping / batch / verify` |
| 规范校验 | `node tools/check-standards.js` |
| 出包 | 完整版 `zip -rq ybpp-project.zip ybpp`；脱敏版 `python3 tools/sanitize.py` |
| 装提交钩子 | `sh tools/install-hooks.sh [--private]` |

**凭证统一在 `CREDENTIALS.md`**，其余文件只引用不内联。

## 2 · 怎么加载（新会话自举）

```
本行 URL → SEED.md → 速取表 → 记忆片 →干活
                  ↓
        session-close → 回写 → 仓库/腾讯文档
```

- SEED **内嵌速取表**，命中即直达（2 跳）；未命中走 INDEX 路由
- `SEED-TIER0.md` 是弱模型降级版（把检索降级为读打包全文）
- 无网络时：`PACK.md` 单文件自包含（含身份/状态/下一步）
- **腾讯文档仅 PC 端可用**（APP 状态 400006）

## 3 · 代码怎么复用

| 部分 | 通用性 | 复用方式 |
|---|---|---|
| `packages/core` | ★通用 | 纯逻辑零依赖，任何记忆系统可直接用 |
| `packages/cli` | ★通用 | 换 `YBPP_ROOT` 即指向别的记忆库 |
| `packages/extension` | 绑定元宝 | 改 `manifest.matches` 可换站点 |
| `tools/tdocs-sync.py` | 半通用 | base64 保真方案适用于**任何**富文本存 markdown 的场景 |
| `tools/sanitize.py` | 半通用 | 改 `TEXT_RULES` 即换脱敏规则 |

**给别人用的最小路径**：
```bash
python3 tools/sanitize.py     # 出脱敏包
# 对方：填 CREDENTIALS.md → 跑 tdocs-sync.py → 即可用
```

## 4 · 硬约束
- `memory/**` 单文件 ≤2KB（web_fetch 会摘要化）
- 未验证的事不许声称可用
- 改代码后必须跑全量：三套测试 + 规范校验
