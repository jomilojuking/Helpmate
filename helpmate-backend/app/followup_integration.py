
"""Select the appropriate Helpmate agent using follow-up context."""

from .followup_detector import is_followup_question


def choose_agent(message, detected_agent, previous_agent,
                 detected_score=0.0):
    """
    Preserve the previous agent for vague follow-ups.

    If the router has strong evidence of a new topic,
    allow the student to switch agents.
    """
    if not previous_agent:
        return detected_agent

    if not is_followup_question(message):
        return detected_agent

    # Strong routing evidence takes priority over follow-up phrases.
    if detected_score >= 2.0 and detected_agent != previous_agent:
        return detected_agent

    return previous_agent
