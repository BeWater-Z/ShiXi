# API 接口文档 — 内容创作自动化流水线 Skill 接口定义

> 版本：1.0 | 更新：2026-07-20 | 项目：OpenClaw 多智能体内容创作自动化流水线

---

## 目录

1. [流水线架构总览](#1-流水线架构总览)
2. [接口规范说明](#2-接口规范说明)
3. [Skill A：crawl-agent-skill — 热点采集接口](#3-skill-acrawl-agent-skill--热点采集接口)
4. [Skill B：write-agent-skill — 文案生成接口](#4-skill-bwrite-agent-skill--文案生成接口)
5. [Skill C：publish-agent-skill — 排版发布接口](#5-skill-cpublish-agent-skill--排版发布接口)
6. [内部数据流转协议](#6-内部数据流转协议)
7. [异常处理规范](#7-异常处理规范)
8. [附录：OpenClaw Agent 通信框架](#8-附录openclaw-agent-通信框架)

---

## 1. 流水线架构总览

```
┌─────────────────────────────────────────────────────────────────┐
│                    用户指令入口                                   │
│  "采集今天热点并生成内容发布到知乎"                                │
└─────────────────────┬───────────────────────────────────────────┘
                      │
                      ▼
┌─────────────────────────────────────────────────────────────────┐
│  main-agent（全局总指挥）                                         │
│  路由分发 → 串行调度 → 汇总交付                                  │
└──────────┬──────────────────────────────────┬───────────────────┘
           │ ① trigger                        │ ④ return
           ▼                                  ▼
    ┌──────────────┐                  ┌──────────────────┐
    │  crawl-agent  │  ② pass data    │  write-agent     │
    │  热点采集     │ ──────────────► │  文案生成        │
    │  (Python)     │                 │  (DeepSeek LLM)  │
    └──────────────┘                 └────────┬─────────┘
                                              │ ③ pass articles
                                              ▼
                                      ┌──────────────────┐
                                      │  publish-agent   │
                                      │  排版发布        │
                                      │  (Playwright JS) │
                                      └──────────────────┘
```

**通信方式**：主Agent（main）通过 **文件系统 + 内存传递** 在子Agent间流转数据。子Agent之间不直接通信。

---

## 2. 接口规范说明

### 2.1 通用约定

| 项目 | 规范 |
|------|------|
| 数据交换格式 | JSON（UTF-8 无 BOM，`ensure_ascii=False`） |
| 时间戳格式 | `YYYY-MM-DD HH:MM:SS`（北京时间） |
| 文件编码 | UTF-8 |
| 字段命名 | snake_case |
| 重试策略 | 最多 3 次，指数退避（base 2s） |
| 超时设置 | API 调用 60s / 爬虫请求 15s / 浏览器操作 120s |

### 2.2 流水线间数据流转

```
用户指令
    │
    ▼
crawl-agent ──► output/news_result.json ──► write-agent 读取
                                                     │
                                                     ▼
              write-agent ──► outputs/articles_*/ ──► publish-agent 读取
                                                     │
                                                     ▼
              publish-agent ──► data/system_log.txt + 截图
```

---

## 3. Skill A：crawl-agent-skill — 热点采集接口

### 3.1 接口概述

从新华网、人民网、澎湃新闻等平台采集 15 条最新热点，清洗后输出结构化 JSON。

### 3.2 CLI 入口

```bash
python3 spider.py "<平台名称>"
# 示例：python3 spider.py "澎湃新闻"
```

### 3.3 输入参数

| 参数 | 类型 | 必填 | 说明 | 可选值 |
|------|------|:----:|------|--------|
| `platform` | `string` | ✅ | 目标新闻平台 | `新华网` / `人民网` / `澎湃新闻` / `腾讯新闻` / `百度热搜` / `今日头条` / `网易新闻` / `央视新闻` / `新浪新闻` |

### 3.4 内部接口：爬取器 selectors 配置

```python
PLATFORM_CONFIGS = {
    "澎湃新闻": {
        "list_url": "https://www.thepaper.cn/",
        "list_selector": "a[href*='newsDetail']",
        "article_selector": ".newscontent, .content, article",
        "type": "html_list"
    },
    "新华网": {
        "list_url": "http://www.news.cn/",
        "list_selector": "a[href*='news'], a[href*='xinhua']",
        "article_selector": ".main, article, .content",
        "type": "html_list"
    },
    "人民网": {
        "list_url": "http://www.people.com.cn/",
        "list_selector": "a[href*='n1'], a[href*='people']",
        "article_selector": ".rm_txt_con, article, .content",
        "type": "html_list"
    },
    "百度热搜": {
        "hot_url": "https://top.baidu.com/board?tab=realtime",
        "type": "baidu_hot"
    },
    "腾讯新闻": {
        "hot_api": "https://i.news.qq.com/gw/event/pc_hot_ranking_list",
        "type": "api_json",
        "article_url_key": "url",
        "title_key": "title"
    }
}
```

平台类型支持：
- `html_list`：从 HTML 列表页解析链接 → 逐篇爬取详情
- `api_json`：直接调用新闻源 JSON API
- `baidu_hot`：百度热搜专用爬取器
- `cctv`：央视新闻专用爬取器

### 3.5 输出 Schema — `output/news_result.json`

```json
{
  "platform": "string           // 新闻平台名称",
  "crawl_time": "string         // 爬取时间，格式：YYYY-MM-DD HH:MM:SS",
  "total_count": "number        // 热点条数（=15）",
  "news_list": [
    {
      "title": "string          // 新闻标题",
      "source_url": "string     // 原文链接",
      "pure_content": "string   // 清洗后的纯净正文",
      "abstract": "string       // 前 200 字摘要",
      "source": "string         // 来源平台名",
      "url": "string            // 原文链接（与 source_url 冗余，兼容 write-agent）",
      "full_text": "string      // 完整正文（与 pure_content 冗余）",
      "publish_time": "string   // 发布时间",
      "category": "string       // 自动分类：military | tech | entertainment | finance | sports | other"
    }
  ]
}
```

### 3.6 分类推断引擎

由 `CATEGORY_KEYWORDS` 映射表按关键词匹配打分，取最高分分类：

| 分类 | 示例关键词 |
|------|-----------|
| `military` | 军事、国防、解放军、航天、神舟、导弹、航母、外交部 |
| `tech` | 科技、AI、人工智能、芯片、5G、手机、华为、小米、大模型 |
| `entertainment` | 明星、电影、电视剧、票房、综艺、演唱会、娱乐圈 |
| `finance` | 财经、股市、基金、房价、GDP、新能源、比亚迪、特斯拉、降价 |
| `sports` | 体育、奥运、足球、NBA、世界杯、冠军 |
| `other` | （无匹配时的默认值） |

### 3.7 HTML 清洗规则

```
移除元素清单：
├── <script>, <style>, <iframe>, <noscript>, <nav>
├── 任何含 class/id 含 ad, banner, sidebar, comment, recommend,
│   related, popup, modal, footer, header, cookie, toast 的元素
├── 纯数字/时间戳文本（长度 < 6）
├── 含"广告"/"推广"/"赞助"的段落
└── 最终保留：<p>, <h1~h6>, <li>, <div> 中的纯文本
```

### 3.8 正文提取优先级

```
① 平台配置的 article_selector
② 通用选择器: article > .article-content > .content >
   [class*="article_detail"] > .post-content > .main-content > main
③ 全 HTML 清洗降级
```

---

## 4. Skill B：write-agent-skill — 文案生成接口

### 4.1 接口概述

接收热点条目，调用 DeepSeek API 为知乎、微博、贴吧三平台生成风格自适应文案，经敏感词过滤后交付。

### 4.2 CLI 入口

**单热点批量生成（推荐）：**
```bash
python3 batch_generate.py <hot_list.json>
# 示例：python3 batch_generate.py ../crawl-agent/output/news_result.json
```

**单条单平台调试：**
```bash
python3 llm_skill.py <hot_item.json> <platform>
# 示例：python3 llm_skill.py hot_item.json zhihu
# platform 可选：zhihu | weibo | tieba
```

### 4.3 DeepSeek API 调用接口

```python
POST https://api.deepseek.com/v1/chat/completions
Authorization: Bearer {DEEPSEEK_API_KEY}
Content-Type: application/json

{
  "model": "deepseek-chat",
  "messages": [
    {"role": "system", "content": "{platform_prompt_template}"},
    {"role": "user", "content": "{hot_item_json}"}
  ],
  "temperature": 0.7,
  "max_tokens": 4096
}
```

| 参数 | 说明 |
|------|------|
| `temperature` | 创造力温度，固定 0.7 |
| `max_tokens` | 最大输出 Token，固定 4096 |
| `model` | `deepseek-chat`（DeepSeek 官方模型名） |
| 重试策略 | 最多 3 次，指数退避 2s/4s/8s |

### 4.4 Prompt 模板接口

Prompt 模板存放在 `write-agent/prompts/` 目录：

| 文件 | 平台 | 写作风格 |
|------|:----:|:--------:|
| `prompt_zhihu.md` | 知乎 | 分析体：开头设问 → 分点论述 → 数据支撑 → 总结 |
| `prompt_weibo.md` | 微博 | 短讯体：简洁有力 → 话题标签 → 金句收尾 |
| `prompt_tieba.md` | 贴吧 | 论坛体：接地气 → 观点鲜明 → 互动引导 |

**Prompt 注入变量：** 将 `hot_item` 整个 JSON 对象作为 user message 传入，由 DeepSeek 根据模板指令生成。

### 4.5 输入 Schema — `hot_item`

```typescript
interface HotItem {
  hot_title: string;       // 热点标题（必填）
  hot_summary?: string;    // 热点摘要
  hot_source?: string;     // 来源平台
  crawled_at?: string;     // 采集时间
  full_text?: string;      // 完整正文
  url?: string;            // 原文链接
  category?: string;       // 分类（用于风格自适应）
}
```

**字段兼容映射：** `batch_generate.py` 自动兼容 crawl-agent 产出的字段命名。

### 4.6 输出 Schema — `article.json`

单平台输出结构：

```json
{
  "schema_version": "1.0",
  "article_id": "YYYYMMDD_platform_8位hash",
  "title": "string           // 生成的文章标题",
  "platform": "zhihu|weibo|tieba",
  "source_hot": {
    "title": "string        // 原始热点标题",
    "source": "string       // 热点来源",
    "crawled_at": "string   // 采集时间"
  },
  "content": {
    "title": "string        // DeepSeek 生成的小标题",
    "content": "string      // 主文案正文",
    "tags": ["string"]      // 话题标签（仅知乎/微博有）
  },
  "word_count": "number     // 总字数",
  "sensitive_check": {
    "passed": "boolean      // 敏感词是否通过",
    "filtered_words": ["string"],  // 命中的敏感词列表
    "checked_at": "string   // 检查时间"
  },
  "delivery": {
    "generated_by": "write-agent",
    "model": "deepseek-chat",
    "generated_at": "string // 生成时间"
  }
}
```

### 4.7 敏感词过滤接口

```python
class SensitiveFilter:
    def __init__(self, words_file: str): ...
    def check(self, text: str) -> dict:
        """
        返回:
        {
          "passed": bool,          // true=通过, false=命中
          "matched": [str],        // 命中的敏感词列表
          "filtered_text": str     // 替换后的文本（敏感词 → ****）
        }
        """
```

- 词库文件：`write-agent/sensitive_words.txt`（每行一个词）
- 策略：匹配到即替换为 `*`（等长遮盖），不阻断流程
- 结果标记：即使通过替换修复，`sensitive_check.passed` 仍反映原始检查结果

### 4.8 三平台写作规范

| 平台 | 风格自适应 | 字数 | 关键要素 |
|:----:|:----------|:---:|:---------|
| 知乎 | 严肃/轻松视话题而定 | 500-800 | 设问开头、分点论述、数据加粗、引用标注 |
| 微博 | 短讯体 | 300-500 | 抓眼球开头、话题标签、金句结尾 |
| 贴吧 | 论坛体 | 200-500 | 接地气口语、观点鲜明、引导回复 |

**风格自适应规则**（根据 `category` 字段自动切换）：

| 热点分类 | 写作风格 |
|----------|---------|
| `military` | 严肃克制，理性分析，措辞严谨 |
| `entertainment` | 轻松活泼，可用 emoji，口语化 |
| `tech` | 专业但不晦涩，带干货分析 |
| `finance` | 数据说话，冷静分析 |
| `sports` | 热血生动，比赛场景描述 |
| `other` | 自然随性，像朋友聊天 |

### 4.9 输出交付路径

```
逐文件交付：
  ~/project/outputs/articles_YYYYMMDD_HHMM/
    ├── 20260720_zhihu_abc12345.json
    ├── 20260720_weibo_def67890.json
    └── 20260720_tieba_ghi13579.json
```

---

## 5. Skill C：publish-agent-skill — 排版发布接口

### 5.1 接口概述

接收三平台文案，格式化排版后自动发布到知乎（Playwright）/ 微博（agent-browser）/ 贴吧（agent-browser）。

### 5.2 CLI 入口

```bash
# 浏览器发布引擎（Node.js）
node scripts/browser_publish.js <platform> "<content>" "[title]"

# 首次登录（仅需一次）
bash scripts/one_time_login.sh

# 全自动发布调度（Python）
python3 workers/publisher.py
```

### 5.3 输入 Schema — `PublishInput`

```typescript
interface PublishInput {
  zhihu?: {
    title: string;       // 知乎文章标题
    body: string;        // 知乎正文（Markdown 格式）
  };
  weibo?: {
    content: string;     // 微博正文（含话题标签）
  };
  tieba?: {
    title: string;       // 贴吧帖子标题
    content: string;     // 贴吧正文
  };
  targetPlatforms?: string[];  // 默认 ["zhihu", "weibo", "tieba"]
}
```

### 5.4 输出 Schema — `PublishResult`

```typescript
interface PublishResult {
  results: Array<{
    platform: string;       // "zhihu" | "weibo" | "tieba"
    success: boolean;       // 是否发布成功
    url?: string;           // 发布后的 URL（仅知乎有）
    screenshot?: string;    // 发布截图路径
    error?: string;         // 失败原因
    retryCount?: number;    // 实际重试次数
  }>;
  totalTime: number;        // 总耗时（ms）
  timestamp: string;        // 完成时间
}
```

### 5.5 发布引擎接口 — `browser_publish.js`

```bash
# 命令行调用
node scripts/browser_publish.js <platform> "<正文>" "[标题]"

# 参数说明
#   platform: zhihu | weibo | tieba  （必填）
#   content:  待发布的正文内容       （必填）
#   title:    文章标题               （知乎/贴吧必填，微博可选）
```

**返回格式：** stdout 末尾打印 `---RESULT---` 分隔线，之后输出 JSON：

```json
{
  "success": true,
  "editorFound": true,
  "publishClicked": true,
  "screenshot": "data/screenshots/zhihu_done_1234567890.png",
  "url": "https://zhuanlan.zhihu.com/p/12345678"
}
```

### 5.6 各平台发布流程

#### 知乎（Playwright 自动化）

| 步骤 | 操作 | 超时 |
|:----:|------|:----:|
| 1 | 验证登录态（加载 `cookies_zhihu.json`） | 20s |
| 2 | 导航到 `https://zhuanlan.zhihu.com/write` | 20s |
| 3 | 等待 `[contenteditable]` / `[role="textbox"]` 编辑器就绪 | 20s（循环检测 10 次 × 2s） |
| 4 | `keyboard.type` 分批输入标题（50 char/chunk） | — |
| 5 | `keyboard.type` 分批输入正文（50 char/chunk, delay 15ms） | — |
| 6 | 定位 "发布" 按钮 → hover → click（失败则 force click） | 16s（循环检测 8 次 × 2s） |
| 7 | 截图存档，保存最新 Cookie | — |

**瓶颈定位：**
```
📝 直接导航到专栏编辑器...
⏳ 等待编辑器... (1/10)
✅ 找到 N 个编辑元素
✅ 标题已填写
📝 键盘输入正文 (xxx字)...
✅ 正文已键盘输入
🔍 查找发布按钮...
✅ 找到"发布"按钮
🚀 已点击发布！
📍 发布后URL: https://zhuanlan.zhihu.com/p/xxxx
```

#### 微博（agent-browser CLI）

| 步骤 | 操作 |
|:----:|------|
| 1 | `agent-browser state load ~/.agent-browser/weibo.json` |
| 2 | `agent-browser open https://weibo.com --headed` |
| 3 | 点击输入框 `agent-browser click @e33` |
| 4 | 逐行 `keyboard.type` 输入内容 |
| 5 | 点击发送 `agent-browser click @e35` |

#### 贴吧（agent-browser CLI）

| 步骤 | 操作 |
|:----:|------|
| 1 | `agent-browser state load ~/.agent-browser/tieba.json` |
| 2 | 导航到目标吧：`https://tieba.baidu.com/f?kw=人工智能` |
| 3 | 点击发贴按钮 |
| 4 | 输入标题（截断 80 字）、正文（截断 200 字/行） |
| 5 | 点击发布 |

### 5.7 排版格式化接口 — `formatter.py`

```python
def format_zhihu(text: str) -> str:
    """知乎：### 标题、加粗数字/百分比、引用冒号句"""

def format_weibo(text: str) -> str:
    """微博：去 Markdown、压缩空格、末尾补话题标签"""

def format_tieba(text: str) -> str:
    """贴吧：去 Markdown、去标题标记、紧凑"""

def format_all(articles: dict) -> dict:
    """
    输入: { "zhihu": str, "weibo": str, "tieba": str }
    输出: { "zhihu_formatted": str, "weibo_formatted": str, "tieba_formatted": str }
    """
```

**知乎格式化具体规则：**
- `##` / `###` → 保留层级标题
- `XXX表示/指出/认为` → 转换为引用块 `> XXX`
- `- ` / `* ` 开头 → 保留列表
- `XX%` / `XX亿` / `XX万` → 自动加粗 `**XX%**`
- 其余文本保留原样

**微博格式化具体规则：**
- 移除所有 `**` `##` `###` Markdown 标记
- 多空格压缩为单空格
- 末尾不含 `#话题#` 时自动追加 `#热点资讯`

**贴吧格式化具体规则：**
- 移除所有 `**` `##` `###` 标记
- 去除空行
- 紧凑输出

### 5.8 全自动发布调度器 — `publisher.py`

```python
def auto_publish_zhihu(title: str, body: str, retry: int = 3) -> dict:
    """自动发布到知乎，失败重试 retry 次"""

def auto_publish_weibo(content: str, retry: int = 3) -> dict:
    """自动发布到微博"""

def auto_publish_tieba(content: str, title: str = "", retry: int = 3) -> dict:
    """自动发布到贴吧"""

def auto_publish_all(articles: dict, target_platforms: list = None) -> dict:
    """
    全自动发布到指定平台
    articles: { "zhihu": str, "weibo": str, "tieba": str }
    target_platforms: 默认 ["zhihu", "weibo", "tieba"]
    返回: { results: [...], totalTime: int, timestamp: str }
    """
```

### 5.9 登录态管理

| 平台 | Cookie 路径 | 过期处理 |
|:----:|-----------|---------|
| 知乎 | `data/cookies_zhihu.json` | 登录页检测 → 提示"Cookie 已过期" |
| 微博 | `~/.agent-browser/weibo.json` | agent-browser 自动处理 |
| 贴吧 | `~/.agent-browser/tieba.json` | agent-browser 自动处理 |

**首次登录（一次性）：**
```bash
# 知乎登录
node scripts/browser_engine.js login '{"platform":"zhihu"}'

# 或使用一键登录脚本
bash scripts/one_time_login.sh
```

### 5.10 日志系统

日志文件：`data/system_log.txt`

```
[2026-07-20 09:15:23] [zhihu] [SUCCESS] 第1次成功: https://zhuanlan.zhihu.com/p/12345678
[2026-07-20 09:16:45] [weibo] [SUCCESS] 微博发布成功
[2026-07-20 09:18:12] [ALL] [DONE] 全自动发布完成，耗时170234ms
```

---

## 6. 内部数据流转协议

### 6.1 流水线全链路数据流

```
crawl-agent                                write-agent
┌──────────────┐    文件系统传递     ┌──────────────────┐
│ news_result.json │ ───────────────► │ 读取 → 随机抽1条  │
│ {               │                  │  → 三平台生成文案   │
│  news_list: [   │                  │  → 写入 article.json │
│   {title,url,   │                  │  → 并行交付3个文件   │
│    full_text,   │                  └────────┬─────────┘
│    category}]   │                           │
└──────────────┘                              │ 文件系统传递
                                              ▼
                                     ┌──────────────────┐
                                     │ publish-agent     │
                                     │ 读取 article.json  │
                                     │ → format_all()    │
                                     │ → auto_publish_   │
                                     │   all()           │
                                     └──────────────────┘
```

### 6.2 字段映射兼容表

| crawl-agent 产出字段 | write-agent 接收字段 | 映射逻辑 |
|---------------------|---------------------|---------|
| `title` | `hot_title` | 直接映射 |
| `abstract` | `hot_summary` | `item.get("abstract")` 或 `item.get("hot_summary")` |
| `source` | `hot_source` | 直接映射 |
| `publish_time` | `crawled_at` | 兼容两者 |
| `full_text` | `full_text` | 直接映射 |
| `url` | `url` | 直接映射 |

### 6.3 文件路径协议

```
crawl-agent/
  output/news_result.json              ← crawl-agent 产出

write-agent/
  outputs/articles_YYYYMMDD_HHMM/     ← write-agent 产出
    ├── YYYYMMDD_zhihu_8hash.json      ← 知乎文案
    ├── YYYYMMDD_weibo_8hash.json      ← 微博文案
    └── YYYYMMDD_tieba_8hash.json      ← 贴吧文案

publish-agent/
  data/
    ├── cookies_zhihu.json             ← 知乎 Cookie（登录态）
    ├── cookies_weibo.json             ← 微博 Cookie
    ├── cookies_tieba.json             ← 贴吧 Cookie
    ├── screenshots/                   ← 发布截图
    └── system_log.txt                 ← 发布日志
```

---

## 7. 异常处理规范

### 7.1 重试策略总表

| 环节 | 异常类型 | 重试次数 | 重试间隔 | 兜底策略 |
|:----:|---------|:-------:|:--------:|---------|
| 热点采集 | HTTP 请求失败 | 0 | — | 降级为搜索引擎抓取 |
| 热点采集 | 结果 < 15 条 | 0 | — | 搜索引擎补充 |
| 文案生成 | DeepSeek API 失败 | 3 | 2s/4s/8s 指数退避 | 标记错误状态 |
| 文案生成 | 敏感词命中 | 0（直接替换） | — | 替换为 `****` |
| 文案生成 | JSON 解析失败 | 0 | — | 将原始文本包入 `{content: raw}` |
| 发布（三平台） | 发布失败 | 3 | 3s 固定间隔 | 记录失败日志 + 截图 |
| 发布 | Cookie 过期 | 0 | — | 返回提示"请重新登录" |
| 发布 | 浏览器超时 | 最多 3 次 | 3s | 标记失败 |

### 7.2 错误响应格式

所有模块的异常输出遵循统一格式：

```json
{
  "status": "error",
  "error": "人类可读的错误描述",
  "error_type": "api_error | network_error | auth_error | parser_error | timeout_error",
  "detail": "可选的技术细节（仅日志，不输出到用户）",
  "fallback_applied": "true | false"
}
```

### 7.3 错误传递

```
crawl-agent 报错 → 在当次对话提示"⚠️ [站点名] 反爬拦截，请稍后重试"
write-agent 报错 → article.json 中 status = "error"，不阻断其他平台
publish-agent 报错 → 记录 system_log.txt + 截图，继续下一平台，最终汇总上报 mainAgent
```

---

## 8. 附录：OpenClaw Agent 通信框架

### 8.1 Agent 角色

| Agent ID | 名称 | 工具权限 | 输出路径 |
|----------|------|---------|---------|
| `main-agent` | 全局总指挥 | 全部工具 | 直接回复用户 |
| `crawl-agent` | 热点采集助手 | `web_fetch`, requests | `output/news_result.json` |
| `write-agent` | 文案生成助手 | `exec`（运行 Python） | `outputs/articles_*/` |
| `publish-agent` | 排版发布助手 | `exec`（运行 Node.js/Python） | `data/system_log.txt` + 截图 |

### 8.2 Agent 配置文件

每个 Agent 包含以下核心配置：

| 文件 | 用途 |
|------|------|
| `SOUL.md` | 核心业务指令，定义输入识别、处理流程、输出规则 |
| `IDENTITY.md` | 身份名片 |
| `AGENTS.md` | 流水线配置、技能绑定 |
| `TOOLS.md` | 工具权限 |
| `USER.md` | 用户画像 |
| `HEARTBEAT.md` | 心跳模板 |

### 8.3 环境依赖

| 依赖 | 版本要求 | 用途 |
|------|:--------:|------|
| Python | ≥ 3.10 | crawl-agent 爬虫 + write-agent 文案生成 |
| Node.js | ≥ 18 | publish-agent 浏览器引擎 |
| Playwright | 最新 | 知乎发布浏览器自动化 |
| agent-browser | 最新 | 微博/贴吧发布 CLI |
| DeepSeek API | — | 文案生成 LLM 后端 |
| Xvfb | :99 / 1920×1080 | 无头显示虚拟屏幕 |

### 8.4 环境变量

| 变量名 | 用途 | 来源 |
|--------|------|------|
| `DEEPSEEK_API_KEY` | DeepSeek API 密钥 | OpenClaw auth store 或环境变量 |

---

> **文档结束** | 如需补充或修订，请更新本文件并同步修改 `AGENTS.md` 中对应的接口描述。
