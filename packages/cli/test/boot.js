#!/usr/bin/env node
'use strict';
/* 自举验证：模拟全新会话只持有 SEED.md，能否恢复记忆与代码成果 */
const fs=require('fs'),path=require('path');
const ROOT=path.join(__dirname,'..','..','..');
const P=(...a)=>path.join(ROOT,...a);
let pass=0,fail=0;
const t=(n,f)=>{try{f();console.log('  [OK] '+n);pass++}catch(e){console.log('  [FAIL] '+n+' -- '+e.message);fail++}};

console.log('\n自举验证：模拟全新会话只持有 SEED.md\n');
const seed=fs.readFileSync(P('SEED.md'),'utf8');
t('SEED.md 可读且 <4KB',()=>{ if(Buffer.byteLength(seed,'utf8')>4096) throw new Error('过大'); });
t('SEED 含身份（元公子/用户）',()=>{
  if(!seed.includes('元公子')||!seed.includes('用户')) throw new Error('缺称呼');
});
const refs=[...new Set([...seed.matchAll(/`([A-Za-z0-9_][A-Za-z0-9_./\-]*\.md)`/g)].map(m=>m[1]))];
t('STEP1 解析出下一步地址 ('+refs.length+'个)',()=>{ if(!refs.length) throw new Error('无引用'); });
t('STEP1 所有地址可达',()=>{ const m=refs.filter(r=>!fs.existsSync(P(r))); if(m.length) throw new Error(m.join(',')); });

const idx=fs.readFileSync(P('INDEX.md'),'utf8');
t('STEP2 INDEX 路由器可读',()=>{ if(!idx.includes('INDEX-memory')) throw new Error('非路由'); });
const sub=['INDEX-memory.md','INDEX-skills.md','INDEX-assets.md'];
t('STEP2 二级索引存在',()=>{ const m=sub.filter(f=>!fs.existsSync(P(f))); if(m.length) throw new Error(m.join(',')); });

let C; try{C=require('@ybpp/core');}catch{C=require(path.join(ROOT,'packages/core/src/index.js'));}
const rows=[...sub.flatMap(f=>C.parseIndex(fs.readFileSync(P(f),'utf8'))),...C.parseIndex(idx)];
t('STEP3 解析记忆条目 ('+rows.length+'条)',()=>{ if(rows.length<10) throw new Error('过少'); });
t('STEP3 所有记忆路径可达',()=>{ const b=rows.filter(r=>!fs.existsSync(P(r.path))); if(b.length) throw new Error(b.slice(0,3).map(x=>x.id+':'+x.path).join(', ')); });
t('STEP4 检索「沙盒网络 github」→M002',()=>{ if(C.search(rows,'沙盒网络能不能访问github')[0]?.id!=='M002') throw new Error('未命中'); });
t('STEP4 检索「我犯过什么错」→M003',()=>{ if(C.search(rows,'我犯过什么错')[0]?.id!=='M003') throw new Error('未命中'); });
t('STEP4 检索「我叫什么」→画像/约定',()=>{ const r=C.search(rows,'我叫什么名字')[0]; if(!r||!['M005','M006'].includes(r.id)) throw new Error('得到 '+(r?.id||'无')); });
t('STEP5 最近会话记忆可读',()=>{
  const d=P('memory/recent'); const fs2=fs.readdirSync(d).filter(f=>f.endsWith('.md')).sort();
  if(!fs2.length) throw new Error('无会话记忆');
});
t('STEP5 core 可 require',()=>{ if(typeof C.search!=='function') throw new Error('引擎不可用'); });
t('STEP5 扩展 manifest 合法且含探针',()=>{
  const m=JSON.parse(fs.readFileSync(P('packages/extension/manifest.json'),'utf8'));
  if(m.manifest_version!==3) throw new Error('非MV3');
  if(!(m.content_scripts?.[0]?.js||[]).includes('src/probe.js')) throw new Error('探针未纳入');
});

console.log('\n自举验证: pass '+pass+' / fail '+fail+'\n');
process.exit(fail?1:0);
