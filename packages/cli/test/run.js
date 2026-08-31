'use strict';
const { execFileSync } = require('child_process');
const path = require('path');
const fs = require('fs');
const CLI = path.join(__dirname, '..', 'src', 'index.js');
const REPO = process.env.TEST_REPO || '/data/workspace/yuanbao-pp2';
let pass = 0, fail = 0;
const run = (...a) => execFileSync('node', [CLI, ...a],
  { cwd: REPO, encoding: 'utf8', env: { ...process.env, YBPP_ROOT: REPO } });
function t(name, fn) {
  try { fn(); console.log('  [OK] ' + name); pass++; }
  catch (e) { console.log('  [FAIL] ' + name + ' -- ' + String(e.message).split('\n')[0]); fail++; }
}
console.log('\n@ybpp/cli tests (repo: ' + REPO + ')\n');
t('help 可执行', () => { if (!run('help').includes('ybpp')) throw new Error('no help'); });
t('stats 输出 JSON', () => {
  const o = JSON.parse(run('stats'));
  if (typeof o.entries !== 'number') throw new Error('no entries');
  console.log('       entries=' + o.entries);
});
t('find 命中沙盒', () => { if (!run('find', '沙盒网络github').includes('M002')) throw new Error('miss'); });
t('find 命中反馈', () => { if (!run('find', '我犯过什么错').includes('M003')) throw new Error('miss'); });
t('get 按 id 取内容', () => { if (!run('get', 'M002').includes('沙盒')) throw new Error('empty'); });
t('lint 可运行', () => { const o = run('lint'); if (!o.length) throw new Error('empty'); });
t('inject 生成注入包', () => {
  const o = run('inject');
  if (!o.includes('INJECT.md')) throw new Error('no output');
  const f = path.join(REPO, 'INJECT.md');
  if (!fs.existsSync(f)) throw new Error('file missing');
  console.log('       ' + (fs.statSync(f).size / 1024).toFixed(1) + 'KB');
});
console.log('\npass ' + pass + ' / fail ' + fail + '\n');
process.exit(fail ? 1 : 0);
