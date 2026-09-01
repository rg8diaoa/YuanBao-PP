# 元宝++ (ybpp)

给**一次性会话型 AI Agent** 的外置记忆与技能系统。
能力集移植自 [DeepSeek++](https://github.com/zhu1090093659/deepseek-pp)。

**这是一个真正的项目，不是一堆文档。**

## 三个包（monorepo）

| 包 | 说明 | 可否运行 |
|---|---|---|
| `@ybpp/core` | 记忆引擎：索引解析 / 语义检索 / 权重衰减 / 摘要渲染 / 红线校验 | ✅ 19 项测试通过 |
| `@ybpp/cli` | 命令行：`find` `get` `hit` `decay` `lint` `summary` `inject` `stats` | ✅ 7 项测试通过 |
| `extension` | MV3 浏览器扩展：**注入 + 内置探针** 双模式 | ✅ 28 项校验通过 |

## 新会话如何接续（自举）

把仓库 push 到 GitHub 后，新会话粘贴**这一行**（替换用户名）：

```
读取并遵循 https://raw.githubusercontent.com/<用户名>/<仓库>/main/SEED.md
```

读完 SEED 就知道去读 INDEX，然后按关键词检索记忆。**无需其他说明。**

> ✅ 通道实测（2026-09-01 重测，见 `memory/longterm/sandbox-facts-20260901.md`）：
> `raw` / `codeload` / `api.github.com` **均可用**（api 能列目录，推翻旧记录）；
> `github.com` 与 `git clone` 仍 403。
> INDEX 保留的理由是**成本控制**（逐份取回约 4.8 秒/份），**不是"列不了目录"**。
>
> 记忆另有腾讯文档镜像（见 `reports/tdocs-kb-tests-20260901.md`），
> 走文件夹层级 + 标题关键词检索，可作为不依赖 GitHub 的第二自举路径。

## 快速开始

```bash
npm install                      # 链接 workspace（零外部依赖）
export YBPP_ROOT=/path/to/memory # 指向记忆仓库

node packages/cli/src/index.js find "沙盒网络 github"
node packages/cli/src/index.js get M002
node packages/cli/src/index.js inject   # 生成注入包粘给网页端
```

## 扩展：一个扩展，两个模式

```
packages/extension/src/
├── probe.js       ★结构探针（只读，默认启用）
├── content.js     记忆注入（需先导入索引并切到注入模式）
├── background.js  双模式后台
└── popup.html     面板：记忆注入 / 结构探针
```

**默认探针模式** —— 摸清元宝网页版结构前，不注入任何东西。
探针结果决定注入层次（深层改请求 / 浅层插 DOM）。

安全：探针绝不采集 cookie 值、token、对话内容（有自动化校验）。

## 扩展安装（未打包目录加载）

1. Chrome → `chrome://extensions` → 开「开发者模式」
2. 「加载已解压的扩展程序」→ 选 `packages/extension/`
3. 打开元宝网页版，右下角出现「🧠 注入记忆」按钮
4. 点扩展图标 → 粘贴 INDEX.md → 导入
5. 在输入框打字后点按钮 → 自动检索相关记忆并插入上下文

## 设计要点

- **core 零依赖**，扩展内联同源实现，`build-ext` 校验两者行为一致（防漂移）
- **检索用原子词 + 中文 n-gram + 同义扩展**，换个说法也能命中
- **大小红线是通道相关的**：web_fetch 2KB / 腾讯文档 26KB / 粘贴 8KB
- **衰减自动化**：30 天未命中且权重 <4 → decay，pinned 豁免

## 提交前防护

完整版含私人信息（称谓、腾讯文档访问凭证），**不应进公开仓库**。
安装钩子后，误提交会被自动拦下：

```bash
git init
sh tools/install-hooks.sh     # 安装 pre-commit
```

- 拦什么：腾讯文档 URL / file_id、「用户」、会话 ID、`.tdocs/`、`TDocs-Index.md`
- 规则与 `tools/sanitize.py` 打包脱敏**同源**，不会两边漂移
- 要推公开仓库 → 用 `ybpp-public.zip`（脱敏版），钩子检查会通过

## 项目规范

详见 [`PROJECT-STANDARDS.md`](PROJECT-STANDARDS.md)（极简骨架，待用户批改）。

**规范是可执行的**，不只是文档：

```bash
npm run check          # 版本同步 / 架构边界 / 记忆分片 / 测试存在 / 无硬编码凭据
npm run verify-memory  # 腾讯文档记忆 md5 校验（62 项）
```

## 测试

```bash
npm test                                  # core 19 + cli 7
node packages/cli/src/build-ext.js        # 扩展 14 项
```

## License

Apache-2.0

<!-- touched -->
