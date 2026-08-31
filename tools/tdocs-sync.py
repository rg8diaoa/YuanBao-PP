# -*- coding: utf-8 -*-
"""
记忆全量同步到腾讯文档（Base64 保真方案）

★为什么必须 Base64★
腾讯文档会把 markdown 转富文本，读回时语法标记全丢：
  表格 `|` 丢失 · 标题 `#` 丢失 · 行内代码反引号丢失
  JSON 的英文引号被转中文引号 · 无标记纯文本换行被合并
  → INDEX（表格）直接报废，parseIndex 无法解析

Base64 只有 [A-Za-z0-9+/=]，不含任何会被转换的字符，
且整篇编码为单行，绕开换行被吃掉的问题。
实测：1354B -> 1808 字符，解码后 100% 一致（| 52/52, ` 24/24）

代价：体积 +33%
用法：ping / list / batch <start> <end> / verify
"""
import os, sys, json, base64, hashlib, subprocess, time

ROOT = os.environ.get('YBPP_ROOT') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAP = os.path.join(ROOT, '.tdocs', 'map.json')

def files():
    out = []
    for dp, dn, fn in os.walk(ROOT):
        dn[:] = [d for d in dn if d not in ('packages','node_modules','.git','.tdocs')]
        for f in fn:
            if f.endswith('.md'):
                out.append(os.path.relpath(os.path.join(dp,f), ROOT))
    return sorted(out)

def sh(cmd, timeout=120):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)

def upload(rel):
    """上传：原文 -> base64 -> 文档。返回 file_id"""
    full = os.path.join(ROOT, rel)
    raw = open(full, 'rb').read()
    b64 = base64.b64encode(raw).decode('ascii')
    tmp = os.path.join('/tmp', 'ypp_up.b64')
    open(tmp, 'w', encoding='utf-8').write(b64)
    title = 'ypp:' + rel
    r = sh('tdocs-cli doc create-with-markdown --title "%s" --base64-markdown "$(base64 -w0 %s)"'
           % (title, tmp))
    if '"file_id"' not in r.stdout:
        return None, (r.stdout + r.stderr).strip()[:200]
    fid = r.stdout.split('"file_id": "')[1].split('"')[0]
    url = ''
    if '"file_url"' in r.stdout:
        url = r.stdout.split('"file_url": "')[1].split('"')[0]
    return {'file_id': fid, 'url': url, 'title': title, 'src_md5': hashlib.md5(raw).hexdigest(),
            'src_bytes': len(raw), 'b64_len': len(b64)}, None

def readback(fid):
    r = sh('tdocs-cli manage get-content --file-id "%s" --format plain' % fid)
    try:
        return json.loads(r.stdout).get('content', '')
    except Exception:
        return r.stdout

def verify(rel, fid):
    """校验：解码后 md5 必须与原文件一致（最硬判据）"""
    raw = open(os.path.join(ROOT, rel), 'rb').read()
    want = hashlib.md5(raw).hexdigest()
    c = readback(fid).strip()
    try:
        got = base64.b64decode(c)
    except Exception as e:
        return {'ok': False, 'err': 'decode fail: %s' % str(e)[:80],
                'src': len(raw), 'back': len(c)}
    h = hashlib.md5(got).hexdigest()
    return {'ok': h == want, 'src_bytes': len(raw), 'back_bytes': len(got),
            'src_md5': want, 'back_md5': h, 'b64_len': len(c)}

if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv) > 1 else 'ping'
    if mode == 'ping':
        r = sh('tdocs-cli doc create-with-markdown --title "ypp:__ping__" '
               '--base64-markdown "$(printf ok | base64 -w0)"')
        fid = r.stdout.split('"file_id": "')[1].split('"')[0] if '"file_id"' in r.stdout else None
        print(json.dumps({'ok': bool(fid), 'file_id': fid,
                          'err': (r.stdout + r.stderr).strip()[:200]}, ensure_ascii=False))
        sys.exit(0 if fid else 1)
    elif mode == 'list':
        fs = files(); print(json.dumps(fs, ensure_ascii=False))
        print('# total %d' % len(fs), file=sys.stderr)
    elif mode == 'batch':
        a, b = int(sys.argv[2]), int(sys.argv[3])
        fs = files()[a:b]
        m = json.load(open(MAP, encoding='utf-8')) if os.path.exists(MAP) else {}
        ok = bad = 0
        for rel in fs:
            info, err = upload(rel)
            if err:
                print('FAIL-UP %s :: %s' % (rel, err)); bad += 1; continue
            v = verify(rel, info['file_id'])
            info.update(v); m[rel] = info
            if v['ok']: ok += 1; print('OK  %-46s %6dB  md5一致' % (rel, v['src_bytes']))
            else: bad += 1; print('FAIL-VF %-43s %s' % (rel, v.get('err', 'md5不一致')))
            sys.stdout.flush()
        json.dump(m, open(MAP,'w',encoding='utf-8'), ensure_ascii=False, indent=1)
        print('# 本批 OK=%d FAIL=%d' % (ok, bad), file=sys.stderr)
    elif mode == 'verify':
        m = json.load(open(MAP, encoding='utf-8'))
        ok = bad = 0; bads = []
        for rel, info in m.items():
            if not os.path.exists(os.path.join(ROOT, rel)): continue
            v = verify(rel, info['file_id'])
            if v['ok']: ok += 1
            else: bad += 1; bads.append(rel)
        print(json.dumps({'ok': ok, 'fail': bad, 'failed_files': bads,
                          'total': ok + bad}, ensure_ascii=False, indent=1))
