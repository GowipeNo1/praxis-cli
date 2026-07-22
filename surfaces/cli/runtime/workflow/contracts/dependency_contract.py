"""DependencyContract represents a directed task edge."""
from dataclasses import dataclass


@dataclass
class DependencyContract:
    source_task: str
    target_task: str
    dependency_type: str = "sequential"
