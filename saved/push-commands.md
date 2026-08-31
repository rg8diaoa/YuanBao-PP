# V002 · 回推命令集

## Bot 侧（推荐）
```bash
git rev-parse HEAD            # 先回基线，元宝按此生成 patch
git apply update-YYYYMMDD.patch
git add -A
git commit -m "memory: <描述>"
git push origin <分支>
```

## 用户本地（保底）
```bash
git checkout -b memory-update
git apply your.patch
git add . && git commit -m "memory: <描述>"
git push origin memory-update
```

## 注意
- 补丁文件用**英文短名**（避中文路径编码问题）
- apply 前保持 `git status` 干净
- 冲突 → 让元宝重出（提供新 HEAD）
