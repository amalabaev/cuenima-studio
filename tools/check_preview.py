"""End-to-end loopback test. Needs the installed CPU preview, no downloads.

Call on a disposable copy only. The Studio creates one tiny local test scene.
The caller can request real Pocket TTS speech by passing --speak.
"""
import argparse
import hashlib
import http.client
import json
from pathlib import Path
import re
import subprocess
import sys
import time
import urllib.parse
import wave

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "studio"
APP = BASE / ".analyse/jeu-vocal/atelier2/legere/demarrer.py"


def run(speak=False):
    if not (APP.parent / "cpu").is_dir():
        raise ValueError("Set up the CPU preview in a test copy first.")
    src = BASE / "output/Jeu-vocal/interface/distribution.js"
    digest = hashlib.sha256(src.read_bytes()).hexdigest()
    proc = subprocess.Popen([sys.executable, "-I", "-B", "-S", "-X", "utf8", str(APP), "--test"],
                            cwd=BASE, stdout=subprocess.PIPE, encoding="utf8", errors="replace")
    request = None
    try:
        for line in proc.stdout:
            if line.startswith("LOCAL "):
                base = urllib.parse.urlsplit(line[6:].strip())
                break
        else:
            raise ValueError("The preview server failed to start.")
        assert base.scheme == "http" and base.hostname == "127.0.0.1"

        def request(endpoint, payload=None, raw=False):
            cn = http.client.HTTPConnection(base.hostname, base.port, timeout=30)
            body = None if payload is None else payload if isinstance(payload,bytes) else json.dumps(payload).encode()
            mime = "audio/wav" if isinstance(payload,bytes) else "application/json"
            try:
                cn.request("GET" if body is None else "POST", base.path+endpoint, body,
                    {"Content-Type":mime, "Origin":"http://"+base.netloc, "X-Atelier":"1"})
                response = cn.getresponse()
                content = response.read()
                if response.status != 200:
                    info = json.loads(content)
                    raise ValueError("Local request failed",response.status,info.get("error",""))
                return content if raw else json.loads(content)
            finally:
                cn.close()
        assert b"studio.js" in request("studio.html",raw=True)
        assert b"window.COMEDIENS" in request("interface/distribution.js",raw=True)
        capabilities = request("api/capacites")
        assert capabilities["leger"] and capabilities["lecture"]["pret"], capabilities["lecture"].get("erreurs")
        if speak:
            data = {"scene":json.loads((BASE/"Exemple-jeu.json").read_text("utf8"))}
        else:
            token = request("api/wav", (ROOT/"demo/audio/base.wav").read_bytes())["token"]
            data = {"scene":{"title":"Local test", "lines":[{"p":"I","text":"C’est toi qui as fait ça ?"}]},
                    "imports":{"1":token}}
        key = request("api/prelecture",data)["id"]
        assert re.fullmatch("e[a-f0-9]{20}",key)
        for _ in range(500):
            status = request("api/prelecture/"+key)
            if status.get("fin"):
                break
            time.sleep(.5)
        assert status.get("fin") and not status.get("erreur"),status.get("erreur","Timeout")
        assert request("api/prelecture/"+key+"/Mix.wav",raw=True)[:4]==b"RIFF"
        assert len(status["prises"])==len(data["scene"]["lines"])
        for _ in range(25):
            if not request("api/capacites").get("prelecture"):
                break
            time.sleep(.2)
        doc = request("api/maquette",{"id":key})
        assert doc["dossier"]=="Maquettes/"+key
        out = BASE/"output/Jeu-vocal/Maquettes"/key
        with wave.open(str(out/"Mix.wav")) as wav:
            assert wav.getnchannels()==2 and wav.getnframes()>1000
        for name in ("import_blender.py", "bouches.cjs", "recaler_plateau.py", "LICENCES-CUENIMA.txt"):
            reference = BASE / ".analyse/jeu-vocal/calage_blender" / name
            assert (out / "Bouches" / name).read_bytes() == reference.read_bytes()
        for name in ("timeline.json", "timeline-30.json"):
            t=json.loads((out/"Bouches"/name).read_text("utf-8-sig"))
            assert len(t["lines"])==len(data["scene"]["lines"])
            assert t["fps"]==(24 if name=="timeline.json" else 30)
        assert hashlib.sha256(src.read_bytes()).hexdigest()==digest
        print("Preview, mix, export and both timelines passed.",round(status["duration"],2),"seconds")
    finally:
        if request is not None:
            try:
                request("api/fermer",{})
            except Exception:
                pass
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            proc.terminate()
            proc.wait(timeout=10)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--speak",action="store_true")
    run(ap.parse_args().speak)
