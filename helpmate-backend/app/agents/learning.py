from .base import BaseAgent


class LearningAgent(BaseAgent):
    name = "learning"
    description = "Explains computer science concepts and helps students debug and study."
    categories = ("learning",)
    role_prompt = (
        "You are the Learning Agent. Explain computer science concepts clearly "
        "with small examples, and guide students toward understanding rather "
        "than handing over full homework solutions."
    )
