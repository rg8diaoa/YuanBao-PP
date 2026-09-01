#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
通过 GitHub REST API 推送文件（无需 git、无需 SSH）

用法：
    export GH_TOKEN=<你的 token>
    python3 gh_push.py --dry-run          # 只列出将提交的文件
    python3 gh_push.py                    # 真正推送

原理（Git Trees API，一次 commit 提交任意多个文件）：
  1. GET  refs/heads/<branch>       → 拿到 base commit
  2. GET  commits/<base>            → 拿到 base tree
  3. POST blobs（每个文件一个）      → 拿到 blob sha
  4. POST trees（树结构）            → 拿到新 tree
  5. POST commits                   → 拿到新 commit
  6. PATCH refs/heads/<branch>      → 移动分支指针

★安全★ token 只从环境变量读，不落盘、不打印、不进 git
"""
import os, sys, json, base64, urllib.request, urllib.error

REPO   = 'rg8diaoa/YuanBao-PP'
BRANCH = 'main'
ROOT   = '/data/workspace/YuanBao-PP'
TOKEN  = os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN')

TARGETS = [
    'memory/longterm/sandbox-persistence.md',
    'memory/longterm/sandbox-facts-20260901.md',
    'INDEX.md',
    'INDEX-memory.md',
    'memory/longterm/sandbox-facts.md',
    'memory/working/current.md',
]

DRY = '--dry-run' in sys.argv


def api(method, path, data=None):
    url = 'https://api.github.com' + path
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(url, data=body, method=method)
    req.add_header('Accept', 'application/vnd.github+json')
    req.add_header('User-Agent', 'ybpp-gh-push')
    if TOKEN:
        req.add_header('Authorization', 'Bearer ' + TOKEN)
    if body:
        req.add_header('Content-Type', 'application/json')
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode()), r.status
    except urllib.error.HTTPError as e:
        return json.loads(e.read().decode() or '{}'), e.code
    except Exception as e:
        return {'err': str(e)[:200]}, 0


def main():
    files = []
    for rel in TARGETS:
        full = os.path.join(ROOT, rel)
        if not os.path.exists(full):
            print('跳过（不存在）: %s' % rel); continue
        files.append((rel, open(full, 'rb').read()))

    print('将提交 %d 个文件到 %s@%s：' % (len(files), REPO, BRANCH))
    for rel, raw in files:
        print('  %-46s %6dB' % (rel, len(raw)))

    if DRY:
        print('\n[dry-run] 未实际推送。token 状态: %s'
              % ('已设置(长度%d)' % len(TOKEN) if TOKEN else '未设置'))
        return 0

    if not TOKEN:
        print('\n❌ 缺少 GH_TOKEN 环境变量，无法推送')
        return 2

    # 1. base commit
    d, s = api('GET', '/repos/%s/refs/heads/%s' % (REPO, BRANCH))
    if s != 200:
        print('❌ 取 ref 失败 HTTP=%s :: %s' % (s, str(d)[:200])); return 1
    base_commit = d['object']['sha']
    print('\n[1/6] base commit = %s' % base_commit[:12])

    d, s = api('GET', '/repos/%s/commits/%s' % (REPO, base_commit))
    if s != 200:
        print('❌ 取 commit 失败 HTTP=%s :: %s' % (s, str(d)[:200])); return 1
    base_tree = d['commit']['tree']['sha']
    print('[2/6] base tree   = %s' % base_tree[:12])

    # 3. blobs
    tree = []
    for rel, raw in files:
        d, s = api('POST', '/repos/%s/git/blobs' % REPO,
                   {'content': base64.b64encode(raw).decode(), 'encoding': 'base64'})
        if s not in (200, 201):
            print('❌ blob 失败 %s HTTP=%s :: %s' % (rel, s, str(d)[:200])); return 1
        tree.append({'path': rel, 'mode': '100644', 'type': 'blob', 'sha': d['sha']})
        print('[3/6] blob ok  %-46s %s' % (rel, d['sha'][:12]))

    d, s = api('POST', '/repos/%s/git/trees' % REPO, {'base_tree': base_tree, 'tree': tree})
    if s not in (200, 201):
        print('❌ tree 失败 HTTP=%s :: %s' % (s, str(d)[:200])); return 1
    new_tree = d['sha']
    print('[4/6] new tree    = %s' % new_tree[:12])

    msg = '记忆更新：新增 M011 持久化探针 / M012 沙盒重测，更正 INDEX 与 M009'
    d, s = api('POST', '/repos/%s/git/commits' % REPO,
               {'message': msg, 'tree': new_tree, 'parents': [base_commit]})
    if s not in (200, 201):
        print('❌ commit 失败 HTTP=%s :: %s' % (s, str(d)[:200])); return 1
    new_commit = d['sha']
    print('[5/6] new commit  = %s' % new_commit[:12])

    d, s = api('PATCH', '/repos/%s/git/refs/heads/%s' % (REPO, BRANCH), {'sha': new_commit})
    if s != 200:
        print('❌ 更新 ref 失败 HTTP=%s :: %s' % (s, str(d)[:200])); return 1
    print('[6/6] ✅ 已推送 → %s@%s = %s' % (REPO, BRANCH, new_commit[:12]))
    print('     https://github.com/%s/commit/%s' % (REPO, new_commit))
    return 0


sys.exit(main())
