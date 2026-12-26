# MADE IN HEAVEN BENCH

**Промежуточный срез** · 2026-12-26 21:58:49 UTC

Завершено 60/200 локальных попыток. Для сравнения готовы **28/100 пар**. На проверке вручную 2, без подтверждённого запроса 0, начато без результата 5, в очереди 135. Ещё 40 пар требуют внешних сред.

| Набор | Пар | Solo прошёл | Sky прошёл | Только Solo | Только Sky | Оба провалили |
|---|---:|---:|---:|---:|---:|---:|
| ChronoLedger | 4 | 4 | 3 | 1 | 0 | 0 |
| Longhaul | 3 | 3 | 0 | 3 | 0 | 0 |
| practical | 1 | 1 | 1 | 0 | 0 | 0 |
| teobench | 10 | 10 | 8 | 2 | 0 | 0 |
| work-profiles | 7 | 7 | 7 | 0 | 0 | 0 |
| workflows | 3 | 3 | 2 | 1 | 0 | 0 |
| TOTAL | 28 | 28 | 21 | 7 | 0 | 0 |

## Расход на тех же парах

| Стек | Роль | Вызовы | Вход | Из него кэш | Выход | Кэш % | API $ | Без кэша $ | Сумма секунд |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Codex Solo | parent | 178 | 2299557 | 2108317 | 74782 | 91.7 | 1.3411 | 5.3469 | 3070.09 |
| Sky 5.0.10 | parent | 113 | 1207437 | 1071938 | 20288 | 88.8 | 0.5811 | 2.6178 | — |
| Sky 5.0.10 | worker | 202 | 2165396 | 1464064 | 274868 | 67.6 | 0.2745 | 0.4897 | — |
| Sky 5.0.10 | total | 315 | 3372833 | 2536002 | 295156 | 75.2 | 0.8556 | 3.1075 | 4975.99 |

Попыток с неполным учётом у Solo 0, у Sky 2. В этом случае сумма охватывает только измеренные вызовы. API-эквивалент по зафиксированному сценарию цен. Секунды суммируют работу клиентов, параллельные запуски пересекаются.

## Все локальные позиции

| Задача | Codex Solo | Sky 5.0.10 |
|---|---|---|
| click/click | queued | queued |
| practical/point-reader | queued | queued |
| practical/receipts | queued | queued |
| practical/task-app | queued | queued |
| practical/tube | pass · 88.0s | pass · 242.8s |
| teobench/C01 | pass · 61.3s | pass · 77.4s |
| teobench/C02 | queued | queued |
| teobench/C03 | queued | queued |
| teobench/C04 | queued | queued |
| teobench/C05 | pass · 58.7s | pass · 60.1s |
| teobench/C06 | pass · 139.1s | pass · 200.1s |
| teobench/D01 | queued | queued |
| teobench/D02 | open | queued |
| teobench/D03 | pass · 74.9s | pass · 124.6s |
| teobench/D04 | queued | queued |
| teobench/D05 | pass · 61.3s | pass · 71.2s |
| teobench/D06 | queued | queued |
| teobench/R01 | queued | queued |
| teobench/R02 | queued | queued |
| teobench/R03 | pass · 100.7s | pass · 70.9s |
| teobench/R04 | queued | queued |
| teobench/R05 | pass · 42.0s | fail · timeout · 242.0s |
| teobench/R06 | queued | queued |
| teobench/S01 | queued | queued |
| teobench/S02 | queued | queued |
| teobench/S03 | queued | queued |
| teobench/S04 | pass · 45.2s | pass · 75.9s |
| teobench/S05 | queued | queued |
| teobench/S06 | queued | queued |
| teobench/T01 | queued | queued |
| teobench/T02 | queued | queued |
| teobench/T03 | queued | queued |
| teobench/T04 | pass · 98.3s | fail · protocol · 121.1s |
| teobench/T05 | queued | queued |
| teobench/T06 | queued | queued |
| teobench/E01 | pass · 66.8s | pass · 136.9s |
| work-profiles/aim-camera | pass · 50.9s | pass · 183.8s |
| work-profiles/animate-carriage | queued | queued |
| work-profiles/field-trial | pass · 52.4s | pass · 140.5s |
| work-profiles/incident-chronology | pass · 74.8s | open |
| work-profiles/ledger-close | pass · 45.3s | pass · 80.2s |
| work-profiles/option-tokens | pass · 164.0s | pass · 82.9s |
| work-profiles/place-crates | queued | queued |
| work-profiles/procurement-record | pass · 62.1s | pass · 91.3s |
| work-profiles/room-booking | queued | queued |
| work-profiles/sensor-exposure | queued | queued |
| work-profiles/stock-transfer | pass · 119.0s | pass · 200.7s |
| work-profiles/support-hours | queued | queued |
| work-profiles/table-layout | pass · 94.8s | pass · 79.7s |
| work-profiles/terminal-width | queued | queued |
| work-profiles/waitlist-desk | queued | queued |
| workflows/chapters | queued | queued |
| workflows/handoff | pass · 51.2s | fail · protocol · 77.7s |
| workflows/hotbar | pass · 65.6s | pass · 108.8s |
| workflows/resume | pass · 77.2s | pass · 151.9s |
| workflows/usage | open | pass · 157.8s |
| ChronoLedger/A0-crc | pass · 133.9s | pass · 259.5s |
| ChronoLedger/A0-fx | pass · 115.2s | pass · 131.2s |
| ChronoLedger/A0-timetravel | pass · 189.7s | pass · 111.6s |
| ChronoLedger/A1-crash | pass · 353.1s | fail · TOOL_BUDGET_EXCEEDED · 399.0s |
| ChronoLedger/A1-ssi | open | queued |
| ChronoLedger/A2 | queued | queued |
| ChronoLedger/A3 | queued | queued |
| ChronoLedger/A4+ | queued | queued |
| Longhaul/brief/1 | review · manual · 215.9s | review · manual · 420.9s |
| Longhaul/brief/2 | queued | queued |
| Longhaul/brief/3 | queued | queued |
| Longhaul/brief/4 | queued | queued |
| Longhaul/prompt/1 | queued | queued |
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
| Longhaul/formula/1 | open | queued |
| Longhaul/formula/2 | queued | queued |
| Longhaul/formula/3 | queued | queued |
| Longhaul/formula/4 | queued | queued |
| Longhaul/spool/1 | queued | queued |
| Longhaul/spool/2 | queued | queued |
| Longhaul/spool/3 | queued | queued |
| Longhaul/spool/4 | queued | queued |
| Longhaul/night/1 | queued | queued |
| Longhaul/night/2 | queued | queued |
| Longhaul/night/3 | queued | queued |
| Longhaul/night/4 | queued | queued |
