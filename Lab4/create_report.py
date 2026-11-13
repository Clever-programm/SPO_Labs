import json
from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "Отчет_СПО_ЛР4.docx"
ASSETS = ROOT / "assets"
MEAS = ROOT / "measurements"
results = json.loads((MEAS / "results.json").read_text(encoding="utf-8"))
sources = {
    "Mutex": (ROOT / "SPO_Lr4_Mutex" / "SPO_Lr4_Mutex.cpp").read_text(encoding="utf-8"),
    "Event": (ROOT / "SPO_Lr4_Event" / "SPO_Lr4_Event.cpp").read_text(encoding="utf-8"),
    "Deadlock": (ROOT / "SPO_Lr4_Deadlock" / "SPO_Lr4_Deadlock.cpp").read_text(encoding="utf-8"),
}


def result(program, sync=None, sleep=None):
    for item in results:
        if item["program"] != program:
            continue
        if sync is not None and item.get("sync") != sync:
            continue
        if sleep is not None and item.get("sleep") != sleep:
            continue
        return item
    raise KeyError((program, sync, sleep))


# Контроль соответствия отчета фактическим результатам запусков.
for program in ("Mutex", "Event"):
    assert result(program, 1, 1)["global"] == 124
    assert result(program, 0, 1)["global"] == 112
    assert result(program, 1, 0)["global"] == 124
    assert result(program, 0, 0)["global"] == 124
assert result("Deadlock")["over_time"] is True
assert result("Deadlock")["returncode"] == 2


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


def add_console(text, caption):
    add_caption(caption)
    table = doc.add_table(rows=1, cols=1)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    table.columns[0].width = Cm(16.5)
    cell = table.cell(0, 0)
    cell.width = Cm(16.5)
    set_cell_margins(cell, top=120, start=140, bottom=120, end=140)
    shade(cell, "F2F2F2")
    prevent_row_split(table.rows[0])
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    lines = text.replace("\r\n", "\n").replace("\r", "\n").strip("\n").split("\n")
    for i, line in enumerate(lines):
        if i:
            p.add_run().add_break()
        format_run(p.add_run(line or " "), size=10, font="Consolas")
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def add_source(caption, source):
    add_caption(caption)
    for line in source.splitlines():
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.keep_together = True
        format_run(p.add_run(line or " "), size=9, font="Consolas")


def result_rows(program):
    labels = {
        (1, 1): "Включена",
        (0, 1): "Отключена",
        (1, 0): "Включена",
        (0, 0): "Отключена",
    }
    rows = []
    for sync, sleep in ((1, 1), (0, 1), (1, 0), (0, 0)):
        item = result(program, sync, sleep)
        rows.append([
            labels[(sync, sleep)],
            "Есть" if sleep else "Нет",
            "124",
            str(item["global"]),
            "Корректно" if item["global"] == 124 and sync else (
                "Потеряны 12 увеличений" if item["global"] == 112 else
                "Гонка возможна, несмотря на 124"
            ),
        ])
    return rows


# Титульный лист.
for line in [
    "МИНИСТЕРСТВО ОБРАЗОВАНИЯ И НАУКИ",
    "РОССИЙСКОЙ ФЕДЕРАЦИИ",
    "Федеральное государственное бюджетное образовательное учреждение",
    "высшего образования",
    "САМАРСКИЙ ГОСУДАРСТВЕННЫЙ ТЕХНИЧЕСКИЙ УНИВЕРСИТЕТ",
]:
    add_para(line, size=12, align=WD_ALIGN_PARAGRAPH.CENTER, first=False, after=0)
add_para("", first=False, after=4)
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.add_run().add_picture(str(ASSETS / "samgtu_logo.png"), width=Cm(3.12))
for line in [
    "Институт автоматики и информационных технологий",
    "Кафедра «Информатика и вычислительная техника»",
]:
    add_para(line, size=12, align=WD_ALIGN_PARAGRAPH.CENTER, first=False, after=0)
add_para("", first=False, after=18)
add_para("ОТЧЕТ", size=15, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, first=False, after=6)
add_para("о выполнении лабораторной работы №4", size=15, bold=True,
         align=WD_ALIGN_PARAGRAPH.CENTER, first=False, after=12)
add_para("по дисциплине «Системное программное обеспечение»",
         align=WD_ALIGN_PARAGRAPH.CENTER, first=False, after=6)
add_para("на тему «Средства синхронизации потоков»",
         align=WD_ALIGN_PARAGRAPH.CENTER, first=False, after=20)
cover = doc.add_table(rows=0, cols=3)
cover.alignment = WD_TABLE_ALIGNMENT.CENTER
cover.autofit = False
for values in [
    ("Преподаватель", "доцент", "К.В. Портнов"),
    ("", "ст. преподаватель", "С.А. Федосов"),
    ("Студенты", "3-ИАИТ-119", "П.М. Марченко"),
    ("", "3-ИАИТ-119", "И.Д. Царегородцев"),
]:
    row = cover.add_row()
    for i, value in enumerate(values):
        cell = row.cells[i]
        cell.width = Cm([4.0, 6.0, 6.0][i])
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if i == 2 else WD_ALIGN_PARAGRAPH.CENTER
        format_run(p.add_run(value), size=12)
add_para("", first=False, after=18)
add_para("Самара 2026 г.", size=12, align=WD_ALIGN_PARAGRAPH.CENTER, first=False, after=0)
doc.add_page_break()

add_mixed([
    ("Цель работы: ", True),
    ("практическое знакомство с методами синхронизации двух потоков одного процесса с помощью критических секций и объектов ядра ОС MS Windows — мьютексов, семафоров и событий, а также с тупиками и их распознаванием средствами ОС Windows.", False),
])
add_heading("Задание.")
for number, task in enumerate([
    "выполнить базовое консольное приложение, в котором два потока увеличивают глобальную переменную и синхронизируются мьютексом; убедиться, что конечное значение global равно 124;",
    "отключить синхронизацию, выполнить приложение и объяснить полученное значение global;",
    "закомментировать Sleep(1), повторить запуск и объяснить изменение результата;",
    "для бригады №10 заменить мьютекс событием с ручным сбросом и повторить пункты 2–4;",
    "создать тупик двух потоков на двух неразделяемых ресурсах с противоположным порядком захвата; признаком тупика должно быть сообщение Over time после ожидания 1000 мс;",
    "письменно объяснить поведение приложений с мьютексом, критической секцией, семафором и событием при досрочном завершении одного из потоков.",
], 1):
    add_numbered(number, task)
add_para("Работа выполнена в Microsoft Visual Studio на языке C++ с использованием Win32 API. Создано решение Lab4, содержащее три консольных приложения. Для переключения режимов без изменения исходного кода первые два приложения принимают аргументы sync и sleep: значение 1 включает синхронизацию или задержку, значение 0 отключает ее. Эти аргументы соответствуют комментированию соответствующих вызовов, предусмотренному методическими указаниями.")
add_caption("Таблица 1 – Разработанные приложения")
add_table(["Проект", "Средство синхронизации", "Назначение"], [
    ["SPO_Lr4_Mutex", "Неименованный мьютекс", "Повторение базового примера и экспериментов без синхронизации и задержки"],
    ["SPO_Lr4_Event", "Два события с ручным сбросом", "Индивидуальное задание бригады №10"],
    ["SPO_Lr4_Deadlock", "Два события с ручным сбросом", "Создание и распознавание тупика на двух ресурсах"],
], [4.0, 5.0, 7.5], font_size=11)

add_heading("1. Синхронизация с помощью мьютекса.")
add_para("Глобальная переменная global имеет начальное значение 100. Каждый из двух потоков выполняет 12 итераций, поэтому при корректной синхронизации конечное значение должно быть 100 + 12 + 12 = 124. Критический участок включает чтение global в локальную переменную, увеличение на 1 и запись результата обратно. До входа вызывается WaitForSingleObject(hMx, INFINITE), после выхода — ReleaseMutex(hMx). Мьютекс создается CreateMutex(NULL, FALSE, NULL), а главный поток ожидает оба рабочих потока с помощью WaitForMultipleObjects.")
add_caption("Таблица 2 – Результаты выполнения приложения SPO_Lr4_Mutex")
add_table(["Синхронизация", "Sleep(1)", "Ожидаемое\nзначение", "Полученное\nзначение", "Результат"],
          result_rows("Mutex"), [3.3, 2.0, 2.6, 2.6, 6.0], font_size=10)
add_console(
    "MODE=mutex; sync=1; sleep=1\n"
    "1 th; 101; 1\n"
    "2 th; 102; 1\n"
    "1 th; 103; 2\n"
    "2 th; 104; 2\n"
    "...\n"
    "1 th; 123; 12\n"
    "2 th; 124; 12\n"
    "global=124",
    "Фрагмент вывода с включенной синхронизацией",
)
add_console(
    "MODE=mutex; sync=0; sleep=1\n"
    "2 th; 101; 1\n"
    "1 th; 101; 1\n"
    "2 th; 102; 2\n"
    "1 th; 102; 2\n"
    "...\n"
    "1 th; 112; 12\n"
    "2 th; 112; 12\n"
    "global=112",
    "Фрагмент вывода без синхронизации при наличии Sleep(1)",
)
add_mixed([
    ("Вывод по эксперименту: ", True),
    ("мьютекс обеспечивает взаимоисключающий доступ, поэтому оба режима с включенной синхронизацией завершились значением 124. Без синхронизации при Sleep(1) получено 112: задержка между чтением и записью увеличивает окно гонки, оба потока часто читают одно исходное значение и записывают одинаковый результат. Из 24 увеличений сохранились только 12, то есть 12 обновлений потеряны. После отключения Sleep(1) без синхронизации в выполненном запуске также получено 124, поскольку критический участок стал очень коротким и переключения потоков внутри него не произошло. Это случайный конкретный исход, а не доказательство корректности: гонка остается возможной при другом планировании потоков.", False),
])

add_heading("2. Синхронизация событиями с ручным сбросом.")
add_para("Согласно таблице 17 методических указаний для бригады №10 использованы события с ручным сбросом: CreateEvent(NULL, TRUE, initialState, NULL). Для корректной передачи очереди созданы два события hTurn1 и hTurn2. Первое изначально находится в сигнальном состоянии, второе — в несигнальном. Первый поток после WaitForSingleObject(hTurn1, INFINITE) сбрасывает hTurn1 функцией ResetEvent, выполняет критический участок и переводит hTurn2 в сигнальное состояние функцией SetEvent. Второй поток действует симметрично. Таким образом, право входа поочередно передается от одного потока другому.")
add_para("Два события применены сознательно. Одно событие с ручным сбросом, переведенное в сигнальное состояние, может одновременно пропустить всех ожидающих потоков; более того, другой поток может успеть войти до вызова ResetEvent первым потоком. Раздельные события очереди устраняют эту гонку и обеспечивают требуемое взаимоисключение, не заменяя ручной сброс автоматическим.")
add_caption("Таблица 3 – Результаты выполнения приложения SPO_Lr4_Event")
add_table(["Синхронизация", "Sleep(1)", "Ожидаемое\nзначение", "Полученное\nзначение", "Результат"],
          result_rows("Event"), [3.3, 2.0, 2.6, 2.6, 6.0], font_size=10)
add_console(
    "MODE=manual-reset event; sync=1; sleep=1\n"
    "1 th; 101; 1\n"
    "2 th; 102; 1\n"
    "1 th; 103; 2\n"
    "2 th; 104; 2\n"
    "...\n"
    "1 th; 123; 12\n"
    "2 th; 124; 12\n"
    "global=124",
    "Фрагмент вывода при синхронизации ручными событиями",
)
add_mixed([
    ("Вывод по эксперименту: ", True),
    ("результаты совпали с экспериментом на мьютексе: 124 при включенной синхронизации, 112 без нее при Sleep(1) и 124 в конкретном запуске без синхронизации и задержки. Следовательно, пара ручных событий корректно организует поочередный доступ, а причина потери обновлений при отключении синхронизации не зависит от выбранного объекта ядра.", False),
])

add_heading("3. Создание и распознавание тупика.")
add_para("В приложении SPO_Lr4_Deadlock каждый ресурс представлен событием с ручным сбросом. Сигнальное состояние означает, что ресурс свободен. Функция Acquire ожидает событие и сбрасывает его, функция Release снова устанавливает событие. Первый поток захватывает ресурс 1 и пытается захватить ресурс 2; второй захватывает ресурс 2 и пытается захватить ресурс 1. Задержка Sleep(100) после первого захвата дает обоим потокам время занять свой первый ресурс до запроса второго.")
add_para("В результате первый поток удерживает ресурс 1 и ждет ресурс 2, а второй удерживает ресурс 2 и ждет ресурс 1. Ни один не может продолжить выполнение и освободить захваченный ресурс — возникает циклическое ожидание. Главный поток ожидает завершения рабочих потоков 1000 мс, получает WAIT_TIMEOUT и выводит Over time.")
add_console(result("Deadlock")["output"], "Результат выполнения приложения SPO_Lr4_Deadlock")
add_para("После истечения времени ожидания main закрывает дескрипторы и завершает только тестовый процесс с кодом 2; вместе с ним прекращаются оба заблокированных потока. Никакие системные параметры, службы, другие процессы и параметры удаленного сеанса не изменялись.")
add_mixed([
    ("Вывод по эксперименту: ", True),
    ("сообщение Over time подтверждает, что рабочие потоки не завершились за 1000 мс из-за взаимной блокировки. Тайм-аут позволяет обнаружить тупик, но сам по себе не устраняет его причину. Для предотвращения подобного тупика оба потока должны захватывать ресурсы в одинаковом порядке либо использовать комплексное ожидание с возможностью отката.", False),
])

add_heading("4. Поведение средств синхронизации при досрочном завершении потока.")
add_para("Предположим, что поток вошел в критический участок и завершился до освобождения средства синхронизации. Поведение оставшихся потоков зависит от наличия владельца у объекта и от того, распознает ли операционная система преждевременное завершение владельца.")
add_caption("Таблица 4 – Сравнение поведения средств синхронизации")
add_table(["Средство", "Действие системы при завершении потока", "Последствие для приложения"], [
    ["Мьютекс", "Мьютекс имеет владельца. Система помечает его покинутым и освобождает; следующий ожидающий поток получает WAIT_ABANDONED и становится владельцем.", "Ожидание не становится бесконечным, но поток обязан учесть WAIT_ABANDONED: общие данные могут быть повреждены или находиться в промежуточном состоянии."],
    ["Критическая секция", "CRITICAL_SECTION не является объектом ядра с автоматическим восстановлением. При завершении владельца ее состояние не определено, автоматического освобождения нет.", "Потоки в EnterCriticalSection могут ожидать бесконечно; продолжать работу с общими данными небезопасно."],
    ["Семафор", "Владельца нет. Завершение потока не увеличивает счетчик автоматически: для этого нужен ReleaseSemaphore.", "Если поток завершился после уменьшения счетчика, ресурс остается занятым. При нулевом счетчике остальные потоки ждут, пока другой поток не увеличит счетчик."],
    ["Событие", "Владельца нет. Завершение потока само по себе не меняет сигнальное состояние события.", "Если поток не вызвал SetEvent, ожидающие потоки могут блокироваться бесконечно. Состояние уже установленного события сохраняется."],
], [3.0, 6.7, 6.8], font_size=10)
add_para("Для события важен тип сброса. Событие с ручным сбросом остается сигнальным до ResetEvent и пропускает всех ожидающих, поэтому преждевременный SetEvent может нарушить взаимоисключение. Событие с автоматическим сбросом освобождает только один ожидающий поток и затем возвращается в несигнальное состояние. В разработанном приложении завершение потока после ResetEvent его собственного события, но до SetEvent события другого потока приведет к ожиданию второго потока.")

add_heading("5. Ответы на контрольные вопросы.")
questions = [
    ("Функции Win32, использованные при выполнении работы.",
     "CreateThread — создание потоков; Sleep — временная приостановка; WaitForSingleObject и WaitForMultipleObjects — ожидание объектов и завершения потоков; CreateMutex и ReleaseMutex — создание и освобождение мьютекса; CreateEvent, SetEvent и ResetEvent — создание события, установка и сброс его состояния; CloseHandle — закрытие дескрипторов; GetLastError — получение кода последней ошибки."),
    ("В чем состоит отличие критического участка от критической секции?",
     "Критический участок — это фрагмент кода, обращающийся к общему неразделяемому ресурсу. Критическая секция — средство синхронизации Win32, представленное переменной CRITICAL_SECTION и ограничивающее одновременное выполнение таких участков потоками одного процесса."),
    ("В каких случаях требуется синхронизация потоков, которым необходим доступ к одному и тому же ресурсу?",
     "Синхронизация требуется, если хотя бы один поток изменяет общий ресурс и одновременный доступ может нарушить целостность данных либо необходимый порядок операций. Особенно важна защита составных операций вида «прочитать — изменить — записать», которые не являются атомарными. При неизменяемых данных и независимых операциях чтения взаимоисключение обычно не нужно."),
    ("Каким образом организуется синхронизация потоков с помощью событий?",
     "Событие создается CreateEvent. Поток ожидает сигнального состояния WaitForSingleObject; SetEvent переводит событие в сигнальное состояние. Для ручного события ResetEvent возвращает несигнальное состояние, а SetEvent может освободить всех ожидающих. Автоматическое событие после успешного ожидания сбрасывается системой и освобождает одного потока. В работе два ручных события передают потокам право входа по очереди."),
    ("Синхронизация потоков с помощью критических секций.",
     "Глобальная переменная CRITICAL_SECTION инициализируется InitializeCriticalSection. Перед критическим участком вызывается EnterCriticalSection, после него — LeaveCriticalSection. Пока один поток владеет секцией, другие потоки того же процесса ждут. После использования вызывается DeleteCriticalSection. Секция не предназначена для синхронизации разных процессов."),
    ("Синхронизация потоков с помощью семафоров.",
     "CreateSemaphore задает начальное и максимальное значения счетчика. Успешное ожидание уменьшает счетчик, если он больше нуля; при нуле поток ждет. ReleaseSemaphore увеличивает счетчик на указанное число. Семафор ограничивает количество потоков, одновременно использующих ресурс; при максимальном счетчике 1 он может выполнять роль взаимоисключения."),
    ("Какова роль вызова функции ReleaseMutex в синхронизации потоков с помощью мьютексов?",
     "ReleaseMutex отказывается от владения мьютексом и переводит его в сигнальное состояние, позволяя системе предоставить мьютекс следующему ожидающему потоку. Вызывать функцию должен поток-владелец после завершения критического участка; без освобождения остальные потоки не получат нормальный доступ."),
    ("В чем состоит отличие поведения приложений, использующих мьютексы, критические секции, семафоры и события?",
     "Все четыре средства могут защитить критический участок, но мьютекс и критическая секция имеют владельца и обеспечивают взаимоисключение, семафор управляет счетчиком ресурсов, а событие — сигнальным состоянием. Мьютекс работает между процессами и распознает завершение владельца через WAIT_ABANDONED; критическая секция быстрее в типичном случае, но ограничена процессом и не восстанавливается автоматически. Семафоры и события не имеют владельца, поэтому завершение потока не восстанавливает счетчик или состояние."),
    ("Понятие тупика двух потоков.",
     "Тупик — состояние, при котором каждый поток удерживает ресурс, необходимый другому, и ждет ресурс, удерживаемый другим потоком. Из-за циклического ожидания ни один не может продолжить работу без внешнего вмешательства. В работе тупик обнаружен по WAIT_TIMEOUT через 1000 мс."),
]
for i, (question, answer) in enumerate(questions, 1):
    p = add_para(f"{i}. {question}", bold=True, first=False, after=2, keep=True)
    p.paragraph_format.left_indent = Cm(0.63)
    p.paragraph_format.first_line_indent = Cm(-0.63)
    add_para(answer)

add_heading("6. Исходные коды разработанных приложений.")
add_para("Ниже приведены полные тексты всех трех приложений решения Lab4. Проекты собраны в конфигурации Release x64.")
add_source("Листинг 1 – Файл SPO_Lr4_Mutex.cpp", sources["Mutex"])
doc.add_page_break()
add_source("Листинг 2 – Файл SPO_Lr4_Event.cpp", sources["Event"])
doc.add_page_break()
add_source("Листинг 3 – Файл SPO_Lr4_Deadlock.cpp", sources["Deadlock"])

add_heading("7. Выводы.")
add_para("В ходе работы разработаны и собраны три консольных приложения Win32: базовый пример с мьютексом, вариант бригады №10 с событиями ручного сброса и приложение для воспроизведения тупика. При включенной синхронизации оба первых приложения во всех режимах дали ожидаемое значение global = 124. Без синхронизации при Sleep(1) получено global = 112, что наглядно демонстрирует потерю обновлений из-за неатомарной последовательности чтения, изменения и записи общей переменной. Получение 124 после отключения задержки не устраняет гонку, а лишь показывает, что в конкретном запуске планировщик не переключил потоки внутри короткого критического участка.")
add_para("Пара событий с ручным сбросом успешно организовала поочередный доступ к ресурсу. При моделировании тупика противоположный порядок захвата двух ресурсов привел к циклическому ожиданию, которое главный поток распознал по тайм-ауту и сообщением Over time. Таким образом, корректная работа многопоточного приложения требует не только защиты каждого критического участка, но и согласованного порядка захвата ресурсов, обязательного освобождения средств синхронизации и обработки досрочного завершения потоков.")

# Верхний колонтитул и номер страницы; на титульном листе они скрыты.
header_p = section.header.paragraphs[0]
header_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
format_run(header_p.add_run("Лабораторная работа №4. Средства синхронизации потоков"),
           size=10, color="666666")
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

doc.save(OUT)
print(OUT)
