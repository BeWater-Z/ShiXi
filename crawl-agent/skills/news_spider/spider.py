#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
news_spider.py - 新闻爬取助手核心爬虫
接收平台名称参数，自动爬取15条热点资讯，清洗后输出到对话并保存JSON
"""

import sys
import json
import re
import time
import os
import logging
from datetime import datetime
from urllib.parse import urljoin, quote_plus

import requests
from bs4 import BeautifulSoup

# ============================================================
# 日志严格管控：仅 ERROR 级别
# ============================================================
logging.getLogger().setLevel(logging.ERROR)
for lib in ['urllib3', 'requests', 'charset_normalizer']:
    logging.getLogger(lib).setLevel(logging.ERROR)
logging.getLogger().handlers.clear()
logger = logging.getLogger('news_spider')
logger.setLevel(logging.ERROR)
logger.addHandler(logging.NullHandler())

# ============================================================
# 全局配置
# ============================================================
REQUEST_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
}
REQUEST_TIMEOUT = 15
REQUEST_INTERVAL = 1.5
MAX_COUNT = 15
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'output')
OUTPUT_DIR = os.path.abspath(OUTPUT_DIR)


def fetch_url(url):
    """GET请求，返回response对象"""
    time.sleep(REQUEST_INTERVAL)
    try:
        resp = requests.get(url, headers=REQUEST_HEADERS, timeout=REQUEST_TIMEOUT, allow_redirects=True)
        resp.encoding = resp.apparent_encoding or 'utf-8'
        return resp
    except Exception:
        return None


def clean_html(html_text):
    """清洗HTML：移除广告、导航、侧边栏、评论、弹窗等"""
    if not html_text:
        return ''
    soup = BeautifulSoup(html_text, 'lxml')

    # 移除按标签和属性的元素
    remove_selectors = [
        'script', 'style', 'iframe', 'noscript', 'nav',
        '[class*="ad"]', '[id*="ad"]',
        '[class*="banner"]', '[id*="banner"]',
        '[class*="nav"]', '[id*="nav"]',
        '[class*="sidebar"]', '[id*="sidebar"]',
        '[class*="comment"]', '[id*="comment"]',
        '[class*="recommend"]', '[id*="recommend"]',
        '[class*="related"]', '[id*="related"]',
        '[class*="popup"]', '[id*="popup"]',
        '[class*="modal"]', '[id*="modal"]',
        '[class*="footer"]', '[id*="footer"]',
        '[class*="header"]', '[id*="header"]',
        '[class*="cookie"]',
        '[class*="toast"]',
        '[class*="tip"]',
    ]
    for sel in remove_selectors:
        for el in soup.select(sel):
            el.decompose()

    # 尝试优先提取正文区域
    content_selectors = [
        'article', 'main',
        '[class*="content"]', '[id*="content"]',
        '[class*="article"]', '[id*="article"]',
        '[class*="post"]', '[id*="post"]',
        '[class*="detail"]', '[id*="detail"]',
        '[class*="body"]', '[id*="body"]',
        '[class*="text"]', '[id*="text"]',
        '[class*="news"]',
    ]
    content_area = None
    for sel in content_selectors:
        el = soup.select_one(sel)
        if el and len(el.get_text(strip=True)) > 100:
            content_area = el
            break

    if not content_area:
        content_area = soup.body or soup

    # 提取纯文本段落
    paragraphs = content_area.find_all(['p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'li', 'div'])
    texts = []
    for p in paragraphs:
        txt = p.get_text(strip=True)
        # 过滤过短段落、纯链接、时间戳等
        if len(txt) < 6:
            continue
        if re.match(r'^[\d\s:/-]+$', txt):
            continue
        if re.search(r'广告|推广|赞助', txt):
            continue
        texts.append(txt)

    clean_text = '\n'.join(texts)
    # 去除多余空行
    clean_text = re.sub(r'\n{3,}', '\n\n', clean_text)
    return clean_text.strip()


def extract_links_from_list(url, link_selector='a', title_attr='title'):
    """从列表页提取文章链接"""
    resp = fetch_url(url)
    if not resp or resp.status_code != 200:
        return []
    soup = BeautifulSoup(resp.text, 'lxml')
    links = []
    for a in soup.select(link_selector):
        href = a.get('href', '')
        title = a.get(title_attr, '') or a.get_text(strip=True)
        if href and title and len(title) > 5:
            full_url = urljoin(url, href)
            links.append({'title': title, 'url': full_url})
    return links


# ============================================================
# 各平台爬取策略
# ============================================================

# 平台配置映射
PLATFORM_CONFIGS = {
    '腾讯新闻': {
        'hot_api': 'https://i.news.qq.com/gw/event/pc_hot_ranking_list',
        'article_base': 'https://view.inews.qq.com/a/',
        'type': 'api_json',
        'article_url_key': 'url',
        'title_key': 'title',
        'article_selector': 'article, [class*="content"], [class*="article"]',
    },
    '澎湃新闻': {
        'list_url': 'https://www.thepaper.cn/',
        'list_selector': 'a[href*="newsDetail"]',
        'article_selector': '.newscontent, .content, article',
        'type': 'html_list',
    },
    '百度热搜': {
        'hot_url': 'https://top.baidu.com/board?tab=realtime',
        'type': 'baidu_hot',
    },
    '百度': {
        'hot_url': 'https://top.baidu.com/board?tab=realtime',
        'type': 'baidu_hot',
    },
    '今日头条': {
        'hot_api': 'https://www.toutiao.com/hot-event/hot-board/',
        'type': 'api_json',
        'article_url_key': 'Url',
        'title_key': 'Title',
    },
    '网易新闻': {
        'list_url': 'https://news.163.com/',
        'list_selector': 'a[href*="article"]',
        'type': 'html_list',
    },
    '央视新闻': {
        'list_url': 'https://news.cctv.com/',
        'type': 'cctv',
    },
    '新浪新闻': {
        'list_url': 'https://news.sina.com.cn/',
        'list_selector': 'a[href*="doc"]',
        'type': 'html_list',
    },
}



# 写Agent兼容：热点关键词→分类映射

    '新华网': {
        'list_url': 'http://www.news.cn/',
        'list_selector': 'a[href*="news"], a[href*="xinhua"]',
        'article_selector': '.main, article, .content',
        'type': 'html_list',
    },
    '人民网': {
        'list_url': 'http://www.people.com.cn/',
        'list_selector': 'a[href*="n1"], a[href*="people"]',
        'article_selector': '.rm_txt_con, article, .content',
        'type': 'html_list',
    },


CATEGORY_KEYWORDS = {
    'military': ['军事', '国防', '解放军', '陆军', '海军', '空军', '火箭军', '导弹', '航母', '战机',
                 '神舟', '航天', '卫星', '火箭', '飞船', '太空', '空间站', '载人', '北斗',
                 '武器', '军演', '士兵', '阅兵', '军备', '边境', '领土', '主权', '外交部'],
    'tech': ['科技', '数码', 'AI', '人工智能', '芯片', '5G', '6G', '手机', '华为', '小米',
             '苹果', '特斯拉', '自动驾驶', '机器人', '算法', '大模型', '量子', '虚拟现实',
             '互联网', '软件', '硬件', '操作系统', '专利'],
    'entertainment': ['明星', '演员', '歌手', '电影', '电视剧', '综艺', '票房', '演唱会',
                      '八卦', '网红', '直播', '选秀', '娱乐圈', '导演', '粉丝', '颁奖',
                      '音乐', '歌曲', '专辑', '首映', '播出'],
    'finance': ['财经', '股市', '基金', '银行', '金融', '房价', '经济', 'GDP', '通胀',
                '利率', '汇率', '黄金', '石油', '贸易', '关税', '投资', '理财', '债务',
                '保险', '证券', '期货', '上市', '财报', '亏损', 'A股', '大盘', '股票',
                '跌', '涨', '指数', '降息', '央行', '货币', '债', '贷款', '抵押',
                '资产', '财富', '税务', '消费', '市场', '商业', '企业', '公司',
                '小米SU7', '特斯拉', '比亚迪', '新能源', '车企', '降价', '销量'],
    'sports': ['体育', '奥运', '足球', '篮球', '乒乓球', '羽毛球', '排球', '游泳', '跑步',
               '运动员', '冠军', '金牌', '世界杯', 'NBA', '中超', '亚运会', '全运会'],
}


def _infer_category(title: str, content: str = "") -> str:
    """根据标题和内容关键词推断热点分类，用于write-agent风格自适应"""
    text = title + ' ' + content
    scores = {}
    for cat, keywords in CATEGORY_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in text)
        if score > 0:
            scores[cat] = score
    if scores:
        return max(scores, key=scores.get)
    return 'other'


def crawl_platform(platform_name):
    """
    按平台名称爬取热点新闻
    返回: [{'title':..., 'source_url':..., 'pure_content':...}, ...]
    """
    platform_name = platform_name.strip().replace('爬取', '').replace('15条', '').replace('热点', '').replace('今日', '').strip()

    config = PLATFORM_CONFIGS.get(platform_name)
    if not config:
        # 通用搜索模式
        return crawl_by_search(platform_name)

    ptype = config.get('type', 'html_list')

    if ptype == 'api_json':
        return crawl_via_api(platform_name, config)
    elif ptype == 'baidu_hot':
        return crawl_baidu_hot()
    elif ptype == 'cctv':
        return crawl_cctv()
    else:
        return crawl_via_list(platform_name, config)


def crawl_via_api(platform_name, config):
    """从API接口爬取热点新闻"""
    hot_api = config.get('hot_api', '')
    if not hot_api:
        return crawl_via_list(platform_name, config)

    resp = fetch_url(hot_api)
    if not resp or resp.status_code != 200:
        return crawl_via_list(platform_name, config)

    try:
        data = resp.json()
    except json.JSONDecodeError:
        # 尝试提取JSON
        match = re.search(r'\{.*\}', resp.text, re.DOTALL)
        if match:
            try:
                data = json.loads(match.group())
            except json.JSONDecodeError:
                return crawl_via_list(platform_name, config)
        else:
            return crawl_via_list(platform_name, config)

    news_list = []
    items = []

    # 尝试找到文章列表
    if 'idlist' in data:
        for section in data['idlist']:
            items.extend(section.get('newslist', []))
    elif 'data' in data and isinstance(data['data'], list):
        items = data['data']
    elif isinstance(data, list):
        items = data

    # 腾讯新闻的api_json里title_key可能是'title'，url_key是'url'或'surl'
    title_key = config.get('title_key', 'title')
    url_key = config.get('article_url_key', 'url')

    for item in items:
        if len(news_list) >= MAX_COUNT:
            break
        if not isinstance(item, dict):
            continue
        title = item.get(title_key, '')
        url = item.get(url_key, item.get('surl', item.get('Url', '')))
        if not title or not url:
            continue
        if title == '腾讯新闻用户最关注的热点，每10分钟更新一次':
            continue

        # 获取正文
        content = fetch_article_content(url, config.get('article_selector', ''))
        if not content:
            content = item.get('abstract', '')

        news_list.append({
            'title': title,
            'source_url': url,
            'pure_content': content,
        })

    return news_list[:MAX_COUNT]


def crawl_baidu_hot():
    """爬取百度热搜"""
    url = 'https://top.baidu.com/board?tab=realtime'
    resp = fetch_url(url)
    if not resp or resp.status_code != 200:
        return []

    soup = BeautifulSoup(resp.text, 'lxml')
    news_list = []
    items = soup.select('[class*="item"], [class*="list"], .category-wrap')

    for item in items:
        if len(news_list) >= MAX_COUNT:
            break
        title_el = item.select_one('[class*="title"], a')
        if not title_el:
            continue
        title = title_el.get_text(strip=True)
        link = title_el.get('href', '')
        desc_el = item.select_one('[class*="desc"], [class*="abstract"], p')
        desc = desc_el.get_text(strip=True) if desc_el else ''

        if not title or len(title) < 4:
            continue
        if not link:
            continue
        if not link.startswith('http'):
            link = urljoin(url, link)

        # 获取正文
        content = fetch_article_content(link)
        if not content and desc:
            content = desc

        news_list.append({
            'title': title,
            'source_url': link,
            'pure_content': content,
        })

    # 爬取结果不足15条时用搜索补充
    if len(news_list) < MAX_COUNT:
        news_list = crawl_by_search('百度热搜')

    return news_list[:MAX_COUNT]


def crawl_cctv():
    """爬取央视新闻热点"""
    url = 'https://news.cctv.com/'
    resp = fetch_url(url)
    if not resp or resp.status_code != 200:
        return crawl_by_search('央视新闻')

    news_list = []
    soup = BeautifulSoup(resp.text, 'lxml')

    # 寻找链接
    for a in soup.find_all('a', href=True):
        if len(news_list) >= MAX_COUNT:
            break
        href = a['href']
        title = a.get('title', '') or a.get_text(strip=True)
        if not title or len(title) < 10:
            continue
        if not re.search(r'news|cctv|2026', href, re.I):
            continue
        if not href.startswith('http'):
            href = urljoin(url, href)

        content = fetch_article_content(href)
        news_list.append({
            'title': title,
            'source_url': href,
            'pure_content': content,
        })

    if len(news_list) < MAX_COUNT:
        search_results = crawl_by_search('央视新闻')
        news_list.extend(search_results)

    return news_list[:MAX_COUNT]


def crawl_via_list(platform_name, config):
    """从列表页爬取"""
    list_url = config.get('list_url', '')
    link_selector = config.get('list_selector', 'a[href]')
    article_selector = config.get('article_selector', '')

    if not list_url:
        return crawl_by_search(platform_name)

    resp = fetch_url(list_url)
    if not resp or resp.status_code != 200:
        return crawl_by_search(platform_name)

    soup = BeautifulSoup(resp.text, 'lxml')
    news_list = []

    for a in soup.select(link_selector):
        if len(news_list) >= MAX_COUNT:
            break
        href = a.get('href', '')
        title = a.get('title', '') or a.get_text(strip=True)
        if not title or len(title) < 8:
            continue
        if not href:
            continue
        if not href.startswith('http'):
            href = urljoin(list_url, href)

        content = fetch_article_content(href, article_selector)
        news_list.append({
            'title': title,
            'source_url': href,
            'pure_content': content,
        })

    if len(news_list) < MAX_COUNT:
        search_results = crawl_by_search(platform_name)
        news_list.extend(search_results)

    return news_list[:MAX_COUNT]


def crawl_by_search(platform_name):
    """通过搜索方式获取热点"""
    search_queries = [
        f'{platform_name} 最新热点 今日',
        f'{platform_name} 今日头条 新闻',
        f'{platform_name} 热点新闻',
    ]

    news_list = []
    seen_titles = set()

    for query in search_queries:
        if len(news_list) >= MAX_COUNT:
            break
        # 搜索 - 使用web_fetch获取搜索结果
        search_url = f'https://www.baidu.com/s?wd={quote_plus(query)}&tn=news'
        resp = fetch_url(search_url)
        if not resp or resp.status_code != 200:
            continue

        soup = BeautifulSoup(resp.text, 'lxml')
        results = soup.select('.result, .news-content, [class*="result"]')

        for result in results:
            if len(news_list) >= MAX_COUNT:
                break
            a_el = result.select_one('a[href]')
            if not a_el:
                continue
            title = a_el.get_text(strip=True)
            href = a_el.get('href', '')
            if not title or len(title) < 8:
                continue
            if title in seen_titles:
                continue
            seen_titles.add(title)
            if not href.startswith('http'):
                href = urljoin(search_url, href)

            # 尝试获取详情页正文
            content = fetch_article_content(href)

            news_list.append({
                'title': title,
                'source_url': href,
                'pure_content': content,
            })

    return news_list[:MAX_COUNT]


def fetch_article_content(url, article_selector=''):
    """获取单篇文章正文内容"""
    resp = fetch_url(url)
    if not resp or resp.status_code != 200:
        return ''

    html_text = resp.text
    soup = BeautifulSoup(html_text, 'lxml')

    # 按样式优先提取内容
    if article_selector:
        content_el = soup.select_one(article_selector)
        if content_el:
            return clean_html(str(content_el))

    # 多种正文选择器尝试
    selectors = [
        'article',
        '.article-content', '.content',
        '[class*="article_detail"]', '[id*="article_detail"]',
        '[class*="article-content"]', '[id*="article-content"]',
        '[class*="news-content"]', '[id*="news-content"]',
        '[class*="detail-content"]',
        '.post-content',
        '.main-content',
        '[class*="body"]',
        '.text',
        'main',
    ]
    for sel in selectors:
        el = soup.select_one(sel)
        if el:
            content = clean_html(str(el))
            if len(content) > 80:
                return content

    return clean_html(resp.text)


def save_results(platform_name, news_list):
    """保存结果为JSON文件,同时兼容write-agent的hot_list.json字段"""
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    crawl_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    # 为每条新闻补充write-agent兼容字段
    enriched_list = []
    for item in news_list:
        title = item.get('title', '')
        pure_content = item.get('pure_content', '')
        enriched_list.append({
            'title': title,
            'source_url': item.get('source_url', ''),
            'pure_content': pure_content,
            # 以下是write-agent需要的兼容字段
            'abstract': (pure_content[:200] + '...') if len(pure_content) > 200 else pure_content,
            'source': platform_name,
            'url': item.get('source_url', ''),
            'full_text': pure_content,
            'publish_time': crawl_time,
            'category': _infer_category(title, pure_content),
        })

    filepath = os.path.join(OUTPUT_DIR, 'news_result.json')
    result = {
        'platform': platform_name,
        'crawl_time': crawl_time,
        'total_count': len(enriched_list),
        'news_list': enriched_list,
    }

    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    return filepath


def format_for_display(platform_name, news_list, filepath):
    """格式化输出到对话窗口"""
    lines = []
    lines.append(f'## 🕷️ {platform_name} · 最新{len(news_list)}条热点')
    lines.append(f'**爬取时间：** {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')
    lines.append('')
    lines.append('---')
    lines.append('')

    for i, news in enumerate(news_list, 1):
        title = news.get('title', '无标题')
        url = news.get('source_url', '')
        content = news.get('pure_content', '')
        # 正文精简至300-800字
        if len(content) > 800:
            content = content[:797] + '...'

        lines.append(f'### {i}. {title}')
        if url:
            lines.append(f'🔗 [阅读原文]({url})')
        lines.append('')
        if content:
            lines.append(content)
        lines.append('')
        lines.append('---')
        lines.append('')

    lines.append(f'📁 **JSON已保存至：** `{filepath}`')
    lines.append(f'📊 **共 {len(news_list)} 条数据**')

    return '\n'.join(lines)


def main():
    """主入口"""
    if len(sys.argv) < 2:
        print('❌ 请指定新闻平台名称')
        sys.exit(1)

    platform = sys.argv[1]
    platform_name = platform.replace('爬取', '').replace('15条', '').replace('热点', '').replace('今日', '').replace(' ', '').strip()

    news_list = crawl_platform(platform_name)

    if not news_list:
        print(f'⚠️ {platform_name} 当前未获取到热点数据，请检查平台名称')
        sys.exit(1)

    # 保存JSON
    filepath = save_results(platform, news_list)

    # 输出到对话
    output = format_for_display(platform, news_list, filepath)
    print(output)


if __name__ == '__main__':
    main()
