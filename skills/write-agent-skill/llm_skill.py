#!/usr/bin/env python3
"""
llm-skill — LLM文案生成模块核心代码
作者: 李天皓
职责: 接收热点 → 调用DeepSeek → 敏感词过滤 → 交付article.json

依赖安装:
    pip install requests
"""

import json
import os
import time
import re
import hashlib
import sqlite3
from datetime import datetime
from typing import Optional

# ============================================================
# DeepSeek API Key 自动获取
# ============================================================
def _get_deepseek_api_key() -> str:
    """优先环境变量，否则从 OpenClaw auth store 读取"""
    env_key = os.environ.get("DEEPSEEK_API_KEY")
    if env_key:
        return env_key
    try:
        db_path = os.path.expanduser("~/.openclaw/agents/main/agent/openclaw-agent.sqlite")
        if os.path.exists(db_path):
            db = sqlite3.connect(db_path)
            row = db.execute('SELECT store_json FROM auth_profile_store WHERE store_key = ?', ('primary',)).fetchone()
            if row:
                store = json.loads(row[0])
                profiles = store.get('profiles', {})
                ds = profiles.get('deepseek:default', {})
                if ds.get('key'):
                    return ds['key']
    except Exception as e:
        print(f"[提示] 无法读取 OpenClaw API Key: {e}")
    return ""

# ============================================================
# 配置区（根据实际情况修改）
# ============================================================
CONFIG = {
    "deepseek_api_key": _get_deepseek_api_key(),
    "deepseek_api_url": "https://api.deepseek.com/v1/chat/completions",
    "deepseek_model": "deepseek-chat",  # DeepSeek 官方模型名，非 OpenClaw 别名
    "output_base": os.path.expanduser("~/project/outputs/"),  # 每次跑自动建 articles_时间戳 子目录
    "sensitive_words_file": os.path.join(os.path.dirname(__file__), "sensitive_words.txt"),
    "max_retries": 3,
    "retry_delay_base": 2,  # 指数退避基数(秒)
}

# ============================================================
# 敏感词过滤模块
# ============================================================
class SensitiveFilter:
    """敏感词过滤：加载词库 → 匹配 → 替换"""

    def __init__(self, words_file: str):
        self.words = []
        self._load_words(words_file)

    def _load_words(self, filepath: str):
        """加载敏感词列表"""
        if not os.path.exists(filepath):
            print(f"[警告] 敏感词文件不存在: {filepath}，使用空列表")
            return
        with open(filepath, 'r', encoding='utf-8') as f:
            self.words = [line.strip() for line in f if line.strip()]

    def check(self, text: str) -> dict:
        """
        检查文本是否包含敏感词
        返回: {"passed": bool, "matched": [词1, 词2, ...], "filtered_text": str}
        """
        matched = []
        filtered = text
        for word in self.words:
            if word in filtered:
                matched.append(word)
                filtered = filtered.replace(word, "*" * len(word))

        return {
            "passed": len(matched) == 0,
            "matched": matched,
            "filtered_text": filtered
        }


# ============================================================
# DeepSeek API 调用模块
# ============================================================
class DeepSeekClient:
    """DeepSeek 大模型接口封装"""

    def __init__(self, api_key: str, api_url: str, model: str):
        self.api_key = api_key
        self.api_url = api_url
        self.model = model

    def generate(self, system_prompt: str, user_prompt: str, max_retries: int = 3) -> Optional[str]:
        """
        调用 DeepSeek API 生成文案
        返回: 生成的文本内容 / None(失败)
        """
        import requests

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            "temperature": 0.7,
            "max_tokens": 4096
        }

        last_error = None
        for attempt in range(max_retries):
            try:
                resp = requests.post(
                    self.api_url,
                    headers=headers,
                    json=payload,
                    timeout=60
                )
                resp.raise_for_status()
                data = resp.json()
                content = data["choices"][0]["message"]["content"]
                return content

            except Exception as e:
                last_error = e
                # 尝试读取响应体详情
                body = ""
                if hasattr(e, 'response') and e.response is not None:
                    try:
                        body = e.response.text[:300]
                    except:
                        pass
                print(f"[重试 {attempt+1}/{max_retries}] API 调用失败: {e}")
                if body:
                    print(f"  响应详情: {body}")
                if attempt < max_retries - 1:
                    delay = CONFIG["retry_delay_base"] * (2 ** attempt)
                    time.sleep(delay)

        print(f"[错误] DeepSeek API 调用全部失败")
        if last_error:
            print(f"  最后错误: {last_error}")
        return None


# ============================================================
# Prompt 模板加载
# ============================================================
PROMPT_DIR = os.path.join(os.path.dirname(__file__), "prompts")

def load_prompt_template(platform: str) -> str:
    """
    加载对应平台 Prompt 模板
    platform: xhs / douyin / zhihu
    """
    file_map = {
        "zhihu": "prompt_zhihu.md",
        "weibo": "prompt_weibo.md",
        "tieba": "prompt_tieba.md",
    }
    filename = file_map.get(platform)
    if not filename:
        raise ValueError(f"不支持的平台: {platform}，仅支持 zhihu/weibo/tieba")

    filepath = os.path.join(PROMPT_DIR, filename)
    with open(filepath, 'r', encoding='utf-8') as f:
        return f.read()


# ============================================================
# 文章ID生成
# ============================================================
def generate_article_id(platform: str, hot_title: str) -> str:
    """生成唯一 article_id: YYYYMMDD_platform_8位hash"""
    date_str = datetime.now().strftime("%Y%m%d")
    hash_str = hashlib.md5(hot_title.encode()).hexdigest()[:8]
    return f"{date_str}_{platform}_{hash_str}"


# ============================================================
# 核心调度函数
# ============================================================
def generate_article(hot_item: dict, platform: str) -> dict:
    """
    完整处理流程:
    输入 hot_item → 加载 Prompt → 调用 DeepSeek → 敏感词过滤 → 输出 article
    """
    print(f"[开始] 为平台 [{platform}] 生成文案: {hot_item.get('hot_title', '')}")

    # 1. 加载系统 Prompt
    system_prompt = load_prompt_template(platform)

    # 2. 构造用户输入
    user_prompt = json.dumps(hot_item, ensure_ascii=False, indent=2)

    # 3. 调用 DeepSeek
    client = DeepSeekClient(
        api_key=CONFIG["deepseek_api_key"],
        api_url=CONFIG["deepseek_api_url"],
        model=CONFIG["deepseek_model"]
    )
    raw_content = client.generate(system_prompt, user_prompt)

    if not raw_content:
        return {
            "article_id": generate_article_id(platform, hot_item.get("hot_title", "")),
            "status": "error",
            "error": "DeepSeek API 调用失败"
        }

    # 4. 尝试解析 JSON 输出（DeepSeek 应输出 JSON）
    try:
        generated = json.loads(raw_content)
    except json.JSONDecodeError:
        # 如果没输出 JSON，把原始文本包进去
        generated = {"content": raw_content}

    # 5. 敏感词过滤
    filter_engine = SensitiveFilter(CONFIG["sensitive_words_file"])
    full_text = generated.get("content") or generated.get("script") or json.dumps(generated)
    check_result = filter_engine.check(full_text)

    if not check_result["passed"]:
        print(f"[警告] 命中敏感词: {check_result['matched']}")
        generated["content"] = check_result["filtered_text"]

    # 6. 组装 article.json
    article = {
        "schema_version": "1.0",
        "article_id": generate_article_id(platform, hot_item.get("hot_title", "")),
        "title": generated.get("title") or generated.get("cover_title") or hot_item.get("hot_title", ""),
        "platform": platform,
        "source_hot": {
            "title": hot_item.get("hot_title", ""),
            "source": hot_item.get("hot_source", ""),
            "crawled_at": hot_item.get("crawled_at", datetime.now().isoformat())
        },
        "content": generated,
        "word_count": len(full_text),
        "sensitive_check": {
            "passed": check_result["passed"],
            "filtered_words": check_result["matched"],
            "checked_at": datetime.now().isoformat()
        },
        "delivery": {
            "generated_by": "write-agent",
            "model": CONFIG["deepseek_model"],
            "generated_at": datetime.now().isoformat()
        }
    }

    return article


# ============================================================
# 交付函数 → 写入 outputs 目录
# ============================================================
def deliver_article(article: dict) -> str:
    """
    将 article.json 写入 outputs 目录
    返回: 写入的文件路径
    """
    # 按运行时间分文件夹，避免覆盖
    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    output_dir = os.path.join(CONFIG["output_base"], f"articles_{timestamp}")
    os.makedirs(output_dir, exist_ok=True)

    filepath = os.path.join(output_dir, f"{article['article_id']}.json")
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(article, f, ensure_ascii=False, indent=2)

    print(f"[交付] 已写入: {filepath}")
    return filepath


# ============================================================
# 主入口
# ============================================================
def main():
    """命令行测试入口"""
    import sys

    if len(sys.argv) < 2:
        print("用法: python llm_skill.py <hot_item.json> <platform>")
        print("  platform: xhs / douyin / zhihu")
        sys.exit(1)

    hot_file = sys.argv[1]
    platform = sys.argv[2]

    with open(hot_file, 'r', encoding='utf-8') as f:
        hot_item = json.load(f)

    article = generate_article(hot_item, platform)
    filepath = deliver_article(article)

    print(f"\n✅ 完成！交付文件: {filepath}")
    print(json.dumps(article, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
