"""Windows launcher, also usable on macOS/Linux with Ollama already installed."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import time
import webbrowser

import pippostie

def locate():
    exe = shutil.which("ollama")
    if exe:
        return exe
    path = Path(os.getenv("LOCALAPPDATA", str(Path.home()))) / "Programs/Ollama/ollama.exe"
    return str(path) if path.exists() else None

def run():
    env=dict(os.environ,OLLAMA_HOST="127.0.0.1:11434",OLLAMA_NO_CLOUD="1",OLLAMA_NUM_PARALLEL="1")
    exe=locate()
    if not exe and os.name=="nt" and shutil.which("winget"):
        print("Installing Ollama with Windows Package Manager…",flush=True)
        subprocess.run(["winget","install","--id","Ollama.Ollama","--exact","--source","winget"])
        exe=locate()
    if not exe:
        print("Install Ollama from https://ollama.com/download and run this launcher again for local AI.")
        return False
    proc=None
    try:
        for i in range(30):
            try:
                ready=pippostie.installed()
                break
            except OSError:
                if i==0:
                    proc=subprocess.Popen([exe,"serve"],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                time.sleep(1)
        else:
            print("Ollama did not start. Restart it and try again.")
            return False
        if not ready:
            print("Downloading qwen2.5:1.5b…",flush=True)
            subprocess.run([exe,"pull","qwen2.5:1.5b"],check=True,env=env)
        return pippostie.installed()
    except (OSError,ValueError,subprocess.CalledProcessError) as error:
        print("Setup could not complete:",error)
        return False

if __name__=="__main__":
    os.chdir(Path(__file__).resolve().parent)
    try:
        ok=run()
        print("Qwen 2.5 1.5B is installed." if ok else "Starting with template fallback.",flush=True)
        raise SystemExit(subprocess.call([sys.executable,"-B","server.py"]))
    except KeyboardInterrupt:
        pass
