from dataclasses import dataclass
from typing import List

@dataclass
class CommandMetadata:
    name: str
    category: str
    aliases: List[str]
    hidden: bool = False
    experimental: bool = False
