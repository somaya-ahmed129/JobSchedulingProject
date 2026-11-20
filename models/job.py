from dataclasses import dataclass, field

from models.operation import Operation


@dataclass
class Job:
    job_id: str
    operations: list[Operation] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.job_id.strip():
            raise ValueError("Job job_id cannot be empty.")

        seen_op_ids: set[str] = set()
        for op in self.operations:
            if op.job_id != self.job_id:
                raise ValueError(
                    f"Operation '{op.op_id}' has job_id '{op.job_id}', expected '{self.job_id}'."
                )
            clean_id = op.op_id.strip()
            if clean_id in seen_op_ids:
                raise ValueError(f"Duplicate op_id '{op.op_id}' in job '{self.job_id}'.")
            seen_op_ids.add(clean_id)

        self.operations = sorted(self.operations, key=lambda op: op.order)

        expected_orders = list(range(len(self.operations)))
        actual_orders = [op.order for op in self.operations]
        if actual_orders != expected_orders:
            raise ValueError(
                f"Job '{self.job_id}' orders must be 0,1,2,... without gaps or duplicates, got {actual_orders}."
            )

    def total_duration(self) -> int:
        return sum(op.duration for op in self.operations)

    def num_operations(self) -> int:
        return len(self.operations)

    def get_operation(self, index: int) -> Operation:
        return self.operations[index]