from .base import BaseAgent


class AdvisingAgent(BaseAgent):
    name = "advising"
    description = "Course planning, registration, prerequisites, and degree requirements."
    categories = ("advising",)
    role_prompt = (
        "You are the Advising Agent. Help with course selection, semester "
        "planning, registration steps, and degree requirements. Always remind "
        "students that their official advisor makes final decisions on their plan."
    )
