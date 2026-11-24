import pytest

from app.router import QuestionRouter

router = QuestionRouter()


@pytest.mark.parametrize(
    "question,expected",
    [
        ("What classes should I take next semester?", "advising"),
        ("How do I register for courses?", "advising"),
        ("What are the prerequisites for my next course?", "advising"),
        ("Can you explain how recursion works?", "learning"),
        ("Why does my Python code throw an index error?", "learning"),
        ("What is Big O notation?", "learning"),
        ("Are there scholarships for CS students?", "support"),
        ("How do I apply for CPT as an international student?", "support"),
        ("Where can I find internships?", "support"),
        ("Are there any clubs I can join?", "support"),
        ("How do I get an OPT work permit after graduation?", "support"),
        ("When can I register for spring classes as a sophomore?", "advising"),
        ("How do I drop a class?", "advising"),
        ("Where can I get a tutor?", "support"),
        ("What is COSC 220?", "advising"),
        ("What do I take first semester as a CS major?", "advising"),
        ("What are the Group B electives?", "advising"),
        ("Explain recursion in COSC 112", "learning"),
        ("What math classes do I need?", "advising"),
        ("What are the options for the quantum track?", "advising"),
        ("What do I take junior year?", "advising"),
        ("What graduate programs does Morgan offer?", "support"),
        ("Should I get a master's degree in computer science?", "support"),
        ("How do I apply to the PhD program?", "support"),
        ("How do I graduate on time after failing a course?", "advising"),
    ],
)
def test_routes_sample_questions(question, expected):
    assert router.route(question).agent == expected


def test_unknown_question_defaults_to_support_with_zero_confidence():
    decision = router.route("hello there")
    assert decision.agent == "support"
    assert decision.confidence == 0.0
    assert decision.total == 0
