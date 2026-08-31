'use strict';
const assert = require('assert');
const C = require('../src/index.js');
let pass = 0, fail = 0;
function t(name, fn) {
  try { fn(); console.log('  [OK] ' + name); pass++; }
  catch (e) { console.log('  [FAIL] ' + name + ' -- ' + e.message); fail++; }
}

const MD = `
| id | 类型 | keywords | 路径 | w | 访问 | 状态 |
|---|---|---|---|---|---|---|
| M002 | reference | 沙盒,网络,403,github,读取 | \`memory/longterm/sandbox-facts.md\` | 10 | D0 | pinned |
| M003 | feedback | 设计教训,错误,纠正,反馈 | \`memory/longterm/feedback.md\` | 10 | D0 | pinned |
| M001 | topic | 能力边界,WorkBuddy,对比,差异 | \`memory/longterm/capability-boundary.md\` | 9 | D0 | active |
| M008 | topic | 决策,理由,否决,备选 | \`memory/longterm/decisions.md\` | 6 | D35 | active |
| M099 | topic | 冷门,过期 | \`memory/longterm/old.md\` | 2 | D40 | active |
`;


t('parseIndex 解析出 5 条', () => {
  assert.strictEqual(C.parseIndex(MD).length, 5);
});
t('parseIndex 字段正确', () => {
  const r = C.parseIndex(MD).find(x => x.id === 'M002');
  assert.strictEqual(r.weight, 10);
  assert.strictEqual(r.path, 'memory/longterm/sandbox-facts.md');
  assert.deepStrictEqual(r.keywords, ['沙盒','网络','403','github','读取']);
});
t('search: 沙盒能否访问 github', () => {
  assert.strictEqual(C.search(C.parseIndex(MD), '沙盒能不能访问 github')[0].id, 'M002');
});
t('search: 换说法也能命中（原子化价值）', () => {
  assert.strictEqual(C.search(C.parseIndex(MD), '元宝和 WorkBuddy 有什么区别')[0].id, 'M001');
});
t('search: 上次犯了什么错', () => {
  assert.strictEqual(C.search(C.parseIndex(MD), '上次我犯了什么设计错误')[0].id, 'M003');
});
t('search: 空查询不崩', () => {
  assert.doesNotThrow(() => C.search(C.parseIndex(MD), ''));
});
t('decay: 30天+低权重 -> decay', () => {
  assert.strictEqual(C.decay(C.parseIndex(MD)).find(x=>x.id==='M099').status, 'decay');
});
t('decay: pinned 永不衰减', () => {
  assert.strictEqual(C.decay(C.parseIndex(MD)).find(x=>x.id==='M002').status, 'pinned');
});
t('decay: 高权重不衰减(D35 w=6)', () => {
  assert.strictEqual(C.decay(C.parseIndex(MD)).find(x=>x.id==='M008').status, 'active');
});
t('hit: 归 D0 且权重+1', () => {
  const r = C.hit(C.parseIndex(MD), ['M001']).find(x=>x.id==='M001');
  assert.strictEqual(r.access, 'D0'); assert.strictEqual(r.weight, 10);
});
t('hit: 权重上限 10', () => {
  assert.strictEqual(C.hit(C.parseIndex(MD),['M002']).find(x=>x.id==='M002').weight, 10);
});
t('renderSummary 生成合法 md', () => {
  const md = C.renderSummary({ session_id:'2026-08-31-004', task:'测试',
    did:['做了A'], learnings:[{tag:'FACT',text:'事实1'}] });
  assert.ok(md.includes('2026-08-31-004'));
  assert.ok(md.includes('[FACT] 事实1'));
  assert.ok(md.includes('## INDEX 更新'));
});
t('renderSummary 空输入不崩', () => {
  assert.doesNotThrow(() => C.renderSummary({ session_id:'x' }));
});
t('lint: 检出超限', () => {
  const iss = C.lint([{path:'a.md',content:'x'.repeat(3000),limit:2048,channel:'web_fetch'}]);
  assert.strictEqual(iss.length, 1);
  assert.ok(iss[0].msg.includes('web_fetch'));
});
t('lint: 合规无 issue', () => {
  assert.strictEqual(C.lint([{path:'a.md',content:'ok',limit:2048,channel:'x'}]).length, 0);
});
t('lint: 同内容不同通道结论不同', () => {
  const c = 'x'.repeat(5000);
  assert.strictEqual(C.lint([{path:'a.md',content:c,limit:2048,channel:'web_fetch'}]).length, 1);
  assert.strictEqual(C.lint([{path:'a.md',content:c,limit:20480,channel:'tdocs'}]).length, 0);
});

t('search: 同义扩展救回漏召回（犯过什么错 -> feedback）', () => {
  assert.strictEqual(C.search(C.parseIndex(MD), '我犯过什么错')[0].id, 'M003');
});
t('search: 同义扩展不改变原有命中', () => {
  assert.strictEqual(C.search(C.parseIndex(MD), '沙盒能不能访问 github')[0].id, 'M002');
});
t('search: topK 生效', () => {
  assert.ok(C.search(C.parseIndex(MD), '记忆', {topK:2}).length <= 2);
});
// ── parseIndex 表头驱动（回归：曾因新增 L 列导致整列错位）──
{
  const C = require("../src/index.js");
  const L = s => s.split("\n").join(String.fromCharCode(10));

  // 1. 新增列不应影响解析（当初踩的坑：加 L 列后整列错位）
  const withL = [
    "| id | L | 类型 | keywords | 路径 | w | 访问 | 状态 |",
    "|---|---|---|---|---|---|---|---|",
    "| M001 | L0 | topic | 测试,关键词 | `m/a.md` | 9 | D0 | active |"
  ].join(String.fromCharCode(10));
  const r1 = C.parseIndex(withL);
  t("新增 L 列后仍正确解析（回归）", () => assert.ok(r1.length === 1 && r1[0].path === "m/a.md" && r1[0].layer === "L0", JSON.stringify(r1[0])));

  // 2. 列序变化也应正确（表头驱动的核心价值）
  const reorder = [
    "| id | 路径 | keywords | 类型 |",
    "|---|---|---|---|",
    "| M002 | `m/b.md` | 沙盒,网络 | reference |"
  ].join(String.fromCharCode(10));
  const r2 = C.parseIndex(reorder);
  t("列序变化后仍正确解析", () => assert.ok(r2[0] && r2[0].path === "m/b.md" && r2[0].keywords[0] === "沙盒", JSON.stringify(r2[0])));

  // 3. 无表头回退（★不能静默返回 0★——数据会悄悄丢）
  const noHeader = "| M003 | reference | 教训,错误 | `m/c.md` | 9 | D0 | active |";
  const r3 = C.parseIndex(noHeader);
  t("无表头回退到固定列序", () => assert.ok(r3.length === 1 && r3[0].path === "m/c.md", "got " + r3.length));

  // 4. D 前缀条目（曾因 ID 正则不含 D 被漏掉）
  const dRow = [
    "| id | L | 类型 | keywords | 路径 | w | 访问 | 状态 |",
    "|---|---|---|---|---|---|---|---|",
    "| D011 | L2 | reference | 交付,git | `memory/x.md` | 9 | D0 | active |"
  ].join(String.fromCharCode(10));
  const r4 = C.parseIndex(dRow);
  t("D 前缀条目可解析", () => assert.ok(r4.length === 1 && r4[0].id === "D011", "got " + r4.length));
}

t("速取表 3 列格式可解析", () => {
  const md = [
    "| 短址 | keywords | 路径 |",
    "|---|---|---|",
    "| M002 | 沙盒,网络 | `m/d.md` |",
  ].join(String.fromCharCode(10));
  const r = C.parseIndex(md);
  assert.ok(r.length === 1 && r[0].path === "m/d.md", JSON.stringify(r));
});

console.log("\npass " + pass + " / fail " + fail + "\n");
process.exit(fail ? 1 : 0);
