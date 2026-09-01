# SKILL: github-push · 经 API 推送（绕过 https/ssh 封锁）

> **激活**：任务含 push / 推送 / GitHub / 提交 / 上传仓库 时自动载入
> **作用**：在 https 403、ssh 被掐的环境下完成推送

## 通道实测（M013）
| 通道 | 结果 |
|---|---|
| https `git push` | ❌ **403**（代理层拦，补 token 也没用） |
| ssh（22/443） | ❌ 握手被掐（`kex_exchange_identification: closed`） |
| api **读** | ✅ 200 |
| api **写** | ⚠️ **401 Requires authentication** |

**★401 ≠ 403★**：401 表示请求**抵达真 GitHub**、被认证层拒 → **补 token 即可**；
403 才是代理拦截。佐证：`/rate_limit` 返回匿名 60/60，响应头带 `x-github-request-id`。

**SSH 被掐的原因**：DNS 把 github.com / api / ssh / codeload 全解析到同一 IP，
代理做域名收敛；ssh 不认 Host 头，代理无法转发 → 直接掐断。

## 拉取（我可独立完成）
```bash
# git clone 不可用，改整包下载
curl -sL -o repo.zip https://codeload.github.com/<user>/<repo>/zip/refs/heads/main
unzip -q repo.zip
```

## 推送（需 token）
```bash
export GH_TOKEN=<fine-grained PAT>
python3 tools/gh_push.py --dry-run   # 先看将提交什么
python3 tools/gh_push.py             # 真推
```
走 **Git Trees API**：取 ref → 取 base tree → POST blobs → POST tree
→ POST commit → PATCH ref。一次 commit 提交多文件，**不需要 git / ssh**。

或用密钥工具（token 不落盘）：
```bash
python3 tools/secret-man.py push --project <名> --pass <解密串>
```

## 沙盒凭据现状
无 `GH_TOKEN` 环境变量、无 `gh` CLI、无 `~/.gitconfig`、无 `.netrc`、
**无 `~/.ssh`** → **我无法自行 push，必须用户供凭据**。

## ★public 仓库红线★
推送前必扫：`docs.qq.com` / 腾讯文档 file_id / 用户名 / `ghp_|github_pat_`。
仓库是 public，泄了不可逆。项目自带 `tools/sanitize.py`。
