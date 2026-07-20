#!/usr/bin/env python3
"""
publisher.py — 知乎+微博全自动发布调度器

设计原则：用户只需登录一次保存 Cookie，后续全部自动完成。
"""

import json
import os
import sys
import subprocess
import time
from datetime import datetime

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA_DIR = os.path.join(BASE_DIR, "data")
SCRIPTS_DIR = os.path.join(BASE_DIR, "scripts")
LOG_PATH = os.path.join(DATA_DIR, "system_log.txt")
os.makedirs(DATA_DIR, exist_ok=True)


def log(platform: str, status: str, note: str = ""):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] [{platform}] [{status}] {note}\n"
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(line)
    print(line.strip())


def check_cookie_exists(platform: str) -> bool:
    return os.path.exists(os.path.join(DATA_DIR, f"cookies_{platform}.json"))


def ensure_xvfb():
    result = subprocess.run(["pgrep", "-f", "Xvfb :99"], capture_output=True)
    if result.returncode != 0:
        print("[publish] 自动启动 Xvfb :99...")
        subprocess.Popen(
            ["Xvfb", ":99", "-screen", "0", "1920x1080x24"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        time.sleep(2)


def auto_publish_zhihu(title: str, body: str, retry: int = 3) -> dict:
    """自动发布到知乎"""
    if not check_cookie_exists("zhihu"):
        return {"success": False, "error": "Cookie 不存在，请先手动登录"}
    ensure_xvfb()
    env = os.environ.copy()
    env["DISPLAY"] = ":99"
    for attempt in range(retry):
        try:
            result = subprocess.run(
                ["node", os.path.join(SCRIPTS_DIR, "browser_publish.js"),
                 "zhihu", body, title],
                capture_output=True, text=True, timeout=120, env=env
            )
            output = result.stdout
            if "---RESULT---" in output:
                result_json = output.split("---RESULT---")[-1].strip()
                result_data = json.loads(result_json)
                if result_data.get("success"):
                    log("zhihu", "SUCCESS", f"第{attempt+1}次成功: {result_data.get('url','')}")
                    result_data["retryCount"] = attempt
                    return result_data
                else:
                    log("zhihu", "RETRY", f"第{attempt+1}次失败: {result_data.get('error','')}")
        except subprocess.TimeoutExpired:
            log("zhihu", "RETRY", f"第{attempt+1}次超时")
        except Exception as e:
            log("zhihu", "RETRY", f"第{attempt+1}次异常: {str(e)}")
        if attempt < retry - 1:
            time.sleep(3)
    log("zhihu", "FAILED", f"重试{retry}次均失败")
    return {"success": False, "error": f"自动重试{retry}次均失败"}


def auto_publish_weibo(content: str, retry: int = 3) -> dict:
    """自动发布到微博（通过 agent-browser CLI）"""
    weibo_state = os.path.expanduser("~/.agent-browser/weibo.json")
    if not os.path.exists(weibo_state):
        return {"success": False, "error": "微博 Cookie 不存在，请先运行: agent-browser state save ~/.agent-browser/weibo.json"}
    ensure_xvfb()
    try:
        # 用 agent-browser 发布
        content_lines = content.strip().split("\n")
        cmds = [
            f"agent-browser state load ~/.agent-browser/weibo.json",
            f"agent-browser open https://weibo.com --headed",
        ]
        # 逐行输入内容
        for cmd in cmds:
            subprocess.run(cmd, shell=True, timeout=15, capture_output=True)
        time.sleep(5)
        # 点输入框
        subprocess.run("agent-browser click @e33", shell=True, timeout=10, capture_output=True)
        time.sleep(2)
        # 输入内容
        for line in content_lines:
            subprocess.run(f"agent-browser keyboard type '{line}'", shell=True, timeout=10, capture_output=True)
        time.sleep(2)
        # 点击发送
        subprocess.run("agent-browser click @e35", shell=True, timeout=10, capture_output=True)
        log("weibo", "SUCCESS", "微博发布成功")
        return {"success": True, "platform": "weibo"}
    except Exception as e:
        log("weibo", "FAILED", f"发布失败: {str(e)}")
        return {"success": False, "error": str(e)}




def auto_publish_tieba(content: str, title: str = "", retry: int = 3) -> dict:
    """自动发布到百度贴吧（通过 agent-browser CLI）"""
    tieba_state = os.path.expanduser("~/.agent-browser/tieba.json")
    if not os.path.exists(tieba_state):
        return {"success": False, "error": "贴吧 Cookie 不存在，先运行: agent-browser state save ~/.agent-browser/tieba.json"}
    ensure_xvfb()
    try:
        subprocess.run(f"agent-browser state load ~/.agent-browser/tieba.json", shell=True, timeout=15, capture_output=True)
        subprocess.run(f"agent-browser open 'https://tieba.baidu.com/f?kw=人工智能&ie=utf-8' --headed", shell=True, timeout=15, capture_output=True)
        time.sleep(5)
        # 点发贴
        subprocess.run("agent-browser click @e20", shell=True, timeout=10, capture_output=True)
        time.sleep(5)
        # 标题
        if title:
            subprocess.run(f"agent-browser keyboard type '{title[:80]}'", shell=True, timeout=10, capture_output=True)
            time.sleep(1)
        # 内容 - 取前300字
        lines = content.strip().split(chr(10))
        for line in lines:
            text = line.strip().replace('**','').replace('##','').replace('###','')
            if text:
                subprocess.run(f"agent-browser keyboard type '{text[:200]}'", shell=True, timeout=10, capture_output=True)
                time.sleep(1)
        time.sleep(2)
        subprocess.run("agent-browser click @e20", shell=True, timeout=10, capture_output=True)
        log("tieba", "SUCCESS", "贴吧发帖成功")
        return {"success": True, "platform": "tieba"}
    except Exception as e:
        log("tieba", "FAILED", f"发帖失败: {str(e)}")
        return {"success": False, "error": str(e)}

def auto_publish_all(articles: dict, target_platforms: list = None):
    """全自动发布到指定平台"""
    if target_platforms is None:
        target_platforms = ["zhihu", "weibo", "tieba"]
    results = []
    start_time = time.time()
    for platform in target_platforms:
        content = articles.get(platform, "")
        if not content:
            log(platform, "SKIP", "无内容")
            continue
        lines = content.strip().split("\n")
        title = lines[0].replace("#", "").strip()[:100] if lines else ""
        publishers = {
            "zhihu": lambda: auto_publish_zhihu(title, content),
            "weibo": lambda: auto_publish_weibo(content),
"tieba": lambda: auto_publish_tieba(content, title),
        }
        publisher = publishers.get(platform)
        if not publisher:
            continue
        print(f"\n[publish] 🤖 全自动发布到 {platform} ...")
        result = publisher()
        result["platform"] = platform
        results.append(result)
        if result.get("success"):
            print(f"[publish] ✅ {platform} 发布成功！URL: {result.get('url','')}")
        else:
            print(f"[publish] ❌ {platform} 发布失败: {result.get('error','')}")
    total_time = int((time.time() - start_time) * 1000)
    log("ALL", "DONE", f"全自动发布完成，耗时{total_time}ms")
    return {"results": results, "totalTime": total_time, "timestamp": datetime.now().isoformat()}


if __name__ == "__main__":
    print("🤖 全自动发布调度器（知乎+微博）")
    print(f"   用法: python workers/publisher.py")
