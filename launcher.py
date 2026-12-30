import logging, os, socket, sys, threading, time, urllib.request, webbrowser
from pathlib import Path

APP_NAME = "篮球裁判员智能编排系统"
def resource(name):
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / name

def main():
    local = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")))
    data = Path(os.environ.get("BASKETBALL_REFEREE_DATA_DIR", str(local / "BasketballReferee" / "data")))
    data.mkdir(parents=True, exist_ok=True)
    os.environ["BASKETBALL_REFEREE_DATA_DIR"] = str(data)
    os.environ["STREAMLIT_GLOBAL_DEVELOPMENT_MODE"] = "false"
    os.environ["STREAMLIT_BROWSER_GATHER_USAGE_STATS"] = "false"
    if sys.stdout is None:
        sys.stdout = open(data / "startup.log", "a", encoding="utf-8", buffering=1)
    if sys.stderr is None: sys.stderr = sys.stdout
    logging.basicConfig(filename=data / "startup.log", level=logging.INFO, encoding="utf-8", force=True)
    try:
        for name in ("app.py", "engine.py", "importer.py"):
            if not resource(name).is_file():
                raise FileNotFoundError(f"便携包缺少 {name}: {resource(name)}")
        import engine, importer
        preferred = int(os.environ.get("BASKETBALL_REFEREE_PORT", "8501"))
        port = None
        for candidate in range(preferred, preferred + 20):
            with socket.socket() as s:
                try: s.bind(("127.0.0.1", candidate)); port = candidate; break
                except OSError: continue
        if port is None: raise RuntimeError("本地端口8501-8519均被占用，请关闭重复启动的软件后重试。")
        stopped = threading.Event()
        def open_when_ready():
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            deadline = time.monotonic() + 90
            while not stopped.is_set() and time.monotonic() < deadline:
                try:
                    with opener.open(f"http://127.0.0.1:{port}/_stcore/health", timeout=1) as r:
                        if r.status == 200 and r.read().strip() == b"ok":
                            (data / "current-url.txt").write_text(f"http://127.0.0.1:{port}", encoding="utf-8")
                            if os.environ.get("BRS_NO_BROWSER") != "1":
                                webbrowser.open(f"http://127.0.0.1:{port}")
                            return
                except Exception: pass
                stopped.wait(.3)
            if not stopped.is_set(): logging.error("Streamlit health check timed out.")
        threading.Thread(target=open_when_ready, daemon=True).start()
        from streamlit.web import cli
        sys.argv = ["streamlit", "run", str(resource("app.py")),
                    "--global.developmentMode=false", "--server.headless=true",
                    "--server.address=127.0.0.1", f"--server.port={port}",
                    "--browser.gatherUsageStats=false", "--server.fileWatcherType=none"]
        cli.main()
        stopped.set()
    except Exception:
        logging.exception("Application startup failed")
        import ctypes
        ctypes.windll.user32.MessageBoxW(None,
            f"软件启动失败。请把此日志发给开发者：\n{data / 'startup.log'}",
            APP_NAME, 0x10)
        return 1
    return 0

if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()
    raise SystemExit(main())
