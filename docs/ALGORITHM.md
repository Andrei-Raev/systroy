## Алгоритм дискретно-событийной симуляции (сценарии A/B)

### Входные данные (`SimulationParams`)

- **Время работы**
  - `workShiftsPerDay`: число смен в день
  - `hoursPerShift`: часов в смене
- **Безотказная работа (мат. ожид.)**
  - `excavatorMeanTime`: экскаватор, часы
  - `bulldozerMeanTime`: бульдозер, часы
- **Средние времена ремонта (экспоненциальные), в часах**
  - Сценарий A: `excavatorRepairTimeA`, `bulldozerRepairTimeA`
  - Сценарий B: `excavatorRepairTimeB`, `bulldozerRepairTimeB`
- **Стоимость простоя (штраф), руб/час**
  - `excavatorIdleCost`, `bulldozerIdleCost`
- **Оплата труда, руб/час**
  - `labor6Cost`, `labor3Cost`
- **Накладные, руб/час**
  - `overheadCost`
- **Доходы от работы машин, руб/час**
  - `excavatorLaborCost`, `bulldozerLaborCost` (именно выручка за час исправной работы)
- **Параметры симуляции**
  - `simulationCount`: число виртуальных рабочих дней на сценарий
  - `showFirstNDays`: сколько первых дней вносить в дневник (`DailyReport`) на сценарий

### Выходные данные (`SimulationResult`)

- `simulation_main_answer`: итоговое решение (увольнять ли слесаря 3-го разряда) — истина, если средняя прибыль сценария B > A
- Средние метрики по дням для A/B: `average_profit_*`, `average_revenue_*`, `average_downtime_cost_*`, `average_repair_cost_*`
- `profit_difference`: разница средних прибылей (B − A)
- Дневники первых N дней для каждого сценария: `daily_report_a`, `daily_report_b` (списки `DailyReport`)

## Модель и допущения

- Две машины: экскаватор и бульдозер. Обе в начале каждого дня исправны.
- Отказы распределены экспоненциально с заданными средними (TTF — time to failure).
- Одна ремонтная бригада (один сервер ремонтов). Очередь общая, дисциплина FIFO.
- Время ремонта экспоненциально: средние зависят от типа машины и сценария (A/B).
- Рабочее окно: `workShiftsPerDay * hoursPerShift` часов. В это окно начисляются выручка и штрафы за простой.
- Третья смена: используется для завершения незавершённых ремонтов текущего дня; в ней НЕТ выручки и НЕТ штрафов простоя, но продолжают начисляться зарплаты и накладные, пока идёт ремонт.
- Оплата труда при ремонте:
  - Сценарий A: `labor6Cost + labor3Cost`
  - Сценарий B: только `labor6Cost`
- Накладные начисляются только во время активного ремонта (когда сервер ремонта занят), независимо от сценария.
- Выручка (`excavatorLaborCost`, `bulldozerLaborCost`) начисляется ТОЛЬКО когда машина исправна и в рабочем окне.
- Штраф простоя (`excavatorIdleCost`, `bulldozerIdleCost`) начисляется, когда машина сломана (в очереди или в ремонте) и в рабочем окне.

## Состояния системы

Для каждой машины хранится:

- `state ∈ {working, broken, repair}`
- `next_failure: float | None` — календарное время следующей поломки (только в состоянии `working`)

Глобально:

- `queue: list[str]` — очередь имён машин (FIFO)
- `server_busy: bool`
- `server_machine: str | None`
- `server_finish_time: float | None`
- Текущее время `t` в часах с начала дня.

## Начальные условия дня

1) `t := 0`
2) Обе машины: `state = working`, `next_failure = t + Exp(meanTTF)`
3) Очередь пуста, сервер свободен.

## Календарь событий и динамика за рабочее окно

Рассматриваются два типа событий:

- `fail:machine` — отказ машины (когда она была в `working`)
- `repair_done` — завершение текущего ремонта

На каждом шаге:

1) Формируем ближайшее время отказа среди машин в `working` и ближайшее время завершения ремонта (если сервер занят).
2) Выбираем ближайшее событие по времени, но не позже конца рабочего окна `T_work`.
3) Начисляем интегральные величины на интервале `Δt` между `t` и временем события:
   - В рабочем окне:
     - Выручка: суммируем по исправным машинам `revenue_per_hour[machine] * Δt`.
     - Штраф простоя: суммируем по неработающим машинам `idle_cost_per_hour[machine] * Δt`.
   - Всегда (рабочее окно и третья смена), если идёт ремонт:
     - З/п: сценарий A — `(labor6 + labor3) * Δt`, сценарий B — `labor6 * Δt`.
     - Накладные: `overheadCost * Δt`.
4) Переходим к обработке события во времени `t := t + Δt`:
   - Событие отказа `fail:m`:
     - Переводим машину `m` в `broken`, очищаем её `next_failure`, ставим в очередь.
     - Если сервер свободен, немедленно запускаем ремонт первой в очереди: `repair_duration = Exp(meanRepair[m])`, `server_finish_time = t + repair_duration`, `state(m) := repair`.
   - Событие завершения ремонта `repair_done`:
     - Освобождаем сервер, машина `m` становится `working`.
     - Назначаем новой исправной машине её следующую поломку: `next_failure = t + Exp(meanTTF[m])`.
     - Если очередь не пуста, сразу запускаем следующий ремонт.
5) Если ближайшее событие позже `T_work`, то начисляем за хвост до `T_work` и выходим из рабочего окна.

## Третья смена (дозавершение ремонтов)

После рабочего окна `t = T_work`:

- Пока в очереди есть машины или сервер занят:
  - Если сервер свободен, берём голову очереди и стартуем ремонт.
  - Иначе ждём до `server_finish_time` и начисляем только з/п и накладные (без выручки и без штрафов простоя), затем завершаем ремонт как обычно. Новые поломки больше не генерируем (день заканчивается).

## Метрики дня

За день считаются:

- `revenue` — суммарная выручка в рабочем окне
- `downtime_cost` — суммарные штрафы простоя в рабочем окне
- `repair_cost = wages_cost + overhead_cost` — затраты на ремонт за рабочее окно и третью смену
- `profit = revenue − (downtime_cost + repair_cost)`

В `DailyReport` заносится (для первых `showFirstNDays` дней): `day`, `profit`, `revenue`, `downtime_cost`, `repair_cost`, опциональный `text`.

## Агрегирование по сценариям (функция `simulate`)

Для каждого сценария (A и B) симулируется `simulationCount` независимых дней:

1) В начале дня машины и календарь событий сбрасываются.
2) Выполняется описанный выше цикл событий рабочего окна и третьей смены.
3) Метрики дня аккумулируются в сумматоры сценария, также пополняется дневник, если не превышен `showFirstNDays`.
4) По завершении всех дней рассчитываются средние: суммы делятся на `simulationCount`.

Итоговое решение: `simulation_main_answer = (average_profit_b > average_profit_a)`.

## Псевдокод одного дня

```python
init t = 0; T_work = workShiftsPerDay * hoursPerShift
init states: for each machine m: state[m] = working; next_failure[m] = t + Exp(TTF[m])
init queue = [];
init server_busy = False; server_machine = None; server_finish_time = None
init revenue = 0; downtime_cost = 0; wages_cost = 0; overhead_cost = 0

def accrue(dt, within_work):
  if dt <= 0: return
  if within_work:
    for m in machines:
      if state[m] == working: revenue += rev[m] * dt
      else: downtime_cost += idle[m] * dt
  if server_busy:
    wages_cost += (labor6 + (labor3 if scenario == A else 0)) * dt
    overhead_cost += overhead * dt

def maybe_start_repair(now):
  if not server_busy and queue:
    m = queue.pop(0)
    state[m] = repair
    server_busy = True
    server_machine = m
    server_finish_time = now + Exp(RepairMean[m])

while t < T_work:
  next_fail_time = min(next_failure[m] for m where state[m] == working) or +inf
  next_rep_time  = server_finish_time if server_busy else +inf
  event_time = min(next_fail_time, next_rep_time, T_work)
  accrue(event_time - t, within_work=True)
  t = event_time
  if t == T_work: break
  if t == next_fail_time:
    state[m*] = broken; next_failure[m*] = None; queue.push(m*); maybe_start_repair(t)
  elif t == next_rep_time:
    server_busy = False; state[m*] = working; next_failure[m*] = t + Exp(TTF[m*]); maybe_start_repair(t)

# third shift: finish repairs without revenue/downtime
while server_busy or queue:
  maybe_start_repair(t)
  dt = server_finish_time - t
  accrue(dt, within_work=False)
  t = server_finish_time
  server_busy = False; state[m*] = working
```

## Сложность и производительность

- За день число событий пропорционально числу отказов и завершений ремонтов. Алгоритмическая сложность O(E) на день.
- Память — O(1).

## Стохастика и воспроизводимость

- Используется `random.expovariate(1/mean)` для генерации экспоненциальных величин.
- По умолчанию генератор не инициализируется фиксированным зерном (non-deterministic). Для воспроизводимости можно установить `random.seed(...)` снаружи перед вызовом `simulate`.
