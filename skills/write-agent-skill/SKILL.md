---
name: "write-agent-skill"
description: "文案生成技能——热点→生成知乎/微博/贴吧三平台适配文案，经敏感词过滤后交付"
---

# write-agent-skill — 三平台文案生成技能

## 适配 Agent
- `write-agent`（文案生成助手）

## 功能
接收热点条目，调用 LLM 为三平台生成风格自适应文案，经敏感词过滤后交付。

## 输入/输出

```typescript
interface WriteInput {
  hotItem: { title: string; source: string; hot: number; desc: string; };
}

interface WriteOutput {
  zhihu: { title: string; content: string; tags: string[]; };
  weibo: { title: string; content: string; tags: string[]; };
  tieba: { title: string; content: string; };
}
```

## 三平台写作规范

| 平台 | 风格 | 字数 |
|:----:|:----|:----:|
| 知乎 | 分析体、分段清晰、加粗引用 | 500-800字 |
| 微博 | 短讯体、简洁有力、话题标签 | 300-500字 |
| 贴吧 | 论坛体、接地气、观点鲜明 | 200-500字 |

## 文件
- `prompt_zhihu.md` — 知乎 Prompt 模板
- `prompt_weibo.md` — 微博 Prompt 模板
- `prompt_tieba.md` — 贴吧 Prompt 模板
- `llm_skill.py` — LLM 调用 + 敏感词过滤
- `sensitive_words.txt` — 敏感词表
