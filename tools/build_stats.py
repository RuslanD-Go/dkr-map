#!/usr/bin/env python3
"""Генерирует stats.js для окна статистики серий «Снежная королева» и «Кубок Снегурочки».

Данные берутся со стартовых списков классических турниров ДКР на Chess-Results
(tnr*.aspx?lan=11&art=0&zeilen=99999). Скрипт использует только стандартную
библиотеку Python 3 и кэширует скачанные страницы во временной папке.

Запуск:
    python tools/build_stats.py
    python tools/build_stats.py --cache .stats-cache
"""
import argparse
import html
import json
import math
import os
import re
import tempfile
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# TNR классических турниров ДКР по сезонам и возрастным категориям.
# Категории: u9 / u11 / u13 / u15 — «до 9 / 11 / 13 / 15 лет» (мальчики и девочки вместе).
MAP = {
    "snowQueen": {
        2027: [1555025, 1566324, 1566571, 1566561, 1566176, 1566180, 1566998, 1566178],
        2026: [1323185, 1323187, 1323253, 1323313, 1323323, 1323331, 1324691],
        2025: [1084277, 1084316, 1084317, 1084319, 1085951, 1087222, 1087228, 1087239],
        2024: [868303, 868305, 868306, 868307, 868308, 868310, 868311, 868312],
        2023: [706473, 706477, 706480, 706481, 706486, 706487, 706494],
    },
    "snegurochkaCup": {
        2027: [1572453],
        2026: [1316995, 1316998, 1316999, 1317006, 1317007, 1317008, 1317011, 1317014],
        2025: [1079781, 1079783, 1079784, 1079785, 1079787, 1079788, 1079790, 1079791],
        2024: [852675, 852676, 852677, 852678, 852679, 852680, 852682, 852683],
    },
}

# TNR-группы, у которых категория не определяется по заголовку страницы:
# 2026 «Снежная королева» — объединённые группы и отдельные турниры по возрастам.
BAND_OVERRIDES = {
    "1323185": "u13", "1323187": "u11", "1323253": "u9", "1323313": "u11",
    "1323323": "u13", "1323331": "u15", "1324691": "u15",
    "706473": "u9", "706477": "u9", "706480": "u11", "706481": "u13",
    "706486": "u11", "706487": "u13", "706494": "u15",
    "1084277": "u13", "1084316": "u15", "1084317": "u15", "1084319": "u11",
    "1085951": "u13", "1087222": "u9", "1087228": "u9", "1087239": "u11",
    "868303": "u9", "868305": "u11", "868306": "u13", "868307": "u15",
    "868308": "u9", "868310": "u11", "868311": "u13", "868312": "u15",
    "1555025": "u15", "1566324": "u13", "1566571": "u13", "1566561": "u15",
    "1566176": "u11", "1566180": "u9", "1566998": "u9", "1566178": "u11",
    "1316995": "u9", "1316998": "u11", "1316999": "u13", "1317006": "u15",
    "1317007": "u9", "1317008": "u11", "1317011": "u13", "1317014": "u15",
    "1079781": "u9", "1079783": "u11", "1079784": "u13", "1079785": "u15",
    "1079787": "u9", "1079788": "u11", "1079790": "u13", "1079791": "u15",
    "852675": "u9", "852676": "u11", "852677": "u13", "852678": "u15",
    "852679": "u9", "852680": "u11", "852682": "u13", "852683": "u15",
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
SERIES_META = {
    "snowQueen": {"title": "Снежная королева", "place": "Хабаровск"},
    "snegurochkaCup": {"title": "Кубок Снегурочки", "place": "Кострома"},
}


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
    for series, years in MAP.items():
        for year, tnrs in years.items():
            for tnr in tnrs:
                title, headers, rows = parse_page(fetch_page(tnr, cache_dir))
                band = BAND_OVERRIDES.get(str(tnr))
                name_i = col_index(headers, ["Имя"])
                rating_i = col_index(headers, ["Рейт.Нац."])
                if rating_i is None:
                    rating_i = col_index(headers, ["Рейт."])
                group_i = col_index(headers, ["Гр"])
                if name_i is None or rating_i is None:
                    warnings.append(f"{tnr}: не найдены столбцы ({headers})")
                    continue
                for row in rows:
                    if len(row) <= max(name_i, rating_i):
                        warnings.append(f"{tnr}: короткая строка {row}")
                        continue
                    row_band = band
                    if row_band is None:
                        group = row[group_i] if group_i is not None and group_i < len(row) else ""
                        if group == "open":
                            continue
                        row_band = GROUP_TO_BAND.get(group)
                        if row_band is None:
                            warnings.append(f"{tnr}: неизвестная группа {group!r}")
                            continue
                    rows_by.setdefault((series, year, row_band), []).append({
                        "name": row[name_i],
                        "rating": parse_rating(row[rating_i]),
                    })
    return rows_by, warnings


def build(cache_dir):
    rows_by, warnings = collect(cache_dir)
    if warnings:
        print("Предупреждения:")
        for w in warnings[:20]:
            print("  -", w)
    data = {
        "meta": {
            "updated": "2026-12-25",
            "source": "Chess-Results (стартовые списки классических турниров ДКР)",
            "notes": [
                "Только классические турниры ДКР; рапид, блиц и open-турниры не включены.",
                "Группы объединены по возрасту: до 9, до 11, до 13 и до 15 лет (мальчики и девочки вместе).",
                "2027 год — предварительные данные по заявленным участникам.",
                "2022 год не включён: другой формат групп (детский фестиваль).",
            ],
        },
        "categories": [{"id": i, "label": label} for i, label in CATS],
        "bands": [{"id": i, "label": label} for i, label in BANDS],
        "series": {},
    }
    for key in ["snowQueen", "snegurochkaCup"]:
        years = sorted(MAP[key])
        facts = []
        for year in years:
            all_rows = []
            for cat_id, _ in CATS[1:]:
                rows = rows_by.get((key, year, cat_id), [])
                all_rows.extend(rows)
                s = stats_for(rows)
                facts.append({"year": year, "category": cat_id, **s})
            s = stats_for(all_rows)
            facts.append({"year": year, "category": "all", **s})
        order = {cat_id: i for i, (cat_id, _) in enumerate(CATS)}
        facts.sort(key=lambda f: (f["year"], order[f["category"]]))
        by_key = {(f["year"], f["category"]): f for f in facts}

        def chart(fn):
            return {
                "years": years,
                "series": {cat_id: [fn(by_key[(y, cat_id)]) for y in years] for cat_id, _ in CATS},
            }

        data["series"][key] = {
            "id": key,
            "title": SERIES_META[key]["title"],
            "place": SERIES_META[key]["place"],
            "years": years,
            "preliminaryYears": [y for y in years if y in PRELIMINARY_YEARS],
            "facts": facts,
            "charts": {
                "participants": chart(lambda f: f["participants"]),
                "ratingMedian": chart(lambda f: f["rating"]["median"] if f["rating"] else None),
                "ratingMean": chart(lambda f: f["rating"]["mean"] if f["rating"] else None),
                "ratingP25": chart(lambda f: f["rating"]["p25"] if f["rating"] else None),
                "ratingP75": chart(lambda f: f["rating"]["p75"] if f["rating"] else None),
                "bands": {
                    "years": years,
                    "categories": {cat_id: [by_key[(y, cat_id)]["bands"] for y in years]
                                   for cat_id, _ in CATS},
                },
            },
        }
    return data


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache", default=os.path.join(tempfile.gettempdir(), "dkr-map-stats-cache"),
                    help="папка для кэша скачанных страниц Chess-Results")
    args = ap.parse_args()
    data = build(args.cache)
    js = ("// Сгенерировано скриптом tools/build_stats.py из стартовых списков Chess-Results.\n"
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
