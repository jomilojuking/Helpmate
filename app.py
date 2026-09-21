"""Helpmate — an AI support system for Morgan State computer science students.

Early prototype. Ten answers, simple keyword matching, every answer linked
to the Morgan State page it came from.

Run it with:  streamlit run app.py
"""

import json

import streamlit as st

# ---------------------------------------------------------------------------
# Load the answers
# ---------------------------------------------------------------------------

with open("data/answers.json") as f:
    ANSWERS = json.load(f)


def find_answer(question, international):
    """Return the best matching entry, or None if nothing matches.

    Scoring is simple on purpose: count how many words of the question appear
    in an entry's keyword list, and keep the highest.
    """
    words = set(question.lower().replace("?", " ").replace(",", " ").split())

    best = None
    best_score = 0

    for entry in ANSWERS:
        # International-only answers (CPT, OPT, F-1 work rules) do not apply to
        # domestic students, so they are skipped entirely.
        if entry["international_only"] and not international:
            continue

        score = len(words & set(entry["keywords"]))
        if score > best_score:
            best = entry
            best_score = score

    return best


# ---------------------------------------------------------------------------
# Page setup
# ---------------------------------------------------------------------------

st.set_page_config(page_title="Helpmate", page_icon="🐻")

st.title("Helpmate")
st.caption(
    "An AI support system for Morgan State University computer science students. "
    "Early prototype — 10 answers so far."
)

# ---------------------------------------------------------------------------
# Student profile (sidebar)
# ---------------------------------------------------------------------------

st.sidebar.header("Your profile")
level = st.sidebar.selectbox(
    "Academic level", ["Freshman", "Sophomore", "Junior", "Senior"]
)
international = st.sidebar.checkbox("International student (F-1)")
st.sidebar.write("")
st.sidebar.info(
    "Helpmate points you to information and to the right office. "
    "It does not replace your advisor, your professors, or university staff."
)

# ---------------------------------------------------------------------------
# Ask a question
# ---------------------------------------------------------------------------

st.subheader("Ask a question")

examples = [entry["question"] for entry in ANSWERS if not entry["international_only"]]
picked = st.selectbox("Pick an example, or type your own below", ["—"] + examples)

question = st.text_input("Your question", value="" if picked == "—" else picked)

if question:
    match = find_answer(question, international)

    if match is None:
        # Nothing matched. Say so instead of guessing.
        st.warning(
            "I don't have an answer for that yet, and I won't guess at a policy "
            "or a deadline."
        )
        st.write("**Try one of these instead:**")
        st.write("- Your advisor through CASA — CASA@morgan.edu, 443-885-3380")
        st.write("- The CS department — compsci@morgan.edu, McMechen Hall Suite 507")
        if international:
            st.write("- OISS — international.affairs@morgan.edu, 443-885-4033")
    else:
        st.success(match["topic"])
        st.write(match["answer"])

        if match["answer"].startswith("PLACEHOLDER"):
            st.warning(
                "This entry is a placeholder. It has not been confirmed with the "
                "department yet."
            )

        st.write(f"**Who to contact:** {match['contact']}")
        st.write(f"**Source:** [{match['source_name']}]({match['source_url']})")

        if match["topic"] == "Internships" and level in ("Freshman", "Sophomore"):
            st.info(
                f"Since you are a {level.lower()}, look for programs that say they "
                "accept first- and second-year students — many postings ask for juniors."
            )

# ---------------------------------------------------------------------------
# What is in here so far
# ---------------------------------------------------------------------------

st.divider()
st.subheader("What Helpmate covers so far")

topics = sorted({entry["topic"] for entry in ANSWERS})
for topic in topics:
    count = len([e for e in ANSWERS if e["topic"] == topic])
    st.write(f"- **{topic}** — {count} answer(s)")

st.caption(
    "Next: more answers, and having each Morgan State office confirm its own section."
)
