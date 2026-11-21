from models.job import Job
from models.operation import Operation
from models.problem import Problem


def validate_problem_jobs(problem: Problem) -> None:
    if not problem.jobs:
        raise ValueError("Problem has no jobs to schedule.")
    for job in problem.jobs:
        if not job.operations:
            raise ValueError(f"Job '{job.job_id}' has no operations.")


def validate_operation_machines(problem: Problem) -> None:
    allowed_machines = set(problem.machines)
    for op in problem.all_operations():
        if op.machine_id not in allowed_machines:
            raise ValueError(f"Operation '{op.op_id}' requires unknown machine '{op.machine_id}'.")


def validate_operation_precedence(job: Job, scheduled_times: dict[str, tuple[int, int]]) -> None:
    prev_end: int | None = None
    for op in job.operations:
        if op.op_id not in scheduled_times:
            continue
        start, end = scheduled_times[op.op_id]
        if isinstance(start, bool) or isinstance(end, bool) or not isinstance(start, int) or not isinstance(end, int):
            raise ValueError(f"Schedule times for operation '{op.op_id}' must be integers.")
        if start < 0 or end < start:
            raise ValueError(f"Invalid schedule interval ({start}, {end}) for operation '{op.op_id}'.")
        if end - start != op.duration:
            raise ValueError(f"Duration mismatch for operation '{op.op_id}': expected {op.duration}, got {end - start}.")
        if prev_end is not None and start < prev_end:
            raise ValueError(
                f"Precedence violated in job '{job.job_id}': operation '{op.op_id}' starts at {start} before previous ends at {prev_end}."
            )
        prev_end = end


def validate_machine_capacity(problem: Problem, scheduled_ops: list[tuple[Operation, int, int]]) -> None:
    for machine in problem.machines:
        capacity = problem.machine_capacities[machine]
        events: list[tuple[int, int]] = []
        for op, start, end in scheduled_ops:
            if op.machine_id == machine:
                events.append((start, 1))
                events.append((end, -1))
        events.sort(key=lambda item: (item[0], item[1]))
        active = 0
        for _, delta in events:
            active += delta
            if active > capacity:
                raise ValueError(f"Machine '{machine}' capacity ({capacity}) exceeded: active={active}.")


def validate_schedule(
    problem: Problem,
    scheduled_ops: list[tuple[Operation, int, int]],
    require_all_operations: bool = True,
) -> bool:
    validate_problem_jobs(problem)
    validate_operation_machines(problem)

    all_ops = problem.all_operations()
    op_map = {op.op_id: op for op in all_ops}
    scheduled_times: dict[str, tuple[int, int]] = {}
    normalized_ops: list[tuple[Operation, int, int]] = []

    for op, start, end in scheduled_ops:
        if op.op_id not in op_map:
            raise ValueError(f"Unknown operation '{op.op_id}' in schedule.")
        if op.op_id in scheduled_times:
            raise ValueError(f"Duplicate scheduled entry for operation '{op.op_id}'.")
        scheduled_times[op.op_id] = (start, end)
        normalized_ops.append((op_map[op.op_id], start, end))

    if require_all_operations:
        missing = set(op_map.keys()) - set(scheduled_times.keys())
        if missing:
            raise ValueError(f"Schedule is missing operations: {sorted(missing)}.")

    for job in problem.jobs:
        validate_operation_precedence(job, scheduled_times)

    validate_machine_capacity(problem, normalized_ops)
    return True