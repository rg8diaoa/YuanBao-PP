# SKILL: kb-wiki · 知识库建库与维基化

> **激活**：任务含 知识库 / 建库 / 同步 / wiki / 迁移 / 索引 时自动载入
> **作用**：把本地记忆同步到腾讯文档，并组织成可检索的 wiki

## 架构（2026-09-01 定稿）

```
文件夹承载路径 + 标题承载关键词 + INDEX 承载路由
ybpp/
├── pub/            公共记忆（画像/沙盒/技能/教训）
└── proj-<项目名>/  项目专属
标题格式：<编号>|<短名>|<关键词>   ≤34 runes
```

**为什么关键词必须在标题**：正文检索要会员、语义检索质量 0，
标题是唯一免费且准确的检索入口 → 等于自建 curated 倒排索引。

## 命令

| 命令 | 作用 |
|---|---|
| `tools/kb.py build` | 建库（md5 增量，断点续传，退避重试） |
| `tools/kb.py search <词>` | 按关键词检索 |
| `tools/kb.py index` | 生成总索引 |
| `tools/kb.py archive` | 扫描旧库生成归档清单（**只记录不删**） |
| `tools/wiki.py tree` | 建目录树，folder_id 落盘 |
| `tools/wiki.py migrate` | 改名 + 移动（**改名而非重建**，省 79 次大流量 create） |
| `tools/wiki.py sync` | 内容变更增量同步（新建→移入→删旧） |
| `tools/wiki.py index` | 生成 WIKI 索引（含 folder 树 + 交叉链接） |

## ★定位索引文档★
索引本身是 create 语义（无法原地更新），每次生成留一份新的。
按标题固定 + 取**修改时间最新**：
```bash
tdocs-cli manage search-file --pattern "WIKI-INDEX" \
  --tag-info '{"tag_type":1,"from":0,"size":20}' \
  --sort-rules '{"asc":false,"sort_by":1}'
```

## 取回内容（正文是 base64，必须解码）
```bash
tdocs-cli manage get-content --file-id "<id>" --format plain > /tmp/c.json
python3 -c "import json,base64;print(base64.b64decode(
  json.load(open('/tmp/c.json'))['content'].strip()).decode())"
```

## 红线
- 交付/删除前**先确认**：`kb.py build` 全绿 + `index` 生成成功
- 旧库处置**只归档不删**，等用户拍板
- 单份取回约 **4.8 秒**，全量重扫 78 份约 6 分钟 → 用 INDEX 路由，别全扫
