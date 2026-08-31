# M004 · 记忆架构

## 自举链（核心）
```
用户粘贴一行 URL
  → SEED.md        （种子，≤1.5KB，只需 2 次读取即可工作）
  → INDEX.md       （检索引擎：keywords/weight/访问/状态）
  → 命中的记忆片    （按需，不全读）
  → skills/        （扩展能力）
  → session-close  （回写 INDEX → 仓库 → 下次会话）
```
**每一环只需知道下一环的地址，不需要知道全局。这就是自举。**

## 双维度
| | 短期 L1 | 中期 L2 | 长期 L3 |
|---|---|---|---|
| user 画像 | | | ✓ |
| feedback 反馈 | ✓ | | ✓ |
| topic 话题 | ✓ | ✓ | ✓ |
| reference 资料 | | ✓ | ✓ |

## 关键机制
- **INDEX 检索**：keywords 是检索键，路径只是取件地址
- **weight 衰减**：命中 +1（上限10）；w<4 且 30 天未命中 → decay → archived
- **delta 化**：`{add, modify, deprecate}`，适配 git patch
- **蒸馏非删除**：L2 溢出 → 提炼稳定模式进 L3 → 原件移 archive
- **断链自愈**：文件名 `YYYY-MM-DD-NNN.md`，parent 只是优化不是依赖
- **分片 ≤2KB**：读取侧会摘要化大文件（实测约束）

## 我做对的部分（约束导出，非凭空）
FACT/INFER/ASSUME 分级（对方未明确做）· ≤2KB 分片 · delta 化 · 日期命名断链自愈
