/**
 * 元宝++ 右侧常驻侧边栏
 * 用 shadow DOM 隔离样式，避免被元宝页面样式污染
 * 支持折叠 / 展开，状态持久化
 */
(function () {
  'use strict';
  const HOST_ID = 'ybpp-sidebar-host';
  // 已挂载则不重复创建，改为发事件让它自己切换（支持 background 重复注入调用）
  if (document.getElementById(HOST_ID)) {
    window.dispatchEvent(new CustomEvent('YBPP_TOGGLE'));
    return;
  }

  let collapsed = true;   // 默认折叠
  let lastProbe = null;

  /* ── 宿主容器 ─────────────────────────────────── */
  const host = document.createElement('div');
  host.id = HOST_ID;
  host.style.cssText = 'position:fixed;top:0;right:0;height:100vh;z-index:2147483000;'
    + 'pointer-events:none;font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;';
  const shadow = host.attachShadow({ mode: 'open' });

  shadow.innerHTML = `
<style>
  :host { all: initial; }
  .wrap { pointer-events:auto; height:100vh; display:flex; flex-direction:column;
    background:#fff; border-left:1px solid #e2e8f0;
    box-shadow:-4px 0 18px rgba(15,23,42,.10);
    transition:width .22s cubic-bezier(.4,0,.2,1); overflow:hidden; }
  .wrap.collapsed { width:42px; }
  .wrap.expanded  { width:352px; }
  .bar { height:100vh; width:42px; flex-shrink:0; background:linear-gradient(160deg,#0f172a,#1e3a8a);
    color:#fff; display:flex; flex-direction:column; align-items:center; padding-top:14px; gap:14px;
    cursor:pointer; user-select:none; }
  .bar .logo { font-size:15px; font-weight:800; writing-mode:vertical-rl; letter-spacing:3px; }
  .bar .chev { font-size:15px; opacity:.85; }
  .bar .dot { width:8px;height:8px;border-radius:50%;background:#10b981; }
  .bar .dot.off { background:#94a3b8; }
  .panel { flex:1; min-width:0; display:flex; flex-direction:column; overflow:hidden; }
  .hd { padding:13px 15px; border-bottom:1px solid #eef2f7; display:flex;
    align-items:center; justify-content:space-between; }
  .hd .t { font-size:14px; font-weight:800; color:#0f172a; }
  .hd .s { font-size:11px; color:#64748b; margin-top:2px; }
  .body { flex:1; overflow-y:auto; padding:12px 15px; }
  .sec { margin-bottom:14px; }
  .sec > label { display:block; font-size:11.5px; font-weight:700; color:#475569;
    margin-bottom:5px; letter-spacing:.03em; }
  .row { display:flex; gap:6px; }
  button { padding:7px 11px; border-radius:7px; border:1px solid #d0d7de; background:#fff;
    color:#0f172a; font-size:12px; font-weight:600; cursor:pointer; white-space:nowrap; }
  button:hover { background:#f1f5f9; }
  button.pri { background:#1e3a8a; color:#fff; border-color:#1e3a8a; }
  button.pri:hover { background:#1b3378; }
  button:disabled { opacity:.5; cursor:not-allowed; }
  textarea, input[type=text] { width:100%; box-sizing:border-box; padding:7px 9px;
    border:1px solid #d0d7de; border-radius:7px; font-size:12px; font-family:ui-monospace,monospace;
    resize:vertical; }
  textarea { min-height:64px; }
  .stat { background:#f1f5f9; border-radius:7px; padding:9px 11px; font-size:11.5px;
    color:#475569; line-height:1.75; }
  .stat b { color:#1e3a8a; }
  .hits { margin-top:7px; }
  .hit { padding:7px 9px; background:#fafcff; border:1px solid #e6edf5; border-radius:7px;
    margin-bottom:5px; font-size:11.5px; }
  .hit .id { font-weight:700; color:#1e3a8a; }
  .hit .p { color:#64748b; font-family:ui-monospace,monospace; font-size:10.5px;
    word-break:break-all; margin-top:2px; }
  .empty { font-size:11.5px; color:#94a3b8; padding:8px 0; }
  .warn { background:#fffbeb; border-left:3px solid #f59e0b; padding:8px 10px;
    font-size:11.5px; color:#78350f; border-radius:0 7px 7px 0; line-height:1.65; }
  .tabs { display:flex; gap:5px; margin-bottom:10px; }
  .tabs button { flex:1; padding:6px; font-size:11.5px; }
  .tabs button.on { background:#1e3a8a; color:#fff; border-color:#1e3a8a; }
  .ft { padding:9px 15px; border-top:1px solid #eef2f7; font-size:10.5px; color:#94a3b8; }
</style>
<div class="wrap collapsed" id="w">
  <div class="bar" id="bar" title="元宝++ · 点击展开">
    <div class="chev" id="chev">‹</div>
    <div class="logo">元宝++</div>
    <div class="dot off" id="dot"></div>
  </div>
  <div class="panel" id="panel">
    <div class="hd">
      <div><div class="t">元宝++</div><div class="s" id="sub">元公子 · 未导入记忆</div></div>
    </div>
    <div class="body">
      <div class="tabs">
        <button id="t-mem" class="on">记忆</button>
        <button id="t-probe">探针</button>
      </div>

      <div id="p-mem">
        <div class="sec"><div class="stat" id="stat">读取中…</div></div>
        <div class="sec">
          <label>检索记忆</label>
          <div class="row">
            <input type="text" id="q" placeholder="输入想查的…">
            <button class="pri" id="go">检索</button>
          </div>
          <div class="hits" id="hits"></div>
        </div>
        <div class="sec">
          <label>注入到输入框</label>
          <div class="row">
            <button class="pri" id="inject">注入记忆上下文</button>
          </div>
        </div>
        <div class="sec">
          <label>导入 INDEX.md</label>
          <textarea id="idx" placeholder="粘贴 INDEX.md 内容"></textarea>
          <div class="row" style="margin-top:6px">
            <button class="pri" id="imp">导入</button>
            <button id="clr">清空</button>
          </div>
        </div>
      </div>

      <div id="p-probe" style="display:none">
        <div class="sec"><div class="stat" id="pstat">读取中…</div></div>
        <div class="sec">
          <div class="row">
            <button class="pri" id="pref">刷新探针</button>
            <button id="pcopy">复制 JSON</button>
            <button id="pdl">下载</button>
          </div>
        </div>
        <div class="sec"><div class="warn" id="pnote"></div></div>
      </div>
    </div>
    <div class="ft">只读探测 · 不采集任何凭据</div>
  </div>
</div>`;

  document.body.appendChild(host);

  const $ = id => shadow.getElementById(id);
  const w = $('w'), chev = $('chev'), dot = $('dot');

  /* ── 折叠 / 展开 ───────────────────────────────── */
  function setCollapsed(c) {
    collapsed = c;
    w.classList.toggle('collapsed', c);
    w.classList.toggle('expanded', !c);
    chev.textContent = c ? '‹' : '›';
    if (!c) { refreshMemory(); refreshProbe(); }
    try { chrome.storage.local.set({ ybpp_sidebar: c ? 'collapsed' : 'expanded' }); } catch (e) {}
  }
  $('bar').onclick = () => setCollapsed(!collapsed);

  try {
    chrome.storage.local.get('ybpp_sidebar', r => {
      if (r && r.ybpp_sidebar === 'expanded') setCollapsed(false);
    });
  } catch (e) {}

  /* ── 标签切换 ─────────────────────────────────── */
  $('t-mem').onclick = () => {
    $('t-mem').classList.add('on'); $('t-probe').classList.remove('on');
    $('p-mem').style.display = ''; $('p-probe').style.display = 'none';
  };
  $('t-probe').onclick = () => {
    $('t-probe').classList.add('on'); $('t-mem').classList.remove('on');
    $('p-probe').style.display = ''; $('p-mem').style.display = 'none';
    refreshProbe();
  };

  /* ── 记忆状态与检索 ─────────────────────────────── */
  let lastIdentity = null;
  function refreshMemory() {
    // 同时取探针里的登录态
    chrome.runtime.sendMessage({ type: 'GET_PROBE' }, pr => {
      if (pr && pr.data && pr.data.auth && pr.data.auth.identity) lastIdentity = pr.data.auth.identity;
    });
    chrome.runtime.sendMessage({ type: 'GET_STATE' }, r => {
      if (!r || !r.ok) { $('stat').textContent = '后台未响应'; return; }
      const s = r.state || {};
      const when = s.updatedAt ? new Date(s.updatedAt).toLocaleString() : '从未';
      const acct = s.isAnon ? '未识别账号' : `账号 ${String(s.account || '').slice(0, 8)}`;
      const logged = lastIdentity && lastIdentity.loggedIn;
      $('stat').innerHTML = [
        `登录：<b style="color:${logged ? '#10b981' : '#f59e0b'}">${logged ? '已登录' : '未识别'}</b> · ${acct}`,
        `记忆 <b>${s.count || 0}</b> 条（本账号独立）`,
        `更新：${when} · 模式 <b>${s.mode || 'probe'}</b>`,
      ].join('<br>');
      $('sub').textContent = s.count ? `元公子 · ${s.count} 条` : '元公子 · 未导入记忆';
      dot.classList.toggle('off', !logged);
    });
  }
  $('go').onclick = () => {
    const q = $('q').value.trim();
    if (!q) return;
    chrome.runtime.sendMessage({ type: 'SEARCH', query: q }, r => {
      const box = $('hits');
      const hits = (r && r.hits) || [];
      if (!hits.length) { box.innerHTML = '<div class="empty">无命中</div>'; return; }
      box.innerHTML = hits.map(h =>
        `<div class="hit"><span class="id">${h.id}</span> [${h.type}]
         <div class="p">${h.path}</div></div>`).join('');
    });
  };
  $('q').addEventListener('keydown', e => { if (e.key === 'Enter') $('go').click(); });

  $('imp').onclick = () => {
    const t = $('idx').value.trim();
    if (!t) return;
    chrome.runtime.sendMessage({ type: 'IMPORT_INDEX', text: t }, r => {
      if (r && r.ok) { $('idx').value = ''; refreshMemory(); }
    });
  };
  $('clr').onclick = () => chrome.runtime.sendMessage({ type: 'CLEAR' }, refreshMemory);

  /* ── 注入 ─────────────────────────────────────── */
  function findInput() {
    const sels = ['textarea', '[contenteditable="true"]', '[role="textbox"]',
                  '[class*="input"] [contenteditable]', '[class*="editor"] [contenteditable]'];
    for (const s of sels) {
      const el = document.querySelector(s);
      if (el && el.getBoundingClientRect().height > 10) return el;
    }
    return null;
  }
  $('inject').onclick = async () => {
    const el = findInput();
    if (!el) { alert('未找到输入框。请先用「探针」页签刷新，确认输入框选择器。'); return; }
    const st = await new Promise(r => chrome.runtime.sendMessage({ type: 'GET_STATE' }, r));
    const q = (el.value || el.innerText || '').slice(0, 200);
    const hr = q ? await new Promise(r => chrome.runtime.sendMessage({ type: 'SEARCH', query: q }, r)) : { hits: [] };
    const L = ['【元宝++ 记忆上下文】'];
    L.push(`记忆 ${st?.state?.count || 0} 条`
      + (st?.state?.isAnon ? '（未识别账号，使用 anon 空间）' : `（账号 ${String(st?.state?.account || '').slice(0, 8)}）`));
    if (hr.hits?.length) {
      L.push('', '相关记忆：');
      hr.hits.forEach(h => L.push(`- ${h.id} [${h.type}] ${h.path}`));
      L.push('', '请按路径读取后回答。');
    } else L.push('（无相关记忆）');
    const text = L.join('\n');
    if (el.tagName === 'TEXTAREA') {
      el.value = text + '\n\n' + el.value;
      el.dispatchEvent(new Event('input', { bubbles: true }));
    } else {
      el.focus(); document.execCommand('insertText', false, text + '\n\n');
    }
    el.focus();
  };

  /* ── 探针面板 ─────────────────────────────────── */
  function refreshProbe() {
    chrome.runtime.sendMessage({ type: 'GET_PROBE' }, r => {
      const d = r && r.data;
      lastProbe = d;
      if (!d) { $('pstat').textContent = '无数据'; $('pnote').textContent = '请刷新元宝页面后点「刷新探针」'; return; }
      const ins = (d.inputs || []).filter(i => i.rect && i.rect.w > 50 && i.rect.h > 15);
      $('pstat').innerHTML = [
        `输入框 <b>${ins.length}</b> / 候选 ${(d.inputs || []).length}`,
        `发送按钮 <b>${(d.sendBtns || []).length}</b> · 端点 <b>${(d.endpoints || []).length}</b>`,
        `框架 <b>${d.route?.framework || '?'}</b> · 就绪 <b>${d.meta?.foundAt != null ? (d.meta.foundAt / 1000).toFixed(1) + 's' : '未检出'}</b>`,
        `头像${d.auth?.domSignals?.hasAvatar ? '✓' : '✗'} 用户名${d.auth?.domSignals?.hasUserName ? '✓' : '✗'} 退出${d.auth?.domSignals?.hasLogout ? '✓' : '✗'}`,
      ].join('<br>');
      const tips = [];
      if (!ins.length) tips.push('未找到可用输入框 —— 请确认已登录并进入会话页，等页面完全加载后再刷新。');
      if (!(d.endpoints || []).length) tips.push('未捕获 API —— 试着发一条消息再刷新。');
      const ak = (d.auth?.authKeys || []).filter(a => a.present);
      tips.push(`登录存储键：${ak.length ? ak.map(a => a.key.split('_')[0] + (a.isJSON ? '(JSON)' : '')).join(', ') : '无'}`);
      const id = d.auth?.identity;
      if (id) {
        tips.push(`<b>身份识别</b>：${id.loggedIn ? '已登录' : '未识别'}`
          + (id.uidHash ? `<br>uidHash <code>${id.uidHash}</code>（来自 ${id.source}）`
                        + '<br><span style="color:#10b981">✓ 已按此账号隔离记忆</span>'
                        : '<br><span style="color:#b45309">未取到用户标识 —— 退回 anon 空间</span>'));
      }
      $('pnote').innerHTML = tips.join('<br><br>');
    });
  }
  $('pref').onclick = () => {
    if (window.__YBPP_DUMP) { window.__YBPP_DUMP(); setTimeout(refreshProbe, 500); }
    else refreshProbe();
  };
  $('pcopy').onclick = () => {
    if (!lastProbe) return;
    navigator.clipboard.writeText(JSON.stringify(lastProbe, null, 2)).then(() => {
      $('pcopy').textContent = '已复制 ✓';
      setTimeout(() => $('pcopy').textContent = '复制 JSON', 1500);
    });
  };
  $('pdl').onclick = () => {
    if (!lastProbe) return;
    const b = new Blob([JSON.stringify(lastProbe, null, 2)], { type: 'application/json' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(b); a.download = 'yuanbao-probe.json'; a.click();
  };

  /* ── 对外：供 background 切换 ───────────────────── */
  window.addEventListener('YBPP_TOGGLE', () => setCollapsed(!collapsed));
  chrome.runtime.onMessage.addListener((msg, _s, send) => {
    if (msg.type === 'TOGGLE_SIDEBAR') { setCollapsed(!collapsed); send({ ok: true, collapsed }); }
    if (msg.type === 'SIDEBAR_STATE') { send({ ok: true, collapsed }); }
    if (msg.type === 'OPEN_SIDEBAR') { setCollapsed(false); send({ ok: true }); }
  });

  refreshMemory();
  console.log('[元宝++] 侧边栏已挂载（折叠状态，点击右侧竖条展开）');
})();
