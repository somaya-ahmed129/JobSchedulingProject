import math
from dataclasses import dataclass, field
from typing import Callable

from models.job import Job
from models.operation import Operation
from models.problem import Problem
from evaluation.validator import validate_schedule


@dataclass
class BacktrackingSolver:
    problem: Problem
    max_states: int | None = None
    # ADDED: the GUI passes a function that returns True when the user pressed Stop
    should_stop: Callable[[], bool] | None = None
    # ADDED: "makespan" or "resource_utilisation". If None, problem.objective is used
    # (the same setting the GA and MA read), so the GUI needs no change.
    objective: str | None = None
    # ADDED (improvement 1): prune a branch when a lower bound on the final makespan
    # already shows it cannot beat the best schedule found so far.
    use_lower_bound: bool = True
    # ADDED (improvement 2): try the job whose next operation finishes earliest first.
    # The first dive into the tree is then a good greedy schedule, which gives a strong
    # best-so-far value early and makes the pruning much more effective.
    order_branches: bool = True

    best_makespan: int | None = field(default=None, init=False)
    best_schedule: list[tuple[Operation, int, int]] = field(default_factory=list, init=False)
    visited_states: int = field(default=0, init=False)
    pruned_branches: int = field(default=0, init=False)
    is_valid: bool = field(default=False, init=False)
    # ADDED: True if the search ended early because of Stop (best-so-far is still returned)
    stopped: bool = field(default=False, init=False)
    # ADDED: cost of the best schedule (lower is better, see _cost)
    best_cost: float | None = field(default=None, init=False)
    # ADDED: fixed numbers of the instance, used by the utilisation objective
    _total_work: int = field(default=0, init=False, repr=False)
    _total_capacity: int = field(default=0, init=False, repr=False)
    _objective_used: str = field(default="makespan", init=False, repr=False)

    # ADDED: one number that gets worse (bigger) whenever the makespan gets bigger.
    #   makespan objective:     cost = makespan
    #   utilisation objective:  cost = -utilisation = -(total work) / (makespan * capacity)
    # Since a partial schedule's makespan can only grow as operations are added,
    # its cost can only grow too, so pruning with the cost is as safe as pruning
    # with the makespan.
    def _cost(self, makespan: int) -> float:
        if self._objective_used == "makespan":
            return makespan
        return -self._total_work / (max(makespan, 1) * self._total_capacity)

    # ADDED: lower bound on the makespan of any complete schedule that extends the
    # current partial one. Two valid bounds, the larger one is used:
    #  - job bound: a job cannot finish before (its ready time + its remaining work);
    #  - machine bound: the remaining work on a machine, divided by its capacity, must
    #    fit after the earliest moment any of those operations could possibly start.
    def _lower_bound(self, jobs, job_indices, job_ready_time, current_max_end) -> int:
        lb = current_max_end
        machine_start: dict[str, int] = {}
        machine_work: dict[str, int] = {}
        for j_idx, job in enumerate(jobs):
            base = job_ready_time[j_idx]
            offset = 0
            for op in job.operations[job_indices[j_idx]:]:
                m = op.machine_id
                earliest = base + offset
                if m not in machine_start or earliest < machine_start[m]:
                    machine_start[m] = earliest
                machine_work[m] = machine_work.get(m, 0) + op.duration
                offset += op.duration
            if offset:
                lb = max(lb, base + offset)
        for m, work in machine_work.items():
            lb = max(lb, machine_start[m] + math.ceil(work / self.problem.machine_capacities[m]))
        return lb

    def _earliest_valid_start(
        self,
        machine: str,
        earliest: int,
        duration: int,
        intervals: list[tuple[int, int]],
    ) -> int:
        capacity = self.problem.machine_capacities[machine]
        candidate = max(earliest, 0)

        while True:
            end = candidate + duration
            relevant = [(s, e) for s, e in intervals if s < end and e > candidate]
            if not relevant:
                return candidate

            points = sorted(
                {candidate} | {t for s, e in relevant for t in (s, e) if candidate < t < end}
            )

            valid = True
            for idx, t in enumerate(points):
                seg_end = points[idx + 1] if idx + 1 < len(points) else end
                if seg_end <= t:
                    continue
                active = sum(1 for s, e in relevant if s <= t < e)
                if active >= capacity:
                    valid = False
                    break

            if valid:
                return candidate

            future_ends = [e for _, e in relevant if e > candidate]
            candidate = min(future_ends) if future_ends else candidate + 1

    def solve(self) -> list[tuple[Operation, int, int]]:
        # ADDED: choose and check the objective
        self._objective_used = self.objective or self.problem.objective
        if self._objective_used not in ("makespan", "resource_utilisation"):
            raise ValueError(f"Unknown objective: {self._objective_used}")

        self.best_makespan = None
        self.best_cost = None  # ADDED
        self.best_schedule = []
        self.visited_states = 0
        self.pruned_branches = 0
        self.is_valid = False
        self.stopped = False  # ADDED

        jobs: list[Job] = self.problem.jobs
        # ADDED: numbers needed by the utilisation objective
        self._total_work = sum(op.duration for job in jobs for op in job.operations)
        self._total_capacity = sum(
            self.problem.machine_capacities[m] for m in self.problem.machines
        )

        job_indices: list[int] = [0] * len(jobs)
        job_ready_time: list[int] = [0] * len(jobs)
        machine_intervals: dict[str, list[tuple[int, int]]] = {
            machine: [] for machine in self.problem.machines
        }
        current_schedule: list[tuple[Operation, int, int]] = []
        total_ops = self.problem.total_operations_count()
        stop_search = False

        def _backtrack(scheduled_count: int, current_max_end: int) -> None:
            nonlocal stop_search
            if stop_search:
                return

            if self.max_states is not None and self.visited_states >= self.max_states:
                stop_search = True
                return

            # ADDED: Stop button. Leave the search; the best-so-far is kept.
            if self.should_stop is not None and self.should_stop():
                stop_search = True
                self.stopped = True
                return

            self.visited_states += 1

            # MODIFIED: compare costs instead of makespans (same thing for the makespan objective)
            if self.best_cost is not None and self._cost(current_max_end) >= self.best_cost:
                self.pruned_branches += 1
                return

            # ADDED: lower-bound pruning
            if (
                self.use_lower_bound
                and self.best_cost is not None
                and scheduled_count < total_ops
                and self._cost(
                    self._lower_bound(jobs, job_indices, job_ready_time, current_max_end)
                ) >= self.best_cost
            ):
                self.pruned_branches += 1
                return

            if scheduled_count == total_ops:
                cost = self._cost(current_max_end)
                if self.best_cost is None or cost < self.best_cost:
                    self.best_cost = cost
                    self.best_makespan = current_max_end
                    self.best_schedule = list(current_schedule)
                return

            # MODIFIED: first work out, for every job, where its next operation would go
            candidates = []
            for j_idx, job in enumerate(jobs):
                op_idx = job_indices[j_idx]
                if op_idx >= len(job.operations):
                    continue
                op = job.operations[op_idx]
                start = self._earliest_valid_start(
                    machine=op.machine_id,
                    earliest=job_ready_time[j_idx],
                    duration=op.duration,
                    intervals=machine_intervals[op.machine_id],
                )
                candidates.append((start + op.duration, j_idx, op_idx, op, start))

            # ADDED: earliest finishing operation first (ties keep the job order)
            if self.order_branches:
                candidates.sort(key=lambda c: (c[0], c[1]))

            for end, j_idx, op_idx, op, start in candidates:
                if stop_search:
                    return

                machine = op.machine_id
                new_max_end = max(current_max_end, end)

                # MODIFIED: cost-based pruning
                if self.best_cost is not None and self._cost(new_max_end) >= self.best_cost:
                    self.pruned_branches += 1
                    continue

                prev_op_idx = job_indices[j_idx]
                prev_ready = job_ready_time[j_idx]

                machine_intervals[machine].append((start, end))
                current_schedule.append((op, start, end))
                job_indices[j_idx] = op_idx + 1
                job_ready_time[j_idx] = end

                _backtrack(scheduled_count + 1, new_max_end)

                current_schedule.pop()
                machine_intervals[machine].pop()
                job_ready_time[j_idx] = prev_ready
                job_indices[j_idx] = prev_op_idx

        _backtrack(0, 0)

        if self.best_schedule:
            self.is_valid = validate_schedule(
                self.problem,
                self.best_schedule,
                require_all_operations=True,
            )

        return list(self.best_schedule)