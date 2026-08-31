# -*- coding: utf-8 -*-
"""
打包脱敏：生成公开版 zip，屏蔽与用户相关的私人记忆。
依据 D010（memory/longterm/decisions-d010.md）

用法：python3 tools/sanitize.py [--out ybpp-public.zip]

★原则★
  本地与腾讯文档保持原样，只有产出的 zip 是脱敏的。
  开发记忆（实测/教训/架构/决策）保留 —— 那是项目资产。
"""
import os, re, sys, json, shutil, zipfile, tempfile, subprocess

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
    text = text.replace('| 用户名 | 用户 |', '| 用户名 | <你的称呼> |')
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
    ('用户', '用户'),
    ('用户给你起的名字', '用户给助手起的名字'),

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
    (re.compile(r'## 记忆存储

> 公开版不含腾讯文档恢复路径（涉及私人访问凭证，已按 D010 移除）。
> 完整版含 65 个文件的 file_id 映射，见本地 / 私有仓库。
