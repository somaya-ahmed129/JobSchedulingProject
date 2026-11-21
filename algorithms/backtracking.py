from dataclasses import dataclass, field

from models.job import Job
from models.operation import Operation
from models.problem import Problem
from evaluation.validator import validate_schedule


@dataclass
class BacktrackingSolver:
    problem: Problem
    max_states: int | None = None
    best_makespan: int | None = field(default=None, init=False)
    best_schedule: list[tuple[Operation, int, int]] = field(default_factory=list, init=False)
    visited_states: int = field(default=0, init=False)
    pruned_branches: int = field(default=0, init=False)
    is_valid: bool = field(default=False, init=False)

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
        self.best_makespan = None
        self.best_schedule = []
        self.visited_states = 0
        self.pruned_branches = 0
        self.is_valid = False

        jobs: list[Job] = self.problem.jobs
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

            self.visited_states += 1

            if self.best_makespan is not None and current_max_end >= self.best_makespan:
                self.pruned_branches += 1
                return

            if scheduled_count == total_ops:
                if self.best_makespan is None or current_max_end < self.best_makespan:
                    self.best_makespan = current_max_end
                    self.best_schedule = list(current_schedule)
                return

            for j_idx, job in enumerate(jobs):
                if stop_search:
                    return

                op_idx = job_indices[j_idx]
                if op_idx >= len(job.operations):
                    continue

                op = job.operations[op_idx]
                machine = op.machine_id
                start = self._earliest_valid_start(
                    machine=machine,
                    earliest=job_ready_time[j_idx],
                    duration=op.duration,
                    intervals=machine_intervals[machine],
                )
                end = start + op.duration
                new_max_end = max(current_max_end, end)

                if self.best_makespan is not None and new_max_end >= self.best_makespan:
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