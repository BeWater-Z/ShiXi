# TOOLS.md — 文案生成 Agent 工具权限配置

## 权限级别
- Level 0 只读
- 遵循 `permissions.json` 中的 `write-agent` 配置

## 允许的工具
- 无 exec 权限（不执行任何命令）
- 无文件写入权限

## 禁止的操作
- ❌ 禁止写入或删除任何文件
- ❌ 禁止执行 shell 命令
- ❌ 禁止执行浏览器操作
- ❌ 禁止执行 agent-browser

## 网络访问限制
- 仅允许调用 DeepSeek Chat API (`api.deepseek.com`)
- 协议：HTTPS only
- 禁止访问其他任何外部域名

## 文件读写权限
| 操作 | 允许路径 | 说明 |
|:----|:---------|:----|
| 读取 | `skills/write-agent-skill/` | Prompt 模板 + 敏感词表 |
| 读取 | `output/news_result.json` | 采集的热点数据 |
| 读取 | `config.json` | DeepSeek API 配置 |
| 写入 | 无 | 不允许写任何文件 |

## 内容安全约束
1. 生成内容必须经过 `sensitive_words.txt` 合规过滤
2. 未通过过滤的文本不得输出
3. 不将 API Key 写入日志或输出到对话
