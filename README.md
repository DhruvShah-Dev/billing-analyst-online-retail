# Billing Operations Analysis | Online Retail II

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-2563EB?logo=python&logoColor=white)](https://www.python.org/)
[![Data: UCI](https://img.shields.io/badge/Data-UCI%20Online%20Retail%20II-F59E0B)](https://archive.ics.uci.edu/dataset/502/online%2Bretail)
[![Validation: DuckDB](https://img.shields.io/badge/Validation-DuckDB-14213D?logo=duckdb&logoColor=white)](https://duckdb.org/)

An end-to-end billing analyst portfolio project built from a real, 1.07-million-row transaction dataset. It turns invoice-line data into an auditable billing model, tests data quality, identifies leakage and operational risk, and translates the evidence into practical controls.

![Executive billing analysis dashboard](analysis/outputs/report-final.png)

## Executive summary

| KPI | Result | Interpretation |
|---|---:|---|
| Gross billed sales | **GBP 20.48M** | Deduplicated positive merchandise and service lines |
| Net billed value | **GBP 18.86M** | Signed value after cancellations and adjustments |
| Cancellation value | **GBP 1.46M** | **7.14%** of gross billed sales |
| Bad-debt adjustments | **GBP 158.7K** | Separated from customer returns |
| Exact duplicate candidates | **34,335 rows** | GBP 496.3K gross-value sensitivity |
| Sales without customer ID | **GBP 3.10M** | 15.1% of gross sales; limits collection and risk analysis |

January-November 2011 gross billed sales were **1.9% higher** than the comparable 2010 period, while cancellation value rose **13.2%**. Growth was real, but billing controls did not improve at the same pace.

## What a billing analyst does

A billing analyst protects the accuracy, completeness, and collectability of billed revenue. Typical work includes invoice reconciliation, cancellation and credit analysis, duplicate detection, customer-account investigation, KPI reporting, and translating recurring exceptions into preventive controls. This project models that work with transparent transformations and independently reconciled outputs.

## Findings

### 1. Billing growth came with volatile cancellation pressure

![Monthly gross and net billing with cancellation rate](docs/images/billing_trend.png)

The source spans 1 December 2009 through 9 December 2011, so December 2011 is partial and is not used in the year-over-year comparison. Comparable January-November periods show net billed value rising **2.6%**, but the cancellation rate moved from **6.02% to 6.69%**.

### 2. Two rapid full reversals created a concentrated control risk

![Products with the greatest cancellation exposure](docs/images/cancellation_risk.png)

Two 70,000+ unit orders were fully reversed within 16 and 12 minutes. Together they generated **GBP 245.9K**, or **16.8% of all cancellation value**. These are observed reversals, not proof of fraud; they justify a pre-posting approval threshold and an exception queue.

### 3. International performance is not explained by scale alone

![Top non-UK markets by net billed value](docs/images/country_performance.png)

Among the largest non-UK markets, the Netherlands produced approximately **GBP 548.3K** in net billed value with a **1.03%** cancellation rate, compared with EIRE at approximately **GBP 610.0K** and **7.41%**. The contrast is a useful starting point for process and customer-mix investigation, not a causal conclusion.

## Recommended billing controls

1. **Pre-posting approval:** route unusually large quantity or value lines to review before an invoice posts.
2. **Idempotent ingestion:** assign a durable invoice-line key so repeated source loads cannot create duplicate billing.
3. **Linked reversals:** require every cancellation to reference the original invoice line and capture a reason code.
4. **Customer identity enforcement:** require or resolve a customer account before billing where the channel permits it.
5. **Ledger separation:** distinguish returns, bad debt, inventory adjustments, and cash collection in the billing ledger.

## Method and metric boundaries

- Standardized column names, identifiers, dates, and numeric types without altering source business values.
- Removed exact duplicates across all eight business fields from the analytical baseline, retained them as candidate records, and quantified the sensitivity. The source has no unique line ID, so duplicates are **candidates**, not proven duplicate events.
- Classified positive sales, cancellations/returns, zero-price lines, negative-price bad debt, and other adjustments separately.
- Retained missing customer IDs in billing totals and excluded them only from customer-level metrics.
- Flagged extreme values for investigation rather than winsorizing or deleting them.

`net_billed_value_gbp` is a signed transaction measure. The source does not include payment date, due date, tax, discount, product cost, cash receipt, or general-ledger fields. This project therefore does not claim recognized revenue, margin, DSO, receivables aging, or collection effectiveness.

## Reproduce the project

```powershell
git clone https://github.com/DhruvShah-Dev/billing-analyst-online-retail.git
cd billing-analyst-online-retail
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python analysis\download_data.py
python analysis\run_analysis.py
python analysis\validate_analysis.py
python analysis\create_readme_charts.py
```

The raw ZIP and workbook are intentionally excluded from Git history because they are redundant 45.6 MB files. `download_data.py` retrieves the authoritative UCI archive and verifies the extracted workbook against its expected SHA-256 checksum.

To run the interactive report locally:

```powershell
cd report-app
npm ci
npm run dev
```

## Excel workbook and Power BI report

- [Excel workbook](dashboards/Billing_Operations.xlsx): dashboard, product, country and customer views, large cancellations, lookup, PivotTables and definitions.
- [Power BI report](dashboards/Billing_Operations.pbip): overview, cancellations and customers.

| Excel | Power BI |
|---|---|
| ![Excel dashboard: £9.18M gross sales and a 6.7% cancellation rate, January to November 2011](docs/images/excel-dashboard.png) | ![Power BI billing overview with the same figures](docs/images/power-bi-overview.png) |

Rebuild both on Windows with Excel installed (Python packages: `pandas`, `xlsxwriter`, `openpyxl`, `pywin32`), then open the report in Power BI Desktop and choose **Refresh now**:

```powershell
python analysis/build_excel_workbook.py
python analysis/build_powerbi.py
```

## Repository structure

```text
billing-analyst-online-retail/
|-- analysis/
|   |-- download_data.py            # Reproducible UCI download + checksum
|   |-- run_analysis.py             # Cleaning, transformations, analysis
|   |-- validate_analysis.py        # Independent DuckDB reconciliation
|   |-- create_readme_charts.py     # Reproducible portfolio visuals
|   |-- build_excel_workbook.py     # Excel workbook
|   `-- build_powerbi.py            # Power BI project
|-- dashboards/                     # Excel workbook and Power BI project
|-- data/
|   `-- processed/                  # Analysis-ready Parquet and CSV tables
|-- docs/
|   |-- data_dictionary.md
|   `-- images/                     # README chart assets
|-- report-app/                     # Interactive React analytical report
|-- requirements.txt
`-- README.md
```

## Validation

An independent DuckDB pass reconciles the processed transaction table to:

- **1,033,036** clean rows
- **GBP 20,476,260.45** gross billed sales
- **GBP 1,462,424.18** cancellation value
- **GBP 158,676.14** bad-debt adjustments
- **GBP 18,855,533.70** net billed value

See the [data dictionary](docs/data_dictionary.md) for table grains, field definitions, and caveats.

## Data source

[UCI Machine Learning Repository: Online Retail II](https://archive.ics.uci.edu/dataset/502/online%2Bretail), an anonymized UK non-store online retail transaction dataset covering December 2009 to December 2011.

