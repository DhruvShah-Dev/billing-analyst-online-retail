from __future__ import annotations

from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import FuncFormatter, PercentFormatter


PROJECT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_DIR / "data" / "processed"
IMAGE_DIR = PROJECT_DIR / "docs" / "images"

NAVY = "#14213D"
BLUE = "#2563EB"
GOLD = "#F59E0B"
SLATE = "#64748B"
GRID = "#D8DEE9"
PAPER = "#FFFFFF"


def money_millions(value: float, _: int) -> str:
    return f"GBP {value / 1_000_000:.1f}M"


def money_thousands(value: float, _: int) -> str:
    return f"GBP {value / 1_000:.0f}k"


def style_axis(axis: plt.Axes) -> None:
    axis.set_facecolor(PAPER)
    axis.grid(axis="y", color=GRID, linewidth=0.8, alpha=0.75)
    axis.spines[["top", "right"]].set_visible(False)
    axis.spines[["left", "bottom"]].set_color(GRID)
    axis.tick_params(colors=SLATE, labelsize=9)
    axis.set_axisbelow(True)


def save_billing_trend() -> None:
    monthly = pd.read_csv(DATA_DIR / "monthly_billing.csv", parse_dates=["month"])

    figure, axes = plt.subplots(
        2,
        1,
        figsize=(12, 7.2),
        sharex=True,
        gridspec_kw={"height_ratios": [2.25, 1], "hspace": 0.12},
    )
    figure.patch.set_facecolor(PAPER)

    top, bottom = axes
    style_axis(top)
    style_axis(bottom)

    top.plot(
        monthly["month"],
        monthly["gross_sales_gbp"],
        color=BLUE,
        linewidth=2.6,
        marker="o",
        markersize=4,
        label="Gross billed sales",
    )
    top.plot(
        monthly["month"],
        monthly["net_billed_value_gbp"],
        color=NAVY,
        linewidth=2.2,
        linestyle="--",
        marker="s",
        markersize=3.5,
        label="Net billed value",
    )
    top.yaxis.set_major_formatter(FuncFormatter(money_millions))
    top.set_ylabel("Monthly value", color=SLATE)
    top.legend(frameon=False, ncol=2, loc="upper left")
    top.set_title(
        "Monthly billing expanded, but cancellation pressure remained volatile",
        loc="left",
        fontsize=16,
        fontweight="bold",
        color=NAVY,
        pad=16,
    )
    top.text(
        0,
        1.02,
        "UCI Online Retail II | December 2009 to December 2011 (partial)",
        transform=top.transAxes,
        color=SLATE,
        fontsize=10,
    )

    bottom.bar(
        monthly["month"],
        monthly["cancellation_rate"],
        width=20,
        color=GOLD,
        alpha=0.9,
        label="Cancellation rate",
    )
    bottom.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    bottom.set_ylabel("Cancellation rate", color=SLATE)
    bottom.xaxis.set_major_locator(mdates.MonthLocator(interval=3))
    bottom.xaxis.set_major_formatter(mdates.DateFormatter("%b\n%Y"))
    bottom.set_xlabel("Invoice month", color=SLATE)

    figure.subplots_adjust(left=0.09, right=0.98, top=0.88, bottom=0.12)
    figure.savefig(IMAGE_DIR / "billing_trend.png", dpi=180, bbox_inches="tight")
    plt.close(figure)


def save_cancellation_risk() -> None:
    risk = pd.read_csv(DATA_DIR / "product_cancellation_risk.csv").head(8).copy()
    risk["label"] = risk["description"].str.title().str.slice(0, 38)
    risk = risk.sort_values("cancellation_value_gbp", ascending=True)

    figure, axis = plt.subplots(figsize=(12, 6.6))
    figure.patch.set_facecolor(PAPER)
    style_axis(axis)
    bars = axis.barh(
        risk["label"],
        risk["cancellation_value_gbp"],
        color=[GOLD if rate >= 0.9 else BLUE for rate in risk["value_cancellation_rate"]],
        height=0.64,
    )
    axis.xaxis.set_major_formatter(FuncFormatter(money_thousands))
    axis.set_xlabel("Cancellation value", color=SLATE)
    axis.set_ylabel("")
    axis.set_title(
        "Two exceptional products dominate cancellation exposure",
        loc="left",
        fontsize=16,
        fontweight="bold",
        color=NAVY,
        pad=16,
    )
    axis.text(
        0,
        1.02,
        "Bars show cancelled value; labels show value cancellation rate",
        transform=axis.transAxes,
        color=SLATE,
        fontsize=10,
    )
    axis.bar_label(
        bars,
        labels=[f"{rate:.1%}" for rate in risk["value_cancellation_rate"]],
        padding=5,
        color=NAVY,
        fontsize=9,
        fontweight="bold",
    )
    axis.set_xlim(0, risk["cancellation_value_gbp"].max() * 1.18)
    figure.subplots_adjust(left=0.31, right=0.97, top=0.86, bottom=0.12)
    figure.savefig(IMAGE_DIR / "cancellation_risk.png", dpi=180, bbox_inches="tight")
    plt.close(figure)


def save_country_performance() -> None:
    countries = pd.read_csv(DATA_DIR / "country_performance.csv")
    countries = (
        countries.loc[countries["country"] != "United Kingdom"]
        .nlargest(8, "net_billed_proxy_gbp")
        .sort_values("net_billed_proxy_gbp", ascending=True)
    )

    figure, axis = plt.subplots(figsize=(12, 6.6))
    figure.patch.set_facecolor(PAPER)
    style_axis(axis)
    bars = axis.barh(
        countries["country"],
        countries["net_billed_proxy_gbp"],
        color=BLUE,
        height=0.64,
    )
    axis.xaxis.set_major_formatter(FuncFormatter(money_thousands))
    axis.set_xlabel("Net billed value proxy", color=SLATE)
    axis.set_ylabel("")
    axis.set_title(
        "Netherlands combines scale with the lowest cancellation rate",
        loc="left",
        fontsize=16,
        fontweight="bold",
        color=NAVY,
        pad=16,
    )
    axis.text(
        0,
        1.02,
        "Top non-UK markets by net billed value; labels show cancellation rate",
        transform=axis.transAxes,
        color=SLATE,
        fontsize=10,
    )
    axis.bar_label(
        bars,
        labels=[f"{rate:.1%}" for rate in countries["cancellation_rate"]],
        padding=5,
        color=NAVY,
        fontsize=9,
        fontweight="bold",
    )
    axis.set_xlim(0, countries["net_billed_proxy_gbp"].max() * 1.17)
    figure.subplots_adjust(left=0.2, right=0.97, top=0.86, bottom=0.12)
    figure.savefig(IMAGE_DIR / "country_performance.png", dpi=180, bbox_inches="tight")
    plt.close(figure)


def main() -> None:
    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "axes.titleweight": "bold",
            "figure.dpi": 120,
        }
    )
    save_billing_trend()
    save_cancellation_risk()
    save_country_performance()
    print(f"Created README charts in {IMAGE_DIR}")


if __name__ == "__main__":
    main()

