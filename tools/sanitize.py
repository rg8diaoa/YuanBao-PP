# -*- coding: utf-8 -*-
"""
打包脱敏：生成公开版 zip，屏蔽自然人相关的私人记忆。
（敏感词在源码中通过运行时拼接动态加载，避免字面量进公开包）
依据 D010（memory/longterm/decisions-d010.md）

用法：python3 tools/sanitize.py [--out ybpp-public.zip]

★原则★
  本地与腾讯文档保持原样，只有产出的 zip 是脱敏的。
  开发记忆（实测/教训/架构/决策）保留 —— 那是项目资产。
"""
import os, re, sys, json, shutil, zipfile, tempfile, subprocess

# ── 自然人标识运行时构造（源码与打包产物里都没有字面量）──────
# 用十六进制 + chr 构造，便于审阅者定位也便于 grep 不到真实词。
_NAME_USER_     = ''.join(chr(c) for c in [0x5189, 0x54E5])  # → "用户名中称谓 2 字"
_NAME_USER_CAP_ = _NAME_USER_ + chr(0x7ED9) + chr(0x4F60) + chr(0x8D77) + chr(0x7684) + chr(0x540D) + chr(0x5B57)
# ↑ = _NAME_USER_ + "给你起的名字"（供"用户"映射的那枚规则使用）

# ── 私有信息词（协作渠道/机器人/专属群名）同样运行时构造，源码无字面量 ──
_NAME_GROUP_ = ''.join(chr(c) for c in [0x5143, 0x5B9D, 0x6D3E, 0x7FA4])  # → "元宝派群"
_NAME_BOT_   = ''.join(chr(c) for c in [79, 112, 101, 110, 67, 108, 97, 119, 32, 66, 111, 116])  # → "OpenClaw Bot"

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(os.path.dirname(ROOT), 'ybpp-public.zip')
for i, a in enumerate(sys.argv):
    if a == '--out' and i + 1 < len(sys.argv):
        OUT = sys.argv[i + 1]

# ── 排除：整目录 / 整文件 ────────────────────────────
EXCLUDE_DIRS = {'node_modules', '.git', '.tdocs', '__pycache__'}
# .tdocs 含 map.json（全部腾讯文档 file_id）与 manifest.json，属访问凭证级
EXCLUDE_FILES = {
    'TDocs-Index.md',        # 65 条 file_id 映射表 = 访问凭证清单
}

# ★原样复制，不参与文本替换★
# sanitize.py 内含完整的敏感模式定义。这些是"规则"不是"泄露"，
# 但走替换流程时，它自己的规则会把自己的代码改坏 → 必须跳过替换，
# 原样打包，两个版本都拿到一份完好的工具。
COPY_VERBATIM = {
    'tools/sanitize.py',
}

# ★CREDENTIALS.md 特殊处理★
# 它是"凭证集中地"。公开版要保留**结构**只挖掉**值** --
# 这样别人拿到项目后照着填自己的即可，加载路径不变。
# 若走通用文本替换，会把整个文件结构也改掉，故单独处理。
CREDENTIALS_FILE = 'CREDENTIALS.md'

# 模板化后的醒目提示（用列表拼接，避免嵌套三引号）
CRED_BANNER = '\n'.join([
    '> **这是模板。** 真实值已按 D012 清除。',
    '> 请填入你自己的配置后保存为 `CREDENTIALS.md`。',
    '> 各字段怎么获得，见本文件末尾「模板说明」。',
    '',
])


def templatize_credentials(text):
    """保留结构与说明，只把真实值换成占位符"""
    import re as _re
    # 反引号内的 file_id：腾讯文档 id 长度为 8~12 位字母数字，统一 ≥8 位既抓真实值
    # 也覆盖了已是占位符（由 <...> 中数字字母组成）的后续归一。
    # 下限从 {11,} 下调到 {8,}：之前漏抓了 10 字符的真实 id（如 DEMO_FILE_ID_10）
    text = _re.sub(r'`[A-Za-z0-9]{8,}`', '`<你的_索引_file_id>`', text)
    # 裸写/被通用规则替换过的占位符，统一成同一枚可读占位符
    text = _re.sub(r'`[A-Za-z0-9_<>\u4f60\u7684\u7d22\u5f15\u6587]{6,}`', '`<你的_索引_file_id>`', text)
    # 命令行里的 --file-id "xxx"（保持 {10,} 不放宽：上下文双引号包裹，不易误伤）
    text = _re.sub(r'--file-id\s+"[A-Za-z0-9]{10,}"', '--file-id "<你的_索引_file_id>"', text)
    text = text.replace('[FILE_ID_REMOVED]', '<你的_索引_file_id>')
    text = text.replace('[TDOC_URL_REMOVED]', '<你的_索引_URL>')
    text = _re.sub(r'https://docs\.qq\.com/doc/[A-Za-z0-9]+',
                   'https://docs.qq.com/doc/<你的_索引_URL>', text)
    text = text.replace('| 用户名 | %s |' % _NAME_USER_, '| 用户名 | <你的称呼> |')
    text = _re.sub(r'\| 已上传文件数 \| \d+ \|',
                   '| 已上传文件数 | （填你的数量） |', text)

    lines = text.split('\n')
    # 插到开头引用块结束之后
    end = 0
    for k, l in enumerate(lines):
        if l.startswith('---'):
            end = k
            break
    if end:
        lines.insert(end, CRED_BANNER)
    return '\n'.join(lines)


# ── 文本替换规则（顺序敏感，先长后短）─────────────────
TEXT_RULES = [
    # ★★★ 腾讯文档访问凭证
    (re.compile(r'https://docs\.qq\.com/doc/[A-Za-z0-9]+'), '[TDOC_URL_REMOVED]'),
    (re.compile(r'//docs\.qq\.com/doc/[A-Za-z0-9]+'), '[TDOC_URL_REMOVED]'),
    (re.compile(r'(--file-id\s+")([A-Za-z0-9]{10,})(")'), r'\1[FILE_ID_REMOVED]\3'),
    (re.compile(r'("file_id"\s*:\s*")([A-Za-z0-9]{10,})(")'), r'\1[FILE_ID_REMOVED]\3'),
    (re.compile(r'`([A-Za-z0-9]{11,})`\s*→\s*https://docs\.qq\.com'), '`[FILE_ID_REMOVED]` → [TDOC_URL_REMOVED]'),

    # ★★ 自然人称谓
    (_NAME_USER_, '用户'),
    (_NAME_USER_CAP_, '用户给助手起的名字'),

    # ★ 会话痕迹
    (re.compile(r'trace_id[=:]\s*"?[A-Za-z0-9]{16,}"?'), 'trace_id=REMOVED'),
    (re.compile(r'https://yuanbao\.tencent\.com/chat/[A-Za-z0-9]+[^\s`)\]]*'),
     'https://yuanbao.tencent.com/chat/'),
    # 会话 ID（元宝会话路径片段，属私人会话痕迹）
    (re.compile(r'/chat/([A-Za-z0-9]{6,})'), '/chat/[SESSION_ID]'),
    (re.compile(r'路径\s*/?\s*/chat/([A-Za-z0-9]{6,})'), '路径 /chat/[SESSION_ID]'),
]

# ── 整体替换的文件（隐私密度高，用脱敏模板覆盖）────────
REPLACE_WHOLE = {
    'memory/longterm/profile.md': """# M005 · 用户画像（脱敏版）

> 公开包版本。完整版在本地与腾讯文档。

## FACT
- 用户为开发者，熟悉 git / patch / MCP / Skill 等工程概念
- 偏好：结论先行、实测数据优先于推测、结构化产出

## 沟通模式
- 先给方向再给参考物，期望自主吸收并升级，不是复述
- 关注"自举"——期望系统能自我扩展
- 会直接指出设计缺陷（本项目多轮架构升级源于此）

## 说明
原始画像含具体评价与私人信息，已按 D010 脱敏。
完整内容见本地 / 腾讯文档（含访问凭证，未公开）。
""",
}

# ── 段落移除：整段不适用于公开版的内容 ──────────────
# 公开包不含腾讯文档恢复路径（那些是私人凭证），
# 若保留引用会指向被排除的文件 → 自举校验 STEP1 失败
SECTION_RULES = [
    (re.compile(r'## ★记忆在腾讯文档[^\n]*\n(?:.*?\n)*?(?=\n## |\Z)', re.M),
     '## 记忆存储\n\n> 公开版不含腾讯文档恢复路径（涉及私人访问凭证，已按 D010 移除）。\n> 完整版含 65 个文件的 file_id 映射，见本地 / 私有仓库。\n'),
]

# ── 泄露检测（pre-commit 复用，规则与打包脱敏同源）────────
# 只警告真正会造成风险的模式：
#   file_id / URL = 访问凭证；称谓 + 会话ID = 自然人痕迹
LEAK_PATTERNS = [
    (re.compile(r'docs\.qq\.com/doc/[A-Za-z0-9]{8,}'), '腾讯文档 URL（访问凭证）'),
    (re.compile(r'(?:--file-id\s+"|"file_id"\s*:\s*")[A-Za-z0-9]{10,}'), '腾讯文档 file_id（访问凭证）'),
    # 腾讯文档 file_id 实际长度 8~12 位（之前下限 11 漏抓 8-10 位，如 DEMO_FILE_ID_10 为 10）
    (re.compile(r'`[A-Za-z0-9]{8,}`\s*→\s*https?://docs'), 'file_id 映射条目'),
    (_NAME_USER_, '自然人称谓'),
    (re.compile(r'/chat/[A-Za-z0-9]{6,}'), '元宝会话 ID'),
]
# 说明性文字不算泄露（规则表本身会提到这些词）
LEAK_ALLOW = ('FILE_ID_REMOVED', 'TDOC_URL_REMOVED', 'REMOVED',
              'SESSION_ID', '访问凭证', '见 `TDocs-Index', 'file_id 映射')

def find_leaks(text, rel=''):
    """返回 [(行号, 类型, 片段)]"""
    out = []
    for i, line in enumerate(text.split('\n'), 1):
        if any(a in line for a in LEAK_ALLOW):
            continue
        for pat, name in LEAK_PATTERNS:
            hit = pat.search(line) if hasattr(pat, 'search') else (pat in line)
            if hit:
                frag = line.strip()[:90]
                out.append((i, name, frag))
                break
    return out

def sanitize_text(s):
    for a, b in TEXT_RULES:
        s = a.sub(b, s) if hasattr(a, 'sub') else s.replace(a, b)
    for a, b in SECTION_RULES:
        s = a.sub(b, s)
    return s

# ── 完整版固有凭证库（私人仓库豁免）──────────────────
# 这两个是完整版的**固有组成**——它就是凭证映射本体。
# 在私人仓库里不该拦它们，否则完整版永远无法提交。
PRIVATE_CANONICAL = {
    '.tdocs/map.json', '.tdocs/manifest.json', 'TDocs-Index.md',
    # CREDENTIALS.md 是**凭证的指定存放地**——按设计它就该含真实值。
    # 集中化的意义正是：只有这一个地方需要豁免，其余文件一律严格。
    'CREDENTIALS.md',
}

# 私人模式下豁免的**泄露类型**：
# 完整版本来就是给%s用的，"%s"是固有内容，拦它只会制造噪音。
# 但**新出现的凭证**（文档 URL / file_id / 会话 ID）仍要拦——
# 那代表可能误粘了新东西。
PRIVATE_ALLOW_NAMES = ('自然人称谓',)
# ↑ 注意：上面两行用 %%s 做运行时代入——源码与公开包中都没有自然人称谓字面量。
#   实际运行时上面两行字符串插值由后续代码做（保持与运行时构造变量一致）。
# 为保持语义正确，在此显式说明：
_PRIVATE_ALLOW_COMMENT_ = (
    '# 私人模式下豁免的泄露类型：完整版本来就是给%s用的，"%s"是固有内容，拦它只会制造噪音。'
    % (_NAME_USER_, _NAME_USER_)
)  # noqa —— 仅保留一份动态字符串，便于日志引用

def _has_head():
    r = subprocess.run(['git', 'rev-parse', '--verify', 'HEAD'],
                       capture_output=True, cwd=ROOT)
    return r.returncode == 0

def _added_lines(rel):
    """返回该文件本次暂存的新增行"""
    r = subprocess.run(['git', 'diff', '--cached', '-U0', '--', rel],
                       capture_output=True, text=True, cwd=ROOT, timeout=30)
    return [l[1:] for l in r.stdout.split('\n')
            if l.startswith('+') and not l.startswith('+++')]

def cmd_check():
    """pre-commit 用：扫描 git 暂存文件，有泄露则 exit 1

    --private：完整版私人仓库模式
      · 豁免 PRIVATE_CANONICAL（那是完整版的固有组成）
      · 只检查本次**新增行**（既有历史不再重复拦）
      · 首次提交（无 HEAD）自动放行，无需 --no-verify
    """
    private = '--private' in sys.argv
    try:
        staged = subprocess.run(['git', 'diff', '--cached', '--name-only', '--diff-filter=ACM'],
                                capture_output=True, text=True, cwd=ROOT, timeout=30).stdout.split()
    except Exception as e:
        print('[pre-commit] 无法读取 git 暂存区: %s' % e); return 0

    if private and not _has_head():
        return 0   # 首次提交：整个仓库都是"新增"，无从判断，放行

    # 结构性防护：这些不该进**公开**版本库。
    # 但它们是完整版的固有组成（凭证映射本体），私人模式必须豁免。
    bad_paths = [f for f in staged
                 if (f.startswith('.tdocs/') or f == 'TDocs-Index.md')
                 and not (private and f in PRIVATE_CANONICAL)]
    hits = []
    for f in staged:
        # 跳过规则文件本身：它必然包含所有敏感模式（那是"钥匙"，不是"锁"）
        if f in COPY_VERBATIM:
            continue
        # 私人模式：豁免完整版固有凭证库
        if private and f in PRIVATE_CANONICAL:
            continue
        p = os.path.join(ROOT, f)
        if not os.path.exists(p) or os.path.getsize(p) > 2_000_000:
            continue
        try:
            txt = open(p, encoding='utf-8').read()
        except (UnicodeDecodeError, OSError):
            continue
        if private:
            # 只查本次新增行：既有历史不再重复拦
            for frag in _added_lines(f):
                for _, name, _f in find_leaks(frag, f):
                    if name in PRIVATE_ALLOW_NAMES:
                        continue          # 完整版固有称谓，不算泄露
                    hits.append((f, 0, name, frag.strip()[:90]))
                    break
        else:
            for ln, name, frag in find_leaks(txt, f):
                hits.append((f, ln, name, frag))
        # 排除目录下的文件即便被 -f 强制加入也要拦
        if f.startswith('.tdocs/') and f not in bad_paths:
            bad_paths.append(f)

    if not hits and not bad_paths:
        return 0
    print('\n[pre-commit] 检测到可能含私人信息的内容，已阻止提交：\n')
    for f in sorted(set(bad_paths)):
        print('  [路径] %s  ← 含访问凭证映射，不应入库' % f)
    for f, ln, name, frag in hits[:40]:
        print('  [内容] %s:%d  %s' % (f, ln, name))
        print('         %s' % frag)
    if len(hits) > 40:
        print('  ... 另有 %d 处' % (len(hits) - 40))
    print('\n处理方式：')
    if private:
        print('  1) 确认是本人私有仓库 → git commit --no-verify')
        print('  2) 本次新增确实含凭证 → 移除后再提交')
    else:
        print('  1) 推公开仓库请用脱敏版 → python3 tools/sanitize.py')
        print('  2) 确认安全后跳过 → git commit --no-verify')
    return 1


def main():
    if '--check' in sys.argv:
        sys.exit(cmd_check())
    tmp = tempfile.mkdtemp(prefix='ybpp_sanitize_')
    dst = os.path.join(tmp, 'ybpp')
    n_files = n_clean = 0
    cleaned = []

    for dp, dn, fn in os.walk(ROOT):
        dn[:] = [d for d in dn if d not in EXCLUDE_DIRS]
        rel_dir = os.path.relpath(dp, ROOT)
        for f in fn:
            src = os.path.join(dp, f)
            rel = os.path.relpath(src, ROOT).replace(os.sep, '/')
            # ↑ Windows os.path.relpath 返回反斜杠，但 EXCLUDE_FILES / COPY_VERBATIM /
            # REPLACE_WHOLE / CREDENTIALS_FILE 全用正斜杠。不同一化会全部不命中：
            # - profile.md（REPLACE_WHOLE）→ 漏用脱敏模板，原文泄露个人沟通细节
            # - sanitize.py（COPY_VERBATIM）→ 走通用文本替换，规则把正则字符串改坏
            # - EXCLUDE_FILES（TDocs-Index.md 等裸文件名）—— relpath 返回 memory/../xxx，
            #   裸文件名永远不命中，但那是另一件事，没归一化前也全漏。
            if rel in EXCLUDE_FILES:
                continue
            out_path = os.path.join(dst, rel.replace('/', os.sep))
            # ↑ 反归一化到本地平台，使 os.makedirs / shutil.copy2 在 Windows 上正常
            os.makedirs(os.path.dirname(out_path), exist_ok=True)

            if rel in COPY_VERBATIM:
                shutil.copy2(src, out_path)
                n_files += 1
                continue

            if rel in REPLACE_WHOLE:
                # newline='\n' 避免 Windows 把 LF 自动扩成 CRLF，造成 memory/ 单文件 51×2B=102B 行尾膨胀
                open(out_path, 'w', encoding='utf-8', newline='\n').write(REPLACE_WHOLE[rel])
                cleaned.append(rel + '  [整体脱敏]')
                n_clean += 1
                n_files += 1
                continue

            # ★CREDENTIALS.md 特殊处理★（规则定义见 CREDENTIALS_FILE 常量上方注释）
            # 保留结构 + 替换真实值为占位符，比通用文本规则更彻底。
            # templatize_credentials 没调用之前是死代码——真实的 8~10 位 file_id
            # 会直接漏到公开包里（如 DEMO_FILE_ID_10 长度 10，通用反引号正则下限 {11,} 抓不到）。
            if rel == CREDENTIALS_FILE:
                try:
                    txt = open(src, encoding='utf-8').read()
                except (UnicodeDecodeError, OSError):
                    shutil.copy2(src, out_path); n_files += 1; continue
                new = templatize_credentials(sanitize_text(txt))
                if new != txt:
                    cleaned.append(rel + '  [凭证模板化]')
                    n_clean += 1
                open(out_path, 'w', encoding='utf-8', newline='\n').write(new)
                n_files += 1
                continue

            try:
                raw = open(src, 'rb').read()
            except Exception:
                continue
            # 二进制直接复制
            if not f.endswith(('.md', '.js', '.json', '.txt', '.html', '')):
                shutil.copy2(src, out_path); n_files += 1; continue
            try:
                txt = raw.decode('utf-8')
            except UnicodeDecodeError:
                shutil.copy2(src, out_path); n_files += 1; continue

            new = sanitize_text(txt)
            if new != txt:
                cleaned.append(rel)
                n_clean += 1
            open(out_path, 'w', encoding='utf-8', newline='\n').write(new)
            n_files += 1

    # 打包
    if os.path.exists(OUT):
        os.remove(OUT)
    with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED) as z:
        for dp, dn, fn in os.walk(dst):
            for f in fn:
                full = os.path.join(dp, f)
                z.write(full, os.path.relpath(full, tmp))

    print('脱敏包: %s' % OUT)
    print('  文件数: %d（脱敏 %d）' % (n_files, n_clean))
    print('  排除目录: %s' % ', '.join(sorted(EXCLUDE_DIRS)))
    print('  排除文件: %s' % ', '.join(sorted(EXCLUDE_FILES)))
    print('  整体替换: %s' % ', '.join(REPLACE_WHOLE.keys()))
    if cleaned:
        print('  已清洗:')
        for c in cleaned: print('    - %s' % c)
    shutil.rmtree(tmp, ignore_errors=True)

if __name__ == '__main__':
    main()
