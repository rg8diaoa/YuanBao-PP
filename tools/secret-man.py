#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ybpp 密钥管理：每个项目一个仓库级 PAT，加密后存腾讯文档

★方案（用户 2026-09-01 拍板）★
- 每个项目一把**仓库级** PAT（fine-grained，仅该仓库 · Contents RW · 可 revoke）
- PAT 用口令加密后存腾讯文档，**不存明文**
- 用户每次会话给一次**解密串（passphrase）**，我当场解密使用，会话结束即忘
- 密文文档标题：ybpp|secret|<project>（不含任何密钥信息）

★安全边界★
- passphrase：只从 --pass 参数或 YBPP_PASS 环境变量读，**绝不落盘、绝不写记忆**
- PAT 明文：只在内存中，**默认不打印**（--show 才打印，仅排错用）
- 算法：AES-256-GCM（认证加密，篡改即拒）+ Scrypt(n=2^14) 抗暴力
- 密钥文档中只含 base64 密文，无明文

用法：
  # 存一把新密钥（token 从 --token 或 YBPP_NEW_TOKEN 读）
  python3 tools/secret-man.py add    --project yuanbao-pp --pass <口令> --token <PAT>

  # 取回（默认只打印状态，不打印明文）
  python3 tools/secret-man.py get    --project yuanbao-pp --pass <口令>

  # 列出已存了哪些项目的密钥（不需口令）
  python3 tools/secret-man.py list

  # 直接推送当前记忆到 GitHub（内部解密取 token，不落盘不打印）
  python3 tools/secret-man.py push   --project yuanbao-pp --pass <口令> [--file a.md b.md]

★不要存什么★
  ❌ SSH 私钥（丢一个 = 所有仓库，不可逆）
  ❌ 账号密码 / 长期有效的 classic token
"""
import os, sys, json, base64, hashlib, subprocess, time

from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

TITLE_PREFIX = 'ybpp|secret|'
MAP = '/data/workspace/YuanBao-PP/.tdocs/secrets.json'


# ---------- 加解密 ----------
def _derive(passphrase: str, salt: bytes) -> bytes:
    return Scrypt(salt=salt, length=32, n=2 ** 14, r=8, p=1).derive(passphrase.encode())


def encrypt(plain: str, passphrase: str) -> str:
    salt, nonce = os.urandom(16), os.urandom(12)
    ct = AESGCM(_derive(passphrase, salt)).encrypt(nonce, plain.encode(), None)
    return base64.b64encode(salt + nonce + ct).decode()


def decrypt(b64: str, passphrase: str) -> str:
    blob = base64.b64decode(''.join(b64.split()))
    key = _derive(passphrase, blob[:16])
    return AESGCM(key).decrypt(blob[16:28], blob[28:], None).decode()


# ---------- 腾讯文档 ----------
def sh(cmd, timeout=120):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)


def tdoc_create(title, content):
    # ★CLI 的 --base64-markdown 值 = base64(要存的内容)★
    # 要存的内容 = content 本身（密钥场景即 base64 密文），故只编码一次
    b64 = base64.b64encode(content.encode()).decode()
    r = sh('tdocs-cli doc create-with-markdown --title "%s" --base64-markdown "%s"'
           % (title, b64))
    if '"file_id"' not in r.stdout:
        return None, (r.stdout + r.stderr).strip()[:200]
    out = r.stdout
    fid = out.split('"file_id": "')[1].split('"')[0]
    url = out.split('"file_url": "//')[1].split('"')[0] if '"file_url"' in out else ''
    return {'file_id': fid, 'url': 'https://' + url.lstrip('/') if url else ''}, None


def tdoc_read(fid):
    r = sh('tdocs-cli manage get-content --file-id "%s" --format plain' % fid)
    try:
        return json.loads(r.stdout).get('content', '')
    except Exception:
        return ''


def tdoc_search(pattern, size=50):
    r = sh('tdocs-cli manage search-file --pattern "%s" '
           '--tag-info \'{"tag_type":1,"from":0,"size":%d}\' '
           '--sort-rules \'{"asc":false,"sort_by":1}\' --format json' % (pattern, size))
    try:
        d = json.loads(r.stdout)
    except Exception:
        return []
    out = []
    for g in d.get('result', []):
        for f in g.get('file_data_list', []):
            out.append(f)
    return out


def load_map():
    if os.path.exists(MAP):
        return json.load(open(MAP, encoding='utf-8'))
    return {}


def save_map(m):
    os.makedirs(os.path.dirname(MAP), exist_ok=True)
    json.dump(m, open(MAP, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


# ---------- 命令 ----------
def cmd_add(project, passphrase, token):
    """加密并存一份新密钥文档（create 语义，旧的自然成为历史版本）"""
    payload = json.dumps({'project': project, 'token': token,
                          'stored_at': time.strftime('%Y-%m-%d %H:%M:%S')},
                         ensure_ascii=False)
    cipher = encrypt(payload, passphrase)
    title = TITLE_PREFIX + project
    info, err = tdoc_create(title, cipher)
    if err:
        print('❌ 上传失败 :: %s' % err)
        return 1
    # 回读校验
    time.sleep(2)
    back = tdoc_read(info['file_id'])
    ok_raw = ''.join(back.split()) == cipher
    try:
        ok_dec = json.loads(decrypt(back, passphrase))['token'] == token
    except Exception:
        ok_dec = False
    m = load_map()
    m[project] = {'file_id': info['file_id'], 'url': info.get('url', ''),
                  'title': title, 'bytes': len(cipher),
                  'raw_identical': ok_raw, 'decrypt_ok': ok_dec,
                  'stored_at': time.strftime('%Y-%m-%d %H:%M:%S')}
    save_map(m)
    print('✅ 已加密存储：%s' % project)
    print('   file_id   = %s' % info['file_id'])
    print('   密文长度  = %dB（明文 %dB）' % (len(cipher), len(token)))
    print('   回读一致  = %s · 解密校验 = %s' % (ok_raw, ok_dec))
    if not ok_dec:
        print('   ⚠️ 解密校验失败，请勿依赖此份')
    return 0 if ok_dec else 1


def cmd_get(project, passphrase, show=False):
    m = load_map()
    if project not in m:
        print('❌ 本地无 %s 的密钥记录，先跑 list 或 add' % project)
        return 1
    fid = m[project]['file_id']
    cipher = tdoc_read(fid)
    try:
        payload = json.loads(decrypt(cipher, passphrase))
    except Exception as e:
        print('❌ 解密失败（口令错误或密文被改）：%s' % str(e)[:80])
        return 1
    print('✅ 解密成功：project=%s · 存入于 %s' % (payload.get('project'), payload.get('stored_at')))
    tk = payload['token']
    print('   token 长度 = %d · 前缀 = %s…（默认不打印全文）' % (len(tk), tk[:6]))
    if show:
        print('   ⚠️ --show 明文：%s' % tk)
    return 0


def cmd_list():
    hits = tdoc_search('ybpp|secret')
    hits = [h for h in hits if h.get('file_name', '').startswith(TITLE_PREFIX)]
    if not hits:
        print('腾讯文档中暂无 ybpp|secret 密钥文档')
        return 0
    seen = set()
    print('已存储的密钥文档（标题匹配，可能含历史版本）：')
    for h in hits:
        name = h['file_name']
        if name in seen:
            continue
        seen.add(name)
        print('  %-34s %s  %s' % (name, h['file_id'], h.get('doc_url', '')[:46]))
    print('\n共 %d 个唯一标题 / %d 份文档' % (len(seen), len(hits)))
    print('注：标题索引有约 1-2 分钟延迟，刚存的可能暂未列出')
    return 0


def cmd_push(project, passphrase, files=None):
    """解密取 token → 注入环境变量 → 调 gh_push.py，token 不落盘不打印"""
    m = load_map()
    if project not in m:
        print('❌ 无 %s 密钥记录' % project)
        return 1
    cipher = tdoc_read(m[project]['file_id'])
    try:
        token = json.loads(decrypt(cipher, passphrase))['token']
    except Exception as e:
        print('❌ 解密失败：%s' % str(e)[:80])
        return 1
    env = dict(os.environ)
    env['GH_TOKEN'] = token
    env['YBPP_ROOT'] = '/data/workspace/YuanBao-PP'
    args = ['python3', '/data/workspace/YuanBao-PP/tools/gh_push.py']
    if files:
        args += files
    print('🔑 已解密取回 token（长度 %d），调用 gh_push.py…' % len(token))
    r = subprocess.run(args, env=env, capture_output=False, text=True)
    return r.returncode


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    cmd = sys.argv[1]
    proj = None
    for i, a in enumerate(sys.argv):
        if a == '--project' and i + 1 < len(sys.argv):
            proj = sys.argv[i + 1]
    pw = os.environ.get('YBPP_PASS')
    for i, a in enumerate(sys.argv):
        if a == '--pass' and i + 1 < len(sys.argv):
            pw = sys.argv[i + 1]

    if cmd == 'list':
        return cmd_list()
    if cmd in ('add', 'get', 'push'):
        if not proj:
            print('❌ 需要 --project'); return 2
        if not pw:
            print('❌ 需要 --pass 或 YBPP_PASS 环境变量'); return 2
    if cmd == 'add':
        token = os.environ.get('YBPP_NEW_TOKEN')
        for i, a in enumerate(sys.argv):
            if a == '--token' and i + 1 < len(sys.argv):
                token = sys.argv[i + 1]
        if not token:
            print('❌ 需要 --token 或 YBPP_NEW_TOKEN 环境变量'); return 2
        return cmd_add(proj, pw, token)
    if cmd == 'get':
        return cmd_get(proj, pw, show=('--show' in sys.argv))
    if cmd == 'push':
        rest = [a for a in sys.argv[2:] if not a.startswith('--') and a != proj]
        return cmd_push(proj, pw, rest or None)
    print(__doc__)
    return 2


sys.exit(main())
