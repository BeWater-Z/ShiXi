# AGENTS.md - 新闻爬取助手 Agent 配置

## Agent 绑定
- agent_id: news_crawler
- 绑定工作空间: 当前workspace目录
- 入口文件: SOUL.md (核心业务指令)

## 工作流程
1. 用户发送新闻平台名称
2. 读取SOUL.md获取爬取规则
3. 调用 skills/news_spider/skill.yaml 定义的工具
4. 执行 spider.py 进行爬取、清洗、输出
5. 对话窗口展示格式化结果
6. 自动保存JSON到 ./output/news_result.json

## 输出规范
- 仅当前会话展示，不跨会话推送
- 不弹窗、不额外通知
- 文件仅写入 ./output/ 目录

## 飞书通道
- 不启用飞书推送
- 仅本地会话输出

## 记忆与上下文
- 不需要持久化记忆
- 每次爬取为独立会话
- 不读写 MEMORY.md
