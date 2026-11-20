from dataclasses import dataclass


@dataclass
class Operation:
    op_id: str
    job_id: str
    machine_id: str
    duration: int
    order: int = 0

    def __post_init__(self) -> None:
        if not self.op_id.strip():
            raise ValueError("Operation op_id cannot be empty.")
        if not self.job_id.strip():
            raise ValueError(f"Operation {self.op_id} must belong to a valid job_id.")
        if not self.machine_id.strip():
            raise ValueError(f"Operation {self.op_id} must specify a machine_id.")
        if self.duration <= 0:
            raise ValueError(f"Operation {self.op_id} duration must be greater than 0.")
        if self.order < 0:
            raise ValueError(f"Operation {self.op_id} order cannot be negative.") 
        