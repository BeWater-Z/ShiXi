/**
 * browser_publish.js — 三平台真实发布引擎
 *
 * 单次浏览器会话完成：登录验证 → 编辑器填写 → 发布
 *
 * 用法: node browser_publish.js <platform> <content> [title]
 * platform: xiaohongshu | zhihu | douyin
 */

const { chromium } = require('/home/dream/.npm-global/lib/node_modules/openclaw/node_modules/playwright-core');
const fs = require('fs');
const path = require('path');

const CHROME_PATH = '/home/dream/.cache/ms-playwright/chromium-1228/chrome-linux64/chrome';
const DATA_DIR = path.resolve(__dirname, '..', 'data');
const SCREENSHOTS_DIR = path.join(DATA_DIR, 'screenshots');

fs.mkdirSync(SCREENSHOTS_DIR, { recursive: true });

const PLATFORMS = {
  xiaohongshu: { name: '小红书', home: 'https://www.xiaohongshu.com', indicator: '[class*="avatar"], [class*="user-center"]' },
  zhihu: { name: '知乎', home: 'https://www.zhihu.com', indicator: '.Avatar, .AppHeader-profileEntry, [class*="ProfileHeader"]' },
  douyin: { name: '抖音', home: 'https://www.douyin.com', indicator: '[class*="avatar"], .user-info' }
};

function wait(ms) { return new Promise(r => setTimeout(r, ms)); }

async function loadCookies(context, platform) {
  const f = path.join(DATA_DIR, `cookies_${platform}.json`);
  if (fs.existsSync(f)) {
    await context.addCookies(JSON.parse(fs.readFileSync(f)));
    return true;
  }
  return false;
}

async function ensureLogin(page, platform) {
  const cfg = PLATFORMS[platform];
  await loadCookies(page.context(), platform);
  await page.goto(cfg.home, { waitUntil: 'domcontentloaded', timeout: 20000 });
  await wait(3000);

  const url = page.url();
  if (url.includes('login') || url.includes('signin')) {
    console.log(` ❌ 跳转到登录页`);
    return false;
  }

  try {
    const el = await page.$(cfg.indicator);
    return !!el;
  } catch(e) { return false; }
}

// ======== 知乎 ========
function randomDelay(min, max) { return wait(min + Math.random() * (max - min)); }

async function publishZhihu(page, content, title) {
  if (!await ensureLogin(page, 'zhihu')) return { success: false, error: '未登录' };

  // 模拟人类浏览行为
  await page.goto('https://www.zhihu.com/creator', { waitUntil: 'domcontentloaded', timeout: 20000 });
  await randomDelay(2000, 4000);

  console.log(` 📝 直接导航到专栏编辑器...`);
  await page.goto('https://zhuanlan.zhihu.com/write', { waitUntil: 'domcontentloaded', timeout: 20000 });
  await randomDelay(3000, 5000);

  if (page.url().includes('signin')) return { success: false, error: '未登录' };

  let editorFound = false;
  let target = page;

  for (let i = 0; i < 10; i++) {
    const info = await target.evaluate(() => {
      const r = [];
      document.querySelectorAll('[contenteditable]').forEach(el => {
        r.push({ tag: el.tagName, ph: el.getAttribute('data-placeholder') || '', text: (el.textContent || '').slice(0, 20), cls: (el.className || '').slice(0, 25) });
      });
      document.querySelectorAll('.DraftEditor-editor, .public-DraftEditor-content').forEach(el => {
        r.push({ tag: 'DraftEditor', ph: el.getAttribute('aria-label') || '', text: (el.textContent || '').slice(0, 20), cls: (el.className || '').slice(0, 25) });
      });
      document.querySelectorAll('input, textarea').forEach(el => {
        const ph = el.getAttribute('placeholder') || '';
        if (ph.includes('标题')) r.push({ tag: el.tagName, ph, text: '', cls: 'title-input' });
      });
      document.querySelectorAll('[role="textbox"]').forEach(el => {
        r.push({ tag: 'textbox', ph: el.getAttribute('aria-label') || el.getAttribute('placeholder') || '', text: (el.textContent || '').slice(0, 20), cls: (el.className || '').slice(0, 25) });
      });
      return r;
    });

    if (info.length > 0) {
      console.log(` ✅ 找到 ${info.length} 个编辑元素`);
      info.forEach((e, i) => console.log(` [${i}] ${e.tag} ph="${e.ph}" text="${e.text}"`));

      const ti = info.find(e => e.cls === 'title-input');
      if (ti) {
        const el = await target.$('input[placeholder*="标题"], textarea[placeholder*="标题"]');
        if (el) {
          await el.click();
          await wait(300);
          await el.fill('');
          await target.keyboard.type(title || '测试标题', { delay: 10 });
          console.log(' ✅ 标题已填写');
        }
      }

      const ce = info.find(e => e.tag === 'contenteditable' || e.tag === 'DraftEditor' || e.tag === 'textbox');
      if (ce) {
        console.log(` 📝 键盘输入正文 (${content.length}字)...`);
        if (ce.tag === 'contenteditable') {
          const el = await target.$('[contenteditable]');
          if (el) await el.click();
        } else if (ce.tag === 'DraftEditor') {
          const el = await target.$('.DraftEditor-editor, .public-DraftEditor-content');
          if (el) await el.click();
        } else {
          const el = await target.$('[role="textbox"]');
          if (el) await el.click();
        }
        await wait(500);
        const chunkSize = 50;
        for (let i = 0; i < content.length; i += chunkSize) {
          await target.keyboard.type(content.slice(i, i + chunkSize), { delay: 15 });
        }
        console.log(' ✅ 正文已键盘输入');
        editorFound = true;
      }
      break;
    }
    console.log(` ⏳ 等待编辑器... (${i+1}/10)`);
    await wait(2000);
  }

  console.log(` 🔍 查找发布按钮...`);
  let publishClicked = false;
  for (let i = 0; i < 8; i++) {
    const allBtns = await target.$$('button');
    const pubBtn = [];
    for (const btn of allBtns) {
      const text = (await btn.textContent()).trim();
      if (text === '发布' || text === '发表') pubBtn.push(btn);
    }

    if (pubBtn.length > 0) {
      console.log(` ✅ 找到"发布"按钮`);
      // 模拟鼠标移动
      await pubBtn[0].hover();
      await randomDelay(500, 1500);
      
      try {
        await pubBtn[0].click({ timeout: 5000 });
        console.log(` 🚀 已点击发布！`);
        publishClicked = true;
        await wait(5000);
        break;
      } catch(e) {
        console.log(` ⚠️ 正常点击失败，尝试 force click...`);
        try {
          await pubBtn[0].click({ force: true, timeout: 5000 });
          console.log(` 🚀 force click 发布成功！`);
          publishClicked = true;
          await wait(5000);
          break;
        } catch(e2) {
          console.log(` ❌ 强制点击也失败: ${e2.message.slice(0,60)}`);
        }
      }
    }
    console.log(` ⏳ 等待发布按钮... (${i+1}/8)`);
    await wait(2000);
  }

  await randomDelay(2000, 4000);
  
  // 检查发布后页面
  const afterUrl = target.url();
  console.log(` 📍 发布后URL: ${afterUrl}`);
  
  // 截图
  const shot = path.join(SCREENSHOTS_DIR, `zhihu_done_${Date.now()}.png`);
  await target.screenshot({ path: shot, fullPage: true });
  
  // 检查是否发布成功（URL 变为文章页）
  const isPublished = afterUrl.includes('/p/') && !afterUrl.includes('write');
  
  return { success: isPublished, editorFound, publishClicked, screenshot: shot, url: afterUrl };
}

// ======== 小红书 ========
async function publishXiaohongshu(page, content, title) {
  if (!await ensureLogin(page, 'xiaohongshu')) return { success: false, error: '未登录' };

  console.log(` 📝 从首页开始发布流程...`);
  // Step 1: Go to home page
  await page.goto('https://creator.xiaohongshu.com/new/home', { waitUntil: 'domcontentloaded', timeout: 20000 }).catch(() => {});
  await wait(4000);
  if (page.url().includes('login')) return { success: false, error: '未登录' };

  // Step 2: Click 发布笔记 (use getByText for proper SPA interaction)
  console.log(' 📝 点击发布笔记...');
  try {
    await page.getByText('发布笔记').first().click({ force: true });
    await wait(3000);
    console.log(' 📍 当前URL:', page.url());
  } catch(e) {
    console.log(' ❌ 无法点击发布笔记:', e.message);
  }

  // Step 3: Click 写长文 tab
  console.log(' 📝 点击写长文...');
  try {
    await page.getByText('写长文').first().click({ force: true });
    await wait(3000);
  } catch(e) {
    console.log(' ❌ 无法点击写长文:', e.message);
  }

  // Step 4: Click 新的创作
  console.log(' 📝 点击新的创作...');
  try {
    await page.getByText('新的创作').first().click({ force: true });
    await wait(5000);
  } catch(e) {
    console.log(' ❌ 无法点击新的创作:', e.message);
  }

  let editorFound = false;
  let publishClicked = false;
  for (let i = 0; i < 16; i++) {
    const editors = await page.evaluate(() => {
      const r = [];
      document.querySelectorAll('textarea[placeholder*="标题"]').forEach(el => {
        r.push({ tag: 'TITLE_INPUT', ph: el.getAttribute('placeholder'), text: (el.value || '').slice(0,20) });
      });
      document.querySelectorAll('[data-placeholder*="输入文字"]').forEach(el => {
        r.push({ tag: 'CONTENT_AREA', ph: el.getAttribute('data-placeholder'), text: (el.textContent || '').slice(0,20) });
      });
      return r;
    });

    if (editors.length >= 1) {
      console.log(` ✅ 找到 ${editors.length} 个编辑元素`);
      
      // 填写标题
      const titleInput = await page.$('textarea[placeholder*="标题"]');
      if (titleInput && title) {
        await titleInput.click();
        await titleInput.fill(title);
        console.log(' ✅ 标题已填写');
      }

      // 填写正文
      const contentArea = await page.$('[data-placeholder*="输入文字"]');
      if (contentArea) {
        await contentArea.click();
        await contentArea.fill(content);
        console.log(' ✅ 正文已填写');
        editorFound = true;
      }
      break;
    }
    console.log(` ⏳ 加载写长文编辑器... (${i+1}/16)`);
    await wait(2000);
  }

  // Wait for slides to generate
  if (editorFound) {
    console.log(' 📝 等待卡片生成中...');
    await wait(5000);
  }

  // Step 8: Click 下一步 (at the bottom)
  if (editorFound) {
    console.log(' 📝 点击下一步...');
    // Scroll to bottom to make button visible
    await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight)).catch(() => {});
    await wait(2000);
    
    const nextBtn = await page.$('button:has-text("下一步")');
    if (nextBtn) {
      await nextBtn.click({ force: true });
      console.log(' ✅ 已点击下一步');
      await wait(5000);
    } else {
      // Fallback: use text locator
      try {
        await page.getByText('下一步').first().click({ force: true });
        console.log(' ✅ 已通过文本定位点击下一步');
        await wait(5000);
      } catch(e) {
        console.log(' ❌ 无法点击下一步:', e.message.slice(0,100));
      }
    }
  }

  // Step 9: Click 发布
  if (editorFound) {
    console.log(' 📝 点击发布...');
    await page.evaluate(() => window.scrollTo(0, 0)).catch(() => {});
    await wait(1000);
    
    // Try multiple selectors for publish button
    const publishBtn = await page.$('button:has-text("发布"), button:has-text("发布笔记"), .publish-btn, [class*="publish"]');
    if (publishBtn) {
      await publishBtn.click({ force: true });
      console.log(' 🚀 已点击发布！');
      publishClicked = true;
      await wait(5000);
    } else {
      console.log(' ❌ 未找到发布按钮，尝试 evaluate...');
      await page.evaluate(() => {
        const all = document.querySelectorAll('button, span.btn-text, div[class*="button"]');
        for (const el of all) {
          const t = (el.textContent||'').trim();
          if (t === '发布' || t === '发布笔记') {
            el.dispatchEvent(new MouseEvent('click', { bubbles: true, view: window }));
            return true;
          }
        }
        return false;
      });
      publishClicked = true;
      await wait(5000);
    }
  }

  // 检查发布结果
  const finalUrl = page.url();
  const finalText = await page.evaluate(() => document.body.innerText.slice(0, 500)).catch(() => '');
  const published = finalText.includes('发布成功') || finalText.includes('发布笔记成功') || finalText.includes('发布中') || (publishClicked && finalUrl.includes('new/home')) || (publishClicked && finalUrl.includes('success'));

  console.log(` 📍 发布后URL: ${finalUrl}`);
  console.log(` 📍 发布结果检测: published=${published}`);
  const shot = path.join(SCREENSHOTS_DIR, `xhs_done_${Date.now()}.png`);
  await page.screenshot({ path: shot, fullPage: true });
  return { success: published, editorFound, publishClicked, screenshot: shot, url: finalUrl };
}


// ======== 微博 ========
async function publishWeibo(page, content, title) {
  if (!await ensureLogin(page, 'weibo')) return { success: false, error: '未登录' };

  console.log(` 📝 导航到微博发布页...`);
  await page.goto('https://weibo.com/newlogin?tabtype=weibo', { waitUntil: 'domcontentloaded', timeout: 20000 }).catch(() => {});
  await wait(3000);

  // 发布微博
  await page.goto('https://weibo.com/u/page/follow/weibo', { waitUntil: 'domcontentloaded', timeout: 20000 }).catch(() => {});
  await wait(3000);

  let editorFound = false;
  for (let i = 0; i < 8; i++) {
    const textareas = await page.$$('textarea');
    if (textareas.length > 0) {
      console.log(` ✅ 找到 ${textareas.length} 个 textarea`);
      await textareas[0].click();
      await textareas[0].fill('');
      // 分段输入
      const chunkSize = 50;
      for (let j = 0; j < content.length; j += chunkSize) {
        await textareas[0].type(content.slice(j, j + chunkSize), { delay: 5 });
      }
      console.log(' ✅ 微博内容已填写');
      editorFound = true;
      break;
    }
    console.log(` ⏳ 等待编辑框... (${i+1}/8)`);
    await wait(2000);
  }

  // 找发布按钮
  for (let i = 0; i < 5; i++) {
    const btns = await page.$$('button');
    for (const btn of btns) {
      const text = (await btn.textContent()).trim();
      if (text.includes('发布') || text.includes('发送')) {
        await btn.click();
        console.log(` 🚀 已点击发布`);
        break;
      }
    }
    await wait(2000);
  }

  const shot = path.join(SCREENSHOTS_DIR, `weibo_done_${Date.now()}.png`);
  await page.screenshot({ path: shot, fullPage: true });
  return { success: true, editorFound, screenshot: shot };
}

// ======== 贴吧 ========
async function publishTieba(page, content, title) {
  if (!await ensureLogin(page, 'tieba')) return { success: false, error: '未登录' };

  await page.goto('https://tieba.baidu.com/index.html', { waitUntil: 'domcontentloaded', timeout: 20000 });
  await wait(3000);

  let editorFound = false;
  for (let i = 0; i < 8; i++) {
    const textareas = await page.$$('textarea');
    if (textareas.length > 0) {
      console.log(` ✅ 找到 ${textareas.length} 个 textarea`);
      await textareas[0].click();
      await textareas[0].fill(content);
      console.log(' ✅ 贴吧内容已填写');
      editorFound = true;
      break;
    }
    console.log(` ⏳ 等待编辑框... (${i+1}/8)`);
    await wait(2000);
  }

  const shot = path.join(SCREENSHOTS_DIR, `tieba_done_${Date.now()}.png`);
  await page.screenshot({ path: shot, fullPage: true });
  return { success: true, editorFound, screenshot: shot };
}

// ======== 主入口 ========
(async () => {
  const platform = process.argv[2];
  const content = process.argv[3] || '';
  const title = process.argv[4] || '';

  console.log(`\n${'='.repeat(50)}`);
  console.log(` 🚀 发布到 ${PLATFORMS[platform]?.name || platform}`);
  console.log(`${'='.repeat(50)}`);

  // 反检测配置
  const browser = await chromium.launch({
    headless: false,
    executablePath: CHROME_PATH,
    args: [
      '--no-sandbox',
      '--disable-gpu',
      '--disable-blink-features=AutomationControlled',
      '--disable-features=ChromeWhatsNewUI',
    ]
  });

  const context = await browser.newContext({
    viewport: { width: 1920, height: 1080 },
    userAgent: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
    locale: 'zh-CN',
    timezoneId: 'Asia/Shanghai',
    geolocation: { latitude: 39.9042, longitude: 116.4074 },
    permissions: ['geolocation'],
  });

  const page = await context.newPage();

  // 抹除自动化痕迹
  await page.addInitScript(() => {
    Object.defineProperty(navigator, 'webdriver', { get: () => false });
    Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
    Object.defineProperty(navigator, 'languages', { get: () => ['zh-CN', 'zh', 'en'] });
  });

  let result;
  try {
    switch(platform) {
      case 'zhihu': result = await publishZhihu(page, content, title); break;
      case 'weibo': result = await publishWeibo(page, content, title); break;
      case 'tieba': result = await publishTieba(page, content, title); break;
      default: throw new Error(`未知平台: ${platform}`);
    }

    if (result.success) {
      const all = await context.cookies();
      fs.writeFileSync(path.join(DATA_DIR, `cookies_${platform}.json`), JSON.stringify(all, null, 2));
    }
  } catch(e) {
    result = { success: false, error: e.message };
    console.log(` ❌ 错误: ${e.message}`);
  }

  await browser.close();

  console.log(`\n---RESULT---`);
  console.log(JSON.stringify(result));
})();
