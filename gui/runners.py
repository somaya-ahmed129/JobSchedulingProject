"""Connects the Algorithms page to the real solvers in algorithms/.

main gives the page:  AlgorithmsPage(parent, runners=RUNNERS, on_done=...)
Each runner turns the page's params into the solver's constructor arguments, runs
solve(), and returns a result dict (shape below is a proposal: agree on it with the
people building the Results and Compare pages).

How Stop works:
  GA / MA : the solver has a should_stop hook (checked after every generation). When the
            user presses Stop the solver leaves its loop and returns its best-so-far
            (result["stopped"] is True).
  Backtracking : the solver has no hook, so Stop only prevents the next algorithm from
            starting. Use Max states to keep it short.
"""
import time

from algorithms.backtracking import BacktrackingSolver   # file name assumed
from algorithms.genetic import GeneticAlgorithm
from algorithms.memetic import MemeticAlgorithm           # file name assumed


# ADDED: names shown in the Crossover type dropdown -> names used by the GA code
CROSSOVER_METHODS = {"POX": "pox", "PPX": "ppx", "Two-point": "two_point"}


def _result(solver, schedule, runtime, **extra):
    result = {"schedule": schedule, "makespan": solver.best_makespan,
              "runtime": runtime, "is_valid": solver.is_valid}
    result.update(extra)
    return result


def run_backtracking(problem, params, progress_cb, stop_event):
    solver = BacktrackingSolver(problem, max_states=params["max_states"])
    start = time.perf_counter()
    schedule = solver.solve()
    runtime = time.perf_counter() - start         # the solver does not time itself
    progress_cb(1, 1)
    return _result(solver, schedule, runtime, visited_states=solver.visited_states,
                   pruned_branches=solver.pruned_branches)


def _run_genetic(cls, problem, params, progress_cb, stop_event, **extra_args):
    def on_generation(generation, best_makespan, avg_makespan):
        progress_cb(generation, params["generations"])

    solver = cls(problem,
                 population_size=params["population_size"],
                 generations=params["generations"],
                 crossover_rate=params["crossover_rate"],
                 mutation_rate=params["mutation_rate"],
                 selection_method=params.get("selection", "Tournament").lower(),
                 crossover_method=CROSSOVER_METHODS[params.get("crossover", "POX")],   # ADDED
                 random_seed=params.get("random_seed"),   # ADDED: None = random every run
                 on_generation=on_generation,
                 should_stop=stop_event.is_set,
                 **extra_args)
    schedule = solver.solve()
    return _result(solver, schedule, solver.runtime, evaluations=solver.evaluations,
                   history=solver.best_history, avg_history=solver.avg_history,
                   stopped=solver.stopped)


def run_ga(problem, params, progress_cb, stop_event):
    return _run_genetic(GeneticAlgorithm, problem, params, progress_cb, stop_event)


def run_ma(problem, params, progress_cb, stop_event):
    return _run_genetic(MemeticAlgorithm, problem, params, progress_cb, stop_event,
                        local_search_steps=params["local_search_steps"],
                        local_search_percent=params["local_search_percent"])


RUNNERS = {"Backtracking": run_backtracking,
           "Genetic Algorithm": run_ga,
           "Memetic Algorithm": run_ma}