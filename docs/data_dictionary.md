# Data dictionary

## `transactions_clean.parquet`

Grain: one deduplicated source invoice line.

| Field | Meaning |
| --- | --- |
| `source_row_id` | Stable row number assigned during ingestion. |
| `invoice_no` | Source invoice identifier. A leading `C` usually indicates cancellation. |
| `stock_code` | Normalized product or adjustment code. |
| `description` | Trimmed source description. |
| `quantity` | Signed item quantity. Negative values indicate cancellation, return, or inventory adjustment activity. |
| `invoice_date` | Source invoice timestamp. |
| `unit_price_gbp` | Source unit price, treated as GBP according to UCI documentation. |
| `customer_id` | Nullable source customer identifier. |
| `country` | Normalized customer country label. |
| `line_amount_gbp` | `quantity × unit_price_gbp`. |
| `transaction_type` | `positive_sale`, `cancellation_or_return`, `zero_price_line`, or `other_exception`. |
| `is_non_merchandise` | Flags known postage, manual, fee, adjustment, and similar codes. |
| `is_high_value_line` | Positive line value above the observed 99.9th percentile. |

## `invoices.parquet`

Grain: one invoice number after exact-row deduplication.

Important fields include invoice value, line count, total quantity, cancellation status, customer coverage, country, and invoice type.

## `customers.parquet`

Grain: one identified customer.

Contains gross positive sales, cancellation value, signed net billed value, positive invoice frequency, last purchase, recency, country, and cancellation rate.

## Derived CSV tables

- `monthly_billing.csv`: monthly gross sales, cancellation value, bad-debt adjustments, net billed value, cancellation rate, and positive invoices.
- `year_over_year_jan_nov.csv`: comparable January–November results for 2010 and 2011.
- `data_quality_summary.csv`: issue counts, rates, severity, and analytical treatment.
- `top_products.csv`: highest-grossing merchandise products.
- `product_cancellation_risk.csv`: products with at least £5,000 gross sales, ranked by cancellation value.
- `country_performance.csv`: country billing, cancellation, invoice, and average-value measures.
- `top_customers.csv`: top 100 identified customers by signed net billed value.
- `suspected_duplicate_rows.csv`: every exact duplicate candidate excluded from the baseline.

