from __future__ import annotations

import random
from typing import Literal

from systroy.schemas import SimulationParams, SimulationResult


def _exp_sample(mean_hours: float) -> float:
    """Сэмпл из экспоненциального распределения с заданным средним (в часах)."""
    if mean_hours <= 0:
        return float("inf")
    return random.expovariate(1.0 / float(mean_hours))


def _simulate_one_day(params: SimulationParams, scenario: Literal["A", "B"]) -> dict[str, float]:
    """Симуляция одного рабочего дня для данного сценария.

    Допущения:
    - Выручка начисляется только в рабочем окне, когда машина исправна.
    - Штрафы за простой начисляются только в рабочем окне, когда машина сломана (в очереди или в ремонте).
    - Третья смена используется только для завершения ремонта. В третью смену нет выручки и нет штрафов простоя,
      но начисляются зарплаты и накладные во время ремонта.
    - Обе машины каждый день начинают исправными с новыми временами до отказа.
    - Поля "excavator_labor_cost" и "bulldozer_labor_cost" интерпретируются как выручка за час работы
      (имена в схеме сохранены как есть).
    """

    working_hours: float = float(params.work_shifts_per_day * params.hours_per_shift)
    current_time: float = 0.0

    # Параметры по машинам
    mean_ttf = {
        "excavator": float(params.excavator_mean_time),
        "bulldozer": float(params.bulldozer_mean_time),
    }

    repair_mean = {
        "excavator": float(
            params.excavator_repair_time_a if scenario == "A" else params.excavator_repair_time_b
        ),
        "bulldozer": float(
            params.bulldozer_repair_time_a if scenario == "A" else params.bulldozer_repair_time_b
        ),
    }

    # Выручка за час работы (имена из схемы используются как есть)
    revenue_per_hour = {
        "excavator": float(params.excavator_labor_cost),
        "bulldozer": float(params.bulldozer_labor_cost),
    }

    downtime_cost_per_hour = {
        "excavator": float(params.excavator_idle_cost),
        "bulldozer": float(params.bulldozer_idle_cost),
    }

    # Состояния
    machines: dict[str, dict[str, object]] = {
        "excavator": {"state": "working", "next_failure": _exp_sample(mean_ttf["excavator"])},
        "bulldozer": {"state": "working", "next_failure": _exp_sample(mean_ttf["bulldozer"])},
    }

    queue: list[str] = []  # Очередь FIFO из имён машин
    server_busy: bool = False
    server_machine: str | None = None
    server_finish_time: float | None = None

    # Аккумуляторы
    revenue: float = 0.0
    downtime_cost: float = 0.0
    wages_cost: float = 0.0
    overhead_cost: float = 0.0

    def _accrue(delta: float, within_working_window: bool) -> None:
        nonlocal revenue, downtime_cost, wages_cost, overhead_cost

        if delta <= 0:
            return

        # Выручка и простой только в пределах рабочего окна
        if within_working_window:
            for machine_name in ("excavator", "bulldozer"):
                state = machines[machine_name]["state"]  # type: ignore[index]
                if state == "working":
                    revenue += revenue_per_hour[machine_name] * delta
                else:  # сломана или в ремонте
                    downtime_cost += downtime_cost_per_hour[machine_name] * delta

        # Зарплаты и накладные начисляются, когда ремонтный сервер занят (в обоих окнах)
        if server_busy:
            if scenario == "A":
                wages_cost += (float(params.labor6_cost) + float(params.labor3_cost)) * delta
            else:
                wages_cost += float(params.labor6_cost) * delta
            overhead_cost += float(params.overhead_cost) * delta

    def _maybe_start_repair(now: float) -> None:
        nonlocal server_busy, server_machine, server_finish_time
        if server_busy:
            return
        if not queue:
            return
        m = queue.pop(0)
        machines[m]["state"] = "repair"  # type: ignore[index]
        duration = _exp_sample(repair_mean[m])
        server_busy = True
        server_machine = m
        server_finish_time = now + duration

    # Цикл рабочего окна
    while current_time < working_hours:
        # Определяем ближайшие события
        next_fail_time = float("inf")
        next_fail_machine: str | None = None
        for m_name in ("excavator", "bulldozer"):
            if machines[m_name]["state"] == "working":  # type: ignore[index]
                ttf = machines[m_name]["next_failure"]  # type: ignore[index]
                if isinstance(ttf, (int, float)) and ttf < next_fail_time:
                    next_fail_time = float(ttf)
                    next_fail_machine = m_name

        next_repair_time = server_finish_time if server_busy else None

        candidate_times: list[tuple[float, str]] = []
        if next_fail_machine is not None:
            candidate_times.append((next_fail_time, f"fail:{next_fail_machine}"))
        if next_repair_time is not None:
            candidate_times.append((float(next_repair_time), "repair_done"))

        if not candidate_times:
            # Нет событий до конца рабочего окна
            delta = working_hours - current_time
            _accrue(delta, within_working_window=True)
            current_time = working_hours
            break

        candidate_times.sort(key=lambda x: x[0])
        event_time, event_kind = candidate_times[0]

        if event_time > working_hours:
            delta = working_hours - current_time
            _accrue(delta, within_working_window=True)
            current_time = working_hours
            break

        # Продвигаемся к событию
        delta = event_time - current_time
        _accrue(delta, within_working_window=True)
        current_time = event_time

        # Обрабатываем событие
        if event_kind.startswith("fail:") and next_fail_machine is not None:
            m = event_kind.split(":", 1)[1]
            machines[m]["state"] = "broken"  # type: ignore[index]
            machines[m]["next_failure"] = None  # type: ignore[index]
            queue.append(m)
            _maybe_start_repair(current_time)
        elif event_kind == "repair_done" and server_busy and server_machine is not None:
            m = server_machine
            # Завершаем ремонт
            server_busy = False
            server_machine = None
            server_finish_time = None
            machines[m]["state"] = "working"  # type: ignore[index]
            machines[m]["next_failure"] = current_time + _exp_sample(mean_ttf[m])  # type: ignore[index]
            _maybe_start_repair(current_time)

    # Третья смена: завершаем оставшиеся ремонты (без выручки и без штрафов простоя)
    while True:
        if not server_busy and not queue:
            break
        if not server_busy:
            _maybe_start_repair(current_time)
            if not server_busy:
                break
        # Идёт активный ремонт
        assert server_finish_time is not None
        delta = server_finish_time - current_time
        _accrue(delta, within_working_window=False)
        current_time = server_finish_time

        # Завершение ремонта
        server_busy = False
        repaired_machine = server_machine
        server_machine = None
        server_finish_time = None
        if repaired_machine is not None:
            machines[repaired_machine]["state"] = "working"  # type: ignore[index]
        # Новые отказы не планируем; день заканчивается после завершения ремонтов

    total_costs = downtime_cost + wages_cost + overhead_cost
    profit = revenue - total_costs

    return {
        "profit": profit,
        "revenue": revenue,
        "downtime_cost": downtime_cost,
        "repair_cost": wages_cost + overhead_cost,
    }


async def simulate(params: SimulationParams) -> SimulationResult:
    # Агрегируем по дням для сценариев A и B
    days = int(params.simulation_count)
    sum_a = {"profit": 0.0, "revenue": 0.0, "downtime_cost": 0.0, "repair_cost": 0.0}
    sum_b = {"profit": 0.0, "revenue": 0.0, "downtime_cost": 0.0, "repair_cost": 0.0}
    first_n = max(0, int(getattr(params, "show_first_n_days", 0)))
    daily_report_a: list[dict[str, float | int | str]] = []
    daily_report_b: list[dict[str, float | int | str]] = []

    for _ in range(days):
        day_index = _
        res_a = _simulate_one_day(params, "A")
        res_b = _simulate_one_day(params, "B")
        for k in sum_a:
            sum_a[k] += float(res_a[k])
            sum_b[k] += float(res_b[k])

        if day_index < first_n:
            daily_report_a.append(
                {
                    "day": day_index + 1,
                    "profit": float(res_a["profit"]),
                    "revenue": float(res_a["revenue"]),
                    "downtime_cost": float(res_a["downtime_cost"]),
                    "repair_cost": float(res_a["repair_cost"]),
                    "text": "",
                }
            )
            daily_report_b.append(
                {
                    "day": day_index + 1,
                    "profit": float(res_b["profit"]),
                    "revenue": float(res_b["revenue"]),
                    "downtime_cost": float(res_b["downtime_cost"]),
                    "repair_cost": float(res_b["repair_cost"]),
                    "text": "",
                }
            )

    avg_a = {k: (v / days if days > 0 else 0.0) for k, v in sum_a.items()}
    avg_b = {k: (v / days if days > 0 else 0.0) for k, v in sum_b.items()}

    # Решение: увольнять слесаря 3-го разряда, если в сценарии B средняя прибыль выше
    main_answer = bool(avg_b["profit"] > avg_a["profit"])

    return SimulationResult(
        simulation_main_answer=main_answer,
        average_profit_a=avg_a["profit"],
        average_profit_b=avg_b["profit"],
        profit_difference=avg_b["profit"] - avg_a["profit"],
        average_revenue_a=avg_a["revenue"],
        average_revenue_b=avg_b["revenue"],
        average_downtime_cost_a=avg_a["downtime_cost"],
        average_downtime_cost_b=avg_b["downtime_cost"],
        average_repair_cost_a=avg_a["repair_cost"],
        average_repair_cost_b=avg_b["repair_cost"],
        daily_report_a=daily_report_a,
        daily_report_b=daily_report_b,
    )
