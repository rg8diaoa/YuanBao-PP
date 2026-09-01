# M011 · 沙盒持久化探针（★跨会话验证中★）

> 埋设：2026-09-01 会话。**下次开局先查探针，再规划。**
> 要回答：/data/user_persistent_data 是否跨会话持久？有无 TTL 销毁？

## 探针位置（三组对照）
| 位置 | 作用 |
|---|---|
| `/data/user_persistent_data/PROBE-persistence.md` | 主实验组 |
| `/data/user_persistent_data/PROBE-baseline.md` | 本次实测基线 |
| `/data/workspace/PROBE-workspace.md` | 对照组（判断是否单独重置） |

## 下次会话执行（一行）
```bash
ls /data/user_persistent_data/ /data/workspace/ 2>&1; \
echo "CBID=$SCF_POD_ID"; grep virtio /proc/mounts; TZ='CST-8' date
```

## 判定表
| persistent | workspace | virtio tag | cubebox | 结论 |
|---|---|---|---|---|
| 在 | 在 | 同 | 同 | 全持久，沙盒未重建 |
| 在 | 不在 | 同 | 同 | **仅 persistent 持久** |
| 在 | 不在 | 变 | 变 | 跨容器持久（真·持久卷） |
| 不在 | — | — | — | 全销毁 或 TTL 到期 |

## 本次基线（比对用）
- virtio_rw tag = **44e51c2a**（卷级标识，比容器 ID 更硬）
- cubebox = **R4LdtTk9lN_0**
- 卷 500M 已用 31M；与 workspace 同设备号 67，但**独立绑定互不互见**

## ★未证实前，不当持久化用★
- 目录名是产品方起的，**名字 ≠ 行为**
- 已实测：全盘搜更早会话拉过的 AgentPrecept = **零残留**
  → 但只能证明"上次会话后没了"，**证伪不了"24h TTL"**（两种可能快照相同）
- 验证完成前，**腾讯文档仍是唯一可信落盘通道**

→ 同期环境实测见 `sandbox-facts-20260901.md`
