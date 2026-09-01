# SKILL: tdocs-ops · 腾讯文档操作规范

> **激活**：任务含 腾讯文档 / tdocs / 上传 / 检索 / 列举 / 文件夹 时自动载入
> **作用**：避开本会话踩过的全部坑（每条都是实测代价换来的）

## ★必知硬约束★

| 项 | 事实 | 后果 |
|---|---|---|
| 单次返回上限 | `search-file` / `list-file` **最多 50 / 20 条** | **不翻页＝数字必然错**（曾把 198 报成 49） |
| 字段分裂 | `search-file` 返回 `file_name`；`list-file` 返回 `name` | 用错字段＝解析出 0 条 |
| 标题长度 | ≤**36 runes**（中文算 1，不是字节） | 超了报 400001 |
| 正文检索 | `tag_type 3` 需会员（400014） | 只有标题能免费检索 |
| 语义检索 | `ai-search-file` 实测**相关命中 0 条** | 别用 |
| 建文档 | `create-with-markdown` **不支持 `--parent-id`** | 只能建完再 `move-file` |
| 索引延迟 | 标题索引 **1-2 分钟** | 刚建完搜不到，别误判失败 |
| 配额 | 按**流量**计，大文件易 `50000 服务繁忙` | 分批 + 间隔 + 退避 |

## 正确写法

### 全量枚举（★必须翻页★）
```bash
# search-file：from 翻页直到 is_over
for f in 0 50 100 150; do
  tdocs-cli manage search-file --pattern "ypp" \
    --tag-info "{\"tag_type\":1,\"from\":$f,\"size\":50}" \
    --sort-rules '{"asc":false,"sort_by":1}' --format json
done
# list-file：offset 翻页直到 finish=true，字段是 name 不是 file_name
```

### 检索（唯一免费可用的）
```bash
tdocs-cli manage search-file --pattern "<原子词>" \
  --tag-info '{"tag_type":1,"from":0,"size":50}' \
  --sort-rules '{"asc":false,"sort_by":1}'
```
- **子串匹配，不分词**：`沙盒 探针`（带空格）＝0 条，须拆词分别搜
- pattern **不能含冒号 `:`**（CLI 返回非 JSON）

### 内容保真
**必须 base64**。明文上传后：表格 `|`、代码块 ` ``` `、标题 `#`、粗体 `**`
全部丢失，引号转中文，URL 变 `HYPERLINK "..."` 域代码。
```bash
# 上传：CLI 值 = base64(要存的内容)
tdocs-cli doc create-with-markdown --title "t" --base64-markdown "<b64>"
```

## 文件夹（已实测可用）
```bash
create-file --type 10 --parent-id <父id>   # 建文件夹
move-file  --file-id X --target-folder-id Y
list-file  --list-type 1 --parent-id Y     # 枚举
delete-file --delete-type 1 --remove-type 2  # 级联删
```
移入文件夹后**标题检索依然有效**，两者可共存。

## 删除
`--delete-type 1 --remove-type 2`（缺参数会报 validation failed）
删除＝移入回收站，非永久销毁。
