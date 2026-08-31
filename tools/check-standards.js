#!/usr/bin/env node
'use strict';
/**
 * 项目规范自动校验
 * 目的：让规范可执行，而不是写在文档里落灰。
 */
const fs=require('fs'),path=require('path');
const ROOT=path.join(__dirname,'..');
const P=(...a)=>path.join(ROOT,...a);
let pass=0,fail=0,warn=0;
const ok=n=>{console.log('  [OK] '+n);pass++;};
const bad=(n,m)=>{console.log('  [FAIL] '+n+' -- '+m);fail++;};
const wr=(n,m)=>{console.log('  [WARN] '+n+' -- '+m);warn++;};
const j=f=>JSON.parse(fs.readFileSync(P(f),'utf8'));

console.log('\n项目规范校验\n');

/* 4 · 版本：四处必须同步 */
const vs={
  '根 package.json': j('package.json').version,
  'core': j('packages/core/package.json').version,
  'cli': j('packages/cli/package.json').version,
  'extension': j('packages/extension/manifest.json').version,
};
const uv=[...new Set(Object.values(vs))];
if(uv.length===1) ok('版本同步 = '+uv[0]);
else { bad('版本同步','不一致: '+JSON.stringify(vs)); }
// 依赖版本也要跟
const dep=j('packages/cli/package.json').dependencies?.['@ybpp/core'];
dep===vs['core']?ok('cli 依赖 core 版本一致 ('+dep+')'):bad('依赖版本','cli 想要 '+dep+'，core 是 '+vs['core']);
// CHANGELOG 必须有该版本
const cl=fs.readFileSync(P('CHANGELOG.md'),'utf8');
cl.includes('v'+uv[0])?ok('CHANGELOG 含 v'+uv[0]):bad('CHANGELOG','缺 v'+uv[0]+' 条目');

/* 1 · 架构：依赖方向 */
const coreSrc=fs.readFileSync(P('packages/core/src/index.js'),'utf8');
!/require\(['"](?!path|fs|url)/.test(coreSrc)?ok('core 零外部依赖'):bad('架构','core 引入了外部依赖');
const extFiles=fs.readdirSync(P('packages/extension/src'));
!extFiles.some(f=>{try{return /require\(/.test(fs.readFileSync(P('packages/extension/src/'+f),'utf8'));}catch(e){return false;}})
  ?ok('extension 不用 require（MV3 兼容）'):bad('架构','extension 使用了 require');

/* 5 · 记忆：分片红线（web_fetch 通道 2KB）*/
let over=[];
(function walk(d){
  for(const e of fs.readdirSync(P(d),{withFileTypes:true})){
    const rel=d+'/'+e.name;
    if(e.isDirectory()){ if(!['node_modules','.git','packages','.tdocs'].includes(e.name)) walk(rel); }
    else if(e.name.endsWith('.md') && !rel.startsWith('packages/')){
      const sz=fs.statSync(P(rel)).size;
      if(sz>2048) over.push(rel+' ('+sz+'B)');
    }
  }
})('.');
// ★按通道区分红线，不是一刀切★
//   memory/**  → 自举时经 web_fetch 读取，必须 ≤2KB（超了会被摘要化）
//   根目录文档 → 经腾讯文档 base64 或本地打开，无 2KB 限制
const clean = over.map(o => o.replace(/^\.\//, ''));
const memOver = clean.filter(o => o.startsWith('memory/'));
const docOver = clean.filter(o => !o.startsWith('memory/'));
memOver.length ? bad('记忆分片','memory/ 下超 2KB（web_fetch 会摘要化）: '+memOver.join(', '))
               : ok('记忆分片：memory/ 全部 ≤2KB');
docOver.length ? wr('文档超 2KB（腾讯文档/本地通道无此限制）', docOver.join(', ')) : 0;

/* 3 · 测试：关键测试文件必须存在 */
for(const f of ['packages/core/test/run.js','packages/cli/test/run.js','packages/cli/test/boot.js','packages/cli/src/build-ext.js'])
  fs.existsSync(P(f))?ok('测试存在: '+f):bad('测试','缺失 '+f);

/* 6 · 部署：解压即用 */
const cli=fs.readFileSync(P('packages/cli/src/index.js'),'utf8');
/try\s*\{\s*C\s*=\s*require\('@ybpp\/core'\)/.test(cli)&&/catch/.test(cli)
  ?ok('CLI 有 fallback require（解压即用）'):bad('部署','CLI 依赖 npm install');

/* 必需文件 */
for(const f of ['README.md','LICENSE','.gitignore','CHANGELOG.md','SEED.md','INDEX.md'])
  fs.existsSync(P(f))?ok('必需文件: '+f):wr('缺失',f);

/* 安全：不得硬编码凭据 */
const allSrc=['packages/core/src/index.js','packages/cli/src/index.js',
  'packages/extension/src/probe.js','packages/extension/src/background.js'];
let leak=false;
for(const f of allSrc){
  const s=fs.readFileSync(P(f),'utf8');
  if(/(token|secret|password)\s*[:=]\s*['"][A-Za-z0-9]{16,}/i.test(s)){leak=true;bad('安全',f+' 疑似硬编码凭据');}
}
if(!leak) ok('无硬编码凭据');

console.log('\n通过 '+pass+' / 失败 '+fail+' / 警告 '+warn+'\n');
process.exit(fail?1:0);
