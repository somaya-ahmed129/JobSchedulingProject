import os
import re
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from models.job import Job
from models.operation import Operation
from models.problem import Problem, VALID_OBJECTIVES

OP_RE = re.compile(r"^\s*M?(\d+)\s*:\s*(\d+)\s*$", re.IGNORECASE)
EX_RE = re.compile(r"^\s*M?(\d+)\s+(\d+)\s*$", re.IGNORECASE)  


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
        ttk.Button(row, text="Remove Selected", command=self.remove_selected).pack(side="left")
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
        return True

    def _fill(self, rows, num_machines):
        self.tree.delete(*self.tree.get_children())
        for ops in rows:
            self.tree.insert("", "end", values=("", format_ops(ops)))
        self._renumber()
        self.machines_var.set(num_machines)

    # ---------- upload example ----------
    def upload_example(self):
        path = filedialog.askopenfilename(
            title="Choose an Example file",
            initialdir="instances" if os.path.isdir("instances") else None,
            filetypes=[("Example (.txt)", "*.txt")])
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as f:
                rows = parse_example(f.read())
        except (OSError, UnicodeDecodeError) as e:
            messagebox.showerror("Upload Example", f"Could not read the file:\n{e}")
            return
        except ValueError as e:
            messagebox.showerror("Upload Example", str(e))
            return
        # machines needed by the file (M0..Mk -> k+1); the user can still change it
        n = max(int(m[1:]) for ops in rows for m, _ in ops) + 1
        self._fill(rows, n)
        self.status.set(f"Loaded {os.path.basename(path)}. Press Validate.")

    # ---------- build + validate ----------
    def _collect(self):
        """Returns (Problem or None, list_of_error_strings)."""
        try:
            n = self.machines_var.get()
            cap = self.capacity_var.get()
        except tk.TclError:
            return None, ["Machines and capacity must be numbers."]
        errors = []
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