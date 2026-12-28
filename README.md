# MADE IN HEAVEN BENCH

**140 позиций на систему · 100 в локальном протоколе · 40 с отдельным окружением**

[Первый парный прогон](Results/round1/README.md) · [Попытки в CSV](Results/round1/attempts.csv) · [Ошибки и восстановление](Results/round1/diagnostics/README.md) · [Каталог](catalog.json) · [Ревизии источников](sources.json) · [Протокол](PROTOCOL.md)

Сколько работы доводит до приёмки Codex самостоятельно и что меняется, если он делегирует реализацию Sky? Каждая система получает одни и те же исходные данные. Оператор проверяет сохранённые файлы отдельно от клиента. Долгие проекты продолжаются с результатом предыдущей сдачи той же системы.

| Набор | Позиций | Что проверяем |
|---|---:|---|
| [TeoBench](suites/benchmarks/TeoBench/README.ru.md) | 31 | Рассуждения, Python, SQL, данные, инструментальные цепочки и Event Timeline |
| [Skybench Work Profiles](suites/benchmarks/work-profiles-v1) | 15 | glTF, рефакторинг, приложения, аналитика, первичные документы |
| [Practical](suites/benchmarks/practical) и [Click](suites/benchmarks/click-5bugs-bench) | 5 | Прикладные файлы и исправление пяти регрессий в библиотеке |
| [Personal Workflows](suites/benchmarks/personal-workflows-v1) | 5 | Синтетические настройки, учёт расходов, релиз, очередь, продолжение диалога |
| [ChronoLedger](suites/chronoledger) | 8 | От A0 до A4+, транзакции, восстановление, репликация, нагрузка |
| [Frontier Longhaul](suites/longhaul/TASKS.md) | 36 | Девять проектов по четыре последовательных изменения требований |
| [FeatureBench Lite](suites/benchmarks/featurebench-lite) | 30 | Реализация функций в подготовленных репозиториях |
| [Terminal-Bench](suites/benchmarks/terminal-bench-2) | 3 | Контейнерные задания Harbor |
| [SWE Multilingual](suites/benchmarks/swe-multilingual) и [SWE-fficiency](suites/benchmarks/swe-fficiency) | 7 | Межъязыковые патчи и измерение производительности |

## Проверить и запустить

Для каталога и отчёта достаточно Python 3.12 и Git. Запуск клиентов требует локального стенда из [протокола](PROTOCOL.md). Длинная серия крутится отдельно от остальных. Повторный запуск в той же папке пропускает готовые попытки.

```sh
python3.12 -B heaven.py verify
python3.12 -B -m unittest -q test_heaven
python3.12 -B suites/longhaul/verify.py
python3.12 -B heaven.py status
```

```sh
export HEAVEN_RUN="$HOME/.heaven-bench/round2"
python3.12 -B heaven.py check teobench
for lane in teobench skybench workflows chrono long; do
    python3.12 -B heaven.py run "$lane" || break
done
python3.12 -B heaven.py status --out "$HEAVEN_RUN/overview"
```

Команда `run` обращается к моделям. Для наблюдения за текущей серией оставьте `HEAVEN_RUN` пустой или укажите её каталог. Подготовленные входы для 91 публичного задания лежат в [suites/public](suites/public). Никогда не выдавайте участнику корень репозитория, где рядом лежат эталоны и скрытые тесты.

## Происхождение

За основу взят [Skybench](https://github.com/teo-nex/Skybench/tree/60e101426d1fc3c5571013effa5f6e312b5f8c2b/benchmarks). Вложенная копия [TeoBench](https://github.com/teo-nex/TeoBench/tree/42a954b8e09b82ccaac0245d976c35aefdebd235) совпадает по Git tree с самостоятельным репозиторием. Она учитывается один раз. [Skybench Public](https://github.com/teo-nex/Skybench-public/tree/6f63fbcbb65842f60741c3a1b5f9f19f7e9e5b8f) служит источником входов. Добавлены [ChronoLedger Bench](https://github.com/varvbudi-netizen/chronoledger-bench/tree/db00ada748bb73e28ebc23dc0c1938e92b560238) и локальный Frontier Longhaul. Лицензии и уведомления сохранены в подкаталогах. Исторические результаты Skybench и старые прогоны клиентов в зачёт не входят.
