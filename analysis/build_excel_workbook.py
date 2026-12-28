"""Build dashboards/Billing_Operations.xlsx: a live billing workbook. Needs Excel on Windows."""
from pathlib import Path

import pandas as pd

import excel_kit as K

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
OUT = ROOT / "dashboards" / "Billing_Operations.xlsx"
ALL, SHOW = "All countries", 50
GBP = '[>=1000000]"£"#\\,###\\,##0;[>=1000]"£"#\\,##0;"£"0'
GM = '[>=1000000]"£"0.00,,"M";[>=1000]"£"0,"K";"£"0'
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
TYPES = {"completed_positive_invoice": "Sale", "cancellation_or_return": "Cancellation"}


def load():
    t = pd.read_parquet(DATA / "transactions_clean.parquet", columns=["invoice_no", "stock_code", "description", "quantity", "customer_id", "country", "line_amount_gbp", "month", "transaction_type", "is_non_merchandise"])
    t["month"], t["country"] = pd.to_datetime(t.month), t.country.astype(object).replace({"EIRE": "Ireland", "RSA": "South Africa", "USA": "United States"})
    sale, cancel = t.transaction_type == "positive_sale", t.transaction_type == "cancellation_or_return"
    t["gross"], t["cancelled"], t["baddebt"] = t.line_amount_gbp.where(sale, 0), -t.line_amount_gbp.where(cancel, 0), -t.line_amount_gbp.where(t.transaction_type == "other_exception", 0).clip(upper=0)
    t["noid"], t["net"] = t.gross.where(t.customer_id.isna(), 0), t.line_amount_gbp.fillna(0)
    bill = t.groupby(["month", "country"], as_index=False)[["gross", "cancelled", "baddebt", "net", "noid"]].sum()
    i = pd.read_parquet(DATA / "invoices.parquet")
    i["type"], i["day"] = i.invoice_type.map(TYPES), i.invoice_date.dt.normalize()
    i.loc[(i.type == "Cancellation") & i.invoice_no.str.startswith("A"), "type"] = "Bad debt"  # accounting adjustments, not returns
    i.loc[(i.type == "Cancellation") & (i.invoice_value_gbp > 0), "type"] = "Other"  # one cancellation invoice with a positive value
    i = i[i.type.notna()].copy()
    i["month"], i["country"] = i.day.dt.to_period("M").dt.to_timestamp(), i.country.astype(object).replace({"EIRE": "Ireland", "RSA": "South Africa", "USA": "United States"})
    n = i.pivot_table(index=["month", "country"], columns="type", values="invoice_no", aggfunc="count", fill_value=0).reset_index()
    bill = bill.merge(n, how="left", on=["month", "country"]).fillna({"Sale": 0, "Cancellation": 0})
    goods = t[~t.is_non_merchandise & t.description.notna()]
    p = goods.groupby("stock_code").agg(gross=("gross", "sum"), cancelled=("cancelled", "sum")).join(goods[goods.gross > 0].groupby("stock_code").description.agg(lambda s: s.mode().iat[0]))
    p = p[p.gross > 0].dropna().reset_index()
    p["product"] = p.description.str.strip().str.replace(r"\s+", " ", regex=True).str.replace(" ,", ",").str.capitalize() + " (" + p.stock_code.astype(str) + ")"
    p = p.sort_values("gross", ascending=False).reset_index(drop=True)
    c = pd.read_parquet(DATA / "customers.parquet")
    c["name"], c["country"] = "Customer " + c.customer_id.astype(str), c.country.astype(object).replace({"EIRE": "Ireland", "RSA": "South Africa", "USA": "United States"})
    c = c.sort_values("gross_sales_gbp", ascending=False).reset_index(drop=True)
    i["value"], i["cust"] = i.invoice_value_gbp.abs(), i.customer_id.map(lambda v: "No customer ID" if pd.isna(v) else f"Customer {int(v)}")
    by = i.groupby("type").value.sum()  # the project's validated totals
    assert all(abs(by[k] - v) < .01 for k, v in {"Sale": 20476260.45, "Cancellation": 1462424.18, "Bad debt": 158676.14}.items()), by
    return bill, i.sort_values(["day", "invoice_no"]).reset_index(drop=True), p, c


def write(path, bill, inv, prod, cust):
    k = K.Book(path, "Billing operations")
    f, wb = k.f, k.wb
    db, co, pr, cx, lk, ex, de, bl, cu, iv, ca = [k.sheet(n, c, n == "Calc") for n, c in [("Dashboard", K.NAVY), ("Countries", K.BLUE), ("Products", K.BLUE), ("Large Cancellations", K.BLUE), ("Customer Lookup", K.BLUE), ("Explore", K.BLUE), ("Definitions", K.GREY), ("Billing", K.GREY), ("Customers", K.GREY), ("Invoices", K.GREY), ("Calc", None)]]
    m = lambda key, h, w=14: (key, h, w, GBP, 1, None)
    k.table(bl, "tblBilling", bill, [("month", "Month", 12, "mmm yyyy", 1, None), ("country", "Country", 22, "General", 0, None), m("gross", "Gross sales"), m("cancelled", "Cancelled"), m("baddebt", "Bad debt"), m("net", "Net billed"), m("noid", "No customer ID", 16), ("Sale", "Sales invoices", 14, K.INT, 1, None), ("Cancellation", "Cancellations", 14, K.INT, 1, None)])
    k.table(cu, "tblCustomers", cust, [("name", "Customer", 18, "General", 0, None), ("country", "Country", 22, "General", 0, None), m("gross_sales_gbp", "Gross sales"), m("cancellation_value_gbp", "Cancelled"), m("net_billed_value_gbp", "Net billed"), ("positive_invoice_count", "Invoices", 11, K.INT, 1, None), ("last_purchase", "Last order", 14, K.DATE, 1, None), ("recency_days", "Days since", 12, "0", 1, None)])
    k.table(iv, "tblInvoices", inv, [("invoice_no", "Invoice", 12, "General", 0, None), ("day", "Date", 14, K.DATE, 1, None), ("cust", "Customer", 18, "General", 0, None), ("country", "Country", 22, "General", 0, None), ("type", "Type", 14, "General", 0, None), m("value", "Value"), ("line_count", "Lines", 9, "0", 1, None), (None, "Year", 8, "0", 1, "=YEAR([@Date])"), (None, "Month", 9, "General", 0, '=TEXT([@Date],"mmm")'), (None, "Net value", 14, GBP, 1, '=IF(OR([@Type]="Sale",[@Type]="Other"),[@Value],-[@Value])')])
    for w in (bl, cu, iv):
        w.freeze_panes(1, 0)
    wb.define_name("CustomerNames", f"=Customers!$A$2:$A${len(cust) + 1}")

    k.notes(de, "Definitions", "How each number is worked out.", [
        ("Measures", [("Gross sales", "Invoice lines with a positive quantity and price, in British pounds."), ("Cancelled", "Value of cancelled or returned lines, shown as a positive number."), ("Bad debt", "Five accounting adjustments, kept apart from cancellations."), ("Other", "One cancellation invoice with a positive value, £373.57. It counts in net billed only."),
                      ("Net billed", "Gross sales less cancellations and bad debt."), ("Cancellation rate", "Cancelled value divided by gross sales in the same period. A cancellation can relate to an earlier sale."), ("No customer ID", "Gross sales on invoices without a customer number.")]),
        ("Period", [("This year", "January to November 2011, compared with January to November 2010. December 2011 is incomplete, so it is left out."), ("Products and customers", "Whole period, December 2009 to December 9, 2011.")]),
        ("Read with care", [("Duplicates", "34,335 exact duplicate lines were removed. They would add £496,300 to gross sales."), ("Two large reversals", "Two orders of over 70,000 units were reversed within minutes. They make up 16.8% of all cancelled value. That is an observation, not proof of wrongdoing.")]),
        ("Source", [("Data", "UCI Online Retail II, a UK online gift retailer.")])])

    # ---- Calc
    ca.set_column("A:AF", 14)
    ca.write("A1", "Match"); ca.write_formula("B1", f'=IF(CountryPick="{ALL}","*",CountryPick)'); wb.define_name("Crit", "=Calc!$B$1")
    span = lambda y: f'tblBilling[Month],">="&DATE({y},1,1),tblBilling[Month],"<="&DATE({y},11,1)'
    B = lambda c, y, who="Crit": f"SUMIFS(tblBilling[{c}],tblBilling[Country],{who},{span(y)})"
    ca.write_row("A2", ["Measure", 2011, 2010])
    for r, c in enumerate(["Gross sales", "Cancelled", "Bad debt", "Net billed", "No customer ID", "Sales invoices", "Cancellations"], 2):
        ca.write(r, 0, c); ca.write_formula(r, 1, "=" + B(c, 2011)); ca.write_formula(r, 2, "=" + B(c, 2010))
    ca.write_row("E1", ["Month", "2010", "2011", "Rate 2010", "Rate 2011"])
    for q in range(1, 12):
        ca.write_formula(q, 4, f'=TEXT(DATE(2000,{q},1),"mmm")')
        for j, y in enumerate((2010, 2011)):
            v = lambda c: f"SUMIFS(tblBilling[{c}],tblBilling[Country],Crit,tblBilling[Month],DATE({y},{q},1))"
            ca.write_formula(q, 5 + j, f"={v('Gross sales')}"); ca.write_formula(q, 7 + j, f"=IFERROR({v('Cancelled')}/{v('Gross sales')},0)")
    ca.write_row("K1", ["Product", "Cancelled"])
    for r in range(8):
        k.put(ca, r + 1, 10, f"@=INDEX(SORTBY(tblProducts[Product],tblProducts[Cancelled],-1),{r + 1})", f()); ca.write_formula(r + 1, 11, f"=LARGE(tblProducts[Cancelled],{r + 1})")
    ca.write("N1", "Largest cancellations")
    ca.write_dynamic_array_formula("N2", '=IFERROR(INDEX(SORT(FILTER(tblInvoices[],(tblInvoices[Type]="Cancellation")*((CountryPick="' + ALL + '")+(tblInvoices[Country]=CountryPick))),6,-1),SEQUENCE(8),{1,2,3,4,6}),"")', f())
    ca.write("T1", "Countries")
    names = sorted(bill.country.unique())
    for r, s in enumerate([ALL, *names], 1):
        ca.write(r, 19, s)
    ca.write_row("V1", ["Month", "Sales", "Cancelled"])
    months = sorted(bill.month.unique())
    for r, mo in enumerate(months, 2):
        k.put(ca, r - 1, 21, pd.Timestamp(mo), f(num_format="mmm yyyy"))
        for j, ty in enumerate(("Sale", "Cancellation")):
            ca.write_formula(r - 1, 22 + j, f'=SUMIFS(tblInvoices[Value],tblInvoices[Customer],Pick,tblInvoices[Type],"{ty}",tblInvoices[Date],">="&V{r},tblInvoices[Date],"<"&EDATE(V{r},1))')

    # ---- Countries and Products
    head = "January to November 2011, compared with the same months of 2010."
    k.band(co, "Billing by country", head); co.set_column("A:A", 2.5)
    order = bill[(bill.month >= "2011-01-01") & (bill.month < "2011-12-01")].groupby("country").gross.sum().reindex(names).fillna(0).sort_values(ascending=False)
    C = lambda c, y=2011: B(c, y, "[@Country]")
    k.table(co, "tblCountries", pd.DataFrame({"country": order.index}), [("country", "Country", 24, "General", 0, None), (None, "Gross sales", 15, GBP, 1, "=" + C("Gross sales")), (None, "Share", 9, K.PCT1, 1, "=[@[Gross sales]]/SUM([Gross sales])"),
        (None, "Vs year before", 13, "▲ 0%;▼ 0%;0%", 1, f'=IFERROR(IF([@[Gross sales]]/{C("Gross sales", 2010)}>11,"new",[@[Gross sales]]/{C("Gross sales", 2010)}-1),"new")'), (None, "Cancelled", 14, GBP, 1, "=" + C("Cancelled")), (None, "Cancellation rate", 13, K.PCT1, 1, "=IFERROR([@Cancelled]/[@[Gross sales]],0)"),
        (None, "Net billed", 15, GBP, 1, "=" + C("Net billed")), (None, "Sales invoices", 12, K.INT, 1, "=" + C("Sales invoices"))], row=3, first=1, height=40, plain=True)
    e = 4 + len(names)
    k.hairlines(co, f"B5:I{e}", "$B5"); k.databar(co, f"C5:C{e}")
    k.band(pr, "Products with the most cancelled value", "December 2009 to December 9, 2011."); pr.set_column("A:A", 2.5)
    top = prod.sort_values("cancelled", ascending=False).reset_index(drop=True)
    k.table(pr, "tblProducts", top, [("product", "Product", 58, "General", 0, None), m("gross", "Gross sales", 15), m("cancelled", "Cancelled", 15), (None, "Cancellation rate", 13, K.PCT1, 1, "=[@Cancelled]/[@[Gross sales]]"), (None, "Share of cancelled", 13, K.PCT1, 1, "=[@Cancelled]/SUM([Cancelled])")], row=3, first=1, height=40, plain=True)
    ep = 4 + len(top)
    k.hairlines(pr, f"B5:F{ep}", "$B5"); k.databar(pr, f"D5:D{ep}")
    hot = lambda w, rng: [w.conditional_format(rng, {"type": "cell", "criteria": ">=", "value": v, "format": wb.add_format({"bg_color": K.PILLS[p][0], "font_color": K.PILLS[p][1], "bold": True})}) for v, p in ((.2, "bad"), (.1, "warn"))]
    hot(co, f"G5:G{e}"); hot(pr, f"E5:E{ep}")
    for w in (co, pr):
        w.freeze_panes(4, 2); w.set_landscape(); w.fit_to_pages(1, 0); w.hide_row_col_headers(); w.set_default_row(20)

    k.listing(cx, "Largest cancellations", f"The {SHOW} cancelled invoices with the highest value, whole period.", [("Invoice", 14, "General", 0), ("Date", 16, K.DATE, 0), ("Customer", 20, "General", 0), ("Country", 22, "General", 0), ("Value", 16, GBP, 1), ("Lines", 10, "0", 1)], SHOW,
              f'=INDEX(SORT(FILTER(tblInvoices[],tblInvoices[Type]="Cancellation"),6,-1),SEQUENCE({SHOW}),{{1,2,3,4,6,7}})', bars=("G",))

    # ---- Dashboard
    k.page(db, 34)
    k.band(db, "Billing operations", head)
    k.picker(db, "Country", ALL, f"=Calc!$T$2:$T${len(names) + 2}", "CountryPick")
    vs = '▲ 0.0% "vs 2010";▼ 0.0% "vs 2010";"Same as 2010"'; pts = '▲ 0.0 "pts vs 2010";▼ 0.0 "pts vs 2010";"Same as 2010"'
    g = lambda r: f'=IFERROR(ROUND(Calc!$B${r}/Calc!$C${r}-1,3),"No 2010 sales")'
    rate = lambda r: (f'=IFERROR(Calc!$B${r}/Calc!$B$3,0)', f'=IFERROR(ROUND((Calc!$B${r}/Calc!$B$3-Calc!$C${r}/Calc!$C$3)*100,1),"No 2010 sales")')
    k.card(db, 0, "Gross sales", "=Calc!$B$3", GM, g(3), K.BLUE, vs, signed="up"); k.card(db, 1, "Net billed", "=Calc!$B$6", GM, g(6), K.GREEN, vs, signed="up")
    k.card(db, 2, "Cancellation rate", rate(4)[0], K.PCT1, rate(4)[1], K.RED, pts, signed="down"); k.card(db, 3, "Sales invoices", "=Calc!$B$8", K.INT, g(8), K.NAVY, vs, signed="up")
    k.card(db, 4, "Sales with no customer ID", rate(7)[0], K.PCT1, rate(7)[1], K.AMBER, pts, signed="down")
    for r in range(7, 23):
        db.set_row(r, 13.5)
    db.set_row(23, 12)
    k.line(db, "B8", "Gross sales by month", "=Calc!$E$2:$E$12", [("2010", "=Calc!$F$2:$F$12", K.GREY, False), ("2011", "=Calc!$G$2:$G$12", K.BLUE, True)], GM, (K.WL, 288))
    k.line(db, "K8", "Cancellation rate by month", "=Calc!$E$2:$E$12", [("2010", "=Calc!$H$2:$H$12", K.GREY, False), ("2011", "=Calc!$I$2:$I$12", K.RED, True)], "0%", (K.WR, 288), every=2)
    c = lambda col, i: f"=Calc!${col}${i + 2}"
    k.panel(db, 24, "Largest cancellations, whole period", [(1, 1, "Invoice", 0), (2, 4, "Customer", 0), (5, 5, "Date", 1), (8, 8, "Value", 1)], [[(c("N", i), "General", False), (c("P", i), "General", False), (c("O", i), K.DATE, False), (c("R", i), GBP, True)] for i in range(8)], link=("Large Cancellations", "Top 50"))
    k.bars(db, "K25", "Most cancelled products, all countries", "=Calc!$K$2:$K$9", [("Cancelled", "=Calc!$L$2:$L$9", K.RED)], GM, (K.WR, 325), left=.44)

    # ---- Customer lookup
    k.page(lk, 23)
    k.band(lk, "Customer lookup", "Pick a customer in the yellow cell.")
    k.picker(lk, None, "=INDEX(CustomerNames,1)", "=CustomerNames", "Pick", wide=True)
    X = lambda h: f"XLOOKUP(Pick,tblCustomers[Customer],tblCustomers[{h}])"
    k.card(lk, 0, "Gross sales", "=" + X("Gross sales"), GM, f'="Number "&MATCH(Pick,tblCustomers[Customer],0)&" of "&TEXT(ROWS(tblCustomers[Customer]),"#,##0")', K.BLUE)
    k.card(lk, 1, "Net billed", "=" + X("Net billed"), GM, "=" + X("Country"), K.GREEN)
    k.card(lk, 2, "Cancellation rate", f"={X('Cancelled')}/{X('Gross sales')}", K.PCT1, '="All customers: "&TEXT(SUM(tblCustomers[Cancelled])/SUM(tblCustomers[Gross sales]),"0.0%")', K.RED)
    k.card(lk, 3, "Sales invoices", "=" + X("Invoices"), K.INT, f'="Average £"&TEXT({X("Gross sales")}/{X("Invoices")},"#,##0")', K.NAVY)
    k.card(lk, 4, "Last order", "=" + X("Last order"), K.DATE, f'={X("Days since")}&" days before the data ends"', K.AMBER, size=18)
    q = len(months) + 1
    k.line(lk, "B8", "Sales and cancellations by month", f"=Calc!$V$2:$V${q}", [("Sales", f"=Calc!$W$2:$W${q}", K.BLUE, True), ("Cancelled", f"=Calc!$X$2:$X${q}", K.RED, False)], GM, (K.WL + K.WR + 17, 384), every=3, date="mmm yyyy")
    k.explore(ex, "Explore invoices", "Click a type, year or country to filter every table and the chart.", {0: 2.5, 1: 24, **{c: 14 for c in range(2, 7)}, 7: 3, 8: 22, **{c: 14 for c in range(9, 13)}, 13: 2.5})
    db.activate(); wb.close()


if __name__ == "__main__":
    d = load()
    j = d[0][(d[0].month >= "2011-01-01") & (d[0].month < "2011-12-01")]
    y = pd.read_csv(DATA / "year_over_year_jan_nov.csv").iloc[1]
    assert abs(j.gross.sum() - y.gross_sales_gbp) < 1 and abs(j.cancelled.sum() - y.cancellation_value_gbp) < 1 and abs(j.net.sum() - y.net_billed_value_gbp) < 1, (j[["gross", "cancelled", "net"]].sum(), y)
    K.build(OUT, lambda p: write(p, *d), sheet="Explore", source="tblInvoices",
            pivots=[dict(cell="B14", name="MonthByYear", row="Month", col="Year", values=[("Net value", "Net billed", "sum", GBP)], order=MONTHS),
                    dict(cell="I14", name="ByType", row="Type", values=[("Invoice", "Invoices", "count", K.INT), ("Value", "Value ", "sum", GBP), ("Value", "Average", "avg", GBP)], grand=False),  # sales and cancellations must not be added
                    dict(cell="I23", name="TopCountries", row="Country", values=[("Net value", "Net billed", "sum", GBP), ("Invoice", "Invoices", "count", K.INT), ("Net value", "Average", "avg", GBP)], top=5, total="Top 5 total"),
                    dict(cell="B32", name="TopCustomers", row="Customer", values=[("Net value", "Net billed", "sum", GBP), ("Invoice", "Invoices", "count", K.INT), ("Net value", "Average", "avg", GBP)], top=10, total="Top 10 total")],
            titles={"B13": "Net billed by month and year", "I13": "Sales and cancellations", "I22": "Top 5 countries", "B31": "Top 10 customers"},
            slicers={"from": "B4", "to": "M4", "fields": [("Type", 1, .8, 18, ["Sale", "Cancellation", "Bad debt", "Other"]), ("Year", 3, 1.0, 30), ("Country", 4, 3.0, 22)]},
            chart=dict(pivot="MonthByYear", box=("I31", "M44"), title="Net billed by month and year", kind=51, format=GM, colors=[K.GREY, K.PALEBLUE, K.BLUE]))
    bad = K.errors(OUT)
    assert not bad, bad[:5]
