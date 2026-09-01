# M013 · GitHub push 通道实测（2026-09-01）

> 结论：**读得通、推不动**。差的是凭据，不是网络。

## 通道实测
| 通道 | 结果 | 判据 |
|---|---|---|
| https git push | ❌ 403 | 代理层拦 |
| ssh（22/443） | ❌ 握手被掐 | `kex_exchange_identification: closed` |
| api 读 | ✅ 200 | 列目录、取 ref/commit |
| **api 写** | ⚠️ **401 Requires auth** | ★抵達真 GitHub，只差 token★ |

## ★关键鉴别★
401 = 抵达 GitHub、被认证层拒 → **补 token 即可**；
被代理层拦则是 403（同 https push），补 token 无用。
佐证：`/rate_limit` 返回匿名 60/60，响应头带 `x-github-request-id`。

## SSH 被劫持证据
DNS 把 github.com / api / ssh / codeload **全解析到同一 IP
`106.55.101.131`** → 代理做域名收敛；ssh 不认 Host 头，无法转发故掐断。

## 沙盒凭据现状
无 token 环境变量、无 `gh` CLI、无 ~/.gitconfig、无 .netrc、
**无 ~/.ssh** → 我无法自行 push，**必须用户提供凭据**。

## 备用方案 tools/gh_push.py
走 Git Trees API，一次 commit 提交多文件，不需 git/ssh：
```
export GH_TOKEN=<fine-grained PAT>   # 仅本仓库 · Contents RW · 有效期最短
python3 tools/gh_push.py --dry-run && python3 tools/gh_push.py
```
token 只从环境变量读，不落盘、不打印、不进 git。

## ★public 仓库红线★
推送前必扫：腾讯文档 file_id / docs.qq.com / 用户名 / token。
本次 6 文件扫描：**全部干净**。
