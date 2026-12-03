"""20 заранее предопределённых объектов журналирования — Трендов.

Их набор задаём сами (по условию: «Тренды мы создаём сами, что хотим»).
Типы тоже выбираем сами: скалярные bool / int / float.
"""

from __future__ import annotations

from .models import Trend

TRENDS: tuple[Trend, ...] = (
    Trend("trend_00", "Курс USD/RUB", "float", "RUB"),
    Trend("trend_01", "Курс EUR/RUB", "float", "RUB"),
    Trend("trend_02", "Температура цеха", "float", "°C"),
    Trend("trend_03", "Давление в линии", "float", "бар"),
    Trend("trend_04", "Влажность", "float", "%"),
    Trend("trend_05", "Скорость конвейера", "float", "м/с"),
    Trend("trend_06", "Ток двигателя", "float", "А"),
    Trend("trend_07", "Напряжение сети", "float", "В"),
    Trend("trend_08", "Уровень воды", "float", "%"),
    Trend("trend_09", "Расход газа", "float", "м³/ч"),
    Trend("trend_10", "Счётчик пакетов", "int", "шт"),
    Trend("trend_11", "Количество отказов", "int", "шт"),
    Trend("trend_12", "Активные задачи", "int", "шт"),
    Trend("trend_13", "Очередь сообщений", "int", "шт"),
    Trend("trend_14", "Число датчиков", "int", "шт"),
    Trend("trend_15", "Состояние конвейера", "bool", ""),
    Trend("trend_16", "Состояние насоса", "bool", ""),
    Trend("trend_17", "Сигнал тревоги", "bool", ""),
    Trend("trend_18", "Доступность API", "bool", ""),
    Trend("trend_19", "Режим обслуживания", "bool", ""),
)

assert len(TRENDS) == 20


def trend_by_id() -> dict[str, Trend]:
    return {trend.id: trend for trend in TRENDS}
