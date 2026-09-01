#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ybpp WIKI：文件夹层级 + 短标题 + 交叉链接索引（P0 + P1）

★为什么这么设计★
- 路径由**文件夹**承载，标题不再重复路径 → 标题从最长 113 runes 压到 ≤34
- **关键词必须留在标题**：search-file tag_type 3（正文检索）要会员，
  标题是唯一免费且准确的检索入口（tag_type 1）
- 交叉链接写进 INDEX 文档 → 人工可点的 wiki

★关键约束（实测）★
- 标题 ≤36 **runes**（rename-file-title 与 create-file 均校验，中文算 1）
- create-with-markdown **不支持 --parent-id** → 先建文档再 move-file
- 已有文档**改名(rename)而非重建(recreate)** → 省 79 次大流量 create

用法：
  python3 tools/wiki.py tree       # 建目录树，folder_id 落盘
  python3 tools/wiki.py migrate    # 改名 + 移动（断点续传）
  python3 tools/wiki.py index      # 生成 INDEX（含 folder 树 + 交叉链接）
  python3 tools/wiki.py all        # 依次执行以上三步
"""
import os, sys, json, base64, hashlib, subprocess, time, re

ROOT = '/data/workspace/YuanBao-PP'
TD = os.path.join(ROOT, '.tdocs')
KB_MAP = os.path.join(TD, 'kb-map.json')
FOLDER_MAP = os.path.join(TD, 'wiki-folders.json')
MIG_STATE = os.path.join(TD, 'wiki-migrate.json')
INDEX_FID = os.path.join(TD, 'wiki-index-fid.txt')

TITLE_BUDGET = 34          # 留 2 runes 余量（上限 36）
ROOT_FOLDER = 'ybpp'

PUB_EXACT = {
    'memory/longterm/profile.md', 'memory/longterm/sandbox-facts.md',
    'memory/longterm/sandbox-facts-capability.md',
    'memory/longterm/sandbox-facts-20260901.md',
    'memory/longterm/sandbox-persistence.md',
    'memory/longterm/capability-boundary.md',
    'memory/longterm/conventions.md', 'memory/longterm/conventions-rules.md',
    'memory/longterm/feedback.md', 'memory/longterm/feedback-early.md',
    'memory/longterm/usage.md',
}
PUB_DIRS = ('skills/', 'presets/', 'saved/')


# ---------------- 基础 ----------------
def sh(cmd, timeout=150):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)


def _backoff(fn, *a, **kw):
    """50000 服务繁忙 退避重试；其它错误不重试"""
    waits = [0, 20, 45, 90, 150]
    last = None
    for i, w in enumerate(waits):
        if w:
            print('      ⏳ 退避 %ds（第%d次重试）' % (w, i))
            time.sleep(w)
        r = fn(*a, **kw)
        if r.get('ok'):
            return r
        last = r
        err = str(r.get('err', ''))
        if '50000' not in err and '服务繁忙' not in err:
            return r
    return last or {'ok': False, 'err': 'unknown'}


def load(p, default=None):
    if os.path.exists(p):
        try:
            return json.load(open(p, encoding='utf-8'))
        except Exception:
            pass
    return default if default is not None else {}


def save(p, obj):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(obj, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


# ---------------- 命名空间 / 目录 ----------------
def ns_of(rel):
    if rel in PUB_EXACT:
        return 'pub'
    for d in PUB_DIRS:
        if rel.startswith(d):
            return 'pub'
    return 'proj-yuanbao-pp'


def folder_of(rel):
    """目标文件夹路径，如 ybpp/pub/memory/longterm"""
    parts = [ROOT_FOLDER, ns_of(rel), os.path.dirname(rel)]
    return '/'.join(x for x in parts if x)


# ---------------- 短标题 ----------------
def make_title(rel):
    """≤34 runes：<编号>|<短名>|<关键词>"""
    full = os.path.join(ROOT, rel)
    body = open(full, encoding='utf-8', errors='ignore').read(600)
    stem = os.path.basename(rel)[:-3]

    mid = ''
    m = re.search(r'\b([MD]\d{3})\b', body)
    if m:
        mid = m.group(1)

    # 首行标题 → 关键词
    kws = []
    first = body.split('\n')[0].strip()
    if first.startswith('#'):
        t = re.sub(r'[★（）()·:：\[\]【】|、`]', ' ', first.lstrip('#').strip())
        t = re.sub(r'\s+', ' ', t).strip()
        # 取前 2 个语义块
        kws.append(t[:14])
    # 文件名拆词补充
    for p in re.split(r'[-/_.]', stem):
        if len(p) >= 3:
            kws.append(p)

    seen, kws2 = set(), []
    for k in kws:
        k = k.strip()
        if k and k not in seen:
            seen.add(k)
            kws2.append(k)

    head = (mid + '|') if mid else (stem[:16] + '|')
    budget = TITLE_BUDGET - len(head)
    tail = ','.join(kws2[:3])
    if len(tail) > budget:
        tail = tail[:budget].rstrip(',')
    return head + tail


# ---------------- 腾讯文档操作 ----------------
def create_folder(name, parent_id=None):
    def _do():
        cmd = 'tdocs-cli manage create-file --title "%s" --type 10' % name
        if parent_id:
            cmd += ' --parent-id "%s"' % parent_id
        cmd += ' --format json'
        r = sh(cmd)
        if '"file_id"' in r.stdout:
            return {'ok': True, 'file_id': r.stdout.split('"file_id": "')[1].split('"')[0]}
        return {'ok': False, 'err': ((r.stdout or '') + (r.stderr or '')).strip()[:160]}
    return _backoff(_do)


def _ok(r):
    """★错误可能只在 stderr（曾因此把 78 次失败全判成成功）★
    stdout 为 '{}' 且 stderr 为空才算真成功"""
    out = (r.stdout or '') + (r.stderr or '')
    if 'error' in out.lower() or 'retcode' in out or '400001' in out:
        return False, out.strip()[:160]
    return True, ''


def rename(fid, title):
    def _do():
        r = sh('tdocs-cli manage rename-file-title --file-id "%s" --title "%s" --format json'
               % (fid, title))
        ok, err = _ok(r)
        return {'ok': ok, 'err': err}
    return _backoff(_do)


def move(fid, folder_id):
    def _do():
        r = sh('tdocs-cli manage move-file --file-id "%s" --target-folder-id "%s" --format json'
               % (fid, folder_id))
        ok, err = _ok(r)
        return {'ok': ok, 'err': err}
    return _backoff(_do)


def upload(title, content_bytes):
    """内容 base64 → CLI 值再 base64 一次"""
    b1 = base64.b64encode(content_bytes).decode()
    b2 = base64.b64encode(b1.encode()).decode()

    def _do():
        tmp = '/tmp/_up_%d.b64' % os.getpid()
        open(tmp, 'w').write(b2)
        r = sh('tdocs-cli doc create-with-markdown --title "%s" --base64-markdown @%s '
               '--format json --timeout 120' % (title, tmp))
        if '"file_id"' in r.stdout:
            return {'ok': True, 'file_id': r.stdout.split('"file_id": "')[1].split('"')[0]}
        return {'ok': False, 'err': ((r.stdout or '') + (r.stderr or '')).strip()[:160]}
    return _backoff(_do)


# ---------------- 步骤 1：目录树 ----------------
def cmd_tree():
    m = load(KB_MAP)
    ok = [k for k, v in m.items() if v.get('ok')]
    folders = sorted(set(folder_of(r) for r in ok))

    fmap = load(FOLDER_MAP, {})
    print('需创建 %d 个文件夹路径' % len(folders))
    created = 0
    for fp in folders:
        if fp in fmap:
            continue
        parts = fp.split('/')
        parent = None
        cur = ''
        ok_all = True
        for p in parts:                       # 逐层确保存在
            cur = p if not cur else cur + '/' + p
            if cur in fmap:
                parent = fmap[cur]
                continue
            r = create_folder(p, parent)
            if not r.get('ok'):
                print('  ❌ %s :: %s' % (cur, str(r.get('err'))[:70]))
                ok_all = False
                break
            fmap[cur] = r['file_id']
            parent = r['file_id']
            created += 1
            print('  ✅ %-46s %s' % (cur, r['file_id']))
            time.sleep(1.5)
        save(FOLDER_MAP, fmap)
        if not ok_all:
            break
    print('\n新建 %d 个，累计 %d 个文件夹' % (created, len(fmap)))
    return 0


# ---------------- 步骤 2：改名 + 移动 ----------------
def cmd_migrate():
    m = load(KB_MAP)
    fmap = load(FOLDER_MAP)
    if not fmap:
        print('❌ 先跑 tree'); return 1
    st = load(MIG_STATE, {})

    todo = [(r, v) for r, v in m.items()
            if v.get('ok') and not (st.get(r, {}).get('renamed') and st.get(r, {}).get('moved'))]
    print('待迁移 %d 份（已完成 %d）' % (len(todo), len(st)))

    okc = badc = 0
    for i, (rel, v) in enumerate(todo, 1):
        fid = v['file_id']
        rec = st.setdefault(rel, {})
        new_title = make_title(rel)
        fp = folder_of(rel)
        folder_id = fmap.get(fp)

        if not rec.get('renamed'):
            r = rename(fid, new_title)
            if r.get('ok'):
                rec['renamed'] = True
                rec['new_title'] = new_title
            else:
                print('  ❌[%d] rename %s :: %s' % (i, rel, str(r.get('err'))[:60]))
                badc += 1
                save(MIG_STATE, st)
                continue
            time.sleep(1.2)

        if folder_id and not rec.get('moved'):
            r = move(fid, folder_id)
            if r.get('ok'):
                rec['moved'] = True
                rec['folder'] = fp
            else:
                print('  ❌[%d] move %s :: %s' % (i, rel, str(r.get('err'))[:60]))
                badc += 1
                save(MIG_STATE, st)
                continue
            time.sleep(1.2)

        print('  ✅[%2d/%d] %-40s → %s' % (i, len(todo), rel[:40], fp))
        save(MIG_STATE, st)
        if rec.get('renamed') and (rec.get('moved') or not folder_id):
            okc += 1
        sys.stdout.flush()

    print('\n本轮完成 %d，失败 %d' % (okc, badc))
    return 0 if badc == 0 else 1


# ---------------- 步骤 3：INDEX（folder 树 + 交叉链接）----------------
def doc_url(fid):
    return 'https://docs.qq.com/doc/' + fid


def cmd_index():
    m = load(KB_MAP)
    fmap = load(FOLDER_MAP)
    st = load(MIG_STATE, {})

    rows = []
    for rel, v in sorted(m.items()):
        if not v.get('ok'):
            continue
        rec = st.get(rel, {})
        title = rec.get('new_title') or make_title(rel)
        rows.append({
            'rel': rel, 'fid': v['file_id'], 'title': title,
            'folder': folder_of(rel), 'ns': ns_of(rel),
            'bytes': v.get('bytes', 0),
        })

    L = []
    L.append('# ybpp WIKI 索引')
    L.append('')
    L.append('> 生成：%s · %d 份文档 · %d 个文件夹'
             % (time.strftime('%Y-%m-%d %H:%M:%S'), len(rows), len(fmap)))
    L.append('> ★本文件由 tools/wiki.py index 生成，是沙盒销毁后的**唯一稳定入口**★')
    L.append('')
    L.append('## ★怎么定位本索引★')
    L.append('')
    L.append('索引本身是 create 语义（无法原地更新），每次生成会留一份新的。')
    L.append('按标题固定 + 取**修改时间最新**的一份：')
    L.append('')
    L.append('```bash')
    L.append('tdocs-cli manage search-file --pattern "WIKI-INDEX" \\')
    L.append("  --tag-info '{\"tag_type\":1,\"from\":0,\"size\":20}' \\")
    L.append("  --sort-rules '{\"asc\":false,\"sort_by\":1}'")
    L.append('```')
    L.append('')
    L.append('## ★怎么取回内容★（正文是 base64，必须解码）')
    L.append('')
    L.append('```bash')
    L.append('tdocs-cli manage get-content --file-id "<id>" --format plain > /tmp/c.json')
    L.append('python3 -c "import json,base64;print(base64.b64decode('
             'json.load(open(\'/tmp/c.json\'))[\'content\'].strip()).decode())"')
    L.append('```')
    L.append('')
    L.append('## ★检索★')
    L.append('')
    L.append('| 面 | 方式 | 会员 |')
    L.append('|---|---|---|')
    L.append('| 标题 | `search-file --tag_type 1` | ✅ 免费，**推荐** |')
    L.append('| 正文 | `search-file --tag_type 3` | ❌ 需会员 |')
    L.append('| 语义 | `ai-search-file` | ✅ 免费但**实测质量 0** |')
    L.append('')
    L.append('→ 关键词写在标题里 = 自建 curated 倒排索引。')
    L.append('→ 标题匹配是**子串**不分词，多词查询须拆成原子词分别搜。')
    L.append('→ 标题索引有 **1-2 分钟延迟**，刚建完搜不到别误判。')
    L.append('')
    L.append('## 目录树（folder_id）')
    L.append('')
    L.append('| 路径 | folder_id | 链接 |')
    L.append('|---|---|---|')
    for fp in sorted(fmap):
        L.append('| `%s` | `%s` | [打开](https://docs.qq.com/desktop/mydoc/folder/%s) |'
                 % (fp, fmap[fp], fmap[fp]))
    L.append('')
    L.append('## 文档映射（交叉链接：点标题直达）')
    L.append('')
    L.append('| 空间 | 所在目录 | 标题 | 本地路径 | 大小 |')
    L.append('|---|---|---|---|---|')
    for r in rows:
        L.append('| %s | `%s` | [%s](%s) | `%s` | %dB |'
                 % (r['ns'], r['folder'], r['title'].replace('|', '/'),
                    doc_url(r['fid']), r['rel'], r['bytes']))

    content = '\n'.join(L) + '\n'
    title = 'ybpp|WIKI-INDEX|索引,总表,交叉链接'
    r = upload(title, content.encode())
    if not r.get('ok'):
        print('❌ 生成失败 :: %s' % str(r.get('err'))[:120])
        return 1
    fid = r['file_id']
    time.sleep(2)
    back = sh('tdocs-cli manage get-content --file-id "%s" --format plain' % fid)
    okv = False
    try:
        got = base64.b64decode(''.join(json.loads(back.stdout)['content'].split()))
        okv = got.decode() == content
    except Exception:
        pass
    print('✅ WIKI 索引已生成')
    print('   file_id = %s  （%d 份文档 / %d 个文件夹）' % (fid, len(rows), len(fmap)))
    print('   回读校验 = %s' % okv)
    open(INDEX_FID, 'w').write(fid)
    return 0


def cmd_sync():
    """内容变更后的增量同步：建新文档(短标题) → 移入目录 → 删旧文档

    ★为什么不是原地更新★
    tdocs-cli 无"整体替换正文"命令（只有 insert/replace 片段）。
    内容变了只能新建；旧文档删掉，避免与 kb.py 的历史堆积问题重演。
    """
    m = load(KB_MAP)
    fmap = load(FOLDER_MAP)
    st = load(MIG_STATE, {})
    if not fmap:
        print('❌ 先跑 tree'); return 1

    # 目标集合：全部本地 md（含新增）+ kb-map 已有项 + tools/*.py
    targets = []
    seen = set()
    for dp, dn, fn in os.walk(ROOT):
        dn[:] = [d for d in dn if d not in ('packages', 'node_modules', '.git', '.tdocs')]
        for f in fn:
            if f.endswith('.md'):
                p = os.path.relpath(os.path.join(dp, f), ROOT)
                if p not in seen:
                    seen.add(p)
                    targets.append((p, os.path.join(dp, f)))
    for rel, v in m.items():
        if v.get('ok') and rel not in seen:
            seen.add(rel)
            targets.append((rel, os.path.join(ROOT, rel)))
    tdir = os.path.join(ROOT, 'tools')
    if os.path.isdir(tdir):
        for f in sorted(os.listdir(tdir)):
            if f.endswith('.py'):
                rel = 'tools/' + f
                targets.append((rel, os.path.join(tdir, f)))

    changed = []
    for rel, full in targets:
        if not os.path.exists(full):
            continue
        cur = hashlib.md5(open(full, 'rb').read()).hexdigest()
        rec = m.get(rel)
        if (not rec) or rec.get('md5') != cur:
            changed.append((rel, full, cur, rec))

    print('待同步 %d 份（变更/新增）' % len(changed))
    okc = badc = 0
    for i, (rel, full, cur, oldrec) in enumerate(changed, 1):
        title = make_title(rel) if rel.endswith('.md') else (os.path.basename(rel)[:-3] + '|工具,脚本')
        title = title[:34]
        r = upload(title, open(full, 'rb').read())
        if not r.get('ok'):
            print('  ❌[%d] upload %s :: %s' % (i, rel, str(r.get('err'))[:60])); badc += 1; continue
        newfid = r['file_id']
        time.sleep(1.5)
        fp = folder_of(rel) if rel.endswith('.md') else ROOT_FOLDER + '/proj-yuanbao-pp/tools'
        fld = fmap.get(fp)
        if not fld:
            # 目录不存在则建
            parts = fp.split('/'); parent = None; cur_p = ''
            for p in parts:
                cur_p = p if not cur_p else cur_p + '/' + p
                if cur_p in fmap:
                    parent = fmap[cur_p]; continue
                rr = create_folder(p, parent)
                if not rr.get('ok'): break
                fmap[cur_p] = rr['file_id']; parent = rr['file_id']; time.sleep(1.2)
            save(FOLDER_MAP, fmap)
            fld = fmap.get(fp)
        if fld:
            r2 = move(newfid, fld)
            if not r2.get('ok'):
                print('  ⚠️[%d] move 失败（内容已上传）%s' % (i, rel))
            time.sleep(1.2)
        m[rel] = {'ok': True, 'file_id': newfid, 'title': title, 'ns': ns_of(rel),
                  'bytes': os.path.getsize(full), 'md5': cur,
                  'built_at': time.strftime('%Y-%m-%d %H:%M:%S')}
        st[rel] = {'renamed': True, 'moved': bool(fld), 'new_title': title}
        save(KB_MAP, m); save(MIG_STATE, st)
        # 删旧
        if oldrec and oldrec.get('file_id'):
            sh('tdocs-cli manage delete-file --file-id "%s" --delete-type 1 '
               '--remove-type 2 --format json' % oldrec['file_id'])
        print('  ✅[%2d/%d] %-38s → %s' % (i, len(changed), rel[:38], fp))
        okc += 1
        sys.stdout.flush()
        time.sleep(1.2)
    print('\n同步完成 %d，失败 %d' % (okc, badc))
    return 0 if badc == 0 else 1


def cmd_verify():
    """★核对真实标题并修复★

    教训：rename 的错误只进 stderr，早先只看 stdout → 78 次失败全被判成功。
    因此不能信"调用返回"，必须**回查真实标题**才算数。
    """
    m = load(KB_MAP)
    st = load(MIG_STATE, {})
    rows = []
    for rel, v in sorted(m.items()):
        if v.get('ok'):
            rows.append((rel, v['file_id'], make_title(rel)))
    print('核对 %d 份文档的真实标题…' % len(rows))
    bad = []
    for i, (rel, fid, want) in enumerate(rows, 1):
        r = sh('tdocs-cli manage query-file-info --file-id "%s" --format json' % fid)
        try:
            real = json.loads(r.stdout)['file']['name']
        except Exception:
            real = None
        if real != want:
            bad.append((rel, fid, want, real))
        if i % 20 == 0:
            print('  …%d/%d' % (i, len(rows)))
            sys.stdout.flush()
        time.sleep(0.8)
    print()
    print('不匹配 %d 份' % len(bad))
    for rel, fid, want, real in bad[:12]:
        print('    %-40s 实际=%s' % (rel[:40], str(real)[:34]))
    if not bad:
        print('✅ 全部标题正确')
        return 0
    print('\n开始修复…')
    okc = badc = 0
    for i, (rel, fid, want, real) in enumerate(bad, 1):
        r = rename(fid, want)
        if r.get('ok'):
            okc += 1
            st.setdefault(rel, {})['new_title'] = want
            st[rel]['renamed'] = True
        else:
            badc += 1
            print('  ❌ %s :: %s' % (rel[:34], str(r.get('err'))[:60]))
        if i % 10 == 0:
            save(MIG_STATE, st)
            print('  …%d/%d' % (i, len(bad)))
            sys.stdout.flush()
        time.sleep(1.2)
    save(MIG_STATE, st)
    print('\n修复完成 %d，失败 %d' % (okc, badc))
    return 0 if badc == 0 else 1


def main():
    a = sys.argv
    if len(a) < 2:
        print(__doc__); return 2
    c = a[1]
    if c == 'tree':
        return cmd_tree()
    if c == 'migrate':
        return cmd_migrate()
    if c == 'sync':
        return cmd_sync()
    if c == 'verify':
        return cmd_verify()
    if c == 'index':
        return cmd_index()
    if c == 'all':
        for f in (cmd_tree, cmd_migrate, cmd_sync, cmd_verify, cmd_index):
            rc = f()
            if rc: return rc
        return 0
    print(__doc__); return 2


sys.exit(main())
