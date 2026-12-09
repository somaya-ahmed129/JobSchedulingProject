import json
import os
import re
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from models.job import Job
from models.operation import Operation
from models.problem import Problem, VALID_OBJECTIVES

OP_RE = re.compile(r"^\s*M?(\d+)\s*:\s*(\d+)\s*$", re.IGNORECASE)
EX_RE = re.compile(r"^\s*M?(\d+)\s+(\d+)\s*$", re.IGNORECASE)  

PRESET_FILENAME = "sample_problems.json"


def find_preset_file():
    """Looks for sample_problems.json in data/, next to this file, or in the project root."""
    here = os.path.dirname(os.path.abspath(__file__))   # .../gui
    root = os.path.dirname(here)                         # project root
    for folder in (os.path.join(root, "data"), here, root,
                   os.path.join(root, "instances"), os.getcwd()):
        path = os.path.join(folder, PRESET_FILENAME)
        if os.path.isfile(path):
            return path
    return None

def parse_ops(text):
    """'M0:3 → M1:2' -> [('M0', 3), ('M1', 2)]. Raises ValueError on bad text."""
    parts = [p for p in re.split(r"→|->|,", text) if p.strip()]
    if not parts:
        raise ValueError("no operations")
    ops = []
    for p in parts:
        m = OP_RE.match(p)
        if not m:
            raise ValueError(f"bad operation '{p.strip()}' (use M0:3)")
        ops.append((f"M{int(m.group(1))}", int(m.group(2))))
    return ops


def format_ops(ops):
    return " → ".join(f"{m}:{d}" for m, d in ops)


def parse_example(text):
    """Example file text -> rows [[('M0', 3), ('M1', 2)], ...]. Raises ValueError."""
    rows = []
    for n, line in enumerate(text.splitlines(), 1):
        line = line.split("#")[0].strip()          # drop comments and blank lines
        if not line:
            continue
        if ":" not in line:
            raise ValueError(f"Line {n}: expected something like  J0: M0 3, M1 2")
        body = line.split(":", 1)[1]               # the job name before ':' is ignored
        ops = []
        for part in body.split(","):
            if not part.strip():
                continue
            m = EX_RE.match(part)
            if not m:
                raise ValueError(f"Line {n}: bad operation '{part.strip()}' (use M0 3)")
            ops.append((f"M{int(m.group(1))}", int(m.group(2))))
        if not ops:
            raise ValueError(f"Line {n}: the job has no operations.")
        rows.append(ops)
    if not rows:
        raise ValueError("The file has no jobs.")
    return rows


# ADDED: optimal makespans of the classic benchmarks (from JSPLIB instances.json). Used when
# the loaded file has no "best known makespan" line, by the file name (ft10.txt -> ft10).
KNOWN_OPTIMA = {"ft06": 55, "ft10": 930, "ft20": 1165, "la01": 666, "la02": 655, "la06": 926,
                "la11": 1222, "la16": 945, "la21": 1046, "la26": 1218, "abz5": 1234,
                "orb01": 1059, "swv01": 1407, "ta01": 1231}


def read_known_optimum(text):
    """ADDED: reads  '# best known makespan: 930 (optimal)'  from an Example file -> 930.
    Returns None if the file has no such number (e.g. 'between 1323 and 1361')."""
    m = re.search(r"^#.*?(?:best known makespan|best known|optimum|optimal(?: makespan)?)\s*[:=]\s*(\d+)",
                  text, re.IGNORECASE | re.MULTILINE)
    return int(m.group(1)) if m else None


class OperationsDialog(tk.Toplevel):
   
    def __init__(self, parent, machines, ops=None):
        super().__init__(parent)
        self.title("Job operations")
        self.resizable(False, False)
        self.transient(parent)
        self.machines = machines
        self.rows = []
        self.result = None
        ttk.Label(self, text="Operations run in this order:", padding=(10, 10, 10, 0)).pack(anchor="w")
        self.box = ttk.Frame(self, padding=10)
        self.box.pack(fill="x")
        for m, d in (ops or [(machines[0], 1)]):
            self._add_row(m, d)
        bar = ttk.Frame(self, padding=(10, 0, 10, 10))
        bar.pack(fill="x")
        ttk.Button(bar, text="+ Add Operation", command=lambda: self._add_row()).pack(side="left")
        ttk.Button(bar, text="Cancel", command=self.destroy).pack(side="right")
        ttk.Button(bar, text="OK", command=self._ok).pack(side="right", padx=6)
        self.grab_set()

    def _add_row(self, machine=None, duration=1):
        frame = ttk.Frame(self.box)
        frame.pack(fill="x", pady=2)
        m = tk.StringVar(value=machine if machine in self.machines else self.machines[0])
        d = tk.IntVar(value=duration)
        num = ttk.Label(frame, width=3)
        num.pack(side="left")
        ttk.Combobox(frame, textvariable=m, values=self.machines, state="readonly",
                     width=6).pack(side="left", padx=4)
        ttk.Label(frame, text="duration").pack(side="left")
        ttk.Spinbox(frame, from_=1, to=999, textvariable=d, width=5).pack(side="left", padx=4)
        item = (frame, m, d, num)
        ttk.Button(frame, text="✕", width=3,
                   command=lambda: self._remove_row(item)).pack(side="left")
        self.rows.append(item)
        self._renumber()

    def _remove_row(self, item):
        item[0].destroy()
        self.rows.remove(item)
        self._renumber()

    def _renumber(self):
        for i, (_, _, _, num) in enumerate(self.rows):
            num.config(text=f"{i + 1}.")

    def _ok(self):
        if not self.rows:
            messagebox.showerror("Job operations", "Add at least one operation.", parent=self)
            return
        ops = []
        for _, m, d, _ in self.rows:
            try:
                dur = d.get()
            except tk.TclError:
                dur = 0
            if dur <= 0:
                messagebox.showerror("Job operations", "Duration must be a number greater than 0.",
                                     parent=self)
                return
            ops.append((m.get(), dur))
        self.result = ops
        self.destroy()


class InstancePage(ttk.Frame):
    def __init__(self, parent, on_next=None):
        super().__init__(parent, padding=10)
        self.on_next = on_next      # called with the validated Problem
        self.problem = None         # last validated Problem
        self.machines_var = tk.IntVar(value=3)
        self.capacity_var = tk.IntVar(value=1)
        self.objective_var = tk.StringVar(value="makespan")
        self.optimum_var = tk.StringVar()   # ADDED: known optimum makespan (filled by Upload Example)
        self.instance_name = "custom"       # ADDED: name of the loaded file / preset (shown on the charts)
        self.status = tk.StringVar(value="Press Upload Example to load the jobs.")
        self._build()

    # layout 
    def _build(self):
        body = ttk.Frame(self)
        body.pack(fill="both", expand=True)

        left = ttk.Frame(body)
        left.pack(side="left", fill="both", expand=True)
        ttk.Label(left, text="Jobs", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        self.tree = ttk.Treeview(left, columns=("job", "ops"), show="headings", height=10)
        self.tree.heading("job", text="Job")
        self.tree.heading("ops", text="Operations (machine : duration)")
        self.tree.column("job", width=70, stretch=False)
        self.tree.column("ops", width=300)
        self.tree.pack(fill="both", expand=True, pady=4)
        self.tree.bind("<Double-1>", lambda e: self.edit_selected())
        row = ttk.Frame(left)
        row.pack(anchor="w")
        ttk.Button(row, text="+ Add Job", command=self.add_job).pack(side="left", padx=(0, 6))
        ttk.Button(row, text="Remove Selected", command=self.remove_selected).pack(side="left", padx=(0, 6))
        ttk.Button(row, text="Clear All", command=self.clear_all).pack(side="left")
        ttk.Label(left, text="Double-click a row to edit its operations",
                  foreground="#555").pack(anchor="w", pady=(4, 0))

        right = ttk.Frame(body)
        right.pack(side="right", fill="y", padx=(12, 0))
        box = ttk.LabelFrame(right, text="Machines", padding=8)
        box.pack(fill="x")
        self._spin(box, "Number of machines", self.machines_var, 1, 50)
        self._spin(box, "Capacity each", self.capacity_var, 1, 20)
        f = ttk.Frame(box)
        f.pack(fill="x", pady=2)
        ttk.Label(f, text="Objective").pack(side="left")
        ttk.Combobox(f, textvariable=self.objective_var, state="readonly", width=19,
                     values=sorted(VALID_OBJECTIVES)).pack(side="right")
        box = ttk.LabelFrame(right, text="Example", padding=8)
        box.pack(fill="x", pady=8)
        ttk.Button(box, text="Upload Example", command=self.upload_example).pack(anchor="w")
        f = ttk.Frame(box)                  # ADDED: known optimum row
        f.pack(fill="x", pady=(6, 0))
        ttk.Label(f, text="Known optimum").pack(side="left")
        ttk.Entry(f, textvariable=self.optimum_var, width=8).pack(side="right")

        # NEW: separate Preset Problem box 
        preset_box = ttk.LabelFrame(right, text="Preset Problem", padding=8)
        preset_box.pack(fill="x", pady=(0, 8))
        self.preset_var = tk.StringVar()
        names = self._preset_names()
        self.preset_box = ttk.Combobox(preset_box, textvariable=self.preset_var, values=names,
                                       state="readonly", width=22)
        if names:
            self.preset_box.current(0)      # first preset (Small (3 jobs)) is the default
        self.preset_box.pack(anchor="w", pady=(0, 6))
        ttk.Button(preset_box, text="Load Preset Problem",
                   command=self.load_preset).pack(anchor="w")

        bottom = ttk.Frame(self)
        bottom.pack(fill="x", pady=(10, 0))
        ttk.Button(bottom, text="Validate", command=self.validate).pack(side="left")
        ttk.Button(bottom, text="Next: Algorithms →", command=self.next_clicked).pack(side="right")
        ttk.Label(self, textvariable=self.status).pack(anchor="w", pady=(6, 0))

        

    def _spin(self, parent, label, var, lo, hi):
        f = ttk.Frame(parent)
        f.pack(fill="x", pady=2)
        ttk.Label(f, text=label).pack(side="left")
        ttk.Spinbox(f, from_=lo, to=hi, textvariable=var, width=7).pack(side="right")

    # table actions 
    def _renumber(self):
        for i, iid in enumerate(self.tree.get_children()):
            self.tree.set(iid, "job", f"J{i}")

    def add_job(self):
        iid = self.tree.insert("", "end", values=("", ""))
        self._renumber()
        self.tree.selection_set(iid)
        if not self.edit_selected():       # user cancelled -> don't keep an empty job
            self.tree.delete(iid)
            self._renumber()

    def remove_selected(self):
        for iid in self.tree.selection():
            self.tree.delete(iid)
        self._renumber()
        self._forget_optimum()             # ADDED

    def clear_all(self):
        if not self.tree.get_children():
            return
        if not messagebox.askyesno("Clear All", "Remove all jobs from the table?"):
            return
        self.tree.delete(*self.tree.get_children())
        self.problem = None
        self._forget_optimum()             # ADDED
        self.status.set("All jobs removed. Add jobs or load a preset.")

    def edit_selected(self):
        """Opens the simple form for the selected job. Returns True if it was saved."""
        sel = self.tree.selection()
        if not sel:
            return False
        try:
            n = self.machines_var.get()
        except tk.TclError:
            n = 1
        machines = [f"M{i}" for i in range(max(n, 1))]
        try:
            current = parse_ops(self.tree.set(sel[0], "ops"))   # empty for a new job
        except ValueError:
            current = None
        dialog = OperationsDialog(self, machines, current)
        self.wait_window(dialog)
        if dialog.result is None:
            return False
        self.tree.set(sel[0], "ops", format_ops(dialog.result))
        self._forget_optimum()             # ADDED
        return True

    def _fill(self, rows, num_machines):
        self.tree.delete(*self.tree.get_children())
        for ops in rows:
            self.tree.insert("", "end", values=("", format_ops(ops)))
        self._renumber()
        self.machines_var.set(num_machines)

    # upload example 
    def upload_example(self):
        path = filedialog.askopenfilename(
            title="Choose an Example file",
            initialdir="instances" if os.path.isdir("instances") else None,
            filetypes=[("Example (.txt)", "*.txt")])
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as f:
                text = f.read()
            rows = parse_example(text)
        except (OSError, UnicodeDecodeError) as e:
            messagebox.showerror("Upload Example", f"Could not read the file:\n{e}")
            return
        except ValueError as e:
            messagebox.showerror("Upload Example", str(e))
            return
        # machines needed by the file (M0..Mk -> k+1); the user can still change it
        n = max(int(m[1:]) for ops in rows for m, _ in ops) + 1
        self._fill(rows, n)
        name = os.path.splitext(os.path.basename(path))[0]       # ADDED
        optimum = read_known_optimum(text)                       # number written in the file...
        if optimum is None:
            optimum = KNOWN_OPTIMA.get(name.lower())             # ...or the built-in table
        self.optimum_var.set("" if optimum is None else str(optimum))
        self.instance_name = name
        self.status.set(f"Loaded {os.path.basename(path)}. Press Validate.")

            #  preset problems 
    def _read_presets(self):
        """Returns the dict from sample_problems.json, or raises OSError/ValueError."""
        path = find_preset_file()
        if path is None:
            raise OSError(f"{PRESET_FILENAME} was not found.")
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict) or not data:
            raise ValueError(f"{PRESET_FILENAME} must contain at least one problem.")
        return data

    def _preset_names(self):
        try:
            return list(self._read_presets().keys())
        except (OSError, ValueError):
            return []

    @staticmethod
    def _machine_name(m):
        """Accepts 'M0', 'm0', '0' or 0 and returns 'M0'."""
        text = str(m).strip().upper().lstrip("M")
        return f"M{int(text)}"

    def load_preset(self):
        try:
            presets = self._read_presets()
        except (OSError, ValueError) as e:      # json.JSONDecodeError is a ValueError
            messagebox.showerror("Load Preset Problem", str(e))
            return

        name = self.preset_var.get() or next(iter(presets))
        data = presets.get(name)
        if data is None:
            messagebox.showerror("Load Preset Problem", f"Preset '{name}' not found.")
            return

        try:
            rows = []
            for job in data["jobs"]:
                ops_raw = job["operations"] if isinstance(job, dict) else job
                ops = [(self._machine_name(m), int(d)) for m, d in ops_raw]
                if not ops:
                    raise ValueError("a job has no operations")
                rows.append(ops)
            if not rows:
                raise ValueError("the preset has no jobs")
        except (KeyError, TypeError, ValueError) as e:
            messagebox.showerror("Load Preset Problem", f"Bad preset '{name}': {e}")
            return

        needed = max(int(m[1:]) for ops in rows for m, _ in ops) + 1
        n = max(int(data.get("num_machines", needed)), needed)

        self._fill(rows, n)                      # fills the table + number of machines
        self.capacity_var.set(int(data.get("capacity", 1)))
        objective = data.get("objective", "makespan")
        if objective in VALID_OBJECTIVES:
            self.objective_var.set(objective)

        optimum = data.get("known_optimum")                      # ADDED (optional key in the JSON)
        self.optimum_var.set(str(optimum) if isinstance(optimum, int) and optimum > 0 else "")
        self.instance_name = name
        self.status.set(f"Loaded preset '{name}'. Press Validate.")

    #  build + validate 
    def _collect(self):
        """Returns (Problem or None, list_of_error_strings)."""
        try:
            n = self.machines_var.get()
            cap = self.capacity_var.get()
        except tk.TclError:
            return None, ["Machines and capacity must be numbers."]
        errors = []
        optimum_text = self.optimum_var.get().strip()            # ADDED: check Known optimum
        if optimum_text and (not optimum_text.isdigit() or int(optimum_text) < 1):
            errors.append("Known optimum must be a whole number greater than 0 (or empty).")
        if n < 1:
            errors.append("Number of machines must be at least 1.")
        machines = [f"M{i}" for i in range(n)]
        items = self.tree.get_children()
        if not items:
            errors.append("Upload an Example file first.")
        jobs = []
        for i, iid in enumerate(items):
            job_id = f"J{i}"
            try:
                parsed = parse_ops(self.tree.set(iid, "ops"))
            except ValueError as e:
                errors.append(f"{job_id}: {e}")
                continue
            for m, d in parsed:
                if m not in machines:
                    errors.append(f"{job_id}: machine {m} does not exist (only {n} machines).")
                if d <= 0:
                    errors.append(f"{job_id}: duration must be greater than 0.")
            if errors:
                continue
            try:
                ops = [Operation(op_id=f"{job_id}_O{k}", job_id=job_id, machine_id=m,
                                 duration=d, order=k) for k, (m, d) in enumerate(parsed)]
                jobs.append(Job(job_id=job_id, operations=ops))
            except ValueError as e:
                errors.append(str(e))
        if errors:
            return None, errors
        try:
            problem = Problem(jobs=jobs, machines=machines,
                              machine_capacities={m: cap for m in machines},
                              objective=self.objective_var.get())
        except ValueError as e:
            return None, [str(e)]
        return problem, []

    def get_known_optimum(self):
        """ADDED: the Known optimum field as an int, or None if empty / not valid."""
        text = self.optimum_var.get().strip()
        return int(text) if text.isdigit() and int(text) > 0 else None

    def _forget_optimum(self):
        """ADDED: the jobs were edited, so the known optimum no longer applies."""
        self.optimum_var.set("")
        self.instance_name = "custom"

    def validate(self):
        problem, errors = self._collect()
        if errors:
            self.status.set(f"Invalid: {errors[0]}")
            messagebox.showerror("Invalid instance", "\n".join(errors))
            return None
        self.problem = problem
        self.status.set(f"Instance valid: {len(problem.jobs)} jobs, {len(problem.machines)} "
                        f"machines, {problem.total_operations_count()} operations")
        return problem

    def next_clicked(self):
        problem = self.validate()
        if problem is not None and self.on_next:
            self.on_next(problem)


if __name__ == "__main__":  # run alone from the project root: python -m gui.instance_page
    root = tk.Tk()
    root.title("Job Scheduling Solver")
    root.geometry("760x520")
    InstancePage(root, on_next=lambda p: print("Next ->", p)).pack(fill="both", expand=True)
    root.mainloop()