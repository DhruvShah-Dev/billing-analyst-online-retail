"""Shared building blocks that write a Power BI project (PBIP): model, measures, theme and report pages."""
import base64
import gzip
import json
import shutil
import uuid
from pathlib import Path

NAVY, BLUE, PALEBLUE = "#0E3D7E", "#257DE0", "#B6D5F8"
INK, MUTED, HAIR, PAGE, WHITE = "#191919", "#5B6470", "#E3E8EF", "#F3F6FA", "#FFFFFF"
GREEN, AMBER, RED, GREY, ORANGE, TEAL = "#0AAC23", "#FBB315", "#DC3C3D", "#98A2B3", "#F47230", "#00B894"
UP, DOWN, SUBTLE = "#006C10", "#A32021", "#DCE9FA"
PILLS = {"good": ("#DFF5E3", "#006C10"), "warn": ("#FFF0CC", "#7A5200"), "bad": ("#FBE1E1", "#A32021"), "none": ("#EAEDF1", "#475467"), "info": ("#DCEBFC", "#0E3D7E")}
S = "https://developer.microsoft.com/json-schemas/fabric/"
M = "Key measures"  # Power BI reserves the name Measures
M_TYPE = {"string": "type text", "int64": "Int64.Type", "double": "type number", "dateTime": "type date", "boolean": "type logical"}
# commas written out, so numbers look the same whatever the reader's regional settings
INT = 'VAR v = ABS(SELECTEDMEASURE()) RETURN SWITCH(TRUE(), v >= 999999.5, "#\\,###\\,##0", v >= 999.5, "#\\,##0", "0")'
USD = 'VAR v = ABS(SELECTEDMEASURE()) RETURN SWITCH(TRUE(), v >= 999999.5, "\\$#\\,###\\,##0", v >= 999.5, "\\$#\\,##0", "\\$0")'


def short(prefix="", decimals=2):
    """Dynamic format for cards and chart labels: 8.45M, 756K, 120. The text is built whole, so regional settings cannot change it."""
    d = "0" + ("." + "0" * decimals if decimals else "")
    return (f'VAR v = SELECTEDMEASURE() VAR a = ABS(v) RETURN """" & IF(v < 0, "-") & "{prefix}" & SWITCH(TRUE(), a >= 999500000, FORMAT(a / 1000000000, "{d}") & "B", a >= 999500, FORMAT(a / 1000000, "{d}") & "M", '
            f'a >= 999.5, FORMAT(a / 1000, "0") & "K", FORMAT(a, "0")) & """"')


AXIS_INT, AXIS_USD, P0, P1, P2 = "#,0", "\\$#,0", "0%", "0.0%", "0.00%"

lit = lambda v: {"expr": {"Literal": {"Value": v}}}
color = lambda h: {"solid": {"color": lit(f"'{h}'")}}
num = lambda v: lit(f"{v}D")
txt = lambda s: lit("'" + s.replace("'", "''") + "'")
yes, no = lit("true"), lit("false")
props = lambda sel=None, **k: {"properties": k, **({"selector": sel} if sel else {})}
DEF = {"id": "default"}
SEMI, REG = lit("'''Segoe UI Semibold'', wf_segoe-ui_semibold, helvetica, arial, sans-serif'"), lit("'''Segoe UI'', wf_segoe-ui_normal, helvetica, arial, sans-serif'")


def col(t, c, label=None):
    return {**({"displayName": label} if label else {}), "field": {"Column": {"Expression": {"SourceRef": {"Entity": t}}, "Property": c}}, "queryRef": f"{t}.{c}", "nativeQueryRef": c}


def m_(x, label=None):
    return {**({"displayName": label} if label else {}), "field": {"Measure": {"Expression": {"SourceRef": {"Entity": M}}, "Property": x}}, "queryRef": f"{M}.{x}", "nativeQueryRef": x}


by_measure = lambda m: {"solid": {"color": {"expr": m_(m)["field"]}}}
meta = lambda f: {"metadata": f["queryRef"] if isinstance(f, dict) else f"{M}.{f}"}


# ---------- visuals ----------
def visual(vid, kind, box, roles=None, title=None, sort=None, objects=None, filters=None, container=None, alt=None):
    x, y, w, h = box
    v = {"visualType": kind, "drillFilterOtherVisuals": True}
    if roles:
        v["query"] = {"queryState": {r: {"projections": p} for r, p in roles.items()}}
        if sort:
            v["query"]["sortDefinition"] = {"sort": [{"field": sort[0]["field"], "direction": sort[1]}]}
    if objects:
        v["objects"] = objects
    c = dict(container or {})
    if title is not None:
        c["title"] = [props(show=yes, text=txt(title))] if title else [props(show=no)]
    if alt or title:
        c["general"] = [props(altText=txt(alt or title))]
    if c:
        v["visualContainerObjects"] = c
    d = {"$schema": S + "item/report/definition/visualContainer/2.11.0/schema.json", "name": vid, "position": {"x": x, "y": y, "z": 0, "height": h, "width": w, "tabOrder": 0}, "visual": v}
    if filters:
        d["filterConfig"] = {"filters": filters}
    return d


BARE = {"background": [props(show=no)], "border": [props(show=no)], "padding": [props(top=num(0), bottom=num(0), left=num(0), right=num(0))]}


def text(vid, box, s, size=20, ink=INK, bold=True, fill=None):
    runs = s if isinstance(s, list) else [[(s, bold)]]
    paras = [{"textRuns": [{"value": a, "textStyle": {"fontFamily": "Segoe UI Semibold" if b else "Segoe UI", "fontSize": f"{size}pt", "color": ink}} for a, b in p]} for p in runs]
    c = {**BARE, **({"background": [props(show=yes, color=color(fill), transparency=num(0))], "padding": [props(top=num(12), bottom=num(12), left=num(16), right=num(16))]} if fill else {})}
    return visual(vid, "textbox", box, objects={"general": [{"properties": {"paragraphs": paras}}]}, container=c)


def block(vid, box, fill):
    return visual(vid, "shape", box, objects={"shape": [props(tileShape=lit("'rectangle'"))], "fill": [props(show=yes), props(DEF, fillColor=color(fill), transparency=num(0))], "outline": [props(show=no)]}, container=BARE)


def number(vid, box, m, size, ink=None, bold=True, fill=WHITE):
    """A single value or line of text, without a frame."""
    return visual(vid, "cardVisual", box, {"Data": [m_(m)]}, title="", alt=m, container=BARE, objects={
        "layout": [props(DEF, cellPadding=num(0), paddingUniform=num(0), backgroundShow=no)], "padding": [props(DEF, paddingUniform=num(0))],
        "value": [props(DEF, fontSize=num(size), fontColor=ink or color(INK), bold=no, fontFamily=SEMI if bold else REG, horizontalAlignment=lit("'left'"), labelDisplayUnits=lit("1D"))],
        "label": [props(DEF, show=no)], "outline": [props(DEF, show=no)], "fillCustom": [props(DEF, show=yes, fillColor=color(fill), transparency=num(0))]})


def kpi(i, k, n, label, m, note, accent, ink=None, size=22):
    """White card: accent line, label, value, one line of context. ink: a measure that returns the note colour."""
    w = (1232 - 12 * (n - 1)) / n
    x, y, key = 24 + (w + 12) * k, 84, f"p{i}k{k}"
    return [block(key + "bg", (x, y, w, 100), WHITE), block(key + "accent", (x, y, w, 4), accent), text(key + "label", (x + 16, y + 13, w - 24, 22), label, 10, MUTED, False),
            number(key + "value", (x + 16, y + 35, w - 24, 36), m, size), number(key + "note", (x + 16, y + 72, w - 24, 20), note, 10, by_measure(ink) if ink else color(MUTED), bool(ink))]


def band(i, title, sub, width=780):
    """Navy title band; sub is plain text, or [measure name]."""
    out = [block(f"band{i}", (0, 0, 1280, 72), NAVY), text(f"title{i}", (24, 6, 640, 36), title, 18, WHITE)]
    out.append(number(f"sub{i}", (24, 42, width, 22), sub[1:-1], 11, color(SUBTLE), False, fill=NAVY) if sub.startswith("[") else text(f"sub{i}", (24, 38, width, 28), sub, 11, SUBTLE, False))
    return out


# ---------- filters ----------
def only(f, values, fid):
    """Basic filter: the column is one of the values."""
    c = f["field"]["Column"]
    t, name = c["Expression"]["SourceRef"]["Entity"], c["Property"]
    lits = [v if not isinstance(v, str) else f"'{v}'" for v in values]
    lits = [("true" if v else "false") if isinstance(v, bool) else (f"{v}L" if isinstance(v, int) else v) for v in lits]
    return {"name": fid, "field": f["field"], "type": "Categorical",
            "filter": {"Version": 2, "From": [{"Name": "f", "Entity": t, "Type": 0}],
                       "Where": [{"Condition": {"In": {"Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "f"}}, "Property": name}}], "Values": [[{"Literal": {"Value": v}}] for v in lits]}}}]}}


def top_n(f, measure, n, fid):
    c0 = f["field"]["Column"]
    t, name = c0["Expression"]["SourceRef"]["Entity"], c0["Property"]
    ref = lambda src: {"SourceRef": {"Source": src}}
    c = {"Column": {"Expression": ref("d"), "Property": name}}
    sub = {"Version": 2, "From": [{"Name": "d", "Entity": t, "Type": 0}, {"Name": "m", "Entity": M, "Type": 0}],
           "Select": [{**c, "Name": "field"}], "OrderBy": [{"Direction": 2, "Expression": {"Measure": {"Expression": ref("m"), "Property": measure}}}], "Top": n}
    return {"name": fid, "field": f["field"], "type": "TopN",
            "filter": {"Version": 2, "From": [{"Name": "subquery", "Expression": {"Subquery": {"Query": sub}}, "Type": 2}, {"Name": "d", "Entity": t, "Type": 0}],
                       "Where": [{"Condition": {"In": {"Expressions": [c], "Table": ref("subquery")}}}]}}


def slicer(vid, box, field, label=None, sync=None, default=None):
    """Drop-down in the title band. default: pick this value and allow one choice only."""
    label = label or field["nativeQueryRef"]
    objects = {"data": [props(mode=lit("'Dropdown'"))], "header": [props(show=yes, fontColor=color(SUBTLE), textSize=num(9), text=txt(label))],
               "items": [props(fontColor=color(INK), background=color(WHITE), textSize=num(10))]}
    if default is not None:
        objects["general"] = [{"properties": {"filter": {"filter": only(field, [default], "x")["filter"]}}}]
        objects["selection"] = [props(singleSelect=yes)]
    d = visual(vid, "slicer", box, {"Values": [field]}, title="", objects=objects, container=BARE, alt=f"Choose {label.lower()}")
    if sync:
        d["visual"]["syncGroup"] = {"groupName": sync, "fieldChanges": True, "filterChanges": True}
    return d


# ---------- charts and tables ----------
value_is = lambda f, v: {"data": [{"scopeId": {"Comparison": {"ComparisonKind": 0, "Left": f["field"], "Right": {"Literal": {"Value": v if not isinstance(v, str) else f"'{v}'"}}}}}]}
CELL = {"data": [{"dataViewWildcard": {"matchingOption": 1}}]}
LABELS = {"labels": [props(show=yes, fontSize=num(10), color=color(INK), fontFamily=SEMI, labelDisplayUnits=lit("1D"), labelPosition=lit("'OutsideEnd'"))]}


def bars(vid, box, title, cat, measures, sort=None, colors=None, by=None, filters=None, margin=38, column=False, hi=None, order=None):
    """Horizontal bars (or columns). measures: [(measure, label, colour)]; by: {category value: colour}."""
    many = len(measures) > 1
    o = {"categoryAxis": [props(showAxisTitle=no, maxMarginFactor=lit(f"{margin}L"), fontSize=num(10), labelColor=color(INK), innerPadding=lit("30L"), gridlineShow=no, **({"axisType": lit("'Categorical'")} if column else {}))],
         "valueAxis": [props(show=no, gridlineShow=no, showAxisTitle=no, start=num(0), **({"end": num(hi)} if hi else {}))], **LABELS,
         "dataPoint": [props(value_is(cat, k), fill=color(c)) for k, c in by.items()] if by else [props(meta(m), fill=color(c)) for m, _, c in measures] if many else [props(fill=color(measures[0][2]))],
         "legend": [props(show=yes, position=lit("'Top'"), showTitle=no, fontSize=num(9), labelColor=color(MUTED)) if many else props(show=no)]}
    kind = ("clusteredColumnChart" if column else "clusteredBarChart") if many else ("columnChart" if column else "barChart")
    return visual(vid, kind, box, {"Category": [cat], "Y": [m_(m, l) for m, l, _ in measures]}, title, sort or (m_(measures[0][0]), "Descending"), objects=o, filters=filters)


def line(vid, box, title, cat, measures, filters=None, lo=0, hi=None, dates=False, series=None, colors=None):
    """measures: [(measure, label, colour, strong?)]; or one measure split by series with colors {value: colour}.
    dates: treat the category as a date axis, which spaces its own labels."""
    o = {"categoryAxis": [props(showAxisTitle=no, axisType=lit("'Scalar'" if dates else "'Categorical'"), gridlineShow=no, labelColor=color(MUTED), fontSize=num(9))],
         "valueAxis": [props(showAxisTitle=no, gridlineShow=yes, gridlineColor=color(HAIR), gridlineStyle=lit("'solid'"), labelColor=color(MUTED), fontSize=num(9), **({"start": num(lo)} if lo is not None else {}), **({"end": num(hi)} if hi is not None else {}))],
         "legend": [props(show=yes, position=lit("'Top'"), showTitle=no, fontSize=num(9), labelColor=color(MUTED)) if series or len(measures) > 1 else props(show=no)]}
    if series:
        o["dataPoint"] = [props(value_is(series, k), fill=color(c)) for k, c in colors.items()]
        o["lineStyles"] = [props(strokeWidth=num(3), showMarker=no, lineChartType=lit("'linear'"))]
    else:
        o["dataPoint"] = [props(meta(m), fill=color(c)) for m, _, c, _ in measures]
        o["lineStyles"] = [props(lineChartType=lit("'linear'"))] + [props(meta(m), strokeWidth=num(3 if s else 2), showMarker=yes if s else no, markerSize=num(5)) for m, _, _, s in measures]
    return visual(vid, "lineChart", box, {"Category": [cat], "Y": [m_(m, l) for m, l, *_ in measures], **({"Series": [series]} if series else {})}, title, (cat, "Ascending"), objects=o, filters=filters)


def scatter(vid, box, title, cat, x, y, size=None, series=None, colors=None, xname="", yname="", filters=None, fill=BLUE, labels=False, lo=(None, None)):
    ax = lambda n, s: [props(showAxisTitle=yes, titleText=txt(n), axisTitle=txt(n), gridlineShow=no if s == "x" else yes, gridlineColor=color(HAIR), gridlineStyle=lit("'solid'"), labelColor=color(MUTED), titleColor=color(MUTED), fontSize=num(9), titleFontSize=num(9),
                             **({"start": num(lo[0 if s == "x" else 1])} if lo[0 if s == "x" else 1] is not None else {}))]
    o = {"categoryAxis": ax(xname, "x"), "valueAxis": ax(yname, "y"), "bubbles": [props(bubbleSize=num(-10 if size else -20))], "fillPoint": [props(show=yes)],
         "dataPoint": [props(value_is(series, k), fill=color(c)) for k, c in colors.items()] if series else [props(fill=color(fill))],
         "legend": [props(show=yes, position=lit("'Top'"), showTitle=no, fontSize=num(9), labelColor=color(MUTED)) if series else props(show=no)],
         "categoryLabels": [props(show=yes if labels else no, fontSize=num(9), color=color(INK))]}
    return visual(vid, "scatterChart", box, {"Category": [cat], "X": [x], "Y": [y], **({"Size": [size]} if size else {}), **({"Series": [series]} if series else {})}, title, objects=o, filters=filters)


def table(vid, box, fields, title, sort, filters=None, bars=(), cells=(), right=(), widths=None):
    """Quiet table. bars: fields with data bars; cells: [(field, fill measure or None, ink measure)]; widths: one per field."""
    fmt = [props(meta(f), dataBars={"positiveColor": color(PALEBLUE), "negativeColor": color("#FBE1E1"), "axisColor": color(HAIR), "reverseDirection": no, "hideText": no}) for f in bars]
    fmt += [props(meta(f), alignment=lit("'Right'")) for f in right]
    values = [props(fontSize=num(10), fontColorPrimary=color(INK), fontColorSecondary=color(INK), backColorPrimary=color(WHITE), backColorSecondary=color(WHITE))]
    for f, fill, ink in cells:
        values.append(props({**CELL, **meta(f)}, **({"backColor": by_measure(fill)} if fill else {}), fontColor=by_measure(ink)))
    o = {"values": values, "columnHeaders": [props(fontSize=num(10), fontColor=color(WHITE), backColor=color(NAVY), fontFamily=SEMI, wordWrap=yes, columnAdjustment=lit("'growToFit'"))],
         "grid": [props(gridVertical=no, gridHorizontal=yes, gridHorizontalColor=color(HAIR), gridHorizontalWeight=num(1), rowPadding=num(5), outlineColor=color(HAIR), outlineWeight=num(1))], "total": [props(totals=no)]}
    if fmt:
        o["columnFormatting"] = fmt
    if widths:  # shares of the card width, less its padding and the scroll bar
        assert len(widths) == len(fields), vid
        unit = (box[2] - 52) / sum(widths)
        o["columnWidth"] = [props(meta(f), value=num(int(w * unit))) for f, w in zip(fields, widths)]
    return visual(vid, "tableEx", box, {"Values": fields}, title, sort, objects=o, filters=filters)


def pill_measures(prefix, column, kinds):
    """Fill and text colours for a status column."""
    return [(f"{prefix} {what}", f"SWITCH(SELECTEDVALUE({column}), " + ", ".join(f'"{k}", "{PILLS[v][j]}"' for k, v in kinds.items()) + f', "{PILLS["none"][j]}")', "", "", "Text") for j, what in enumerate(("fill", "ink"))]


# ---------- project files ----------
q = lambda x: x if x.replace("_", "a").isalnum() else "'" + x.replace("'", "''") + "'"


def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(obj if isinstance(obj, str) else json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")


def write_project(folder: Path, name: str, data, frames: dict, tables: dict, relations: list, measures: list, pages: list):
    """data: folder for the model's parquet files, or None to store the data inside the model.
    frames: {table: DataFrame}; tables: {table: [(source column, name, type, {hidden, key, sort, format})]};
    relations: [(many table, column, one table, column)]; measures: [(name, DAX, format, description, folder)];
    pages: [(id, title, [visuals])]. Formats that start with VAR are dynamic."""
    uid = lambda k: str(uuid.uuid5(uuid.NAMESPACE_URL, f"{name}/{k}"))
    if data:
        data.mkdir(parents=True, exist_ok=True)
    source = {}
    for t, df in frames.items():
        df = df[[c[0] for c in tables[t]]]
        if data:
            df.to_parquet(data / f"{t}.parquet", index=False)
            source[t] = [f'Source = Parquet.Document(File.Contents(DataFolder & "\\{t}.parquet")),']
        else:  # the data travels inside the model
            packed = base64.b64encode(gzip.compress(df.to_csv(index=False, lineterminator="\n").encode("utf-8"), mtime=0)).decode()
            source[t] = [f'Text = Csv.Document(Binary.Decompress(Binary.FromText("{packed}", BinaryEncoding.Base64), Compression.GZip), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
                         "Heads = Table.PromoteHeaders(Text, [PromoteAllScalars=true]),", 'Source = Table.ReplaceValue(Heads, "", null, Replacer.ReplaceValue, Table.ColumnNames(Heads)),']
    rep, sem = folder / f"{name}.Report", folder / f"{name}.SemanticModel"
    for d in (rep / "definition", rep / "StaticResources", sem / "definition"):  # generated folders only
        if d.exists():
            shutil.rmtree(d)
    for f in (sem / ".pbi" / "cache.abf",):  # stale data of the previous model
        f.unlink(missing_ok=True)
    dump(folder / f"{name}.pbip", {"$schema": S + "pbip/pbipProperties/1.0.0/schema.json", "version": "1.0", "artifacts": [{"report": {"path": f"{name}.Report"}}], "settings": {"enableAutoRecovery": True}})
    for d, k in ((rep, "Report"), (sem, "SemanticModel")):
        dump(d / ".platform", {"$schema": S + "gitIntegration/platformProperties/2.0.0/schema.json", "metadata": {"type": k, "displayName": name}, "config": {"version": "2.0", "logicalId": uid(k)}})
    dump(sem / "definition.pbism", {"$schema": S + "item/semanticModel/definitionProperties/1.0.0/schema.json", "version": "4.2", "settings": {}})
    D = sem / "definition"
    dump(D / "database.tmdl", "database\n\tcompatibilityLevel: 1606\n")
    dump(D / "model.tmdl", "model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\tsourceQueryCulture: en-US\n\tdataAccessOptions\n\t\tlegacyRedirects\n\t\treturnErrorValuesAsNull\n\n"
         "annotation __PBI_TimeIntelligenceEnabled = 0\n\n" + "\n".join(f"ref table {q(t)}" for t in [M, *tables]) + "\n")
    if data:
        dump(D / "expressions.tmdl", f'expression DataFolder = "{data}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n\tlineageTag: {uid("DataFolder")}\n\n\tannotation PBI_ResultType = Text\n')
    out = [f"table {q(M)}", f"\tlineageTag: {uid(M)}", ""]
    for n, dax, fmt, desc, fold in measures:
        if desc:
            out.append(f"\t/// {desc}")
        dyn = fmt.startswith("VAR")
        out += [f"\tmeasure {q(n)} = {dax}", *([f"\t\tformatString: {fmt}"] if fmt and not dyn else []), f"\t\tdisplayFolder: {fold}", *(["\t\tisHidden"] if fold == "Text" else []), f"\t\tlineageTag: {uid('m' + n)}", "",
                *([f"\t\tformatStringDefinition = {fmt}", ""] if dyn else [])]
    out += ["\tcolumn Blank", "\t\tisHidden", f"\t\tlineageTag: {uid('blank')}", "\t\tsummarizeBy: none", "\t\tisNameInferred", "\t\tsourceColumn: [Blank]", "", f"\tpartition {q(M)} = calculated", "\t\tmode: import", '\t\tsource = ROW("Blank", BLANK())', ""]
    dump(D / "tables" / f"{M}.tmdl", "\n".join(out) + "\n")
    for t, cols in tables.items():
        out = [f"table {q(t)}", f"\tlineageTag: {uid(t)}", ""]
        for c, n, ty, *o in cols:
            o = o[0] if o else {}
            out += [f"\tcolumn {q(n)}", f"\t\tdataType: {ty}", *(["\t\tisHidden"] if o.get("hidden") else []), *(["\t\tisKey"] if o.get("key") else []), *([f"\t\tformatString: {o['format']}"] if o.get("format") else []),
                    f"\t\tlineageTag: {uid(t + n)}", *([f"\t\tdataCategory: {o['category']}"] if o.get("category") else []), "\t\tsummarizeBy: none", f"\t\tsourceColumn: {n}", *([f"\t\tsortByColumn: {q(o['sort'])}"] if o.get("sort") else []), ""]
        types = ", ".join(f'{{"{c}", {M_TYPE[ty]}}}' for c, _, ty, *_ in cols)
        ren = ", ".join(f'{{"{c}", "{n}"}}' for c, n, *_ in cols if n != c)
        out += [f"\tpartition {q(t)} = m", "\t\tmode: import", "\t\tsource =", "\t\t\t\tlet", *(f"\t\t\t\t  {x}" for x in source[t]),
                f'\t\t\t\t  Typed = Table.TransformColumnTypes(Source, {{{types}}}, "en-US"),', f"\t\t\t\t  Renamed = Table.RenameColumns(Typed, {{{ren}}})", "\t\t\t\tin", "\t\t\t\t  Renamed", ""]
        dump(D / "tables" / f"{t}.tmdl", "\n".join(out) + "\n")
    if relations:
        dump(D / "relationships.tmdl", "\n".join(f"relationship {uid(a + b + c)}\n\tfromColumn: {q(a)}.{q(b)}\n\ttoColumn: {q(c)}.{q(d)}\n" for a, b, c, d in relations))

    base = {"visual": "2.11.0", "report": "3.4.0", "page": "2.3.1"}
    solid = lambda h: {"solid": {"color": h}}
    theme = {"name": "Dashboard", "dataColors": [BLUE, ORANGE, TEAL, "#F2A600", "#EE7FAC", "#008A17", "#6A4CE2", "#EC4647"], "background": WHITE, "foreground": INK, "tableAccent": BLUE, "good": GREEN, "neutral": AMBER, "bad": RED,
             "textClasses": {"title": {"fontFace": "Segoe UI Semibold", "fontSize": 12, "color": INK}, "label": {"fontFace": "Segoe UI", "fontSize": 10, "color": MUTED}, "callout": {"fontFace": "Segoe UI Semibold", "fontSize": 22, "color": INK}},
             "visualStyles": {"*": {"*": {"background": [{"show": True, "color": solid(WHITE), "transparency": 0}], "border": [{"show": False}], "dropShadow": [{"show": False}], "padding": [{"top": 10, "bottom": 10, "left": 14, "right": 14}],
                                          "title": [{"fontFamily": "Segoe UI Semibold", "fontSize": 12, "fontColor": solid(INK), "alignment": "left", "titleWrap": True}]}},
                              "page": {"*": {"background": [{"color": solid(PAGE), "transparency": 0}], "outspace": [{"color": solid(PAGE), "transparency": 0}]}}}}
    dump(rep / "StaticResources/RegisteredResources/Dashboard.json", theme)
    dump(rep / "StaticResources/SharedResources/BaseThemes/CY26SU07.json", (Path(__file__).parent / "CY26SU07.json").read_text(encoding="utf-8"))
    dump(rep / "definition.pbir", {"$schema": S + "item/report/definitionProperties/2.0.0/schema.json", "version": "4.0", "datasetReference": {"byPath": {"path": f"../{name}.SemanticModel"}}})
    dump(rep / "definition/version.json", {"$schema": S + "item/report/definition/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    dump(rep / "definition/report.json", {"$schema": S + "item/report/definition/report/3.3.0/schema.json",
         "themeCollection": {"baseTheme": {"name": "CY26SU07", "reportVersionAtImport": base, "type": "SharedResources"}, "customTheme": {"name": "Dashboard.json", "reportVersionAtImport": base, "type": "RegisteredResources"}},
         "resourcePackages": [{"name": "SharedResources", "type": "SharedResources", "items": [{"name": "CY26SU07", "path": "BaseThemes/CY26SU07.json", "type": "BaseTheme"}]},
                              {"name": "RegisteredResources", "type": "RegisteredResources", "items": [{"name": "Dashboard.json", "path": "Dashboard.json", "type": "CustomTheme"}]}],
         "objects": {"outspacePane": [{"properties": {"expanded": lit("false")}}]}, "settings": {"useStylableVisualContainerHeader": True, "defaultDrillFilterOtherVisuals": True, "useEnhancedTooltips": True}})
    ids = []
    for pid, label, vis in pages:
        ids.append(pid)
        flat = [v for item in vis for v in (item if isinstance(item, list) else [item])]
        assert len({v["name"] for v in flat}) == len(flat), f"repeated visual name on {pid}"
        dump(rep / f"definition/pages/{pid}/page.json", {"$schema": S + "item/report/definition/page/2.1.0/schema.json", "name": pid, "displayName": label, "displayOption": "FitToPage", "height": 720, "width": 1280})
        for i, v in enumerate(flat):  # listed back to front, in reading order
            v["position"]["z"] = v["position"]["tabOrder"] = i * 1000
            dump(rep / f"definition/pages/{pid}/visuals/{v['name']}/visual.json", v)
    dump(rep / "definition/pages/pages.json", {"$schema": S + "item/report/definition/pagesMetadata/1.1.0/schema.json", "pageOrder": ids, "activePageName": ids[0]})
    print("wrote", folder / f"{name}.pbip")
