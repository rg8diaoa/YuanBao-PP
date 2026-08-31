#!/usr/bin/env node
'use strict';
/**
 * ybpp · 元宝++ 命令行
 * 零依赖（core 为本仓库 workspace）。
 */
const fs = require('fs');
const path = require('path');
let C;
try { C = require('@ybpp/core'); }
catch { C = require(path.join(__dirname, '..', '..', 'core', 'src', 'index.js')); }

const ROOT = process.env.YBPP_ROOT || process.cwd();
const p = (...a) => path.join(ROOT, ...a);
const read = f => fs.existsSync(p(f)) ? fs.readFileSync(p(f), 'utf8') : null;
const write = (f, c) => { fs.mkdirSync(path.dirname(p(f)), { recursive: true }); fs.writeFileSync(p(f), c); };

const IDX = ['INDEX.md', 'INDEX-memory.md', 'INDEX-skills.md', 'INDEX-assets.md'];

function allRows() {
  return IDX.flatMap(f => read(f) ? C.parseIndex(read(f)) : []);
}
function out(x) { console.log(typeof x === 'string' ? x : JSON.stringify(x, null, 2)); }

const CMD = {};
CMD.help = () => out(`
ybpp · 元宝++ 命令行 v3.0.0

  ybpp find <query>        检索记忆（语义匹配）
  ybpp get <id|path>       取出一条记忆内容（id 即短地址）
  ybpp hit <id...>         标记命中（权重+1，访问归 D0）
  ybpp decay               结算衰减
  ybpp lint                校验大小红线（按通道）
  ybpp summary             生成会话摘要模板
  ybpp inject              生成注入包（供网页端粘贴）
  ybpp stats               统计
`);

CMD.find = (args) => {
  const q = args.join(' ');
  if (!q) return console.log('用法: ybpp find <query>');
  const rows = allRows();
  if (!rows.length) return console.log('未找到 INDEX，当前目录: ' + ROOT);
  const r = C.search(rows, q, { topK: 8 });
  if (!r.length) return console.log('无命中: ' + q);
  console.log(`查询「${q}」命中 ${r.length} 条:\n`);
  r.forEach((x, i) => console.log(`  ${i + 1}. ${x.id} [${x.type}] w=${x.weight} ${x.status}\n     ${x.path}`));
};

CMD.get = (args) => {
  const id = args[0];
  if (!id) return console.log('用法: ybpp get <id|path>');
  const row = allRows().find(r => r.id === id);
  const f = row ? row.path : id;
  const c = read(f);
  if (!c) return console.log('文件不存在: ' + f);
  console.log(c);
};

CMD.hit = (args) => {
  const ids = args.filter(Boolean);
  if (!ids.length) return console.log('用法: ybpp hit <id...>');
  const rows = C.hit(allRows(), ids);
  const md = read('INDEX-memory.md');
  if (md) write('INDEX-memory.md', replaceRows(md, rows));
  console.log('已加权: ' + ids.join(', '));
};

CMD.decay = () => {
  let n = 0;
  for (const f of IDX) {
    const md = read(f); if (!md) continue;
    const rows = C.decay(C.parseIndex(md));
    n += rows.filter(r => r.status === 'decay').length;
    write(f, replaceRows(md, rows));
  }
  console.log(`衰减结算完成，${n} 条标记为 decay`);
};

CMD.lint = () => {
  const files = [];
  (function walk(d) {
    for (const e of fs.readdirSync(p(d), { withFileTypes: true })) {
      const rel = path.join(d, e.name);
      if (e.isDirectory()) walk(rel);
      else if (e.name.endsWith('.md')) {
        const sz = fs.statSync(p(rel)).size;
        files.push({ path: rel, content: read(rel), limit: 2048, channel: 'web_fetch' });
      }
    }
  })('.');
  const iss = C.lint(files);
  if (!iss.length) return console.log('全部合规 (web_fetch 通道 2KB)');
  console.log(`${iss.length} 项超限（腾讯文档通道 26KB 内无碍）:`);
  iss.forEach(i => console.log(`  [${i.level}] ${i.path} — ${i.msg}`));
};

CMD.summary = () => {
  const d = new Date(), n = String(++CMD.summary._n || 1).padStart(3, '0');
  const id = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}-${n}`;
  const md = C.renderSummary({ session_id: id, task: '', outcome: 'success' });
  write(`memory/recent/${id}.md`, md);
  console.log(`已生成: memory/recent/${id}.md`);
};

CMD.inject = () => {
  const parts = ['# 元宝++ 注入包\n\n> 以下为当前记忆系统的完整上下文。按顺序读取并遵循。\n'];
  for (const f of ['SEED.md', 'INDEX.md', 'PACK.md']) {
    const c = read(f);
    if (c) { parts.push(`\n---\n\n<!-- FILE: ${f} -->\n\n${c}`); }
  }
  const rows = allRows();
  if (rows.length) {
    parts.push('\n---\n\n## 记忆条目\n\n| id | 类型 | keywords | 路径 | w | 状态 |\n|---|---|---|---|---|---|');
    rows.forEach(r => parts.push(`| ${r.id} | ${r.type} | ${r.keywords.join(',')} | \`${r.path}\` | ${r.weight} | ${r.status} |`));
  }
  const outFile = 'INJECT.md';
  write(outFile, parts.join('\n'));
  const sz = Buffer.byteLength(parts.join('\n'), 'utf8');
  console.log(`已生成 ${outFile} (${(sz / 1024).toFixed(1)}KB) — 粘给网页端即可`);
};

CMD.stats = () => {
  const rows = allRows();
  const byType = {};
  rows.forEach(r => byType[r.type] = (byType[r.type] || 0) + 1);
  out({ root: ROOT, entries: rows.length, byType,
    pinned: rows.filter(r => r.status === 'pinned').length,
    decay: rows.filter(r => r.status === 'decay').length });
};

// ── 用更新后的 rows 重写 INDEX 表格 ──────────────────
function replaceRows(md, rows) {
  const map = new Map(rows.map(r => [r.id, r]));
  return md.split('\n').map(line => {
    const t = line.trim();
    if (!t.startsWith('|')) return line;
    const cells = t.slice(1, -1).split('|').map(s => s.trim());
    if (cells.length < 7 || !map.has(cells[0])) return line;
    const r = map.get(cells[0]);
    return `| ${r.id} | ${r.type} | ${r.keywords.join(',')} | \`${r.path}\` | ${r.weight} | ${r.access} | ${r.status} |`;
  }).join('\n');
}

// ── 入口 ────────────────────────────────────────────
const [cmd, ...args] = process.argv.slice(2);
if (!cmd || !CMD[cmd]) { CMD.help(); process.exit(cmd ? 1 : 0); }
CMD[cmd](args);
