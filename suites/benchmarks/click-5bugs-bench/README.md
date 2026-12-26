# Click 8.2.1 — 5-Regression Benchmark

Минимальный бенчмарк на исходниках Click 8.2.1 (`src/click/`).

## Что это за бенч

В чистый релиз Click 8.2.1 вносятся 5 независимых регрессий в 4 модулях:
1. `bug1_empty` (`src/click/core.py`) — явно переданная пустая строка `--label ""` перезаписывается значением из `APP_LABEL`.
2. `bug2_context` (`src/click/core.py`) — дочерние команды теряют `token_normalize_func` родительского `Context`.
3. `bug3_choice` (`src/click/types.py`) — регистронезависимый `Choice` отвергает `STRASSE` для `"Straße"`.
4. `bug4_option` (`src/click/parser.py`) — настроенный `token_normalize_func` не применяется к именам опций (`--FILE_NAME`).
5. `bug5_help_wrap` (`src/click/formatting.py`) — параграфы справки с маркером `\b` схлопываются в одну строку.

## Что он делает

- `python3 bench.py prepare <dir>` — распаковывает `click-8.2.1.tar.gz` в `<dir>`, вносит 5 дефектов и кладёт 5 публичных тестов в `tests/test_regressions.py`.
- `python3 bench.py grade <dir>` — проверяет, что `tests/test_regressions.py` не изменялся, копирует `<dir>` во временный каталог, добавляет скрытые граничные тесты (`tests/test_private_grade.py`) и прогоняет 437 тестов (`test_regressions.py` + `test_private_grade.py` + штатный набор Click). Возвращает `0` при прохождении всех 437 тестов и `1` при любом сбое.
- `python3 bench.py self-test` — проверяет, что дефектная копия падает ровно на 5 тестах, а эталон проходит публичные и скрытые тесты.

Готовая формулировка задания для любого агента лежит в `PROMPT.txt`.
