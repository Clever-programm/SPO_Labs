from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
MEAS = ROOT / "measurements"
OUT = ROOT / "assets" / "terminal"
OUT.mkdir(parents=True, exist_ok=True)

MONO = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 18)
UI = ImageFont.truetype("/workspace/Lab4/assets/fonts/segoeui.ttf", 16)

SCENARIOS = [
    ("info", "SPO_Lr5_Info.exe", "SPO_Lr5_Info.exe", MEAS / "info.txt"),
    ("alloc_1000", "SPO_Lr5_Alloc.exe 1000 10000", "SPO_Lr5_Alloc.exe 1000 10000", MEAS / "alloc_1000.txt"),
    ("alloc_16mb", "SPO_Lr5_Alloc.exe 16777216 10000", "SPO_Lr5_Alloc.exe 16777216 10000", MEAS / "alloc_16777216.txt"),
]


def visible_lines(output_path):
    raw = output_path.read_text(encoding="utf-8").replace("\r\n", "\n").replace("\r", "\n").splitlines()
    if output_path.name == "info.txt":
        return raw
    kept = []
    countdown = 0
    for line in raw:
        if line.startswith("До передачи физической памяти осталось"):
            countdown += 1
            if countdown in (1, 10):
                kept.append(line)
            elif countdown == 2:
                kept.append("...")
            continue
        if line.startswith("Доступная виртуальная память"):
            continue
        if line.startswith("Частная память"):
            continue
        kept.append(line)
    return kept


def render(title, command, output_path, destination):
    output_lines = visible_lines(output_path)
    while output_lines and output_lines[-1] == "":
        output_lines.pop()
    lines = [f"> {command}", ""] + output_lines + ["", "Process exited with code 0"]
    line_height = 24
    left = 22
    top_bar = 42
    top_text = 16
    bottom = 18
    probe = Image.new("RGB", (10, 10))
    probe_draw = ImageDraw.Draw(probe)
    max_text = max(probe_draw.textlength(line or " ", font=MONO) for line in lines)
    width = max(920, int(max_text + left * 2 + 8))
    height = top_bar + top_text + len(lines) * line_height + bottom
    image = Image.new("RGB", (width, height), "#0C0C0C")
    draw = ImageDraw.Draw(image)

    draw.rectangle((0, 0, width, top_bar), fill="#2D2D2D")
    draw.rectangle((0, 0, 34, top_bar), fill="#252525")
    draw.rectangle((10, 12, 24, 26), outline="#E5E5E5", width=1)
    draw.line((12, 16, 22, 16), fill="#E5E5E5", width=1)
    draw.text((44, 11), title, font=UI, fill="#F3F3F3")
    for x in (width - 126, width - 84, width - 42):
        draw.rectangle((x, 0, x + 42, top_bar), fill="#2D2D2D")
    draw.line((width - 112, 21, width - 100, 21), fill="#F3F3F3", width=1)
    draw.rectangle((width - 71, 15, width - 59, 26), outline="#F3F3F3", width=1)
    draw.line((width - 30, 14, width - 18, 26), fill="#F3F3F3", width=2)
    draw.line((width - 18, 14, width - 30, 26), fill="#F3F3F3", width=2)
    draw.line((0, top_bar - 1, width, top_bar - 1), fill="#454545", width=1)

    y = top_bar + top_text
    for index, line in enumerate(lines):
        color = "#F2F2F2"
        if index == 0:
            color = "#D7BA7D"
        if line.startswith("Process exited"):
            color = "#A9A9A9"
        draw.text((left, y), line or " ", font=MONO, fill=color)
        y += line_height

    image.save(destination, optimize=True)
    display_height = height / width * 16.2
    print(f"{destination.name} | {width}x{height} | on page about {display_height:.1f} cm high")


for stem, title, command, source in SCENARIOS:
    render(title, command, source, OUT / f"{stem}.png")
