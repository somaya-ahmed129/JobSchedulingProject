"""Results page (tab 3): shows one algorithm's schedule as a Gantt chart plus its numbers.

main calls  set_results(problem, results)  when the Algorithms page finishes:
    problem : models.problem.Problem
    results : {algorithm name: result dict from gui/runners.py}
Used keys of a result: schedule, makespan, runtime, is_valid, stopped (optional).
"""
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from gui.scrollable_figure import ScrollableFigure     # MODIFIED: chart can scroll sideways
from visualization.gantt_chart import draw_gantt, draw_message

PX_PER_UNIT = 4         # ADDED: chart width per time unit; wider charts get a scrollbar
LABEL_SPACE = 110       # ADDED: extra pixels for the machine names on the left


def utilization(problem, schedule, makespan):
    """Busy time of all machines / available time (capacity x makespan), as a percentage."""
    if not schedule or not makespan:
        return 0.0
    busy = sum(end - start for _, start, end in schedule)
    available = sum(problem.machine_capacities.values()) * makespan
    return 100.0 * busy / available


class ResultsFrame(ttk.Frame):
    def __init__(self, parent, on_compare=None):
        super().__init__(parent, padding=10)
        self.on_compare = on_compare    # called when "Compare all" is pressed
        self.problem = None
        self.results = {}
        self.algo_var = tk.StringVar()
        self.makespan_var = tk.StringVar(value="-")
        self.runtime_var = tk.StringVar(value="-")
        self.util_var = tk.StringVar(value="-")
        self.status = tk.StringVar(value="No results yet. Run an algorithm first.")
        self._build()

    # ---------- layout ----------
    def _build(self):
        ttk.Style().configure("Bold.TLabel", font=("Segoe UI", 9, "bold"))

        top = ttk.Frame(self)
        top.pack(fill="x")
        ttk.Label(top, text="Algorithm:").pack(side="left")
        self.combo = ttk.Combobox(top, textvariable=self.algo_var, state="readonly", width=20)
        self.combo.pack(side="left", padx=(6, 14))
        self.combo.bind("<<ComboboxSelected>>", lambda e: self._show(self.algo_var.get()))
        for text, var in (("Makespan:", self.makespan_var), ("Runtime:", self.runtime_var),
                          ("Utilization:", self.util_var)):
            ttk.Label(top, text=text).pack(side="left", padx=(0, 3))
            ttk.Label(top, textvariable=var, style="Bold.TLabel").pack(side="left", padx=(0, 12))

        # bottom parts are packed before the chart so the chart never squeezes them out
        ttk.Label(self, textvariable=self.status).pack(side="bottom", anchor="w", pady=(6, 0))
        bar = ttk.Frame(self)
        bar.pack(side="bottom", fill="x", pady=(6, 0))
        ttk.Button(bar, text="Export PNG", command=self.export_png).pack(side="left")
        ttk.Button(bar, text="Compare all →", command=self._compare).pack(side="right")

        # MODIFIED: the chart sits in a scrollable area instead of a fixed-size canvas
        self.chart = ScrollableFigure(self)
        self.chart.pack(fill="both", expand=True, pady=(8, 0))
        self.fig = self.chart.fig
        self.ax = self.fig.add_subplot(111)
        draw_message(self.ax, "No schedule to show yet")

    # ---------- data in ----------
    def set_results(self, problem, results):
        """Called by main with the finished runs. Shows the first algorithm."""
        self.problem = problem
        self.results = results
        names = list(results)
        self.combo["values"] = names
        if names:
            self.algo_var.set(names[0])
            self._show(names[0])

    def _show(self, name):
        result = self.results[name]
        schedule = result.get("schedule") or []
        if not schedule:
            draw_message(self.ax, "No schedule was found.\n"
                                  "(Backtracking: try a larger Max states)")
            self.makespan_var.set("-")
            self.runtime_var.set(f"{result.get('runtime', 0):.2f} s")
            self.util_var.set("-")
            self.status.set("No schedule found.")
            self.chart.set_content_width(0)
        else:
            draw_gantt(self.ax, self.problem, schedule)
            makespan = result["makespan"]
            # ADDED: natural width for the chart; if it is wider than the window, a scrollbar appears
            self.chart.set_content_width(makespan * PX_PER_UNIT + LABEL_SPACE)
            self.makespan_var.set(str(makespan))
            self.runtime_var.set(f"{result['runtime']:.2f} s")
            self.util_var.set(f"{utilization(self.problem, schedule, makespan):.0f}%")
            if result.get("is_valid"):
                text = "Schedule valid ✓ (all constraints satisfied)"
            else:
                text = "Schedule NOT valid ✗"
            if result.get("stopped"):
                text += " - stopped early, best found so far"
            self.status.set(text)
        self.chart.draw()

    # ---------- buttons ----------
    def export_png(self):
        if not self.results:
            messagebox.showinfo("Export PNG", "There is no chart to export yet.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".png",
                                            filetypes=[("PNG image", "*.png")])
        if path:
            self.fig.savefig(path, dpi=150)
            self.status.set(f"Saved {path}")

    def _compare(self):
        if self.on_compare:
            self.on_compare()


if __name__ == "__main__":  # test alone from the project root: python -m gui.results_frame
    from models.job import Job
    from models.operation import Operation
    from models.problem import Problem

    ops0 = [Operation("J0_O0", "J0", "M0", 3, 0), Operation("J0_O1", "J0", "M1", 2, 1)]
    ops1 = [Operation("J1_O0", "J1", "M1", 4, 0), Operation("J1_O1", "J1", "M0", 2, 1)]
    demo = Problem(jobs=[Job("J0", ops0), Job("J1", ops1)], machines=["M0", "M1"])
    fake = {"schedule": [(ops0[0], 0, 3), (ops0[1], 3, 5), (ops1[0], 0, 4), (ops1[1], 5, 7)],
            "makespan": 7, "runtime": 0.84, "is_valid": True}
    root = tk.Tk()
    root.title("Job Scheduling Solver")
    root.geometry("760x520")
    page = ResultsFrame(root)
    page.set_results(demo, {"Genetic Algorithm": fake, "Backtracking": fake})
    page.pack(fill="both", expand=True)
    root.mainloop()