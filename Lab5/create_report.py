import json
from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "Отчет_СПО_ЛР5.docx"
ASSETS = ROOT / "assets"
MEAS = ROOT / "measurements"
data = json.loads((MEAS / "results.json").read_text(encoding="utf-8"))
info = data["info"]
runs = {item["requested"]: item for item in data["runs"]}
small = runs[1000]
large = runs[16 * 1024 * 1024]
sources = {
    "MemoryUtil.h": (ROOT / "include" / "MemoryUtil.h").read_text(encoding="utf-8"),
    "SPO_Lr5_Info.cpp": (ROOT / "SPO_Lr5_Info" / "SPO_Lr5_Info.cpp").read_text(encoding="utf-8"),
    "SPO_Lr5_Alloc.cpp": (ROOT / "SPO_Lr5_Alloc" / "SPO_Lr5_Alloc.cpp").read_text(encoding="utf-8"),
}

state_sum = info["MEM_FREE"]["bytes"] + info["MEM_RESERVE"]["bytes"] + info["MEM_COMMIT"]["bytes"]
assert info["granularity"] == 65536
assert info["page_size"] == 4096
assert info["min_address"] == "0000000000010000"
assert info["max_address"] == "00007FFFFFFEFFFF"
assert state_sum == info["address_span"]
assert info["MEM_RESERVE"]["count"] == info["reserved_count"] == 2
assert info["reserved_bytes"] == 2883584
assert sum(item["size"] for item in info["regions"]) == info["reserved_bytes"]


def snap(run, title):
    return run["snapshots"][title]


def changed(run, before, after, key):
    return snap(run, after)[key] - snap(run, before)[key]


for run, size in ((small, 4096), (large, 16 * 1024 * 1024)):
    assert run["rounded"] == size
    assert run["aligned"] is True
    assert run["reserved_fragment"]["state"] == "MEM_RESERVE"
    assert run["committed_fragment"]["state"] == "MEM_COMMIT"
    assert run["reserved_fragment"]["size"] == size
    assert changed(run, "До резервирования", "После резервирования", "reserved_bytes") == size
    assert changed(run, "До резервирования", "После резервирования", "reserved_count") == 1
    assert snap(run, "После передачи физической памяти")["reserved_bytes"] == snap(run, "До резервирования")["reserved_bytes"]
    assert changed(run, "После передачи физической памяти", "После обращения к страницам", "working_set") == size
    assert changed(run, "После передачи физической памяти", "После обращения к страницам", "commit") == size
    assert snap(run, "После освобождения")["working_set"] == snap(run, "После передачи физической памяти")["working_set"]
    assert snap(run, "После освобождения")["commit"] == snap(run, "После передачи физической памяти")["commit"]
    assert "До передачи физической памяти осталось 10 с" in run["output"]
    assert "До передачи физической памяти осталось 1 с" in run["output"]
    for item in run["snapshots"].values():
        assert item["private"] == 0


def num(value):
    return f"{int(value):,}".replace(",", " ")


def gib(value):
    return f"{value / 1024 ** 3:.2f}".replace(".", ",")


doc = Document()
section = doc.sections[0]
section.page_width = Cm(21)
section.page_height = Cm(29.7)
section.top_margin = Cm(2)
section.right_margin = Cm(1.5)
section.bottom_margin = Cm(2)
section.left_margin = Cm(3)
section.header_distance = Cm(1)
section.footer_distance = Cm(1)
section.different_first_page_header_footer = True

styles = doc.styles
normal = styles["Normal"]
normal.font.name = "Times New Roman"
normal.font.size = Pt(14)
normal.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
normal.paragraph_format.space_after = Pt(6)
normal.paragraph_format.line_spacing = 1.15
for name in ("Heading 1", "Heading 2"):
    style = styles[name]
    style.font.name = "Times New Roman"
    style.font.size = Pt(14)
    style.font.bold = True
    style.font.color.rgb = RGBColor(0, 0, 0)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    style.paragraph_format.space_before = Pt(12)
    style.paragraph_format.space_after = Pt(6)
    style.paragraph_format.keep_with_next = True


def format_run(run, size=14, bold=False, font="Times New Roman", italic=False, color=None):
    run.font.name = font
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), font)
    if color:
        run.font.color.rgb = RGBColor.from_string(color)
    return run


def add_para(text="", *, bold=False, size=14, align=WD_ALIGN_PARAGRAPH.JUSTIFY,
             first=True, before=0, after=6, keep=False):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.keep_with_next = keep
    if first:
        p.paragraph_format.first_line_indent = Cm(1.25)
    format_run(p.add_run(text), size=size, bold=bold)
    return p


def add_mixed(parts, *, first=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY, after=6):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.space_after = Pt(after)
    if first:
        p.paragraph_format.first_line_indent = Cm(1.25)
    for text, bold in parts:
        format_run(p.add_run(text), bold=bold)
    return p


def add_heading(text, level=1):
    p = doc.add_paragraph(style=f"Heading {level}")
    p.paragraph_format.keep_with_next = True
    format_run(p.add_run(text), bold=True)
    return p


def add_numbered(number, text):
    p = add_para(f"{number}) {text}", first=False)
    p.paragraph_format.left_indent = Cm(1.25)
    p.paragraph_format.first_line_indent = Cm(-0.63)
    return p


def add_caption(text):
    return add_para(text, size=12, align=WD_ALIGN_PARAGRAPH.CENTER,
                    first=False, after=8, keep=True)


def shade(cell, fill="E7E6E6"):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def repeat_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    header = OxmlElement("w:tblHeader")
    header.set(qn("w:val"), "true")
    tr_pr.append(header)


def prevent_row_split(row):
    tr_pr = row._tr.get_or_add_trPr()
    tr_pr.append(OxmlElement("w:cantSplit"))


def set_cell_margins(cell, top=80, start=80, bottom=80, end=80):
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for tag, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{tag}"))
        if node is None:
            node = OxmlElement(f"w:{tag}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def add_table(headers, rows, widths_cm, font_size=10):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    for i, width in enumerate(widths_cm):
        table.columns[i].width = Cm(width)
    for r_idx, values in enumerate([headers] + rows):
        row = table.rows[0] if r_idx == 0 else table.add_row()
        prevent_row_split(row)
        if r_idx == 0:
            repeat_header(row)
        for i, value in enumerate(values):
            cell = row.cells[i]
            cell.width = Cm(widths_cm[i])
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_margins(cell)
            cell.text = ""
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if r_idx == 0 else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.0
            for j, line in enumerate(str(value).split("\n")):
                if j:
                    p.add_run().add_break()
                format_run(p.add_run(line), size=font_size, bold=r_idx == 0)
            if r_idx == 0:
                shade(cell)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    return table


def add_figure(path, caption, width_cm=16.2):
    add_caption(caption)
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(8)
    paragraph.paragraph_format.keep_together = True
    paragraph.add_run().add_picture(str(path), width=Cm(width_cm))


def add_source(caption, source):
    add_caption(caption)
    for line in source.splitlines():
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.keep_together = True
        format_run(p.add_run(line or " "), size=9, font="Consolas")


def stage_rows(run):
    titles = [
        ("До операции", "До резервирования"),
        ("После MEM_RESERVE", "После резервирования"),
        ("После MEM_COMMIT", "После передачи физической памяти"),
        ("После записи в страницы", "После обращения к страницам"),
        ("После MEM_RELEASE", "После освобождения"),
    ]
    rows = []
    for label, key in titles:
        item = snap(run, key)
        rows.append([
            label,
            num(item["reserved_count"]),
            num(item["reserved_bytes"]),
            num(item["working_set"]),
            num(item["commit"]),
        ])
    return rows


def clear_table_borders(table):
    tbl_pr = table._tbl.tblPr
    style = tbl_pr.find(qn("w:tblStyle"))
    if style is not None:
        tbl_pr.remove(style)
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        node = OxmlElement(f"w:{edge}")
        node.set(qn("w:val"), "nil")
        node.set(qn("w:sz"), "0")
        node.set(qn("w:space"), "0")
        node.set(qn("w:color"), "auto")
        borders.append(node)
    tbl_pr.append(borders)


def set_table_width(table, widths_cm, indent_cm=0):
    table.autofit = False
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    total = sum(widths_cm)
    tbl_pr = table._tbl.tblPr
    tbl_w = tbl_pr.find(qn("w:tblW"))
    if tbl_w is None:
        tbl_w = OxmlElement("w:tblW")
        tbl_pr.append(tbl_w)
    tbl_w.set(qn("w:w"), str(int(total * 567)))
    tbl_w.set(qn("w:type"), "dxa")
    if indent_cm:
        indent = OxmlElement("w:tblInd")
        indent.set(qn("w:w"), str(int(indent_cm * 567)))
        indent.set(qn("w:type"), "dxa")
        tbl_pr.append(indent)
    grid = table._tbl.find(qn("w:tblGrid"))
    for index, width in enumerate(widths_cm):
        table.columns[index].width = Cm(width)
        grid[index].set(qn("w:w"), str(int(width * 567)))


def set_row_height(row, twips):
    tr_pr = row._tr.get_or_add_trPr()
    height = OxmlElement("w:trHeight")
    height.set(qn("w:val"), str(twips))
    height.set(qn("w:hRule"), "atLeast")
    tr_pr.append(height)


def merge_restart(cell):
    tc_pr = cell._tc.get_or_add_tcPr()
    node = OxmlElement("w:vMerge")
    node.set(qn("w:val"), "restart")
    tc_pr.append(node)


def merge_continue(cell):
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_pr.append(OxmlElement("w:vMerge"))


def cell_edge(cell, edge, size="4"):
    tc_pr = cell._tc.get_or_add_tcPr()
    borders = tc_pr.find(qn("w:tcBorders"))
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tc_pr.append(borders)
    node = OxmlElement(f"w:{edge}")
    node.set(qn("w:val"), "single")
    node.set(qn("w:sz"), size)
    node.set(qn("w:space"), "0")
    node.set(qn("w:color"), "000000")
    borders.append(node)


def fill_cell(cell, text, *, size=12, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER,
              valign="center"):
    cell.vertical_alignment = {
        "center": WD_CELL_VERTICAL_ALIGNMENT.CENTER,
        "bottom": WD_CELL_VERTICAL_ALIGNMENT.BOTTOM,
        "top": WD_CELL_VERTICAL_ALIGNMENT.TOP,
    }[valign]
    set_cell_margins(cell, top=0, start=40, bottom=0, end=40)
    paragraph = cell.paragraphs[0]
    paragraph.alignment = align
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.paragraph_format.line_spacing = 1.0
    if text:
        format_run(paragraph.add_run(text), size=size, bold=bold)
    return paragraph


def add_cell_line(cell, text, *, size=12, bold=False):
    paragraph = cell.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.paragraph_format.line_spacing = 1.0
    format_run(paragraph.add_run(text), size=size, bold=bold)
    return paragraph


# Титульный лист в том же виде, что в лабораторных работах №1–3.
header = doc.add_table(rows=3, cols=2)
clear_table_borders(header)
set_table_width(header, [3.56, 13.94], indent_cm=-0.5)
set_row_height(header.rows[0], 283)
set_row_height(header.rows[1], 1702)
set_row_height(header.rows[2], 283)
merge_restart(header.cell(0, 1))
merge_continue(header.cell(1, 1))
merge_continue(header.cell(2, 1))
fill_cell(header.cell(0, 0), "")
logo_cell = header.cell(1, 0)
logo_cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
logo_paragraph = logo_cell.paragraphs[0]
logo_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
logo_paragraph.paragraph_format.space_before = Pt(0)
logo_paragraph.paragraph_format.space_after = Pt(0)
logo_paragraph.add_run().add_picture(str(ASSETS / "samgtu_logo.png"), width=Cm(3.12))
fill_cell(header.cell(2, 0), "")
title_cell = header.cell(0, 1)
fill_cell(title_cell, "МИНИСТЕРСТВО ОБРАЗОВАНИЯ И НАУКИ", size=12)
for line in [
    "РОССИЙСКОЙ ФЕДЕРАЦИИ",
    "Федеральное государственное бюджетное образовательное учреждение",
    "высшего образования",
    "САМАРСКИЙ ГОСУДАРСТВЕННЫЙ ТЕХНИЧЕСКИЙ УНИВЕРСИТЕТ",
    "",
    "Институт автоматики и информационных технологий",
    "Кафедра «Информатика и вычислительная техника»",
]:
    if line:
        add_cell_line(title_cell, line, size=12)
    else:
        add_cell_line(title_cell, " ", size=6)

for _ in range(4):
    add_para("", first=False, after=0)
add_para("ОТЧЕТ", size=15, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, first=False, after=6)
add_para("о выполнении лабораторной работы №5", size=15, bold=True,
         align=WD_ALIGN_PARAGRAPH.CENTER, first=False, after=12)

discipline = doc.add_table(rows=1, cols=2)
clear_table_borders(discipline)
set_table_width(discipline, [4.0, 12.2])
fill_cell(discipline.cell(0, 0), "по дисциплине", size=14, align=WD_ALIGN_PARAGRAPH.CENTER)
fill_cell(discipline.cell(0, 1), "Системное программное обеспечение", size=14)
cell_edge(discipline.cell(0, 1), "bottom", "4")
add_para("", first=False, after=6)

topic = doc.add_table(rows=1, cols=2)
clear_table_borders(topic)
set_table_width(topic, [2.75, 13.45])
fill_cell(topic.cell(0, 0), "на тему", size=14, align=WD_ALIGN_PARAGRAPH.RIGHT)
fill_cell(topic.cell(0, 1), "Выделение виртуальной памяти", size=14)
cell_edge(topic.cell(0, 1), "bottom", "4")

for _ in range(3):
    add_para("", first=False, after=0)

sign = doc.add_table(rows=8, cols=5)
clear_table_borders(sign)
sign_widths = [3.20, 4.55, 2.45, 2.15, 4.15]
set_table_width(sign, sign_widths)
sign_rows = [
    (["Преподаватель", "доцент", "", "", "К.В. Портнов"], False, "4"),
    (["", "(должность)", "(подпись)", "(дата)", "(инициалы, фамилия)"], True, None),
    (["", "ст. преподаватель", "", "", "С.А. Федосов"], False, "4"),
    (["", "(должность)", "(подпись)", "(дата)", "(инициалы, фамилия)"], True, None),
    (["Студенты", "3-ИАИТ-119", "", "", "П.М. Марченко"], False, "1"),
    (["", "(группа)", "(подпись)", "(дата)", "(инициалы, фамилия)"], True, None),
    (["", "3-ИАИТ-119", "", "", "И.Д. Царегородцев"], False, "1"),
    (["", "(группа)", "(подпись)", "(дата)", "(инициалы, фамилия)"], True, None),
]
for index, (values, hint, line) in enumerate(sign_rows):
    row = sign.rows[index]
    if hint:
        set_row_height(row, 240)
    for col, value in enumerate(values):
        cell = row.cells[col]
        cell.width = Cm(sign_widths[col])
        fill_cell(cell, value, size=9 if hint else 12, valign="top" if hint else "bottom")
        if line and col > 0:
            cell_edge(cell, "bottom", line)
        if hint and col > 0:
            cell_edge(cell, "top", "4")

for _ in range(2):
    add_para("", first=False, after=0)
add_para("Самара 2026 г.", size=12, align=WD_ALIGN_PARAGRAPH.CENTER, first=False, after=0)
doc.add_page_break()

add_mixed([
    ("Цель работы: ", True),
    ("знакомство с функциями Win32 и структурами данных, используемыми для управления виртуальной памятью.", False),
])
add_heading("Задание.")
for number, task in enumerate([
    "разработать приложение SPO_Lr5_Info: вывести гранулярность выделения, диапазон адресов виртуального адресного пространства, общий объем физической памяти, количество и общий объем зарезервированных регионов выполняющегося процесса;",
    "разработать приложение SPO_Lr5_Alloc: зарезервировать регион в виртуальном адресном пространстве и через 10 секунд передать ему физическую память; размер региона в байтах вводится с клавиатуры;",
    "проследить изменение состояния региона после резервирования и после передачи физической памяти;",
    "сопоставить полученные счетчики с показателями Монитора ресурсов в разделе «Память»: рабочий набор, частная память и выделенная память (commit).",
], 1):
    add_numbered(number, task)
add_para("Согласно таблице 20 методических указаний для бригады №10 требуется описать параметры виртуальной памяти и выполнить резервирование региона с отложенной на 10 секунд передачей физической памяти. Решение Lab5 подготовлено для Microsoft Visual Studio и содержит два консольных приложения x64 на языке C++ с Win32 API. Общие операции вывода и обхода адресного пространства вынесены в заголовок MemoryUtil.h.")
add_para("Размер страницы и гранулярность получены из SYSTEM_INFO через GetSystemInfo. Общий объем физической памяти прочитан функцией GlobalMemoryStatusEx. Карта регионов построена циклом VirtualQuery от lpMinimumApplicationAddress до lpMaximumApplicationAddress. В примере методических указаний адрес хранится в переменной DWORD. Для 64-разрядного процесса этого недостаточно: верхняя граница пользовательского адресного пространства лежит выше 4 Гбайт, поэтому в программе используется ULONG_PTR.")
add_para("Во втором приложении размер можно ввести с клавиатуры. Для повторяемого запуска он передается первым аргументом командной строки, а задержка в миллисекундах — вторым. Запуск SPO_Lr5_Alloc.exe 1000 10000 соответствует вводу 1000 байт и ожиданию 10 секунд, предусмотренному заданием.")
add_caption("Таблица 1 – Разработанные приложения")
add_table(["Проект", "Функции Win32", "Назначение"], [
    ["SPO_Lr5_Info", "GetSystemInfo,\nGlobalMemoryStatusEx,\nVirtualQuery", "Параметры ВАП и учет регионов в состоянии MEM_RESERVE"],
    ["SPO_Lr5_Alloc", "VirtualAlloc,\nVirtualFree,\nVirtualQuery,\nGetProcessMemoryInfo", "Резервирование региона и передача физической памяти через 10 с"],
], [3.6, 5.4, 7.5], font_size=11)

add_heading("1. Параметры и состояние виртуальной памяти.")
add_para("Приложение SPO_Lr5_Info один раз читает параметры системы и затем обходит пользовательскую часть адресного пространства. Смежные страницы с одинаковым состоянием VirtualQuery возвращает одним регионом, поэтому цикл переходит на BaseAddress + RegionSize, а не на следующую страницу. Регион считается зарезервированным, если поле State равно MEM_RESERVE. Страницы в состоянии MEM_COMMIT в эту сумму не входят: им уже передана физическая память, и методические указания отделяют это состояние от MEM_RESERVE.")
add_caption("Таблица 2 – Параметры виртуальной памяти процесса")
add_table(["Параметр", "Значение"], [
    ["Гранулярность выделения", f"{num(info['granularity'])} байт (64 Кбайт)"],
    ["Размер страницы", f"{num(info['page_size'])} байт"],
    ["Минимальный адрес ВАП", info["min_address"]],
    ["Максимальный адрес ВАП", info["max_address"]],
    ["Размер диапазона адресов", f"{num(info['address_span'])} байт"],
    ["Общий объем физической памяти", f"{num(info['total_phys'])} байт ({gib(info['total_phys'])} Гбайт)"],
    ["Количество регионов MEM_RESERVE", num(info["reserved_count"])],
    ["Общий объем регионов MEM_RESERVE", f"{num(info['reserved_bytes'])} байт (2,75 Мбайт)"],
], [7.5, 9.0], font_size=11)
add_para(f"Нижняя граница {info['min_address']} равна 65 536: первым доступным адресом является граница 64 Кбайт, адреса ниже нее процессу не выделяются. Верхняя граница {info['max_address']} лежит в пользовательской половине 64-разрядного адресного пространства, размер которой составляет 128 Тбайт. Сумма объемов регионов MEM_FREE, MEM_RESERVE и MEM_COMMIT равна {num(state_sum)} байт и совпадает с размером диапазона от минимального адреса до максимального. Обход, следовательно, покрыл пользовательскую часть ВАП без пропусков и пересечений.")
add_caption("Таблица 3 – Состояния регионов пользовательского адресного пространства")
add_table(["Состояние", "Количество", "Объем, байт"], [
    ["MEM_FREE", num(info["MEM_FREE"]["count"]), num(info["MEM_FREE"]["bytes"])],
    ["MEM_RESERVE", num(info["MEM_RESERVE"]["count"]), num(info["MEM_RESERVE"]["bytes"])],
    ["MEM_COMMIT", num(info["MEM_COMMIT"]["count"]), num(info["MEM_COMMIT"]["bytes"])],
    ["Всего", num(info["MEM_FREE"]["count"] + info["MEM_RESERVE"]["count"] + info["MEM_COMMIT"]["count"]), num(state_sum)],
], [4.5, 4.0, 8.0], font_size=11)
add_para("Свободные регионы занимают почти весь диапазон: процессу передана или зарезервирована лишь малая часть адресов. Зарезервированных регионов два, оба имеют начальную защиту PAGE_READWRITE. Для состояния MEM_RESERVE поле Protect структуры MEMORY_BASIC_INFORMATION не определено, поэтому программа выводит AllocationProtect — защиту, заданную при резервировании.")
add_caption("Таблица 4 – Зарезервированные регионы процесса SPO_Lr5_Info")
add_table(["Базовый адрес", "Размер, байт", "Начальная защита"], [
    [item["address"], num(item["size"]), item["protect"]] for item in info["regions"]
] + [["Итого", num(info["reserved_bytes"]), ""]], [5.5, 4.5, 6.5], font_size=11)
add_figure(ASSETS / "terminal" / "info.png",
           "Рисунок 1 – Снимок вывода терминала: параметры виртуальной памяти")
add_mixed([
    ("Вывод по разделу: ", True),
    (f"гранулярность выделения составляет {num(info['granularity'])} байт, размер страницы — {num(info['page_size'])} байт, физическая память — {num(info['total_phys'])} байт. У выполнявшегося процесса найдено {info['reserved_count']} региона в состоянии MEM_RESERVE общим объемом {num(info['reserved_bytes'])} байт. Эти регионы не являются ни свободными, ни переданными: для них выделен диапазон адресов, но физическая память еще не закреплена.", False),
])

add_heading("2. Резервирование региона и передача физической памяти.")
add_para("Приложение SPO_Lr5_Alloc резервирует регион вызовом VirtualAlloc(NULL, size, MEM_RESERVE, PAGE_READWRITE). Нулевой адрес означает, что базовый адрес выбирает система. Через 10 секунд тот же адрес передается повторно с флагом MEM_COMMIT и той же защитой PAGE_READWRITE. Перед каждым шагом и после него программа повторяет обход адресного пространства и читает счетчики процесса функцией GetProcessMemoryInfo.")
add_para("Выполнены два запуска. В первом запрошено 1000 байт: это значение не кратно размеру страницы и показывает округление. Во втором запрошено 16 777 216 байт (16 МиБ), чтобы изменение счетчиков было видно на фоне остальных регионов процесса. Оба запуска ждали ровно 10 секунд: программа печатала обратный отсчет от 10 до 1. На время ожидания регион оставался в состоянии MEM_RESERVE.")

add_heading("2.1. Запрос 1000 байт.", 2)
add_para(f"Система округлила 1000 байт вверх до размера страницы: регион получил размер {num(small['rounded'])} байт. Базовый адрес {small['base']} делится на гранулярность {num(info['granularity'])} без остатка. VirtualQuery показал один фрагмент типа MEM_PRIVATE с защитой PAGE_READWRITE. После MEM_RESERVE его состояние было MEM_RESERVE, после MEM_COMMIT стало MEM_COMMIT, адрес и размер сохранились.")
add_caption("Таблица 5 – Счетчики процесса при запросе 1000 байт")
add_table(
    ["Этап", "Резерв,\nшт.", "Резерв, байт", "Рабочий набор,\nбайт", "Commit, байт"],
    stage_rows(small),
    [4.2, 1.8, 3.3, 3.6, 3.6],
    font_size=10,
)
add_para(f"Объем зарезервированных регионов вырос с {num(snap(small, 'До резервирования')['reserved_bytes'])} до {num(snap(small, 'После резервирования')['reserved_bytes'])} байт, то есть ровно на {num(small['rounded'])} байт, а число таких регионов увеличилось с 2 до 3. После MEM_COMMIT оба показателя вернулись к исходным: регион больше не находится в состоянии MEM_RESERVE. Рабочий набор и commit при резервировании и передаче не изменились и остались равны {num(snap(small, 'До резервирования')['working_set'])} и {num(snap(small, 'До резервирования')['commit'])} байт.")
add_para(f"Запись одного байта в переданную страницу увеличила рабочий набор и commit на {num(changed(small, 'После передачи физической памяти', 'После обращения к страницам', 'working_set'))} байт. После VirtualFree(base, 0, MEM_RELEASE) оба счетчика вернулись к прежним значениям. Для освобождения всего региона в VirtualFree переданы базовый адрес, нулевой размер и флаг MEM_RELEASE.")
add_figure(ASSETS / "terminal" / "alloc_1000.png",
           "Рисунок 2 – Снимок вывода терминала: резервирование региона размером 1000 байт")

add_heading("2.2. Запрос 16 МиБ.", 2)
reserve_side = changed(large, "До резервирования", "После резервирования", "working_set")
commit_side = changed(large, "До резервирования", "После резервирования", "commit")
assert reserve_side == commit_side == info["page_size"]
add_para(f"Запрошенные {num(large['requested'])} байт уже кратны размеру страницы, поэтому округление оставило размер равным {num(large['rounded'])} байт. Базовый адрес {large['base']} снова кратен {num(info['granularity'])} байт. После резервирования объем MEM_RESERVE вырос на {num(changed(large, 'До резервирования', 'После резервирования', 'reserved_bytes'))} байт, с {num(snap(large, 'До резервирования')['reserved_bytes'])} до {num(snap(large, 'После резервирования')['reserved_bytes'])}. Число зарезервированных регионов стало равно 3.")
add_caption("Таблица 6 – Счетчики процесса при запросе 16 МиБ")
add_table(
    ["Этап", "Резерв,\nшт.", "Резерв, байт", "Рабочий набор,\nбайт", "Commit, байт"],
    stage_rows(large),
    [4.2, 1.8, 3.3, 3.6, 3.6],
    font_size=10,
)
add_para(f"На шаге резервирования рабочий набор и commit выросли на одну страницу, {num(reserve_side)} байт. Это не размер запрошенного региона: сам регион в этих двух счетчиках еще не проявился. После MEM_COMMIT регион перешел в состояние MEM_COMMIT, число и объем регионов MEM_RESERVE вернулись к значениям до операции, а рабочий набор остался равным {num(snap(large, 'После передачи физической памяти')['working_set'])} байт.")
add_para(f"Запись в каждую из {num(large['rounded'] // info['page_size'])} переданных страниц увеличила рабочий набор с {num(snap(large, 'После передачи физической памяти')['working_set'])} до {num(snap(large, 'После обращения к страницам')['working_set'])} байт и commit с {num(snap(large, 'После передачи физической памяти')['commit'])} до {num(snap(large, 'После обращения к страницам')['commit'])} байт. Обе разности равны {num(large['rounded'])} байт. VirtualFree вернул рабочий набор и commit к значениям, которые были до записи. Частная память PrivateUsage на всех этапах обоих запусков оставалась равной нулю, поэтому далее она не используется как показатель изменения региона.")
add_figure(ASSETS / "terminal" / "alloc_16mb.png",
           "Рисунок 3 – Снимок вывода терминала: резервирование региона размером 16 МиБ")
add_mixed([
    ("Вывод по эксперименту: ", True),
    ("резервирование добавляет регион MEM_PRIVATE в состоянии MEM_RESERVE и увеличивает суммарный объем таких регионов ровно на размер, округленный до страницы. Передача физической памяти не создает новый регион: тот же адрес переходит в MEM_COMMIT и выбывает из суммы MEM_RESERVE. Попадание страниц в рабочий набор происходит при первой записи, а не в момент резервирования. Освобождение MEM_RELEASE возвращает счетчики к состоянию до этой записи.", False),
])

add_heading("3. Сопоставление с Монитором ресурсов.")
add_para("Монитор ресурсов в разделе «Память» показывает для процесса рабочий набор (Working Set), частную память (Private) и выделенную память (Commit). Программа читает те же группы счетчиков через GetProcessMemoryInfo: WorkingSetSize, PrivateUsage и PagefileUsage. Отдельный снимок диспетчера задач не прикладывается: сравнение выполнено по значениям этих счетчиков до операции, после резервирования, после MEM_COMMIT, после записи и после освобождения.")
add_caption("Таблица 7 – Соответствие счетчиков приложения колонкам Монитора ресурсов")
add_table(["Колонка Монитора ресурсов", "Поле счетчика", "Наблюдение в запуске 16 МиБ"], [
    ["Working Set", "WorkingSetSize", f"После записи вырос на {num(large['rounded'])} байт и на столько же уменьшился после освобождения"],
    ["Commit", "PagefileUsage", f"Изменился одновременно с рабочим набором и на ту же величину, {num(large['rounded'])} байт"],
    ["Private", "PrivateUsage", "Во всех снимках оставался равным 0, поэтому по нему изменение региона не видно"],
], [4.2, 3.6, 8.7], font_size=10)
add_para("Картина согласуется с назначением операций. MEM_RESERVE занимает диапазон виртуальных адресов и потому виден обходу VirtualQuery, но не увеличивает рабочий набор на размер региона: физические страницы процессу еще не переданы. MEM_COMMIT меняет состояние региона на переданное. В выполненном запуске рабочий набор и commit выросли не в момент этого вызова, а при последующей записи в страницы: обращение разместило страницы в рабочем наборе. Для запроса 1000 байт рост составил одну страницу, 4 096 байт; для запроса 16 МиБ — все 16 777 216 байт. После освобождения региона рабочий набор и выделенная память вернулись к значениям до записи. Именно эти две колонки Монитора ресурсов и показывают счетчики WorkingSetSize и PagefileUsage.")
add_para("Поле ullAvailVirtual структуры MEMORYSTATUSEX в этих запусках не уменьшилось на размер региона. Оно описывает суммарный свободный объем и в данном прогоне не заменило прямой обход. Количество и объем зарезервированных регионов определялись по State == MEM_RESERVE, и именно этот обход дал приращение, равное размеру региона.")

add_heading("4. Ответы на контрольные вопросы.")
questions = [
    ("Функции, используемые для получения подробной информации о состоянии виртуальной памяти.",
     "Подробное состояние региона возвращает VirtualQuery, а для другого процесса — VirtualQueryEx. Адрес региона передается в lpAddress, результат записывается в MEMORY_BASIC_INFORMATION: базовый адрес, размер, состояние MEM_COMMIT, MEM_RESERVE или MEM_FREE, защита и тип. Чтобы получить карту всего пользовательского пространства, вызов повторяют, продвигая адрес на RegionSize, от минимального до максимального адреса из GetSystemInfo."),
    ("Функции управления виртуальной памятью.",
     "VirtualAlloc резервирует регион (MEM_RESERVE), передает ему физическую память (MEM_COMMIT) или выполняет обе операции сразу. VirtualFree с флагом MEM_RELEASE освобождает регион целиком, с флагом MEM_DECOMMIT возвращает физическую память, сохраняя резерв адресов. VirtualProtect меняет защиту страниц. В работе использованы VirtualAlloc и VirtualFree."),
    ("Использование куч при разработке приложений.",
     "Куча применяется для большого числа небольших блоков, размер которых меньше страницы. Диспетчер кучи резервирует регион и передает физические страницы по мере размещения блоков, а при освобождении может вернуть страницы системе. Для редких крупных объектов достаточно VirtualAlloc, без дополнительной кучи."),
    ("Функции размещения информации в куче.",
     "HeapAlloc выделяет блок в куче, заданной дескриптором. HeapReAlloc меняет его размер, HeapSize возвращает размер, HeapFree освобождает блок. Флаг HEAP_ZERO_MEMORY заполняет новый блок нулями."),
    ("Необходимость создания дополнительных куч процесса.",
     "Дополнительная куча отделяет группу блоков по времени жизни: HeapDestroy освобождает их все сразу. Отдельные кучи уменьшают взаимную фрагментацию разных наборов данных и позволяют отключить сериализацию флагом HEAP_NO_SERIALIZE, если к куче обращается только один поток."),
    ("Функции создания и удаления дополнительных куч процесса.",
     "HeapCreate создает кучу и возвращает ее дескриптор; параметры задают начальный и максимальный размер. HeapDestroy уничтожает кучу вместе с оставшимися в ней блоками. Дескриптор стандартной кучи процесса возвращает GetProcessHeap."),
    ("Функции, используемые для получения общей информации о состоянии виртуальной памяти.",
     "Общую сводку дает GlobalMemoryStatusEx: процент загрузки физической памяти, ее полный и доступный объемы, показатели файла подкачки и доступный виртуальный объем процесса. Перед вызовом в dwLength записывается sizeof(MEMORYSTATUSEX). Гранулярность, размер страницы и границы адресов дает GetSystemInfo. В работе полный объем физической памяти равен " + num(info["total_phys"]) + " байт."),
    ("Каков диапазон адресов виртуального адресного пространства, возвращаемый функцией VirtualQuery?",
     "VirtualQuery не возвращает границы всего адресного пространства. Она описывает один регион, внутрь которого попал переданный адрес: BaseAddress и RegionSize. Возвращаемое значение — число байтов, записанных в структуру, либо нуль, если сведения не получены. Границы пользовательского диапазона в этой работе получены из GetSystemInfo и составили " + info["min_address"] + "–" + info["max_address"] + "."),
    ("Что такое гранулярность выделения памяти?",
     "Гранулярность — выравнивание начального адреса резервируемого региона. В выполненном запуске GetSystemInfo вернула " + num(info["granularity"]) + " байт. Это не размер страницы: страница равна " + num(info["page_size"]) + " байт и является единицей передачи физической памяти. Запрос 1000 байт был округлен до 4 096 байт, а базовый адрес при этом оказался кратен 65 536 байт."),
    ("Для каких целей при создании объекта ядра «проецируемый файл» ему назначается имя?",
     "Имя позволяет другому процессу открыть тот же объект функцией OpenFileMapping и отобразить его в свое адресное пространство. Так несколько процессов получают общий регион данных. Для отображения внутри одного процесса имя не требуется, и в CreateFileMapping можно передать NULL."),
]
for index, (question, answer) in enumerate(questions, 1):
    paragraph = add_para(f"{index}. {question}", bold=True, first=False, after=2, keep=True)
    paragraph.paragraph_format.left_indent = Cm(0.63)
    paragraph.paragraph_format.first_line_indent = Cm(-0.63)
    add_para(answer)

add_heading("5. Исходные коды разработанных приложений.")
add_para("Ниже приведены заголовок общих операций и полные тексты обоих приложений решения Lab5. Проекты предназначены для конфигурации Release x64.")
add_source("Листинг 1 – Файл MemoryUtil.h", sources["MemoryUtil.h"])
doc.add_page_break()
add_source("Листинг 2 – Файл SPO_Lr5_Info.cpp", sources["SPO_Lr5_Info.cpp"])
doc.add_page_break()
add_source("Листинг 3 – Файл SPO_Lr5_Alloc.cpp", sources["SPO_Lr5_Alloc.cpp"])

add_heading("6. Выводы.")
add_para(f"В ходе работы разработаны два консольных приложения Win32. SPO_Lr5_Info определило гранулярность выделения {num(info['granularity'])} байт, размер страницы {num(info['page_size'])} байт, диапазон пользовательских адресов {info['min_address']}–{info['max_address']} и полный объем физической памяти {num(info['total_phys'])} байт. Обход VirtualQuery нашел {info['reserved_count']} зарезервированных региона общим объемом {num(info['reserved_bytes'])} байт. Сумма объемов свободных, зарезервированных и переданных регионов совпала с длиной этого диапазона.")
add_para("SPO_Lr5_Alloc по заданию бригады №10 резервирует регион и через 10 секунд передает ему физическую память. Для 1000 байт система создала регион в 4096 байт, для 16 777 216 байт сохранила запрошенный размер. В обоих случаях адрес был выровнен по гранулярности 64 Кбайт, состояние сменилось с MEM_RESERVE на MEM_COMMIT, а объем зарезервированных регионов на время резерва вырос ровно на размер региона. Рабочий набор увеличился на ту же величину только после записи в страницы и вернулся после VirtualFree. Таким образом, резервирование выделяет адреса, передача памяти меняет состояние региона, а физическое присутствие страниц в рабочем наборе наступает при обращении к ним.")

footer_p = section.footer.paragraphs[0]
footer_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = footer_p.add_run()
format_run(run, size=12)
begin = OxmlElement("w:fldChar")
begin.set(qn("w:fldCharType"), "begin")
instr = OxmlElement("w:instrText")
instr.set(qn("xml:space"), "preserve")
instr.text = " PAGE "
separate = OxmlElement("w:fldChar")
separate.set(qn("w:fldCharType"), "separate")
text = OxmlElement("w:t")
text.text = "2"
end = OxmlElement("w:fldChar")
end.set(qn("w:fldCharType"), "end")
run._r.extend([begin, instr, separate, text, end])

def apply_ready_title(path):
    """Подставляет титульный лист из отчета по лабораторной работе №3 и меняет номер и тему."""
    from copy import deepcopy

    source = Document(ROOT.parent / "Lab3" / "Отчет_СПО_ЛР3.docx")
    target = Document(path)
    source_body = list(source.element.body)
    target_body = target.element.body
    source_title = []
    for child in source_body:
        source_title.append(child)
        if child.tag == qn("w:p") and "w:type=\"page\"" in child.xml:
            break
    else:
        raise RuntimeError("В отчете лабораторной №3 не найден разрыв страницы титульного листа")

    logo_rid = None
    for child in list(target_body):
        if child.tag == qn("w:sectPr"):
            continue
        for blip in child.iter(qn("a:blip")):
            logo_rid = blip.get(qn("r:embed"))
            break
        if logo_rid or (child.tag == qn("w:p") and "w:type=\"page\"" in child.xml):
            if logo_rid or "w:type=\"page\"" in child.xml:
                break
    if not logo_rid:
        raise RuntimeError("В отчете лабораторной №5 не найден рисунок герба")

    for child in list(target_body):
        if child.tag == qn("w:sectPr"):
            continue
        target_body.remove(child)
        if child.tag == qn("w:p") and "w:type=\"page\"" in child.xml:
            break

    anchor = target_body[0]
    embed = qn("r:embed")
    for child in source_title:
        clone = deepcopy(child)
        for blip in clone.iter(qn("a:blip")):
            blip.set(embed, logo_rid)
        for node in clone.iter(qn("w:t")):
            if node.text == "3":
                node.text = "5"
            elif node.text and node.text.startswith("ПРОЦЕССЫ И ПОТОКИ"):
                node.text = "Выделение виртуальной памяти"
        anchor.addprevious(clone)

    section = target.sections[0]._sectPr
    for reference in list(section.findall(qn("w:headerReference"))):
        section.remove(reference)
    target.save(path)


doc.save(OUT)
apply_ready_title(OUT)
print(OUT)
