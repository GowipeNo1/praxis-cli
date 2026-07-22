"""WorkflowScheduler metadata schedule representation."""
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class WorkflowScheduler:
    workflow_id: str
    schedule_interval: Optional[str] = None  # e.g. "0 0 * * *" cron syntax
    triggers: List[str] = field(default_factory=list)  # manual, nightly, webhook
