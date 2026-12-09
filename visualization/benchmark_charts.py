"""The two charts of the Compare page, for ONE instance (the one that was just run).

values  = {algorithm name: makespan}      optimum = known optimum of the instance, or None
If the optimum is unknown, the best makespan of the three algorithms is used instead
(the chart title says so).
"""
from visualization.gantt_chart import draw_message

COLORS = {"Backtracking": "#5aa469", "Genetic Algorithm": "#3b6ea5", "Memetic Algorithm": "#d1722b"}
SHORT = {"Backtracking": "BT", "Genetic Algorithm": "GA", "Memetic Algorithm": "MA"}
ORDER = ("Backtracking", "Genetic Algorithm", "Memetic Algorithm")


def _prepare(ax, values):
    ax.clear()
    if not values:
        draw_message(ax, "No results yet.\nRun the algorithms first.")
        return None
    ax.set_axis_on()
    names = [a for a in ORDER if a in values] + [a for a in values if a not in ORDER]
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.grid(axis="y", color="#e0e0e0", linewidth=0.6)
    ax.set_axisbelow(True)
    return names


def _bars(ax, names, ys, fmt):
    xs = range(len(names))
    ax.bar(xs, ys, 0.6, color=[COLORS.get(n, "#777") for n in names])
    for x, y in zip(xs, ys):
        ax.annotate(fmt(y), (x, y), ha="center", va="bottom", fontsize=8,
                    xytext=(0, 2), textcoords="offset points")
    ax.set_xticks(list(xs))
    ax.set_xticklabels([SHORT.get(n, n) for n in names], fontsize=9)
    ax.tick_params(labelsize=8)


def draw_makespan_bars(ax, values, optimum=None):
    """Makespan of every algorithm; the optimum is the red dashed line."""
    names = _prepare(ax, values)
    if names is None:
        return
    _bars(ax, names, [values[n] for n in names], lambda y: f"{y:g}")
    reference = optimum or min(values.values())
    ax.axhline(reference, color="crimson", linestyle="--", linewidth=1.6)
    label = "optimum" if optimum else "best found"
    ax.annotate(f"{label} {reference:g}", (len(names) - 0.5, reference), ha="right", va="bottom",
                fontsize=8, color="crimson", xytext=(0, 3), textcoords="offset points")
    ax.set_ylabel("makespan (lower is better)", fontsize=9)
    ax.set_title("Makespan vs. the optimum (red)", fontsize=10, loc="left")


def draw_gap_bars(ax, values, optimum=None):
    """Distance from the optimum in %, one bar per algorithm."""
    names = _prepare(ax, values)
    if names is None:
        return
    reference = optimum or min(values.values())
    _bars(ax, names, [(values[n] - reference) / reference * 100 for n in names],
          lambda y: f"{y:.1f}%")
    ax.set_ylim(bottom=0)
    ax.set_ylabel("gap to optimum (%)" if optimum else "gap to best found (%)", fontsize=9)
    ax.set_title("Gap to optimum" if optimum else "Gap to best found (optimum unknown)",
                 fontsize=10, loc="left")
