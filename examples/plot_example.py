"""Draw the README chart from the bundled example (simulated data, true lift +210).

    python examples/plot_example.py
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

from openlift.core.features import make_features
from openlift.core.inference import compute_lift
from openlift.core.io import load_data
from openlift.core.model_pymc import build_model, fit_model

ROOT = Path(__file__).resolve().parents[1]
INK, MUTED, GRID, ORANGE, GREY = "#0e0f12", "#5f636b", "#e6e7ea", "#ff5a1f", "#6b7280"


def main():
    wide = load_data(ROOT / "examples/geo_lift_basic/data.csv", "date", "geo", "outcome")
    dates = [pd.Timestamp(d) for d in ("2024-10-01", "2024-12-31", "2025-01-01", "2025-01-21")]
    y_pre, X_pre, dow_pre, y_post, X_post, dow_post, *_ = make_features(
        wide, "Manchester", ["Leeds", "Birmingham", "Bristol"], *dates
    )
    idata = fit_model(build_model(y_pre, X_pre, dow_pre))

    def lift(rows, steps):
        return compute_lift(
            idata, y_post[rows], X_post[rows], dow_post[rows],
            y_pre=y_pre, X_pre=X_pre, dow_pre=dow_pre, steps_ahead=steps,
        )

    daily = [lift(slice(i, i + 1), [i + 1]) for i in range(len(y_post))]
    mean = [m["predicted_outcome_mean"] for m in daily]
    low = [y - m["incremental_outcome_hdi_90"][1] for y, m in zip(y_post, daily)]
    high = [y - m["incremental_outcome_hdi_90"][0] for y, m in zip(y_post, daily)]
    total = lift(slice(None), None)
    lo, hi = total["incremental_outcome_hdi_90"]

    plt.rcParams["font.family"] = ["Poppins", "DejaVu Sans"]
    from matplotlib import font_manager
    for weight in ("Regular", "SemiBold"):
        font_manager.fontManager.addfont(str(ROOT / f"assets/Poppins-{weight}.ttf"))

    post = pd.date_range(dates[2], dates[3])
    shown = wide["Manchester"].loc["2024-12-01":"2025-01-21"]
    fig, ax = plt.subplots(figsize=(11, 5.2), dpi=160)
    fig.subplots_adjust(left=0.06, right=0.84, top=0.78, bottom=0.1)
    ax.fill_between(post, low, high, color=GREY, alpha=0.2, lw=0)
    ax.plot(post, mean, color=GREY, lw=2, ls=(0, (4, 2)))
    ax.plot(shown.index, shown, color=ORANGE, lw=2)
    ax.axvline(dates[2], color=INK, lw=1)
    ax.text(dates[2], 1.02, " Campaign starts", transform=ax.get_xaxis_transform(), color=INK, fontsize=10)
    ax.annotate("Actual sales", (post[-1], y_post[-1]), xytext=(10, 0),
                textcoords="offset points", va="center", color=INK, fontsize=11)
    ax.annotate("Expected without\nthe campaign\n(90% interval)", (post[-1], mean[-1]), xytext=(10, 0),
                textcoords="offset points", va="center", color=MUTED, fontsize=11)
    ax.set_xlim(shown.index[0], post[-1])
    ax.grid(axis="y", color=GRID, lw=1)
    ax.set_axisbelow(True)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, colors=MUTED, labelsize=10)
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.SU, interval=2))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%-d %b"))
    fig.text(0.06, 0.93, f"The campaign added about {total['incremental_outcome_mean']:.0f} sales in three weeks",
             color=INK, fontsize=17, fontweight="semibold")
    fig.text(0.06, 0.875, f"90% interval {lo:.0f} to {hi:.0f}. Simulated example data, true answer 210. Daily sales, Manchester.",
             color=MUTED, fontsize=11)
    out = ROOT / "assets/example-lift.png"
    fig.savefig(out, facecolor="white")
    print(out, total["incremental_outcome_mean"], lo, hi)


if __name__ == "__main__":
    main()
