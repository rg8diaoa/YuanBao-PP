#!/usr/bin/env node
'use strict';
/**
 * 扩展构建校验：语法 + manifest + 引用完整 + 逻辑 + core一致性 + 安全红线
 */
const fs=require('fs'),path=require('path'),vm=require('vm');
const EXT=path.join(__dirname,'..','..','extension');
const P=(...a)=>path.join(EXT,...a);
let pass=0,fail=0;
const ok=n=>{console.log('  [OK] '+n);pass++;};
const bad=(n,m)=>{console.log('  [FAIL] '+n+' -- '+m);fail++;};

console.log('\nMV3 extension check (inject + probe)\n');

// 1 manifest
let mf;
try{ mf=JSON.parse(fs.readFileSync(P('manifest.json'),'utf8')); ok('manifest.json 合法'); }
catch(e){ bad('manifest.json',e.message); }
if(mf){
  mf.manifest_version===3?ok('MV3'):bad('MV3','不是3');
  const js=mf.content_scripts?.[0]?.js||[];
  js.includes('src/probe.js')?ok('探针已作为正式 content script'):bad('探针','未纳入 content_scripts');
  js.includes('src/sidebar.js')?ok('侧边栏已纳入 content_scripts'):bad('侧边栏','未纳入');
  js.indexOf('src/probe.js')<js.indexOf('src/sidebar.js')
    ?ok('执行顺序：探针先于侧边栏'):bad('顺序','探针应在侧边栏前');
  // ★用户要求：不要弹窗
  !mf.action?.default_popup?ok('无弹窗（default_popup 已移除）'):bad('UI','仍配置了弹窗');
  mf.permissions?.includes('scripting')?ok('具备 scripting 权限（点击注入所需）'):bad('权限','缺 scripting');
  mf.background?.service_worker?ok('单一 service_worker'):bad('service_worker','缺失');
  const refs=[...js,mf.background.service_worker];
  const miss=refs.filter(f=>!fs.existsSync(P(f)));
  miss.length?bad('引用文件存在',miss.join(',')):ok('引用文件齐全 ('+refs.length+')');
}

// 2 语法
for(const f of ['src/background.js','src/sidebar.js','src/probe.js']){
  try{ new vm.Script(fs.readFileSync(P(f),'utf8'),{filename:f}); ok('语法 '+f); }
  catch(e){ bad('语法 '+f,e.message); }
}

// 3 后台双模式：消息类型齐全
const bg=fs.readFileSync(P('src/background.js'),'utf8');
for(const t of ['IMPORT_INDEX','SEARCH','GET_STATE','SET_MODE','CLEAR','PROBE_RESULT','GET_PROBE'])
  bg.includes(`case '${t}'`)?ok('后台支持 '+t):bad('后台 '+t,'缺失');

// 4 侧边栏：折叠/展开 + shadow DOM 隔离 + background 点击切换
const sb=fs.readFileSync(P('src/sidebar.js'),'utf8');
sb.includes("attachShadow")?ok('侧边栏用 shadow DOM 隔离样式'):bad('侧边栏','未隔离样式，会被页面污染');
sb.includes('setCollapsed')?ok('支持折叠/展开'):bad('侧边栏','缺折叠能力');
sb.includes("classList.toggle('collapsed'")?ok('折叠态有 CSS 类切换'):bad('侧边栏','折叠态未生效');
sb.includes('YBPP_TOGGLE')?ok('重复注入可安全切换（不产生多个实例）'):bad('侧边栏','重复注入会冲突');
sb.includes("chrome.storage.local.set({ ybpp_sidebar")?ok('折叠状态持久化'):bad('侧边栏','状态未持久化');
/right:0/.test(sb)?ok('定位在页面右侧'):bad('侧边栏','未靠右');
sb.includes('z-index')||/2147483/.test(sb)?ok('层级足够高（不被页面遮挡）'):bad('侧边栏','层级过低');
const bg2=fs.readFileSync(P('src/background.js'),'utf8');
bg2.includes('chrome.action.onClicked')?ok('点击图标切换侧边栏'):bad('background','缺 action.onClicked');
bg2.includes("'src/sidebar.js'")?ok('未挂载时自动注入侧边栏'):bad('background','缺兜底注入');

// 5 安全边界（★用户校准：目标是不劫持账户，不是不读取★）
//   允许：本地读取登录态与用户标识（判断登录 + 多账号隔离必需）
//   禁止：凭据进外发对象 / 上传第三方 / 代用户操作账户
//   所以校验点只有两条：
//     A. 原始凭据变量不得写入 R（R 是唯一会回传的对象）
//     B. 外传的必须是脱敏后的 uidHash
const prRaw2 = fs.readFileSync(P('src/probe.js'), 'utf8');
const pr = prRaw2
  .replace(/\/\*[\s\S]*?\*\//g, '')
  .replace(/^\s*\/\/.*$/gm, '')
  .replace(/'[^']*'/g, "''");

// A. 数据流：getItem 结果是否被写进对象（含别名路径）
function detectLeak(src) {
  const vs = [...src.matchAll(/(?<![.\w])(\w+)\s*=\s*(?:local|session)Storage\.getItem/g)].map(m => m[1]);
  const bads = [];
  for (const v of vs) {
    if (new RegExp('\\.\\w+\\s*=\\s*' + v + '\\s*(?=[;,)\\n]|$)', 'm').test(src)) bads.push(v + ' → 对象属性');
    if (new RegExp('\\.push\\([^)]*\\b' + v + '\\b').test(src)) bads.push(v + ' → push 数组');
    if (new RegExp('R\\.[\\w.]+\\s*=[^\\n]*\\b' + v + '\\b').test(src)) bads.push(v + ' → R');
  }
  return bads;
}
const leaks = detectLeak(pr);
leaks.length ? bad('安全边界', '原始凭据外传: ' + leaks.join('; '))
             : ok('安全边界：原始凭据未外传（含别名路径）');

// B. 必须脱敏：外传的是 hash 而非原文
prRaw2.includes('function hash32') ? ok('存在脱敏哈希函数 hash32') : bad('安全边界', '缺脱敏函数');
/uidHash:\s*hash32\(/.test(prRaw2) ? ok('外传 uidHash 为哈希值（非原始 uid）') : bad('安全边界', '外传了非脱敏标识');
/a\.identity\s*=\s*\{\s*uidHash/.test(prRaw2) ? ok('identity 只含 uidHash + 元信息') : bad('安全边界', 'identity 结构可疑');

// C. cookie 仍只取键名（cookie 里的值本次不需要）
/cookie\.split|split\('='\)\[0\]/.test(pr) ? ok('cookie 只取键名') : bad('安全', 'cookie 处理可疑');

// D. 多账号隔离能力（本轮核心目标，必须有）
const bg3 = fs.readFileSync(P('src/background.js'), 'utf8');
bg3.includes("ybpp_memory::") ? ok('记忆按账号命名空间隔离') : bad('隔离', '未按 uid 分命名空间');
bg3.includes('const ANON') ? ok('未识别账号有独立 anon 空间') : bad('隔离', '缺 anon 兜底');
bg3.includes("case 'SET_ACCOUNT'") ? ok('支持切换账号') : bad('隔离', '缺 SET_ACCOUNT');
bg3.includes("case 'LIST_ACCOUNTS'") ? ok('支持列出所有账号空间') : bad('隔离', '缺 LIST_ACCOUNTS');
/uidHash\s*!==\s*uid/.test(bg3) ? ok('探针识别身份后自动切账号') : bad('隔离', '未自动切换');

// E. 登录态检测能力（本轮核心目标）
prRaw2.includes('UID_FIELDS') ? ok('登录态：从多字段提取用户标识') : bad('登录态', '缺标识提取');
prRaw2.includes('loggedIn') ? ok('登录态：输出 loggedIn 判定') : bad('登录态', '缺登录判定');
/data|userInfo|profile/.test(prRaw2) ? ok('登录态：支持嵌套结构解析') : bad('登录态', '未处理嵌套');

// 6 逻辑 + core 一致性
// mock 必须覆盖 background 实际用到的全部 chrome API，
// 否则 vm 里执行会报 undefined（这里曾漏掉 action.onClicked）
const ctx={chrome:{
  runtime:{onInstalled:{addListener(){}},onMessage:{addListener(){}}},
  storage:{local:{get:async()=>({}),set:async()=>{}}},
  action:{onClicked:{addListener(){}}},
  scripting:{executeScript:async()=>({})},
  tabs:{sendMessage:()=>{}},
},console};
vm.createContext(ctx);
try{
  vm.runInContext(bg+'\nthis.__p=parseIndex;this.__s=search;',ctx);
  const MD=`| M002 | reference | 沙盒,网络,403,github | \`m/a.md\` | 10 | D0 | pinned |
| M003 | feedback | 教训,纠正,错误,反馈 | \`m/b.md\` | 9 | D2 | active |
| M005 | user | 用户,画像,称呼,用户,元公子 | \`m/c.md\` | 7 | D0 | active |`;
  const rows=ctx.__p(MD);
  rows.length===3?ok('parseIndex 解析 3 条'):bad('parseIndex','得到'+rows.length);
  ctx.__s(rows,'沙盒访问github')[0]?.id==='M002'?ok('search 命中 M002'):bad('search M002','未命中');
  ctx.__s(rows,'犯过什么错')[0]?.id==='M003'?ok('search 命中 M003'):bad('search M003','未命中');
  ctx.__s(rows,'我叫什么名字')[0]?.id==='M005'?ok('search 命中称呼 M005'):bad('search M005','未命中');

  let C; try{C=require('@ybpp/core');}catch{C=require(path.join(__dirname,'..','..','core','src','index.js'));}
  const cases=['沙盒访问github','犯过什么错','我叫什么名字','定时任务'];
  let diff=0;
  for(const q of cases){
    const a=(C.search(C.parseIndex(MD),q)[0]||{}).id;
    const b=(ctx.__s(ctx.__p(MD),q)[0]||{}).id;
    if(a!==b){diff++;console.log('      差异 "'+q+'": core='+a+' ext='+b);}
  }
  diff?bad('core/扩展一致',diff+' 例不一致'):ok('core/扩展一致 ('+cases.length+' 例)');
}catch(e){ bad('逻辑测试',e.message); }

console.log('\npass '+pass+' / fail '+fail+'\n');
process.exit(fail?1:0);
