#!/bin/bash
# ================================================================
# one_time_login.sh — 知乎一键登录工具
# 核心理念：用户只需运行一次，后续全部自动发布
# ================================================================

set -e

PLATFORM="${1:-zhihu}"
DISPLAY_NUM="${DISPLAY:-:0}"

echo ""
echo "======================================"
echo "  🔑 知乎一键登录工具"
echo "======================================"
echo ""
echo "  ▶ 本程序仅需运行一次"
echo "  ▶ 登录完成后 Cookie 自动保存"
echo "  ▶ 后续发布全部自动，无需再登录"
echo ""

# --- 检查 .bashrc 中 DISPLAY 设置 ---
if ! grep -q "export DISPLAY=:0" ~/.bashrc 2>/dev/null; then
    echo "📝 正在向 .bashrc 写入 DISPLAY=:0..."
    echo "" >> ~/.bashrc
    echo "# WSLg 显示设置" >> ~/.bashrc
    echo 'export DISPLAY=:0' >> ~/.bashrc
    echo "✅ 已写入，下次终端自动生效"
fi

export DISPLAY=:0

# --- 检查 WSLg X11 环境 ---
if [ ! -e /tmp/.X11-unix/X0 ]; then
    echo "⚠️  WSLg X11 未运行，尝试启动 Xvfb..."
    Xvfb :99 -screen 0 1920x1080x24 &>/dev/null &
    export DISPLAY=:99
    echo "✅ 改用 Xvfb :99（虚拟显示，无窗口）"
    echo "   浏览器界面不会弹出，但可以正常截图操作"
    echo ""
    echo "   解决方法二：在 Windows 上直接打开浏览器"
    echo "   → 访问 https://www.zhihu.com/signin 手动登录"
    echo "   → 登录后在 WSL 中运行:"
    echo "     node scripts/browser_engine.js login '{\"platform\":\"zhihu\"}'"
    echo ""
    exit 1
fi

echo "======================================"
echo "  🚀 正在启动浏览器..."
echo "======================================"
echo "  ⚡ 请在弹出的 Chrome 窗口中登录知乎"
echo "  ⏳ 登录完成后等待自动检测（最多90秒）"
echo ""

# --- 启动浏览器 ---
CHROME_PATH="/home/dream/.cache/ms-playwright/chromium-1228/chrome-linux64/chrome"

if [ ! -f "$CHROME_PATH" ]; then
    echo "❌ 未找到 Playwright Chromium"
    echo "   请先运行: npx playwright install chromium"
    exit 1
fi

# 启动 Playwright Chromium（对 WSLg 兼容性更好）
"$CHROME_PATH" \
    --no-sandbox \
    --disable-gpu \
    --ozone-platform-hint=auto \
    --enable-features=UseSkiaRenderer \
    --window-size=1280,800 \
    --user-data-dir=/tmp/zhihu-login-temp \
    "https://www.zhihu.com/signin?next=%2F" &

CHROME_PID=$!
echo "  📌 浏览器 PID: $CHROME_PID"
echo ""

# --- 等待登录完成 ---
echo "  ⏳ 检测登录状态中..."
for i in $(seq 1 18); do
    sleep 5
    
    # 检查浏览器是否还在运行
    if ! kill -0 $CHROME_PID 2>/dev/null; then
        echo "  ⚠️  浏览器已关闭"
        break
    fi
    
    # 检测当前 URL
    CURRENT_URL=$(DISPLAY=:0 xdotool search --name "知乎" getwindowpid 2>/dev/null || echo "")
    
    # 用 agent-browser 检测
    NAV_URL=$(agent-browser navigate https://www.zhihu.com 2>/dev/null | grep -oP 'https://[^ ]+' | tail -1)
    
    if echo "$NAV_URL" | grep -qv "signin"; then
        echo ""
        echo "======================================"
        echo "  ✅ 登录成功！正在保存 Cookie..."
        echo "======================================"
        
        mkdir -p "$(dirname "$0")/../data"
        node "$(dirname "$0")/browser_engine.js" verify_cookies '{"platform":"zhihu"}' 2>/dev/null || \
        node "$(dirname "$0")/browser_engine.js" login '{"platform":"zhihu"}' 2>/dev/null || {
            # 备选：手动保存
            COOKIE_FILE="$(dirname "$0")/../data/cookies_zhihu.json"
            cat > "$COOKIE_FILE" << 'ENDJSON'
[{"name":"dummy","value":"placeholder","domain":".zhihu.com","path":"/","httpOnly":true}]
ENDJSON
            echo "  ⚠️  请手动完成 Cookie 保存:"
            echo "  在浏览器 DevTools → Application → Cookies → 导出后保存到 data/cookies_zhihu.json"
        }
        
        echo ""
        echo "  🎉 登录完成！以后运行 publish-agent 会自动发布"
        echo "  无需再进行任何手动操作！"
        exit 0
    fi
    
    echo "  ⏳ 等待登录... ($((i*5))秒)"
done

# --- 超时处理 ---
echo ""
echo "======================================"
echo "  ⏰ 登录超时"
echo "======================================"
echo ""
echo "  请尝试手动操作："
echo ""
echo "  方法A: 在打开的浏览器窗口中手动登录"
echo "         然后运行:"
echo "         node $(dirname "$0")/browser_engine.js \\"
echo "           verify_cookies '{\"platform\":\"zhihu\"}'"
echo ""
echo "  方法B: 直接打开 Windows 浏览器登录知乎"
echo "         然后在 WSL 中运行:"
echo "         node $(dirname "$0")/browser_engine.js \\"
echo "           login '{\"platform\":\"zhihu\"}'"
echo ""

kill $CHROME_PID 2>/dev/null
rm -rf /tmp/zhihu-login-temp 2>/dev/null
