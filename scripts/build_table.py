"""Збирає JSONL-рядки огляду в xlsx (або csv) за конфігом.

Використання: python3 build_table.py <config.json> [--csv]

Приклад конфігу:
{
  "raw_glob": "raw/*.jsonl",
  "out": "review.xlsx",
  "labels": {"object": "Культура", "group": "Зона", "ae": "AE, кг/кг"},
  "group_by": ["object", "group", "conditions"],
  "numeric": {
    "ae": {"label": "AE — медіана (мін–макс)", "exclude_if": "змішан|derived", "mixed_label": "з N і K"},
    "max_n": {"label": "Стеля — медіана (мін–макс)", "plateau": true}
  },
  "dedup_key": ["doi", "object", "group", "conditions", "years", "notes_key"],
  "old_before": 2005,
  "normalize": {"group": [["^аналог:\\s*", ""]], "conditions": [["^богара.*", "богара"], ["^зрош.*", "зрошення"]]},
  "method_md": "METHOD.md"
}

Правило числових полів: значення = перше число поля (або середина діапазону a–b на початку).
Решта тексту ігнорується. Поля з «≥», «не встановлено», «найвища доза» тощо для plateau=true не беруться.
"""
import csv, glob, json, re, statistics, sys
from pathlib import Path

LEAD = re.compile(r"^\s*[≈~]?\s*([-−–])?\s*(\d+(?:[.,]\d+)?)(?:\s*[-–]\s*(\d+(?:[.,]\d+)?))?(?=\s*(?:[(;,/%]|$|\s))")
NOPLATEAU = re.compile(r"≥|>=|>|не встанов|не визнач|не досяг|н/д|н/з|одна доза|найвищ|not reached|highest", re.I)


def lead_number(s, plateau=False):
    s = str(s).strip().replace("\u2212", "-")
    if not s or (plateau and NOPLATEAU.search(s)):
        return None
    m = LEAD.match(s)
    if not m:
        return None
    a = float(m.group(2).replace(",", "."))
    if m.group(3):
        return (a + float(m.group(3).replace(",", "."))) / 2
    return -a if m.group(1) in ("-", "−") else a


def fmt(vals):
    vals = [v for v in vals if v is not None]
    if not vals:
        return ""
    p = 2 if max(abs(v) for v in vals) < 2 else 1
    if len(vals) == 1:
        return f"{vals[0]:.{p}f}"
    return f"{statistics.median(vals):.{p}f} ({min(vals):.{p}f}–{max(vals):.{p}f}; n={len(vals)})"


def is_old(r, before):
    ys = [int(y) for y in re.findall(r"(?:19|20)\d\d", str(r.get("years") or r.get("pub_year", "")))]
    return bool(ys) and max(ys) < before


def load(cfg):
    rows, bad = [], []
    for f in sorted(glob.glob(cfg["raw_glob"])):
        for i, line in enumerate(open(f, encoding="utf-8"), 1):
            if not line.strip():
                continue
            try:
                d = json.loads(line)
            except Exception as e:
                bad.append(f"{f}:{i} {e}")
                continue
            d = {k: "" if v is None else str(v).strip() for k, v in d.items()}
            for field, pairs in cfg.get("normalize", {}).items():
                v = d.get(field, "")
                for pat, rep in pairs:
                    v = re.sub(pat, rep, v, flags=re.I)
                d[field + "_group"] = v
            d["_id"] = f"{Path(f).stem}#{i}"
            rows.append(d)
    seen, out = set(), []
    for r in rows:
        k = tuple(r.get(x, "").lower() for x in cfg.get("dedup_key", []))
        if k and k in seen:
            continue
        seen.add(k)
        out.append(r)
    return out, bad


def summary(rows, cfg):
    before = cfg.get("old_before", 0)
    groups = {}
    for r in rows:
        k = tuple(re.sub(r"\s*\(.*?\)", "", r.get(g + "_group", r.get(g, ""))).strip().lower() or "н/д" for g in cfg["group_by"])
        groups.setdefault(k, []).append(r)
    out = []
    for k, g_all in sorted(groups.items()):
        modern = [r for r in g_all if not is_old(r, before)] if before else g_all
        g = modern or g_all
        row = {cfg["labels"].get(f, f): v for f, v in zip(cfg["group_by"], k)}
        for field, spec in cfg.get("numeric", {}).items():
            ex = re.compile(spec["exclude_if"], re.I) if spec.get("exclude_if") else None
            def hit(r):
                return bool(ex and ex.search(r.get(field, "") + " " + r.get("notes", "") + " " + r.get("verification", "")))
            vals = [lead_number(r.get(field, ""), spec.get("plateau", False)) for r in g if not hit(r)]
            mixed = [lead_number(r.get(field, ""), spec.get("plateau", False)) for r in g if hit(r)]
            if fmt(vals):
                row[spec["label"]] = fmt(vals)
            elif fmt(mixed):
                row[spec["label"]] = f"лише змішані ({spec.get('mixed_label', 'виключені з медіани')}): {fmt(mixed)}"
            else:
                row[spec["label"]] = "немає даних" if not any(r.get(field) for r in g) else "чисел немає"
        row["Рядків"] = len(g_all)
        row["Джерела"] = "; ".join(sorted({f'{r.get("authors", "").split(",")[0]} {r.get("pub_year", "")}'.strip() for r in g}))[:800]
        out.append(row)
    return out


def sources(rows):
    s = {}
    for r in rows:
        k = (r.get("doi") or r.get("url") or r.get("source_title", "")).lower().rstrip("/")
        e = s.setdefault(k, {"Назва": r.get("source_title", ""), "Автори": r.get("authors", ""), "Рік": r.get("pub_year", ""),
                              "Країна": r.get("country", ""), "Тип": r.get("source_type", ""), "DOI": r.get("doi", ""),
                              "Посилання": r.get("url", ""), "Верифікація": set()})
        e["Верифікація"].add(r.get("verification", ""))
    for e in s.values():
        e["Верифікація"] = ", ".join(sorted(e["Верифікація"]))
    return list(s.values())


def write_xlsx(path, sheets):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    wb = Workbook()
    wb.remove(wb.active)
    for name, data in sheets:
        ws = wb.create_sheet(name)
        if not data:
            continue
        if isinstance(data, str):
            for line in data.splitlines():
                ws.append([line])
            ws.column_dimensions["A"].width = 140
            continue
        header = list(dict.fromkeys(k for d in data for k in d))
        ws.append(header)
        for d in data:
            ws.append([d.get(h, "") for h in header])
        for c in ws[1]:
            c.font = Font(bold=True)
            c.fill = PatternFill("solid", fgColor="DDE7D0")
        for row in ws.iter_rows():
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
                if isinstance(c.value, str) and c.value.startswith("http"):
                    c.hyperlink = c.value
                    c.font = Font(color="1F4E9E", underline="single")
        for i, h in enumerate(header, 1):
            ws.column_dimensions[get_column_letter(i)].width = min(max(12, len(str(h)) + 2), 45)
        ws.freeze_panes = "B2"
        ws.auto_filter.ref = ws.dimensions
    wb.save(path)


def main(cfg_path, *flags):
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    cfg.setdefault("labels", {})
    rows, bad = load(cfg)
    summ = summary(rows, cfg)
    rows_out = [{cfg["labels"].get(k, k): v for k, v in r.items()} for r in rows]
    src = sources(rows)
    if "--csv" in flags:
        base = Path(cfg.get("out", "review.xlsx")).with_suffix("")
        for name, data in (("summary", summ), ("rows", rows_out), ("sources", src)):
            if data:
                with open(f"{base}_{name}.csv", "w", newline="", encoding="utf-8") as fh:
                    w = csv.DictWriter(fh, fieldnames=list(dict.fromkeys(k for d in data for k in d)))
                    w.writeheader()
                    w.writerows(data)
    else:
        method = Path(cfg["method_md"]).read_text(encoding="utf-8") if cfg.get("method_md") and Path(cfg["method_md"]).exists() else ""
        write_xlsx(cfg.get("out", "review.xlsx"), [("Зведення", summ), ("Дослідження", rows_out), ("Джерела", src), ("Методика", method)])
    print(f"rows={len(rows)} groups={len(summ)} sources={len(src)} bad_lines={len(bad)}")
    for b in bad:
        print("BAD", b)


if __name__ == "__main__":
    main(*sys.argv[1:])
