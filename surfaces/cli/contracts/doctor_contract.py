from dataclasses import dataclass
from typing import List

@dataclass
class DiagnosticCheckContract:
    name: str
    passed: bool
    message: str
    is_warning: bool = False

@dataclass
class DoctorReportContract:
    checks: List[DiagnosticCheckContract]
    healthy: bool
