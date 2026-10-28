from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parents[1]
RAW_XLSX = PROJECT_DIR / "data" / "raw" / "online_retail_II.xlsx"
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"
ANALYSIS_DIR = PROJECT_DIR / "analysis" / "outputs"

SOURCE_URL = "https://archive.ics.uci.edu/dataset/502/online%2Bretail"
DOWNLOAD_URL = "https://archive.ics.uci.edu/static/public/502/online%2Bretail%2Bii.zip"

BUSINESS_COLUMNS = [
    "invoice_no",
    "stock_code",
    "description",
    "quantity",
    "invoice_date",
    "unit_price_gbp",
    "customer_id",
    "country",
]

NON_MERCHANDISE_CODES = {
    "ADJUST",
    "ADJUST2",
    "AMAZONFEE",
    "B",
    "BANK CHARGES",
    "C2",
    "CRUK",
    "D",
    "DCGS0003",
    "DCGS0004",
    "DCGS0055",
    "DCGS0057",
    "DCGS0066N",
    "DCGS0067",
    "DCGS0068",
    "DCGS0069",
    "DCGS0070",
    "DCGS0071",
    "DCGS0072",
    "DCGS0073",
    "DCGS0074",
    "DCGS0075",
    "DCGS0076",
    "DCGSSBOY",
    "DCGSSGIRL",
    "DOT",
    "GIFT_0001_10",
    "GIFT_0001_20",
    "GIFT_0001_30",
    "GIFT_0001_40",
    "GIFT_0001_50",
    "M",
    "PADS",
    "POST",
    "S",
    "SP1002",
    "TEST001",
    "TEST002",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file_handle:
        for chunk in iter(lambda: file_handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def json_records(frame: pd.DataFrame) -> list[dict]:
    cleaned = frame.copy()
    for column in cleaned.columns:
        if pd.api.types.is_datetime64_any_dtype(cleaned[column]):
            cleaned[column] = cleaned[column].dt.strftime("%Y-%m-%d")
    cleaned = cleaned.replace({np.nan: None, pd.NA: None, np.inf: None, -np.inf: None})
    return cleaned.to_dict(orient="records")


def source_metadata(label: str, filters: list[str], component_ids: list[str]) -> dict:
    return {
        "label": label,
        "files": [str(RAW_XLSX.relative_to(PROJECT_DIR))],
        "links": [{"label": "UCI Online Retail II", "url": SOURCE_URL}],
        "filters": filters,
        "evidenceFlow": [
            {"title": "Source", "detail": "UCI Online Retail II, a real UK online-retail transaction dataset."},
            {"title": "Download", "detail": DOWNLOAD_URL},
            {"title": "Integrity", "detail": f"SHA-256 {sha256(RAW_XLSX)}"},
            {"title": "Transformation", "detail": "analysis/run_analysis.py"},
        ],
        "metricDefinitions": [
            {
                "label": "Gross billed sales",
                "definition": "Sum of positive-quantity, positive-price, non-cancelled invoice lines after removing exact duplicate rows.",
                "componentIds": component_ids,
                "sourceLineage": [{"files": [str(RAW_XLSX.relative_to(PROJECT_DIR))]}],
            },
            {
                "label": "Cancellation value",
                "definition": "Absolute signed value of cancellation/return lines with negative line amounts after exact-row deduplication.",
                "componentIds": component_ids,
                "sourceLineage": [{"files": [str(RAW_XLSX.relative_to(PROJECT_DIR))]}],
            },
            {
                "label": "Net billed value",
                "definition": "Signed invoice-line value: quantity multiplied by unit price after exact-row deduplication. It is billed activity, not recognized revenue or cash collected.",
                "formula": "SUM(quantity * unit_price_gbp)",
                "componentIds": component_ids,
                "sourceLineage": [{"files": [str(RAW_XLSX.relative_to(PROJECT_DIR))]}],
            },
        ],
    }


def load_and_standardize() -> pd.DataFrame:
    sheet_names = ["Year 2009-2010", "Year 2010-2011"]
    frames: list[pd.DataFrame] = []
    rename = {
        "Invoice": "invoice_no",
        "StockCode": "stock_code",
        "Description": "description",
        "Quantity": "quantity",
        "InvoiceDate": "invoice_date",
        "Price": "unit_price_gbp",
        "Customer ID": "customer_id",
        "Country": "country",
    }
    for sheet in sheet_names:
        part = pd.read_excel(RAW_XLSX, sheet_name=sheet, engine="openpyxl")
        part = part.rename(columns=rename)
        part["source_sheet"] = sheet
        frames.append(part)

    data = pd.concat(frames, ignore_index=True)
    data["source_row_id"] = np.arange(1, len(data) + 1, dtype="int64")
    data["invoice_no"] = data["invoice_no"].astype("string").str.strip().str.replace(r"\.0$", "", regex=True)
    data["stock_code"] = data["stock_code"].astype("string").str.strip().str.upper().str.replace(r"\.0$", "", regex=True)
    data["description"] = (
        data["description"].astype("string").str.strip().str.replace(r"\s+", " ", regex=True)
    )
    data["country"] = data["country"].astype("string").str.strip().str.replace(r"\s+", " ", regex=True)
    data["invoice_date"] = pd.to_datetime(data["invoice_date"], errors="coerce")
    data["quantity"] = pd.to_numeric(data["quantity"], errors="coerce").astype("Int64")
    data["unit_price_gbp"] = pd.to_numeric(data["unit_price_gbp"], errors="coerce")
    data["customer_id"] = pd.to_numeric(data["customer_id"], errors="coerce").astype("Int64")
    return data


def main() -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)

    raw = load_and_standardize()
    raw_rows = len(raw)
    raw_columns = len(BUSINESS_COLUMNS)

    raw["is_exact_duplicate"] = raw.duplicated(subset=BUSINESS_COLUMNS, keep="first")
    duplicate_rows = int(raw["is_exact_duplicate"].sum())
    duplicate_candidates = raw.loc[raw["is_exact_duplicate"]].copy()
    duplicate_candidates["line_amount_gbp"] = duplicate_candidates["quantity"] * duplicate_candidates["unit_price_gbp"]

    clean = raw.loc[~raw["is_exact_duplicate"]].copy()
    clean["is_cancellation_invoice"] = clean["invoice_no"].str.upper().str.startswith("C", na=False)
    clean["line_amount_gbp"] = clean["quantity"].astype("float64") * clean["unit_price_gbp"]
    clean["is_non_merchandise"] = clean["stock_code"].isin(NON_MERCHANDISE_CODES)
    clean["has_customer_id"] = clean["customer_id"].notna()
    clean["month"] = clean["invoice_date"].dt.to_period("M").astype("string")
    clean["year"] = clean["invoice_date"].dt.year.astype("Int64")
    clean["transaction_type"] = np.select(
        [
            clean["is_cancellation_invoice"] | clean["quantity"].lt(0),
            clean["quantity"].gt(0) & clean["unit_price_gbp"].gt(0),
            clean["quantity"].gt(0) & clean["unit_price_gbp"].eq(0),
        ],
        ["cancellation_or_return", "positive_sale", "zero_price_line"],
        default="other_exception",
    )

    sale_lines = clean.loc[clean["transaction_type"].eq("positive_sale")].copy()
    cancellation_lines = clean.loc[
        clean["transaction_type"].eq("cancellation_or_return") & clean["line_amount_gbp"].lt(0)
    ].copy()

    high_value_threshold = float(sale_lines["line_amount_gbp"].quantile(0.999))
    clean["is_high_value_line"] = clean["line_amount_gbp"].gt(high_value_threshold)

    match_keys = ["customer_id", "stock_code", "unit_price_gbp"]
    earliest_sales = (
        sale_lines.dropna(subset=["customer_id"])
        .groupby(match_keys, dropna=False, observed=True)["invoice_date"]
        .min()
        .rename("earliest_matching_sale_date")
        .reset_index()
    )
    cancellation_match = cancellation_lines.merge(earliest_sales, on=match_keys, how="left")
    cancellation_match["has_prior_matching_sale_key"] = (
        cancellation_match["earliest_matching_sale_date"].notna()
        & (cancellation_match["earliest_matching_sale_date"] < cancellation_match["invoice_date"])
    )

    invoice_level = (
        clean.groupby("invoice_no", dropna=False, observed=True)
        .agg(
            invoice_date=("invoice_date", "min"),
            customer_id=("customer_id", "first"),
            country=("country", "first"),
            line_count=("source_row_id", "size"),
            total_quantity=("quantity", "sum"),
            invoice_value_gbp=("line_amount_gbp", "sum"),
            cancellation_invoice=("is_cancellation_invoice", "max"),
            has_customer_id=("has_customer_id", "max"),
        )
        .reset_index()
    )
    invoice_level["invoice_type"] = np.select(
        [
            invoice_level["cancellation_invoice"] | invoice_level["invoice_value_gbp"].lt(0),
            invoice_level["invoice_value_gbp"].gt(0),
        ],
        ["cancellation_or_return", "completed_positive_invoice"],
        default="zero_or_exception",
    )

    gross_sales = float(sale_lines["line_amount_gbp"].sum())
    cancellation_value = float(-cancellation_lines["line_amount_gbp"].sum())
    bad_debt_adjustment = float(-clean.loc[clean["unit_price_gbp"].lt(0), "line_amount_gbp"].sum())
    net_billed = float(clean["line_amount_gbp"].sum())
    cancellation_rate = cancellation_value / gross_sales if gross_sales else np.nan

    completed_invoices = invoice_level.loc[invoice_level["invoice_type"].eq("completed_positive_invoice")]
    average_order_value = float(completed_invoices["invoice_value_gbp"].mean())
    median_order_value = float(completed_invoices["invoice_value_gbp"].median())

    missing_customer_gross = float(
        sale_lines.loc[sale_lines["customer_id"].isna(), "line_amount_gbp"].sum()
    )
    missing_customer_gross_share = missing_customer_gross / gross_sales if gross_sales else np.nan

    monthly_gross = sale_lines.groupby("month", observed=True)["line_amount_gbp"].sum().rename("gross_sales_gbp")
    monthly_cancel = (
        -cancellation_lines.groupby("month", observed=True)["line_amount_gbp"].sum()
    ).rename("cancellation_value_gbp")
    monthly_net = clean.groupby("month", observed=True)["line_amount_gbp"].sum().rename("net_billed_value_gbp")
    monthly_bad_debt = (
        -clean.loc[clean["unit_price_gbp"].lt(0)].groupby("month", observed=True)["line_amount_gbp"].sum()
    ).rename("bad_debt_adjustment_gbp")
    monthly = pd.concat([monthly_gross, monthly_cancel, monthly_bad_debt, monthly_net], axis=1).fillna(0).reset_index()
    monthly["cancellation_rate"] = monthly["cancellation_value_gbp"].div(monthly["gross_sales_gbp"]).replace([np.inf, -np.inf], np.nan)
    monthly["completed_invoice_count"] = monthly["month"].map(
        completed_invoices.assign(month=completed_invoices["invoice_date"].dt.to_period("M").astype("string"))
        .groupby("month")["invoice_no"]
        .nunique()
    ).fillna(0).astype(int)

    comparable = clean.loc[
        clean["invoice_date"].dt.month.le(11)
        & clean["invoice_date"].dt.year.isin([2010, 2011])
    ].copy()
    comparable_sales = comparable.loc[comparable["transaction_type"].eq("positive_sale")]
    comparable_cancel = comparable.loc[
        comparable["transaction_type"].eq("cancellation_or_return") & comparable["line_amount_gbp"].lt(0)
    ]
    yoy_rows = []
    for year in [2010, 2011]:
        year_sales = comparable_sales.loc[comparable_sales["year"].eq(year), "line_amount_gbp"].sum()
        year_cancel = -comparable_cancel.loc[comparable_cancel["year"].eq(year), "line_amount_gbp"].sum()
        year_bad_debt = -comparable.loc[
            comparable["year"].eq(year) & comparable["unit_price_gbp"].lt(0), "line_amount_gbp"
        ].sum()
        year_net = comparable.loc[comparable["year"].eq(year), "line_amount_gbp"].sum()
        yoy_rows.append(
            {
                "period": f"{year} Jan-Nov",
                "gross_sales_gbp": float(year_sales),
                "cancellation_value_gbp": float(year_cancel),
                "bad_debt_adjustment_gbp": float(year_bad_debt),
                "net_billed_value_gbp": float(year_net),
                "cancellation_rate": float(year_cancel / year_sales) if year_sales else None,
            }
        )
    yoy = pd.DataFrame(yoy_rows)
    yoy_net_growth = yoy.loc[1, "net_billed_value_gbp"] / yoy.loc[0, "net_billed_value_gbp"] - 1
    yoy_gross_growth = yoy.loc[1, "gross_sales_gbp"] / yoy.loc[0, "gross_sales_gbp"] - 1
    yoy_cancellation_growth = yoy.loc[1, "cancellation_value_gbp"] / yoy.loc[0, "cancellation_value_gbp"] - 1

    product_gross = (
        sale_lines.loc[~sale_lines["is_non_merchandise"] & sale_lines["description"].notna()]
        .groupby(["stock_code", "description"], observed=True)
        .agg(gross_sales_gbp=("line_amount_gbp", "sum"), gross_units=("quantity", "sum"))
        .reset_index()
    )
    product_cancel = (
        cancellation_lines.loc[~cancellation_lines["is_non_merchandise"] & cancellation_lines["description"].notna()]
        .assign(cancellation_value_gbp=lambda frame: -frame["line_amount_gbp"], cancelled_units=lambda frame: -frame["quantity"])
        .groupby(["stock_code", "description"], observed=True)
        .agg(cancellation_value_gbp=("cancellation_value_gbp", "sum"), cancelled_units=("cancelled_units", "sum"))
        .reset_index()
    )
    products = product_gross.merge(product_cancel, on=["stock_code", "description"], how="left").fillna(0)
    products["value_cancellation_rate"] = products["cancellation_value_gbp"] / products["gross_sales_gbp"]
    products["unit_cancellation_rate"] = products["cancelled_units"] / products["gross_units"]
    top_products = products.sort_values("gross_sales_gbp", ascending=False).head(15)
    cancellation_risk = (
        products.loc[products["gross_sales_gbp"].ge(5000)]
        .sort_values("cancellation_value_gbp", ascending=False)
        .head(15)
    )

    country_gross = sale_lines.groupby("country", observed=True).agg(
        gross_sales_gbp=("line_amount_gbp", "sum"),
        gross_units=("quantity", "sum"),
        positive_invoice_count=("invoice_no", "nunique"),
    )
    country_cancel = cancellation_lines.assign(
        cancellation_value_gbp=-cancellation_lines["line_amount_gbp"]
    ).groupby("country", observed=True).agg(
        cancellation_value_gbp=("cancellation_value_gbp", "sum"),
        cancellation_invoice_count=("invoice_no", "nunique"),
    )
    countries = country_gross.join(country_cancel, how="left").fillna(0).reset_index()
    countries["net_billed_proxy_gbp"] = countries["gross_sales_gbp"] - countries["cancellation_value_gbp"]
    countries["cancellation_rate"] = countries["cancellation_value_gbp"] / countries["gross_sales_gbp"]
    countries["avg_gross_invoice_gbp"] = countries["gross_sales_gbp"] / countries["positive_invoice_count"]
    countries = countries.sort_values("net_billed_proxy_gbp", ascending=False)

    customer_signed = clean.loc[clean["customer_id"].notna()].groupby("customer_id", observed=True)["line_amount_gbp"].sum().rename("net_billed_value_gbp")
    customer_sales = sale_lines.loc[sale_lines["customer_id"].notna()].groupby("customer_id", observed=True).agg(
        gross_sales_gbp=("line_amount_gbp", "sum"),
        positive_invoice_count=("invoice_no", "nunique"),
        last_purchase=("invoice_date", "max"),
        country=("country", lambda values: values.mode().iat[0] if not values.mode().empty else values.iloc[0]),
    )
    customer_cancel = cancellation_lines.loc[cancellation_lines["customer_id"].notna()].assign(
        cancellation_value_gbp=-cancellation_lines.loc[cancellation_lines["customer_id"].notna(), "line_amount_gbp"]
    ).groupby("customer_id", observed=True)["cancellation_value_gbp"].sum()
    customers = customer_sales.join(customer_cancel, how="left").join(customer_signed, how="left").fillna({"cancellation_value_gbp": 0})
    analysis_end = clean["invoice_date"].max().normalize()
    customers["recency_days"] = (analysis_end - customers["last_purchase"].dt.normalize()).dt.days
    customers["cancellation_rate"] = customers["cancellation_value_gbp"] / customers["gross_sales_gbp"]
    customers = customers.reset_index().sort_values("net_billed_value_gbp", ascending=False)
    identified_positive_net = customers.loc[customers["net_billed_value_gbp"].gt(0), "net_billed_value_gbp"].sum()
    top_10_customer_share = customers.head(10)["net_billed_value_gbp"].sum() / identified_positive_net

    duplicate_net_impact = float(duplicate_candidates["line_amount_gbp"].sum())
    duplicate_gross_impact = float(
        duplicate_candidates.loc[duplicate_candidates["line_amount_gbp"].gt(0), "line_amount_gbp"].sum()
    )
    unmatched_cancellations = cancellation_match.loc[~cancellation_match["has_prior_matching_sale_key"]]
    unmatched_cancellation_value = float(-unmatched_cancellations["line_amount_gbp"].sum())
    extreme_reversals = clean.loc[
        clean["stock_code"].isin(["23843", "23166"]) & clean["quantity"].abs().ge(70000),
        [
            "invoice_no",
            "stock_code",
            "description",
            "quantity",
            "invoice_date",
            "unit_price_gbp",
            "customer_id",
            "line_amount_gbp",
            "transaction_type",
        ],
    ].sort_values("invoice_date")
    bad_debt_rows = clean.loc[
        clean["unit_price_gbp"].lt(0),
        ["invoice_no", "invoice_date", "description", "quantity", "unit_price_gbp", "line_amount_gbp"],
    ].sort_values("invoice_date")
    top_two_reversal_value = float(
        products.loc[products["stock_code"].isin(["23843", "23166"]), "cancellation_value_gbp"].sum()
    )

    quality_rows = [
        {"check": "Raw rows", "value": raw_rows, "rate": 1.0, "severity": "Info", "treatment": "Preserved in source workbook."},
        {"check": "Exact duplicate candidate rows", "value": duplicate_rows, "rate": duplicate_rows / raw_rows, "severity": "High", "treatment": "Excluded from analytical baseline; retained in the raw source and quantified as a sensitivity."},
        {"check": "Rows missing customer ID", "value": int(clean["customer_id"].isna().sum()), "rate": float(clean["customer_id"].isna().mean()), "severity": "High", "treatment": "Kept for billing totals; excluded from customer-level retention and concentration analysis."},
        {"check": "Rows missing description", "value": int(clean["description"].isna().sum()), "rate": float(clean["description"].isna().mean()), "severity": "Medium", "treatment": "Kept when invoice mathematics is valid; excluded from named-product rankings."},
        {"check": "Zero-price positive-quantity rows", "value": int((clean["transaction_type"] == "zero_price_line").sum()), "rate": float((clean["transaction_type"] == "zero_price_line").mean()), "severity": "Medium", "treatment": "Flagged; contributes zero to value metrics."},
        {"check": "Negative-price rows", "value": int(clean["unit_price_gbp"].lt(0).sum()), "rate": float(clean["unit_price_gbp"].lt(0).mean()), "severity": "High", "treatment": "Flagged as adjustments/exceptions; not silently converted to sales."},
        {"check": "Cancellation lines without observable prior matching sale key", "value": int(len(unmatched_cancellations)), "rate": float(len(unmatched_cancellations) / len(cancellation_match)) if len(cancellation_match) else 0, "severity": "Medium", "treatment": "Flagged; may reflect pre-period purchases, missing customer IDs, or incomplete references."},
        {"check": "High-value positive lines above the 99.9th percentile", "value": int(clean["is_high_value_line"].sum()), "rate": float(clean["is_high_value_line"].mean()), "severity": "Medium", "treatment": "Retained and flagged for exception review; no automatic winsorization."},
    ]
    quality = pd.DataFrame(quality_rows)

    clean.to_parquet(PROCESSED_DIR / "transactions_clean.parquet", index=False)
    invoice_level.to_parquet(PROCESSED_DIR / "invoices.parquet", index=False)
    customers.to_parquet(PROCESSED_DIR / "customers.parquet", index=False)
    monthly.to_csv(PROCESSED_DIR / "monthly_billing.csv", index=False)
    yoy.to_csv(PROCESSED_DIR / "year_over_year_jan_nov.csv", index=False)
    quality.to_csv(PROCESSED_DIR / "data_quality_summary.csv", index=False)
    top_products.to_csv(PROCESSED_DIR / "top_products.csv", index=False)
    cancellation_risk.to_csv(PROCESSED_DIR / "product_cancellation_risk.csv", index=False)
    countries.to_csv(PROCESSED_DIR / "country_performance.csv", index=False)
    customers.head(100).to_csv(PROCESSED_DIR / "top_customers.csv", index=False)
    duplicate_candidates[BUSINESS_COLUMNS + ["source_row_id", "line_amount_gbp"]].to_csv(
        PROCESSED_DIR / "suspected_duplicate_rows.csv", index=False
    )

    summary = {
        "source": {
            "dataset": "UCI Online Retail II",
            "source_url": SOURCE_URL,
            "download_url": DOWNLOAD_URL,
            "file": str(RAW_XLSX.relative_to(PROJECT_DIR)),
            "sha256": sha256(RAW_XLSX),
            "date_min": clean["invoice_date"].min().isoformat(),
            "date_max": clean["invoice_date"].max().isoformat(),
            "raw_rows": raw_rows,
            "raw_columns": raw_columns,
        },
        "cleaning": {
            "exact_duplicate_candidate_rows_removed": duplicate_rows,
            "duplicate_candidate_rate": duplicate_rows / raw_rows,
            "duplicate_net_value_sensitivity_gbp": duplicate_net_impact,
            "duplicate_gross_value_sensitivity_gbp": duplicate_gross_impact,
            "clean_rows": len(clean),
            "missing_customer_rows": int(clean["customer_id"].isna().sum()),
            "missing_customer_row_rate": float(clean["customer_id"].isna().mean()),
            "zero_price_rows": int((clean["transaction_type"] == "zero_price_line").sum()),
            "negative_price_rows": int(clean["unit_price_gbp"].lt(0).sum()),
            "high_value_line_threshold_gbp": high_value_threshold,
        },
        "billing": {
            "gross_sales_gbp": gross_sales,
            "cancellation_value_gbp": cancellation_value,
            "bad_debt_adjustment_gbp": bad_debt_adjustment,
            "net_billed_value_gbp": net_billed,
            "cancellation_rate": cancellation_rate,
            "completed_positive_invoices": int(len(completed_invoices)),
            "average_order_value_gbp": average_order_value,
            "median_order_value_gbp": median_order_value,
            "missing_customer_gross_sales_gbp": missing_customer_gross,
            "missing_customer_gross_sales_share": missing_customer_gross_share,
            "identified_customers": int(customers["customer_id"].nunique()),
            "top_10_customer_net_value_share": top_10_customer_share,
            "jan_nov_2011_vs_2010_net_billed_growth": float(yoy_net_growth),
            "jan_nov_2011_vs_2010_gross_sales_growth": float(yoy_gross_growth),
            "jan_nov_2011_vs_2010_cancellation_value_growth": float(yoy_cancellation_growth),
            "unmatched_cancellation_lines": int(len(unmatched_cancellations)),
            "unmatched_cancellation_value_gbp": unmatched_cancellation_value,
            "top_two_full_reversal_value_gbp": top_two_reversal_value,
            "top_two_full_reversal_share_of_cancellations": top_two_reversal_value / cancellation_value,
        },
    }
    with (ANALYSIS_DIR / "analysis_summary.json").open("w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)

    component_ids = [
        "report-executive-summary",
        "report-monthly-billing",
        "report-year-comparison",
        "report-country-performance",
        "report-product-risk",
        "report-customer-concentration",
        "report-quality",
    ]
    snapshot = {
        "surface": "report",
        "title": "Growth is real, but billing controls leave preventable value and customer insight at risk",
        "generatedAt": pd.Timestamp.utcnow().isoformat(),
        "asOf": clean["invoice_date"].max().isoformat(),
        "status": "observed",
        "buildStatus": "creating",
        "exportPreferences": {"selected": None, "destinations": []},
        "queries": {
            "monthly_billing": {
                "rows": json_records(monthly),
                "methods": [{"language": "python", "code": "Group deduplicated line items by calendar month; sum positive sales, absolute negative cancellations, and signed billed value."}],
                "source": source_metadata("UCI Online Retail II: monthly billing", ["Exact duplicate candidate rows excluded", "All countries", "2009-12-01 through 2011-12-09"], component_ids),
            },
            "year_comparison": {
                "rows": json_records(yoy),
                "methods": [{"language": "python", "code": "Compare January-November 2010 with January-November 2011 to avoid the partial December 2011 period."}],
                "source": source_metadata("UCI Online Retail II: comparable-period billing", ["Exact duplicate candidate rows excluded", "January-November only", "2010 versus 2011"], component_ids),
            },
            "data_quality": {
                "rows": json_records(quality),
                "methods": [{"language": "python", "code": "Profile completeness, exact duplicates, domain validity, cancellation linkage, and extreme positive line values."}],
                "source": source_metadata("UCI Online Retail II: data-quality assessment", ["Raw and deduplicated grains compared"], component_ids),
            },
            "top_products": {
                "rows": json_records(top_products.head(10)),
                "methods": [{"language": "python", "code": "Aggregate merchandise sale lines by stock code and normalized description; exclude known non-merchandise codes."}],
                "source": source_metadata("UCI Online Retail II: product billing", ["Merchandise items only", "Top 10 by gross billed sales"], component_ids),
            },
            "product_cancellation_risk": {
                "rows": json_records(cancellation_risk.head(10)),
                "methods": [{"language": "python", "code": "For products with at least GBP 5,000 gross sales, rank absolute cancellation value and calculate cancellation value divided by gross sales."}],
                "source": source_metadata("UCI Online Retail II: product cancellation risk", ["Merchandise items with at least GBP 5,000 gross sales", "Top 10 by cancellation value"], component_ids),
            },
            "country_performance": {
                "rows": json_records(countries.head(12)),
                "methods": [{"language": "python", "code": "Aggregate gross sales and cancellation value by normalized country; net billed proxy equals gross sales less cancellation value."}],
                "source": source_metadata("UCI Online Retail II: country performance", ["Top 12 countries by net billed proxy", "Exact duplicate candidate rows excluded"], component_ids),
            },
            "customer_concentration": {
                "rows": json_records(customers.head(20)),
                "methods": [{"language": "python", "code": "Aggregate identified-customer positive sales, cancellation value, signed net billed value, invoice frequency, and recency."}],
                "source": source_metadata("UCI Online Retail II: customer value", ["Rows with a customer ID", "Top 20 by signed net billed value"], component_ids),
            },
            "extreme_reversals": {
                "rows": json_records(extreme_reversals),
                "methods": [{"language": "python", "code": "Trace every sale and cancellation line for the two products whose cancellation value was dominated by quantities of at least 70,000 units."}],
                "source": source_metadata("UCI Online Retail II: extreme order reversals", ["Stock codes 23843 and 23166", "Absolute quantity at least 70,000 units"], component_ids),
            },
            "bad_debt_adjustments": {
                "rows": json_records(bad_debt_rows),
                "methods": [{"language": "python", "code": "Select all negative-unit-price rows and retain their signed values as separately classified bad-debt adjustments."}],
                "source": source_metadata("UCI Online Retail II: bad-debt adjustments", ["Negative unit price"], component_ids),
            },
            "summary_metrics": {
                "rows": [summary["billing"] | summary["cleaning"]],
                "methods": [{"language": "python", "code": "Reconcile summary metrics from the same deduplicated transaction table used by every report component."}],
                "source": source_metadata("UCI Online Retail II: reconciled summary", ["Exact duplicate candidate rows excluded"], component_ids),
            },
        },
    }
    with (ANALYSIS_DIR / "reviewed_snapshot.json").open("w", encoding="utf-8") as handle:
        json.dump(snapshot, handle, indent=2)

    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
