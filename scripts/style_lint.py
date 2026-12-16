"""Шукає ознаки «ШІ-стилю» в тексті за references/style.md.

Використання: python3 style_lint.py <файл> [<файл> ...]
Читає .md, .txt, .jsonl (поля description і notes). Друкує файл:рядок, правило, фрагмент.
Код у ``` і `...` пропускає. Тире в діапазонах чисел (60–120) не рахує.
"""
import json, re, sys

RULES = [
    ("тире у прозі", re.compile(r"(?<!\d)\s[—–]\s|(?<![\d\s«"])—(?![\d»"])|\s--\s")),
    ("не X, а Y", re.compile(r"\bне (?:просто|лише|тільки)\b[^.]{0,80}\b(?:а|але й|а й)\b|\bnot (?:just|only|merely)\b[^.]{0,80}\bbut\b|[Цц]е не означає[^.]*\.\s*[Цц]е означає|\bit'?s not\b[^.]{0,60}\bit'?s\b", re.I)),
    ("псевдоглибина", re.compile(r"\b(?:насправді|по суті|в своїй основі|ключове питання|серце проблеми|at its core|the real question|fundamentally)\b", re.I)),
    ("розгін", re.compile(r"\b(?:давайте розберемо|давайте розберемося|ось що (?:треба|потрібно) знати|без зайвих слів|let'?s dive|here'?s what you need|without further ado)\b", re.I)),
    ("роздування", re.compile(r"\b(?:ключов\w+ роль|вирішальн\w+|революційн\w+|безпрецедентн\w+|важлив\w+ роль|pivotal|crucial|groundbreaking|game.?changer)\b", re.I)),
    ("шаблонні слова", re.compile(r"\b(?:варто зазначити|слід підкреслити|варто відзначити|у сучасному світі|відіграє важливу роль|delve|leverage|robust|seamless|tapestry|landscape of)\b", re.I)),
    ("неназвані експерти", re.compile(r"\b(?:експерти вважають|дослідження показують|науковці стверджують|studies show|experts say)\b", re.I)),
    ("рекламна мова", re.compile(r"\b(?:потужн\w+ інструмент|інноваційн\w+ рішен\w+|безшовн\w+|надійн\w+ рішен\w+|cutting.edge|powerful tool)\b", re.I)),
    ("чат-обгортка", re.compile(r"\b(?:сподіваюся, це допоможе|чудове питання|дайте знати, якщо|hope this helps|great question)\b", re.I)),
]


def texts(path):
    if path.endswith(".jsonl"):
        for i, line in enumerate(open(path, encoding="utf-8"), 1):
            if line.strip():
                d = json.loads(line)
                for k in ("description", "notes"):
                    if d.get(k):
                        yield f"{i}:{k}", str(d[k])
        return
    in_code = False
    for i, line in enumerate(open(path, encoding="utf-8"), 1):
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if not in_code:
            yield str(i), re.sub(r"`[^`]*`|https?://\S+", "", line)


def main(paths):
    n = 0
    for p in paths:
        for where, t in texts(p):
            for name, rx in RULES:
                m = rx.search(t)
                if m:
                    n += 1
                    s = max(0, m.start() - 30)
                    print(f"{p}:{where}\t{name}\t…{t[s:m.end() + 30].strip()}…")
    print(f"знайдено: {n}")
    return 1 if n else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
