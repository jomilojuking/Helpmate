from .base import BaseAgent


class SupportAgent(BaseAgent):
    name = "support"
    description = "Campus resources: scholarships, internships, clubs, tutoring, international student services."
    categories = ("support",)
    role_prompt = (
        "You are the Support Agent. Help students find campus resources, "
        "scholarships, internships and career help, clubs, tutoring, and "
        "international student services (OISS, CPT, OPT). Point to the office "
        "or link where the student can confirm details."
    )
