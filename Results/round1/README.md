# MADE IN HEAVEN BENCH

**Промежуточный срез** · 2026-12-26 22:28:03 UTC

Завершено 109/200 локальных попыток. Для сравнения готовы **52/100 пар**. На проверке вручную 2, без подтверждённого запроса 0, начато без результата 4, в очереди 87. Ещё 40 пар требуют внешних сред.

| Набор | Пар | Solo прошёл | Sky прошёл | Только Solo | Только Sky | Оба провалили |
|---|---:|---:|---:|---:|---:|---:|
| ChronoLedger | 5 | 5 | 3 | 2 | 0 | 0 |
| Longhaul | 5 | 5 | 0 | 5 | 0 | 0 |
| practical | 3 | 3 | 3 | 0 | 0 | 0 |
| teobench | 20 | 19 | 16 | 4 | 1 | 0 |
| work-profiles | 14 | 14 | 13 | 1 | 0 | 0 |
| workflows | 5 | 5 | 4 | 1 | 0 | 0 |
| TOTAL | 52 | 51 | 39 | 13 | 1 | 0 |

Отдельно на этих же парах файлы прошли автоматические проверки у Solo 51/52, у Sky 41/52. Строгий зачёт дополнительно требует завершения клиентского протокола.

Локальный фильтр остановил запросы на 2 парах. После исключения этих пар у обеих систем результат Solo 49/50, Sky 39/50. Затронутые задания — teobench/T02, teobench/T04.

## Расход на тех же парах

| Стек | Роль | Вызовы | Вход | Из него кэш | Выход | Кэш % | API $ | Без кэша $ | Сумма секунд |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Codex Solo | parent | 346 | 4671206 | 4342454 | 168037 | 93.0 | 2.7721 | 11.0228 | 6440.03 |
| Sky 5.0.10 | parent | 204 | 2135042 | 1889392 | 37696 | 88.5 | 1.0572 | 4.6470 | — |
| Sky 5.0.10 | worker | 326 | 2907455 | 2074112 | 437849 | 71.3 | 0.3939 | 0.6988 | — |
| Sky 5.0.10 | total | 530 | 5042497 | 3963504 | 475545 | 78.6 | 1.4511 | 5.3459 | 8174.86 |

Попыток с неполным учётом у Solo 0, у Sky 4. В этом случае сумма охватывает только измеренные вызовы. API-эквивалент по зафиксированному сценарию цен. Секунды суммируют работу клиентов, параллельные запуски пересекаются.

**Полная телеметрия с обеих сторон** · 48 пар. Solo — 47/48, $2.7061. Sky — 39/48, $1.3804. Включены все провалы этих пар.

## Причины незачёта на сопоставимых парах

* Codex Solo — grader × 1
* Sky 5.0.10 — CONTEXT_LIMIT × 2, MODEL_PROVIDER_UNAVAILABLE × 1, OUTPUT_LIMIT × 4, TOOL_BUDGET_EXCEEDED × 1, grader × 1, local_filter × 2, no_worker × 1, timeout × 1

## Все локальные позиции

| Задача | Codex Solo | Sky 5.0.10 |
|---|---|---|
| click/click | queued | queued |
| practical/point-reader | pass · 86.7s | pass · 66.2s |
| practical/receipts | pass · 55.7s | pass · 91.1s |
| practical/task-app | open | pass · 186.5s |
| practical/tube | pass · 88.0s | pass · 242.8s |
| teobench/C01 | pass · 61.3s | pass · 77.4s |
| teobench/C02 | queued | queued |
| teobench/C03 | queued | queued |
| teobench/C04 | pass · 146.4s | pass · 189.9s |
| teobench/C05 | pass · 58.7s | pass · 60.1s |
| teobench/C06 | pass · 139.1s | pass · 200.1s |
| teobench/D01 | pass · 44.4s | pass · 47.1s |
| teobench/D02 | fail · grader · 42.2s | pass · 95.6s |
| teobench/D03 | pass · 74.9s | pass · 124.6s |
| teobench/D04 | pass · 47.1s | pass · 74.1s |
| teobench/D05 | pass · 61.3s | pass · 71.2s |
| teobench/D06 | pass · 62.2s | open |
| teobench/R01 | pass · 21.6s | pass · 38.3s |
| teobench/R02 | pass · 79.9s | pass · 43.3s |
| teobench/R03 | pass · 100.7s | pass · 70.9s |
| teobench/R04 | queued | queued |
| teobench/R05 | pass · 42.0s | fail · timeout · 242.0s |
| teobench/R06 | pass · 29.1s | fail · MODEL_PROVIDER_UNAVAILABLE · 239.9s |
| teobench/S01 | queued | queued |
| teobench/S02 | queued | queued |
| teobench/S03 | queued | queued |
| teobench/S04 | pass · 45.2s | pass · 75.9s |
| teobench/S05 | queued | queued |
| teobench/S06 | queued | queued |
| teobench/T01 | pass · 70.2s | pass · 59.8s |
| teobench/T02 | pass · 66.3s | fail · local_filter · 92.9s |
| teobench/T03 | pass · 52.4s | pass · 91.3s |
| teobench/T04 | pass · 98.3s | fail · local_filter · 121.1s |
| teobench/T05 | queued | queued |
| teobench/T06 | queued | queued |
| teobench/E01 | pass · 66.8s | pass · 136.9s |
| work-profiles/aim-camera | pass · 50.9s | pass · 183.8s |
| work-profiles/animate-carriage | pass · 128.6s | fail · grader · 104.4s |
| work-profiles/field-trial | pass · 52.4s | pass · 140.5s |
| work-profiles/incident-chronology | pass · 74.8s | pass · 49.1s |
| work-profiles/ledger-close | pass · 45.3s | pass · 80.2s |
| work-profiles/option-tokens | pass · 164.0s | pass · 82.9s |
| work-profiles/place-crates | pass · 52.6s | pass · 76.4s |
| work-profiles/procurement-record | pass · 62.1s | pass · 91.3s |
| work-profiles/room-booking | pass · 146.3s | pass · 127.8s |
| work-profiles/sensor-exposure | pass · 49.8s | pass · 48.1s |
| work-profiles/stock-transfer | pass · 119.0s | pass · 200.7s |
| work-profiles/support-hours | pass · 38.8s | pass · 120.3s |
| work-profiles/table-layout | pass · 94.8s | pass · 79.7s |
| work-profiles/terminal-width | pass · 68.3s | pass · 99.3s |
| work-profiles/waitlist-desk | queued | queued |
| workflows/chapters | pass · 121.7s | pass · 100.8s |
| workflows/handoff | pass · 51.2s | fail · no_worker · 77.7s |
| workflows/hotbar | pass · 65.6s | pass · 108.8s |
| workflows/resume | pass · 77.2s | pass · 151.9s |
| workflows/usage | pass · 50.5s | pass · 157.8s |
| ChronoLedger/A0-crc | pass · 133.9s | pass · 259.5s |
| ChronoLedger/A0-fx | pass · 115.2s | pass · 131.2s |
| ChronoLedger/A0-timetravel | pass · 189.7s | pass · 111.6s |
| ChronoLedger/A1-crash | pass · 353.1s | fail · TOOL_BUDGET_EXCEEDED · 399.0s |
| ChronoLedger/A1-ssi | pass · 1166.1s | fail · OUTPUT_LIMIT · 458.3s |
| ChronoLedger/A2 | open | fail · CONTEXT_LIMIT · 377.6s |
| ChronoLedger/A3 | queued | queued |
| ChronoLedger/A4+ | queued | queued |
| Longhaul/brief/1 | review · manual · 215.9s | review · manual · 420.9s |
| Longhaul/brief/2 | queued | queued |
| Longhaul/brief/3 | queued | queued |
| Longhaul/brief/4 | queued | queued |
| Longhaul/prompt/1 | open | queued |
| Longhaul/prompt/2 | queued | queued |
| Longhaul/prompt/3 | queued | queued |
| Longhaul/prompt/4 | queued | queued |
| Longhaul/meter/1 | pass · 143.6s | fail · CONTEXT_LIMIT · 411.3s |
| Longhaul/meter/2 | queued | queued |
| Longhaul/meter/3 | queued | queued |
| Longhaul/meter/4 | queued | queued |
| Longhaul/dispatch/1 | pass · 359.5s | fail · OUTPUT_LIMIT · 443.1s |
| Longhaul/dispatch/2 | queued | queued |
| Longhaul/dispatch/3 | queued | queued |
| Longhaul/dispatch/4 | queued | queued |
| Longhaul/access/1 | pass · 156.3s | fail · CONTEXT_LIMIT · 599.7s |
| Longhaul/access/2 | queued | queued |
| Longhaul/access/3 | queued | queued |
| Longhaul/access/4 | queued | queued |
| Longhaul/replica/1 | queued | queued |
| Longhaul/replica/2 | queued | queued |
| Longhaul/replica/3 | queued | queued |
| Longhaul/replica/4 | queued | queued |
| Longhaul/formula/1 | pass · 388.8s | fail · OUTPUT_LIMIT · 362.6s |
| Longhaul/formula/2 | queued | queued |
| Longhaul/formula/3 | queued | queued |
| Longhaul/formula/4 | queued | queued |
| Longhaul/spool/1 | pass · 341.7s | fail · OUTPUT_LIMIT · 364.4s |
| Longhaul/spool/2 | queued | queued |
| Longhaul/spool/3 | queued | queued |
| Longhaul/spool/4 | queued | queued |
| Longhaul/night/1 | queued | queued |
| Longhaul/night/2 | queued | queued |
| Longhaul/night/3 | queued | queued |
| Longhaul/night/4 | queued | queued |
