import re

from matplotlib.patches import Rectangle
from matplotlib.ticker import MaxNLocator

JOB_COLORS = ["#4285f4", "#e8453c", "#34a853", "#fbbc05",
              "#9c27b0", "#00acc1", "#ff7043", "#8d6e63"]
ROW_FILL = 0.8          # how much of each machine row the bars use (0..1)


def machine_label(machine_id):
    """'M0' -> 'Machine 0'; any other id is shown as it is."""
    m = re.fullmatch(r"M(\d+)", machine_id)
    return f"Machine {m.group(1)}" if m else machine_id


def _assign_lanes(machine_ops):
    """machine_ops: [(op, start, end)] of ONE machine. Returns ({op_id: lane}, lane_count)."""
    lanes, ends = {}, []
    for op, start, end in sorted(machine_ops, key=lambda x: x[1]):
        for lane, lane_end in enumerate(ends):
            if lane_end <= start:
                ends[lane] = end
                lanes[op.op_id] = lane
                break
        else:
            ends.append(end)
            lanes[op.op_id] = len(ends) - 1
    return lanes, max(1, len(ends))


def draw_gantt(ax, problem, schedule):
    ax.clear()
    ax.set_axis_on()
    machines = problem.machines
    job_number = {job.job_id: i for i, job in enumerate(problem.jobs)}
    makespan = max((end for _, _, end in schedule), default=0)

    for row, machine in enumerate(machines):
        machine_ops = [x for x in schedule if x[0].machine_id == machine]
        lanes, lane_count = _assign_lanes(machine_ops)
        height = ROW_FILL / lane_count
        for op, start, end in machine_ops:
            j = job_number[op.job_id]
            y = row + (1 - ROW_FILL) / 2 + lanes[op.op_id] * height
            bar = Rectangle((start, y), end - start, height,
                            facecolor=JOB_COLORS[j % len(JOB_COLORS)],
                            edgecolor="white", linewidth=1.5)
            ax.add_patch(bar)
            label = ax.text(start + 0.1, y + height / 2, f"job({j},{op.order})",
                            va="center", ha="left", fontsize=8, color="#111")
            label.set_clip_path(bar)        # long labels never spill out of a short bar
        ax.axhline(row, color="#d0d0d0", linewidth=0.8)
    ax.axhline(len(machines), color="#d0d0d0", linewidth=0.8)

    ax.set_xlim(0, max(1, makespan))
    ax.set_ylim(len(machines), 0)           # Machine 0 on top
    ax.set_yticks([row + 0.5 for row in range(len(machines))])
    ax.set_yticklabels([machine_label(m) for m in machines])
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax.tick_params(axis="y", length=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)


def draw_message(ax, text):
    """Empty chart with a centred message (used when there is no schedule)."""
    ax.clear()
    ax.axis("off")
    ax.text(0.5, 0.5, text, ha="center", va="center", transform=ax.transAxes, color="#555")


def draw_side_by_side(fig, problem, named_schedules):
    """Several Gantt charts in one row, all on the same time scale (for the Compare page).
    named_schedules: {algorithm name: schedule}"""
    fig.clear()
    axes = fig.subplots(1, len(named_schedules), squeeze=False)[0]
    longest = max(end for schedule in named_schedules.values() for _, _, end in schedule)
    for i, (ax, (name, schedule)) in enumerate(zip(axes, named_schedules.items())):
        draw_gantt(ax, problem, schedule)
        ax.set_xlim(0, max(1, longest))                 # same scale everywhere
        ax.set_title(f"{name} (makespan {max(end for _, _, end in schedule)})", fontsize=9)
        if i > 0:
            ax.set_yticklabels([])                      # machine names only on the first chart
