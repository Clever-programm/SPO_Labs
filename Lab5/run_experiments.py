import json
import os
import platform
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BIN = ROOT / "build"
OUT = ROOT / "measurements"
OUT.mkdir(exist_ok=True)

SNAPSHOT_LABELS = {
    "avail": "Доступная виртуальная память, байт: ",
    "working_set": "Рабочий набор, байт: ",
    "private": "Частная память, байт: ",
    "commit": "Выделенная память (commit), байт: ",
    "reserved_count": "Количество зарезервированных регионов: ",
    "reserved_bytes": "Общий объем зарезервированных регионов, байт: ",
}


def run(exe, args, timeout):
    command = [str(exe), *args]
    env = os.environ.copy()
    if platform.system() != "Windows":
        command = ["wine", *command]
        env["WINEDEBUG"] = "-all"
        env.setdefault("WINEPREFIX", str(Path.home() / ".wine-lab5"))
        env["WINEDLLOVERRIDES"] = "mscoree,mshtml="
    proc = subprocess.run(command, capture_output=True, env=env, timeout=timeout)
    text = proc.stdout.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
    if proc.returncode != 0:
        raise RuntimeError(
            f"{exe.name} {' '.join(args)} завершился с кодом {proc.returncode}\n"
            f"{text}\n{proc.stderr.decode('utf-8', errors='replace')}"
        )
    return text


def field(text, label):
    match = re.search(rf"^{re.escape(label)}[ \t]*(\d+)\s*$", text, re.M)
    if not match:
        raise RuntimeError(f"Нет поля «{label}»")
    return int(match.group(1))


def hex_field(text, label):
    match = re.search(rf"^{re.escape(label)}[ \t]*([0-9A-F]+)\s*$", text, re.M)
    if not match:
        raise RuntimeError(f"Нет поля «{label}»")
    return match.group(1)


def parse_info(text):
    regions = [
        {"address": address, "size": int(size), "protect": protect}
        for address, size, protect in re.findall(
            r"^Регион: адрес=([0-9A-F]+); размер=(\d+); защита=(\S+)\s*$", text, re.M
        )
    ]
    info = {
        "granularity": field(text, "Гранулярность выделения, байт:"),
        "page_size": field(text, "Размер страницы, байт:"),
        "min_address": hex_field(text, "Минимальный адрес ВАП:"),
        "max_address": hex_field(text, "Максимальный адрес ВАП:"),
        "address_span": field(text, "Размер диапазона адресов ВАП, байт:"),
        "total_phys": field(text, "Общий объем физической памяти, байт:"),
        "reserved_count": field(text, "Количество зарезервированных регионов:"),
        "reserved_bytes": field(text, "Общий объем зарезервированных регионов, байт:"),
        "regions": regions,
        "output": text,
    }
    for state in ("MEM_FREE", "MEM_RESERVE", "MEM_COMMIT"):
        match = re.search(
            rf"^Состояние {state}: количество=(\d+); объем=(\d+)\s*$", text, re.M
        )
        if not match:
            raise RuntimeError(f"Нет состояния {state}")
        info[state] = {"count": int(match.group(1)), "bytes": int(match.group(2))}
    if sum(item["size"] for item in regions) != info["reserved_bytes"]:
        raise RuntimeError("Сумма показанных регионов не равна общему объему")
    if info["MEM_RESERVE"]["count"] != info["reserved_count"]:
        raise RuntimeError("Число MEM_RESERVE не совпадает со сводкой")
    return info


def parse_snapshot_block(block):
    snapshot = {}
    for key, label in SNAPSHOT_LABELS.items():
        snapshot[key] = field(block, label)
    return snapshot


def parse_alloc(text, requested, delay_ms):
    if field(text, "Запрошенный размер, байт:") != requested:
        raise RuntimeError("Программа вывела другой размер")
    if field(text, "Задержка, мс:") != delay_ms:
        raise RuntimeError("Программа вывела другую задержку")

    parts = re.split(r"^--- (.+) ---\s*$", text, flags=re.M)
    # parts: preamble, title, body, title, body, ...
    if len(parts) < 11:
        raise RuntimeError(f"Ожидались 5 снимков, получено {len(parts) // 2}")
    snapshots = {}
    for index in range(1, len(parts), 2):
        snapshots[parts[index]] = parse_snapshot_block(parts[index + 1])

    expected = [
        "До резервирования",
        "После резервирования",
        "После передачи физической памяти",
        "После обращения к страницам",
        "После освобождения",
    ]
    if list(snapshots) != expected:
        raise RuntimeError(f"Неожиданные этапы: {list(snapshots)}")

    fragments = re.findall(
        r"^Фрагмент: адрес=([0-9A-F]+); размер=(\d+); состояние=(\S+); защита=(\S+); тип=(\S+)\s*$",
        text,
        re.M,
    )
    if len(fragments) < 2:
        raise RuntimeError("Нет описания фрагментов региона")

    result = {
        "requested": requested,
        "rounded": field(text, "Размер, округленный вверх до границы страницы, байт:"),
        "delay_ms": delay_ms,
        "base": hex_field(text, "Базовый адрес:"),
        "aligned": "Адрес кратен гранулярности 65536 байт: да" in text,
        "snapshots": snapshots,
        "reserved_fragment": {
            "address": fragments[0][0],
            "size": int(fragments[0][1]),
            "state": fragments[0][2],
            "protect": fragments[0][3],
            "type": fragments[0][4],
        },
        "committed_fragment": {
            "address": fragments[1][0],
            "size": int(fragments[1][1]),
            "state": fragments[1][2],
            "protect": fragments[1][3],
            "type": fragments[1][4],
        },
        "output": text,
    }
    before = snapshots["До резервирования"]
    reserved = snapshots["После резервирования"]
    committed = snapshots["После передачи физической памяти"]
    touched = snapshots["После обращения к страницам"]
    released = snapshots["После освобождения"]
    size = result["rounded"]
    if result["reserved_fragment"]["state"] != "MEM_RESERVE":
        raise RuntimeError("После резервирования состояние не MEM_RESERVE")
    if result["committed_fragment"]["state"] != "MEM_COMMIT":
        raise RuntimeError("После передачи состояние не MEM_COMMIT")
    if result["reserved_fragment"]["size"] != size or result["committed_fragment"]["size"] != size:
        raise RuntimeError("Размер фрагмента не совпал с округлением до страницы")
    if reserved["reserved_bytes"] - before["reserved_bytes"] != size:
        raise RuntimeError("Объем MEM_RESERVE не вырос на размер региона")
    if reserved["reserved_count"] != before["reserved_count"] + 1:
        raise RuntimeError("Число зарезервированных регионов не увеличилось на 1")
    if committed["reserved_bytes"] != before["reserved_bytes"]:
        raise RuntimeError("После MEM_COMMIT регион остался в сумме MEM_RESERVE")
    if committed["reserved_count"] != before["reserved_count"]:
        raise RuntimeError("После MEM_COMMIT число резервов не вернулось")
    if touched["working_set"] - committed["working_set"] != size:
        raise RuntimeError("Рабочий набор не вырос на размер региона")
    if touched["commit"] - committed["commit"] != size:
        raise RuntimeError("Commit не вырос на размер региона")
    if released["working_set"] != committed["working_set"]:
        raise RuntimeError("После освобождения рабочий набор не вернулся")
    if released["commit"] != committed["commit"]:
        raise RuntimeError("После освобождения commit не вернулся")
    if not result["aligned"]:
        raise RuntimeError("Базовый адрес не кратен гранулярности")
    if delay_ms == 10000 and "До передачи физической памяти осталось 1 с" not in text:
        raise RuntimeError("Нет десятисекундного ожидания")
    return result


def main():
    info_text = run(BIN / "SPO_Lr5_Info.exe", [], timeout=30)
    (OUT / "info.txt").write_text(info_text, encoding="utf-8")
    info = parse_info(info_text)
    print(
        "info",
        info["granularity"],
        info["total_phys"],
        info["reserved_count"],
        info["reserved_bytes"],
        flush=True,
    )

    runs = []
    for requested in (1000, 16 * 1024 * 1024):
        text = run(BIN / "SPO_Lr5_Alloc.exe", [str(requested), "10000"], timeout=30)
        name = f"alloc_{requested}.txt"
        (OUT / name).write_text(text, encoding="utf-8")
        parsed = parse_alloc(text, requested, 10000)
        parsed["file"] = name
        runs.append(parsed)
        reserved = parsed["snapshots"]["После резервирования"]
        before = parsed["snapshots"]["До резервирования"]
        print(
            "alloc",
            requested,
            "delta",
            reserved["reserved_bytes"] - before["reserved_bytes"],
            parsed["base"],
            flush=True,
        )

    payload = {"info": info, "runs": runs}
    (OUT / "results.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
