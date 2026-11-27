
from matplotlib.ticker import MaxNLocator

from visualization.gantt_chart import draw_message

STYLES = {"Genetic Algorithm": ("#e8453c", "-", "GA"),
          "Memetic Algorithm": ("#4285f4", "--", "MA")}


def draw_convergence(ax, histories):
    """histories: {algorithm name: [best makespan of generation 0, 1, 2, ...]}"""
    if not histories:
        draw_message(ax, "No convergence data\n(only GA and MA record it)")
        return
    ax.clear()
    ax.set_axis_on()
    for name, history in histories.items():
        color, style, label = STYLES.get(name, ("#555555", "-", name))
        ax.plot(range(len(history)), history, color=color, linestyle=style,
                linewidth=2, label=label)
    ax.set_xlabel("Generation", fontsize=8)
    ax.set_ylabel("Best makespan", fontsize=8)
    ax.tick_params(labelsize=8)
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax.grid(color="#e0e0e0", linewidth=0.6)
    ax.legend(fontsize=8, frameon=False)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)