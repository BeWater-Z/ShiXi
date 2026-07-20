# 🔑 首次设置指南：登录一次，永久自动

> 你只需要做一次，之后全部自动。

---

## 🚀 一键设置（推荐）

在 WSL 终端中运行：

```bash
cd ~/.openclaw/workspace/publish-agent
bash scripts/one_time_login.sh zhihu
```

会自动：
1. 设置 `DISPLAY=:0`（修复 WSLg 显示）
2. 打开知乎登录页面
3. 你在弹出的 Chrome 窗口中手动输入账号密码登录
4. 登录成功自动保存 Cookie → 以后全部自动发布

---

## 🔧 如果看不到浏览器窗口（WSLg 问题）

### 方法 1：刷新 WSLg
```bash
# 在 PowerShell (管理员) 中运行：
wsl --shutdown
# 重新打开 WSL 终端
```

### 方法 2：用 Windows Chrome + 脚本导出 Cookie
1. 在 Windows 上用 Chrome/Firefox 打开 `https://www.zhihu.com` 并登录
2. 按 F12 → Application → Cookies → 右键导出
3. 保存文件到 WSL: `publish-agent/data/cookies_zhihu.json`

### 方法 3：用 Playwright 脚本登录（推荐）
```bash
cd ~/.openclaw/workspace/publish-agent
# 启动浏览器（会自动弹出窗口或提示）
DISPLAY=:0 node scripts/browser_engine.js login '{"platform":"zhihu"}'
```

---

## ✅ 验证登录是否成功

```bash
cd ~/.openclaw/workspace/publish-agent

# 检查 Cookie 文件
ls -la data/cookies_zhihu.json

# 验证 Cookie 是否有效
DISPLAY=:0 node scripts/browser_engine.js check_login '{"platform":"zhihu"}'
```

---

## 🤖 登录完成后

之后运行采集→生成→发布一条指令：

```
采集今天的热点，生成小红书笔记，发布到知乎
```

全程自动，不需要你再操作任何东西 ✅
