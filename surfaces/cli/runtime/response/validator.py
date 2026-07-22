"""ResponseValidator — checks raw AI output for error conditions and refusals."""
from __future__ import annotations
import re
from typing import Optional

# Patterns that indicate the model refused or errored
_ERROR_PATTERNS = [
    r"(?i)i('m| am) (sorry|unable|not able)",
    r"(?i)i (cannot|can't|could not|couldn't) (help|assist|answer|provide)",
    r"(?i)as an? (ai|language model|llm)",
    r"(?i)i don't have (access|information)",
    r"(?i)(error|exception|traceback):",
    r"(?i)i('m| am) (not sure|uncertain) (if|whether|how)",
]

_COMPILED = [re.compile(p) for p in _ERROR_PATTERNS]

_REFUSAL_PHRASES = [
    "i cannot help with that",
    "i'm unable to",
    "i can't provide",
    "i don't have access",
    "i cannot assist",
    "i am not able to",
]


class ResponseValidator:
    def validate(self, raw_text: str) -> bool:
        """Return True if the response looks valid; False if it looks like a refusal/error."""
        if not raw_text or not raw_text.strip():
            return False
        text_lower = raw_text.lower()
        # Refusal phrases
        if any(phrase in text_lower for phrase in _REFUSAL_PHRASES):
            return False
        # Dry-run stubs are always valid
        if "[dry run" in text_lower:
            return True
        return True

    def extract_error(self, raw_text: str) -> Optional[str]:
        """If the text contains an error pattern, return the matched excerpt."""
        for pattern in _COMPILED:
            m = pattern.search(raw_text)
            if m:
                start = max(0, m.start() - 20)
                end = min(len(raw_text), m.end() + 40)
                return raw_text[start:end].strip()
        return None
