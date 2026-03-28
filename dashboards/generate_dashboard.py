"""
Sales Performance Dashboard Generator
=======================================

Generates a multi-sheet Excel workbook with formulas, conditional formatting,
and structured data ready for pivot charts.

Author: CASHMO Portfolio Sample
"""

import random
from datetime import datetime, timedelta

try:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side, numbers
    from openpyxl.formatting.rule import CellIsRule, DataBarRule
    from openpyxl.utils import get_column_letter
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False

# ─── Configuration ───────────────────────────────────────────────
SEED = 42
NUM_TRANSACTIONS = 200
OUTPUT_FILE = "sales_dashboard.xlsx"

REGIONS = ["North", "South", "East", "West"]
REPS = {
    "North": ["Alice Chen", "Bob Miller"],
    "South": ["Carol Davis", "Dan Wilson"],
    "East":  ["Eve Taylor", "Frank Moore"],
    "West":  ["Grace Kim", "Henry Clark"],
}
PRODUCTS = ["Enterprise Suite", "Pro License", "Starter Pack", "Add-On Module", "Support Plan", "Training"]
STATUSES = ["won", "won", "won", "lost", "pending"]  # weighted toward 'won'

MONTHLY_TARGETS = {
    "North": 45000, "South": 38000, "East": 42000, "West": 35000,
}

# ─── Data Generation ────────────────────────────────────────────

def generate_sales_data(n: int = NUM_TRANSACTIONS) -> list[dict]:
    """Generate realistic sales transaction data."""
    random.seed(SEED)
    data = []
    base_date = datetime(2024, 1, 1)

    for i in range(n):
        region = random.choice(REGIONS)
        rep = random.choice(REPS[region])
        product = random.choice(PRODUCTS)
        status = random.choice(STATUSES)

        # Amount varies by product
        base_amounts = {
            "Enterprise Suite": (8000, 3000),
            "Pro License": (2500, 800),
            "Starter Pack": (500, 200),
            "Add-On Module": (1200, 400),
            "Support Plan": (3000, 1000),
            "Training": (1500, 500),
        }
        mean, std = base_amounts[product]
        amount = max(100, random.gauss(mean, std))

        day_offset = random.randint(0, 179)  # 6 months
        date = base_date + timedelta(days=day_offset)

        data.append({
            "date": date,
            "rep": rep,
            "region": region,
            "product": product,
            "amount": round(amount, 2),
            "status": status,
            "deal_id": f"DEAL-{i+1:04d}",
        })

    return sorted(data, key=lambda x: x["date"])


# ─── Excel Generation ────────────────────────────────────────────

def create_dashboard():
    """Build the multi-sheet Excel dashboard."""
    if not HAS_OPENPYXL:
        print("openpyxl not installed. Generating CSV fallback instead.")
        _csv_fallback()
        return

    wb = Workbook()
    data = generate_sales_data()

    _create_raw_data_sheet(wb, data)
    _create_kpi_sheet(wb, data)
    _create_regional_sheet(wb, data)
    _create_rep_sheet(wb, data)

    # Remove default sheet if extra
    if "Sheet" in wb.sheetnames:
        del wb["Sheet"]

    wb.save(OUTPUT_FILE)
    print(f"✓ Dashboard saved to {OUTPUT_FILE}")


def _style_header(ws, row: int, max_col: int):
    """Apply header styling to a row."""
    header_fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)
    for col in range(1, max_col + 1):
        cell = ws.cell(row=row, column=col)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")


def _create_raw_data_sheet(wb: Workbook, data: list[dict]):
    """Sheet 1: Raw transaction data."""
    ws = wb.active
    ws.title = "Raw Data"

    headers = ["Date", "Deal ID", "Rep", "Region", "Product", "Amount", "Status", "Commission"]
    for col, header in enumerate(headers, 1):
        ws.cell(row=1, column=col, value=header)

    _style_header(ws, 1, len(headers))

    for i, row_data in enumerate(data, 2):
        ws.cell(row=i, column=1, value=row_data["date"]).number_format = "DD/MM/YYYY"
        ws.cell(row=i, column=2, value=row_data["deal_id"])
        ws.cell(row=i, column=3, value=row_data["rep"])
        ws.cell(row=i, column=4, value=row_data["region"])
        ws.cell(row=i, column=5, value=row_data["product"])
        ws.cell(row=i, column=6, value=row_data["amount"]).number_format = "£#,##0.00"
        ws.cell(row=i, column=7, value=row_data["status"])
        # Commission formula: 8% of amount if status is "won"
        ws.cell(row=i, column=8).value = f'=IF(G{i}="won",F{i}*0.08,0)'
        ws.cell(row=i, column=8).number_format = "£#,##0.00"

    # Auto-width columns
    for col in range(1, len(headers) + 1):
        ws.column_dimensions[get_column_letter(col)].width = 16


def _create_kpi_sheet(wb: Workbook, data: list[dict]):
    """Sheet 2: KPI summary with formulas and conditional formatting."""
    ws = wb.create_sheet("KPI Dashboard")
    n = len(data) + 1  # last data row in Raw Data

    # Title
    ws.merge_cells("A1:F1")
    title_cell = ws.cell(row=1, column=1, value="Sales Performance Dashboard")
    title_cell.font = Font(size=16, bold=True, color="1F4E79")
    ws.cell(row=2, column=1, value="Last Updated:").font = Font(italic=True, color="666666")
    ws.cell(row=2, column=2, value=datetime.now()).number_format = "DD/MM/YYYY HH:MM"

    # KPI Section
    kpi_start = 4
    kpis = [
        ("Total Revenue (Won)", f"=SUMIFS('Raw Data'!F2:F{n},'Raw Data'!G2:G{n},\"won\")"),
        ("Total Deals", f"=COUNTA('Raw Data'!B2:B{n})"),
        ("Win Rate", f'=COUNTIF(\'Raw Data\'!G2:G{n},"won")/COUNTA(\'Raw Data\'!G2:G{n})'),
        ("Average Deal Size", f"=AVERAGEIFS('Raw Data'!F2:F{n},'Raw Data'!G2:G{n},\"won\")"),
        ("Total Commission", f"=SUM('Raw Data'!H2:H{n})"),
        ("Largest Deal", f"=MAX('Raw Data'!F2:F{n})"),
    ]

    ws.cell(row=kpi_start, column=1, value="KPI").font = Font(bold=True, size=12)
    ws.cell(row=kpi_start, column=2, value="Value").font = Font(bold=True, size=12)
    _style_header(ws, kpi_start, 2)

    formats = ["£#,##0.00", "#,##0", "0.0%", "£#,##0.00", "£#,##0.00", "£#,##0.00"]

    for i, (label, formula) in enumerate(kpis):
        row = kpi_start + 1 + i
        ws.cell(row=row, column=1, value=label).font = Font(size=11)
        ws.cell(row=row, column=2, value=formula).number_format = formats[i]

    # Conditional formatting on win rate
    green_fill = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
    red_fill = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
    yellow_fill = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")

    win_rate_cell = f"B{kpi_start + 3}"
    ws.conditional_formatting.add(win_rate_cell, CellIsRule(operator="greaterThan", formula=["0.6"], fill=green_fill))
    ws.conditional_formatting.add(win_rate_cell, CellIsRule(operator="between", formula=["0.4", "0.6"], fill=yellow_fill))
    ws.conditional_formatting.add(win_rate_cell, CellIsRule(operator="lessThan", formula=["0.4"], fill=red_fill))

    ws.column_dimensions["A"].width = 28
    ws.column_dimensions["B"].width = 18


def _create_regional_sheet(wb: Workbook, data: list[dict]):
    """Sheet 3: Regional breakdown with targets."""
    ws = wb.create_sheet("Regional Breakdown")
    n = len(data) + 1

    headers = ["Region", "Revenue (Won)", "Target", "% of Target", "Deal Count", "Avg Deal Size"]
    for col, header in enumerate(headers, 1):
        ws.cell(row=1, column=col, value=header)
    _style_header(ws, 1, len(headers))

    green_fill = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
    red_fill = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")

    for i, region in enumerate(REGIONS):
        row = i + 2
        target = MONTHLY_TARGETS[region] * 6  # 6-month target

        ws.cell(row=row, column=1, value=region)
        ws.cell(row=row, column=2,
                value=f'=SUMIFS(\'Raw Data\'!F2:F{n},\'Raw Data\'!D2:D{n},"{region}",\'Raw Data\'!G2:G{n},"won")')
        ws.cell(row=row, column=2).number_format = "£#,##0.00"

        ws.cell(row=row, column=3, value=target).number_format = "£#,##0"
        ws.cell(row=row, column=4, value=f"=B{row}/C{row}").number_format = "0.0%"
        ws.cell(row=row, column=5,
                value=f'=COUNTIFS(\'Raw Data\'!D2:D{n},"{region}",\'Raw Data\'!G2:G{n},"won")')
        ws.cell(row=row, column=6, value=f"=IF(E{row}>0,B{row}/E{row},0)").number_format = "£#,##0.00"

        # Traffic light on % of target
        target_cell = f"D{row}"
        ws.conditional_formatting.add(target_cell, CellIsRule(operator="greaterThan", formula=["0.9"], fill=green_fill))
        ws.conditional_formatting.add(target_cell, CellIsRule(operator="lessThan", formula=["0.7"], fill=red_fill))

    for col in range(1, len(headers) + 1):
        ws.column_dimensions[get_column_letter(col)].width = 18


def _create_rep_sheet(wb: Workbook, data: list[dict]):
    """Sheet 4: Individual rep scorecards."""
    ws = wb.create_sheet("Rep Performance")
    n = len(data) + 1

    headers = ["Rep", "Region", "Revenue (Won)", "Deals Won", "Deals Lost", "Win Rate", "Avg Deal", "Commission"]
    for col, header in enumerate(headers, 1):
        ws.cell(row=1, column=col, value=header)
    _style_header(ws, 1, len(headers))

    row = 2
    for region, reps in REPS.items():
        for rep in reps:
            ws.cell(row=row, column=1, value=rep)
            ws.cell(row=row, column=2, value=region)
            ws.cell(row=row, column=3,
                    value=f'=SUMIFS(\'Raw Data\'!F2:F{n},\'Raw Data\'!C2:C{n},"{rep}",\'Raw Data\'!G2:G{n},"won")')
            ws.cell(row=row, column=3).number_format = "£#,##0.00"

            ws.cell(row=row, column=4,
                    value=f'=COUNTIFS(\'Raw Data\'!C2:C{n},"{rep}",\'Raw Data\'!G2:G{n},"won")')
            ws.cell(row=row, column=5,
                    value=f'=COUNTIFS(\'Raw Data\'!C2:C{n},"{rep}",\'Raw Data\'!G2:G{n},"lost")')
            ws.cell(row=row, column=6,
                    value=f"=IF((D{row}+E{row})>0,D{row}/(D{row}+E{row}),0)")
            ws.cell(row=row, column=6).number_format = "0.0%"

            ws.cell(row=row, column=7, value=f"=IF(D{row}>0,C{row}/D{row},0)")
            ws.cell(row=row, column=7).number_format = "£#,##0.00"

            ws.cell(row=row, column=8,
                    value=f'=SUMIFS(\'Raw Data\'!H2:H{n},\'Raw Data\'!C2:C{n},"{rep}")')
            ws.cell(row=row, column=8).number_format = "£#,##0.00"

            row += 1

    # Data bars on revenue column
    ws.conditional_formatting.add(
        f"C2:C{row-1}",
        DataBarRule(start_type="min", end_type="max", color="4472C4"),
    )

    for col in range(1, len(headers) + 1):
        ws.column_dimensions[get_column_letter(col)].width = 16


def _csv_fallback():
    """Generate a simple CSV if openpyxl isn't available."""
    import csv
    data = generate_sales_data()
    with open("sales_data.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["date", "deal_id", "rep", "region", "product", "amount", "status"])
        writer.writeheader()
        for row in data:
            row_copy = dict(row)
            row_copy["date"] = row_copy["date"].strftime("%Y-%m-%d")
            writer.writerow(row_copy)
    print("✓ CSV fallback saved to sales_data.csv (install openpyxl for full Excel output)")


def main():
    print("=" * 60)
    print("Sales Dashboard Generator")
    print("=" * 60)
    print(f"\nGenerating {NUM_TRANSACTIONS} sample transactions...")
    create_dashboard()
    print(f"\nOpen {OUTPUT_FILE} in Excel to see:")
    print("  • Raw Data — 200 transactions with formulas")
    print("  • KPI Dashboard — automated metrics with conditional formatting")
    print("  • Regional Breakdown — revenue vs targets with traffic lights")
    print("  • Rep Performance — scorecards with data bars")


if __name__ == "__main__":
    main()
