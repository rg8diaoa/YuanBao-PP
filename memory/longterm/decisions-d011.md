# D011 · 交付规范

## D011 · 完整版交付必须带 .git（2026-08-31 用户拍板）

- **决策**：`ybpp-project.zip`（完整版）**每次都必须含 `.git/`**；
  `ybpp-public.zip`（脱敏版）**不含**
- **理由**：要的是**可续接的历史**，不是裸文件。新会话解压后应能
  `git log` 并继续提交
- **配套**：`install-hooks.sh` 双模式
  - `--private`：豁免 `.tdocs/` 与 `TDocs-Index.md`（完整版固有组成），
    只查新增行，首次提交自动放行
  - 默认（公开模式）：严格，全量检查
- **★此后每次交付前必须验证★**
  ```bash
  unzip -l ybpp-project.zip | grep -c 'ybpp/\.git/'   # > 0
  unzip -l ybpp-public.zip  | grep -c '\.git/'        # = 0
  ```
- **踩过的坑**：zip 会保留钩子文件与权限位（实测解压后可继续提交），
  但**首次打包时项目里根本没有 .git** —— 需先 `git init` 并首次提交

---

## D012 · 凭证集中化：CREDENTIALS.md 为唯一来源

- **用户提出**：新会话续接需要一份含私有凭证的文件；push 时变脱敏模板，
  别人使用时可填自己的凭证发给他的元宝
- **实现**：
  - `CREDENTIALS.md` 集中全部私有值（身份/腾讯文档/GitHub/执行体/网络）
  - 其余文件**只引用**不内联（已改 SEED / current / WEB-VERIFY）
  - `sanitize.py :: templatize_credentials()` 保留结构挖掉值 → 模板
  - 私人模式豁免它（集中化的意义：**只有这一处需要豁免**）
- **为什么集中**：散落时每处都要单独豁免，规则复杂且易漏；
  集中后规则收敛为一个文件，其余一律严格
- **未集中（有意保留）**：`TDocs-Index.md`、`.tdocs/map.json` 是**映射表本体**
  （数据不是引用），保留值
