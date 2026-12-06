// ==UserScript==
// @name         PeekGate 签名链接生成器
// @match        https://mp.weixin.qq.com/*
// @match        https://zhuanlan.zhihu.com/*
// @match        https://www.zhihu.com/question/*
// @grant        GM_setClipboard
// @grant        GM_registerMenuCommand
// ==/UserScript==

(async function() {
    const MASTER_KEY = "change-me-to-a-random-64-char-secret";
    const API_HOST = "https://peek.your-domain.top";

    async function copySignedUrl() {
        const targetUrl = window.location.href;
        const expires = Math.floor(Date.now() / 1000) + 1800; // 30分钟有效

        const enc = new TextEncoder();
        const key = await crypto.subtle.importKey(
            "raw", enc.encode(MASTER_KEY), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]
        );
        const sigBuf = await crypto.subtle.sign("HMAC", key, enc.encode(`${expires}:${targetUrl}`));
        const sigHex = Array.from(new Uint8Array(sigBuf))
            .map(b => b.toString(16).padStart(2, "0")).join("").slice(0, 16);

        const finalUrl = `${API_HOST}/${expires}-${sigHex}/${targetUrl}`;
        GM_setClipboard(finalUrl);
        alert("已复制 30 分钟有效的 AI 抓取链接！");
    }

    GM_registerMenuCommand("📋 复制 AI 抓取链接", copySignedUrl);
})();