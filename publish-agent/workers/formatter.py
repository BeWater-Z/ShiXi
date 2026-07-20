#!/usr/bin/env python3
"""
formatter.py — 双平台内容排版引擎

功能：按知乎/微博格式规范，对原始文案进行排版格式化
"""

import re


def format_zhihu(text: str) -> str:
    """知乎排版 - Markdown 分析体 + 加粗引用"""
    lines = text.strip().split("\n")
    formatted = []
    in_list = False

    for line in lines:
        line = line.strip()
        if not line:
            if in_list:
                formatted.append("")
                in_list = False
            else:
                formatted.append("")
            continue

        if line.startswith("## ") or line.startswith("### "):
            level = "##" if line.startswith("##") else "###"
            title = line.lstrip("#").strip()
            formatted.append(f"{level} {title}")
        elif ":" in line and any(k in line for k in ["表示", "指出", "认为", "说"]):
            formatted.append(f"> {line}")
        elif line.startswith("- ") or line.startswith("* "):
            formatted.append(line)
            in_list = True
        else:
            line = re.sub(r'(\d+%)', r'**\1**', line)
            line = re.sub(r'(\d+亿)', r'**\1**', line)
            line = re.sub(r'(\d+万)', r'**\1**', line)
            formatted.append(line)

    return "\n".join(formatted)


def format_weibo(text: str) -> str:
    """微博排版 - 短讯体"""
    lines = text.strip().split("\n")
    formatted = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        # 去掉 markdown 标记
        line = line.replace("**", "").replace("## ", "").replace("### ", "")
        # 去掉多余空格
        line = re.sub(r'\s+', ' ', line).strip()
        formatted.append(line)
    result = "\n".join(formatted)
    if "#" not in result.split("\n")[-1]:
        result += "\n#热点资讯"
    return result


def format_all(articles: dict) -> dict:
    """批量格式化双平台文案"""
    result = {}
    if "zhihu" in articles:
        result["zhihu_formatted"] = format_zhihu(articles["zhihu"])
    if "weibo" in articles:
        result["weibo_formatted"] = format_weibo(articles["weibo"])
    return result


if __name__ == "__main__":
    test_articles = {
        "zhihu": "## 一、核心发现\n\n2026年暑期档票房突破200亿",
        "weibo": "【2026暑期档破200亿】AI电影到底行不行"
    }
    result = format_all(test_articles)
    for key, val in result.items():
        print(f"\n{'='*40}")
        print(f"【{key}】")
        print(val)

def format_tieba(text: str) -> str:
    """贴吧排版 - 论坛体"""
    lines = text.strip().split("\n")
    formatted = []
    for line in lines:
        line = line.strip()
        line = line.replace("**", "").replace("## ", "").replace("### ", "")
        if line:
            formatted.append(line)
    return "\n".join(formatted)


def format_all(articles: dict) -> dict:
    """批量格式化三平台文案"""
    result = {}
    if "zhihu" in articles:
        result["zhihu_formatted"] = format_zhihu(articles["zhihu"])
    if "weibo" in articles:
        result["weibo_formatted"] = format_weibo(articles["weibo"])
    if "tieba" in articles:
        result["tieba_formatted"] = format_tieba(articles["tieba"])
    return result


if __name__ == "__main__":
    test_articles = {
        "zhihu": "## 一、核心发现\n\n2026年暑期档票房突破200亿",
        "weibo": "【2026暑期档破200亿】",
        "tieba": "2026暑期档破200亿了，大家怎么看"
    }
    result = format_all(test_articles)
    for key, val in result.items():
        print(f"\n{'='*40}")
        print(f"【{key}】")
        print(val)
