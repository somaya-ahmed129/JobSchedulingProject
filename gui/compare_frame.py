import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

from evaluation.evaluator import (REPEATS, SHORT, STOCHASTIC, build_rows, export_csv,
                                  repeat_runs, summarize)
from visualization.compare_charts import draw_gap_bars, draw_makespan_bars      # ADDED
from visualization.convergence_chart import draw_convergence
from visualization.gantt_chart import draw_side_by_side


class CompareFrame(ttk.Frame):
    def __init__(self, parent, runners=None):
        super().__init__(parent, padding=10)
        self.runners = runners or {}
        self.problem = None
        self.results = {}
        self.params = {}
        self.rows = []
        self.known_optimum = None       # ADDED: known optimum makespan of the instance (or None)
        self.instance_name = "custom"   # ADDED: shown in the title of the chart window
        self.repeated = {}              # {algorithm name: statistics dict}
        self.queue = queue.Queue()      # messages from the worker thread
        self.stop_event = threading.Event()
        self.worker = None
        self.repeat_text = tk.StringVar()
        self.status = tk.StringVar(value="No results yet. Run the algorithms first.")
        self._build()
        self._update_repeat_text()

    # layout 
    def _build(self):
        ttk.Style().configure("Bold.TLabel", font=("Segoe UI", 9, "bold"))

        # bottom parts first, so the middle part never squeezes them out
        ttk.Label(self, textvariable=self.status).pack(side="bottom", anchor="w", pady=(6, 0))
        bar = ttk.Frame(self)
        bar.pack(side="bottom", fill="x", pady=(6, 0))
        ttk.Button(bar, text="Export CSV", command=self.export).pack(side="left")
        ttk.Button(bar, text="Show Gantt side by side",
                   command=self.show_gantts).pack(side="left", padx=6)
        ttk.Button(bar, text="Show chart", command=self.show_chart).pack(side="left")   # ADDED
        self.repeat_btn = ttk.Button(bar, text=f"Run {REPEATS} times", command=self.run_repeats)
        self.repeat_btn.pack(side="right")

        cols = ("algorithm", "makespan", "gap", "gap_opt", "runtime", "evals")   # MODIFIED: + gap_opt
        self.tree = ttk.Treeview(self, columns=cols, show="headings", height=4)
        for col, text, width in (("algorithm", "Algorithm", 200), ("makespan", "Makespan", 80),
                                 ("gap", "Gap vs best found %", 125),
                                 ("gap_opt", "Gap vs optimum %", 115),
                                 ("runtime", "Runtime", 80), ("evals", "Evaluations", 100)):
            self.tree.heading(col, text=text)
            self.tree.column(col, width=width, stretch=(col == "algorithm"))
        self.tree.pack(fill="x")

        middle = ttk.Frame(self)
        middle.pack(fill="both", expand=True, pady=(10, 0))
        self.fig = Figure(figsize=(4.3, 2.2), dpi=100, layout="tight")
        self.ax = self.fig.add_subplot(111)
        draw_convergence(self.ax, {})
        self.canvas = FigureCanvasTkAgg(self.fig, master=middle)
        self.canvas.get_tk_widget().pack(side="left", fill="both", expand=True)

        side = ttk.Frame(middle)
        side.pack(side="left", fill="y", padx=(14, 0))
        ttk.Label(side, text=f"Repeated runs ({REPEATS})", style="Bold.TLabel").pack(anchor="w")
        ttk.Label(side, textvariable=self.repeat_text, justify="left").pack(anchor="w", pady=4)

    # data in 
    def set_results(self, problem, results, params, known_optimum=None, instance_name="custom"):
        """Called by main with the finished runs (params = algo_page.last_params).
        known_optimum / instance_name come from the Instance page."""
        self.problem, self.results, self.params = problem, results, params
        self.known_optimum, self.instance_name = known_optimum, instance_name
        self.repeated = {}
        self._update_repeat_text()
        self.rows = build_rows(results, params, known_optimum)

        self.tree.delete(*self.tree.get_children())
        for r in self.rows:
            self.tree.insert("", "end", values=(
                r["algorithm"],
                "-" if r["makespan"] is None else r["makespan"],
                "-" if r["gap"] is None else f"{r['gap']:.1f}",
                "-" if r["gap_optimal"] is None else f"{r['gap_optimal']:.1f}",   # ADDED
                "-" if r["runtime"] is None else f"{r['runtime']:.2f} s",
                "-" if r["evaluations"] is None else f"{r['evaluations']:,}"))

        histories = {name: r["history"] for name, r in results.items() if r.get("history")}
        draw_convergence(self.ax, histories)
        self.canvas.draw_idle()
        optimum_text = f"known optimum: {known_optimum}" if known_optimum else "optimum unknown"
        self.status.set(f"Instance {instance_name}: {len(problem.jobs)} jobs, "
                        f"{len(problem.machines)} machines, {optimum_text}")

    def _update_repeat_text(self):
        if not self.repeated:
            self.repeat_text.set(f"Press 'Run {REPEATS} times'\nto fill this in.")
            return
        lines = ["Mean / Best / Worst / Std"]
        for name, s in self.repeated.items():
            lines.append(f"{SHORT.get(name, name)}: {s['mean']:.1f} / {s['best']:g} / "
                         f"{s['worst']:g} / {s['std']:.1f}")
        self.repeat_text.set("\n".join(lines))

    # repeated runs (worker thread) 
    def run_repeats(self):
        if self.worker and self.worker.is_alive():      # the button acts as Stop while running
            self.stop_event.set()
            self.status.set("Stopping...")
            return
        names = [n for n in self.results if n in STOCHASTIC and n in self.runners]
        if not names:
            messagebox.showinfo("Repeated runs",
                                "Run the Genetic or Memetic algorithm first "
                                "(Backtracking always gives the same answer).")
            return
        self.stop_event.clear()
        self.repeated = {}
        self._update_repeat_text()
        self.repeat_btn.config(text="Stop")
        self.worker = threading.Thread(target=self._work, args=(names,), daemon=True)
        self.worker.start()
        self.after(100, self._poll)

    def _work(self, names):
        """Worker thread: only talks to the GUI through the queue."""
        for name in names:
            def progress(done, total, name=name):
                self.queue.put(("progress", name, done, total))
            values = repeat_runs(self.runners[name], self.problem, self.params[name],
                                 REPEATS, self.stop_event, progress)
            stats = summarize(values)
            if stats:
                self.queue.put(("stats", name, stats))
            if self.stop_event.is_set():
                break
        self.queue.put(("finished",))

    def _poll(self):
        try:
            while True:
                msg = self.queue.get_nowait()
                if msg[0] == "progress":
                    self.status.set(f"{msg[1]}: run {msg[2]} / {msg[3]}")
                elif msg[0] == "stats":
                    self.repeated[msg[1]] = msg[2]
                    self._update_repeat_text()
                elif msg[0] == "finished":
                    self.repeat_btn.config(text=f"Run {REPEATS} times")
                    self.status.set("Repeated runs finished." if not self.stop_event.is_set()
                                    else "Repeated runs stopped.")
                    return
        except queue.Empty:
            pass
        self.after(100, self._poll)

    # buttons 
    def export(self):
        if not self.rows:
            messagebox.showinfo("Export CSV", "There is nothing to export yet.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv",
                                            filetypes=[("CSV file", "*.csv")])
        if path:
            export_csv(path, self.rows, self.repeated)
            self.status.set(f"Saved {path}")

    def show_gantts(self):
        schedules = {name: r["schedule"] for name, r in self.results.items()
                     if r.get("schedule")}
        if not schedules:
            messagebox.showinfo("Gantt", "There are no schedules to show yet.")
            return
        window = tk.Toplevel(self)
        window.title("Gantt charts side by side")
        window.geometry("1100x380")
        fig = Figure(figsize=(11, 3.8), dpi=100, layout="tight")
        draw_side_by_side(fig, self.problem, schedules)
        canvas = FigureCanvasTkAgg(fig, master=window)
        canvas.get_tk_widget().pack(fill="both", expand=True)
        canvas.draw()

    # ADDED: "Show chart" button: makespan vs the optimum + gap to the optimum, per problem
    def show_chart(self):
        if not self.rows:
            messagebox.showinfo("Chart", "There are no results to show yet.")
            return
        window = tk.Toplevel(self)
        window.title(f"Comparison charts - {self.instance_name}")
        window.geometry("1000x560")
        fig = Figure(figsize=(10, 5.2), dpi=100, layout="tight")
        values = {r["algorithm"]: r["makespan"] for r in self.rows if r["makespan"] is not None}
        left, right = fig.subplots(1, 2)
        draw_makespan_bars(left, values, self.known_optimum)    # makespan + red optimum line
        draw_gap_bars(right, values, self.known_optimum)        # gap in %
        bar = ttk.Frame(window)
        bar.pack(side="bottom", fill="x", pady=4)
        ttk.Button(bar, text="Save as PNG", command=lambda: self._save_figure(fig)).pack()
        canvas = FigureCanvasTkAgg(fig, master=window)
        canvas.get_tk_widget().pack(fill="both", expand=True)
        canvas.draw()

    def _save_figure(self, fig):
        path = filedialog.asksaveasfilename(defaultextension=".png",
                                            filetypes=[("PNG image", "*.png")])
        if path:
            fig.savefig(path, dpi=150)
            self.status.set(f"Saved {path}")