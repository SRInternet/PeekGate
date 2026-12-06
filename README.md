<div align="center">
  <img src="./favicon.svg" alt="PeekGate Logo" width="96" height="96" />
  <h1>PeekGate</h1>
  <p><strong>为 AI 打造的私有无限制阅读网关 —— 让模型零阻力直读任何长文</strong></p>
  <p><em>A self-hosted, HMAC-presigned browser gateway that lets any AI peek behind walled gardens.</em></p>

  <p>
    <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python" />
    <img src="https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI" />
    <img src="https://img.shields.io/badge/Playwright-CDP-2EAD33?style=flat-square&logo=playwright&logoColor=white" alt="Playwright" />
    <img src="https://img.shields.io/badge/License-MIT-yellow?style=flat-square" alt="License" />
  </p>
</div>

---

## 💡 PeekGate 是干什么的

日常用 AI 总结或分析深度文章时，你会遇到：

1. **AI 的 URL Context 抓不到：** 公众号、知H等平台有严格的登录墙、机房 IP 封锁与动态渲染，官方搜索和常规云端爬虫经常吃闭门羹。
2. **或者试试手动投喂：**
   * **长截图：** 文章太长需要反复切片，极耗视觉 Token，还容易漏字；
   * **保存完整网页：** 动辄 **十几 MB**，塞满 CSS、JS 和 Base64 垃圾，既发不出去又会瞬间撑爆上下文。

**PeekGate 的投喂：** 接管你本地自带的 **Edge / Chrome / 其他 Chromium 浏览器** 去加载网页，把十几 MB 的网页蒸馏成 **几 KB 的 Markdown**，再通过一个 **30 分钟自动过期的加密预签名链接** 吐给任意 AI。

| 投喂方式 | 突破墙体 | 文件体积 / Token 消耗 | 上下文污染 | 密钥安全 |
| :--- | :---: | :---: | :---: | :---: |
| AI 官方 Search / Fetch | ❌ 经常失败 | ✅ 低 | ✅ 干净 | — |
| 网页长截图 | ✅ 可以 | ❌ 极高（包括切片） | ❌ 污染严重 | — |
| 浏览器保存网页 (`.html`) | ✅ 可以 | ❌ **10MB+**（经常发不出去） | ❌ 印度级污染 | — |
| **PeekGate** | **✅ 可以** | **✅ 低**（平均 <10KB） | **✅ 干净** | **✅ 主密钥永不上网** |

---

## ✨ PeekGate 是怎么干的

* **🌐 原生浏览器接管（CDP）：**
  直接探测并拉起系统自带的 **Microsoft Edge** 或 **其他 Chromium 浏览器**，并使用纯净的**隔离浏览器环境**。
* **💧 内容蒸馏：**
  基于 `Trafilatura` + `BeautifulSoup` 提取标题与 Markdown 正文，包一层零 CSS/JS 的 HTML 返回，兼容市面上绝大多数 AI 的 URL Context 工具。
* **🔐 S3 预签名 URL：**
  * 仿对象存储预签名机制，**`FETCH_MASTER_KEY` 只保存在你的服务端和本地油猴脚本中，AI 永远看不到主密钥**。
  * 每次复制链接时，油猴脚本在本地用 `HMAC-SHA256` 算出 **30 分钟后自动失效 + 锁定单篇 URL** 的临时签名。无需登录服务器定期换密钥，链接留在 AI 聊天记录里也无惧泄露。
* **🛡️ 抗风控与开发友好缓存：**
  * 严格的 `ALLOWED_DOMAINS` 目标域名白名单。
  * 内置 `raw_html` 原始网页缓存（防止频繁打开目标网站触发风控，也支持在浏览器按 **`Ctrl + F5`** 硬刷新穿透缓存）。

---

## ⚙️ PeekGate 是怎么做到的

```text
[你正在看文章]
        │
        ▼  点击油猴菜单，本地 Web Crypto 计算 30 分钟有效 HMAC 签名
[生成临时链接: https://你的域名.top/{expires}-{sig}/https://...]
        │
        ▼  直接粘贴发给 AI
[AI 网页读取工具发起 GET 请求]
        │
        ▼  Caddy / Cloudflare Tunnel 转发
[PeekGate (FastAPI)] ──▶ 校验白名单 & 签名未过期 & 缓存未命中
        │
        ▼  通过 CDP 端口排队接管后台常驻 Edge/Chromium 打开新标签页
[拿取渲染后完整 DOM] ──▶ Trafilatura 提取 + 清洗垃圾外链 ──▶ 关闭标签页
        │
        ▼
[返回 HTML/Markdown 给 AI]
```

---

## 🚀 像火箭一样快的部署方法

### 1. 克隆项目与安装依赖

```bash
git clone https://github.com/SRInternet/PeekGate.git
cd PeekGate

# 建议使用虚拟环境
python -m venv .venv

pip install -r requirements.txt
```
> **提示：** 无需执行 `playwright install`，PeekGate 会直接调用你系统已有的 Edge 或 Chrome。

### 2. 配置环境变量

复制模板文件并生成一把随机主密钥：

```bash
# Windows CMD / PowerShell
copy .env.example .env

# 生成 64 位随机主密钥
python -c "import secrets; print(secrets.token_hex(32))"
```

打开 `.env` 文件填入配置：

| 变量名 | 必填 | 默认值 | 说明 |
| :--- | :---: | :--- | :--- |
| `FETCH_MASTER_KEY` | ✅ | — | 刚刚生成的随机主密钥（切勿泄露） |
| `ALLOWED_DOMAINS` | ❌ | `mp.weixin.qq.com,zhuanlan.zhihu.com,www.zhihu.com` | 允许抓取的目标域名白名单，英文逗号分隔 |
| `CACHE_TTL` | ❌ | `3600` | 原始网页内存缓存时间（秒），设 `0` 则关闭缓存 |
| `CHROMIUM_ADDRESS` | ❌ | `127.0.0.1` | 浏览器 CDP 调试地址 |
| `CHROMIUM_PORT` | ❌ | `9222` | 浏览器 CDP 调试端口 |
| `BROWSER_PROFILE_DIR` | ❌ | `./browser-profile` | 独立浏览器数据目录（与你日常上网完全隔离） |
| `BROWSER_PATH` | ❌ | 自动探测 | 可手动指定 `chrome.exe` / `msedge.exe` 路径 |

### 3. 启动 PeekGate

```bash
uvicorn main:app --host 127.0.0.1 --port 8693
```

**首次启动必看：**
1. 启动后会自动弹出一个干净的隔离浏览器窗口。
2. 建议在这个窗口里**手动扫码登录一次各大平台网站**，然后把窗口**最小化**留在后台即可（登录态会保存在 `browser-profile` 中，重启不丢失）。

> ⚠️ **Windows 开发者注意：**
> * 在 Windows 上**不要使用 `uvicorn --reload`**，它会导致事件循环切换从而触发 Playwright 报 `NotImplementedError`。
> * 如果你想在改代码时开启热重载，且避免被浏览器频繁写入 `browser-profile` 触发死循环重启，请使用：
>   ```bash
>   watchfiles --filter python --ignore-paths browser-profile "uvicorn main:app --host 127.0.0.1 --port 8693"
>   ```

### 4. 安装浏览器油猴脚本

1. 在你日常看文章的浏览器中安装 [Tampermonkey (油猴)](https://www.tampermonkey.net/)。
2. 新建脚本，粘贴仓库中的 `PeekGate_Signature_Generator.js`。
3. 修改脚本开头的两行配置（与你的 `.env` 和公网域名保持一致）：
   ```javascript
   const MASTER_KEY = "填入你 .env 里的 FETCH_MASTER_KEY";
   const API_HOST = "https://peek.你的域名.top";
   ```

---

## 📖 使用方法与细节提示

1. 打开一篇公众号或知H文章；
2. 点击浏览器右上角油猴插件图标 → **「📋 复制 AI 抓取链接」**；
3. 直接把剪贴板里的链接粘贴给 AI，例如：
   > 请帮我读取这篇文章并提炼 5 个核心观点：
   > `https://peek.你的域名.top/1......./https://zhuanlan.zhihu.com/p/...`

* **调试时如何跳过缓存？**
  在浏览器里直接打开签名链接，按下 **`Ctrl + F5`** 硬刷新即可绕过服务端缓存，立刻看到你修改提取规则后的最新输出。

---

## 📁 项目结构

```text
PeekGate/
├── main.py                          # FastAPI 主服务、HMAC 鉴权、正文蒸馏与缓存
├── browser_guardian.py              # 自动探测并静默拉起隔离 Edge/Chrome 守护进程
├── PeekGate_Signature_Generator.js  # 油猴前端签名链接生成脚本
├── favicon.svg                      # 项目图标（同时作为返回页面的网页图标）
├── .env.example                     # 环境变量配置模板
└── requirements.txt                 # Python 依赖清单
```

---

## 🔒 安全提醒

* `browser-profile/` 目录保存着你登录后的完整浏览器 Cookie，**切勿提交到任何 Git 仓库**（已默认加入 `.gitignore`）。
* 请勿轻易将 `ALLOWED_DOMAINS` 设为全部放行（`*`），保留白名单机制可防止接口被滥用或探测内网。

---

## 📄 License

[MIT License](./LICENSE)
