# USER.md — 使用者画像

- **名称**：张红庆
- **专业**：人工智能（工学学士）
- **年级**：大三
- **项目**：OpenClaw 多智能体热点内容创作发布助手

## 🔗 上下游关系

| Agent | 关系 | 数据流向 |
|-------|:----:|----------|
| crawl-agent | 上游（提供热点素材） | HotItem[] → write-agent |
| write-agent | 上游（提供三平台文案） | 三平台文稿 → publish-agent |
| mainAgent | 总调度 | 指令下发 + 结果汇总 |

## 🎯 发布目标偏好
- **首选平台**：知乎（已验证实战发布成功）
- **备选平台**：小红书（编辑器已验证可填充）
- **发布策略默认值**：`zhihu_only`

## 🔧 环境配置
- 虚拟显示：`Xvfb :99 1920×1080`
- 浏览器引擎：Playwright Chromium
- 数据目录：`publish-agent/data/`
- 日志路径：`publish-agent/data/system_log.txt`
