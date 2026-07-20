# TOOLS.md — 热点采集 Agent 工具权限配置

## 权限级别
- Level 1 受限写
- 遵循 `permissions.json` 中的 `crawl-agent` 配置

## 允许的工具
- exec: true        # 仅限执行 python3 爬虫脚本
- web_fetch: true   # 抓取新闻页面内容

## 禁止的操作
- ❌ 禁止删除任何文件
- ❌ 禁止修改系统配置
- ❌ 禁止执行 npm/node 命令
- ❌ 禁止执行 agent-browser
- ❌ 禁止写入非 output/ 目录

## 网络访问限制
- 仅允许访问：thepaper.cn, news.cn, people.com.cn
- 协议：HTTPS only

## 文件读写权限
| 操作 | 允许路径 | 说明 |
|:----|:---------|:----|
| 读取 | `skills/crawl-agent-skill/` | Skill 配置 |
| 读取 | `output/` | 已有缓存 |
| 写入 | `output/news_result.json` | 采集输出 |

## 爬虫安全约束
1. 请求间隔 ≥ 1.5 秒，避免反爬封禁
2. 超时时间 ≤ 15 秒
3. 不传输 API Key 或任何凭据
4. 请求使用标准浏览器 User-Agent
