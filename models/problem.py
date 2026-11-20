from dataclasses import dataclass, field

from models.job import Job
from models.operation import Operation

VALID_OBJECTIVES = {"makespan", "resource_utilisation"}


@dataclass
class Problem:
    jobs: list[Job]
    machines: list[str]
    machine_capacities: dict[str, int] = field(default_factory=dict)
    objective: str = "makespan"

    def __post_init__(self) -> None:
        if not self.jobs:
            raise ValueError("Problem must contain at least one Job.")
        if not self.machines:
            raise ValueError("Problem must contain at least one machine.")

        if not isinstance(self.objective, str) or self.objective.strip() not in VALID_OBJECTIVES:
            raise ValueError(
                f"Invalid objective '{self.objective}'. Expected one of {sorted(VALID_OBJECTIVES)}."
            )
        self.objective = self.objective.strip()

        seen_job_ids: set[str] = set()
        for job in self.jobs:
            if job.job_id in seen_job_ids:
                raise ValueError(f"Duplicate job_id '{job.job_id}' in problem.")
            seen_job_ids.add(job.job_id)

        seen_machines: set[str] = set()
        cleaned_machines: list[str] = []
        for machine in self.machines:
            if not isinstance(machine, str) or not machine.strip():
                raise ValueError("Machine name cannot be empty.")
            clean_machine = machine.strip()
            if clean_machine in seen_machines:
                raise ValueError(f"Duplicate machine '{machine}' in problem.")
            seen_machines.add(clean_machine)
            cleaned_machines.append(clean_machine)
        self.machines = cleaned_machines

        if not self.machine_capacities:
            self.machine_capacities = {machine: 1 for machine in self.machines}
        else:
            normalized_caps: dict[str, int] = {}
            for machine in self.machines:
                cap = self.machine_capacities.get(machine, 1)
                if isinstance(cap, bool) or not isinstance(cap, int) or cap <= 0:
                    raise ValueError(f"Machine '{machine}' capacity must be an integer greater than 0.")
                normalized_caps[machine] = cap
            self.machine_capacities = normalized_caps

        for job in self.jobs:
            for op in job.operations:
                if op.machine_id not in seen_machines:
                    raise ValueError(
                        f"Operation '{op.op_id}' in job '{job.job_id}' uses unknown machine '{op.machine_id}'."
                    )

    def all_operations(self) -> list[Operation]:
        ops: list[Operation] = []
        for job in self.jobs:
            ops.extend(job.operations)
        return ops

    def total_operations_count(self) -> int:
        return sum(len(job.operations) for job in self.jobs)

    def get_job(self, job_id: str) -> Job:
        clean_id = job_id.strip()
        for job in self.jobs:
            if job.job_id == clean_id:
                return job
        raise KeyError(f"Job '{job_id}' not found in problem.")