#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ybpp 知识库：按新标题格式批量建库 + 旧文档归档

★新标题格式（2026-09-01 定）★
    ybpp|<命名空间>|<文件路径>|<关键词1,关键词2,...>

- 命名空间：pub = 跨项目公共记忆；proj-<项目名> = 项目专属
- 分隔符用 |（实测：冒号 : 会让 CLI 返回非 JSON，禁用）
- 内容仍是 base64 保真（表格/代码/引号不丢）
- 检索走 search-file --tag_type 1（标题匹配，无需 VIP，与 base64 内容不冲突）
  ★注意：标题索引有 1-2 分钟延迟，刚建完不会立刻能搜到★

用法：
  python3 tools/kb.py build            # 批量建新库（断点续传，进度落盘）
  python3 tools/kb.py build --dry      # 只看将建什么
  python3 tools/kb.py index            # 生成/更新总索引文档
  python3 tools/kb.py archive          # 扫描旧库(ypp: 前缀)→ 生成归档清单文档
  python3 tools/kb.py search <关键词>  # 按关键词检索新库
"""
import os, sys, json, base64, hashlib, subprocess, time, re

ROOT = '/data/workspace/YuanBao-PP'
KB_MAP = os.path.join(ROOT, '.tdocs', 'kb-map.json')
INDEX_FID_FILE = os.path.join(ROOT, '.tdocs', 'kb-index-fid.txt')

# ---------- 命名空间规则 ----------
PUB_EXACT = {
    'memory/longterm/profile.md',            # 用户画像
    'memory/longterm/sandbox-facts.md',
    'memory/longterm/sandbox-facts-capability.md',
    'memory/longterm/sandbox-facts-20260901.md',
    'memory/longterm/sandbox-persistence.md',
    'memory/longterm/capability-boundary.md',
    'memory/longterm/conventions.md',
    'memory/longterm/conventions-rules.md',
    'memory/longterm/feedback.md',
    'memory/longterm/feedback-early.md',
    'memory/longterm/usage.md',
}
PUB_DIRS = ('skills/', 'presets/', 'saved/')


def namespace_of(rel):
    if rel in PUB_EXACT:
        return 'pub'
    for d in PUB_DIRS:
        if rel.startswith(d):
            return 'pub'
    return 'proj-yuanbao-pp'


# ---------- 关键词提取 ----------
def keywords_of(rel, full):
    kws = []
    base = os.path.basename(rel)[:-3]
    # M0xx / D0xx 编号
    m = re.search(r'\b([MD]\d{3})\b', open(full, encoding='utf-8', errors='ignore').read(400))
    if m:
        kws.append(m.group(1))
    # 首行标题文本（去标记）
    try:
        first = open(full, encoding='utf-8', errors='ignore').readline().strip()
        if first.startswith('#'):
            t = first.lstrip('#').strip()
            t = re.sub(r'[★（）()·:：\[\]【】|]', ' ', t)
            t = re.sub(r'\s+', ' ', t).strip()
            if 2 <= len(t) <= 24:
                kws.append(t)
            elif len(t) > 24:
                kws.append(t[:24])
    except Exception:
        pass
    # 路径拆词
    for part in re.split(r'[-/_.]', base):
        if len(part) >= 3 and part not in kws:
            kws.append(part)
    # 去重保序
    seen, out = set(), []
    for k in kws:
        if k and k not in seen:
            seen.add(k)
            out.append(k)
    return out[:6]


def title_of(rel, full):
    ns = namespace_of(rel)
    kw = ','.join(keywords_of(rel, full))
    return 'ybpp|%s|%s|%s' % (ns, rel, kw)


# ---------- 文件清单 ----------
def all_md():
    out = []
    for dp, dn, fn in os.walk(ROOT):
        dn[:] = [d for d in dn if d not in ('packages', 'node_modules', '.git', '.tdocs')]
        for f in fn:
            if f.endswith('.md'):
                out.append(os.path.relpath(os.path.join(dp, f), ROOT))
    return sorted(out)


# ---------- 腾讯文档 ----------
def sh(cmd, timeout=120):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)


def create(title, raw_bytes):
    b64 = base64.b64encode(raw_bytes).decode()
    arg = base64.b64encode(b64.encode()).decode()   # CLI 值 = base64(要存的 base64 文本)
    r = sh('tdocs-cli doc create-with-markdown --title "%s" --base64-markdown "%s"'
           % (title, arg))
    if '"file_id"' not in r.stdout:
        return None, (r.stdout + r.stderr).strip()[:160]
    out = r.stdout
    fid = out.split('"file_id": "')[1].split('"')[0]
    return fid, None


def read(fid):
    r = sh('tdocs-cli manage get-content --file-id "%s" --format plain' % fid)
    try:
        return json.loads(r.stdout).get('content', '')
    except Exception:
        return ''


def verify(rel, fid):
    raw = open(os.path.join(ROOT, rel), 'rb').read()
    want = hashlib.md5(raw).hexdigest()
    c = read(fid).strip()
    try:
        got = base64.b64decode(''.join(c.split()))
    except Exception as e:
        return False, 'decode fail %s' % str(e)[:50]
    return hashlib.md5(got).hexdigest() == want, ''


def load_map():
    return json.load(open(KB_MAP, encoding='utf-8')) if os.path.exists(KB_MAP) else {}


def save_map(m):
    os.makedirs(os.path.dirname(KB_MAP), exist_ok=True)
    json.dump(m, open(KB_MAP, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


# ---------- 命令 ----------
def cmd_build(dry=False):
    files = all_md()
    m = load_map()
    # ★按内容 md5 判定★：仅判断"在不在 map"会漏掉已改动的文件
    todo = []
    for f in files:
        cur = hashlib.md5(open(os.path.join(ROOT, f), 'rb').read()).hexdigest()
        rec = m.get(f)
        if not rec or not rec.get('ok') or rec.get('md5') != cur:
            todo.append(f)
    print('总文件 %d 个，待建 %d 个（已完成 %d）' % (len(files), len(todo), len(files) - len(todo)))
    if dry:
        for rel in todo[:80]:
            t = title_of(rel, os.path.join(ROOT, rel))
            print('  [%s] %s' % (namespace_of(rel), t[:100]))
        print('\n[dry] 未实际创建')
        return 0
    ok = bad = 0
    for i, rel in enumerate(todo, 1):
        full = os.path.join(ROOT, rel)
        raw = open(full, 'rb').read()
        title = title_of(rel, full)
        fid, err = create(title, raw)
        if err:
            # 退避重试
            for wait in (20, 45, 90):
                if '服务繁忙' in err or '50000' in err:
                    print('  ⏳ %s 服务繁忙，等 %ds 重试' % (rel, wait))
                    time.sleep(wait)
                    fid, err = create(title, raw)
                    if not err:
                        break
                else:
                    break
        if err:
            print('  ❌ %-44s %s' % (rel, err[:60]))
            m[rel] = {'ok': False, 'err': err[:120], 'title': title}
            bad += 1
            save_map(m)
            continue
        time.sleep(1)
        v, verr = verify(rel, fid)
        m[rel] = {'ok': v, 'file_id': fid, 'title': title,
                  'ns': namespace_of(rel), 'bytes': len(raw),
                  'md5': hashlib.md5(raw).hexdigest(),
                  'built_at': time.strftime('%Y-%m-%d %H:%M:%S')}
        save_map(m)
        if v:
            ok += 1
            print('  ✅ [%2d/%d] %-42s %s' % (i, len(todo), rel, fid))
        else:
            bad += 1
            print('  ❌ [%2d/%d] %-42s 校验失败 %s' % (i, len(todo), rel, verr))
        sys.stdout.flush()
        time.sleep(1)
    print('\n本轮 OK=%d FAIL=%d' % (ok, bad))
    return 0 if bad == 0 else 1


def cmd_index():
    """生成总索引文档（新格式），内容含完整映射表"""
    m = load_map()
    good = {k: v for k, v in m.items() if v.get('ok')}
    lines = ['# ybpp 知识库索引', '',
             '> 生成：%s · 共 %d 个文件' % (time.strftime('%Y-%m-%d %H:%M:%S'), len(good)),
             '> ★本文件由 tools/kb.py index 生成，是沙盒销毁后的唯一稳定锚点★', '',
             '## 怎么用', '',
             '1. 先搜标题找文件：`tdocs-cli manage search-file --pattern "<关键词>" '
             '--tag-info \'{"tag_type":1,"from":0,"size":50}\' '
             '--sort-rules \'{"asc":false,"sort_by":1}\'`',
             '2. 拿 file_id 取内容（内容是 base64，需解码）：',
             '   `tdocs-cli manage get-content --file-id "<id>" --format plain | '
             'python3 -c "import sys,json,base64;print(base64.b64decode('
             'json.load(sys.stdin)[\'content\'].strip()).decode())"`',
             '',
             '★标题索引有 1-2 分钟延迟；pattern 不能含冒号★', '',
             '## 命名空间',
             '| 空间 | 含义 |', '|---|---|',
             '| `pub` | 跨项目公共记忆（用户画像 / 沙盒环境 / 技能 / 教训） |',
             '| `proj-<名>` | 项目专属记忆 |', '',
             '## 映射表', '',
             '| 路径 | 空间 | file_id | 大小 | 链接 |', '|---|---|---|---|---|']
    for rel in sorted(good):
        v = good[rel]
        url = 'https://docs.qq.com/doc/' + v['file_id']
        lines.append('| `%s` | %s | `%s` | %dB | [打开](%s) |'
                     % (rel, v.get('ns', '?'), v['file_id'], v.get('bytes', 0), url))
    content = '\n'.join(lines) + '\n'
    title = 'ybpp|pub|KB-INDEX|索引,总表,映射,路由'
    fid, err = create(title, content.encode())
    if err:
        print('❌ 索引生成失败 :: %s' % err)
        return 1
    time.sleep(2)
    v, verr = None, ''
    back = read(fid)
    try:
        v = base64.b64decode(''.join(back.split())).decode() == content
    except Exception as e:
        verr = str(e)[:60]
    print('✅ 索引文档已生成')
    print('   file_id = %s' % fid)
    print('   %d 条映射 · 校验 %s %s' % (len(good), v, verr))
    open(INDEX_FID_FILE, 'w').write(fid)
    print('   已写入 %s' % INDEX_FID_FILE)
    return 0


def scan_all(pattern, max_pages=40):
    """★翻页全量扫描★
    坑1：search-file 单次上限 50 条，不翻页会严重少统计
         （实测搜 ypp：只取第1页=49 条，翻页后真实 198 条）
    坑2：search-file 返回字段是 file_name；list-file 返回的是 name
    """
    out, seen = [], set()
    for frm in range(0, max_pages * 50, 50):
        r = sh('tdocs-cli manage search-file --pattern "%s" '
               '--tag-info \'{"tag_type":1,"from":%d,"size":50}\' '
               '--sort-rules \'{"asc":false,"sort_by":1}\' --format json'
               % (pattern, frm), timeout=90)
        try:
            d = json.loads(r.stdout)
        except Exception:
            break
        fdl = [f for g in d.get('result', []) for f in g.get('file_data_list', [])]
        for f in fdl:
            fid = f.get('file_id')
            if fid and fid not in seen:
                seen.add(fid)
                out.append(f)
        if d.get('is_over') or not fdl:
            break
    return out


def cmd_archive():
    """扫描旧库（ypp: / ypp| 前缀），生成归档清单文档（只记录，不删除）"""
    hits = scan_all('ypp')
    items = []
    for f in hits:
        name = f.get('file_name', '')
        if name.startswith(('ypp:', 'ypp|')) and not name.startswith('ybpp'):
            items.append((name, f.get('file_id'), f.get('doc_url', '')))
    items.sort()
    uniq = sorted(set(n for n, _, _ in items))
    lines = ['# ybpp 旧库归档清单（★待你决定是否删除，我未删任何东西★）', '',
             '> 生成：%s' % time.strftime('%Y-%m-%d %H:%M:%S'),
             '> **共 %d 份文档，涉及 %d 个唯一路径名**（多次上传导致堆积）'
             % (len(items), len(uniq)),
             '> 新库已建成后，这些是历史遗留（旧标题格式 `ypp:`）',
             '> 删除命令：`tdocs-cli manage delete-file --file-id "<id>" '
             '--delete-type 1 --remove-type 2`', '',
             '## 清单', '', '| 旧标题 | file_id | 链接 |', '|---|---|---|']
    for name, fid, url in items:
        lines.append('| `%s` | `%s` | [打开](%s) |' % (name, fid, url))
    lines += ['', '## 唯一路径名（%d 个）' % len(uniq), '']
    for n in uniq:
        cnt = sum(1 for x, _, _ in items if x == n)
        lines.append('- `%s`（%d 份）' % (n, cnt))
    lines += ['', '## 注意', '',
              '- 上方仅为**搜索可见**的部分（单次最多 50 条，可能有遗漏）',
              '- 删除前建议先确认新库已完整（跑 `kb.py build` 全绿 + `index` 生成）',
              '- 删除是**移入回收站**，非永久销毁']
    content = '\n'.join(lines) + '\n'
    fid, err = create('ybpp|pub|KB-ARCHIVE-OLD|归档,旧库,待删,清单',
                      content.encode())
    if err:
        print('❌ 归档清单生成失败 :: %s' % err)
        return 1
    print('✅ 归档清单已生成（旧文档**一份未删**）')
    print('   file_id = %s · 收录 %d 份旧文档' % (fid, len(items)))
    return 0


def cmd_search(kw):
    r = sh('tdocs-cli manage search-file --pattern "%s" '
           '--tag-info \'{"tag_type":1,"from":0,"size":50}\' '
           '--sort-rules \'{"asc":false,"sort_by":1}\' --format json' % kw)
    try:
        d = json.loads(r.stdout)
    except Exception:
        print('❌ 检索失败（限流或索引延迟）')
        return 1
    n = 0
    for g in d.get('result', []):
        for f in g.get('file_data_list', []):
            name = f.get('file_name', '')
            if name.startswith('ybpp|'):
                n += 1
                print('  %-70s %s' % (name[:70], f.get('file_id')))
    print('  命中 %d 条（ybpp 新库）' % n)
    return 0


def main():
    a = sys.argv
    if len(a) < 2:
        print(__doc__); return 2
    c = a[1]
    if c == 'build':
        return cmd_build(dry=('--dry' in a))
    if c == 'index':
        return cmd_index()
    if c == 'archive':
        return cmd_archive()
    if c == 'search':
        if len(a) < 3:
            print('需要关键词'); return 2
        return cmd_search(a[2])
    print(__doc__); return 2


sys.exit(main())
