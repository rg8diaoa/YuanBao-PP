# SKILL: patch-export · 产出回推包

> **触发**：需要把记忆变更写回仓库时
> **约束**：沙盒**不能 push**（实测 403），必须产出变更交给外部执行体

## 三种通道（按序降级）

### A · 直接贴回复（优先）
- 适用：短记忆 <500 字
- 做法：把变更内容直接写进回复，用户复制粘贴
- 成本：**零**

### B · patch → Bot push（常规）
- 适用：常规 / 批量变更
- 做法：
  1. 沙盒内 `git init` + 基线提交
  2. 应用变更
  3. `git diff > memory-update-NNN.patch`
  4. 交付 patch，由 Bot `git apply` + commit + push
- **基线对齐**：让 Bot 先回 `git rev-parse HEAD`，按同一 commit 出 patch
- 文件名用**英文短名**（避中文路径编码问题）

### C · 完整文件 → 用户 Download（保底）
- 适用：Bot 不在线 / patch 冲突
- 做法：打包 zip，用户手动上传

## patch 生成规范
```bash
cd yuanbao-pp && git init -q && git add -A && git commit -qm base
# 应用变更后：
git diff > update-$(date +%Y%m%d).patch
```

## 交付时必附
- 变更清单（改了哪些文件、为什么）
- 建议的 commit message
- 冲突时的降级方案（→ 通道 C）
