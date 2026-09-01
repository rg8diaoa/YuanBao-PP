#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ybpp 全文检索（P2）：会话内 FTS5 + jieba 临时索引

★定位★
不是替代标题检索，是**会话内的加速层**。
- 每会话首次调用建索引（0.6 秒 / 78 篇），之后查询走内存，毫秒级
- **不上传、不持久化** → 用完即弃，不占腾讯文档配额
  （索引 368KB → base64 490KB，实测存不下，见架构报告）

★为什么必须 jieba★
FTS5 默认 unicode61 把整段中文当一个 token：
    查「沙盒」「持久化」→ 0 条；查「TTL」→ 命中（英文靠空格天然可切）
trigram 只支持 ≥3 字：「持久化」✅ /「沙盒」❌
→ 中文必须外挂分词器

★为什么不靠它做主检索★
索引类文件（INDEX / CHANGELOG）包含所有关键词，永远排最前，
实测查「沙盒 持久化」命中 CHANGELOG 而非 M011 本体。
→ 主检索仍走标题关键词（search-file tag_type 1）

用法：
  python3 tools/fts.py build            # 建/重建索引
  python3 tools/fts.py query "沙盒 持久化"
  python3 tools/fts.py query "github push" -n 5
  python3 tools/fts.py stats            # 索引规模
"""
import os, sys, sqlite3, time, re

ROOT = '/data/workspace/YuanBao-PP'
DB = '/tmp/ybpp_fts.db'

EXCLUDE_DIRS = ('packages', 'node_modules', '.git', '.tdocs')

# 需要排除的"关键词污染"文件（索引类，永远排在前面）
NOISE = {
    'INDEX.md', 'INDEX-memory.md', 'INDEX-skills.md', 'INDEX-assets.md',
    'CHANGELOG.md',
}
NOISE_PENALTY = 0.35      # 降权而非排除，避免漏掉真正需要时


def _jieba():
    try:
        import jieba
        jieba.setLogLevel(60)
        return jieba
    except ImportError:
        return None


def all_docs():
    out = {}
    for dp, dn, fn in os.walk(ROOT):
        dn[:] = [d for d in dn if d not in EXCLUDE_DIRS]
        for f in fn:
            if f.endswith('.md'):
                p = os.path.relpath(os.path.join(dp, f), ROOT)
                try:
                    out[p] = open(os.path.join(dp, f), encoding='utf-8', errors='ignore').read()
                except Exception:
                    pass
    return out


def cmd_build():
    jieba = _jieba()
    if jieba is None:
        print('❌ 缺 jieba。安装：pip install jieba')
        return 1
    docs = all_docs()
    t0 = time.time()
    if os.path.exists(DB):
        os.remove(DB)
    db = sqlite3.connect(DB)
    db.execute('CREATE VIRTUAL TABLE doc USING fts5(path, body, tokenize=unicode61)')
    for p, body in docs.items():
        seg = ' '.join(jieba.cut(body))
        db.execute('INSERT INTO doc VALUES(?,?)', (p, seg))
    db.commit()
    db.close()
    dt = time.time() - t0
    size = os.path.getsize(DB)
    print('✅ 索引已建：%d 篇 · %.2f 秒 · %.0f KB' % (len(docs), dt, size / 1024))
    print('   位置 %s（会话内有效，沙盒销毁即弃）' % DB)
    return 0


def cmd_query(q, n=8):
    jieba = _jieba()
    if jieba is None:
        print('❌ 缺 jieba'); return 1
    if not os.path.exists(DB):
        cmd_build()
    db = sqlite3.connect(DB)

    seg = ' '.join(jieba.cut(q))
    # 多个关键词用 AND，避免 OR 导致噪声爆炸
    toks = [t for t in seg.split() if t.strip()]
    match = ' AND '.join('"%s"' % t for t in toks) if toks else None

    rows = []
    if match:
        try:
            rows = db.execute(
                'SELECT path, bm25(doc) AS s FROM doc WHERE doc MATCH ? ORDER BY s LIMIT ?',
                (match, n * 3)).fetchall()
        except Exception as e:
            print('⚠️ 匹配失败（%s），尝试宽松模式' % str(e)[:40])
            rows = []

    if not rows:                                   # 降级：OR
        match2 = ' OR '.join('"%s"' % t for t in toks) if toks else None
        if match2:
            try:
                rows = db.execute(
                    'SELECT path, bm25(doc) AS s FROM doc WHERE doc MATCH ? ORDER BY s LIMIT ?',
                    (match2, n * 3)).fetchall()
            except Exception:
                rows = []

    db.close()
    if not rows:
        print('  未命中。试试更短的词，或改用标题检索：')
        print('  tdocs-cli manage search-file --pattern "<词>" --tag-info '
              '\'{"tag_type":1,"from":0,"size":20}\' --sort-rules \'{"asc":false,"sort_by":1}\'')
        return 0

    # 索引类文件降权
    scored = []
    for p, s in rows:
        sc = -float(s)
        if os.path.basename(p) in NOISE:
            sc *= NOISE_PENALTY
        scored.append((sc, p))
    scored.sort(reverse=True)

    print('  查询「%s」→ %d 条（已对索引类文件降权 0.35x）' % (q, min(len(scored), n)))
    print()
    for sc, p in scored[:n]:
        print('    %6.2f  %s' % (sc, p))
    return 0


def cmd_stats():
    if not os.path.exists(DB):
        print('索引不存在，先跑 build'); return 1
    db = sqlite3.connect(DB)
    n = db.execute('SELECT count(*) FROM doc').fetchone()[0]
    db.close()
    print('  文档数: %d' % n)
    print('  索引大小: %.0f KB' % (os.path.getsize(DB) / 1024))
    print('  base64 后: %.0f KB  ← 这就是不存回腾讯文档的原因'
          % (os.path.getsize(DB) * 4 / 3 / 1024))
    return 0


def main():
    a = sys.argv
    if len(a) < 2:
        print(__doc__); return 2
    c = a[1]
    if c == 'build':
        return cmd_build()
    if c == 'query':
        if len(a) < 3:
            print('需要查询词'); return 2
        n = 8
        if '-n' in a:
            i = a.index('-n')
            if i + 1 < len(a):
                n = int(a[i + 1])
        return cmd_query(a[2], n)
    if c == 'stats':
        return cmd_stats()
    print(__doc__); return 2


sys.exit(main())
