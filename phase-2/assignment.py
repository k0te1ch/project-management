"""Фаза 2: распределение работы фазы 3 (задача о назначениях).

Решаем задачу назначения задач фазы 3 двум участникам команды.
Целевая функция: минимум суммарной «эффективной» трудоёмкости
    sum_{j,i} x[j,i] * t[j] * (1 - alpha * p[j,i]),
где t[j] — ожидаемая трудоёмкость задачи j (из трёхточечной оценки по PERT),
    p[j,i] — оценка предпочтительности задачи j для участника i (0..1),
    alpha — вес предпочтений (0..1); alpha = 0.5.

Ограничения:
  * каждая задача назначена ровно одному участнику;
  * баланс: у каждого участника не менее 3 задач;
  * суммарная трудоёмкость участника не превышает 60% от общей.

Решатель: HiGHS через Pyomo (APPSI интерфейс).
"""

import pyomo.environ as pe

# --- Декомпозиция работы фазы 3 на задачи ----------------------------------
# (id, название, трёхточечная оценка трудоёмкости в часах: опт/вер/пес)
TASKS = [
    ("T1", "Формулировка сценариев UC-1 – UC-7",            (2.0, 3.0, 4.5)),
    ("T2", "Формулировка сценариев UC-8 – UC-14",           (2.0, 3.0, 4.5)),
    ("T3", "Use case-диаграмма и сверка покрытия MVP",      (1.0, 1.5, 2.5)),
    ("T4", "Оценка проекта в COSMIC Function Points",       (2.5, 3.5, 5.0)),
    ("T5", "Оценка проекта в Use Case Points",              (2.0, 3.0, 4.0)),
    ("T6", "Коллективная экспертная оценка (покер, 2 раунда)", (1.5, 2.0, 3.0)),
    ("T7", "Агрегация оценок в оценку всего проекта",       (1.0, 1.5, 2.0)),
    ("T8", "Расчётная книга Excel (COSMIC, UCP, покер)",    (1.5, 2.5, 4.0)),
    ("T9", "Выводы: масштаб, состав команды, сроки, отсекаемые фичи", (1.5, 2.0, 3.0)),
    ("T10", "Отчёт фазы в Word, выкладка в репозиторий, задачи в YouTrack", (1.5, 2.0, 3.0)),
]

# Участники
MEMBERS = ["Савелий", "Екатерина"]

# Индивидуальные оценки предпочтительности задач (0..1) от каждого участника.
# Савелий — код и расчёты, Екатерина — аналитика и тексты.
PREF = {
    #            Савелий  Екатерина
    "T1":  (0.4, 0.9),
    "T2":  (0.4, 0.9),
    "T3":  (0.6, 0.7),
    "T4":  (0.8, 0.6),
    "T5":  (0.8, 0.6),
    "T6":  (0.6, 0.6),   # совместная активность
    "T7":  (0.7, 0.7),
    "T8":  (0.9, 0.4),
    "T9":  (0.5, 0.8),
    "T10": (0.6, 0.7),
}

ALPHA = 0.5  # вес предпочтений в целевой функции


def pert_expected(o, m, p):
    """Ожидаемая длительность по PERT."""
    return (o + 4 * m + p) / 6


def build_model():
    model = pe.ConcreteModel("phase2_assignment")
    model.J = pe.Set(initialize=[t[0] for t in TASKS])
    model.I = pe.Set(initialize=MEMBERS)

    effort = {t[0]: pert_expected(*t[2]) for t in TASKS}
    model.effort = pe.Param(model.J, initialize=effort)
    pref = {t[0]: dict(zip(MEMBERS, PREF[t[0]])) for t in TASKS}
    model.pref = pe.Param(model.J, model.I, initialize=lambda m, j, i: pref[j][i])

    model.x = pe.Var(model.J, model.I, domain=pe.Binary)

    # Целевая функция: эффективная трудоёмкость с учётом предпочтений
    model.obj = pe.Objective(
        expr=sum(model.x[j, i] * model.effort[j] * (1 - ALPHA * model.pref[j, i])
                 for j in model.J for i in model.I),
        sense=pe.minimize,
    )

    # Каждая задача назначена ровно одному участнику
    model.assign = pe.Constraint(
        model.J, rule=lambda m, j: sum(m.x[j, i] for i in m.I) == 1
    )

    # Баланс: у каждого участника минимум 3 задачи
    model.balance = pe.Constraint(
        model.I, rule=lambda m, i: sum(m.x[j, i] for j in m.J) >= 3
    )

    # Загрузка участника не выше 60% общей трудоёмкости
    total = sum(effort.values())
    model.load_limit = pe.Constraint(
        model.I,
        rule=lambda m, i: sum(m.x[j, i] * m.effort[j] for j in m.J) <= 0.6 * total,
    )
    return model, effort


def main():
    model, effort = build_model()
    solver = pe.SolverFactory("appsi_highs")
    result = solver.solve(model)
    print("Статус:", result.solver.termination_condition)

    print("\nТрёхточечные оценки и ожидаемая трудоёмкость (PERT):")
    for tid, name, (o, m, p) in TASKS:
        print(f"  {tid:4s} {name:60s} ({o}/{m}/{p}) -> {effort[tid]:.2f} ч")

    print(f"\nИтого трудоёмкость фазы 3: {sum(effort.values()):.2f} ч")
    print("\nОптимальное распределение:")
    loads = {i: 0.0 for i in MEMBERS}
    for j in model.J:
        for i in model.I:
            if pe.value(model.x[j, i]) > 0.5:
                loads[i] += effort[j]
                name = next(t[1] for t in TASKS if t[0] == j)
                print(f"  {j:4s} -> {i:10s} {name}")
    print("\nЗагрузка:")
    for i in MEMBERS:
        print(f"  {i:10s} {loads[i]:.2f} ч ({loads[i]/sum(effort.values())*100:.0f}%)")
    print(f"\nЦелевая функция: {pe.value(model.obj):.3f}")


if __name__ == "__main__":
    main()
