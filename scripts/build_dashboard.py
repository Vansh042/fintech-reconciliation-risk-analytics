import csv
from pathlib import Path
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

BASE_DIR = Path(__file__).resolve().parent.parent
PROC_DIR = BASE_DIR / "data" / "processed"
OUT_PATH = BASE_DIR / "dashboard" / "fintech_kpi_dashboard.xlsx"
OUT_PATH.parent.mkdir(parents=True, exist_ok=True)

# Styling palette (Corporate Navy & Slate)
NAVY = "1B365D"
SLATE = "334E68"
LIGHT_BG = "F0F4F8"
WHITE = "FFFFFF"
ACCENT_RED = "FCE8E6"
ACCENT_GREEN = "E6F4EA"
BORDER_GRAY = "D9E2EC"

THIN_BORDER = Border(
    left=Side(style="thin", color=BORDER_GRAY),
    right=Side(style="thin", color=BORDER_GRAY),
    top=Side(style="thin", color=BORDER_GRAY),
    bottom=Side(style="thin", color=BORDER_GRAY),
)


def read_csv(filename: str):
    with open(PROC_DIR / filename, mode="r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def to_num(val):
    if val is None or val == "":
        return None
    try:
        if "." in str(val):
            return float(val)
        return int(val)
    except ValueError:
        return val


def style_header_row(ws, row_idx, max_col, fill_color=NAVY):
    fill = PatternFill("solid", fgColor=fill_color)
    font = Font(name="Calibri", size=10, bold=True, color=WHITE)
    for c in range(1, max_col + 1):
        cell = ws.cell(row=row_idx, column=c)
        cell.fill = fill
        cell.font = font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER
    ws.row_dimensions[row_idx].height = 24


def autofit_columns(ws, min_width=12, max_width=28):
    for col in ws.columns:
        col_letter = get_column_letter(col[0].column)
        max_len = 0
        for cell in col:
            if cell.value is not None:
                val_str = str(cell.value)
                if not val_str.startswith("="):
                    max_len = max(max_len, len(val_str))
        ws.column_dimensions[col_letter].width = max(min_width, min(max_len + 4, max_width))


def write_table_sheet(wb, title, rows, currency_cols=None, pct_cols=None):
    ws = wb.create_sheet(title=title)
    ws.views.sheetView[0].showGridLines = True
    currency_cols = set(currency_cols or [])
    pct_cols = set(pct_cols or [])

    if not rows:
        ws["A1"] = "No records found."
        return ws

    headers = list(rows[0].keys())
    ws.append([h.replace("_", " ").title() for h in headers])
    style_header_row(ws, 1, len(headers))

    for r_idx, row in enumerate(rows, start=2):
        for c_idx, key in enumerate(headers, start=1):
            val = to_num(row[key])
            cell = ws.cell(row=r_idx, column=c_idx, value=val)
            cell.font = Font(name="Calibri", size=10)
            cell.border = THIN_BORDER
            if key in currency_cols and isinstance(val, (int, float)):
                cell.number_format = "₹#,##0.00"
            elif key in pct_cols and isinstance(val, (int, float)):
                cell.number_format = '0.00"%"'

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{len(rows) + 1}"
    autofit_columns(ws)
    return ws


def build_dashboard():
    recon_summary = read_csv("vw_reconciliation_summary.csv")
    recon_detail = read_csv("vw_reconciliation_detail.csv")
    dpd_summary = read_csv("vw_dpd_bucket_summary.csv")
    par_segment = read_csv("vw_par_by_segment.csv")
    loan_dpd = read_csv("vw_loan_dpd_status.csv")

    wb = Workbook()
    ws = wb.active
    ws.title = "Executive_Summary"
    ws.views.sheetView[0].showGridLines = False

    # Title Banner
    ws.merge_cells("A1:I1")
    ws["A1"] = "FINTECH PAYMENT RECONCILIATION & CREDIT RISK DASHBOARD"
    ws["A1"].font = Font(name="Calibri", size=16, bold=True, color=WHITE)
    ws["A1"].fill = PatternFill("solid", fgColor=NAVY)
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 36

    ws.merge_cells("A2:I2")
    ws["A2"] = "As-of Date: 2026-11-30  |  Source: SQLite Analytics Layer (5-Table Relational Model)"
    ws["A2"].font = Font(name="Calibri", size=10, italic=True, color=SLATE)
    ws["A2"].fill = PatternFill("solid", fgColor=LIGHT_BG)
    ws["A2"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 20

    # --- Compute Headline KPIs ---
    total_loans = sum(int(r["loan_count"]) for r in dpd_summary)
    total_outstanding = sum(float(r["total_outstanding"]) for r in dpd_summary)
    par30_exposure = sum(float(r["par30_exposure"]) for r in par_segment)
    par30_pct = (par30_exposure / total_outstanding * 100) if total_outstanding else 0

    total_txns = sum(int(r["txn_count"]) for r in recon_summary)
    matched_txns = sum(int(r["txn_count"]) for r in recon_summary if r["recon_status"] == "MATCHED")
    match_rate = (matched_txns / total_txns * 100) if total_txns else 0
    total_variance = sum(float(r["total_abs_variance"]) for r in recon_summary)

    kpis = [
        ("A", "B", "TOTAL LOANS", total_loans, "#,##0"),
        ("C", "D", "OUTSTANDING PORTFOLIO", total_outstanding, "₹#,##0"),
        ("E", "E", "PAR 30 (%)", par30_pct / 100, "0.00%"),
        ("F", "G", "RECON MATCH RATE", match_rate / 100, "0.00%"),
        ("H", "I", "UNRECONCILED VARIANCE", total_variance, "₹#,##0"),
    ]

    ws.row_dimensions[4].height = 18
    ws.row_dimensions[5].height = 28
    for c1, c2, label, value, num_fmt in kpis:
        ws.merge_cells(f"{c1}4:{c2}4")
        ws.merge_cells(f"{c1}5:{c2}5")

        lbl_cell = ws[f"{c1}4"]
        lbl_cell.value = label
        lbl_cell.font = Font(name="Calibri", size=9, bold=True, color=SLATE)
        lbl_cell.fill = PatternFill("solid", fgColor=LIGHT_BG)
        lbl_cell.alignment = Alignment(horizontal="center", vertical="center")

        val_cell = ws[f"{c1}5"]
        val_cell.value = value
        val_cell.font = Font(name="Calibri", size=14, bold=True, color=NAVY)
        val_cell.fill = PatternFill("solid", fgColor=WHITE)
        val_cell.number_format = num_fmt
        val_cell.alignment = Alignment(horizontal="center", vertical="center")

        for col_idx in range(ws[f"{c1}4"].column, ws[f"{c2}4"].column + 1):
            ws.cell(row=4, column=col_idx).border = THIN_BORDER
            ws.cell(row=5, column=col_idx).border = THIN_BORDER

    # --- Section 1: Payment Reconciliation Summary Table ---
    ws["A7"] = "1. PAYMENT RECONCILIATION SUMMARY"
    ws["A7"].font = Font(name="Calibri", size=11, bold=True, color=NAVY)

    recon_headers = ["Recon Status", "Txn Count", "% of Total", "Ledger Amount", "Settled Gross", "Abs Variance", "Avg Lag (Days)"]
    for idx, h in enumerate(recon_headers, start=1):
        ws.cell(row=8, column=idx, value=h)
    style_header_row(ws, 8, len(recon_headers))

    recon_start = 9
    for offset, r in enumerate(recon_summary):
        row_num = recon_start + offset
        vals = [
            r["recon_status"],
            int(r["txn_count"]),
            float(r["pct_of_total"]) / 100,
            float(r["total_ledger_amount"]),
            float(r["total_settled_gross"]),
            float(r["total_abs_variance"]),
            to_num(r["avg_lag_days"]),
        ]
        fmts = [None, "#,##0", "0.00%", "₹#,##0.00", "₹#,##0.00", "₹#,##0.00", "0.00"]
        for c_idx, (v, fmt) in enumerate(zip(vals, fmts), start=1):
            cell = ws.cell(row=row_num, column=c_idx, value=v)
            cell.font = Font(name="Calibri", size=10)
            cell.border = THIN_BORDER
            if fmt and v is not None:
                cell.number_format = fmt
            if r["recon_status"] == "MATCHED":
                cell.fill = PatternFill("solid", fgColor=ACCENT_GREEN)
            elif r["recon_status"] in ("MISSING_SETTLEMENT", "DUPLICATE_SETTLEMENT", "AMOUNT_MISMATCH"):
                cell.fill = PatternFill("solid", fgColor=ACCENT_RED)

    recon_end = recon_start + len(recon_summary) - 1

    # --- Section 2: DPD Bucket Summary Table ---
    dpd_title_row = recon_end + 3
    ws.cell(row=dpd_title_row, column=1, value="2. LOAN PORTFOLIO BY DPD BUCKET").font = Font(
        name="Calibri", size=11, bold=True, color=NAVY
    )
    dpd_header_row = dpd_title_row + 1
    dpd_headers = ["DPD Bucket", "Loan Count", "% of Loans", "Total Disbursed", "Total Outstanding", "Total Overdue"]
    for idx, h in enumerate(dpd_headers, start=1):
        ws.cell(row=dpd_header_row, column=idx, value=h)
    style_header_row(ws, dpd_header_row, len(dpd_headers))

    dpd_start = dpd_header_row + 1
    for offset, r in enumerate(dpd_summary):
        row_num = dpd_start + offset
        vals = [
            r["dpd_bucket"],
            int(r["loan_count"]),
            float(r["pct_loans"]) / 100,
            float(r["total_disbursed"]),
            float(r["total_outstanding"]),
            float(r["total_overdue"]),
        ]
        fmts = [None, "#,##0", "0.00%", "₹#,##0.00", "₹#,##0.00", "₹#,##0.00"]
        for c_idx, (v, fmt) in enumerate(zip(vals, fmts), start=1):
            cell = ws.cell(row=row_num, column=c_idx, value=v)
            cell.font = Font(name="Calibri", size=10)
            cell.border = THIN_BORDER
            if fmt:
                cell.number_format = fmt

    dpd_end = dpd_start + len(dpd_summary) - 1

    # --- Section 3: Top Risk Segments (PAR 30) ---
    par_title_row = dpd_end + 3
    ws.cell(row=par_title_row, column=1, value="3. CREDIT RISK BY SEGMENT (PAR 30 & PAR 90)").font = Font(
        name="Calibri", size=11, bold=True, color=NAVY
    )
    par_header_row = par_title_row + 1
    par_headers = ["Credit Band", "Channel", "Loans", "Outstanding", "PAR 30 Exposure", "PAR 30 %", "PAR 90 %"]
    for idx, h in enumerate(par_headers, start=1):
        ws.cell(row=par_header_row, column=idx, value=h)
    style_header_row(ws, par_header_row, len(par_headers))

    par_start = par_header_row + 1
    for offset, r in enumerate(par_segment):
        row_num = par_start + offset
        vals = [
            r["credit_score_band"],
            r["acquisition_channel"],
            int(r["total_loans"]),
            float(r["total_outstanding"]),
            float(r["par30_exposure"]),
            float(r["par30_pct"]) / 100,
            float(r["par90_pct"]) / 100,
        ]
        fmts = [None, None, "#,##0", "₹#,##0.00", "₹#,##0.00", "0.00%", "0.00%"]
        for c_idx, (v, fmt) in enumerate(zip(vals, fmts), start=1):
            cell = ws.cell(row=row_num, column=c_idx, value=v)
            cell.font = Font(name="Calibri", size=10)
            cell.border = THIN_BORDER
            if fmt:
                cell.number_format = fmt

    par_end = par_start + len(par_segment) - 1

    # Color scale on PAR 30 % column (F)
    ws.conditional_formatting.add(
        f"F{par_start}:F{par_end}",
        ColorScaleRule(start_type="min", start_color="E6F4EA", mid_type="percentile", mid_value=50, mid_color="FEF7E0", end_type="max", end_color="FAD2CF"),
    )

    # --- Embedded Charts ---
    # Chart 1: Reconciliation Transaction Count by Status
    chart1 = BarChart()
    chart1.type = "col"
    chart1.style = 10
    chart1.title = "Transactions by Reconciliation Status"
    chart1.y_axis.title = "Txn Count"
    chart1.legend = None
    data_ref1 = Reference(ws, min_col=2, min_row=8, max_row=recon_end)
    cats_ref1 = Reference(ws, min_col=1, min_row=recon_start, max_row=recon_end)
    chart1.add_data(data_ref1, titles_from_data=True)
    chart1.set_categories(cats_ref1)
    chart1.width = 16
    chart1.height = 9
    ws.add_chart(chart1, "I7")

    # Chart 2: Outstanding Balance by DPD Bucket
    chart2 = BarChart()
    chart2.type = "col"
    chart2.style = 11
    chart2.title = "Outstanding Portfolio by DPD Bucket (₹)"
    chart2.y_axis.title = "Outstanding (₹)"
    chart2.legend = None
    data_ref2 = Reference(ws, min_col=5, min_row=dpd_header_row, max_row=dpd_end)
    cats_ref2 = Reference(ws, min_col=1, min_row=dpd_start, max_row=dpd_end)
    chart2.add_data(data_ref2, titles_from_data=True)
    chart2.set_categories(cats_ref2)
    chart2.width = 16
    chart2.height = 9
    ws.add_chart(chart2, f"I{dpd_title_row}")

    autofit_columns(ws, min_width=13, max_width=24)

    # --- Supporting Data Tabs ---
    exceptions_only = [r for r in recon_detail if r["recon_status"] != "MATCHED"]
    write_table_sheet(
        wb,
        "Recon_Exceptions",
        exceptions_only,
        currency_cols=["ledger_amount", "settled_gross_amount", "gateway_fee", "net_settled_amount", "gross_variance"],
    )
    write_table_sheet(
        wb,
        "Loan_DPD_Portfolio",
        loan_dpd,
        currency_cols=["principal_amount", "outstanding_balance", "overdue_amount"],
    )
    write_table_sheet(
        wb,
        "PAR_By_Segment",
        par_segment,
        currency_cols=["total_outstanding", "par30_exposure", "par90_exposure"],
        pct_cols=["par30_pct", "par90_pct"],
    )

    wb.save(OUT_PATH)
    print(f"Executive Excel dashboard created: {OUT_PATH}")
    print(f"  Exceptions logged on Recon_Exceptions tab: {len(exceptions_only):,}")


if __name__ == "__main__":
    build_dashboard()