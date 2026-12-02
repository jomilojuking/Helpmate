# Helpmate

Helpmate is an AI support assistant for computer science students at Morgan State University. Students can ask questions in a chat interface and get answers drawn from approved Morgan State information, with links so they can confirm the details themselves.

Helpmate is built mainly for freshmen and sophomores. Juniors and seniors can use it too, especially for careers, internships, graduate school, and clubs. It is meant to point students in the right direction, not to replace professors, advisors, or university staff.

Developed as a course project for COSC 490 at Morgan State University.

## What Helpmate covers

- **Academic advising**: course planning, prerequisites, degree requirements, and who to contact
- **Learning support**: tutoring, study resources, and explanations of CS concepts
- **Campus services**: offices and student services on campus
- **Career readiness**: resumes, career fairs, and job preparation
- **Internships**: finding and applying for internships
- **Graduate school**: planning and applying for graduate programs
- **Clubs and organizations**: CS-related student groups
- **International students**: scholarships, OISS, CPT, and OPT

Besides chat, students can also:

- **Check my transcript**: upload an unofficial transcript (PDF or text) to see which CS degree requirements are still missing, what to retake, and what to take next. The file is read in memory and never saved.
- **Semester planner**: pick next term's courses and get warnings about missing prerequisites and courses not offered that term.
- **Graduation timeline**: see the remaining path to graduation.

## How it works

```
morgan.edu pages ──(python -m app.ingest)──> site cache ──> Knowledge base (BM25 search)
                                                                   │
Student ──> chat page ──> POST /chat ──> Question router           │
                                           ├─> Advising agent ─────┤
                                           ├─> Learning agent ─────┤
                                           └─> Support agent  ─────┘
                                                   │
                                     Claude Sonnet writes the answer
                                                   │
                              answer + source links shown in the chat
```

- **Frontend** (`helpmate-frontend/`): plain HTML, CSS, and JavaScript, served by Nginx. Includes the chat page, transcript upload, semester planner, graduation timeline, and a demo login (stored only in the browser).
- **Backend** (`helpmate-backend/`): Python 3.12 with FastAPI. A keyword router sends each question to one of three agents (advising, learning, or support). The agent searches the knowledge base and passes what it finds to Claude Sonnet, which writes the reply. Each conversation keeps a short memory for 30 minutes so follow-up questions make sense.
- **Knowledge base**: built from the 105 sources listed in `app/data/sources.json` (mostly morgan.edu). The ingest step fetches each page (respecting `robots.txt`), extracts the text with BeautifulSoup or pypdf, splits it into chunks of about 150 words, and indexes them for BM25 search. Nothing about Morgan State is hard-coded.
- **AI model**: Anthropic's Claude Sonnet, through the Anthropic Python SDK. Without an API key, the agents answer directly from the retrieved pages.

## Getting started

The easiest way to run Helpmate is with Docker, so it works the same way on any machine.

### Prerequisites

- [Docker](https://docs.docker.com/get-docker/) and Docker Compose
- An [Anthropic API key](https://console.anthropic.com/) (optional, but needed for AI-written answers)

### 1. Clone the repository

```bash
git clone https://github.com/<your-username>/helpmate.git
cd helpmate
```

### 2. Add your API key

Copy the example settings file inside `helpmate-backend/`:

```bash
cp helpmate-backend/.env.example helpmate-backend/.env
```

Then open `helpmate-backend/.env` and set:

```env
ANTHROPIC_API_KEY=your_api_key_here
```

Do not commit this file. It is listed in `.gitignore` and is never copied into the Docker image.

### 3. Build and run

```bash
docker compose up --build
```

This starts two containers: the backend and the frontend.

### 4. Open Helpmate

- **Chat page**: http://localhost:5500
- **API docs**: http://localhost:8000/docs

To stop it, press `Ctrl+C` in the terminal, or run:

```bash
docker compose down
```

### Running the backend without Docker

```bash
cd helpmate-backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
python -m app.ingest              # fetch the Morgan pages into the knowledge base
uvicorn app.main:app --reload     # http://localhost:8000/docs
```

## Keeping the information current

- On startup, the backend re-ingests the pages in the background if the cache is older than `HELPMATE_REFRESH_HOURS` (default 24).
- Run `python -m app.ingest` to refresh everything, or `python -m app.ingest --only <URL>` for a single page.
- Set `HELPMATE_ADMIN_TOKEN` to enable `POST /admin/refresh`.
- If a page can't be fetched, Helpmate uses a saved backup copy when one exists, otherwise it keeps the last good version. One bad page never wipes good data.

## Project structure

```
helpmate/
├── helpmate-frontend/        # Chat page, transcript, planner, timeline (served by Nginx)
│   ├── index.html
│   ├── app.js, auth.js, transcript.js, planner.js
│   ├── styles.css
│   └── Dockerfile
├── helpmate-backend/
│   ├── app/
│   │   ├── main.py           # API: /chat, /feedback, /kb/search, /kb/status, /admin/refresh, /health
│   │   ├── router.py         # Sends each question to the right agent
│   │   ├── orchestrator.py   # Router -> agent -> response, with session memory
│   │   ├── agents/           # Advising, learning, and support agents
│   │   ├── knowledge_base.py # BM25 search
│   │   ├── ingest/           # Fetch, extract, chunk, and cache Morgan pages
│   │   ├── transcript.py     # Transcript check against CS degree requirements
│   │   ├── llm.py            # Claude Sonnet client
│   │   └── data/             # sources.json, site cache, CS requirements, PDF backups
│   ├── tests/                # pytest suite
│   ├── eval/                 # 32-question evaluation set and scoring script
│   ├── .env.example
│   ├── requirements.txt
│   └── Dockerfile
├── app.py, frontend/, data/  # Early Streamlit prototype (not used by the main app)
├── docker-compose.yml
└── README.md
```

## Testing and evaluation

Run the unit tests from `helpmate-backend/`:

```bash
pytest
```

The tests cover the API, the ingest pipeline, knowledge-base search, the router, and session reset.

To score answer quality, start the backend and run:

```bash
python eval/run_eval.py
```

It asks 32 fixed questions (14 support, 10 advising, 8 learning) and checks each answer for the right agent, the expected facts, a cited source from the expected website, no hedging, and response time.

Helpmate is also being evaluated on:

- Accuracy of responses
- Student feedback (collected through the feedback buttons in the chat)
- How useful students find it
- Time it saves students

## Disclaimer

Helpmate gives general guidance based on Morgan State information. Always confirm important details, such as deadlines, requirements, and immigration rules (CPT/OPT), with the right office or your advisor.

## Team

- **Oluwajomiloju King and Tehya Purifoy**: backend and AI agent integration
- **Reagan Green**: frontend (chat interface)
- **Kyndal Maclin**: idle chat session cleanup + backend

Course: COSC 490, Morgan State University
