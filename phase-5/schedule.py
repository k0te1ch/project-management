"""Фаза 5: планирование проекта «Трекер подписок» (RCPSP).

Проект разложен на 24 задачи с длительностями в часах, ресурсными
требованиями (по специальностям — неисчерпаемые ресурсы) и связями
предшествования. Расписание строится схемой Serial SGS: работы
упорядочиваются по правилу приоритезации и размещаются на самое раннее
допустимое время. Перебираются штатные эвристики (SLK, FREE, LST, LFT,
LSTLFT, GRPW, LPT, MIS, GRD, GRWC, GCRWC, ROT) и пакет случайных порядков;
итог — лучшее расписание по критерию минимума длительности проекта.
Лучшее решение «натянуто» на календарь 8 ч/день, 40 ч/неделю (пн–пт).

Запуск: python schedule.py
"""

import csv
import random
from datetime import datetime, timedelta

# Специальности (типы неисчерпаемых ресурсов) и запасы
RESOURCES = {"Аналитик": 1, "Дизайнер": 1, "Backend": 1, "Frontend": 1, "QA": 1}

# (id, название, длительность ч, требования {специальность: кол-во}, предшественники)
TASKS = [
    ("P1",  "Уточнение требований и сценариев",        16, {"Аналитик": 1}, []),
    ("P2",  "Модель данных, схема БД",                 12, {"Backend": 1}, ["P1"]),
    ("P3",  "UX-прототипы основных экранов",           20, {"Дизайнер": 1}, ["P1"]),
    ("P4",  "Дизайн-макеты",                           24, {"Дизайнер": 1}, ["P3"]),
    ("P5",  "Репозиторий, CI/CD",                       8, {"Backend": 1}, ["P1"]),
    ("P6",  "API аутентификации (UC-1, UC-2)",         16, {"Backend": 1}, ["P2", "P5"]),
    ("P7",  "API подписок и каталога (UC-3, UC-4, UC-6)", 24, {"Backend": 1}, ["P2"]),
    ("P8",  "Наполнение каталога сервисов",            12, {"Аналитик": 1}, ["P1"]),
    ("P9",  "Планировщик напоминаний (UC-7)",          20, {"Backend": 1}, ["P7"]),
    ("P10", "Каналы уведомлений (push/e-mail)",        16, {"Backend": 1}, ["P9"]),
    ("P11", "История платежей (UC-8)",                 12, {"Backend": 1}, ["P7"]),
    ("P12", "API аналитики расходов (UC-9)",           16, {"Backend": 1}, ["P11"]),
    ("P13", "Импорт из CSV-выписки (UC-10)",           20, {"Backend": 1}, ["P7"]),
    ("P14", "Уведомления об изменении цен (UC-11)",    12, {"Backend": 1}, ["P8", "P9"]),
    ("P15", "Экспорт данных CSV/PDF (UC-13)",          12, {"Backend": 1}, ["P7"]),
    ("P16", "API настроек профиля (UC-14)",             8, {"Backend": 1}, ["P6"]),
    ("P17", "Frontend: каркас и авторизация",          16, {"Frontend": 1}, ["P4", "P6"]),
    ("P18", "Frontend: список и календарь (UC-5)",     20, {"Frontend": 1}, ["P7", "P17"]),
    ("P19", "Frontend: формы подписки",                16, {"Frontend": 1}, ["P7", "P17"]),
    ("P20", "Frontend: аналитика и графики",           16, {"Frontend": 1}, ["P12", "P18"]),
    ("P21", "Frontend: настройки и профиль",            8, {"Frontend": 1}, ["P16", "P17"]),
    ("P22", "Интеграционное тестирование",             24, {"QA": 1},
     ["P10", "P13", "P14", "P15", "P19", "P20", "P21"]),
    ("P23", "Исправление дефектов",                    16, {"Backend": 1, "Frontend": 1}, ["P22"]),
    ("P24", "Релизная подготовка и деплой",             8, {"Backend": 1}, ["P23"]),
]

RANDOM_ORDERS = 200
START_DATE = datetime(2026, 12, 8)  # вторник
HOURS_PER_DAY = 8

TASK = {t[0]: t for t in TASKS}
DUR = {t[0]: t[2] for t in TASKS}
REQ = {t[0]: t[3] for t in TASKS}
PRED = {t[0]: t[4] for t in TASKS}
SUCC = {t[0]: [u[0] for u in TASKS if t[0] in u[4]] for t in TASKS}


def cpm():
    """Критический путь без ресурсных ограничений: ES/EF/LS/LF и резервы."""
    es, ef = {}, {}
    order = topo_order()
    for j in order:
        es[j] = max((ef[p] for p in PRED[j]), default=0)
        ef[j] = es[j] + DUR[j]
    horizon = max(ef.values())
    ls, lf = {}, {}
    for j in reversed(order):
        lf[j] = min((ls[s] for s in SUCC[j]), default=horizon)
        ls[j] = lf[j] - DUR[j]
    total_slack = {j: ls[j] - es[j] for j in TASK}
    free_slack = {j: min((es[s] for s in SUCC[j]), default=horizon) - ef[j]
                  for j in TASK}
    return es, ef, ls, lf, total_slack, free_slack, horizon


def topo_order():
    done, order = set(), []
    while len(order) < len(TASKS):
        for j in TASK:
            if j not in done and all(p in done for p in PRED[j]):
                done.add(j)
                order.append(j)
    return order


ES, EF, LS, LF, SLACK, FREE, CPM_HORIZON = cpm()


def priority_values(rule):
    """Значение приоритета для каждой работы (меньше = раньше), если не random."""
    rsum = {j: sum(REQ[j].values()) for j in TASK}
    if rule == "SLK":     return {j: SLACK[j] for j in TASK}
    if rule == "FREE":    return {j: FREE[j] for j in TASK}
    if rule == "LST":     return {j: LS[j] for j in TASK}
    if rule == "LFT":     return {j: LF[j] for j in TASK}
    if rule == "LSTLFT":  return {j: LS[j] + LF[j] for j in TASK}
    if rule == "GRPW":    return {j: -(DUR[j] + sum(DUR[s] for s in SUCC[j])) for j in TASK}
    if rule == "LPT":     return {j: -DUR[j] for j in TASK}
    if rule == "MIS":     return {j: -len(SUCC[j]) for j in TASK}
    if rule == "GRD":     return {j: -(DUR[j] * rsum[j]) for j in TASK}
    if rule == "GRWC":    return {j: -(DUR[j] * rsum[j]) for j in TASK}
    if rule == "GCRWC":
        return {j: -(DUR[j] * rsum[j]
                     + sum(DUR[s] * rsum[s] for s in SUCC[j])) for j in TASK}
    if rule == "ROT":
        return {j: -(sum(REQ[j].get(l, 0) / RESOURCES[l] for l in RESOURCES)
                     / DUR[j]) for j in TASK}
    raise ValueError(rule)


def serial_sgs(priority):
    """Serial SGS: на каждом шаге среди работ, чьи предшественники уже
    размещены, выбирается работа с наивысшим приоритетом и размещается на
    самое раннее время, допустимое по предшествованию и ресурсам."""
    start, finish = {}, {}
    # usage[resource] = список занятых интервалов (begin, end, кол-во)
    usage = {l: [] for l in RESOURCES}

    def earliest(j):
        t = max((finish[p] for p in PRED[j]), default=0)
        while True:
            ok_at = t
            for l, need in REQ[j].items():
                # проверяем [t, t+dur) с учётом занятых интервалов
                while True:
                    overlap_end = t + DUR[j]
                    # события внутри интервала
                    points = sorted({t, overlap_end} |
                                    {b for b, e, _ in usage[l] if t < b < overlap_end} |
                                    {e for b, e, _ in usage[l] if t < e < overlap_end})
                    conflict = False
                    for a, b in zip(points, points[1:]):
                        used = sum(q for bb, ee, q in usage[l] if bb < b and ee > a)
                        if used + need > RESOURCES[l]:
                            t = min(e for bb, e, q in usage[l] if bb < b and e > a)
                            conflict = True
                            break
                    if not conflict:
                        break
            if ok_at == t:
                return t

    remaining = set(TASK)
    while remaining:
        ready = [j for j in remaining if all(p in finish for p in PRED[j])]
        j = min(ready, key=lambda x: (priority[x], x))
        remaining.remove(j)
        t = earliest(j)
        start[j] = t
        finish[j] = t + DUR[j]
        for l, need in REQ[j].items():
            usage[l].append((t, t + DUR[j], need))
    return start, finish, max(finish.values())


def to_calendar(start_h, finish_h):
    """Перевод рабочих часов в даты: 8 ч/день, пн–пт, с START_DATE."""

    def add_hours(t0, hours):
        dt = t0
        while True:
            if dt.weekday() < 5:
                break
            dt += timedelta(days=1)
            dt = dt.replace(hour=9, minute=0)
        left = hours
        while left > 0:
            if dt.weekday() >= 5:
                dt += timedelta(days=1)
                dt = dt.replace(hour=9, minute=0)
                continue
            dt += timedelta(hours=min(left, HOURS_PER_DAY))
            left -= HOURS_PER_DAY
            if left > 0:
                dt += timedelta(days=1)
                dt = dt.replace(hour=9, minute=0)
        return dt

    base = START_DATE.replace(hour=9, minute=0)
    return {j: (add_hours(base, s), add_hours(base, f))
            for j, (s, f) in {k: (start_h[k], finish_h[k]) for k in start_h}.items()}


def main():
    rules = ["SLK", "FREE", "LST", "LFT", "LSTLFT", "GRPW", "LPT", "MIS",
             "GRD", "GRWC", "GCRWC", "ROT"]
    results = {}
    for rule in rules:
        s, f, mk = serial_sgs(priority_values(rule))
        results[rule] = (mk, s, f)

    rng = random.Random(42)
    best_rand = None
    for _ in range(RANDOM_ORDERS):
        prio = {j: rng.random() for j in TASK}
        # сохраняем допустимость: сортируем по топологии с приоритетом
        s, f, mk = serial_sgs(prio)
        if best_rand is None or mk < best_rand[0]:
            best_rand = (mk, s, f)
    results["RANDOM (лучший из 200)"] = best_rand

    print(f"Критический путь без ресурсов: {CPM_HORIZON} ч\n")
    print(f"{'Правило':22s} Длительность, ч")
    for rule, (mk, _, _) in sorted(results.items(), key=lambda kv: kv[1][0]):
        print(f"{rule:22s} {mk:8.0f}")

    best_rule, (mk, s, f) = min(results.items(), key=lambda kv: kv[1][0])
    print(f"\nЛучшее решение: {best_rule}, длительность {mk:.0f} ч "
          f"({mk / HOURS_PER_DAY:.1f} раб. дней)")

    cal = to_calendar(s, f)
    rows = []
    for j in topo_order():
        b, e = cal[j]
        rows.append((j, TASK[j][1], DUR[j], ",".join(PRED[j]) or "—",
                     b.strftime("%d.%m"), e.strftime("%d.%m")))
    with open("schedule.csv", "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["Задача", "Название", "Длительность, ч",
                    "Предшественники", "Начало", "Окончание"])
        w.writerows(rows)

    print(f"\nКалендарный план (старт {START_DATE:%d.%m.%Y}, 8 ч/день, пн–пт):")
    for r in rows:
        print(f"  {r[0]:4s} {r[4]} – {r[5]}  {r[1]}")
    print("\nПлан сохранён в schedule.csv")


if __name__ == "__main__":
    main()
