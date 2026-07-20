---
name: "publish-agent-skill"
description: "排版发布技能——格式化文案并自动发布到知乎/微博/贴吧"
---

# publish-agent-skill — 三平台自动发布技能

## 适配 Agent
- `publish-agent`（排版发布助手）

## 功能
接收三平台文案，格式化排版后自动发布到知乎（Playwright）/ 微博（agent-browser）/ 贴吧（agent-browser）。

## 输入/输出

```typescript
interface PublishInput {
  zhihu?: { title: string; body: string; };
  weibo?: { content: string; };
  tieba?: { title: string; content: string; };
  targetPlatforms?: string[];  // 默认 ["zhihu", "weibo", "tieba"]
}

interface PublishResult {
  results: Array<{
    platform: string;
    success: boolean;
    url?: string;
    error?: string;
  }>;
}
```

## 发布流程

| 平台 | 方式 | 依赖 |
|:----:|:----|:----|
| 知乎 | Playwright 浏览器自动化 | `cookies_zhihu.json` + `browser_publish.js` |
| 微博 | agent-browser CLI | `~/.agent-browser/weibo.json` |
| 贴吧 | agent-browser CLI | `~/.agent-browser/tieba.json` |

## 文件
- `formatter.py` — 三平台排版格式化
- `publisher.py` — 全自动发布调度器
- `browser_publish.js` — 知乎 Playwright 发布引擎
- `data/cookies_zhihu.json` — 知乎登录态
