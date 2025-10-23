import webview
import threading
import subprocess

def start_streamlit():
    subprocess.run(["streamlit", "run", "app.py", "--server.headless=true"])

threading.Thread(target=start_streamlit, daemon=True).start()
webview.create_window("SmartHealth Desktop", "http://localhost:8501", width=1200, height=800)
webview.start()
