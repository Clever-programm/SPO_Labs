import sys
from pathlib import Path

from docx.text.paragraph import Paragraph
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "report_check" / "unpacked"
IMAGES = ROOT / "assets" / "terminal"
VERIFY = Path(r"C:\Users\Cleverok\AppData\Roaming\kimi-desktop\daimon-share\daimon\runtime\kimi-code\home\plugins\managed\kimi-word\skills\kimi-word\scripts\verify")
sys.path.insert(0, str(VERIFY))
import opc


def format_run(run, size=12):
    run.font.name = "Times New Roman"
    run.font.size = Pt(size)
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Times New Roman")


def make_caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.keep_with_next = True
    format_run(p.add_run(text))
    return p


def make_image(doc, filename, width_cm=15.5):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.keep_together = True
    p.add_run().add_picture(str(IMAGES / filename), width=Cm(width_cm))
    return p


def find_console_table(doc, marker):
    matches = [table for table in doc.tables if marker in table.cell(0, 0).text]
    if len(matches) != 1:
        raise RuntimeError(f"Expected one table for {marker!r}, found {len(matches)}")
    return matches[0]


def replace_console(doc, marker, filename, caption):
    table = find_console_table(doc, marker)
    previous = table._tbl.getprevious()
    if previous is None or previous.tag != qn("w:p"):
        raise RuntimeError(f"Caption not found before {marker!r}")
    caption_p = Paragraph(previous, table._parent)
    if not caption_p.runs:
        raise RuntimeError(f"Caption has no runs before {marker!r}")
    caption_p.runs[0].text = caption
    image_p = make_image(doc, filename)
    table._tbl.addprevious(image_p._p)
    table._tbl.getparent().remove(table._tbl)
    return image_p


with opc.edit_docx(str(WORK)) as doc:
    replace_console(
        doc,
        "MODE=mutex; sync=1; sleep=1",
        "mutex_sync.png",
        "Рисунок 1 – Снимок вывода терминала: мьютекс, синхронизация включена",
    )
    replace_console(
        doc,
        "MODE=mutex; sync=0; sleep=1",
        "mutex_no_sync.png",
        "Рисунок 2 – Снимок вывода терминала: мьютекс, синхронизация отключена",
    )
    event_image = replace_console(
        doc,
        "MODE=manual-reset event; sync=1; sleep=1",
        "event_sync.png",
        "Рисунок 3 – Снимок вывода терминала: ручные события, синхронизация включена",
    )
    replace_console(
        doc,
        "Thread 1 acquired resource 1",
        "deadlock.png",
        "Рисунок 5 – Снимок вывода терминала: тупик и сообщение Over time",
    )

    event_no_sync_caption = make_caption(
        doc,
        "Рисунок 4 – Снимок вывода терминала: ручные события, синхронизация отключена",
    )
    event_no_sync_image = make_image(doc, "event_no_sync.png")
    event_image._p.addnext(event_no_sync_caption._p)
    event_no_sync_caption._p.addnext(event_no_sync_image._p)

print(f"Updated working copy: {WORK}")
