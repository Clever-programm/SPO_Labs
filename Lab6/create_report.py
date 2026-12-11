import json
from copy import deepcopy
from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "Отчет_СПО_ЛР6.docx"
ASSETS = ROOT / "assets"
MEAS = ROOT / "measurements"
data = json.loads((MEAS / "results.json").read_text(encoding="utf-8"))
implicit = data["implicit"]
explicit = data["explicit"]
assert implicit["rows"] == explicit["rows"]
assert len(implicit["rows"]) == 13
assert data["missing_error"] == 126
assert data["implicit_missing_code"] != 0
assert int(implicit["base"], 16) != 0
assert int(explicit["base"], 16) != 0

expected_rows = []
for item in data["expected"]:
    text = "(пустая строка)" if item["text"] == "" else item["text"]
    expected_rows.append({"text": text, "class": item["class"], "title": item["title"]})
assert implicit["rows"] == expected_rows

sources = {
    "Classify.h": (ROOT / "include" / "Classify.h").read_text(encoding="utf-8"),
    "ClassText.h": (ROOT / "include" / "ClassText.h").read_text(encoding="utf-8"),
    "Console.h": (ROOT / "include" / "Console.h").read_text(encoding="utf-8"),
    "Samples.h": (ROOT / "include" / "Samples.h").read_text(encoding="utf-8"),
    "SPO_Lr6_Dll.cpp": (ROOT / "SPO_Lr6_Dll" / "SPO_Lr6_Dll.cpp").read_text(encoding="utf-8"),
    "SPO_Lr6_Implicit.cpp": (ROOT / "SPO_Lr6_Implicit" / "SPO_Lr6_Implicit.cpp").read_text(encoding="utf-8"),
    "SPO_Lr6_Explicit.cpp": (ROOT / "SPO_Lr6_Explicit" / "SPO_Lr6_Explicit.cpp").read_text(encoding="utf-8"),
}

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
    paragraph = doc.add_paragraph()
    paragraph.alignment = align
    paragraph.paragraph_format.space_before = Pt(before)
    paragraph.paragraph_format.space_after = Pt(after)
    paragraph.paragraph_format.line_spacing = 1.15
    paragraph.paragraph_format.keep_with_next = keep
    if first:
        paragraph.paragraph_format.first_line_indent = Cm(1.25)
    format_run(paragraph.add_run(text), size=size, bold=bold)
    return paragraph


def add_mixed(parts, *, first=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY, after=6):
    paragraph = doc.add_paragraph()
    paragraph.alignment = align
    paragraph.paragraph_format.line_spacing = 1.15
    paragraph.paragraph_format.space_after = Pt(after)
    if first:
        paragraph.paragraph_format.first_line_indent = Cm(1.25)
    for text, bold in parts:
        format_run(paragraph.add_run(text), bold=bold)
    return paragraph


def add_heading(text, level=1):
    paragraph = doc.add_paragraph(style=f"Heading {level}")
    paragraph.paragraph_format.keep_with_next = True
    format_run(paragraph.add_run(text), bold=True)
    return paragraph


def add_numbered(number, text):
    paragraph = add_para(f"{number}) {text}", first=False)
    paragraph.paragraph_format.left_indent = Cm(1.25)
    paragraph.paragraph_format.first_line_indent = Cm(-0.63)
    return paragraph


def add_caption(text):
    return add_para(text, size=12, align=WD_ALIGN_PARAGRAPH.CENTER, first=False, after=8, keep=True)


def shade(cell, fill="E7E6E6"):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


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


def add_table(headers, rows, widths_cm, font_size=12):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    for index, width in enumerate(widths_cm):
        table.columns[index].width = Cm(width)
    for r_idx, values in enumerate([headers] + rows):
        row = table.rows[0] if r_idx == 0 else table.add_row()
        prevent_row_split(row)
        if r_idx == 0:
            tr_pr = row._tr.get_or_add_trPr()
            header = OxmlElement("w:tblHeader")
            header.set(qn("w:val"), "true")
            tr_pr.append(header)
        for index, value in enumerate(values):
            cell = row.cells[index]
            cell.width = Cm(widths_cm[index])
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_margins(cell)
            cell.text = ""
            paragraph = cell.paragraphs[0]
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER if r_idx == 0 or index > 0 else WD_ALIGN_PARAGRAPH.LEFT
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.line_spacing = 1.0
            format_run(paragraph.add_run(str(value)), size=font_size, bold=r_idx == 0)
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
        paragraph = doc.add_paragraph()
        paragraph.paragraph_format.space_after = Pt(0)
        paragraph.paragraph_format.line_spacing = 1.0
        paragraph.paragraph_format.keep_together = True
        format_run(paragraph.add_run(line or " "), size=9, font="Consolas")


def apply_ready_title(path, number, topic):
    source = Document(ROOT.parent / "Lab3" / "Отчет_СПО_ЛР3.docx")
    target = Document(path)
    source_title = []
    for child in list(source.element.body):
        source_title.append(child)
        if child.tag == qn("w:p") and "w:type=\"page\"" in child.xml:
            break
    else:
        raise RuntimeError("В отчете лабораторной №3 не найден разрыв страницы титульного листа")

    logo_rid = None
    target_body = target.element.body
    for child in list(target_body):
        if child.tag == qn("w:sectPr"):
            continue
        for blip in child.iter(qn("a:blip")):
            logo_rid = blip.get(qn("r:embed"))
            break
        if logo_rid:
            break
    if not logo_rid:
        raise RuntimeError("В отчете лабораторной №6 не найден рисунок герба")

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
                node.text = number
            elif node.text and node.text.startswith("ПРОЦЕССЫ И ПОТОКИ"):
                node.text = topic
        anchor.addprevious(clone)

    sect = target.sections[0]._sectPr
    for reference in list(sect.findall(qn("w:headerReference"))):
        sect.remove(reference)
    target.save(path)


logo = doc.add_paragraph()
logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
logo.add_run().add_picture(str(ASSETS / "samgtu_logo.png"), width=Cm(2.2))
doc.add_page_break()

add_mixed([("Цель работы: ", True),
           ("освоение методики создания и использования динамически загружаемых библиотек (DLL) в среде Microsoft Visual Studio.", False)])

add_heading("Задание.")
add_para("По таблице 21 методических указаний для бригад №9 и №10 функция библиотеки определяет класс строки s: 1 — идентификатор, 2 — целое число, 3 — произвольная строка. Дальше нужно разработать два приложения: одно подключает библиотеку неявной компоновкой, другое — явной.")
add_numbered("1", "создать DLL с функцией ClassifyString, которая возвращает класс переданной строки;")
add_numbered("2", "разработать приложение SPO_Lr6_Implicit и вызывать функцию как обычную, подключив импортную библиотеку;")
add_numbered("3", "разработать приложение SPO_Lr6_Explicit, загрузить ту же DLL функцией LoadLibrary и получить адрес ClassifyString через GetProcAddress.")
add_para("Решение собрано в Lab6.sln для конфигурации Release x64. Проект библиотеки имеет тип Dynamic Library и складывает SPO_Lr6_Dll.dll вместе с импортной библиотекой SPO_Lr6_Dll.lib в общий каталог вывода. Оба приложения используют тот же каталог, поэтому загрузчик находит DLL рядом с exe-файлом. Проект явной компоновки на библиотеку импорта не ссылается.")

add_heading("Правила классификации.")
add_para("В методических указаниях названия классов приведены без формального критерия. В программе приняты следующие правила.")
add_para("Идентификатор — непустая строка. Первый символ является латинской или русской буквой, включая «Ё» и «ё», либо знаком подчеркивания. Каждый следующий символ является буквой, десятичной цифрой или знаком подчеркивания.")
add_para("Целое число состоит из необязательного знака «+» или «-» и одной или нескольких десятичных цифр. Других символов в строке нет. Одиночный знак без цифр целым числом не считается, поэтому «+» получает класс 3.")
add_para("Пустая строка и нулевой указатель получают класс 3. Сначала проверяется целое число, затем идентификатор. При этих правилах одна и та же строка не может одновременно быть целым числом и идентификатором: число начинается со знака или цифры, идентификатор — с буквы или подчеркивания. Все остальные строки, в том числе «12abc», «3.14» и «hello world», относятся к произвольным.")
add_para("Функция экспортируется с соглашением языка C: extern \"C\" и __declspec(dllexport). Для явной загрузки это дает незадекорированное имя ClassifyString. Тип std::string через границу DLL не передается: у неявной и явной сборки могла бы отличаться библиотека времени выполнения. Аргумент имеет тип const wchar_t*, поэтому латинские и русские буквы разбираются одинаково.")

add_heading("Результаты.")
add_para("Оба приложения получили один и тот же набор из 13 строк: идентификаторы на латинице, кириллице и с подчеркиванием, целые числа со знаком и с ведущими нулями, пустую строку и несколько произвольных строк. Классы совпали построчно.")

table_rows = [[item["text"], str(item["class"]), item["title"]] for item in implicit["rows"]]
add_table(["Строка", "Класс", "Значение"], table_rows, [7.2, 2.4, 6.6])
add_para("")
add_para(f"При неявной компоновке загрузчик сам спроецировал SPO_Lr6_Dll.dll. GetModuleHandle вернула базовый адрес {implicit['base']}. Вызов ClassifyString в тексте приложения ничем не отличается от вызова обычной функции: адрес подставляет загрузчик по записи в секции импорта.")
add_figure(ASSETS / "terminal" / "implicit.png",
           "Рисунок 1 – Классификация строк при неявной компоновке")
add_para(f"При явной компоновке LoadLibrary загрузила тот же файл, GetProcAddress нашла ClassifyString, а после обработки строк FreeLibrary освободила модуль. Базовый адрес в этом запуске равен {explicit['base']}. Набор классов совпал с неявной компоновкой.")
add_figure(ASSETS / "terminal" / "explicit.png",
           "Рисунок 2 – Классификация строк при явной компоновке")
add_para(f"Затем файл SPO_Lr6_Dll.dll был убран из каталога приложения. Явное приложение запустилось и сообщило, что LoadLibrary не выполнилась, код ошибки {data['missing_error']}. Это код ERROR_MOD_NOT_FOUND: модуль не найден. Неявное приложение в том же условии не напечатало ни одной строки и завершилось с кодом {data['implicit_missing_code']}: загрузчик не смог разрешить импорт ClassifyString и не передал управление в main.")
add_figure(ASSETS / "terminal" / "explicit_missing.png",
           "Рисунок 3 – Явная компоновка при отсутствии файла DLL")

add_heading("Исходные коды разработанных приложений.")
add_para("Ниже приведены заголовки и полные тексты библиотеки и обоих приложений. Общий разбор командной строки и файла со строками вынесен в Samples.h, чтобы оба приложения печатали результат одинаково и отличие сводилось к способу подключения.")
add_source("Листинг 1 – Файл Classify.h", sources["Classify.h"])
add_source("Листинг 2 – Файл ClassText.h", sources["ClassText.h"])
add_source("Листинг 3 – Файл Console.h", sources["Console.h"])
doc.add_page_break()
add_source("Листинг 4 – Файл Samples.h", sources["Samples.h"])
doc.add_page_break()
add_source("Листинг 5 – Файл SPO_Lr6_Dll.cpp", sources["SPO_Lr6_Dll.cpp"])
doc.add_page_break()
add_source("Листинг 6 – Файл SPO_Lr6_Implicit.cpp", sources["SPO_Lr6_Implicit.cpp"])
add_source("Листинг 7 – Файл SPO_Lr6_Explicit.cpp", sources["SPO_Lr6_Explicit.cpp"])

add_heading("Выводы.")
add_para("В ходе работы создана динамически загружаемая библиотека SPO_Lr6_Dll с одной экспортируемой функцией ClassifyString. Для бригад №9 и №10 она относит строку к идентификатору, целому числу или произвольной строке. На 13 контрольных строках, включая кириллицу, знак числа, пустую строку и строки с пробелом и точкой, оба приложения вернули одни и те же классы.")
add_para("Неявная компоновка проще в вызове: достаточно заголовка с dllimport и библиотеки импорта SPO_Lr6_Dll.lib. Платой за это является жесткая зависимость при старте. Когда файла DLL рядом не оказалось, процесс завершился до входа в main. Явная компоновка требует LoadLibrary, GetProcAddress и FreeLibrary, зато приложение само обрабатывает отсутствие библиотеки: в выполненном запуске LoadLibrary вернула код 126, и программа завершилась штатным сообщением. Таким образом, для обязательной библиотеки удобна неявная компоновка, а для библиотеки, без которой программа еще может сообщить об ошибке, — явная.")

add_heading("Контрольные вопросы.")
questions = [
    ("Области применения DLL.",
     "Динамические библиотеки составляют основу Windows: через них в процесс попадают функции системы, компоненты панели управления, серверы OLE и общий код нескольких приложений. При запуске загрузчик читает секцию импорта exe-файла и проецирует перечисленные DLL в его адресное пространство, а затем повторяет это для зависимостей самих библиотек. В этой работе DLL выносит классификацию строки из двух разных приложений в один файл SPO_Lr6_Dll.dll."),
    ("Структура DLL.",
     "Файл DLL — образ PE. В нем есть точка входа DllMain, таблица экспорта и при необходимости таблица импорта других библиотек. DllMain в этой работе на DLL_PROCESS_ATTACH вызывает DisableThreadLibraryCalls и возвращает TRUE. Таблица экспорта содержит одно имя — ClassifyString. При неявной компоновке загрузчик связывает это имя с ячейкой секции импорта приложения."),
    ("Создание DLL средствами среды MS Visual Studio.",
     "В решении Lab6 проект SPO_Lr6_Dll имеет тип Dynamic Library, набор символов Unicode и платформу x64. В препроцессор добавлен макрос SPO_LR6_DLL_EXPORTS, поэтому в заголовке Classify.h объявление получает __declspec(dllexport). Сборка дает SPO_Lr6_Dll.dll и импортную библиотеку SPO_Lr6_Dll.lib. Оба файла попадают в общий каталог вывода решения, туда же собираются exe-файлы приложений."),
    ("Для чего используется заголовочный файл DLL?",
     "Заголовок Classify.h сообщает компилятору приложения сигнатуру функции и способ ее подключения. При сборке библиотеки макрос SPO_LR6_DLL_EXPORTS превращает объявление в dllexport, при сборке приложения — в dllimport. Для явной загрузки заголовок не обязателен: достаточно имени в GetProcAddress и совпадающего типа указателя. Заголовок ClassText.h к экспорту не относится, он только переводит номер класса в подпись."),
    ("Достоинства и недостатки явного способа загрузки DLL.",
     "Достоинства: приложение само выбирает момент загрузки, может указать имя файла и обработать ошибку. В запуске без SPO_Lr6_Dll.dll процесс открылся и напечатал код 126, не завершившись внутри загрузчика. Недостатки: нужно вручную получать адрес, проверять его и освобождать модуль. Компилятор не проверяет, что строка \"ClassifyString\" соответствует реальной функции, ошибка в имени обнаруживается только при выполнении."),
    ("Достоинства и недостатки неявного способа загрузки DLL.",
     "Достоинство — вызов выглядит как вызов обычной функции, а соответствие сигнатуры проверяется при компиляции. Адрес проставляет загрузчик. Недостаток виден по запуску без файла DLL: приложение SPO_Lr6_Implicit не вывело текст и завершилось с кодом " + str(data["implicit_missing_code"]) + ". Пользователь не получает сообщения самой программы, потому что управление в main не передается. Кроме того, все такие библиотеки загружаются при старте, даже если ветка кода их не вызовет."),
    ("Программная реализация явного способа загрузки DLL.",
     "В SPO_Lr6_Explicit.cpp последовательность такая: LoadLibraryW(\"SPO_Lr6_Dll.dll\"), проверка дескриптора, GetProcAddress(module, \"ClassifyString\"), вызов по полученному указателю, FreeLibrary. При успешном запуске каждое из этих действий подтверждено отдельной строкой. Базовый адрес модуля был " + explicit["base"] + ". После классификации FreeLibrary выполнилась успешно."),
    ("Программная реализация неявного способа загрузки DLL.",
     "Приложение включает Classify.h и вызывает ClassifyString напрямую. Компоновщик получает SPO_Lr6_Dll.lib через зависимость проекта и дополнительную зависимость компоновщика. В секции импорта exe появляется DLL SPO_Lr6_Dll.dll и имя ClassifyString. В main достаточно GetModuleHandleW, чтобы убедиться, что модуль уже спроецирован. В выполненном запуске файл назывался SPO_Lr6_Dll.dll, базовый адрес — " + implicit["base"] + "."),
    ("Функции Win32, используемые при явной загрузке DLL.",
     "LoadLibrary (в программе — LoadLibraryW) проецирует DLL и возвращает HMODULE. GetProcAddress по этому дескриптору и имени функции возвращает ее адрес. FreeLibrary уменьшает счетчик загрузок и при нулевом значении выгружает модуль. GetModuleHandle и GetModuleFileName использованы в неявном приложении, чтобы показать уже загруженный модуль, не увеличивая счетчик. Код ошибки читает GetLastError: при отсутствии файла он был равен 126."),
]
for index, (question, answer) in enumerate(questions, 1):
    paragraph = add_para(f"{index}. {question}", bold=True, first=False, after=2, keep=True)
    paragraph.paragraph_format.left_indent = Cm(0.63)
    paragraph.paragraph_format.first_line_indent = Cm(-0.63)
    add_para(answer)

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
apply_ready_title(OUT, "6", "Динамически загружаемые библиотеки")
print(OUT)
