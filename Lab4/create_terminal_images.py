import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
MEAS = ROOT / "measurements"
OUT = ROOT / "assets" / "terminal"
FONTS = ROOT / "assets" / "fonts"
OUT.mkdir(parents=True, exist_ok=True)
results = json.loads((MEAS / "results.json").read_text(encoding="utf-8"))


def get_result(program, sync=None):
    for item in results:
        if item["program"] == program and (sync is None or item.get("sync") == sync) and (sync is None or item.get("sleep") == 1):
            return item
    raise KeyError((program, sync))


scenarios = [
    ("mutex_sync", "Lab4 - Mutex - synchronization ON", "SPO_Lr4_Mutex.exe 1 1", get_result("Mutex", 1)),
    ("mutex_no_sync", "Lab4 - Mutex - synchronization OFF", "SPO_Lr4_Mutex.exe 0 1", get_result("Mutex", 0)),
    ("event_sync", "Lab4 - Manual-reset events - synchronization ON", "SPO_Lr4_Event.exe 1 1", get_result("Event", 1)),
    ("event_no_sync", "Lab4 - Manual-reset events - synchronization OFF", "SPO_Lr4_Event.exe 0 1", get_result("Event", 0)),
    ("deadlock", "Lab4 - Deadlock - manual-reset events", "SPO_Lr4_Deadlock.exe", get_result("Deadlock")),
]

mono = ImageFont.truetype(str(FONTS / "consola.ttf"), 22)
ui = ImageFont.truetype(str(FONTS / "segoeui.ttf"), 17)
ui_small = ImageFont.truetype(str(FONTS / "segoeui.ttf"), 20)

for stem, title, command, item in scenarios:
    raw = (MEAS / item["file"]).read_text(encoding="utf-8")
    output_lines = [line for line in raw.splitlines() if line.strip()]
    lines = [f"> {command}", ""] + output_lines + ["", f"Process exited with code {item['returncode']}"]
    line_height = 28
    left = 24
    top_bar = 48
    top_text = 24
    bottom = 24
    probe = Image.new("RGB", (10, 10))
    probe_draw = ImageDraw.Draw(probe)
    max_text = max(probe_draw.textlength(line, font=mono) for line in lines)
    width = max(1000, int(max_text + left * 2 + 12))
    height = top_bar + top_text + len(lines) * line_height + bottom
    image = Image.new("RGB", (width, height), "#0C0C0C")
    draw = ImageDraw.Draw(image)

    # Верхняя панель окна терминала.
    draw.rectangle((0, 0, width, top_bar), fill="#2D2D2D")
    draw.rectangle((0, 0, 34, top_bar), fill="#252525")
    draw.rectangle((10, 14, 24, 28), outline="#E5E5E5", width=1)
    draw.line((12, 18, 22, 18), fill="#E5E5E5", width=1)
    draw.text((44, 13), title, font=ui, fill="#F3F3F3")
    for x in (width - 138, width - 92, width - 46):
        draw.rectangle((x, 0, x + 46, top_bar), fill="#2D2D2D")
    draw.line((width - 124, 24, width - 112, 24), fill="#F3F3F3", width=1)
    draw.rectangle((width - 79, 18, width - 67, 29), outline="#F3F3F3", width=1)
    draw.line((width - 34, 17, width - 22, 29), fill="#F3F3F3", width=2)
    draw.line((width - 22, 17, width - 34, 29), fill="#F3F3F3", width=2)
    draw.line((0, top_bar - 1, width, top_bar - 1), fill="#454545", width=1)

    y = top_bar + top_text
    for index, line in enumerate(lines):
        color = "#F2F2F2"
        if index == 0:
            color = "#D7BA7D"
        if line.startswith("Process exited"):
            color = "#A9A9A9"
        draw.text((left, y), line or " ", font=mono, fill=color)
        y += line_height

    path = OUT / f"{stem}.png"
    image.save(path, optimize=True)
    print(f"{path} | {width}x{height}")
