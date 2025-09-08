from pydantic import BaseModel, Field


class SimulationParams(BaseModel):
    # Время работы
    work_shifts_per_day: int = Field(..., alias="workShiftsPerDay")
    hours_per_shift: int = Field(..., alias="hoursPerShift")

    # Математическое ожидание времени безотказной работы
    excavator_mean_time: int = Field(..., alias="excavatorMeanTime")
    bulldozer_mean_time: int = Field(..., alias="bulldozerMeanTime")

    # Продолжительность ремонта
    excavator_repair_time_a: float = Field(..., alias="excavatorRepairTimeA")
    bulldozer_repair_time_a: float = Field(..., alias="bulldozerRepairTimeA")
    excavator_repair_time_b: float = Field(..., alias="excavatorRepairTimeB")
    bulldozer_repair_time_b: float = Field(..., alias="bulldozerRepairTimeB")

    # Стоимость простоя
    excavator_idle_cost: int = Field(..., alias="excavatorIdleCost")
    bulldozer_idle_cost: int = Field(..., alias="bulldozerIdleCost")

    # Стоимость труда
    labor6_cost: int = Field(..., alias="labor6Cost")
    labor3_cost: int = Field(..., alias="labor3Cost")
    excavator_labor_cost: int = Field(..., alias="excavatorLaborCost")
    bulldozer_labor_cost: int = Field(..., alias="bulldozerLaborCost")

    # Стоимость накладных расходов
    overhead_cost: int = Field(..., alias="overheadCost")

    # Параметры симуляции
    simulation_count: int = Field(..., alias="simulationCount")
    show_first_n_days: int = Field(..., alias="showFirstNDays")


class DailyReport(BaseModel):
    day: int = Field(..., description="День")
    profit: float = Field(..., description="Прибыль")
    revenue: float = Field(..., description="Выручка")
    downtime_cost: float = Field(..., description="Штраф за простой")
    repair_cost: float = Field(..., description="Затраты на ремонт (з/п+накладные)")

    text: str | None = Field(None, description="Текст описания дня")


class SimulationResult(BaseModel):
    simulation_time: float = Field(0, description="Время симуляции в секундах")
    simulation_main_answer: bool = Field(
        ..., description="Нужно ли увольнять слесаря 3 разряда"
    )

    # Средние метрики по сценариям
    average_profit_a: float = Field(
        0, description="Средняя прибыль за день, сценарий A"
    )
    average_profit_b: float = Field(
        0, description="Средняя прибыль за день, сценарий B"
    )
    profit_difference: float = Field(0, description="Разница B - A по прибыли")

    average_revenue_a: float = Field(
        0, description="Средняя выручка за день, сценарий A"
    )
    average_revenue_b: float = Field(
        0, description="Средняя выручка за день, сценарий B"
    )

    average_downtime_cost_a: float = Field(
        0, description="Средний штраф за простой, сценарий A"
    )
    average_downtime_cost_b: float = Field(
        0, description="Средний штраф за простой, сценарий B"
    )

    average_repair_cost_a: float = Field(
        0, description="Средние затраты на ремонт (з/п+накладные), A"
    )
    average_repair_cost_b: float = Field(
        0, description="Средние затраты на ремонт (з/п+накладные), B"
    )

    # Дневник
    daily_report_a: list[DailyReport] = Field([], description="Дневник сценария A")
    daily_report_b: list[DailyReport] = Field([], description="Дневник сценария B")
