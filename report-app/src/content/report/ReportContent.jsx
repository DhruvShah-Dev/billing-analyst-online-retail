import React from "react";

import {
  DataComponent,
  DataTable,
  EvidenceChart,
  MetricCard,
  ReportSection,
  RichNarrative,
  useDataApp,
} from "../../data-app-public.jsx";

const gbp = (value, digits = 1) => {
  const amount = Number(value ?? 0);
  if (Math.abs(amount) >= 1_000_000) return `£${(amount / 1_000_000).toFixed(digits)}M`;
  if (Math.abs(amount) >= 1_000) return `£${(amount / 1_000).toFixed(digits)}k`;
  return `£${amount.toFixed(0)}`;
};
const pct = (value, digits = 1) => `${(Number(value ?? 0) * 100).toFixed(digits)}%`;
const number = (value) => Number(value ?? 0).toLocaleString("en-GB");

const monthlyValueSpec = {
  type: "line", x: "month", y: "gross_sales_gbp",
  fields: ["gross_sales_gbp", "net_billed_value_gbp"], currency: "GBP", valueDecimals: 0,
  colors: { gross_sales_gbp: "var(--chart-1)", net_billed_value_gbp: "var(--chart-3)" },
  legend: { labels: { gross_sales_gbp: "Gross billed sales", net_billed_value_gbp: "Net billed value" } },
};
const cancellationRateSpec = {
  type: "line", x: "month", y: "cancellation_rate", startAtZero: true,
  colors: { cancellation_rate: "var(--chart-2)" },
  legend: { labels: { cancellation_rate: "Cancellation rate" } },
};
const yearComparisonSpec = {
  type: "bar", x: "period", y: "gross_sales_gbp",
  fields: ["gross_sales_gbp", "net_billed_value_gbp"], currency: "GBP", valueDecimals: 0,
  colors: { gross_sales_gbp: "var(--chart-1)", net_billed_value_gbp: "var(--chart-3)" },
  legend: { labels: { gross_sales_gbp: "Gross billed sales", net_billed_value_gbp: "Net billed value" } },
};
const productRiskSpec = {
  type: "horizontalBar", x: "description", y: "cancellation_value_gbp",
  currency: "GBP", valueDecimals: 0, colors: { cancellation_value_gbp: "var(--chart-2)" },
};
const countrySpec = {
  type: "horizontalBar", x: "country", y: "net_billed_proxy_gbp",
  currency: "GBP", valueDecimals: 0, colors: { net_billed_proxy_gbp: "var(--chart-1)" },
};
const customerSpec = {
  type: "horizontalBar", x: "customer_label", y: "net_billed_value_gbp",
  currency: "GBP", valueDecimals: 0, colors: { net_billed_value_gbp: "var(--chart-4)" },
};

export function ReportContent() {
  const { reviewedRows, visible, appTitle, setAppTitle, canEdit, mode } = useDataApp();
  const monthly = reviewedRows("monthly_billing");
  const years = reviewedRows("year_comparison");
  const quality = reviewedRows("data_quality");
  const productRisk = reviewedRows("product_cancellation_risk");
  const countries = reviewedRows("country_performance");
  const customers = reviewedRows("customer_concentration");
  const reversals = reviewedRows("extreme_reversals");
  const badDebt = reviewedRows("bad_debt_adjustments");
  const [summary = {}] = reviewedRows("summary_metrics");

  const international = countries.filter((row) => row.country !== "United Kingdom").slice(0, 8);
  const customerDisplay = customers.slice(0, 10).map((row) => ({
    ...row, customer_label: `${row.customer_id} · ${row.country}`,
  }));
  const topRisk = productRisk.slice(0, 8);
  const year2010 = years.find((row) => row.period === "2010 Jan-Nov") ?? {};
  const year2011 = years.find((row) => row.period === "2011 Jan-Nov") ?? {};
  const netherlands = countries.find((row) => row.country === "Netherlands") ?? {};
  const eire = countries.find((row) => row.country === "EIRE") ?? {};

  const extremePairs = [...new Set(reversals.map((row) => row.stock_code))].map((stockCode) => {
    const pair = reversals.filter((row) => row.stock_code === stockCode);
    const sale = pair.find((row) => row.transaction_type === "positive_sale");
    const cancellation = pair.find((row) => row.transaction_type === "cancellation_or_return");
    const minutes = sale && cancellation
      ? Math.round((new Date(cancellation.invoice_date) - new Date(sale.invoice_date)) / 60000)
      : null;
    return { stockCode, sale, cancellation, minutes };
  });
  const birdie = extremePairs.find((row) => row.stockCode === "23843") ?? {};
  const jar = extremePairs.find((row) => row.stockCode === "23166") ?? {};
  const qualityDisplay = quality.map((row) => ({
    check: row.check, affected_records: number(row.value), rate: row.rate,
    severity: row.severity, treatment: row.treatment,
  }));

  return <article className="report-content billing-analysis-report" aria-label="Billing analyst report">
    <header className="report-hero">
      <h1 data-data-app-title contentEditable={canEdit && mode === "edit"} suppressContentEditableWarning
        aria-label={canEdit && mode === "edit" ? "Edit report heading" : undefined}
        onBlur={canEdit && mode === "edit"
          ? (event) => setAppTitle(event.currentTarget.textContent.trim() || appTitle)
          : undefined}
        onKeyDown={canEdit && mode === "edit" ? (event) => {
          if (event.key === "Enter") { event.preventDefault(); event.currentTarget.blur(); }
        } : undefined}>{appTitle}</h1>
      <RichNarrative id="report:description" className="report-deck" label="Edit report introduction"
        value="Billing performance and controls review · UCI Online Retail II · 1 December 2009–9 December 2011 · GBP" />
    </header>

    {visible("report-executive-summary") && <ReportSection id="report-executive-summary"
      title="Executive Summary" queryId="summary_metrics"
      queryIds={["year_comparison", "extreme_reversals", "data_quality"]}
      sourceRowsByQuery={{ summary_metrics: [summary], year_comparison: years,
        extreme_reversals: reversals, data_quality: quality }} showHeading={false} className="report-summary">
      <RichNarrative id="report-executive-summary:body" className="report-summary-lead" label="Edit executive summary"
        value={`## Executive Summary

- The deduplicated ledger contains **${gbp(summary.gross_sales_gbp)} in gross billed sales** and **${gbp(summary.net_billed_value_gbp)} in signed net billed value** after ${gbp(summary.cancellation_value_gbp)} of cancellations and ${gbp(summary.bad_debt_adjustment_gbp)} of bad-debt adjustments. Cancellations equal **${pct(summary.cancellation_rate, 2)} of gross sales**.
- Comparable January–November gross sales grew **${pct(summary.jan_nov_2011_vs_2010_gross_sales_growth)}** in 2011, while cancellation value grew **${pct(summary.jan_nov_2011_vs_2010_cancellation_value_growth)}**. Net billed value rose ${pct(summary.jan_nov_2011_vs_2010_net_billed_growth)}, helped by bad-debt adjustments falling from ${gbp(year2010.bad_debt_adjustment_gbp)} to ${gbp(year2011.bad_debt_adjustment_gbp)}.
- Two extreme orders were fully reversed and account for **${gbp(summary.top_two_full_reversal_value_gbp)}**, or ${pct(summary.top_two_full_reversal_share_of_cancellations)}, of all cancellation value. This is a control problem worth fixing before interpreting every cancellation as customer-driven.
- Data quality limits decision-making: ${number(summary.exact_duplicate_candidate_rows_removed)} exact duplicate candidates would add ${gbp(summary.duplicate_gross_value_sensitivity_gbp)} to gross sales if retained, while rows without customer IDs represent ${pct(summary.missing_customer_gross_sales_share)} of gross billed sales.`} />
    </ReportSection>}

    <div className="report-facts report-facts-four" aria-label="Key billing metrics">
      {visible("metric-net-billed") && <MetricCard id="metric-net-billed" title="Net billed value"
        queryId="summary_metrics" sourceRows={[summary]} value={gbp(summary.net_billed_value_gbp)}
        description="Signed billed value after cancellations and adjustments; not cash collected or recognized revenue." />}
      {visible("metric-cancellation-rate") && <MetricCard id="metric-cancellation-rate" title="Cancellation rate"
        queryId="summary_metrics" sourceRows={[summary]} value={pct(summary.cancellation_rate, 2)}
        description="Cancellation value divided by gross billed sales." />}
      {visible("metric-aov") && <MetricCard id="metric-aov" title="Average positive invoice"
        queryId="summary_metrics" sourceRows={[summary]} value={gbp(summary.average_order_value_gbp, 0)}
        description={`Median ${gbp(summary.median_order_value_gbp, 0)} across ${number(summary.completed_positive_invoices)} positive invoices.`} />}
      {visible("metric-customer-coverage") && <MetricCard id="metric-customer-coverage" title="Sales without customer ID"
        queryId="summary_metrics" sourceRows={[summary]} value={pct(summary.missing_customer_gross_sales_share)}
        description={`${gbp(summary.missing_customer_gross_sales_gbp)} cannot be assigned to an identified customer.`} />}
    </div>

    <section className="report-section">
      <ReportSection id="report-growth" title="Sales grew modestly, but cancellations grew much faster"
        queryId="year_comparison" queryIds={["monthly_billing"]}
        sourceRowsByQuery={{ year_comparison: years, monthly_billing: monthly }} showHeading={false}>
        <RichNarrative id="report-growth:body" className="report-analysis" label="Edit growth analysis"
          value={`## Sales grew modestly, but cancellations grew much faster

For comparable January–November periods, gross billed sales increased from **${gbp(year2010.gross_sales_gbp)} to ${gbp(year2011.gross_sales_gbp)}**. Cancellation value increased from ${gbp(year2010.cancellation_value_gbp)} to ${gbp(year2011.cancellation_value_gbp)}, moving the cancellation rate from ${pct(year2010.cancellation_rate, 2)} to ${pct(year2011.cancellation_rate, 2)}. The stronger ${pct(summary.jan_nov_2011_vs_2010_net_billed_growth)} net increase therefore does not indicate cleaner billing: lower bad-debt adjustments supplied part of the improvement.`} />
      </ReportSection>
      <EvidenceChart id="report-year-comparison" queryId="year_comparison" title="Comparable January–November billed value"
        spec={yearComparisonSpec} rows={years} sourceRows={years} height={320} />
      <EvidenceChart id="report-monthly-billing" queryId="monthly_billing" title="Monthly gross and net billed value"
        spec={monthlyValueSpec} rows={monthly} sourceRows={monthly} height={360} />
      <EvidenceChart id="report-monthly-cancellation" queryId="monthly_billing" title="Monthly cancellation value as a share of gross sales"
        spec={cancellationRateSpec} rows={monthly} sourceRows={monthly} height={300} />
      <RichNarrative id="report-growth:partial-period" className="report-disclosure" label="Edit partial-period note"
        value="December 2011 contains only 1–9 December and must not be compared with a full month. Its 32.2% cancellation rate is also dominated by one same-day full reversal." />
    </section>

    <section className="report-section">
      <ReportSection id="report-order-controls" title="Extreme quantities created two immediate full reversals"
        queryId="extreme_reversals" queryIds={["product_cancellation_risk"]}
        sourceRowsByQuery={{ extreme_reversals: reversals, product_cancellation_risk: productRisk }} showHeading={false}>
        <RichNarrative id="report-order-controls:body" className="report-analysis" label="Edit order-control analysis"
          value={`## Extreme quantities created two immediate full reversals

The **Medium Ceramic Top Storage Jar** order for ${number(Math.abs(jar.sale?.quantity))} units (${gbp(Math.abs(jar.sale?.line_amount_gbp))}) was fully reversed ${jar.minutes} minutes later. The **Paper Craft, Little Birdie** order for ${number(Math.abs(birdie.sale?.quantity))} units (${gbp(Math.abs(birdie.sale?.line_amount_gbp))}) was fully reversed ${birdie.minutes} minutes later.

Together these reversals created ${gbp(summary.top_two_full_reversal_value_gbp)} of cancellation value. Their timing and exact quantity matches are consistent with order-entry or authorization exceptions, although the dataset does not include reason codes to prove the cause.`} />
      </ReportSection>
      <EvidenceChart id="report-product-risk" queryId="product_cancellation_risk" title="Products generating the most cancellation value"
        spec={productRiskSpec} rows={topRisk} sourceRows={productRisk} height={420} />
    </section>

    <section className="report-section">
      <ReportSection id="report-market" title="The Netherlands combines scale with low cancellation value"
        queryId="country_performance" sourceRows={countries} showHeading={false}>
        <RichNarrative id="report-market:body" className="report-analysis" label="Edit country analysis"
          value={`## The Netherlands combines scale with low cancellation value

Outside the UK, the Netherlands produced **${gbp(netherlands.net_billed_proxy_gbp)}** in net billed proxy with a ${pct(netherlands.cancellation_rate, 2)} cancellation rate. EIRE was larger at ${gbp(eire.net_billed_proxy_gbp)}, but its cancellation rate was ${pct(eire.cancellation_rate, 2)}. If the business is choosing where to investigate growth quality, the Netherlands is the cleaner benchmark; margin, shipping cost, and acquisition expense are not available here.`} />
      </ReportSection>
      <EvidenceChart id="report-country-performance" queryId="country_performance" title="Leading international markets by net billed proxy"
        spec={countrySpec} rows={international} sourceRows={countries} height={390} />
    </section>

    <section className="report-section">
      <ReportSection id="report-customer-concentration" title="Customer concentration is manageable, but identification coverage is not"
        queryId="customer_concentration" queryIds={["summary_metrics"]}
        sourceRowsByQuery={{ customer_concentration: customers, summary_metrics: [summary] }} showHeading={false}>
        <RichNarrative id="report-customer-concentration:body" className="report-analysis" label="Edit customer analysis"
          value={`## Customer concentration is manageable, but identification coverage is not

The ten largest identified customers contribute **${pct(summary.top_10_customer_net_value_share)}** of positive identified-customer net billed value. That is meaningful exposure, but the larger analytical weakness is missing identity: ${gbp(summary.missing_customer_gross_sales_gbp)} of gross sales cannot be used for customer-level retention, credit-risk, or dispute analysis. Customer concentration should therefore be monitored only alongside an identification-coverage KPI.`} />
      </ReportSection>
      <EvidenceChart id="report-customer-value" queryId="customer_concentration" title="Top identified customers by net billed value"
        spec={customerSpec} rows={customerDisplay} sourceRows={customers} height={430} />
    </section>

    <section className="report-section">
      <ReportSection id="report-quality" title="The ledger is usable only with explicit cleaning controls"
        queryId="data_quality" queryIds={["summary_metrics", "bad_debt_adjustments"]}
        sourceRowsByQuery={{ data_quality: quality, summary_metrics: [summary], bad_debt_adjustments: badDebt }} showHeading={false}>
        <RichNarrative id="report-quality:body" className="report-analysis" label="Edit data-quality analysis"
          value={`## The ledger is usable only with explicit cleaning controls

The analytical baseline excludes ${number(summary.exact_duplicate_candidate_rows_removed)} exact duplicate candidates because no source line identifier exists. This decision changes gross billed sales by ${gbp(summary.duplicate_gross_value_sensitivity_gbp)}, so the excluded rows remain in a separate audit file. The five negative-price records are not returns: they are explicit bad-debt adjustments totaling ${gbp(summary.bad_debt_adjustment_gbp)} and are kept separate.

Also, ${number(summary.unmatched_cancellation_lines)} cancellation lines (${gbp(summary.unmatched_cancellation_value_gbp)}) lack an observable earlier sale with the same customer, product, and price. Some may refer to purchases before the dataset begins or have missing customer IDs, so they are an investigation queue—not proven invalid transactions.`} />
      </ReportSection>
      <DataComponent id="report-quality-table" title="Data-quality findings and treatment" queryId="data_quality"
        kind="table" displayRows={qualityDisplay} sourceRows={quality}>
        <DataTable rows={qualityDisplay} searchable={false} compactNumbers={false} label="Data-quality findings"
          columns={[
            { field: "check", label: "Check" },
            { field: "affected_records", label: "Affected records" },
            { field: "rate", label: "Rate", presentation: "percent" },
            { field: "severity", label: "Severity", presentation: "status" },
            { field: "treatment", label: "Analytical treatment" },
          ]} />
      </DataComponent>
    </section>

    <ReportSection id="report-recommendations" title="Recommended billing improvements"
      queryId="summary_metrics" queryIds={["extreme_reversals", "data_quality"]}
      sourceRowsByQuery={{ summary_metrics: [summary], extreme_reversals: reversals, data_quality: quality }}
      showHeading={false} className="report-recommendations">
      <RichNarrative id="report-recommendations:body" label="Edit recommendations"
        value={`## Recommended billing improvements

1. **Add quantity and value approval controls before invoice posting.** Route extreme quantities and unusually large line values to a second reviewer. The two 70k+ unit orders demonstrate the size of avoidable reversal activity.
2. **Create a durable invoice-line ID and enforce idempotent ingestion.** Exact duplicate candidates affect 3.2% of raw rows and create a ${gbp(summary.duplicate_gross_value_sensitivity_gbp)} gross-sales sensitivity.
3. **Link every cancellation to the original invoice line and require a reason code.** Separate customer returns, order-entry errors, damage, pricing corrections, and fraud. This would turn the ${number(summary.unmatched_cancellation_lines)}-line investigation queue into actionable root-cause reporting.
4. **Require or reliably resolve customer identity before billing.** Without it, ${pct(summary.missing_customer_gross_sales_share)} of gross sales cannot support collections, retention, or customer-risk analysis.
5. **Keep bad debt outside operational cancellation KPIs.** Post write-offs to a dedicated adjustment class and reconcile gross billing, cancellations, bad debt, and cash collection as separate measures.

The next version of this analysis should add payment date, due date, tax, discount, cost, cancellation reason, original invoice-line reference, and cash receipt data. Those fields are required for DSO, aging, margin, collection effectiveness, and true invoice accuracy.`} />
    </ReportSection>

    <RichNarrative id="report:limitations" className="report-disclosure" label="Edit limitations"
      value="Scope: transaction lines from one anonymous UK online retailer. Prices are treated as GBP based on the UCI documentation. Net billed value is a signed transaction measure, not recognized revenue, profit, accounts receivable, or cash. Exact duplicate removal is a documented analytical assumption because the source lacks a unique invoice-line key." />
  </article>;
}
