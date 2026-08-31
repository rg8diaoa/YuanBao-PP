# M006b · 旧版规则（从 conventions 分出）

## 安全（红线）
- **不接触、不保存任何 Token / 私钥**
- 私有代码通过贴代码/发文件方式提供，**不授予仓库访问权**
- Token 最小权限 + 用完 revoke

## 产出约定
- 文件命名与用户提问语言一致；**仓库内文件用英文短名**（避编码问题）
- 补丁用统一 unified diff
- 结构化产出优先：结论先行 + Markdown + 实测数据标注

## 协作约定
- 元宝负责：读码 → 定位 → 改码 → 隔离验证 → 产出 patch
- Bot / 用户负责：apply + commit + push
- **基线对齐**：Bot 先回 `git rev-parse HEAD`，我按同一 commit 出 patch
