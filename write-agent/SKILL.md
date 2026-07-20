---
name: "write-agent-llm-copywriting"
description: "LLM文案生成模块：热点→生成知乎/微博/贴吧三平台文案"
status: active
version: "v3"
---

# write-agent LLM文案生成 Skill

## 概述
接收采集模块的 hot_list.json，为知乎/微博/贴吧三平台生成风格自适应文案，经敏感词过滤后交付给排版发布模块。

## 架构
```
hot_list.json → random choice 1 hot topic
  → load prompt_template(zhihu/weibo/tieba)
  → DeepSeek API generate() × 3
  → SensitiveFilter.check() × 3
  → assemble article.json × 3
  → deliver to outputs/
```

## 风格
- 知乎：分析体、分段清晰、加粗引用
- 微博：短讯体、简洁有力、话题标签
- 贴吧：论坛体、接地气、观点鲜明
