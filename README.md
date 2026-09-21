# Helpmate

An AI support system for Morgan State University computer science students.

Information about classes, tutoring, internships, campus services, and student
organizations is spread across different websites and offices. Helpmate brings it
into one place, gives the student an answer, and links back to the Morgan State page
the answer came from.

**Status: early prototype.** 10 answers, simple keyword matching. It is not
connected to any Morgan State system, and no office has reviewed the content yet.

## Run it

```bash
pip install streamlit
streamlit run app.py
```

## Files

```
app.py               the whole app — profile, question box, answer display
data/answers.json    the 10 answers, each with a Morgan State source link
```

To add a topic, add an entry to `data/answers.json`. No code change needed.

## How it works right now

1. The student sets a profile in the sidebar: academic level, and whether they are
   an international student.
2. They type a question.
3. `find_answer()` counts how many words of the question appear in each entry's
   keyword list and keeps the highest match. International-only answers (CPT, F-1
   work rules) are skipped for domestic students.
4. If nothing matches, Helpmate says it does not know and lists the offices to
   contact instead of guessing.

Keyword matching is deliberately the simplest thing that works. It is enough to test
the idea and the interface, and it can be replaced with real search later without
changing how the answers are stored.

## What it will not do

Helpmate does not replace an advisor, a professor, or university staff. It cannot see
grades or accounts, and it cannot approve anything. Anything that needs authorization
goes to a person, and Helpmate says who.

## Next steps

- More answers, especially campus services and student organizations (the clubs entry
  is a flagged placeholder).
- Ask CASA, the CS department, Career Development, and OISS to confirm their sections
  before any student uses it.
- Better matching than keyword counting, once there is enough content for it to matter.
- Try it with a few freshmen and sophomores and find out whether the answers are
  actually useful.
