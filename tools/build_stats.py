#!/usr/bin/env python3
"""Генерирует stats.js для окон статистики серий ДКР.

Проведённые классические турниры ДКР берутся из ФШР
(ratings.ruchess.ru/tournaments/<id>). Для 2027 года ФШР-турниров ещё нет,
поэтому используется предварительный стартовый список Chess-Results
(tnr*.aspx?lan=11&art=0&zeilen=99999); он меняется по мере регистрации,
поэтому статистику 2027 года нужно периодически пересобирать.
Скрипт использует только стандартную библиотеку Python 3 и кэширует
скачанные страницы во временной папке.

Запуск:
    python tools/build_stats.py
    python tools/build_stats.py --cache .stats-cache
"""
import argparse
import datetime
import html
import json
import math
import os
import re
import tempfile
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Проведённые классические турниры ДКР по сезонам: ID турнира ФШР → возрастная
# категория. Категории: u9 / u11 / u13 / u15 — «до 9 / 11 / 13 / 15 лет»
# (мальчики и девочки вместе).
FSHR_MAP = {
    "snowQueen": {
        2023: {
            131232: "u9", 131233: "u11", 131234: "u13", 131235: "u15",
            131236: "u9", 131237: "u11", 131238: "u13",
        },
        2024: {
            162310: "u15", 162311: "u13", 162312: "u11", 162313: "u9",
            162314: "u15", 162315: "u13", 162316: "u11", 162317: "u9",
        },
        2025: {
            194975: "u13", 194976: "u13", 194977: "u9", 194978: "u11",
            194979: "u15", 194980: "u9", 194981: "u11", 194982: "u15",
        },
        2026: {
            230297: "u15", 230298: "u11", 230299: "u13", 230300: "u15",
            230301: "u11", 230302: "u13", 230303: "u9",
        },
    },
    "snegurochkaCup": {
        2024: {
            163254: "u9", 163256: "u11", 163257: "u13", 163261: "u15",
            163264: "u15", 163266: "u13", 163267: "u9", 163269: "u11",
        },
        2025: {
            195976: "u9", 195977: "u11", 195978: "u13", 195979: "u15",
            195980: "u9", 195981: "u11", 195982: "u13", 195983: "u15",
        },
        2026: {
            230864: "u15", 230865: "u9", 230867: "u15", 230873: "u9",
            230874: "u11", 230875: "u13", 230888: "u11", 230889: "u13",
        },
    },
    "titanCup": {
        2024: {
            167612: "u9", 167613: "u11", 167614: "u13", 167615: "u15",
            167616: "u9", 167617: "u11", 167618: "u13", 167619: "u15",
        },
        2025: {
            200793: "u9", 200794: "u11", 200796: "u13", 200797: "u13",
            200798: "u15", 200799: "u15", 200800: "u9", 201075: "u11",
        },
        2026: {
            236090: "u9", 236091: "u9", 236092: "u11", 236093: "u11",
            236095: "u13", 236096: "u13", 236098: "u15", 236099: "u15",
        },
    },
    "kamchatkaCup": {
        2017: {14949: "u11", 14950: "u11", 14951: "u9", 14952: "u9"},
        2018: {
            31254: "u15", 31255: "u15", 31256: "u13", 31259: "u13",
            31266: "u11", 31268: "u11", 31713: "u9", 31714: "u9",
        },
        2019: {
            53388: "u9", 53450: "u9", 53452: "u11", 53453: "u11",
            53454: "u13", 53455: "u13", 53456: "u15",
        },
        2023: {
            138375: "u15", 138377: "u13", 138378: "u11", 138437: "u9",
            138438: "u11", 138439: "u13", 138440: "u15", 138441: "u9",
        },
        2026: {
            237797: "u9", 237798: "u9", 237970: "u15", 237978: "u15",
            237986: "u13", 237989: "u13", 238000: "u11",
        },
    },
    "mininCup": {
        2017: {13824: "u9", 13825: "u9", 13829: "u11", 13868: "u13"},
        2018: {
            31966: "u9", 31967: "u9", 31999: "u11", 32015: "u11",
            32017: "u13", 32018: "u13", 32028: "u15",
        },
        2019: {
            54181: "u11", 54182: "u13", 54183: "u15", 54184: "u9",
            54185: "u11", 54186: "u13", 54187: "u15", 54189: "u9",
        },
        2021: {
            88064: "u9", 88065: "u11", 88066: "u13", 88067: "u15",
            88069: "u9", 88070: "u11", 88071: "u13", 88072: "u15",
        },
        2022: {
            109522: "u9", 109523: "u11", 109524: "u13", 109525: "u15",
            109526: "u9", 109527: "u11", 109528: "u13",
        },
        2023: {
            138870: "u9", 138872: "u11", 138873: "u13", 138874: "u15",
            138875: "u9", 138876: "u11", 138877: "u13", 138878: "u15",
        },
        2024: {
            170071: "u11", 170072: "u13", 170073: "u15", 170074: "u9",
            170075: "u11", 170076: "u13", 170077: "u15", 172141: "u9",
        },
        2025: {
            203476: "u9", 203477: "u9", 203481: "u11", 203482: "u11",
            203483: "u13", 203484: "u13", 203485: "u15", 203486: "u15",
        },
        2026: {
            238959: "u9", 238960: "u11", 238961: "u13", 238962: "u15",
            238963: "u9", 238964: "u11", 238965: "u13", 238966: "u15",
        },
    },
    "yandemirovCup": {
        2019: {
            54692: "u9", 54693: "u11", 54694: "u13", 54695: "u15",
            54696: "u15", 54697: "u13", 54698: "u11", 54699: "u9",
        },
        2021: {
            88288: "u9", 88289: "u11", 88291: "u13", 88292: "u15",
            88297: "u9", 88300: "u11", 88301: "u13", 88302: "u15",
        },
        2022: {
            109592: "u9", 109578: "u11", 109581: "u13", 109147: "u15",
            109583: "u9", 109584: "u11", 109587: "u13", 109148: "u15",
        },
        2023: {
            137883: "u9", 137919: "u11", 137881: "u13", 137922: "u15",
            137925: "u9", 137936: "u11", 137943: "u13", 137945: "u15",
        },
        2024: {
            169985: "u9", 169986: "u11", 169987: "u13", 169988: "u15",
            169991: "u9", 169989: "u11", 169990: "u13", 169992: "u15",
        },
        2025: {
            204110: "u9", 204111: "u11", 204112: "u13", 204113: "u15",
            204114: "u9", 204115: "u11", 204116: "u13", 204117: "u15",
        },
        2026: {
            239762: "u9", 239763: "u11", 239765: "u13", 239766: "u15",
            239767: "u9", 239768: "u11", 239769: "u13", 239770: "u15",
        },
    },
    "peterGreatCup": {
        2016: {
            3333: "u9", 3334: "u11", 3335: "u13", 3336: "u15",
            3338: "u9", 3339: "u11", 3340: "u13", 3341: "u15",
        },
        2017: {
            13347: "u9", 13291: "u11", 13292: "u13", 13293: "u15",
            13348: "u9", 13349: "u11", 13294: "u13", 13295: "u15",
        },
        2018: {
            31637: "u9", 31638: "u11", 31639: "u13", 31640: "u15",
            31641: "u9", 31643: "u11", 31645: "u13", 31646: "u15",
        },
        2019: {
            52741: "u9", 52746: "u9", 52747: "u11", 53519: "u11",
            53520: "u13", 53521: "u15", 53523: "u15",
        },
        2020: {
            78397: "u9", 78398: "u9", 78966: "u11", 78968: "u15",
            78969: "u11", 78970: "u13", 78971: "u15", 78972: "u13",
        },
        2023: {
            146156: "u9", 146157: "u9", 146158: "u11", 146207: "u11",
            146209: "u13", 146231: "u13", 146232: "u15",
        },
        2024: {
            175119: "u9", 175120: "u9", 175121: "u11", 175123: "u11",
            175127: "u13", 175545: "u15", 175548: "u13", 175541: "u15",
        },
        2025: {
            211388: "u9", 211393: "u13", 211395: "u11", 211423: "u11",
            211424: "u9", 211556: "u13", 211559: "u15",
        },
        2026: {
            239121: "u9", 239122: "u11", 239123: "u9", 239124: "u11",
            240047: "u13", 240048: "u13", 240049: "u15", 240050: "u15",
        },
    },
    "gradKrestaCup": {
        2026: {241828: "u9", 241829: "u11", 241830: "u13", 241831: "u15"},
    },
    "altaiCup": {
        2017: {
            18829: "u11", 18640: "u13", 18641: "u11", 18642: "u9",
            18643: "u9", 18644: "u15", 18645: "u13",
        },
        2020: {
            80692: "u11", 80693: "u13", 80689: "u9",
            80690: "u11", 80691: "u9", 80694: "u15",
        },
        2021: {
            90755: "u9", 90746: "u9", 90752: "u11", 90754: "u15",
            90747: "u11", 90748: "u13", 90749: "u15", 90753: "u13",
        },
        2022: {
            114113: "u9", 114124: "u11", 114114: "u11", 114122: "u15",
            114125: "u13", 114121: "u13", 114123: "u9", 114126: "u15",
        },
        2023: {
            142145: "u9", 142142: "u11", 142147: "u13", 142141: "u9",
            142143: "u13", 142144: "u15", 142146: "u11", 142148: "u15",
        },
        2024: {
            173560: "u11", 173557: "u13", 173561: "u13", 173559: "u9",
            173556: "u11", 173555: "u9", 173558: "u15", 173562: "u15",
        },
        2025: {
            207233: "u11", 207230: "u13", 207235: "u15", 207234: "u13",
            207229: "u11", 207231: "u15", 207228: "u9", 207232: "u9",
        },
        2026: {
            242379: "u13", 242534: "u15", 242533: "u15", 242374: "u11",
            242375: "u11", 242378: "u13", 242370: "u9", 242369: "u9",
        },
    },
    "deltaVolgaCup": {
        2025: {
            208305: "u9", 208310: "u11", 208307: "u13", 208306: "u15",
            208308: "u11", 208862: "u13", 208309: "u15",
        },
        2026: {
            243330: "u9", 243331: "u11", 243332: "u13", 243333: "u15",
            244573: "u11", 243258: "u13", 243259: "u15",
        },
    },
}

# 2027 год ещё не заведён в базе ФШР — предварительные заявленные списки
# Chess-Results (TNR). Регистрация продолжается, поэтому 2027 год нужно
# регулярно пересобирать этим же скриптом.
MAP = {
    "snowQueen": {
        2027: [1555025, 1566324, 1566571, 1566561, 1566176, 1566180, 1566998, 1566178],
    },
    "snegurochkaCup": {
        2027: [1575323, 1575325, 1575326, 1575331, 1575332, 1575334, 1575337, 1575346],
    },
}

# TNR-группы 2027 года на Chess-Results → возрастная категория.
BAND_OVERRIDES = {
    "1555025": "u15", "1566324": "u13", "1566571": "u13", "1566561": "u15",
    "1566176": "u11", "1566180": "u9", "1566998": "u9", "1566178": "u11",
    "1575323": "u9", "1575325": "u11", "1575326": "u13", "1575331": "u15",
    "1575332": "u9", "1575334": "u11", "1575337": "u13", "1575346": "u15",
}

# Для сводного стартового списка 2027 года (Кубок Снегурочки) категория в столбце «Гр».
GROUP_TO_BAND = {
    "М9": "u9", "Д9": "u9", "М11": "u11", "Д11": "u11",
    "М13": "u13", "Д13": "u13", "Ю15": "u15", "Д15": "u15",
}
PRELIMINARY_YEARS = {2027}
BANDS = [
    ("none", "Без рейтинга"),
    ("lt1000", "До 1000"),
    ("b1000", "1000–1199"),
    ("b1200", "1200–1399"),
    ("b1400", "1400–1599"),
    ("b1600", "1600+"),
]
CATS = [("all", "Все группы"), ("u9", "До 9 лет"), ("u11", "До 11 лет"),
        ("u13", "До 13 лет"), ("u15", "До 15 лет")]
GENDERS = [("all", "Все"), ("m", "Мальчики"), ("f", "Девочки")]
SERIES_META = {
    "snowQueen": {"title": "Снежная королева", "place": "Хабаровск"},
    "snegurochkaCup": {"title": "Кубок Снегурочки", "place": "Кострома"},
    "titanCup": {"title": "Кубок Титанов", "place": "Верхняя Салда"},
    "kamchatkaCup": {"title": "Кубок Камчатки", "place": "Петропавловск-Камчатский"},
    "mininCup": {"title": "Кубок Минина и Пожарского", "place": "Нижний Новгород"},
    "yandemirovCup": {"title": "Мемориал В. П. Яндемирова", "place": "Казань"},
    "peterGreatCup": {"title": "Имени Петра Великого", "place": "Воронеж"},
    "gradKrestaCup": {"title": "Град креста", "place": "Ставрополь"},
    "altaiCup": {"title": "Кубок Алтая", "place": "Барнаул"},
    "deltaVolgaCup": {"title": "Кубок дельты Волги", "place": "Астрахань"},
}

# У финалов сезон может отличаться от календарного года проведения.
# В совместных секциях указываем верхнюю возрастную границу турнира.
with open(os.path.join(ROOT, "tools", "fshr_series.json"), encoding="utf-8") as fh:
    HISTORIES = json.load(fh)

SECTION_LABELS = {}
known_ids = {tid for seasons in FSHR_MAP.values() for ids in seasons.values() for tid in ids}
for key, history in HISTORIES.items():
    if key in SERIES_META:
        raise ValueError(f"Повтор серии {key}")
    SERIES_META[key] = history
    FSHR_MAP[key] = {}
    for season, sections in history["seasons"].items():
        ids = FSHR_MAP[key][int(season)] = {}
        for external_id, label in sections.items():
            tid = int(external_id)
            if tid in known_ids or not re.fullmatch(r"(?:(?:М|МД)(?:9|11|13)|(?:Ю|ЮД)15|Д(?:9|11|13|15|11–15))", label):
                raise ValueError(f"Проверьте секцию ФШР {tid} ({label})")
            known_ids.add(tid)
            SECTION_LABELS[tid] = label
            ids[tid] = "u" + re.search(r"\d+$", label).group()


# У этих старых секций совпадают названия в ФШР. Используем обозначения
# только в подписях к ссылкам, сохраняя исходный расчёт по полу.
LINK_SECTIONS = {
    **SECTION_LABELS,
    # Кубок Камчатки, 2017
    14951: "Д9", 14952: "М9", 14949: "М11", 14950: "Д11",
    # Кубок дельты Волги, 2025 и 2026
    208305: "МД9", 208308: "Д11", 208310: "М11", 208307: "М13",
    208862: "Д13", 208306: "Ю15", 208309: "Д15",
    243330: "МД9", 243331: "М11", 243258: "Д13", 243332: "М13",
    243259: "Д15", 243333: "Ю15",
}


def add_section_labels(tournaments):
    for tournament in tournaments:
        if tournament["source"] == "fshr" and tournament["id"] in LINK_SECTIONS:
            tournament["section"] = LINK_SECTIONS[tournament["id"]]


def section_gender(tid, title):
    label = SECTION_LABELS.get(tid)
    if not label:
        return title_gender(title)
    if label.startswith(("МД", "ЮД")):
        return "mixed"
    return "f" if label.startswith("Д") else "m"


def fetch_page(tnr, cache_dir):
    path = os.path.join(cache_dir, f"{tnr}.html")
    if os.path.exists(path) and os.path.getsize(path) > 1000:
        return open(path, encoding="utf-8").read()
    url = f"https://chess-results.com/tnr{tnr}.aspx?lan=11&art=0&zeilen=99999"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    with urllib.request.urlopen(req, timeout=40) as resp:
        text = resp.read().decode("utf-8", "replace")
    os.makedirs(cache_dir, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    time.sleep(0.15)
    return text


def parse_page(raw):
    h = html.unescape(raw)
    h2s = [" ".join(re.sub("<[^>]+>", " ", m.group(1)).split())
           for m in re.finditer(r"<h2[^>]*>(.*?)</h2>", h, re.S | re.I)]
    event_title = next((t for t in h2s if t), "")
    best = None
    for m in re.finditer(r'<table[^>]*class="CRs1[^"]*"[^>]*>(.*?)</table>', h, re.S | re.I):
        body = m.group(1)
        if re.search(r'<tr[^>]*class="CRg[12](?:\s+[^"]*)?"', body, re.I):
            best = body
            break
    headers, rows = [], []
    if best:
        hm = re.search(r'<tr[^>]*class="CRg1b"[^>]*>(.*?)</tr>', best, re.S | re.I)
        if hm:
            headers = [" ".join(html.unescape(re.sub("<[^>]+>", " ", c)).split())
                       for c in re.findall(r"<th[^>]*>(.*?)</th>", hm.group(1), re.S | re.I)]
        for rm in re.finditer(r'<tr[^>]*class="CRg[12](?:\s+[^"]*)?"[^>]*>(.*?)</tr>', best, re.S | re.I):
            cells = [" ".join(html.unescape(re.sub("<[^>]+>", " ", c)).split())
                     for c in re.findall(r"<td[^>]*>(.*?)</td>", rm.group(1), re.S | re.I)]
            if cells:
                rows.append(cells)
    return event_title, headers, rows


def fetch_fshr_page(fshr_id, cache_dir):
    path = os.path.join(cache_dir, "fshr_tournaments", f"{fshr_id}.html")
    if os.path.exists(path) and os.path.getsize(path) > 1000:
        return open(path, encoding="utf-8").read()
    url = f"https://ratings.ruchess.ru/tournaments/{fshr_id}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    text = ""
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=40) as resp:
                text = resp.read().decode("utf-8", "replace")
            break
        except Exception:
            if attempt == 4:
                raise
            time.sleep(2 * (attempt + 1))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    time.sleep(0.2)
    return text


def parse_fshr_page(raw):
    """Возвращает (название, заголовки, строки) со страницы турнира ratings.ruchess.ru.

    Каждая строка — dict с полями cells (текст ячеек) и national_id (ID ФШР из
    ссылки /people/<id> в ячейке имени, если есть).
    """
    def cell_text(fragment):
        return " ".join(html.unescape(re.sub("<[^>]+>", " ", fragment)).replace("\u00a0", " ").split())

    h1 = re.search(r"<h1[^>]*>(.*?)</h1>", raw, re.S | re.I)
    title = cell_text(h1.group(1)) if h1 else ""
    table = None
    for m in re.finditer(r"<table[^>]*>(.*?)</table>", raw, re.S | re.I):
        body = m.group(1)
        if re.search(r"<td[^>]*>", body, re.I):
            table = body
            break
    headers, rows = [], []
    if table:
        trs = re.findall(r"<tr[^>]*>(.*?)</tr>", table, re.S | re.I)
        for tr in trs:
            if re.search(r"<th[^>]*>", tr, re.I):
                headers = [cell_text(c) for c in re.findall(r"<th[^>]*>(.*?)</th>", tr, re.S | re.I)]
                break
        for tr in trs:
            raw_cells = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S | re.I)
            if len(raw_cells) < 4:
                continue
            cells = [cell_text(c) for c in raw_cells]
            nid = ""
            for c in raw_cells:
                mm = re.search(r"/people/(\d+)", c)
                if mm:
                    nid = mm.group(1)
                    break
            rows.append({"cells": cells, "national_id": nid})
    return title, headers, rows


def col_index(headers, names):
    for i, h in enumerate(headers):
        if h in names:
            return i
    for i, h in enumerate(headers):
        if any(name in h for name in names if name):
            return i
    return None


def parse_rating(value):
    m = re.match(r"^(\d+)", (value or "").strip().replace("\u00a0", " "))
    if not m:
        return None
    v = int(m.group(1))
    return v if v > 0 else None


def title_gender(title):
    t = title.lower()
    if "мальчики и девочки" in t or "юноши и девушки" in t or re.search(r"(^|[^а-яa-z])ю\s*д", t):
        return "mixed"
    if "мальчики" in t or "юноши" in t or re.search(r"(^|[^а-яa-z])м\s*\d", t) or re.search(r"(^|[^а-яa-z])ю\s*\d", t):
        return "m"
    if "девочки" in t or "девушки" in t or re.search(r"(^|[^а-яa-z])д\s*\d", t):
        return "f"
    return None


def group_gender(group):
    g = (group or "").strip().upper()
    if not g:
        return None
    c = g[0]
    if c in ("М", "M", "Ю"):
        return "m"
    if c in ("Д", "D"):
        return "f"
    return None


def infer_patronymic_gender(name):
    words = re.findall(r"[А-Яа-яЁё-]+", name or "")
    if not words:
        return None
    last = words[-1].lower()
    if last.endswith(("овна", "евна", "ична", "инична")):
        return "f"
    if last.endswith(("ович", "евич", "ич")):
        return "m"
    return None


def fetch_player_national_id(tnr, fed, snr, cache_dir):
    """Возвращает Идент.Номер (ФШР ID) со страницы игрока Chess-Results."""
    if not fed or not snr:
        return ""
    sub = os.path.join(cache_dir, "players")
    os.makedirs(sub, exist_ok=True)
    path = os.path.join(sub, f"{tnr}_{snr}.txt")
    if os.path.exists(path):
        text = open(path, encoding="utf-8").read()
    else:
        url = f"https://chess-results.com/tnr{tnr}.aspx?lan=11&art=9&fed={fed}&snr={snr}"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
        try:
            with urllib.request.urlopen(req, timeout=40) as resp:
                raw = resp.read().decode("utf-8", "replace")
            text = " ".join(html.unescape(re.sub("<[^>]+>", " ", raw)).split())
            i = text.find("Инфо игрока")
            text = text[i:i + 700] if i >= 0 else text[:700]
        except Exception:
            text = ""
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        time.sleep(0.08)
    m = re.search(r"Идент\.Номер\s+(\d+)", text)
    return m.group(1) if m else ""


def fetch_fshr_sex(national_id, cache_dir):
    """Пол из публичного профиля ФШР (ratings.ruchess.ru/people/<id>)."""
    if not national_id or national_id == "0":
        return None
    sub = os.path.join(cache_dir, "fshr")
    os.makedirs(sub, exist_ok=True)
    path = os.path.join(sub, f"{national_id}.txt")
    if os.path.exists(path) and os.path.getsize(path) > 0:
        text = open(path, encoding="utf-8").read()
    else:
        req = urllib.request.Request(
            f"https://ratings.ruchess.ru/people/{national_id}",
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
        )
        text = ""
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=40) as resp:
                    raw = resp.read().decode("utf-8", "replace")
                text = " ".join(html.unescape(re.sub("<[^>]+>", " ", raw)).split())
                i = text.find("Общая информация")
                text = text[i:i + 600] if i >= 0 else text[:600]
                break
            except Exception:
                text = ""
                if attempt < 3:
                    time.sleep(1.5 * (attempt + 1))
        # Пустой ответ не кэшируем, чтобы при следующем запуске повторить запрос.
        if text.strip():
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
        time.sleep(0.12)
    m = re.search(r"Пол\s*:\s*([МЖ])", text)
    if not m:
        return None
    return "m" if m.group(1) == "М" else "f"


def resolve_row_gender(tnr, fed, snr, name, cache_dir):
    nid = fetch_player_national_id(tnr, fed, snr, cache_dir)
    sex = fetch_fshr_sex(nid, cache_dir)
    if sex:
        return sex
    return infer_patronymic_gender(name)


def band_of(value):
    if value is None:
        return "none"
    if value < 1000:
        return "lt1000"
    if value < 1200:
        return "b1000"
    if value < 1400:
        return "b1200"
    if value < 1600:
        return "b1400"
    return "b1600"


def percentile(sorted_vals, p):
    if not sorted_vals:
        return None
    k = (len(sorted_vals) - 1) * p / 100.0
    f, c = math.floor(k), math.ceil(k)
    return sorted_vals[f] + (sorted_vals[c] - sorted_vals[f]) * (k - f)


def stats_for(rows):
    vals = sorted(r["rating"] for r in rows if r["rating"] is not None)
    n, rated = len(rows), len(vals)
    if vals:
        rating = {
            "mean": round(sum(vals) / len(vals), 1),
            "median": round(percentile(vals, 50), 1),
            "p25": round(percentile(vals, 25), 1),
            "p75": round(percentile(vals, 75), 1),
            "min": int(vals[0]), "max": int(vals[-1]),
        }
    else:
        rating = None
    counts = {key: 0 for key, _ in BANDS}
    for r in rows:
        counts[band_of(r["rating"])] += 1
    band_counts = [counts[key] for key, _ in BANDS]
    shares = [round(c / n * 100, 1) if n else 0 for c in band_counts]
    return {
        "participants": n, "rated": rated, "unrated": n - rated,
        "rating": rating, "bandCounts": band_counts, "bands": shares,
    }


def collect(cache_dir):
    rows_by = {}
    warnings = []
    tournaments = {}
    # Проведённые турниры — ФШР.
    for series, years in FSHR_MAP.items():
        for year, fshr_ids in years.items():
            for fshr_id, band in fshr_ids.items():
                title, headers, rows = parse_fshr_page(fetch_fshr_page(fshr_id, cache_dir))
                if not rows or not title or re.search(r"[╨╤�]", title):
                    raise ValueError(f"ФШР {fshr_id} — проверьте заголовок и таблицу участников")
                tournaments.setdefault((series, year), []).append({
                    "year": year,
                    "band": band,
                    "title": title,
                    "id": fshr_id,
                    "source": "fshr",
                    "url": f"https://ratings.ruchess.ru/tournaments/{fshr_id}",
                })
                norm_headers = [re.sub(r"\s+", "", h).lower() for h in headers]
                page_gender = section_gender(fshr_id, title)
                name_i = next((i for i, h in enumerate(norm_headers) if "имя" in h), None)
                rating_i = next((i for i, h in enumerate(norm_headers) if h.startswith("rнач")), None)
                if rating_i is None:
                    rating_i = next((i for i, h in enumerate(norm_headers) if "нач" in h), None)
                if name_i is None or rating_i is None:
                    raise ValueError(f"ФШР {fshr_id} — не найдены столбцы ({headers})")
                for row in rows:
                    cells = row["cells"]
                    if len(cells) <= max(name_i, rating_i):
                        warnings.append(f"FSHR {fshr_id}: короткая строка {cells}")
                        continue
                    name = cells[name_i]
                    # Пол определяем по профилю ФШР (в т.ч. в «мальчишеских» группах
                    # могут играть девочки); при отсутствии профиля — по названию группы
                    # или отчеству.
                    sex = fetch_fshr_sex(row["national_id"], cache_dir)
                    if sex not in ("m", "f"):
                        if page_gender in ("m", "f"):
                            sex = page_gender
                        else:
                            sex = infer_patronymic_gender(name)
                    if sex not in ("m", "f"):
                        warnings.append(f"FSHR {fshr_id}: не удалось определить пол: {name}")
                    rows_by.setdefault((series, year, band), []).append({
                        "name": name,
                        "rating": parse_rating(cells[rating_i]),
                        "gender": sex if sex in ("m", "f") else None,
                    })
    # 2027 — предварительные стартовые списки Chess-Results (в ФШР турниров ещё нет).
    for series, years in MAP.items():
        for year, tnrs in years.items():
            for tnr in tnrs:
                title, headers, rows = parse_page(fetch_page(tnr, cache_dir))
                band = BAND_OVERRIDES.get(str(tnr))
                if band:
                    tournaments.setdefault((series, year), []).append({
                        "year": year,
                        "band": band,
                        "title": title,
                        "id": tnr,
                        "source": "chess-results",
                        "url": f"https://chess-results.com/tnr{tnr}.aspx?lan=11&art=0&zeilen=99999",
                    })
                page_gender = title_gender(title)
                name_i = col_index(headers, ["Имя"])
                rating_i = col_index(headers, ["Рейт.Нац."])
                if rating_i is None:
                    rating_i = col_index(headers, ["Рейт."])
                group_i = col_index(headers, ["Гр"])
                fed_i = col_index(headers, ["ФЕД."])
                if name_i is None or rating_i is None:
                    warnings.append(f"{tnr}: не найдены столбцы ({headers})")
                    continue
                for row in rows:
                    if len(row) <= max(name_i, rating_i):
                        warnings.append(f"{tnr}: короткая строка {row}")
                        continue
                    group = row[group_i] if group_i is not None and group_i < len(row) else ""
                    row_band = band
                    row_gender = None
                    if row_band is None:
                        if group == "open":
                            continue
                        row_band = GROUP_TO_BAND.get(group)
                        if row_band is None:
                            warnings.append(f"{tnr}: неизвестная группа {group!r}")
                            continue
                        row_gender = group_gender(group)
                    if row_gender is None:
                        if page_gender in ("m", "f"):
                            row_gender = page_gender
                        else:
                            fed = row[fed_i] if fed_i is not None and fed_i < len(row) else ""
                            snr = row[0].strip() if row else ""
                            row_gender = resolve_row_gender(tnr, fed, snr, row[name_i], cache_dir)
                            if row_gender not in ("m", "f"):
                                warnings.append(f"{tnr}: не удалось определить пол: {row[name_i]}")
                    rows_by.setdefault((series, year, row_band), []).append({
                        "name": row[name_i],
                        "rating": parse_rating(row[rating_i]),
                        "gender": row_gender if row_gender in ("m", "f") else None,
                    })
    return rows_by, warnings, tournaments


def build(cache_dir):
    rows_by, warnings, tournaments = collect(cache_dir)
    if warnings:
        print("Предупреждения:")
        for w in warnings[:20]:
            print("  -", w)
    return assemble(rows_by, tournaments, SERIES_META)


def assemble(rows_by, tournaments, keys):
    """Считает одинаковые показатели для страниц ФШР и выгрузки из базы."""
    data = {
        "meta": {"updated": datetime.date.today().isoformat()},
        "categories": [{"id": i, "label": label} for i, label in CATS],
        "genders": [{"id": i, "label": label} for i, label in GENDERS],
        "bands": [{"id": i, "label": label} for i, label in BANDS],
        "series": {},
    }
    for key in keys:
        years = sorted(set(FSHR_MAP.get(key, {})) | set(MAP.get(key, {})))
        facts = []
        for year in years:
            cat_rows = {"all": []}
            for cat_id, _ in CATS[1:]:
                rows = rows_by.get((key, year, cat_id), [])
                cat_rows[cat_id] = rows
                cat_rows["all"].extend(rows)
            for cat_id, _ in CATS:
                rows = cat_rows[cat_id]
                for gender_id, _ in GENDERS:
                    subset = rows if gender_id == "all" else [r for r in rows if r["gender"] == gender_id]
                    s = stats_for(subset)
                    facts.append({"year": year, "category": cat_id, "gender": gender_id, **s})
        cat_order = {cat_id: i for i, (cat_id, _) in enumerate(CATS)}
        gender_order = {gender_id: i for i, (gender_id, _) in enumerate(GENDERS)}
        facts.sort(key=lambda f: (f["year"], cat_order[f["category"]], gender_order[f["gender"]]))
        by_key = {(f["year"], f["category"], f["gender"]): f for f in facts}

        def chart(fn):
            return {
                "years": years,
                "series": {
                    gender_id: {
                        cat_id: [fn(by_key[(y, cat_id, gender_id)]) for y in years]
                        for cat_id, _ in CATS
                    }
                    for gender_id, _ in GENDERS
                },
            }

        if key == "snowQueen":
            source = "ФШР (ratings.ruchess.ru) — проведённые турниры 2023–2026; Chess-Results — планируемый 2027 год (заявленные участники)"
            notes = [
                "В статистике — классические этапы ДКР «Снежная королева» в Хабаровске за 2023–2027 годы.",
                "Проведённые турниры 2023–2026 — данные ФШР; 2027 год — предварительные заявленные участники с Chess-Results (обновляется по мере регистрации).",
                "Только классические турниры ДКР; рапид, блиц и open-турниры не включены.",
                "Возрастные группы объединены до 9, 11, 13 и 15 лет; мальчики и девочки считаются вместе в фильтре «Все».",
                "В 2023 году группа «ЮД-15» и в 2026 году группа «до 9 лет» были объединёнными; пол участников определён по профилям ФШР (ratings.ruchess.ru), при отсутствии профиля — по отчеству.",
                "2027 год — планирующийся турнир: состав участников предварительный и обновляется по мере регистрации на Chess-Results.",
                "2022 год не включён: проводился детский фестиваль с другим форматом групп.",
            ]
        elif key == "snegurochkaCup":
            source = "ФШР (ratings.ruchess.ru) — проведённые турниры 2024–2026; Chess-Results — планируемый 2027 год (заявленные участники)"
            notes = [
                "В статистике — классические этапы ДКР «Кубок Снегурочки» в Костроме за 2024–2027 годы.",
                "Проведённые турниры 2024–2026 — данные ФШР; 2027 год — предварительные заявленные участники с Chess-Results (обновляется по мере регистрации).",
                "Только классические турниры ДКР; рапид, блиц и open-турниры не включены.",
                "Возрастные группы объединены до 9, 11, 13 и 15 лет; мальчики и девочки считаются вместе в фильтре «Все».",
                "Пол участников определён по профилям ФШР (ratings.ruchess.ru), при отсутствии профиля — по названию группы или отчеству.",
                "2027 год — планирующийся турнир: состав участников предварительный и обновляется по мере регистрации на Chess-Results.",
                "За 2022–2023 годы классические турниры серии в стартовых списках не найдены, поэтому статистика начинается с 2024 года.",
            ]
        elif key == "titanCup":
            source = "ФШР (ratings.ruchess.ru) — проведённые турниры 2024–2026"
            notes = [
                "В статистике — классические этапы ДКР «Кубок Титанов» в Верхней Салде за 2024–2026 годы.",
                "Все проведённые турниры — данные ФШР (ratings.ruchess.ru).",
                "Только классические турниры ДКР; рапид, блиц и open-турниры не включены.",
                "Возрастные группы объединены до 9, 11, 13 и 15 лет; мальчики и девочки считаются вместе в фильтре «Все».",
                "Пол участников определён по профилям ФШР (ratings.ruchess.ru), при отсутствии профиля — по названию группы или отчеству.",
                "2027 год в базе ФШР ещё не опубликован и в статистику серии пока не входит.",
            ]
        elif key == "kamchatkaCup":
            source = "ФШР (ratings.ruchess.ru) — проведённые турниры 2017–2019, 2023 и 2026"
            notes = [
                "В статистике — классические этапы ДКР «Кубок Камчатки» в Петропавловске-Камчатском за 2017–2019, 2023 и 2026 годы.",
                "Все проведённые турниры — данные ФШР (ratings.ruchess.ru).",
                "Только классические турниры ДКР; рапид, блиц и open-турниры не включены.",
                "Возрастные группы объединены до 9, 11, 13 и 15 лет; мальчики и девочки считаются вместе в фильтре «Все».",
                "Пол участников определён по профилям ФШР (ratings.ruchess.ru), при отсутствии профиля — по названию группы или отчеству.",
                "В 2017 году проводились только группы до 9 и до 11 лет; в 2019 году группа до 15 лет была объединённой (юноши и девушки).",
                "За 2024–2025 годы классические турниры серии в базе ФШР не найдены; в 2026 году в базе ФШР нет отдельного турнира девочек до 11 лет.",
                "За 2027 год турниры ФШР ещё не опубликованы, поэтому серия показана по завершённым сезонам.",
            ]
        elif key == "mininCup":
            source = "ФШР (ratings.ruchess.ru) — проведённые турниры 2017–2019 и 2021–2026"
            notes = [
                "В статистике — классические этапы ДКР «Кубок Минина и Пожарского» в Нижнем Новгороде за 2017–2019 и 2021–2026 годы.",
                "Все проведённые турниры — данные ФШР (ratings.ruchess.ru).",
                "Только классические турниры ДКР; рапид, блиц, open-турниры и чемпионаты ПФО среди взрослых не включены.",
                "Возрастные группы объединены до 9, 11, 13 и 15 лет; мальчики и девочки считаются вместе в фильтре «Все».",
                "Пол участников определён по профилям ФШР (ratings.ruchess.ru), при отсутствии профиля — по названию группы или отчеству.",
                "В 2017 году группа до 7 лет учтена в категории «до 9 лет», группы до 15 лет не было; в 2018 году не было отдельной группы девушек до 15 лет; в 2022 году группа до 15 лет была объединённой (юноши и девушки).",
                "За 2020 год классические турниры серии в базе ФШР не найдены.",
                "За 2027 год турниры ФШР ещё не опубликованы, поэтому серия показана по завершённым сезонам.",
            ]
        elif key == "yandemirovCup":
            source = "ФШР (ratings.ruchess.ru) — проведённые турниры 2019 и 2021–2026"
            notes = [
                "В статистике — классические этапы ДКР «Мемориал В. П. Яндемирова» в Казани за 2019 и 2021–2026 годы.",
                "Все проведённые турниры — данные ФШР (ratings.ruchess.ru).",
                "Только классические турниры ДКР; рапид, блиц и open-турниры не включены.",
                "Возрастные группы объединены до 9, 11, 13 и 15 лет; мальчики и девочки считаются вместе в фильтре «Все».",
                "Пол участников определён по профилям ФШР (ratings.ruchess.ru), при отсутствии профиля — по названию группы или отчеству.",
                "За 2017–2018 и 2020 годы классические турниры серии в базе ФШР не найдены.",
                "За 2027 год турниры ФШР ещё не опубликованы, поэтому серия показана по завершённым сезонам.",
            ]
        elif key == "peterGreatCup":
            source = "ФШР (ratings.ruchess.ru) — проведённые турниры 2016–2020 и 2023–2026"
            notes = [
                "В статистике — классические этапы ДКР «Имени Петра Великого» в Воронеже за 2016–2020 и 2023–2026 годы.",
                "Все проведённые турниры — данные ФШР (ratings.ruchess.ru).",
                "Только классические турниры ДКР; рапид, блиц и open-турниры не включены.",
                "Возрастные группы объединены до 9, 11, 13 и 15 лет; мальчики и девочки считаются вместе в фильтре «Все».",
                "Пол участников определён по профилям ФШР (ratings.ruchess.ru), при отсутствии профиля — по названию группы или отчеству.",
                "За 2021–2022 годы классические турниры серии в базе ФШР не найдены; в 2019 году нет отдельной группы девочек до 13 лет, в 2023 и 2025 годах группа до 15 лет была объединённой (юноши и девушки).",
                "За 2027 год турниры ФШР ещё не опубликованы, поэтому серия показана по завершённым сезонам.",
            ]
        elif key == "gradKrestaCup":
            source = "ФШР (ratings.ruchess.ru) — проведённые турниры 2026"
            notes = [
                "В статистике — классические этапы ДКР «Град креста» в Ставрополе за 2026 год.",
                "Все проведённые турниры — данные ФШР (ratings.ruchess.ru).",
                "Только классические турниры ДКР; рапид, блиц и open-турниры не включены.",
                "Возрастные группы объединены до 9, 11, 13 и 15 лет; мальчики и девочки считаются вместе в фильтре «Все».",
                "В 2026 году все группы были объединёнными (мальчики и девочки / юноши и девушки), пол участников определён по профилям ФШР.",
                "За 2027 год турниры ФШР ещё не опубликованы, поэтому серия показана по завершённым сезонам.",
            ]
        elif key == "altaiCup":
            source = "ФШР (ratings.ruchess.ru) — проведённые турниры 2017, 2020–2026"
            notes = [
                "В статистике — классические этапы ДКР «Кубок Алтая» в Барнауле за 2017, 2020–2026 годы.",
                "Все проведённые турниры — данные ФШР (ratings.ruchess.ru).",
                "Только классические турниры ДКР; рапид, блиц, open-турниры и женские этапы «Красоты Алтая» не включены.",
                "Возрастные группы объединены до 9, 11, 13 и 15 лет; мальчики и девочки считаются вместе в фильтре «Все».",
                "Пол участников определён по профилям ФШР (ratings.ruchess.ru), при отсутствии профиля — по названию группы или отчеству.",
                "За 2018–2019 годы классические турниры серии в базе ФШР не найдены; в 2020 году в базе шесть групп, в 2017 году группа до 15 лет была объединённой (юноши и девушки).",
                "За 2027 год турниры ФШР ещё не опубликованы, поэтому серия показана по завершённым сезонам.",
            ]
        elif key == "deltaVolgaCup":
            source = "ФШР (ratings.ruchess.ru) — проведённые турниры 2025–2026"
            notes = [
                "В статистике — классические этапы ДКР «Кубок дельты Волги» в Астрахани за 2025–2026 годы.",
                "Все проведённые турниры — данные ФШР (ratings.ruchess.ru).",
                "Только классические турниры ДКР; рапид, блиц и open-турниры не включены.",
                "Возрастные группы объединены до 9, 11, 13 и 15 лет; мальчики и девочки считаются вместе в фильтре «Все».",
                "Пол участников определён по профилям ФШР (ratings.ruchess.ru), при отсутствии профиля — по названию группы или отчеству.",
                "В 2025–2026 годах группа до 9 лет была объединённой (мальчики и девочки); отдельной группы девочек до 9 лет нет.",
                "За 2027 год турниры ФШР ещё не опубликованы, поэтому серия показана по завершённым сезонам.",
            ]
        else:
            source = "ФШР (ratings.ruchess.ru) · сезоны " + ", ".join(map(str, years))
            notes = [
                "Учитываются классические турниры ДКР в группах до 9, 11, 13 и 15 лет. Блиц, быстрые шахматы и открытые турниры исключены.",
                "Участники посчитаны по стартовым спискам каждого турнира. Для рейтингов используется значение перед началом турнира.",
                "Пол берётся из профиля ФШР. Если данных нет, используется категория турнира или отчество. Участники с неизвестным полом входят только в общий итог.",
                *HISTORIES[key].get("notes", []),
            ]
        band_order = {cat_id: i for i, (cat_id, _) in enumerate(CATS)}
        series_tournaments = [
            t
            for y in years
            for t in sorted(tournaments.get((key, y), []), key=lambda x: (band_order.get(x["band"], 99), str(x["id"])))
        ]
        add_section_labels(series_tournaments)
        data["series"][key] = {
            "id": key,
            "title": SERIES_META[key]["title"],
            "place": SERIES_META[key]["place"],
            "source": source,
            "notes": notes,
            "years": years,
            "preliminaryYears": [y for y in years if y in PRELIMINARY_YEARS],
            "tournaments": series_tournaments,
            "facts": facts,
            "charts": {
                "participants": chart(lambda f: f["participants"]),
                "ratingMedian": chart(lambda f: f["rating"]["median"] if f["rating"] else None),
                "ratingMean": chart(lambda f: f["rating"]["mean"] if f["rating"] else None),
                "ratingP25": chart(lambda f: f["rating"]["p25"] if f["rating"] else None),
                "ratingP75": chart(lambda f: f["rating"]["p75"] if f["rating"] else None),
                "bands": {
                    "years": years,
                    "series": {
                        gender_id: {
                            cat_id: [by_key[(y, cat_id, gender_id)]["bands"] for y in years]
                            for cat_id, _ in CATS
                        }
                        for gender_id, _ in GENDERS
                    },
                },
            },
        }
    return data


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache", default=os.path.join(tempfile.gettempdir(), "dkr-map-stats-cache"),
                    help="папка для кэша скачанных страниц ФШР и Chess-Results")
    args = ap.parse_args()
    data = build(args.cache)
    save(data)


def save(data):
    js = ("// Сгенерировано скриптом tools/build_stats.py: проведённые турниры — ФШР, 2027 — заявки Chess-Results.\n"
          "// Не редактировать вручную.\n"
          "window.DKR_STATS = " + json.dumps(data, ensure_ascii=False, indent=1) + ";\n")
    target = os.path.join(ROOT, "stats.js")
    with open(target, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(js)
    print(f"Записано: {target} ({len(js)} байт)")
    for key, series in data["series"].items():
        years = series["years"]
        print(f"  {series['title']}: {years[0]}–{years[-1]}, фактов {len(series['facts'])}")


if __name__ == "__main__":
    main()
