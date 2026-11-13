import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BIN = ROOT / "x64" / "Release"
OUT = ROOT / "measurements"
OUT.mkdir(exist_ok=True)
results = []

for program in ("Mutex", "Event"):
    exe = BIN / f"SPO_Lr4_{program}.exe"
    for sync, sleep in ((1, 1), (0, 1), (1, 0), (0, 0)):
        name = f"{program.lower()}_sync{sync}_sleep{sleep}"
        proc = subprocess.run([str(exe), str(sync), str(sleep)], capture_output=True, timeout=10)
        text = proc.stdout.decode("cp1251", errors="replace")
        (OUT / f"{name}.txt").write_text(text, encoding="utf-8")
        match = re.search(r"global=(\d+)", text)
        if not match:
            raise RuntimeError(f"Нет итогового значения в {name}: {text}")
        result = {"program": program, "sync": sync, "sleep": sleep,
                  "global": int(match.group(1)), "returncode": proc.returncode,
                  "file": f"{name}.txt"}
        results.append(result)
        print(name, result["global"], flush=True)

exe = BIN / "SPO_Lr4_Deadlock.exe"
proc = subprocess.run([str(exe)], capture_output=True, timeout=10)
text = proc.stdout.decode("cp1251", errors="replace")
(OUT / "deadlock.txt").write_text(text, encoding="utf-8")
deadlock = {"program": "Deadlock", "over_time": "Over time" in text,
            "returncode": proc.returncode, "file": "deadlock.txt", "output": text}
results.append(deadlock)
print("deadlock", deadlock["over_time"], "returncode", proc.returncode)
(OUT / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
