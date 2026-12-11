import json
import os
import platform
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BIN = ROOT / "build"
OUT = ROOT / "measurements"
OUT.mkdir(exist_ok=True)
SAMPLES = OUT / "samples.txt"

EXPECTED = [
    ("count", 1, "идентификатор"),
    ("_Value1", 1, "идентификатор"),
    ("переменная", 1, "идентификатор"),
    ("Ёлка", 1, "идентификатор"),
    ("42", 2, "целое число"),
    ("-17", 2, "целое число"),
    ("+007", 2, "целое число"),
    ("12abc", 3, "произвольная строка"),
    ("3.14", 3, "произвольная строка"),
    ("", 3, "произвольная строка"),
    ("hello world", 3, "произвольная строка"),
    ("№10", 3, "произвольная строка"),
    ("+", 3, "произвольная строка"),
]

CXX = "x86_64-w64-mingw32-g++"
CXXFLAGS = ["-std=c++17", "-O2", "-I", str(ROOT / "include"), "-D__USE_MINGW_ANSI_STDIO=1"]


def build():
    BIN.mkdir(exist_ok=True)
    dll = BIN / "SPO_Lr6_Dll.dll"
    subprocess.run(
        [
            CXX, *CXXFLAGS, "-shared", "-static-libgcc", "-static-libstdc++",
            "-DSPO_LR6_DLL_EXPORTS",
            str(ROOT / "SPO_Lr6_Dll" / "SPO_Lr6_Dll.cpp"),
            "-Wl,--out-implib," + str(BIN / "libSPO_Lr6_Dll.a"),
            "-o", str(dll),
        ],
        check=True,
    )
    subprocess.run(
        [
            CXX, *CXXFLAGS, "-static", "-static-libgcc", "-static-libstdc++",
            str(ROOT / "SPO_Lr6_Implicit" / "SPO_Lr6_Implicit.cpp"),
            "-L", str(BIN), "-lSPO_Lr6_Dll",
            "-o", str(BIN / "SPO_Lr6_Implicit.exe"),
        ],
        check=True,
    )
    subprocess.run(
        [
            CXX, *CXXFLAGS, "-static", "-static-libgcc", "-static-libstdc++",
            str(ROOT / "SPO_Lr6_Explicit" / "SPO_Lr6_Explicit.cpp"),
            "-o", str(BIN / "SPO_Lr6_Explicit.exe"),
        ],
        check=True,
    )


def run(exe, args, timeout=20):
    command = [str(exe), *args]
    env = os.environ.copy()
    if platform.system() != "Windows":
        command = ["wine", *command]
        env["WINEDEBUG"] = "-all"
        env.setdefault("WINEPREFIX", str(Path.home() / ".wine-lab5"))
        env["WINEDLLOVERRIDES"] = "mscoree,mshtml="
    proc = subprocess.run(command, capture_output=True, env=env, timeout=timeout, cwd=BIN)
    stdout = proc.stdout.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
    stderr = proc.stderr.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
    return proc.returncode, stdout, stderr


def shown(text):
    return "(пустая строка)" if text == "" else text


def parse_rows(output):
    rows = re.findall(r"^«(.*)» — класс (\d+), (.+)$", output, re.M)
    return [(text, int(code), title) for text, code, title in rows]


def field(output, label):
    match = re.search(rf"^{re.escape(label)}[ \t]*(.+)$", output, re.M)
    if not match:
        raise RuntimeError(f"Нет поля «{label}»\n{output}")
    return match.group(1).strip()


def check_success(name, output, code):
    if code != 0:
        raise RuntimeError(f"{name} завершилось с кодом {code}\n{output}")
    rows = parse_rows(output)
    expected = [(shown(text), number, title) for text, number, title in EXPECTED]
    if rows != expected:
        raise RuntimeError(f"{name}: строки не совпали\nожидалось {expected}\nполучено {rows}")
    if field(output, "Файл DLL:") != "SPO_Lr6_Dll.dll":
        raise RuntimeError(f"{name}: неожиданное имя DLL")
    base = field(output, "Базовый адрес:")
    if not re.fullmatch(r"[0-9A-F]{16}", base) or int(base, 16) == 0:
        raise RuntimeError(f"{name}: пустой базовый адрес {base}")
    count = int(field(output, "Проверено строк:"))
    if count != len(EXPECTED):
        raise RuntimeError(f"{name}: проверено {count} строк")
    return {
        "base": base,
        "rows": [{"text": text, "class": number, "title": title} for text, number, title in rows],
        "output": output,
    }


def main():
    build()
    SAMPLES.write_text("\n".join(text for text, _, _ in EXPECTED) + "\n", encoding="utf-8")
    shutil.copyfile(SAMPLES, BIN / "samples.txt")
    argument = "@samples.txt"

    implicit_code, implicit_out, implicit_err = run(BIN / "SPO_Lr6_Implicit.exe", [argument])
    explicit_code, explicit_out, explicit_err = run(BIN / "SPO_Lr6_Explicit.exe", [argument])
    implicit = check_success("SPO_Lr6_Implicit", implicit_out, implicit_code)
    explicit = check_success("SPO_Lr6_Explicit", explicit_out, explicit_code)
    if "неявная компоновка" not in implicit_out or "LoadLibrary выполнилась" in implicit_out:
        raise RuntimeError("Неявное приложение вызвало LoadLibrary или не подписало режим")
    if "явная компоновка" not in explicit_out or "GetProcAddress(\"ClassifyString\") выполнилась успешно." not in explicit_out:
        raise RuntimeError("Явное приложение не подтвердило GetProcAddress")
    if "FreeLibrary выполнилась успешно." not in explicit_out:
        raise RuntimeError("FreeLibrary не подтверждена")

    hidden = BIN / "SPO_Lr6_Dll.dll"
    parked = BIN / "SPO_Lr6_Dll.dll.parked"
    shutil.move(hidden, parked)
    try:
        missing_code, missing_out, missing_err = run(BIN / "SPO_Lr6_Explicit.exe", [argument])
        implicit_missing_code, implicit_missing_out, implicit_missing_err = run(
            BIN / "SPO_Lr6_Implicit.exe", [argument]
        )
    finally:
        shutil.move(parked, hidden)

    if missing_code == 0 or "код ошибки" not in missing_out:
        raise RuntimeError(f"Явная загрузка без DLL не сообщила об ошибке\n{missing_out}\n{missing_err}")
    error_code = int(re.search(r"код ошибки (\d+)", missing_out).group(1))
    if error_code != 126:
        raise RuntimeError(f"Ожидался код 126, получен {error_code}")
    if implicit_missing_code == 0:
        raise RuntimeError("Неявное приложение запустилось без DLL")

    (OUT / "implicit.txt").write_text(implicit_out, encoding="utf-8")
    (OUT / "explicit.txt").write_text(explicit_out, encoding="utf-8")
    (OUT / "explicit_missing.txt").write_text(missing_out, encoding="utf-8")
    (OUT / "implicit_missing.txt").write_text(
        implicit_missing_out + implicit_missing_err,
        encoding="utf-8",
    )
    payload = {
        "expected": [{"text": text, "class": number, "title": title} for text, number, title in EXPECTED],
        "implicit": {key: implicit[key] for key in ("base", "rows")},
        "explicit": {key: explicit[key] for key in ("base", "rows")},
        "missing_error": error_code,
        "implicit_missing_code": implicit_missing_code,
        "implicit_stderr": implicit_err,
        "explicit_stderr": explicit_err,
    }
    (OUT / "results.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "missing_error": payload["missing_error"],
        "implicit_missing_code": payload["implicit_missing_code"],
        "implicit_base": implicit["base"],
        "explicit_base": explicit["base"],
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
