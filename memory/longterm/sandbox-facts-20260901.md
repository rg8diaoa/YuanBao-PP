# M012 · 沙盒重测（2026-09-01）· 推翻 M002 多条

> 最后实测：2026-09-01 03:0x CST。**与 M002 冲突时以本文件为准。**

## 网络（curl 实测）
| 目标 | 结果 |
|---|---|
| github.com | ❌ 403（未变） |
| **codeload.github.com** | ✅ **整包 zip（最快，推荐）** |
| raw.githubusercontent.com | ✅ 单文件 |
| **api.github.com** | ✅ **能列目录（推翻 M002「被拦截」）** |
| cdn.jsdelivr.net | ✅ 301 |
| gitee.com | ❌ 403 |

- `git clone` ❌ 403 → 改用 **codeload 整包下载解压**（90 文件 140KB，秒级）
- M002b 推论 2「列不了目录→必须靠 INDEX」**论据失效**
  → INDEX 保留，但理由换成大小红线/通道限制，**不是"不能遍历"**

## 时钟（★高频坑★）
沙盒 = **UTC**，用户 = **CST(+8)**。所有时间戳 **+8** 才是体感时间。

## 挂载架构
| 路径 | 类型 |
|---|---|
| `/` | overlay2，lowerdir=共享只读镜像（戳 Aug 21 / Aug 28，非会话残留） |
| `/data/inputs`、`/mnt/official_skills` | virtio_ro_22eb8f02（只读） |
| `/data/workspace`、`/data/user_persistent_data` | virtio_rw_44e51c2a（读写，独立绑定**互不互见**） |

- 无 cron / tmpwatch / TTL 环境变量 → **销毁在虚拟化调度层，容器内不可见**
- 全盘 `who`/`ps` 只有本会话 → 共享的是**只读镜像层**，不是用户数据

## 与 M002 的冲突处置
M002 为 pinned **暂不改**，本文件作增量更正；下次重测后合并回 M002。
