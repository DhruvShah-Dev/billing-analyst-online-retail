"""Build the Power BI project dashboards/Billing_Operations.pbip: model with its data inside, measures and three report pages."""
import pandas as pd

import pbi_kit as B
from build_excel_workbook import ROOT, load

GBP = 'VAR v = ABS(SELECTEDMEASURE()) RETURN SWITCH(TRUE(), v >= 999999.5, "\\£#\\,###\\,##0", v >= 999.5, "\\£#\\,##0", "\\£0")'
GM = B.short("£")


def frames():
    bill, inv, prod, cust = load()
    m = pd.DataFrame({"month": sorted(bill.month.unique())})
    m["name"], m["num"], m["year"] = m.month.dt.strftime("%b"), m.month.dt.month, m.month.dt.year
    c = inv[inv.type == "Cancellation"].sort_values("value", ascending=False)
    out = {"Month": m, "Country": pd.DataFrame({"country": sorted(bill.country.unique())}), "Billing": bill, "Products": prod[prod.cancelled > 0], "Customers": cust, "Cancellations": c}
    for d, cols in ((m, ["month"]), (bill, ["month"]), (c, ["month", "day"]), (cust, ["last_purchase"])):
        for x in cols:
            d[x] = pd.to_datetime(d[x]).dt.date
    for d in (bill, prod, cust, c):
        d[d.select_dtypes("float").columns] = d.select_dtypes("float").round(2)
    return {k: v.round(2) for k, v in out.items()}


H = {"hidden": True}
hid = lambda *c: [(a, b, "double", H) for a, b in c]
TABLES = {
    "Month": [("month", "Month", "dateTime", {"key": True, "format": "mmm yyyy"}), ("name", "Month name", "string", {"sort": "num"}), ("num", "num", "int64", H), ("year", "Year", "int64", {"format": "0"})],
    "Country": [("country", "Country", "string")],
    "Billing": [("month", "month", "dateTime", H), ("country", "country", "string", H), *hid(("gross", "gross"), ("cancelled", "cancelled"), ("net", "net"), ("noid", "noid"), ("Sale", "sales invoices"))],
    "Products": [("product", "Product", "string"), *hid(("gross", "gross"), ("cancelled", "cancelled"))],
    "Customers": [("name", "Customer", "string"), ("country", "country", "string", H), *hid(("gross_sales_gbp", "gross"), ("cancellation_value_gbp", "cancelled"), ("net_billed_value_gbp", "net"), ("positive_invoice_count", "invoices")), ("last_purchase", "Last order", "dateTime", {"format": "mmm d, yyyy"})],
    "Cancellations": [("invoice_no", "Invoice", "string"), ("day", "Date", "dateTime", {"format": "mmm d, yyyy"}), ("month", "month", "dateTime", H), ("cust", "Customer", "string"), ("country", "country", "string", H), ("value", "value", "double", H)],
}
RELATIONS = [("Billing", "month", "Month", "Month"), ("Billing", "country", "Country", "Country"), ("Customers", "country", "Country", "Country"), ("Cancellations", "country", "Country", "Country"), ("Cancellations", "month", "Month", "Month")]
at = lambda x, y: f"CALCULATE({x}, KEEPFILTERS(FILTER(ALL(Month), Month[Year] = {y} && Month[num] <= 11)))"
g, c, n, i, z = "SUM(Billing[gross])", "SUM(Billing[cancelled])", "SUM(Billing[net])", "SUM(Billing[sales invoices])", "SUM(Billing[noid])"
rate, noid = f"DIVIDE({c}, {g})", f"DIVIDE({z}, {g})"
growth = lambda x: f'VAR b = {at(x, 2010)} RETURN IF(b > 0, FORMAT(DIVIDE({at(x, 2011)}, b) - 1, "▲ 0.0%;▼ 0.0%;0.0%") & " vs 2010", "No 2010 sales")'
points = lambda x: f'FORMAT(({at(x, 2011)} - {at(x, 2010)}) * 100, "▲ 0.0;▼ 0.0;0.0") & " pts vs 2010"'
shade = lambda x, good: f'VAR d = ROUND({at(x, 2011)} - {at(x, 2010)}, 4) RETURN SWITCH(SIGN(d), {good}, "{B.UP}", {-good}, "{B.DOWN}", "{B.MUTED}")'
MEASURES = [
    ("Gross sales", at(g, 2011), GBP, "Positive invoice lines, January to November 2011.", "2011"), ("Gross sales short", "[Gross sales]", GM, "Gross sales, shortened.", "2011"),
    ("Net billed", at(n, 2011), GM, "Gross sales less cancellations and bad debt, January to November 2011.", "2011"),
    ("Cancelled", at(c, 2011), GBP, "Cancelled and returned value, January to November 2011.", "2011"), ("Cancelled short", "[Cancelled]", GM, "Cancelled value, shortened.", "2011"),
    ("Cancellation rate", at(rate, 2011), B.P1, "Cancelled value divided by gross sales in the same period.", "2011"),
    ("Sales invoices", at(i, 2011), B.INT, "Completed sales invoices, January to November 2011.", "2011"), ("Sales with no customer ID", at(noid, 2011), B.P1, "Share of gross sales without a customer number.", "2011"),
    ("Growth", f"VAR b = {at(g, 2010)} VAR r = DIVIDE([Gross sales], b) - 1 RETURN IF(b > 0 && r <= 10, r)", "▲ 0%;▼ 0%;0%", "Change from January to November 2010.", "2011"),
    *[(f"Sales {y}", f"CALCULATE({g}, KEEPFILTERS(Month[Year] = {y}), KEEPFILTERS(Month[num] <= 11))", "\\£#,0", f"Gross sales in the month, {y}.", "By month") for y in (2010, 2011)],
    *[(f"Rate {y}", f"CALCULATE({rate}, KEEPFILTERS(Month[Year] = {y}), KEEPFILTERS(Month[num] <= 11))", "0%", f"Cancellation rate in the month, {y}.", "By month") for y in (2010, 2011)],
    ("Product cancelled", "SUM(Products[cancelled])", GM, "Cancelled value, whole period.", "Whole period"), ("Product sales", "SUM(Products[gross])", GBP, "Gross sales, whole period.", "Whole period"), ("Product rate", "DIVIDE([Product cancelled], [Product sales])", B.P1, "Cancelled value divided by gross sales.", "Whole period"),
    ("Invoice value", "SUM(Cancellations[value])", GBP, "Value of cancelled invoices, whole period.", "Whole period"), ("Cancelled invoices", "COUNTROWS(Cancellations)", B.INT, "Number of cancelled invoices, whole period.", "Whole period"),
    ("Largest cancellation", "MAX(Cancellations[value])", GM, "The largest cancelled invoice.", "Whole period"), ("Share of the two largest", "DIVIDE(SUMX(TOPN(2, Cancellations, Cancellations[value]), Cancellations[value]), [Invoice value])", B.P1, "Two largest cancelled invoices as a share of all cancelled invoices.", "Whole period"),
    ("Customer sales", "SUM(Customers[gross])", GBP, "Gross sales, whole period.", "Whole period"), ("Customer sales short", "[Customer sales]", GM, "Gross sales, shortened.", "Whole period"), ("Customer invoices", "SUM(Customers[invoices])", B.INT, "Sales invoices, whole period.", "Whole period"), ("Customer cancellation rate", "DIVIDE(SUM(Customers[cancelled]), [Customer sales])", B.P1, "Cancelled value divided by gross sales.", "Whole period"),
    ("Customers (count)", "COUNTROWS(Customers)", B.INT, "Customers with at least one sale.", "Whole period"), ("Top 10 share", "DIVIDE(SUMX(TOPN(10, Customers, Customers[gross]), Customers[gross]), [Customer sales])", B.P1, "Share of sales from the ten largest customers.", "Whole period"),
    ("Note gross", growth(g), "", "", "Text"), ("Color gross", shade(g, 1), "", "", "Text"), ("Note net", growth(n), "", "", "Text"), ("Color net", shade(n, 1), "", "", "Text"), ("Note rate", points(rate), "", "", "Text"), ("Color rate", shade(rate, -1), "", "", "Text"),
    ("Note invoices", growth(i), "", "", "Text"), ("Color invoices", shade(i, 1), "", "", "Text"), ("Note noid", points(noid), "", "", "Text"), ("Color noid", shade(noid, -1), "", "", "Text"),
    ("Note whole", '"Dec 2009 to Dec 9, 2011"', "", "", "Text"), ("Note two", '"of cancelled invoice value"', "", "", "Text"), ("Note largest", 'MAXX(TOPN(1, Cancellations, Cancellations[value]), "Invoice " & Cancellations[Invoice])', "", "", "Text"),
    ("Growth color", f'SWITCH(SIGN([Growth]), 1, "{B.UP}", -1, "{B.DOWN}", "{B.MUTED}")', "", "", "Text"),
    *[(f"{a} {w}", f'SWITCH(TRUE(), [{x}] >= 0.2, "{B.PILLS["bad"][j]}", [{x}] >= 0.1, "{B.PILLS["warn"][j]}", "{(B.WHITE, B.INK)[j]}")', "", "", "Text") for a, x in (("Country rate", "Cancellation rate"), ("Product rate", "Product rate"), ("Customer rate", "Customer cancellation rate")) for j, w in enumerate(("fill", "ink"))],
]


def pages():
    c, m, k = B.col, B.m_, B.kpi
    CO, MN, PR, CU = c("Country", "Country"), c("Month", "Month name"), c("Products", "Product"), c("Customers", "Customer")
    pick = lambda i: B.slicer(f"country{i}", (1040, 8, 216, 56), CO, sync="Country")
    yield "overview", "Overview", [
        B.band(1, "Billing operations", "January to November 2011, compared with the same months of 2010."), pick(1),
        k(1, 0, 5, "Gross sales", "Gross sales short", "Note gross", B.BLUE, "Color gross"), k(1, 1, 5, "Net billed", "Net billed", "Note net", B.GREEN, "Color net"), k(1, 2, 5, "Cancellation rate", "Cancellation rate", "Note rate", B.RED, "Color rate"),
        k(1, 3, 5, "Sales invoices", "Sales invoices", "Note invoices", B.NAVY, "Color invoices"), k(1, 4, 5, "Sales with no customer ID", "Sales with no customer ID", "Note noid", B.AMBER, "Color noid"),
        B.line("sales", (24, 196, 740, 246), "Gross sales by month", MN, [("Sales 2010", "2010", B.GREY, False), ("Sales 2011", "2011", B.BLUE, True)]),
        B.line("rate", (776, 196, 480, 246), "Cancellation rate by month", MN, [("Rate 2010", "2010", B.GREY, False), ("Rate 2011", "2011", B.RED, True)]),
        B.table("countries", (24, 454, 740, 250), [CO, m("Gross sales"), m("Growth", "Vs year before"), m("Cancelled"), m("Cancellation rate")], "Countries", (m("Gross sales"), "Descending"), bars=[m("Gross sales")], cells=[(m("Growth"), None, "Growth color"), (m("Cancellation rate"), "Country rate fill", "Country rate ink")], widths=[170, 150, 120, 120, 130]),
        B.bars("cancelled", (776, 454, 480, 250), "Countries with the most cancelled value", CO, [("Cancelled short", "Cancelled", B.RED)], filters=[B.top_n(CO, "Cancelled", 7, "topc")]),
    ]
    yield "cancellations", "Cancellations", [
        B.band(2, "Cancellations", "Whole period. Two large orders were reversed within minutes."), pick(2),
        k(2, 0, 3, "Cancelled invoices", "Cancelled invoices", "Note whole", B.RED), k(2, 1, 3, "Largest cancellation", "Largest cancellation", "Note largest", B.ORANGE), k(2, 2, 3, "Share of the two largest", "Share of the two largest", "Note two", B.AMBER),
        B.table("largest", (24, 196, 610, 508), [c("Cancellations", "Invoice"), c("Cancellations", "Date"), c("Cancellations", "Customer"), m("Invoice value", "Value")], "Largest cancelled invoices", (m("Invoice value"), "Descending"), bars=[m("Invoice value")], widths=[90, 120, 150, 150]),
        B.table("products", (646, 196, 610, 508), [PR, m("Product cancelled", "Cancelled"), m("Product sales", "Gross sales"), m("Product rate", "Rate")], "Most cancelled products, all countries", (m("Product cancelled"), "Descending"), cells=[(m("Product rate"), "Product rate fill", "Product rate ink")], widths=[290, 90, 100, 80]),
    ]
    yield "customers", "Customers", [
        B.band(3, "Customers", "Whole period. Sales with no customer ID are left out."), pick(3), B.slicer("customer3", (800, 8, 228, 56), CU),
        k(3, 0, 3, "Customers", "Customers (count)", "Note whole", B.NAVY), k(3, 1, 3, "Gross sales", "Customer sales short", "Note whole", B.BLUE), k(3, 2, 3, "Share from the top 10", "Top 10 share", "Note whole", B.TEAL),
        B.table("list", (24, 196, 740, 508), [CU, m("Customer sales", "Gross sales"), m("Customer invoices", "Invoices"), m("Customer cancellation rate", "Cancellation rate"), c("Customers", "Last order")], "Customers", (m("Customer sales"), "Descending"), bars=[m("Customer sales")], cells=[(m("Customer cancellation rate"), "Customer rate fill", "Customer rate ink")], widths=[150, 150, 90, 130, 120]),
        B.bars("top", (776, 196, 480, 508), "Top 12 customers by sales", CU, [("Customer sales short", "Gross sales", B.BLUE)], filters=[B.top_n(CU, "Customer sales", 12, "topcu")]),
    ]


if __name__ == "__main__":
    B.write_project(ROOT / "dashboards", "Billing_Operations", None, frames(), TABLES, RELATIONS, MEASURES, list(pages()))
