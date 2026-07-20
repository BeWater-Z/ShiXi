---
name: "zhihu-publish-skill"
description: "知乎内容发布技能，通过Playwright浏览器自动化发布专栏文章"
---

# SKILL.md — 知乎内容发布技能

## 技能基本信息
- **技能名称：** zhihu-publish-skill
- **中文名称：** 知乎内容发布技能
- **版本：** 1.0.0
- **适用场景：** 将排版格式化后的内容通过浏览器自动化发布到知乎专栏
- **适配 Agent：** `publish-agent`（排版发布智能体）

---

## 技能描述

本技能负责将排版格式化后的内容通过浏览器**全自动**发布到知乎专栏。作为 publish-agent 的核心技能之一，与 format-skill 配合完成"排版→发布"链路，实现从内容生成到知乎发布的端到端自动化。

### 自动化原则
- 🔑 **登录一次，永久自动**：仅需首次手动登录知乎一次保存 Cookie，后续每次发布自动加载
- 🤖 **全程无人值守**：填写内容 → 点击发布 → 截图存档，全部自动完成
- 🔄 **失败自动重试**：最多重试 3 次，无需人工介入

---

## 发布流程

```
1. 检查运行环境
   ↓
2. 加载知乎 Cookie 验证登录态
   ↓ (未登录 → 返回提示引导手动登录)
3. 启动 Playwright 浏览器
   ↓
4. 导航到知乎专栏编辑器 https://zhuanlan.zhihu.com/write
   ↓
5. 填写标题（textarea[placeholder*="标题"] → keyboard.type）
   ↓
6. 填写正文（[contenteditable] → click → keyboard.type 分批输入）
   ↓
7. 定位并点击"发布"按钮
   ↓ (失败 → 重试最多3次)
8. 截图存档 → 保存最新 Cookie
   ↓
9. 输出发布结果
```

---

## 入参/出参

### 入参接口

```typescript
interface ZhihuPublishInput {
  title: string;            // 文章标题（最多100字）
  body: string;             // 文章正文（Markdown格式）
  screenshotPrefix?: string; // 截图文件名前缀
}
```

### 出参结构

```typescript
interface ZhihuPublishOutput {
  success: boolean;                 // 发布是否成功
  url?: string;                     // 发布后文章URL
  screenshot?: string;              // 截图路径
  error?: string;                   // 失败原因
  editorFound: boolean;             // 是否找到编辑器
  publishClicked: boolean;          // 是否点击了发布按钮
  retryCount: number;               // 重试次数
}
```

---

## 前置条件

### 运行环境
- Xvfb 虚拟显示运行中：`:99 / 1920×1080`
- Playwright Chromium 已安装：`/root/.cache/ms-playwright/chromium-1228/chrome-linux64/chrome`
- Node.js ≥ 18

### 登录态
- 有效的知乎 Cookie（含 `z_c0` httponly 关键字段）
- Cookie 文件路径：`data/cookies_zhihu.json`
- 知乎账号已绑定手机号（否则发布按钮灰色禁用）

---

## 技术实现

### 方案A：browser_publish.js（推荐，已验证成功）

```bash
# 有头模式
node browser_publish.js zhihu "正文内容" "标题"

# 无头模式（需 Xvfb）
DISPLAY=:99 node browser_publish.js zhihu "正文" "标题"
```

核心逻辑（`browser_publish.js` 中的 `publishZhihu` 函数）：
1. `ensureLogin(page, 'zhihu')` → 加载 Cookie → 导航首页验证
2. `page.goto('https://zhuanlan.zhihu.com/write')` → 打开专栏编辑器
3. 查找 `[contenteditable]` / `.DraftEditor-editor` / `[role="textbox"]`
4. 标题：`textarea[placeholder*="标题"]` → `click()` → `keyboard.type(title, {delay: 10})`
5. 正文：`[contenteditable]` → `click()` → `keyboard.type(content, {delay: 15})` 分批50字
6. 发布按钮：`button:has-text("发布")` 精确匹配 → `click()` 或 `click({force: true})`
7. 发布成功标识：URL 变为 `zhuanlan.zhihu.com/p/数字?just_published=1`

### 方案B：browser_engine.js（通用引擎）

```bash
# 检查登录态
node browser_engine.js check_login '{"platform":"zhihu"}'

# 验证 Cookie
node browser_engine.js verify_cookies '{"platform":"zhihu"}'

# 发布
node browser_engine.js publish '{"platform":"zhihu","title":"标题","content":"正文"}'

# 查看 Cookie 信息
node browser_engine.js cookie_info '{"platform":"zhihu"}'
```

---

## 排版规则（format-skill）

在发布前，需要对正文按知乎平台规范进行格式化：

### 知乎排版规范
| 规则 | 说明 |
|------|------|
| 标题 | `###` 三级标题 |
| 正文 | Markdown 分析体，段落分明 |
| 强调 | `**加粗**` 重点结论 |
| 引用 | `> 引用` 格式引用资料 |
| 列表 | `- ` 无序列表分点陈述 |
| 分隔 | `---` 分割线分隔不同章节 |
| 末尾 | 可加参考资料/出处链接 |

### 格式化示例

```markdown
### 一、核心发现

2026年暑期档票房突破200亿，**AI辅助创作电影**《镜中人》拿下12亿票房。

### 二、深度分析

数据显示，AI辅助电影项目平均制作周期缩短了35%，成本降低20%。

关键因素包括：
- AI 生成初稿降低了试错成本
- 人类导演把控核心创意与情感调度

> 一位制片人表示："AI能帮你省30%的预算，但省不掉观众对好故事的需求。"
```

---

## 常见问题

| 问题 | 原因 | 解决 |
|------|------|------|
| 跳转到 signin 页面 | Cookie 过期或缺少 `z_c0` | `node browser_engine.js login '{"platform":"zhihu"}'` 重新导出 Cookie |
| DraftEditor 找不到 | React 编辑器未完全加载 | 等待3-5秒，用 `evaluate` 打印所有编辑元素 |
| "发布"按钮灰色禁用 | 未绑定手机号 | 在知乎账号设置中手动绑定手机号 |
| 发布后仍在编辑页面 | 被弹窗（手机号验证）遮挡 | 关闭弹窗或绑定手机号 |
| click() 被拦截 | Modal-backdrop 遮罩 | 使用 `click({force: true})` |
| 正文过长发布失败 | 单次 keyboard.type 过长 | 分批输入，每批 50-80 字 |

---

## 依赖

- Playwright（`openclaw` 内置依赖）：`/usr/lib/node_modules/openclaw/node_modules/playwright-core`
- 浏览器：Chromium 1228
- 数据目录：`data/`
  - `cookies_zhihu.json` — 知乎登录态
  - `screenshots/` — 发布截图

---

## 示例

### 发布一条知乎文章

```json
{
  "title": "2026暑期档破200亿：AI电影不是狼来了，是导演们该换剧本了",
  "body": "## 一、200亿票房背后，AI不是来砸饭碗的\n\n2026年暑期档总票房突破200亿...",
  "screenshotPrefix": "zhihu_ai_film"
}
```

输出：
```json
{
  "success": true,
  "url": "https://zhuanlan.zhihu.com/p/2062181763716330723",
  "screenshot": "data/screenshots/zhihu_ai_film_done.png",
  "editorFound": true,
  "publishClicked": true,
  "retryCount": 0
}
```
