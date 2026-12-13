"""Algorithms page (tab 2): choose the algorithms, set their parameters, press Run.

This page does NOT import any algorithm. The main program gives it a dict of runners:
    runners = {"Backtracking": f1, "Genetic Algorithm": f2, "Memetic Algorithm": f3}
and every runner must have the same signature:
    runner(problem, params, progress_cb, stop_event) -> result
        problem      : models.problem.Problem (from the Instance page)
        params       : dict of this page's values (keys listed in _collect below)
        progress_cb  : call progress_cb(current, total) now and then (generation 124 of 200)
        stop_event   : threading.Event; set when the user presses Stop (runners.py checks it)
    A runner returns None if it was stopped before it had a result; the page just skips it.
Each runner runs in a separate thread, so the window never freezes.
When everything finishes, on_done(results) is called with {algorithm name: result}.
"""
import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox

ALGOS = ("Backtracking", "Genetic Algorithm", "Memetic Algorithm")
CROSSOVER_TYPES = ["POX", "PPX", "Two-point"]   # ADDED: choices of the GA Crossover type dropdown


class AlgorithmsPage(ttk.Frame):
    def __init__(self, parent, runners=None, on_done=None):
        super().__init__(parent, padding=10)
        self.runners = runners or {}    # {algorithm name: runner function}
        self.on_done = on_done          # called with {name: result} when the run ends
        self.problem = None             # set by set_problem() when the user leaves tab 1
        self.queue = queue.Queue()      # messages from the worker thread to the GUI
        self.stop_event = threading.Event()
        self.worker = None
        self.last_params = {}           # ADDED: params of the last run (the Compare page needs them)
        self._total = 1                 # number of selected algorithms in the current run
        self._errors = []
        self.enabled = {n: tk.BooleanVar(value=True) for n in ALGOS}
        self.v = {                      # every entry/checkbox value on the page
            "bt_max": tk.StringVar(value="100000"),   # empty = no limit
            "ga_pop": tk.StringVar(value="100"),
            "ga_gen": tk.StringVar(value="200"),
            "ga_cx": tk.StringVar(value="0.9"),
            "ga_mut": tk.StringVar(value="0.05"),
            "ga_sel": tk.StringVar(value="Tournament"),
            "ga_cxm": tk.StringVar(value="POX"),             # ADDED
            "ma_sel": tk.StringVar(value="Tournament"),      # ADDED: MA selection (was fixed)
            "ma_cxm": tk.StringVar(value="POX"),             # ADDED: MA crossover type (was fixed)
            "ma_pop": tk.StringVar(value="100"),
            "ma_gen": tk.StringVar(value="100"),
            "ma_cxmut": tk.StringVar(value="0.9 / 0.05"),
            "ma_steps": tk.StringVar(value="20"),
            "ma_pct": tk.StringVar(value="20"),
            "seed": tk.StringVar(value=""),                  # ADDED: empty = random every run
        }
        self.status = tk.StringVar(value="Ready.")
        self.percent = tk.StringVar(value="0%")
        self._build()

    def set_problem(self, problem):
        """Called by main when the Instance page sends a validated Problem."""
        self.problem = problem

    # ---------- layout ----------
    def _build(self):
        style = ttk.Style()
        style.configure("Bold.TCheckbutton", font=("Segoe UI", 10, "bold"))

        cols = ttk.Frame(self)
        cols.pack(fill="both", expand=True)

        box = self._column(cols, "Backtracking")
        self._entry(box, "Max states", "bt_max")
        ttk.Label(box, text="Empty = no limit", foreground="#555").pack(anchor="w")

        box = self._column(cols, "Genetic Algorithm")
        self._entry(box, "Population", "ga_pop")
        self._entry(box, "Generations", "ga_gen")
        self._entry(box, "Crossover rate", "ga_cx")
        self._entry(box, "Mutation rate", "ga_mut")
        self._combo(box, "Crossover type", "ga_cxm", CROSSOVER_TYPES)   # ADDED
        f = ttk.Frame(box)
        f.pack(fill="x", pady=3)
        ttk.Label(f, text="Selection").pack(side="left")
        ttk.Combobox(f, textvariable=self.v["ga_sel"], state="readonly", width=10,
                     values=["Tournament", "Roulette"]).pack(side="right")

        box = self._column(cols, "Memetic Algorithm")
        self._entry(box, "Population", "ma_pop")
        self._entry(box, "Generations", "ma_gen")
        self._entry(box, "Crossover / Mutation", "ma_cxmut")
        # ADDED: the MA now has its own Crossover type and Selection, like the GA.
        # Before this the MA always used POX + Tournament, whatever the GA dropdowns said.
        self._combo(box, "Crossover type", "ma_cxm", CROSSOVER_TYPES)
        f = ttk.Frame(box)
        f.pack(fill="x", pady=3)
        ttk.Label(f, text="Selection").pack(side="left")
        ttk.Combobox(f, textvariable=self.v["ma_sel"], state="readonly", width=10,
                     values=["Tournament", "Roulette"]).pack(side="right")
        self._entry(box, "Local search steps", "ma_steps")
        self._entry(box, "Apply to (%)", "ma_pct")

        seed_row = ttk.Frame(self)           # ADDED: random seed for GA / MA
        seed_row.pack(fill="x", pady=(10, 0))
        ttk.Label(seed_row, text="Random seed (GA / MA):").pack(side="left")
        ttk.Entry(seed_row, textvariable=self.v["seed"], width=8).pack(side="left", padx=6)
        ttk.Label(seed_row, text="empty = random every run, a number = same result every run",
                  foreground="#555").pack(side="left")

        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(10, 0))
        self.run_btn = ttk.Button(bar, text="▶ Run", command=self.run)
        self.run_btn.pack(side="left")
        self.stop_btn = ttk.Button(bar, text="■ Stop", command=self.stop, state="disabled")
        self.stop_btn.pack(side="left", padx=6)
        ttk.Label(bar, textvariable=self.percent, width=5).pack(side="right")
        self.progress = ttk.Progressbar(bar, maximum=100)
        self.progress.pack(side="left", fill="x", expand=True, padx=6)
        ttk.Label(self, textvariable=self.status).pack(anchor="w", pady=(6, 0))

    def _column(self, parent, name):
        """A framed column whose title is the checkbox that turns the algorithm on/off."""
        check = ttk.Checkbutton(parent, text=name, variable=self.enabled[name],
                                style="Bold.TCheckbutton")
        box = ttk.LabelFrame(parent, labelwidget=check, padding=8)
        box.pack(side="left", fill="both", expand=True, padx=4)
        return box

    def _entry(self, parent, label, key):
        f = ttk.Frame(parent)
        f.pack(fill="x", pady=3)
        ttk.Label(f, text=label).pack(side="left")
        ttk.Entry(f, textvariable=self.v[key], width=10).pack(side="right")

    def _combo(self, parent, label, key, values):      # ADDED: label + dropdown
        f = ttk.Frame(parent)
        f.pack(fill="x", pady=3)
        ttk.Label(f, text=label).pack(side="left")
        ttk.Combobox(f, textvariable=self.v[key], state="readonly", width=10,
                     values=values).pack(side="right")

    # ---------- read + check the parameters ----------
    def _collect(self):
        """Returns ({algorithm name: params dict} for the ticked algorithms, errors)."""
        errors = []

        def num(key, label, cast, lo, hi=None):
            try:
                x = cast(self.v[key].get().strip())
            except ValueError:
                errors.append(f"{label} must be a number.")
                return None
            if x < lo or (hi is not None and x > hi):
                errors.append(f"{label} must be between {lo} and {hi}." if hi is not None
                              else f"{label} must be at least {lo}.")
            return x

        seed = None                          # ADDED: empty = random every run
        seed_text = self.v["seed"].get().strip()
        if seed_text:
            try:
                seed = int(seed_text)
            except ValueError:
                errors.append("Random seed must be a whole number (or empty).")

        selected = {}
        if self.enabled["Backtracking"].get():
            max_states = None                      # empty = no limit
            if self.v["bt_max"].get().strip():
                max_states = num("bt_max", "Backtracking max states", int, 1)
            selected["Backtracking"] = {"max_states": max_states}
        if self.enabled["Genetic Algorithm"].get():
            selected["Genetic Algorithm"] = {
                "population_size": num("ga_pop", "GA population", int, 2),
                "generations": num("ga_gen", "GA generations", int, 1),
                "crossover_rate": num("ga_cx", "GA crossover rate", float, 0, 1),
                "mutation_rate": num("ga_mut", "GA mutation rate", float, 0, 1),
                "selection": self.v["ga_sel"].get(),
                "crossover": self.v["ga_cxm"].get(),          # ADDED
                "random_seed": seed,                          # ADDED
            }
        if self.enabled["Memetic Algorithm"].get():
            cx = mut = None
            try:
                a, b = self.v["ma_cxmut"].get().split("/")
                cx, mut = float(a), float(b)
                if not (0 <= cx <= 1 and 0 <= mut <= 1):
                    raise ValueError
            except ValueError:
                errors.append("MA Crossover / Mutation must look like  0.9 / 0.05  (each 0 to 1).")
            selected["Memetic Algorithm"] = {
                "population_size": num("ma_pop", "MA population", int, 2),
                "generations": num("ma_gen", "MA generations", int, 1),
                "crossover_rate": cx,
                "mutation_rate": mut,
                "selection": self.v["ma_sel"].get(),          # ADDED
                "crossover": self.v["ma_cxm"].get(),          # ADDED
                "local_search_steps": num("ma_steps", "MA local search steps", int, 1),
                "local_search_percent": num("ma_pct", "MA apply to (%)", float, 0, 100),
                "random_seed": seed,                          # ADDED
            }
        if not selected:
            errors.append("Tick at least one algorithm.")
        return selected, errors

    # ---------- run / stop ----------
    def run(self):
        if self.worker and self.worker.is_alive():
            return
        if self.problem is None:
            messagebox.showerror("Run", "Go to tab 1 and press Next with a valid instance first.")
            return
        selected, errors = self._collect()
        missing = [n for n in selected if n not in self.runners]
        if missing:
            errors.append("No algorithm is connected for: " + ", ".join(missing))
        if errors:
            messagebox.showerror("Run", "\n".join(errors))
            return
        self.stop_event.clear()
        self._errors = []
        self.last_params = selected      # ADDED
        self._total = len(selected)
        self.progress["value"] = 0
        self.percent.set("0%")
        self._set_running(True)
        self.worker = threading.Thread(target=self._work, args=(selected,), daemon=True)
        self.worker.start()
        self.after(100, self._poll)

    def stop(self):
        self.stop_event.set()
        self.status.set("Stopping...")

    def _work(self, selected):
        """Runs in the worker thread. Never touch Tk widgets here, only the queue."""
        results = {}
        for i, (name, params) in enumerate(selected.items()):
            if self.stop_event.is_set():
                break

            def cb(cur, tot, name=name, i=i):
                self.queue.put(("progress", name, i, cur, tot))

            self.queue.put(("progress", name, i, 0, 1))   # shows "Running: <name>" at once
            try:
                result = self.runners[name](self.problem, params, cb, self.stop_event)
                if result is not None:             # None = stopped before it had a result
                    results[name] = result
            except Exception as e:  # a crashing algorithm must not kill the page
                self.queue.put(("error", name, str(e)))
        self.queue.put(("finished", results, self.stop_event.is_set()))

    def _poll(self):
        """Runs in the GUI thread: reads the worker's messages and updates the widgets."""
        try:
            while True:
                msg = self.queue.get_nowait()
                if msg[0] == "progress":
                    _, name, i, cur, tot = msg
                    pct = (i + cur / max(tot, 1)) / self._total * 100
                    self.progress["value"] = pct
                    self.percent.set(f"{int(pct)}%")
                    self.status.set(f"Running: {name}" + (f", step {cur} / {tot}" if tot > 1 else ""))
                elif msg[0] == "error":
                    self._errors.append(f"{msg[1]}: {msg[2]}")
                elif msg[0] == "finished":
                    self._finish(msg[1], msg[2])
                    return
        except queue.Empty:
            pass
        self.after(100, self._poll)

    def _finish(self, results, stopped):
        self._set_running(False)
        if not stopped:
            self.progress["value"] = 100
            self.percent.set("100%")
        self.status.set("Stopped." if stopped else "Finished.")
        if self._errors:
            messagebox.showerror("Algorithm error", "\n".join(self._errors))
        if results and self.on_done:
            self.on_done(results)

    def _set_running(self, running):
        self.run_btn.config(state="disabled" if running else "normal")
        self.stop_btn.config(state="normal" if running else "disabled")


if __name__ == "__main__":  # test alone from the project root: python -m gui.algorithms_page
    import time
    from models.job import Job
    from models.operation import Operation
    from models.problem import Problem

    def fake_runner(problem, params, progress_cb, stop_event):
        """Stand-in for a real algorithm: just counts to 100."""
        for step in range(1, 101):
            if stop_event.is_set():
                break
            time.sleep(0.03)
            progress_cb(step, 100)
        return {"fake": True, "params": params}

    root = tk.Tk()
    root.title("Job Scheduling Solver")
    root.geometry("760x520")
    page = AlgorithmsPage(root, runners={n: fake_runner for n in ALGOS},
                          on_done=lambda r: print("Done ->", list(r)))
    page.set_problem(Problem(jobs=[Job("J0", [Operation("J0_O0", "J0", "M0", 3, 0)])],
                             machines=["M0"]))
    page.pack(fill="both", expand=True)
    root.mainloop()