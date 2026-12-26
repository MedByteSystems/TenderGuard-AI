"""Lancement local des deux services avec contrôle des ports et de l'environnement."""

import importlib.util
import os
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)


def main():
    os.environ["PYTHONUTF8"] = "1"
    if "--mode" in sys.argv:
        os.environ["TG_MODE"] = "semantic" if "semantic" in sys.argv else "local"
    if not all(
        importlib.util.find_spec(m)
        for m in [
            "uvicorn",
            "streamlit",
            "fastapi",
            "argon2",
            "langgraph",
            "qdrant_client",
            "sqlalchemy",
        ]
    ):
        raise SystemExit(
            "Dépendances manquantes. Lancer DEMARRER_WINDOWS.cmd ou python -m pip install -r requirements.txt"
        )
    for port in (8765, 8501):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
            except OSError:
                raise SystemExit(
                    f"Port {port} occupé. Fermer le programme existant puis réessayer."
                )
    from comptes import setup

    setup()
    procs = []

    def launch(*args):
        p = subprocess.Popen([sys.executable, "-m", *args])
        procs.append(p)
        return p

    def wait_for(p, url):
        for _ in range(180):
            if p.poll() is not None:
                raise SystemExit("Service arrêté. Lire la première erreur ci-dessus.")
            try:
                with urllib.request.urlopen(url, timeout=1) as r:
                    if r.status == 200:
                        return
            except OSError:
                time.sleep(0.5)
        raise SystemExit("Délai de démarrage dépassé.")

    try:
        back = launch(
            "uvicorn",
            "backend.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8765",
            "--no-access-log",
        )
        wait_for(back, "http://127.0.0.1:8765/health")
        host = "0.0.0.0" if "--container" in sys.argv else "127.0.0.1"
        front = launch(
            "streamlit",
            "run",
            "frontend/app.py",
            "--server.port=8501",
            "--server.address=" + host,
            "--server.headless=true",
            "--server.fileWatcherType=none",
        )
        url = "http://127.0.0.1:8501"
        wait_for(front, url + "/_stcore/health")
        print(
            "TenderGuard AI disponible sur " + url + " | Ctrl+C pour quitter",
            flush=True,
        )
        if not any(x in sys.argv for x in ("--container", "--no-browser")):
            webbrowser.open(url)
        while all(p.poll() is None for p in procs):
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        for p in reversed(procs):
            if p.poll() is None:
                p.terminate()
                try:
                    p.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    p.kill()


if __name__ == "__main__":
    main()
