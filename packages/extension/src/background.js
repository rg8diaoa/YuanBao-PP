/**
 * 元宝++ 后台服务（MV3 service worker）
 * 双模式：inject（记忆注入） + probe（结构探测）
 * 模式存于 chrome.storage.local.mode，默认 probe（先摸底再注入）
 */
const MKEY = 'ybpp_memory';
const PKEY = 'ybpp_probe';
const MODE = 'ybpp_mode';
const ACCT = 'ybpp_account';      // 当前账号 uidHash
const ANON = 'anon';              // 未登录/未识别时的命名空间

/**
 * 多账号记忆隔离：
 * 每个账号的记忆存在独立 key → ybpp_memory::<uidHash>
 * 账号 A 导入的记忆，账号 B 看不到，也不共享。
 */
const mkey = uid => `ybpp_memory::${uid || ANON}`;
const pkey = uid => `ybpp_probe::${uid || ANON}`;

async function currentUid() {
  const r = await chrome.storage.local.get(ACCT);
  return r[ACCT] || ANON;
}

/**
 * 点击扩展图标 → 切换右侧常驻栏
 * 若侧边栏未注入（页面刚打开/content script 未跑），先注入再切换
 */
chrome.action.onClicked.addListener((tab) => {
  if (!/yuanbao\.tencent\.com/.test(tab.url || '')) {
    console.log('[元宝++] 当前不是元宝页面，侧边栏仅在 yuanbao.tencent.com 生效');
    return;
  }
  const toggle = () => {
    chrome.tabs.sendMessage(tab.id, { type: 'TOGGLE_SIDEBAR' }, (r) => {
      void chrome.runtime.lastError;   // 忽略"无接收方"
      if (!r) {
        // 未挂载 → 注入后切换
        chrome.scripting.executeScript({
          target: { tabId: tab.id },
          files: ['src/sidebar.js'],
        }, () => {
          void chrome.runtime.lastError;
          setTimeout(() => {
            chrome.tabs.sendMessage(tab.id, { type: 'TOGGLE_SIDEBAR' }, () => {
              void chrome.runtime.lastError;
            });
          }, 400);
        });
      }
    });
  };
  toggle();
});

chrome.runtime.onInstalled.addListener(() => {
  chrome.storage.local.get([MODE, ACCT], r => {
    const init = {};
    if (!r[MODE]) init[MODE] = 'probe';   // ★默认探针模式：先摸底
    if (!r[ACCT]) init[ACCT] = ANON;
    const mk = mkey(r[ACCT] || ANON), pk = pkey(r[ACCT] || ANON);
    if (!r[mk]) init[mk] = { entries: [], index: '', updatedAt: null };
    if (!r[pk]) init[pk] = null;
    chrome.storage.local.set(init);
  });
});

chrome.runtime.onMessage.addListener((msg, _s, send) => {
  (async () => {
    const st = await chrome.storage.local.get([MODE, ACCT]);
    const uid = st[ACCT] || ANON;
    const MK = mkey(uid), PK = pkey(uid);
    const got = await chrome.storage.local.get([MK, PK]);
    const mem = got[MK] || { entries: [] };

    switch (msg.type) {
      /* ── 账号 ──────────────────────────────── */
      case 'SET_ACCOUNT':
        // 由探针识别出的 uidHash 设置；切换后立即切到该账号的记忆空间
        await chrome.storage.local.set({ [ACCT]: msg.uidHash || ANON });
        {
          const nk = mkey(msg.uidHash || ANON);
          const g = await chrome.storage.local.get(nk);
          if (!g[nk]) await chrome.storage.local.set({ [nk]: { entries: [], index: '', updatedAt: null } });
        }
        send({ ok: true, account: msg.uidHash || ANON }); break;
      case 'LIST_ACCOUNTS': {
        const all = await chrome.storage.local.get(null);
        const accs = Object.keys(all).filter(k => k.startsWith('ybpp_memory::'))
          .map(k => ({ uid: k.slice('ybpp_memory::'.length),
                       count: (all[k] && all[k].entries || []).length,
                       updatedAt: all[k] && all[k].updatedAt || null }));
        send({ ok: true, accounts: accs, current: uid }); break;
      }

      /* ── 记忆（按当前账号）───────────────────── */
      case 'IMPORT_INDEX':
        mem.index = msg.text; mem.updatedAt = Date.now();
        mem.entries = parseIndex(msg.text);
        await chrome.storage.local.set({ [MK]: mem });
        send({ ok: true, count: mem.entries.length, account: uid }); break;
      case 'SEARCH':
        send({ ok: true, hits: search(mem.entries, msg.query), account: uid }); break;
      case 'GET_STATE':
        send({ ok: true, state: { count: mem.entries.length,
          updatedAt: mem.updatedAt, mode: st[MODE] || 'probe',
          account: uid, isAnon: uid === ANON } }); break;
      case 'SET_MODE':
        await chrome.storage.local.set({ [MODE]: msg.mode });
        send({ ok: true, mode: msg.mode }); break;
      case 'CLEAR':
        await chrome.storage.local.set({ [MK]: { entries: [], index: '', updatedAt: null } });
        send({ ok: true, account: uid }); break;

      /* ── 探针（按当前账号）───────────────────── */
      case 'PROBE_RESULT': {
        await chrome.storage.local.set({ [PK]: msg.data });
        // 探针识别到身份 → 自动切到该账号（多账号隔离的关键一步）
        const id = msg.data && msg.data.auth && msg.data.auth.identity;
        if (id && id.uidHash && id.uidHash !== uid) {
          await chrome.storage.local.set({ [ACCT]: id.uidHash });
          const nk = mkey(id.uidHash);
          const g = await chrome.storage.local.get(nk);
          if (!g[nk]) await chrome.storage.local.set({ [nk]: { entries: [], index: '', updatedAt: null } });
        }
        send({ ok: true, account: id && id.uidHash || uid }); break;
      }
      case 'GET_PROBE':
        send({ ok: true, data: got[PK] || null, account: uid }); break;

      default: send({ ok: false, err: 'unknown: ' + msg.type });
    }
  })();
  return true;
});

/* ── 检索实现（与 @ybpp/core 一致，build-ext 会校验）── */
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

function search(rows, q, topK = 5) {
  const g = new Set();
  for (let k = 2; k <= 3; k++) for (let i = 0; i + k <= q.length; i++) g.add(q.slice(i, i + k));
  const syn = expand(q);
  return rows.filter(r => r.status !== 'archived').map(r => {
    let s = 0;
    for (const k of r.keywords) {
      if (q.includes(k)) s += 3;
      else if (k.length >= 2 && g.has(k)) s += 3;
      else if ([...g].some(x => x.includes(k) || k.includes(x))) s += 1;
      for (const y of syn) if (k.includes(y) || y.includes(k)) { s += 2; break; }
    }
    if (s === 0) return { ...r, score: 0 };
    return { ...r, score: s + (r.status === 'pinned' ? 100 : 0) + r.weight };
  }).filter(r => r.score > 0).sort((a, b) => b.score - a.score).slice(0, topK);
}
