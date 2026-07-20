#!/usr/bin/env python3
"""
batch_generate.py — 单热点三平台生成管线
用途: 收到张子岩的 hot_list.json → 随机抽1条热点 → 生成三平台文案 → 自动交付
"""

import json
import sys
import os
import random


def safe_load_json(filepath: str) -> dict:
    """
    鲁棒 JSON 加载：处理中文文本中未转义的双引号。
    策略：逐字符扫描，字符串内的 " 自动转义为 \"
    """
    with open(filepath, 'r', encoding='utf-8') as f:
        raw = f.read()

    # 先试标准解析
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass

    # 深度修复：逐字符解析（兼容文本中未转义的引号）
    out = []
    in_str = False
    i = 0
    while i < len(raw):
        ch = raw[i]

        # 遇到转义符，直接保留两个字符
        if ch == '\\' and i + 1 < len(raw):
            out.append(ch)
            i += 1
            out.append(raw[i])
            i += 1
            continue

        if ch == '"':
            if not in_str:
                # 进入字符串
                in_str = True
                out.append(ch)
            else:
                # 看看后面的字符判断是否真的是结束引号
                # 往后看直到非空白
                j = i + 1
                while j < len(raw) and raw[j] in ' \t\r\n':
                    j += 1
                if j < len(raw) and raw[j] in ',:]}':
                    # 是结束引号
                    in_str = False
                    out.append(ch)
                else:
                    # 是内容中的引号 → 转义
                    out.append('\\"')
            i += 1
            continue

        out.append(ch)
        i += 1

    fixed = ''.join(out)

    try:
        return json.loads(fixed)
    except json.JSONDecodeError as e:
        raise ValueError(f"JSON 解析失败: {e}")


def normalize_hot_item(item: dict) -> dict:
    """
    兼容张子岩的字段命名 → 统一成 hot_item 格式
    """
    return {
        "hot_title": item.get("title") or item.get("hot_title", "未知热点"),
        "hot_summary": item.get("abstract") or item.get("hot_summary", ""),
        "hot_source": item.get("source") or item.get("hot_source", "unknown"),
        "crawled_at": item.get("publish_time") or item.get("crawled_at", ""),
        "full_text": item.get("full_text", ""),
        "url": item.get("url", ""),
    }


# 添加父目录到 path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from llm_skill import generate_article, deliver_article


def main():
    if len(sys.argv) < 2:
        print("用法: python3 batch_generate.py <hot_list.json>")
        sys.exit(1)

    hot_file = sys.argv[1]
    if not os.path.exists(hot_file):
        print(f"文件不存在: {hot_file}")
        sys.exit(1)

    # 1. 读取并兼容解析 JSON
    data = safe_load_json(hot_file)

    # 兼容张子岩的 news 字段 和 我们的 hot_list 字段
    raw_list = data.get("news") or data.get("hot_list") or data.get("news_list") or data.get("items") or []
    if not raw_list:
        print(f"JSON 中没有 news/hot_list/items 数据")
        print(f"现有字段: {list(data.keys())}")
        sys.exit(1)

    # 2. 统一字段名
    hot_list = [normalize_hot_item(item) for item in raw_list]

    # 3. 随机抽一条
    chosen = random.choice(hot_list)
    title = chosen["hot_title"]

    print(f"\n收到 {len(hot_list)} 条热点")
    print(f"随机抽中: {title}")
    print("=" * 50)

    # 4. 三平台生成
    platforms = ["zhihu", "weibo", "tieba"]
    platform_names = {"zhihu": "知乎", "weibo": "微博", "tieba": "贴吧"}
    results = []
    output_dir = ""

    for p in platforms:
        print(f"\n正在生成 [{platform_names[p]}] 文案...", end=" ", flush=True)
        try:
            article = generate_article(chosen, p)
            if article.get("status") == "error":
                print(f"失败: {article.get('error')}")
            else:
                fp = deliver_article(article)
                wc = article.get("word_count", 0)
                print(f"完成（{wc}字）")
                print(f"  交付: {fp}")
                output_dir = os.path.dirname(fp)
                results.append({"hot": title, "platform": p, "file": fp, "word_count": wc})
        except Exception as e:
            print(f"异常: {e}")

    # 5. 汇总
    print("\n" + "=" * 50)
    print(f"成功 {len(results)} / 总计 {len(platforms)}")
    print(f"热点: {title}")
    for r in results:
        dn = platform_names.get(r['platform'], r['platform'])
        print(f"  {dn}: {r['word_count']}字")
    print("=" * 50)

    # 6. 群发消息
    folder = output_dir or "(未知)"
    msg = (
        f"文案生成完毕\n"
        f"热点：{title}\n"
        + "\n".join(f"  {platform_names[r['platform']]}: {r['word_count']}字" for r in results) +
        f"\n文件夹：{folder}\n"
        f"\n@郭旭 取走排版发布"
    )
    print("\n复制发群里:\n")
    print(msg)

    msg_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))) or ".",
        "群发消息.txt"
    )
    with open(msg_path, 'w', encoding='utf-8') as f:
        f.write(msg)
    print(f"\n群发消息已保存: {msg_path}")


if __name__ == "__main__":
    main()
