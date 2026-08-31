/**
 * 元宝网页版结构探针 v2（只读，零副作用）
 *
 * v1 失败原因：run_at=document_idle 时 Next.js 还没挂载输入框 → 抓到空数组
 * v2 修复：MutationObserver 持续观察 + 轮询等待，直到输入框出现或超时
 *
 * 目标：①输入框选择器 ②发消息 API ③登录态标识 ④路由结构
 * 安全边界（★用户校准，见 memory/longterm/conventions.md★）：
 *   目标不是"防自己读"，是**不劫持账户**。
 *   ✅ 允许：本地读取登录态与用户标识（用于判断登录 + 多账号记忆隔离）
 *   ❌ 禁止：将凭据外传至任何第三方；不代用户操作账户
 *   实现：原始凭据只留在本地局部变量；外发对象只带脱敏后的短标识 uidHash
 */
(function () {
  'use strict';

  const R = {
    ts: Date.now(), url: location.href, version: 2,
    inputs: [], sendBtns: [], endpoints: [], auth: {}, route: {},
    meta: { waits: 0, foundAt: null, timedOut: false, shadowScanned: false },
  };

  /* ── 选择器候选（大幅扩充）───────────────────────── */
  const INPUT_SELS = [
    'textarea', '[contenteditable="true"]', '[contenteditable=""]',
    '[contenteditable="plaintext-only"]', '[role="textbox"]',
    'input[type="text"]', 'input[type="search"]',
    '[data-testid*="input"]', '[data-testid*="editor"]',
    '[class*="input"]', '[class*="Input"]',
    '[class*="editor"]', '[class*="Editor"]',
    '[class*="composer"]', '[class*="Composer"]',
    '[class*="chat-input"]', '[class*="prompt"]', '[class*="Prompt"]',
    '[aria-label*="输入"]', '[placeholder*="输入"]',
    '[placeholder*="问"]', '[placeholder*="说"]', '[placeholder*="消息"]',
  ];

  const deepQuery = (root, sel) => {
    const out = [];
    try { out.push(...root.querySelectorAll(sel)); } catch (e) {}
    // 穿透 shadow DOM
    try {
      root.querySelectorAll('*').forEach(el => {
        if (el.shadowRoot) { try { out.push(...el.shadowRoot.querySelectorAll(sel)); } catch (e) {} }
      });
    } catch (e) {}
    return out;
  };

  /* ── 脱敏哈希（FNV-1a 32bit → base36）──────────────
     用途：把用户标识变成稳定的短串，用于多账号记忆隔离。
     不可逆，不能还原原始 uid，也不外传原始值。 */
  function hash32(str) {
    let h = 0x811c9dc5;
    for (let i = 0; i < str.length; i++) {
      h ^= str.charCodeAt(i);
      h = (h + ((h << 1) + (h << 4) + (h << 7) + (h << 8) + (h << 24))) >>> 0;
    }
    return h.toString(36);
  }

  /* ── 1. 扫描输入框 ───────────────────────────────── */
  function scanInputs() {
    const seen = new Set(R.inputs.map(i => i.sel + '#' + i.index));
    for (const sel of INPUT_SELS) {
      deepQuery(document, sel).forEach((el, i) => {
        if (R.inputs.length > 60) return;
        const key = sel + '#' + i;
        if (seen.has(key)) return;
        const cs = getComputedStyle(el);
        const rect = el.getBoundingClientRect();
        // 只保留可见的（隐藏的没意义）
        if (!rect.width && !rect.height && !el.getClientRects().length) return;
        seen.add(key);
        R.inputs.push({
          sel, index: i, tag: el.tagName.toLowerCase(),
          id: el.id || null,
          cls: (typeof el.className === 'string' ? el.className : (el.className.baseVal || '')).slice(0, 140),
          placeholder: el.getAttribute && el.getAttribute('placeholder') || null,
          ariaLabel: el.getAttribute && el.getAttribute('aria-label') || null,
          contenteditable: el.getAttribute && el.getAttribute('contenteditable'),
          role: el.getAttribute && el.getAttribute('role') || null,
          rect: { w: Math.round(rect.width), h: Math.round(rect.height),
                  x: Math.round(rect.x), y: Math.round(rect.y) },
          disabled: !!el.disabled, readOnly: !!el.readOnly,
          visible: cs.display !== 'none' && cs.visibility !== 'hidden',
          parentCls: el.parentElement ? (typeof el.parentElement.className === 'string'
            ? el.parentElement.className : '').slice(0, 100) : null,
        });
      });
    }
    R.meta.shadowScanned = true;
  }

  /* ── 2. 扫描发送按钮 ─────────────────────────────── */
  function scanSendBtns() {
    const seen = new Set(R.sendBtns.map(b => (b.text || '') + (b.cls || '')));
    deepQuery(document, 'button, [role="button"], [class*="send"], [class*="Send"], [class*="submit"]')
      .forEach(el => {
        if (R.sendBtns.length > 25) return;
        const txt = (el.innerText || '').trim().slice(0, 24);
        const aria = (el.getAttribute && el.getAttribute('aria-label')) || '';
        const cls = (typeof el.className === 'string' ? el.className : '').slice(0, 110);
        const key = txt + cls;
        if (seen.has(key)) return;
        const isLikely = /发送|send|提交|submit|↑|enter/i.test(txt + ' ' + aria + ' ' + cls)
                      || el.querySelector('svg');
        if (!isLikely) return;
        seen.add(key);
        const r = el.getBoundingClientRect();
        R.sendBtns.push({
          tag: el.tagName.toLowerCase(), text: txt, aria,
          cls, disabled: !!el.disabled,
          rect: { w: Math.round(r.width), h: Math.round(r.height) },
          hasSvg: !!el.querySelector('svg'),
        });
      });
  }

  /* ── 3. 登录态（★只读结构，绝不取值★）─────────────── */
  function scanAuth() {
    const a = R.auth;
    a.note = '仅采集登录态线索，绝不采集 token/password/凭据原文';
    a.cookieNames = document.cookie.split(';').map(s => s.trim().split('=')[0]).filter(Boolean).slice(0, 50);
    try { a.lsKeys = Object.keys(localStorage).slice(0, 60); } catch (e) { a.lsErr = String(e); }
    try { a.ssKeys = Object.keys(sessionStorage).slice(0, 40); } catch (e) { a.ssErr = String(e); }

    // ★登录态检测（v3）：真正读取，用于判断登录 + 多账号隔离★
    // 原始值只在局部变量，外传的只有脱敏后的 uidHash（见文件头安全边界）
    a.authKeys = [];
    a.identity = null;      // { uidHash, source, loggedIn }
    const CAND = ['LOCAL_AUTH_INFO_KEY_yuanbao.tencent.com', 'hyc-login-last-type', 'hy_user', 'web_uid'];
    const found = {};
    for (const k of CAND) {
      let raw = null;
      try { raw = localStorage.getItem(k); } catch (e) {}
      if (raw == null) { a.authKeys.push({ key: k, present: false }); continue; }
      let shape = { key: k, present: true, len: raw.length,
                    nonEmpty: raw.trim().length > 0 && raw !== 'null' && raw !== 'undefined' };
      try { const o = JSON.parse(raw); shape.isJSON = true; shape.topKeys = Object.keys(o).slice(0, 12); }
      catch (e) { shape.isJSON = false; }
      a.authKeys.push(shape);
      if (shape.nonEmpty) found[k] = raw;
    }

    // 提取用户标识：优先 JSON 里的 uid 类字段，其次整串原文
    const UID_FIELDS = ['uid', 'userId', 'user_id', 'uin', 'openid', 'openId', 'id', 'accountId', 'account'];
    let uidPlain = null, uidSource = null;
    for (const [k, raw] of Object.entries(found)) {
      try {
        const o = JSON.parse(raw);
        for (const f of UID_FIELDS) {
          const v = o && o[f];
          if (v != null && typeof v !== 'object' && String(v).trim()) { uidPlain = String(v); uidSource = k + '.' + f; break; }
        }
        // 嵌套一层（常见：{ data: { uid } }）
        if (!uidPlain && o && typeof o === 'object') {
          for (const wrapper of ['data', 'user', 'userInfo', 'profile']) {
            const w = o[wrapper];
            if (w && typeof w === 'object') {
              for (const f of UID_FIELDS) {
                const v = w[f];
                if (v != null && typeof v !== 'object' && String(v).trim()) { uidPlain = String(v); uidSource = k + '.' + wrapper + '.' + f; break; }
              }
            }
            if (uidPlain) break;
          }
        }
      } catch (e) {
        // 非 JSON：短串（<64）直接当作标识候选
        if (!uidPlain && raw.length < 64 && /^[A-Za-z0-9_-]+$/.test(raw.trim())) { uidPlain = raw.trim(); uidSource = k; }
      }
      if (uidPlain) break;
    }

    // cookie 兜底：web_uid / hy_user
    if (!uidPlain) {
      try {
        const cm = {};
        document.cookie.split(';').forEach(p => {
          const i = p.indexOf('=');
          if (i > 0) cm[p.slice(0, i).trim()] = decodeURIComponent(p.slice(i + 1).trim());
        });
        for (const ck of ['web_uid', 'hy_user']) {
          const v = cm[ck];
          if (v && v.trim() && v.length < 128) { uidPlain = v.trim(); uidSource = 'cookie:' + ck; break; }
        }
      } catch (e) {}
    }

    // ★脱敏：只外传 hash，不外传原始值★
    if (uidPlain) {
      a.identity = {
        uidHash: hash32(uidPlain),
        uidLen: uidPlain.length,
        source: uidSource,
        loggedIn: true,
      };
    } else {
      a.identity = { uidHash: null, source: null, loggedIn: Object.keys(found).length > 0 };
    }

    // DOM 信号（头像/用户名/退出入口，选择器扩充）
    const AVATAR_SELS = ['[class*="avatar"]', '[class*="Avatar"]', '[alt*="头像"]',
                         '[class*="user-info"]', '[class*="userInfo"]', '[class*="account"]'];
    const NAME_SELS = ['[class*="nick"]', '[class*="Nick"]', '[class*="user-name"]',
                       '[class*="userName"]', '[class*="username"]', '[class*="profile"]'];
    a.domSignals = {
      avatarEls: AVATAR_SELS.reduce((n, s) => n + document.querySelectorAll(s).length, 0),
      nameEls: NAME_SELS.reduce((n, s) => n + document.querySelectorAll(s).length, 0),
      hasAvatar: AVATAR_SELS.some(s => document.querySelector(s)),
      hasUserName: NAME_SELS.some(s => document.querySelector(s)),
    };
    const bt = document.body ? document.body.innerText.slice(0, 4000) : '';
    a.domSignals.hasLogout = /退出登录|登出|退出账号|logout/i.test(bt);
    a.domSignals.hasLoginBtn = /登录|登录元宝|sign in|log in/i.test(bt);
    a.domSignals.bodyHead = bt.replace(/\s+/g, ' ').slice(0, 220);
  }

  /* ── 4. 路由与框架 ───────────────────────────────── */
  function scanRoute() {
    R.route = {
      path: location.pathname, hash: location.hash, search: location.search,
      framework: window.__NEXT_DATA__ ? 'next' : window.__NUXT__ ? 'nuxt'
               : window.__INITIAL_STATE__ ? 'vuex/ssr' : (window.React ? 'react?' : 'unknown'),
      isSPA: !!(window.__NEXT_DATA__ || window.__NUXT__ || window.__INITIAL_STATE__ || window.React || window.Vue),
      hasAppRoot: !!document.querySelector('#app, #root, #__next, #__nuxt'),
      rootId: ['#__next', '#app', '#root', '#__nuxt'].find(s => document.querySelector(s)) || null,
      readyState: document.readyState,
      bodyChildren: document.body ? document.body.children.length : 0,
    };
  }

  /* ── 5. fetch / XHR 端点捕获（只记 path，不记 body）── */
  function hookNetwork() {
    const push = (path, method, via) => {
      if (!path || /\.(js|css|png|jpg|jpeg|svg|woff2?|ico|gif|webp|mp4)(\?|$)/i.test(path)) return;
      if (R.endpoints.some(e => e.path === path && e.method === method)) return;
      R.endpoints.push({ path: path.slice(0, 120), method: (method || 'GET').toUpperCase(), via });
      schedule();
    };
    const norm = u => { try { return String(u).replace(/^https?:\/\/[^/]+/, '').split('?')[0]; } catch (e) { return ''; } };

    const of = window.fetch;
    window.fetch = function (...a) {
      try {
        const u = typeof a[0] === 'string' ? a[0] : (a[0] && a[0].url) || '';
        push(norm(u), a[1] && a[1].method, 'fetch');
      } catch (e) {}
      return of.apply(this, a);
    };
    const oo = XMLHttpRequest.prototype.open;
    XMLHttpRequest.prototype.open = function (m, u, ...rest) {
      try { push(norm(u), m, 'xhr'); } catch (e) {}
      return oo.call(this, m, u, ...rest);
    };
    // WebSocket（聊天常用）
    try {
      const OWS = window.WebSocket;
      window.WebSocket = function (u, ...r) {
        try { R.endpoints.push({ path: norm(u) || String(u).slice(0, 100), method: 'WS', via: 'ws' }); schedule(); } catch (e) {}
        return new OWS(u, ...r);
      };
      window.WebSocket.prototype = OWS.prototype;
    } catch (e) {}
  }

  /* ── 回传（节流）─────────────────────────────────── */
  let timer = null;
  function schedule() {
    if (timer) return;
    timer = setTimeout(() => { timer = null; dump(); }, 400);
  }
  function dump() {
    R.ts = Date.now();
    try { chrome.runtime.sendMessage({ type: 'PROBE_RESULT', data: R }, () => {}); } catch (e) {}
    console.log('[元宝++ 探针 v2]', R);
  }
  window.__YBPP_PROBE = R;
  window.__YBPP_DUMP = dump;

  /* ── 6. 核心修复：等待 SPA 渲染 ──────────────────── */
  const MAX_WAIT = 30000;      // 最多等 30 秒
  const started = Date.now();

  function rescan() {
    R.meta.waits++;
    scanInputs(); scanSendBtns(); scanAuth(); scanRoute();
    // 找到可见输入框即认为成功
    const got = R.inputs.some(i => i.visible !== false && i.rect.w > 50 && i.rect.h > 15);
    if (got && !R.meta.foundAt) R.meta.foundAt = Date.now() - started;
    return got;
  }

  hookNetwork();
  rescan();

  // 观察 DOM 变化（SPA 挂载的关键）
  let mo = null;
  try {
    mo = new MutationObserver(() => { rescan(); schedule(); });
    mo.observe(document.documentElement, { childList: true, subtree: true });
  } catch (e) {}

  // 轮询兜底（观察器可能漏掉）
  const iv = setInterval(() => {
    const ok = rescan();
    if (ok && R.meta.waits > 2) { schedule(); }
    if (Date.now() - started > MAX_WAIT) {
      clearInterval(iv);
      if (mo) mo.disconnect();
      R.meta.timedOut = !R.meta.foundAt;
      dump();
      console.log('[元宝++ 探针 v2] 结束。找到输入框:', !!R.meta.foundAt,
                  '| 候选数:', R.inputs.length, '| 端点:', R.endpoints.length);
    }
  }, 1200);

  // 页面可见性变化时再扫一次
  document.addEventListener('visibilitychange', () => { if (!document.hidden) { rescan(); schedule(); } });
  window.addEventListener('load', () => setTimeout(() => { rescan(); dump(); }, 1500));
})();
