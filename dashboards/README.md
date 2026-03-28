# Sales Performance Dashboard with Automated KPI Tracking

## The Problem

Sales managers live in spreadsheets. They need to track revenue vs targets, rep performance, pipeline health, and regional breakdowns — usually by hand-updating formulas every Monday morning. It's tedious, error-prone, and by the time the numbers are ready, they're already stale.

This Excel dashboard automates the entire KPI tracking flow. Raw sales data goes in, formatted dashboards come out — with conditional formatting that highlights what needs attention before anyone has to ask.

## Approach

1. **Raw Data Sheet** — structured transaction log with date, rep, region, product, amount, status
2. **KPI Summary Sheet** — automated formulas compute: total revenue, average deal size, conversion rate, revenue by region, top performers
3. **Conditional Formatting** — cells go green/amber/red based on target thresholds
4. **Chart-Ready Layout** — data structured for pivot charts (revenue by month, by region, by rep)
5. **VBA Macros** — one-click refresh, auto-email weekly report, data validation

## Tech Stack

- **Python** with `openpyxl` — programmatic Excel generation
- **Excel formulas** — SUMIFS, COUNTIFS, AVERAGEIFS, INDEX/MATCH
- **Conditional formatting** — traffic light rules, data bars, icon sets
- **VBA** — automation macros for refresh and distribution

## Generated File

`sales_dashboard.xlsx` contains:

| Sheet | Contents |
|-------|----------|
| Raw Data | 200 sample transactions across 4 regions, 8 reps, 6 months |
| KPI Dashboard | Computed metrics with conditional formatting |
| Regional Breakdown | Revenue and deal count by region with targets |
| Rep Performance | Individual rep scorecards |

## VBA Macro Snippets

### Auto-Refresh All Pivot Tables
```vba
Sub RefreshDashboard()
    Dim ws As Worksheet
    Dim pt As PivotTable
    
    For Each ws In ThisWorkbook.Worksheets
        For Each pt In ws.PivotTables
            pt.RefreshTable
        Next pt
    Next ws
    
    ' Update timestamp
    Sheets("KPI Dashboard").Range("B1").Value = "Last Updated: " & Format(Now(), "dd/mm/yyyy hh:mm")
    MsgBox "Dashboard refreshed.", vbInformation
End Sub
```

### Email Weekly Report
```vba
Sub EmailWeeklyReport()
    Dim OutApp As Object
    Dim OutMail As Object
    Dim FilePath As String
    
    ' Save a copy for attachment
    FilePath = Environ("TEMP") & "\Weekly_Sales_Report_" & Format(Date, "YYYYMMDD") & ".xlsx"
    ThisWorkbook.SaveCopyAs FilePath
    
    Set OutApp = CreateObject("Outlook.Application")
    Set OutMail = OutApp.CreateItem(0)
    
    With OutMail
        .To = "sales-team@company.com"
        .Subject = "Weekly Sales Report — " & Format(Date, "DD MMM YYYY")
        .Body = "Attached: this week's sales performance dashboard." & vbCrLf & _
                "Key highlights are on the KPI Dashboard tab."
        .Attachments.Add FilePath
        .Display  ' Change to .Send for auto-send
    End With
    
    Set OutMail = Nothing
    Set OutApp = Nothing
End Sub
```

### Data Validation on Entry
```vba
Sub ValidateNewEntry()
    Dim lastRow As Long
    Dim ws As Worksheet
    Set ws = Sheets("Raw Data")
    lastRow = ws.Cells(ws.Rows.Count, "A").End(xlUp).Row
    
    ' Check required fields
    If ws.Cells(lastRow, 1).Value = "" Then
        MsgBox "Date is required.", vbExclamation
        Exit Sub
    End If
    
    If ws.Cells(lastRow, 5).Value <= 0 Then
        MsgBox "Amount must be positive.", vbExclamation
        Exit Sub
    End If
    
    ' Auto-calculate commission (8% of deal value)
    ws.Cells(lastRow, 8).Value = ws.Cells(lastRow, 5).Value * 0.08
    ws.Cells(lastRow, 8).NumberFormat = "£#,##0.00"
End Sub
```

## What This Demonstrates

- Programmatic Excel generation with formulas, formatting, and structure
- KPI dashboard design: what to measure, how to present it, when to alert
- VBA automation for real-world business workflows
- Clean data architecture that supports pivot tables and charts

## Running It

```bash
pip install openpyxl
python generate_dashboard.py
```

Produces `sales_dashboard.xlsx` — open in Excel to see the formatted dashboard with live formulas.

---

*This is a demonstration sample. Production dashboards typically connect to CRM/ERP data sources, include automated scheduling, and may use Power BI or Tableau for interactive visualization.*
