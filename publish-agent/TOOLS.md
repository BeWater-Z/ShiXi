# TOOLS.md — 排版发布 Agent 工具权限配置

## 权限级别
- Level 2 外部调用
- 遵循 `permissions.json` 中的 `publish-agent` 配置

## 允许的工具
- exec: true        # 执行 Node.js 发布脚本 + agent-browser CLI
- web_fetch: false  # 禁止额外网络请求

## 禁止的操作
- ❌ 禁止修改爬虫数据
- ❌ 禁止删除已发布截图
- ❌ 禁止修改 Prompt 模板

## 网络访问限制
- 仅允许发布平台域名：zhihu.com, weibo.com, tieba.baidu.com
- 协议：HTTPS only

## 文件读写权限
| 操作 | 允许路径 | 说明 |
|:----|:---------|:----|
| 读取 | `skills/publish-agent-skill/` | 发布脚本 + 排版规则 |
| 读取 | `data/cookies_zhihu.json` | 知乎登录态 |
| 读取 | `data/zhihu_publish_content.json` | 待发布内容 |
| 写入 | `data/screenshots/` | 发布截图 |
| 追加 | `data/system_log.txt` | 运行日志 |

## 登录态文件安全
1. `cookies_zhihu.json` → 仅 publish-agent 可读取
2. `~/.agent-browser/weibo.json` → 用户目录级保护
3. `~/.agent-browser/tieba.json` → 用户目录级保护
4. 所有登录态文件不纳入 git 版本管理

## 浏览器安全约束
1. 发布前必须通过内容合规过滤（敏感词检测）
2. 每次发布自动截图作为发布凭证
3. 登录态一次性手动保存，后续自动加载
4. 不重复暴露密码或凭据
5. 浏览器运行于 Xvfb 虚拟显示 :99
