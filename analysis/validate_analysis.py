from __future__ import annotations

import json
from pathlib import Path

import duckdb


PROJECT_DIR = Path(__file__).resolve().parents[1]
SUMMARY_PATH = PROJECT_DIR / "analysis" / "outputs" / "analysis_summary.json"
TRANSACTIONS_PATH = PROJECT_DIR / "data" / "processed" / "transactions_clean.parquet"
DUPLICATES_PATH = PROJECT_DIR / "data" / "processed" / "suspected_duplicate_rows.csv"


def close(actual: float, expected: float, tolerance: float = 0.01) -> None:
    if abs(actual - expected) > tolerance:
        raise AssertionError(f"Expected {expected}, observed {actual}")


def main() -> None:
    summary = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    billing = summary["billing"]
    cleaning = summary["cleaning"]
    connection = duckdb.connect()

    totals = connection.execute(
        """
        SELECT
          COUNT(*) AS clean_rows,
          SUM(CASE WHEN transaction_type = 'positive_sale' THEN line_amount_gbp ELSE 0 END) AS gross_sales,
          -SUM(CASE WHEN transaction_type = 'cancellation_or_return' AND line_amount_gbp < 0
                    THEN line_amount_gbp ELSE 0 END) AS cancellation_value,
          -SUM(CASE WHEN unit_price_gbp < 0 THEN line_amount_gbp ELSE 0 END) AS bad_debt,
          SUM(line_amount_gbp) AS net_billed,
          SUM(CASE WHEN transaction_type = 'positive_sale' AND customer_id IS NULL
                   THEN line_amount_gbp ELSE 0 END) AS unknown_customer_gross
        FROM read_parquet(?)
        """,
        [str(TRANSACTIONS_PATH)],
    ).fetchone()

    assert totals[0] == cleaning["clean_rows"]
    close(totals[1], billing["gross_sales_gbp"])
    close(totals[2], billing["cancellation_value_gbp"])
    close(totals[3], billing["bad_debt_adjustment_gbp"])
    close(totals[4], billing["net_billed_value_gbp"])
    close(totals[5], billing["missing_customer_gross_sales_gbp"])

    duplicate_totals = connection.execute(
        """
        SELECT COUNT(*) AS duplicate_rows,
               SUM(line_amount_gbp) AS duplicate_net,
               SUM(CASE WHEN line_amount_gbp > 0 THEN line_amount_gbp ELSE 0 END) AS duplicate_gross
        FROM read_csv_auto(?)
        """,
        [str(DUPLICATES_PATH)],
    ).fetchone()
    assert duplicate_totals[0] == cleaning["exact_duplicate_candidate_rows_removed"]
    close(duplicate_totals[1], cleaning["duplicate_net_value_sensitivity_gbp"])
    close(duplicate_totals[2], cleaning["duplicate_gross_value_sensitivity_gbp"])

    years = connection.execute(
        """
        SELECT YEAR(invoice_date) AS year,
          SUM(CASE WHEN transaction_type = 'positive_sale' THEN line_amount_gbp ELSE 0 END) AS gross,
          -SUM(CASE WHEN transaction_type = 'cancellation_or_return' AND line_amount_gbp < 0
                    THEN line_amount_gbp ELSE 0 END) AS cancellation,
          -SUM(CASE WHEN unit_price_gbp < 0 THEN line_amount_gbp ELSE 0 END) AS bad_debt,
          SUM(line_amount_gbp) AS net
        FROM read_parquet(?)
        WHERE YEAR(invoice_date) IN (2010, 2011) AND MONTH(invoice_date) <= 11
        GROUP BY 1 ORDER BY 1
        """,
        [str(TRANSACTIONS_PATH)],
    ).fetchall()
    assert [row[0] for row in years] == [2010, 2011]

    print("Independent DuckDB reconciliation passed.")
    print({
        "clean_rows": totals[0],
        "gross_sales_gbp": round(totals[1], 2),
        "cancellation_value_gbp": round(totals[2], 2),
        "bad_debt_adjustment_gbp": round(totals[3], 2),
        "net_billed_value_gbp": round(totals[4], 2),
        "duplicate_candidate_rows": duplicate_totals[0],
        "year_reconciliation": years,
    })


if __name__ == "__main__":
    main()
