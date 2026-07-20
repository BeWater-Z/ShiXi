/**
 * browser_engine.js — Playwright 浏览器操作引擎
 * 被 publisher.py 通过 subprocess 调用
 *
 * 用法: node browser_engine.js <action> <params.json>
 *
 * actions:
 * check_xvfb — 检查虚拟显示
 * check_login — 检查登录态 params: { platform }
 * login — 执行登录 params: { platform, username, password }
 * publish — 发布内容 params: { platform, content, title }
 * screenshot — 截图 params: { path }
 * test — 测试 params: { url }
 */

const { chromium } = require('/home/dream/.npm-global/lib/node_modules/openclaw/node_modules/playwright-core');
const fs = require('fs');
const path = require('path');

const CHROME_PATH = '/home/dream/.cache/ms-playwright/chromium-1228/chrome-linux64/chrome';
const DATA_DIR = path.resolve(__dirname, '..', 'data');
const SCREENSHOTS_DIR = path.join(DATA_DIR, 'screenshots');

fs.mkdirSync(SCREENSHOTS_DIR, { recursive: true });

// 平台配置
const PLATFORMS = {

  zhihu: {
    name: '知乎',
    home: 'https://www.zhihu.com',
    loginUrl: 'https://www.zhihu.com/signin',
    publishUrl: 'https://www.zhihu.com/creator',
    loginIndicator: '.Avatar, [class*="UserAvatar"]',
  },,  weibo: {
    name: '微博',
    home: 'https://www.weibo.com',
    loginUrl: 'https://www.weibo.com/login',
    publishUrl: 'https://weibo.com/newlogin',
    loginIndicator: '.name, [class*="userInfo"], [node-type*="user"]',
  },
  tieba: {
    name: '贴吧',
    home: 'https://tieba.baidu.com',
    loginUrl: 'https://tieba.baidu.com/index.html',
    publishUrl: 'https://tieba.baidu.com/index.html',
    loginIndicator: '.user-name, [class*="user"]',
  },

  douyin: {
    name: '抖音',
    home: 'https://www.douyin.com',
    loginUrl: 'https://www.douyin.com/login',
    publishUrl: 'https://creator.douyin.com',
    loginIndicator: '[class*="avatar"], [class*="user-info"]',
  }
};

async function launchBrowser() {
  return await chromium.launch({
    headless: false,
    executablePath: CHROME_PATH,
    args: ['--no-sandbox', '--disable-gpu']
  });
}

// ======== Actions ========

async function actionCheckXvfb(params) {
  const display = process.env.DISPLAY || ':99';
  return { ok: true, display, message: `DISPLAY=${display}` };
}

async function actionCheckLogin(params) {
  const platform = params.platform;
  const cfg = PLATFORMS[platform];
  if (!cfg) return { ok: false, error: `未知平台: ${platform}` };

  const browser = await launchBrowser();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });

  try {
    await page.goto(cfg.home, { waitUntil: 'domcontentloaded', timeout: 15000 });
    await page.waitForTimeout(2000);

    const indicator = cfg.loginIndicator;
    const isLoggedIn = await page.$(indicator) !== null;
    const currentUrl = page.url();
    const redirectedToLogin = currentUrl.includes('login') || currentUrl.includes('signin');
    const loggedIn = isLoggedIn || !redirectedToLogin;

    return { ok: true, loggedIn, platform, url: currentUrl };
  } catch (e) {
    return { ok: false, error: e.message };
  } finally {
    await browser.close();
  }
}

async function actionLogin(params) {
  const { platform, username, password } = params;
  const cfg = PLATFORMS[platform];
  if (!cfg) return { ok: false, error: `未知平台: ${platform}` };

  const browser = await launchBrowser();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });

  try {
    await page.goto(cfg.loginUrl, { waitUntil: 'domcontentloaded', timeout: 15000 });
    console.log(`🔑 请在打开的浏览器窗口中手动登录 ${cfg.name}`);
    console.log(`⏳ 等待登录完成（最多120秒）...`);

    let loggedIn = false;
    for (let i = 0; i < 24; i++) {
      await page.waitForTimeout(5000);
      const indicator = cfg.loginIndicator;
      loggedIn = await page.$(indicator) !== null;
      if (loggedIn) break;
      const currentUrl = page.url();
      if (!currentUrl.includes('login') && !currentUrl.includes('signin') && !currentUrl.includes('passport')) {
        loggedIn = true;
        break;
      }
    }

    if (loggedIn) {
      const cookies = await page.context().cookies();
      const cookieFile = path.join(DATA_DIR, `cookies_${platform}.json`);
      fs.writeFileSync(cookieFile, JSON.stringify(cookies, null, 2));
      console.log(`✅ 登录成功！Cookies已保存`);

      const screenshot = path.join(SCREENSHOTS_DIR, `login_${platform}.png`);
      await page.screenshot({ path: screenshot });

      return { ok: true, loggedIn: true, screenshot, cookieFile };
    } else {
      return { ok: false, error: '登录超时（120秒）' };
    }
  } catch (e) {
    return { ok: false, error: e.message };
  } finally {
    await browser.close();
  }
}

async function actionPublish(params) {
  const { platform, content, title } = params;
  const cfg = PLATFORMS[platform];
  if (!cfg) return { ok: false, error: `未知平台: ${platform}` };

  const browser = await launchBrowser();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });

  try {
    const cookieFile = path.join(DATA_DIR, `cookies_${platform}.json`);
    if (fs.existsSync(cookieFile)) {
      const cookies = JSON.parse(fs.readFileSync(cookieFile, 'utf-8'));
      await page.context().addCookies(cookies);
    }

    await page.goto(cfg.publishUrl, { waitUntil: 'domcontentloaded', timeout: 15000 });
    await page.waitForTimeout(3000);

    const preScreenshot = path.join(SCREENSHOTS_DIR, `${platform}_publish_${Date.now()}.png`);
    await page.screenshot({ path: preScreenshot });

    console.log(`📝 已导航到 ${cfg.name} 发布页面`);
    console.log(`📸 发布前截图: ${preScreenshot}`);

    return { ok: true, platform, screenshot: preScreenshot, publishUrl: cfg.publishUrl };
  } catch (e) {
    try {
      const errScreenshot = path.join(SCREENSHOTS_DIR, `${platform}_error_${Date.now()}.png`);
      await page.screenshot({ path: errScreenshot });
      return { ok: false, error: e.message, screenshot: errScreenshot };
    } catch {
      return { ok: false, error: e.message };
    }
  } finally {
    await browser.close();
  }
}

async function actionScreenshot(params) {
  const { path: savePath, url } = params;
  const browser = await launchBrowser();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });

  try {
    if (url) {
      await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 15000 });
      await page.waitForTimeout(2000);
    }
    const sp = savePath || path.join(SCREENSHOTS_DIR, `screenshot_${Date.now()}.png`);
    await page.screenshot({ path: sp });
    return { ok: true, screenshot: sp };
  } catch (e) {
    return { ok: false, error: e.message };
  } finally {
    await browser.close();
  }
}

async function actionVerifyCookies(params) {
  const { platform } = params;
  const cfg = PLATFORMS[platform];
  if (!cfg) return { ok: false, error: `未知平台: ${platform}` };

  const cookieFile = path.join(DATA_DIR, `cookies_${platform}.json`);
  if (!fs.existsSync(cookieFile)) {
    return { ok: false, error: '无cookie文件', loggedIn: false };
  }

  const browser = await launchBrowser();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });

  try {
    const cookies = JSON.parse(fs.readFileSync(cookieFile, 'utf-8'));
    await page.context().addCookies(cookies);
    await page.goto(cfg.home, { waitUntil: 'domcontentloaded', timeout: 15000 });
    await page.waitForTimeout(3000);

    const indicator = cfg.loginIndicator;
    const isLoggedIn = await page.$(indicator) !== null;
    const currentUrl = page.url();
    const redirectedToLogin = currentUrl.includes('login') || currentUrl.includes('signin');
    const loggedIn = isLoggedIn || !redirectedToLogin;

    if (loggedIn) {
      const allCookies = await page.context().cookies();
      fs.writeFileSync(cookieFile, JSON.stringify(allCookies, null, 2));
      console.log(`✅ 已重新导出完整 cookie（含 httponly），共 ${allCookies.length} 条`);
    }

    const screenshot = path.join(SCREENSHOTS_DIR, `verify_${platform}_${Date.now()}.png`);
    await page.screenshot({ path: screenshot });

    return { ok: true, loggedIn, platform, screenshot, url: currentUrl, cookieCount: cookies.length };
  } catch (e) {
    return { ok: false, error: e.message, loggedIn: false };
  } finally {
    await browser.close();
  }
}

async function actionCookieInfo(params) {
  const { platform } = params;
  const cookieFile = path.join(DATA_DIR, `cookies_${platform}.json`);

  if (!fs.existsSync(cookieFile)) {
    return { ok: false, error: '无cookie文件', exists: false };
  }

  const cookies = JSON.parse(fs.readFileSync(cookieFile, 'utf-8'));
  const now = Math.floor(Date.now() / 1000);
  let validCount = 0, expiredCount = 0;
  let earliestExpiry = null;

  const samples = cookies.slice(0, 5).map(c => {
    const val = c.value || '';
    const masked = val.length > 10 ? val.slice(0, 4) + '****' + val.slice(-4) : '****';
    const expired = c.expires && c.expires < now;
    if (expired) expiredCount++;
    else validCount++;
    if (c.expires && (!earliestExpiry || c.expires < earliestExpiry)) earliestExpiry = c.expires;
    return {
      name: c.name,
      domain: c.domain,
      value_masked: masked,
      path: c.path,
      expires: c.expires ? new Date(c.expires * 1000).toISOString() : '永久',
      expired: !!expired,
      httpOnly: !!c.httpOnly,
      secure: !!c.secure
    };
  });

  return {
    ok: true, exists: true, platform,
    total: cookies.length, valid: validCount, expired: expiredCount,
    earliestExpiry: earliestExpiry ? new Date(earliestExpiry * 1000).toISOString() : null,
    samples
  };
}

async function actionTest(params) {
  const url = params.url || 'https://www.baidu.com';
  const browser = await launchBrowser();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });

  try {
    await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 15000 });
    const title = await page.title();
    const screenshot = path.join(SCREENSHOTS_DIR, `test_${Date.now()}.png`);
    await page.screenshot({ path: screenshot });
    return { ok: true, title, url, screenshot };
  } catch (e) {
    return { ok: false, error: e.message };
  } finally {
    await browser.close();
  }
}

// ======== 主入口 ========
const action = process.argv[2];
const params = process.argv[3] ? JSON.parse(process.argv[3]) : {};

const actions = {
  check_xvfb: actionCheckXvfb,
  check_login: actionCheckLogin,
  login: actionLogin,
  publish: actionPublish,
  screenshot: actionScreenshot,
  test: actionTest,
  verify_cookies: actionVerifyCookies,
  cookie_info: actionCookieInfo,
};

(async () => {
  const handler = actions[action];
  if (!handler) {
    console.error(`未知操作: ${action}`);
    process.exit(1);
  }

  try {
    const result = await handler(params);
    console.log('\n---RESULT---');
    console.log(JSON.stringify(result));
  } catch (e) {
    console.error(e);
    process.exit(1);
  }
})();
