# 内容创作自动化流水线（OpenClaw Workspace）

基于 OpenClaw 多智能体框架的内容创作自动化系统。

## 架构

用户指令 → crawl-agent（热点采集） → write-agent（文案生成） → publish-agent（自动发布）

## 快速开始

1. 安装 OpenClaw
2. 克隆本仓库到 `~/.openclaw/workspace/`
3. 按各 Agent 内 BOOTSTRAP.md/SKILL.md 配置环境和凭据
4. 启动 OpenClaw Gateway

## Agent 说明

| Agent         | 职责                     |
| ------------- | ------------------------ |
| main-agent    | 全局总指挥，任务调度     |
| crawl-agent   | 从新闻源采集热点         |
| write-agent   | 生成三平台适配文案       |
| publish-agent | 自动发布到知乎/微博/贴吧 |

## 依赖

- Python 3.10+
- Playwright
- OpenAI SDK / DeepSeek API（用于文案生成）

