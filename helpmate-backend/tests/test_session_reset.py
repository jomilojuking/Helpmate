from unittest.mock import Mock

from app.orchestrator import Orchestrator


def test_reset_clears_only_the_requested_session():
    orchestrator = Orchestrator(router=Mock(), agents={})

    first = orchestrator._get_session("first-chat")
    first.history.append(("Student", "What are the prerequisites?"))
    first.last_agent = "academics"

    second = orchestrator._get_session("second-chat")
    second.history.append(("Student", "Where can I find campus clubs?"))
    second.last_agent = "clubs"

    orchestrator.reset_session("first-chat")

    restarted = orchestrator._get_session("first-chat")
    assert not restarted.history
    assert restarted.last_agent is None

    preserved = orchestrator._get_session("second-chat")
    assert list(preserved.history) == [
        ("Student", "Where can I find campus clubs?")
    ]
    assert preserved.last_agent == "clubs"



def test_idle_session_expires_but_recent_session_survives(monkeypatch):
    clock = Mock(return_value=0.0)
    monkeypatch.setattr("app.orchestrator.monotonic", clock)
    orchestrator = Orchestrator(router=Mock(), agents={})

    idle = orchestrator._get_session("idle-chat")
    idle.history.append(("Student", "What are the prerequisites?"))
    idle.last_agent = "academics"

    clock.return_value = 29 * 60
    active = orchestrator._get_session("active-chat")

    clock.return_value = 30 * 60
    assert orchestrator._get_session("active-chat") is active

    restarted = orchestrator._get_session("idle-chat")
    assert not restarted.history
    assert restarted.last_agent is None