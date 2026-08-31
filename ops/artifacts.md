# 产物台账（★沙盒会清空，未交付即丢失★）

| 路径 | 类型 | 说明 | 交付状态 | 方式 |
|---|---|---|---|---|
| `yuanbao-pp.zip` | zip | v1 完整包（20 文件） | delivered | 对话交付 |
| `yuanbao-pp-initial.patch` | patch | v1 初始回推补丁 | delivered | 对话交付 |
| `yuanbao-pp2/` | dir | **v2 全套（本版）** | pending | 待 zip 交付 |
| `bootstrap_verify.py` | py | 自举链验证脚本 | delivered | 随 v1 zip |
| `能力边界分析.html/.md` | 报告 | 元宝 vs WorkBuddy | delivered | 对话交付 |
| `外部记忆系统设计.md` | 报告 | v1 设计 | delivered | 对话交付 |
| `从文件系统到检索引擎.md` | 报告 | 与 DeepSeek++ 对比 | delivered | 对话交付 |

## 铁律
会话结束前 `pending` 必须清零，或明确告知用户会丢失。
