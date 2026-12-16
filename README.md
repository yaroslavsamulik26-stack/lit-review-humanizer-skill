# lit-review

Скіл для Claude Code (і сумісних агентів). Він робить огляд літератури, де кожне число має джерело і позначку, звідки його взято: з повного тексту, абстракту чи пошукового сніпета.

Спершу скіл ставить усі уточнювальні питання одним повідомленням. Далі працює сам:
- шукає джерела субагентами;
- завантажує відкриті повні тексти;
- звіряє з ними числа;
- запускає критика і фінальний аудит;
- видає результат у форматі, який ви обрали: xlsx, csv, дашборд або звіт.

Тексти результату пишуться без типових ознак ШІ-стилю.

## Встановлення

```bash
git clone https://github.com/yaroslavsamulik26-stack/lit-review-humanizer-skill ~/.claude/skills/lit-review
```

Для проєкту замість цього шляху використайте `.claude/skills/lit-review` у корені репозиторію.

## Що всередині

- `SKILL.md`: етапи роботи і правила.
- `references/interview.md`: питання до користувача.
- `references/spec-template.md`: шаблон специфікації даних для агентів.
- `references/style.md`: правила людського стилю (коротка версія humanizer).
- `references/audit-checklist.md`: чекліст фінального аудиту.
- `references/dashboard.md`: правила дашборду для даних з джерел (на основі dashboard-design).
- `scripts/fetch_fulltext.py`: завантаження відкритих повних текстів за DOI (OpenAlex → doi.org → PDF).
- `scripts/build_table.py`: збирання JSONL у xlsx або csv за конфігом.
- `scripts/style_lint.py`: перевірка тексту на ознаки ШІ-стилю.

## Що потрібно

- Python 3 з `openpyxl` (для xlsx) і `pdftotext` (poppler-utils) для PDF.
- Доступ до api.openalex.org і api.crossref.org. Perplexity чи Brave скіл використає тільки тоді, коли вони у вас підключені.

## Приклад

Огляд впливу азотних добрив на врожай культур у Степу, Лісостепу й Поліссі України: https://github.com/yaroslavsamulik26-stack/nitrogen-lit-review
