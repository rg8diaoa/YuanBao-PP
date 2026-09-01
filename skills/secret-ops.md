# SKILL: secret-ops · 密钥加密存取

> **激活**：任务含 密钥 / token / 凭据 / 加密 / 凭证 / PAT 时自动载入
> **作用**：项目密钥加密存腾讯文档，用户每次给解密串，用完即忘

## 方案（用户 2026-09-01 拍板）
每项目一把**仓库级** PAT（fine-grained，仅该仓库 · Contents RW · 可 revoke）
→ 加密存腾讯文档 → 用户每次会话给**解密串** → 当场解密使用 → 会话结束即忘。

## 命令
```bash
tools/secret-man.py add  --project <名> --pass <解密串> --token <PAT>
tools/secret-man.py get  --project <名> --pass <解密串>      # 默认不打印明文
tools/secret-man.py list                                     # 不需口令
tools/secret-man.py push --project <名> --pass <解密串>      # 解密后直接推送
```

## 算法与校验
AES-256-GCM + Scrypt(n=2^14)：错误口令 / 篡改密文 → **均拒绝解密**。
`add` 后自动回读 + 解密校验，两项都 True 才算成功。

## ★安全边界★
| | 规则 |
|---|---|
| passphrase | 只从 `--pass` / `YBPP_PASS` 读，**不落盘、不写记忆** |
| PAT 明文 | 只在内存，**默认不打印**（`--show` 仅排错） |
| ✅ 可存 | fine-grained PAT（单仓库 / ≤90d / 可 revoke） |
| ❌ 绝不存 | **SSH 私钥**（丢一个＝所有仓库，不可逆）、账号密码、长期 classic token |

## 三个必须想清楚的
1. **防谁**：防得住文档泄露，**防不住我**（用就得解密，明文进沙盒内存）
   → 这是信任边界问题，不是技术问题
2. **解密串归谁**：用户每次口述（用完即弃）/ 写进记忆（与密文同处一地）/ 只存本地（我解不开，纯备份）
3. **单点故障**：M002 记过腾讯文档授权中途失效（400006）
   → **本地必须留明文备份**，否则授权一失效就永久失去访问

## 坑
CLI 的 `--base64-markdown` 值 ＝ base64(要存的内容)。
**不要二次编码**（曾因此导致"回读一致=False、解密失败"）。
