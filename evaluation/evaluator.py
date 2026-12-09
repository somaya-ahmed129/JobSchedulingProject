import csv
import statistics

REPEATS = 30
# Backtracking gives the same answer every time, so only these two are repeated.
STOCHASTIC = ("Genetic Algorithm", "Memetic Algorithm")
SHORT = {"Backtracking": "BT", "Genetic Algorithm": "GA", "Memetic Algorithm": "MA"}


def reference_makespan(results, params):
    """The makespan the Gap is measured against.
    - If Backtracking finished its search (it did not hit Max states), its answer is
      proven optimal, so it is the reference.
    - Otherwise: the best makespan found by any algorithm in this run."""
    found = [r["makespan"] for r in results.values() if r.get("makespan") is not None]
    if not found:
        return None
    bt = results.get("Backtracking")
    limit = params.get("Backtracking", {}).get("max_states")
    if bt and bt.get("makespan") is not None and (limit is None or bt["visited_states"] < limit):
        return bt["makespan"]
    return min(found)


def build_rows(results, params, known_optimum=None):
    """One dict per algorithm: algorithm, makespan, gap (%), gap_optimal (%), runtime (s),
    evaluations. gap = distance to the best result found in this run; gap_optimal = distance
    to the known optimum of the instance (None if the optimum is not known)."""
    reference = reference_makespan(results, params)
    rows = []
    for name, r in results.items():
        makespan = r.get("makespan")
        gap = None
        if makespan is not None and reference:
            gap = (makespan - reference) / reference * 100
        gap_optimal = None
        if makespan is not None and known_optimum:
            gap_optimal = (makespan - known_optimum) / known_optimum * 100
        rows.append({"algorithm": name, "makespan": makespan, "gap": gap,
                     "gap_optimal": gap_optimal,
                     "runtime": r.get("runtime"),
                     # for Backtracking the work counter is the number of states visited
                     "evaluations": r.get("evaluations", r.get("visited_states"))})
    return rows


def repeat_runs(runner, problem, params, n, stop_event, on_progress=None):
    """Runs one algorithm n times and returns the list of makespans.
    If Stop is pressed, the unfinished run is thrown away and the list so far is returned."""
    values = []
    for k in range(n):
        if stop_event.is_set():
            break
        run_params = dict(params)
        if params.get("random_seed") is not None:       # fixed seed: a different, repeatable seed per run
            run_params["random_seed"] = params["random_seed"] + k
        result = runner(problem, run_params, lambda current, total: None, stop_event)
        if result is None or result.get("stopped"):
            break
        if result.get("makespan") is not None:
            values.append(result["makespan"])
        if on_progress:
            on_progress(k + 1, n)
    return values


def summarize(values):
    """Mean / best / worst / std of a list of makespans (None if the list is empty)."""
    if not values:
        return None
    return {"count": len(values), "mean": statistics.mean(values), "best": min(values),
            "worst": max(values),
            "std": statistics.stdev(values) if len(values) > 1 else 0.0}


def export_csv(path, rows, repeated=None):
    """Writes the comparison table (and the repeated-runs statistics, if any) to a CSV file."""
    def num(x, digits):
        return "" if x is None else round(x, digits)

    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Algorithm", "Makespan", "Gap vs best found %", "Gap vs optimum %",
                    "Runtime (s)", "Evaluations"])
        for r in rows:
            w.writerow([r["algorithm"], r["makespan"], num(r["gap"], 2),
                        num(r.get("gap_optimal"), 2),
                        num(r["runtime"], 3), r["evaluations"]])
        if repeated:
            w.writerow([])
            w.writerow([f"Repeated runs ({REPEATS})"])
            w.writerow(["Algorithm", "Runs", "Mean", "Best", "Worst", "Std"])
            for name, s in repeated.items():
                w.writerow([name, s["count"], round(s["mean"], 2), s["best"], s["worst"],
                            round(s["std"], 2)])