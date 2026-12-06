import os
import socket
import subprocess
from pathlib import Path
from dotenv import load_dotenv

# 按优先级寻找可用浏览器
load_dotenv()
BROWSER_CANDIDATES = [
    os.environ.get("BROWSER_PATH", ""),  
    # Windows 针对
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    # macOS 针对
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
]

def find_browser() -> str:
    for path in BROWSER_CANDIDATES:
        if path and os.path.exists(path):
            return path
    raise RuntimeError("The Chromium based browser was not found. Please specify the browser path through the environment variable BROWSER_PATH.")

def is_port_open(port: int | str = os.environ.get('CHROMIUM_PORT', '9222')) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex((os.environ.get('CHROMIUM_ADDRESS', '127.0.0.1'), int(port))) == 0

def ensure_browser_running(port: int = os.environ.get('CHROMIUM_PORT', '9222'), profile_dir: str = os.environ.get("BROWSER_PROFILE_DIR", "./browser-profile")):
    if is_port_open(port):
        print(f"[*] It has been detected that a browser is already running on {port}.")
        return

    exe_path = find_browser()
    profile_path = str(Path(profile_dir).resolve())
    print(f"[*] The browser {exe_path} is starting up.")
    
    subprocess.Popen([
        exe_path,
        f"--remote-debugging-port={port}",
        f"--user-data-dir={profile_path}",
        "--no-first-run",              # 跳过首次启动的欢迎页引导
        "--no-default-browser-check",  # 不弹“设为默认浏览器”的提示
        "--disable-sync",              # 关闭云同步
        "--disable-extensions",        # 禁止加载扩展
        "--disable-default-apps",      # 禁止安装默认应用
        "--ash-no-nudges",             # 屏蔽引导气泡
        "--disable-features=msImplicitSignin,Translate,InterestFeedContentSuggestions",  # 禁止自动读取 Windows 微软账号
    ])