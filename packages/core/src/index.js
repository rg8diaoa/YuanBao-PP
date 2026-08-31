'use strict';
/**
 * @ybpp/core · 记忆引擎
 * 零依赖。所有函数在 CLI 与浏览器扩展中复用。
 */

// ── 解析 INDEX 表格 ─────────────────────────────────
// ★按表头名定位列，不依赖固定位置★
// 曾经按 cells[0..6] 硬取，结果 INDEX 新增一列（层级 L）就整体错位一格，
// 导致 path 变成 keywords、检索全失效（自举测试 3 项失败）。
// 表头驱动的代价是几行代码，换来的是"改表结构不再牵动解析逻辑"。
const ID_RE = /^[A-Z]\d{3}$/;          // M/S/P/R/V/X/D... 任意大写字母前缀

// 列名别名 → 标准字段（中英混用是历史遗留，归一后解析逻辑只认标准名）
const COL_ALIAS = {
  // ★一级路由 INDEX.md 用「短址」，二级索引用「id」★
  // 曾因只认 id，一级索引走 fallback 把 path 解析成空 → CLI get 报 EISDIR
  id: 'id', 短址: 'id', 索引: 'id', 编号: 'id',
  L: 'layer', 层级: 'layer',
  type: 'type', 类型: 'type',
  keywords: 'keywords', 关键词: 'keywords',
  path: 'path', 路径: 'path',
  w: 'weight', weight: 'weight', 权重: 'weight',
  访问: 'access', access: 'access',
  状态: 'status', status: 'status',
};

function parseIndex(md) {
  const rows = [];
  let col = null;                      // 表头 → 列下标映射
  for (const line of md.split('\n')) {
    const t = line.trim();
    if (!t.startsWith('|')) continue;
    const cells = t.slice(1, -1).split('|').map(s => s.trim());

    // 表头行：记录"标准字段 → 下标"
    // 列名可能中英混用（历史原因），这里做别名归一。
    if (cells[0] === 'id') {
      const next = {};
      cells.forEach((name, i) => {
        const std = COL_ALIAS[name];
        if (std && next[std] == null) next[std] = i;
      });
      if (next.path != null) col = next;   // 没有 path 列就不是索引表
      continue;
    }
    if (/^-+$/.test(cells[0])) continue;                 // 分隔行
    const id = col ? (cells[col.id] || '') : cells[0];
    if (!ID_RE.test(id)) continue;                       // 非条目行

    // 无表头回退：按列数猜布局。
    // 7 列 = 完整索引表；3 列 = 路由/速取表（id, keywords, path）。
    // 其他列数跳过 —— 猜错会静默产生错位的空 path，比报错更危险。
    if (!col && cells.length !== 7 && cells.length !== 3) continue;

    // 无表头时回退到固定列序（旧格式兼容）。
    // ★不能静默跳过★——那样数据会悄悄丢失（曾因此得到 0 条却无报错）。
    const FB7 = { id:0, type:1, keywords:2, path:3, weight:4, access:5, status:6 };
    const FB3 = { id:0, keywords:1, path:2 };
    const FALLBACK = cells.length === 3 ? FB3 : FB7;
    const at = k => {
      const i = col ? col[k] : FALLBACK[k];
      return (i == null ? '' : (cells[i] || ''));
    };
    rows.push({
      id,
      layer: at('layer') || 'L2',
      type: at('type') || '',
      keywords: at('keywords').split(',').map(s => s.trim()).filter(Boolean),
      path: at('path').replace(/`/g, ''),
      weight: parseInt(at('weight'), 10) || 0,
      access: at('access') || '',
      status: at('status') || 'active',
    });
  }
  return rows;
}

// ── 语义检索：原子词 + 中文 n-gram 双向匹配 ───────────
function grams(q, n = 3) {
  const g = new Set();
  for (let k = 2; k <= n; k++)
    for (let i = 0; i + k <= q.length; i++) g.add(q.slice(i, i + k));
  return g;
}

// 同义扩展：弥补 keywords 未覆盖的说法（原子化的补充，不是替代）
const SYN = {
  '错': ['教训', '纠正', '反馈', '错误', 'feedback'],
  '教训': ['错', '纠正', '反馈'],
  '反馈': ['纠正', '错', '教训'],
  '环境': ['沙盒', '网络', '403', 'github'],
  '定时': ['cron', '队列', '自动化'],
  '自动化': ['cron', '队列', '定时'],
  '记忆': ['索引', 'INDEX', '检索'],
  '名字': ['称呼', '画像', '用户', '元公子'],
  '称呼': ['名字', '用户', '元公子'],
  '叫': ['称呼', '名字', '用户', '元公子'],
  '谁': ['用户', '画像', '称呼'],
  '怎样': [], '如何': [], '什么': [], '为什么': [],
};
function expand(query) {
  const extra = [];
  for (const [k, vs] of Object.entries(SYN))
    if (query.includes(k)) extra.push(...vs);
  return [...new Set(extra)];
}

function search(rows, query, opts = {}) {
  const { topK = 5, pinnedBoost = 100 } = opts;
  const g = grams(query);
  const syn = expand(query);          // 同义扩展弥补原子词覆盖不到的说法
  const scored = [];
  for (const r of rows) {
    if (r.status === 'archived') continue;
    let score = 0;
    for (const k of r.keywords) {
      if (query.includes(k)) score += 3;            // 关键词直接出现
      else if (k.length >= 2 && g.has(k)) score += 3;
      else if ([...g].some(x => x.includes(k) || k.includes(x))) score += 1;
      for (const s of syn)
        if (k.includes(s) || s.includes(k)) { score += 2; break; }
    }
    if (score > 0) {
      if (r.status === 'pinned') score += pinnedBoost;
      score += r.weight;
      scored.push({ ...r, score });
    }
  }
  return scored.sort((a, b) => b.score - a.score).slice(0, topK);
}

// ── 衰减结算 ────────────────────────────────────────
function decay(rows, opts = {}) {
  const { decayDays = 30, decayWeight = 4 } = opts;
  return rows.map(r => {
    if (r.status === 'pinned' || r.status === 'archived') return r;
    const days = parseInt(String(r.access).replace('D', ''), 10) || 0;
    if (days > decayDays && r.weight < decayWeight)
      return { ...r, status: 'decay' };
    return r;
  });
}

// ── 命中加权 ────────────────────────────────────────
function hit(rows, ids) {
  const set = new Set(ids);
  return rows.map(r => set.has(r.id)
    ? { ...r, access: 'D0', weight: Math.min(r.weight + 1, 10) }
    : r);
}

// ── 会话摘要 → Markdown ─────────────────────────────
function renderSummary(s) {
  const L = [];
  L.push(`# ${s.session_id} · 会话记忆增量`, '');
  L.push(`- session_id：${s.session_id}`);
  L.push(`- parent：${s.parent || '（无）'}`);
  L.push(`- 类型：${(s.type || []).join(' + ') || 'topic'}`);
  L.push(`- 任务：${s.task || ''}`);
  L.push(`- 结果：${s.outcome || ''}`, '');
  L.push('## 做了什么'); (s.did || []).forEach(x => L.push(`- ${x}`));
  if (!s.did?.length) L.push('- ');
  L.push('');
  L.push('## 学到的');
  (s.learnings || []).forEach(l =>
    L.push(`- [${l.tag || 'FACT'}] ${l.text}`));
  if (!s.learnings?.length) L.push('- [FACT] ');
  L.push('');
  if (s.feedback?.length) {
    L.push('## 用户反馈');
    s.feedback.forEach(f => L.push(`- 我做了：${f.did} → 正确做法：${f.should}`));
    L.push('');
  }
  L.push('## 未解决问题');
  (s.open_questions || []).forEach(q => L.push(`- ${q}`));
  if (!s.open_questions?.length) L.push('- ');
  L.push('');
  L.push('## memory_delta');
  L.push('add: []', 'modify: []', 'deprecate: []', '');
  L.push('## INDEX 更新');
  L.push('- 新增：', '- 命中加权：', '');
  return L.join('\n');
}

// ── 校验（自检，防自己违反自己的约束）────────────────
function lint(files) {
  const issues = [];
  for (const f of files) {
    const size = Buffer.byteLength(f.content, 'utf8');
    if (size > f.limit)
      issues.push({ path: f.path, level: 'warn',
        msg: `超 ${f.limit}B（实际 ${size}B）· 通道 ${f.channel}` });
    if (f.content.split('\n').length > 60)
      issues.push({ path: f.path, level: 'warn', msg: '超过 60 行' });
  }
  return issues;
}

module.exports = { parseIndex, search, decay, hit, renderSummary, lint, grams };
