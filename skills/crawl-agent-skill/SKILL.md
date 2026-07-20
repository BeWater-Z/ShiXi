---
name: "crawl-agent-skill"
description: "热点采集技能——从新华网/人民网/澎湃新闻爬取15条最新热点，清洗后输出结构化JSON"
---

# crawl-agent-skill — 热点采集技能

## 适配 Agent
- `crawl-agent`（热点采集助手）

## 功能
从新华网、人民网、澎湃新闻等权威新闻平台爬取15条最新热点资讯，清洗去重后输出结构化JSON。

## 数据源

| 数据源 | 接口说明 | 默认启用 |
|--------|----------|:--------:|
| 新华网热榜 | 新华网首页新闻列表 | ✅ |
| 人民网热榜 | 人民网首页新闻列表 | ✅ |
| 澎湃新闻热榜 | 澎湃新闻首页新闻列表 | ✅ |

## 输入/输出

```typescript
interface CrawlInput {
  platform: string;     // "新华网" | "人民网" | "澎湃新闻"
}

interface CrawlOutput {
  platform: string;
  crawl_time: string;
  total_count: number;
  news_list: NewsItem[];
}

interface NewsItem {
  title: string;
  source_url: string;
  pure_content: string;
  abstract: string;
  source: string;
  url: string;
  full_text: string;
  publish_time: string;
  category: string;
}
```

## 工作流
1. 接收目标平台名称
2. HTTP请求获取页面内容
3. 清洗：移除广告、导航栏、侧边栏、评论区
4. 提取标题、链接、正文
5. 去重、热度排序
6. 输出JSON到 `output/news_result.json`
