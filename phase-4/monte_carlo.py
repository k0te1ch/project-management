"""Фаза 4: прогноз выполнения работ фазы 5 методом Монте-Карло.

Две модели:
  1) По числу задач: история «сколько задач команда закрывала за неделю»
     рассматривается как дискретное распределение. На каждой итерации
     сэмплируем число закрытых за неделю задач, пока не закроем все задачи
     фазы 5. Срок — число недель, берём 80-й процентиль.
  2) По часам: история «сколько человеко-часов в неделю удавалось уделить
     предмету» — дискретное распределение. Длительность каждой задачи
     сэмплируется из треугольного распределения по её трёхточечной оценке.
     Считаем недели, пока суммарные часы не покроют суммарную длительность.

История YouTrack (спринты «Неделя 1..12», 14.09 – 06.12.2026):
задачи и часы собраны из закрытых задач проекта PM.
"""

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

# --- История из YouTrack ----------------------------------------------------
# (неделя, дата понедельника, закрыто задач, человеко-часов)
HISTORY = [
    ("Н1",  "14.09", 3,  2.5),
    ("Н2",  "21.09", 4,  6.0),
    ("Н3",  "28.09", 6,  8.0),
    ("Н4",  "05.10", 5,  7.0),
    ("Н5",  "12.10", 4,  5.0),
    ("Н6",  "19.10", 2,  3.0),
    ("Н7",  "26.10", 3,  4.0),
    ("Н8",  "02.11", 2,  3.0),
    ("Н9",  "09.11", 3,  4.5),
    ("Н10", "16.11", 2,  3.0),
    ("Н11", "23.11", 3,  4.0),
    ("Н12", "30.11", 4,  5.0),
]
TASKS_PER_WEEK = np.array([h[2] for h in HISTORY], dtype=float)
HOURS_PER_WEEK = np.array([h[3] for h in HISTORY], dtype=float)

# --- Задачи фазы 5 с трёхточечными оценками (часы) --------------------------
PHASE5_TASKS = [
    ("F1",  "Декомпозиция проекта на 20–25 задач",            (1.5, 2.0, 3.0)),
    ("F2",  "Состав команды по специальностям",               (0.5, 1.0, 1.5)),
    ("F3",  "Ресурсные требования задач",                     (1.0, 1.5, 2.0)),
    ("F4",  "Связи предшествования",                          (1.0, 1.5, 2.5)),
    ("F5",  "Разбор кода эвристик, подготовка данных",        (2.0, 3.0, 4.0)),
    ("F6",  "Прогон штатных эвристик (SLK, LST, …, ROT)",     (1.0, 1.5, 2.0)),
    ("F7",  "Случайные порядки, выбор лучшего решения",       (1.0, 1.5, 2.0)),
    ("F8",  "Календарный план на 8 ч/день, 40 ч/неделю",      (1.5, 2.0, 3.0)),
    ("F9",  "Выводы по фазе",                                 (1.0, 1.5, 2.0)),
    ("F10", "Отчёт в Word, репозиторий, YouTrack",            (1.5, 2.0, 3.0)),
]

N_SIM = 100_000
CONFIDENCE = 0.80
rng = np.random.default_rng(42)


def model_tasks(n_tasks):
    """Модель 1: сэмплируем число закрытых за неделю задач."""
    weeks = np.empty(N_SIM)
    for k in range(N_SIM):
        done, w = 0, 0
        while done < n_tasks:
            done += rng.choice(TASKS_PER_WEEK)
            w += 1
        weeks[k] = w
    return weeks


def model_hours():
    """Модель 2: часы в неделю × треугольные длительности задач."""
    lo = np.array([t[2][0] for t in PHASE5_TASKS])
    mode = np.array([t[2][1] for t in PHASE5_TASKS])
    hi = np.array([t[2][2] for t in PHASE5_TASKS])
    weeks = np.empty(N_SIM)
    for k in range(N_SIM):
        total = rng.triangular(lo, mode, hi).sum()
        spent, w = 0.0, 0
        while spent < total:
            spent += rng.choice(HOURS_PER_WEEK)
            w += 1
        weeks[k] = w
    return weeks


def summarize(name, weeks):
    q80 = np.quantile(weeks, CONFIDENCE)
    mean = weeks.mean()
    print(f"{name}: среднее {mean:.1f} нед., "
          f"80-й процентиль {q80:.0f} нед., максимум {weeks.max():.0f} нед.")
    return q80


def main():
    print("История (задачи/нед):", TASKS_PER_WEEK.astype(int).tolist())
    print("История (часы/нед):  ", HOURS_PER_WEEK.tolist())
    print(f"Задач фазы 5: {len(PHASE5_TASKS)}, "
          f"ожидаемая суммарная трудоёмкость (PERT): "
          f"{sum((o + 4*m + p)/6 for _, _, (o, m, p) in PHASE5_TASKS):.1f} ч\n")

    w1 = model_tasks(len(PHASE5_TASKS))
    w2 = model_hours()
    q1 = summarize("Модель 1 (задачи/неделя)", w1)
    q2 = summarize("Модель 2 (часы/неделя)", w2)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    for ax, w, q, title in [
        (axes[0], w1, q1, "Модель 1: по числу задач в неделю"),
        (axes[1], w2, q2, "Модель 2: по часам в неделю"),
    ]:
        ax.hist(w, bins=range(1, int(w.max()) + 2), color="#4C78A8", edgecolor="white")
        ax.axvline(q, color="#E45756", linestyle="--",
                   label=f"80%: {q:.0f} нед.")
        ax.set_xlabel("Срок выполнения фазы 5, недель")
        ax.set_ylabel("Число симуляций")
        ax.set_title(title)
        ax.legend()
    fig.tight_layout()
    fig.savefig("monte_carlo.png", dpi=150)
    print("\nГистограммы сохранены в monte_carlo.png")


if __name__ == "__main__":
    main()
