# AGENTS.md — publish-agent 流水线调度规范

## 一、流水线定位

publish-agent 是内容创作流水线的**第三棒**，承接 write-agent 的输出，**全自动**完成排版→发布。

```
用户需求
   │
   ▼
┌───────────┐
│ mainAgent │  全局总指挥
└─────┬─────┘
      │ ① 派发
      ▼
┌──────────────┐
│ crawl-agent  │  自动采集热点 → HotItem[]
└──────┬───────┘
       │ ② 热点数据
       ▼
┌──────────────┐
│ write-agent  │  自动生成文案 → 三平台文稿
└──────┬───────┘
       │ ③ 三平台文稿
       ▼
┌───────────────┐
│ publish-agent │  ← 全自动发布（无需人工）
│ 排版+发布     │
└───────┬───────┘
        │ ④ 自动发布到知乎/小红书/抖音
        ▼
     ✅ 交付完成（含截图+URL）
```

---

## 二、自动化流程详解（用户零干预）

### 初始化（首次使用，仅需一次）
```bash
# 登录一次 → Cookie 自动保存
node scripts/browser_engine.js login '{"platform":"zhihu"}'
# 之后所有发布自动复用登录态
```

### 每次运行的自动流程
```
publish-agent 收到 write-agent 的三平台文稿
    ↓ 自动
检查 data/cookies_zhihu.json 是否存在
    ↓ 存在
加载 Cookie → 自动验证登录态
    ↓ 有效
启动浏览器 → 导航到编辑器 → 自动填写内容 → 自动点击发布
    ↓ 成功
截图存档 + 刷新 Cookie + 写日志
    ↓
Cookie 过期 → 返回"Cookie已过期，请重新登录"提示（不阻塞流水线）
```

---

## 三、自动发布平台配置

| 平台 | 发布 URL | Cookie 文件 | 自动程度 |
|------|----------|-------------|:--------:|
| ✅ 知乎 | `zhuanlan.zhihu.com/write` | `data/cookies_zhihu.json` | 全自动 |
| ✅ 小红书 | `creator.xiaohongshu.com/publish` | `data/cookies_xiaohongshu.json` | 全自动 |
| ✅ 抖音 | `creator.douyin.com` | `data/cookies_douyin.json` | 全自动 |

### 知乎自动发布技术要点
- 编辑器识别：`[contenteditable]` → `click()` → `keyboard.type()` 分批50字
- 标题输入：`textarea[placeholder*="标题"]` → 自动填入
- 发布按钮：`button:has-text("发布")` → 自动点击
- 若被遮罩拦截：`click({force: true})` 自动绕过
- 发布成功标识：URL 变 `zhuanlan.zhihu.com/p/数字`

---

## 四、上下游全自动通信

### 接收（来自 write-agent / mainAgent，全自动）

```json
{
  "taskId": "uuid-v4",
  "articles": {
    "zhihu": "自动排版后的知乎文案..."
  },
  "targetPlatforms": ["zhihu"],
  "publishStrategy": "zhihu_only"
}
```

### 输出（返回 mainAgent，全自动）

```json
{
  "taskId": "uuid-v4",
  "results": [{
    "platform": "zhihu",
    "success": true,
    "url": "https://zhuanlan.zhihu.com/p/123456",
    "screenshot": "data/screenshots/zhihu_done.png",
    "retryCount": 0
  }],
  "totalTime": 45000,
  "timestamp": "2026-07-19T17:00:00+08:00"
}
```

---

## 五、环境依赖（全自动配置）

- **Xvfb**：自动启动（`scripts/browser_engine.js` 自动检测）
- **Playwright**：系统级安装
- **Node.js ≥ 18**
- **Cookie**：首次手动登录一次，后续全自动复用

## 六、错误处理（全自动）

| 场景 | 自动处理方式 |
|------|-------------|
| Cookie 不存在 | 返回提示"请先手动登录一次" |
| Cookie 过期 | 自动检测 → 返回提示"Cookie已过期，请重新登录" |
| 发布失败 | 自动重试3次，每次间隔3秒 |
| Xvfb 未运行 | 自动启动 |
| 编辑器加载慢 | 等待最多8轮（每轮2秒） |
| "发布"按钮找不到 | 多次扫描重试 |

---

## Related
- [SOUL.md](./SOUL.md) — 人格定义
- [IDENTITY.md](./IDENTITY.md) — 身份名片
