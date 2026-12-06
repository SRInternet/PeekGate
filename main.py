# main.py
import asyncio
import hashlib
import hmac
import html
import os
import re
import time
from urllib.parse import urlparse
from dotenv import load_dotenv

from bs4 import BeautifulSoup
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from playwright.async_api import async_playwright
from browser_guardian import ensure_browser_running
from pathlib import Path
import trafilatura

ensure_browser_running()
app = FastAPI()

load_dotenv()
master_key_str = os.environ.get("FETCH_MASTER_KEY", "").strip()
if not master_key_str:
    raise RuntimeError('Please set "FETCH_MASTER_KEY" in your .env or environment variables.')

MASTER_KEY = master_key_str.encode("utf-8")

_default_domains = "mp.weixin.qq.com,zhuanlan.zhihu.com,www.zhihu.com"
ALLOWED_DOMAINS = {
    d.strip().lower()
    for d in os.environ.get("ALLOWED_DOMAINS", _default_domains).split(",")
    if d.strip()
}

# 简单内存缓存 {url: (timestamp, clean_html)}
CACHE: dict[str, tuple[float, str]] = {}
BROWSER_LOCK = asyncio.Lock()
FAVICON_PATH = Path(__file__).parent / "favicon.svg"

def normalize_target_url(raw_url: str) -> str:
    # 修复 Caddy/Cloudflare 反向代理可能把 path 里的 "https://" 折叠成 "https:/" 的问题
    return re.sub(r"^(https?):/+", r"\1://", raw_url)


def verify_signature(expires: int, sig: str, target_url: str) -> bool:
    if time.time() > expires:
        return False
    payload = f"{expires}:{target_url}".encode("utf-8")
    expected = hmac.new(MASTER_KEY, payload, hashlib.sha256).hexdigest()[:16]
    return hmac.compare_digest(sig, expected)


def extract_clean_html(raw_html: str, url: str) -> str:
    # 1. 针对微信公众号
    title = ""
    soup = BeautifulSoup(raw_html, "html.parser")
    if "mp.weixin.qq.com" in url:
        t_node = soup.select_one("#activity-name")
        title = t_node.get_text(strip=True) if t_node else ""
    elif "zhihu.com" in url:
        t_node = soup.select_one("h1.Post-Title, h1.QuestionHeader-title")
        title = t_node.get_text(strip=True) if t_node else ""

    # 2. trafilatura 提取纯净 Markdown/文本
    raw_md = trafilatura.extract(
        raw_html,
        output_format="markdown",
        include_links=True,
        include_tables=True,
        favor_precision=True,
    )
    if not raw_md:
        raise HTTPException(
            status_code=502,
            detail="Failed to extract valid content. The page may need verification or failed to load.",
        )

    extracted = re.sub(r"\[([^\]]+)\]\(https://zhida\.zhihu\.com/[^)]+\)", r"\1", raw_md)

    # 3. 包一层极纯 HTML 返回
    safe_title = html.escape(title or "Article")
    final_text = f"# {title}\n\n{extracted}" if title else extracted
    safe_body = html.escape(final_text)
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="utf-8"><title>{safe_title}</title>
  <link rel="icon" type="image/svg+xml" href="/favicon.svg">
</head>
<body><article><pre style="white-space: pre-wrap;">{safe_body}</pre></article></body>
</html>"""

@app.get("/favicon.svg", include_in_schema=False)
@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    if FAVICON_PATH.exists():
        return FileResponse(FAVICON_PATH, media_type="image/svg+xml")
    return Response(status_code=204)

@app.get("/robots.txt")
def robots():
    return Response("User-agent: *\nAllow: /\n", media_type="text/plain")

@app.get("/{expires}-{sig}/{rest:path}")
async def fetch_article(expires: int, sig: str, request: Request):
    # 直接从原始 URL 切片，完整保留 ?__biz=...&mid=... 等 Query 参数
    full_path = request.url.path
    if request.url.query:
        full_path += f"?{request.url.query}"

    prefix = f"/{expires}-{sig}/"
    if not full_path.startswith(prefix):
        raise HTTPException(status_code=400, detail="Bad URL format")

    target_url = normalize_target_url(full_path[len(prefix):])

    # 1. 白名单防 SSRF
    parsed = urlparse(target_url)
    if parsed.scheme not in {"http", "https"} or parsed.hostname not in ALLOWED_DOMAINS:
        raise HTTPException(status_code=403, detail="Domain not allowed")

    # 2. 验证自动过期签名
    if not verify_signature(expires, sig, target_url):
        raise HTTPException(status_code=403, detail="Expired or invalid signature")

    # 3. 命中缓存直接返回
    bypass_cache = "no-cache" in request.headers.get("cache-control", "").lower()
    if not bypass_cache and target_url in CACHE and time.time() - CACHE[target_url][0] < int(os.environ.get("CACHE_TTL", 3600)):
        raw_html = CACHE[target_url][1]
    else:
        # 4. 排队接管 Chrome for Testing 抓取
        async with BROWSER_LOCK:
            async with async_playwright() as p:
                browser = await p.chromium.connect_over_cdp(f"http://{os.environ.get('CHROMIUM_ADDRESS', '127.0.0.1')}:{os.environ.get('CHROMIUM_PORT', '9222')}")
                context = browser.contexts[0]
                page = await context.new_page()
                try:
                    await page.goto(target_url, wait_until="domcontentloaded", timeout=20000)
                    # 针对不同平台等待正文节点渲染
                    if "mp.weixin.qq.com" in target_url:
                        await page.wait_for_selector("#js_content", timeout=10000)
                    elif "zhihu.com" in target_url:
                        await page.wait_for_selector(".Post-RichText, .RichContent-inner", timeout=10000)
                    await page.wait_for_timeout(1000)  # 延迟 1s 的加载
                    raw_html = await page.content()
                finally:
                    await page.close()

        if len(CACHE) > 100: 
            CACHE.clear()
        CACHE[target_url] = (time.time(), raw_html)

    clean_html = extract_clean_html(raw_html, target_url)
    return Response(clean_html, media_type="text/html; charset=utf-8")