"""Собирает расчётную книгу Excel фазы 3 из данных cosmic_ucp.py.

Запуск из папки phase-3: python build_xlsx.py
"""

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from cosmic_ucp import (ACTORS, ACTOR_WEIGHT, COSMIC, EF, HOURS_PER_SP,
                        HOURS_PER_UCP, POKER, TCF, UC_COMPLEXITY, UC_WEIGHT)

BOLD = Font(bold=True)


def sheet_table(ws, header, rows, start=1):
    for c, h in enumerate(header, 1):
        cell = ws.cell(start, c, h)
        cell.font = BOLD
    for r, row in enumerate(rows, start + 1):
        for c, v in enumerate(row, 1):
            ws.cell(r, c, v)
    for c in range(1, len(header) + 1):
        width = max(len(str(ws.cell(r, c).value or "")) for r in range(start, start + 1 + len(rows)))
        ws.column_dimensions[get_column_letter(c)].width = min(width + 2, 60)
    return start + 1 + len(rows)


def main():
    wb = Workbook()

    ws = wb.active
    ws.title = "COSMIC"
    n = sheet_table(ws, ["Use case", "Название", "Entry", "eXit", "Read", "Write", "CFP"],
                    [(uc, name, e, x, r, w, e + x + r + w) for uc, name, e, x, r, w in COSMIC])
    ws.cell(n, 1, "Итого").font = BOLD
    total = sum(e + x + r + w for _, _, e, x, r, w in COSMIC)
    c = ws.cell(n, 7, total)
    c.font = BOLD

    ws = wb.create_sheet("UCP")
    n = sheet_table(ws, ["Актор", "Сложность", "Вес"],
                    [(a, c, ACTOR_WEIGHT[c]) for a, c in ACTORS])
    uaw = sum(ACTOR_WEIGHT[c] for _, c in ACTORS)
    ws.cell(n, 1, "UAW").font = BOLD
    ws.cell(n, 3, uaw).font = BOLD
    n += 2
    n = sheet_table(ws, ["Use case", "Сложность", "Вес"],
                    [(uc, c, UC_WEIGHT[c]) for uc, c in UC_COMPLEXITY.items()], start=n)
    uucw = sum(UC_WEIGHT[c] for c in UC_COMPLEXITY.values())
    ws.cell(n, 1, "UUCW").font = BOLD
    ws.cell(n, 3, uucw).font = BOLD
    n += 2
    n = sheet_table(ws, ["Фактор", "Описание", "Вес", "Оценка", "Вклад"],
                    [(f, d, w, v, w * v) for f, d, w, v in TCF], start=n)
    tcf_sum = sum(w * v for _, _, w, v in TCF)
    tcf = 0.6 + 0.01 * tcf_sum
    ws.cell(n, 1, f"TCF = 0.6 + 0.01×{tcf_sum}").font = BOLD
    ws.cell(n, 5, round(tcf, 2)).font = BOLD
    n += 2
    n = sheet_table(ws, ["Фактор", "Описание", "Вес", "Оценка", "Вклад"],
                    [(f, d, w, v, w * v) for f, d, w, v in EF], start=n)
    ef_sum = sum(w * v for _, _, w, v in EF)
    ef = 1.4 - 0.03 * ef_sum
    ws.cell(n, 1, f"EF = 1.4 − 0.03×{ef_sum}").font = BOLD
    ws.cell(n, 5, round(ef, 2)).font = BOLD
    n += 2
    ucp = (uaw + uucw) * tcf * ef
    for label, val in [("UUCP", uaw + uucw), ("UCP", round(ucp, 1)),
                       ("Трудоёмкость, ч", round(ucp * HOURS_PER_UCP))]:
        ws.cell(n, 1, label).font = BOLD
        ws.cell(n, 2, val).font = BOLD
        n += 1

    ws = wb.create_sheet("Покер")
    n = sheet_table(ws, ["Use case", "Раунд 1: Савелий", "Раунд 1: Екатерина", "Согласовано"],
                    [(uc, a, b, s) for uc, (a, b), s in POKER])
    total_sp = sum(s for _, _, s in POKER)
    ws.cell(n, 1, "Итого, SP").font = BOLD
    ws.cell(n, 4, total_sp).font = BOLD
    ws.cell(n + 1, 1, f"Трудоёмкость, ч (1 SP ≈ {HOURS_PER_SP} ч)").font = BOLD
    ws.cell(n + 1, 4, total_sp * HOURS_PER_SP).font = BOLD

    ws = wb.create_sheet("Итог")
    sheet_table(ws, ["Метод", "Результат", "Трудоёмкость, ч"],
                [("COSMIC FP", f"{total} CFP", round(total * 2.5)),
                 ("Use Case Points", f"{round(ucp, 1)} UCP", round(ucp * HOURS_PER_UCP)),
                 ("Покер планирования", f"{total_sp} SP", total_sp * HOURS_PER_SP)])

    wb.save("Оценка проекта.xlsx")
    print("собрана книга Оценка проекта.xlsx")


if __name__ == "__main__":
    main()
