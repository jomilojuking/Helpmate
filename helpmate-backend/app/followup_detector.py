
import re

FOLLOWUP_PATTERNS = [
    r"\b(?:tell me more|explain more)\b",
    r"\b(?:what about that|what about it)\b",
    r"\b(?:can you elaborate|could you elaborate)\b",
    r"\b(?:give me an example|another example)\b",
    r"\b(?:how about that|how about it)\b",
    r"\b(?:what do you mean)\b",
]

def is_followup_question(message: str) -> bool:
    if not message or not message.strip():
        return False

    return any(
        re.search(pattern, message, flags=re.IGNORECASE)
        for pattern in FOLLOWUP_PATTERNS
    )
