import os,sys,time,threading,webbrowser
from pathlib import Path
PORT=int(os.environ.get("BASKETBALL_REFEREE_PORT","8501"))
def resource_path(p): return Path(getattr(sys,"_MEIPASS",Path(__file__).resolve().parent))/p
def main():
    local=Path(os.environ.get("LOCALAPPDATA",str(Path.home()/"AppData"/"Local")))
    data=local/"BasketballReferee"/"data"
    data.mkdir(parents=True,exist_ok=True)
    os.environ["BASKETBALL_REFEREE_DATA_DIR"]=str(data)
    os.environ["STREAMLIT_BROWSER_GATHER_USAGE_STATS"]="false"
    app=resource_path("app.py")
    threading.Thread(target=lambda:(time.sleep(3),webbrowser.open(f"http://127.0.0.1:{PORT}")),daemon=True).start()
    from streamlit.web import cli
    sys.argv=["streamlit","run",str(app),"--global.developmentMode=false","--server.headless=true",f"--server.port={PORT}","--server.address=127.0.0.1","--browser.gatherUsageStats=false","--server.fileWatcherType=none"]
    cli.main()
if __name__=="__main__": main()
