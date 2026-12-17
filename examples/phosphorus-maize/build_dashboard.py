"""Генерує dashboard.html з raw/search.jsonl (дані вже перевірені критиком).

Питання екрана: скільки зерна дає фосфор у Лісостепу і наскільки цим числам можна вірити?
Відхилення від dashboard-design: без фільтрів і перемикача періоду (9 рядків, один зріз);
таблиця джерел внизу замість окремої сторінки drill-through.
"""
import html, json, re
from pathlib import Path

ROOT = Path(__file__).parent
rows = [json.loads(l) for l in open(ROOT / "raw/search.jsonl", encoding="utf-8") if l.strip()]

LEAD = re.compile(r"^\s*([-−])?\s*(\d+(?:[.,]\d+)?)")


def num(s):
    m = LEAD.match(str(s))
    return None if not m else float(m.group(2).replace(",", ".")) * (-1 if m.group(1) else 1)


def esc(s):
    return html.escape(str(s), quote=True)


def short(r):
    return f'{r["authors"].split(",")[0].split()[0]} {r["pub_year"]}'


def mixed(r):
    t = " ".join(r[k] for k in ("ae_p", "yield_gain_t_ha", "notes", "background_nk"))
    return bool(re.search(r"змішан", t, re.I))


VER = {"full_text": ("стаття", "ver-full"), "abstract": ("анотація", "ver-abs"), "snippet": ("сніпет", "ver-snip")}

# KPI
n = len(rows)
n_full = sum(r["verification"] == "full_text" for r in rows)
ae_pts = [(i, r, num(r["ae_p"])) for i, r in enumerate(rows, 1) if num(r["ae_p"]) is not None]
ae_vals = sorted(v for _, _, v in ae_pts)
ae_med = ae_vals[len(ae_vals) // 2] if ae_vals else None
ua_rows = [r for r in rows if r["group"].startswith(("Лісостеп", "аналог"))]
plateau = sum(1 for r in ua_rows if num(r["p_max"]) is not None)
best = max((p for p in ae_pts if p[1]["group"].startswith(("Лісостеп", "аналог"))), key=lambda p: p[2])

kpis = [
    ("Рядків", f"{n}", f"{len({r['doi'] for r in rows})} джерел · {n_full} з повним текстом", "", f"{n_full} рядків звірено з таблицями статей, {n - n_full} лише з анотацій."),
    ("AE, медіана", f"{ae_med:.1f}".replace(".", ","), "кг зерна / кг P₂O₅", "warn-chip",
     f"Медіана з {len(ae_vals)} дослідів. Усі змішані: разом з фосфором вносили N або K, тому це не чистий ефект P."),
    ("Найбільша AE", f"{best[2]:.1f}".replace(".", ","), f"{short(best[1])} · 0–60 кг", "",
     esc(best[1]["description"])),
    ("Плато доведене", f"{plateau}", f"з {len(ua_rows)} дослідів Лісостепу", "warn-big" if plateau == 0 else "",
     "У жодному досліді Лісостепу чи аналогів автори не показали дозу, після якої приріст зникає."),
]

# Сітка якості доказів
def cell(val, kind):
    v = num(val)
    s = str(val).strip()
    if v is None:
        lab = "н/з" if s.startswith("н/з") else "—"
        return f'<td class="c-empty" data-tip="{esc(s or "немає даних")}">{lab}</td>'
    cls = "c-mixed" if kind == "mix" else "c-ok"
    return f'<td class="{cls} num" data-tip="{esc(s)}">{v:.2f}'.rstrip("0").rstrip(".").replace(".", ",") + "</td>"


grid = []
for i, r in enumerate(rows, 1):
    vlab, vcls = VER.get(r["verification"], (r["verification"], "ver-snip"))
    kind = "mix" if mixed(r) else "ok"
    pm = num(r["p_max"])
    pm_cell = (f'<td class="c-ok num" data-tip="{esc(r["p_max"])}">{pm:.0f}</td>' if pm is not None
               else f'<td class="c-empty" data-tip="{esc(r["p_max"])}">—</td>')
    grp = r["group"].replace("довідка: ", "")
    grp = (grp.replace("аналог: ", "") + " (аналог)") if grp.startswith("аналог") else grp
    grid.append(
        f'<tr><td class="src"><a href="{esc(r["url"])}" target="_blank" rel="noopener" data-tip="{esc(r["source_title"] + " · " + r["country"] + " · " + r["group"])}">{esc(short(r))}</a></td>'
        f'<td>{esc(r["country"])}</td><td>{esc(grp[:22])}</td>'
        + cell(r["yield_gain_t_ha"], kind) + cell(r["ae_p"], kind) + pm_cell
        + f'<td><span class="ver {vcls}" data-tip="{esc(r["notes"][:400])}">{vlab}</span></td></tr>'
    )

# Точковий графік AE
W, H, PADL, PADR = 640, 40 * len(ae_pts) + 40, 150, 30
xmax = 20
def x(v):
    return PADL + (W - PADL - PADR) * v / xmax

svg = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="AE за дослідами">']
for t in range(0, xmax + 1, 5):
    svg.append(f'<line x1="{x(t):.0f}" x2="{x(t):.0f}" y1="10" y2="{H - 24}" class="grid"/>'
               f'<text x="{x(t):.0f}" y="{H - 6}" class="axis" text-anchor="middle">{t}</text>')
if ae_med is not None:
    svg.append(f'<line x1="{x(ae_med):.0f}" x2="{x(ae_med):.0f}" y1="10" y2="{H - 24}" class="med"/>')
for k, (i, r, v) in enumerate(sorted(ae_pts, key=lambda p: -p[2])):
    y = 30 + k * 40
    vcls = VER.get(r["verification"], ("", "ver-snip"))[1]
    svg.append(f'<text x="{PADL - 12}" y="{y + 4}" class="lab" text-anchor="end">{esc(short(r))} · {esc(r["country"])}</text>'
               f'<line x1="{x(0):.0f}" x2="{x(v):.0f}" y1="{y}" y2="{y}" class="stem"/>'
               f'<circle cx="{x(v):.1f}" cy="{y}" r="6" class="dot {vcls} {"mix" if mixed(r) else ""}" '
               f'data-tip="{esc(r["ae_p"])}"/>'
               f'<text x="{x(v) + 12:.1f}" y="{y + 4}" class="val">{v:.1f}</text>'.replace(f">{v:.1f}<", ">" + f"{v:.1f}".replace(".", ",") + "<"))
svg.append("</svg>")

kpi_html = "".join(
    f'<div class="card kpi {cls}" data-tip="{esc(tip)}"><div class="k-label">{lab}</div>'
    f'<div class="k-num num">{val}</div><div class="k-base">{base}</div></div>'
    for lab, val, base, cls, tip in kpis)

page = (ROOT / "dashboard_template.html").read_text(encoding="utf-8")
page = page.replace("{{KPIS}}", kpi_html).replace("{{CHART}}", "".join(svg)).replace("{{GRID}}", "".join(grid))
(ROOT / "dashboard.html").write_text(page, encoding="utf-8")
print("ok", len(rows), "rows; AE points", len(ae_pts), "median", ae_med, "plateau", plateau)
