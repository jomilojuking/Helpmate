
"""Automated tests for Helpmate's follow-up question detector."""

from app.followup_detector import is_followup_question


def test_common_followups():
    assert is_followup_question("Can you tell me more about that?")
    assert is_followup_question("Give me another example")
    assert is_followup_question("What about it?")
    assert is_followup_question("Could you give me an example?")


def test_new_questions():
    assert not is_followup_question("Where can I find scholarships?")
    assert not is_followup_question("How do I register for classes?")
    assert not is_followup_question("Explain Python loops.")


def test_empty_messages():
    assert not is_followup_question("")
    assert not is_followup_question("   ")


def test_capitalization():
    assert is_followup_question("TELL ME MORE")
    assert is_followup_question("Give Me An Example")

