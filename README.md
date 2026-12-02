# Helpmate: An AI Support Assistant for Computer Science Students at Morgan State University

**Oluwajomiloju King, Tehya Purifoy, Kyndal Maclin, and Reagan Green**
Department of Computer Science, Morgan State University, Baltimore, MD, USA

---

## Abstract

New computer science students often struggle to find advising rules, tutoring, career resources, and international student requirements, because this information is spread across many university web pages and offices. We present Helpmate, an AI support assistant that answers student questions in a chat interface using approved Morgan State University information and links every answer to its source page. A keyword router sends each question to one of three specialist agents (advising, learning, or support). The agent retrieves relevant passages from a knowledge base built from 105 approved sources using BM25 ranking [15], and Claude Sonnet [1] writes the reply from those passages, following the retrieval-augmented generation approach [6]. Helpmate also includes a transcript checker, a semester planner, and a graduation timeline. The system runs with a single Docker Compose command [7] and is evaluated with an automated test suite and a 32-question answer-quality benchmark.

**CCS Concepts:** • Information systems → Question answering; Retrieval models and ranking. • Applied computing → Education.

**Keywords:** student support, chatbot, retrieval-augmented generation, BM25, academic advising, large language models

**ACM Reference Format:**
Oluwajomiloju King, Tehya Purifoy, Kyndal Maclin, and Reagan Green. 2026. Helpmate: An AI Support Assistant for Computer Science Students at Morgan State University. COSC 490 Final Project, Morgan State University, Baltimore, MD, USA.

---

## 1 Introduction

Freshmen and sophomores in computer science need answers to questions such as which courses to take next, what to do after failing a class, where to find a tutor, and how to apply for Curricular Practical Training (CPT). The answers exist, but they are spread across the Center for Academic Success and Achievement [9], the Computer Science department [8], the Office of International Students and Scholars [10], Peer BEARS tutoring [11], and other offices. Students often do not know where to start.

Helpmate gives students one place to ask these questions. Its goals are to:

- answer questions using only approved Morgan State information;
- link every answer to the official page so students can confirm the details;
- point students to the right office or resource instead of replacing professors, advisors, or staff.

Helpmate is built mainly for freshmen and sophomores. Juniors and seniors can also use it for careers, internships, graduate school, and clubs.

### 1.1 What Helpmate covers

- **Academic advising**: course planning, prerequisites, degree requirements, and who to contact
- **Learning support**: tutoring, study resources, and explanations of CS concepts
- **Campus services**: offices and student services on campus
- **Career readiness**: resumes, career fairs, and job preparation
- **Internships**: finding and applying for internships
- **Graduate school**: planning and applying for graduate programs
- **Clubs and organizations**: CS-related student groups
- **International students**: scholarships, OISS, CPT, and OPT

Besides chat, students can also use:

- **Check my transcript**: upload an unofficial transcript (PDF or text) to see which CS degree requirements are still missing, what to retake, and what to take next. The file is read in memory and never saved.
- **Semester planner**: pick next term's courses and get warnings about missing prerequisites and courses not offered that term.
- **Graduation timeline**: see the remaining path to graduation.

## 2 Background

Helpmate follows the retrieval-augmented generation (RAG) pattern described by Lewis et al. [6]: instead of relying on what a language model already knows, the system first retrieves relevant documents and then has the model write an answer from them. This keeps answers grounded in university sources and makes it possible to cite them.

For retrieval, Helpmate uses BM25, a ranking function from the probabilistic relevance framework [15]. BM25 needs no training data or embedding model, runs quickly on a small collection, and works well for the keyword-heavy questions students ask (course codes, office names, visa terms).

## 3 System Design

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

### 3.1 Frontend

The frontend (`helpmate-frontend/`) is plain HTML, CSS, and JavaScript, served by Nginx [12]. It includes the chat page, transcript upload, semester planner, graduation timeline, and a demo login stored only in the browser.

### 3.2 Backend

The backend (`helpmate-backend/`) uses Python 3.12 and FastAPI [13], served by Uvicorn, with request and response models defined in Pydantic. A keyword router scores each question and sends it to one of three agents:

- **Advising agent**: courses, prerequisites, and degree plans
- **Learning agent**: CS concepts (recursion, Big O, data structures), debugging, and exam study tips
- **Support agent**: tutoring, careers, scholarships, and OISS (CPT/OPT)

The selected agent searches the knowledge base and passes the top passages to Claude Sonnet through the Anthropic Python SDK [2], which writes the reply. Each conversation keeps a short memory for 30 minutes so follow-up questions make sense. Without an API key, the agents answer directly from the retrieved passages.

### 3.3 Knowledge base

The knowledge base is built from the 105 sources listed in `app/data/sources.json`, 99 of them on morgan.edu. The ingest step:

1. fetches each page with Requests, respecting `robots.txt` and waiting between requests;
2. extracts readable text from HTML with Beautiful Soup [14] or from PDFs with pypdf [4];
3. splits the text into chunks of about 150 words;
4. stores each chunk with its source URL and fetch time, and indexes it for BM25 search.

University information (policies, offices, deadlines) comes from these sources rather than being written into the code, so updating a page updates Helpmate's answers. If a page cannot be fetched, Helpmate uses a saved backup copy when one exists, otherwise it keeps the last good version, so one bad page never wipes good data.

## 4 Setup

The easiest way to run Helpmate is with Docker [3, 7], so it works the same way on any machine.

### 4.1 Prerequisites

- [Docker](https://docs.docker.com/get-docker/) and Docker Compose
- An [Anthropic API key](https://console.anthropic.com/) (optional; without one, Helpmate still runs and answers directly from the retrieved Morgan State pages)

### 4.2 Clone the repository

```bash
git clone https://github.com/<your-username>/helpmate.git
cd helpmate
```

### 4.3 Add your API key (optional)

Copy the example settings file inside `helpmate-backend/`:

```bash
cp helpmate-backend/.env.example helpmate-backend/.env
```

Then open `helpmate-backend/.env` and set:

```env
ANTHROPIC_API_KEY=your_api_key_here
```

Do not commit this file. It is listed in `helpmate-backend/.gitignore` and `.dockerignore`, so it is never committed or copied into the Docker image.

## 5 Running Helpmate

### 5.1 With Docker (recommended)

```bash
docker compose up --build
```

This starts two containers: the backend and the frontend. Then open:

- **Chat page**: http://localhost:5500
- **API docs**: http://localhost:8000/docs

To stop it, press `Ctrl+C` in the terminal, or run:

```bash
docker compose down
```

### 5.2 Running the backend without Docker

```bash
cd helpmate-backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
python -m app.ingest              # fetch the Morgan pages into the knowledge base
uvicorn app.main:app --reload     # http://localhost:8000/docs
```

### 5.3 Keeping the information current

- On startup, the backend re-ingests the pages in the background if the cache is older than `HELPMATE_REFRESH_HOURS` (default 24).
- Run `python -m app.ingest` to refresh everything, or `python -m app.ingest --only <URL>` for a single page.
- Set `HELPMATE_ADMIN_TOKEN` to enable `POST /admin/refresh`.

### 5.4 Project structure

```
helpmate/
├── helpmate-frontend/        # Chat page, transcript, planner, timeline (served by Nginx)
│   ├── index.html
│   ├── app.js, auth.js, transcript.js, planner.js
│   ├── styles.css
│   └── Dockerfile
├── helpmate-backend/
│   ├── app/
│   │   ├── main.py           # API: /chat, /agents, /feedback, /kb/search, /kb/status, /admin/refresh, /health
│   │   ├── transcript_routes.py # API: transcript upload and check
│   │   ├── router.py         # Sends each question to the right agent
│   │   ├── orchestrator.py   # Router -> agent -> response, with session memory
│   │   ├── agents/           # Advising, learning, and support agents
│   │   ├── knowledge_base.py # BM25 search
│   │   ├── ingest/           # Fetch, extract, chunk, and cache Morgan pages
│   │   ├── transcript.py     # Transcript check against CS degree requirements
│   │   ├── llm.py            # Claude Sonnet client
│   │   ├── config.py, schemas.py # Settings and request/response models
│   │   └── data/             # sources.json, site cache, CS requirements, learning topics, PDF backups
│   ├── tests/                # pytest suite
│   ├── eval/                 # 32-question evaluation set and scoring script
│   ├── .env.example
│   ├── requirements.txt
│   └── Dockerfile
├── app.py, frontend/, data/  # Early Streamlit prototype (not used by the main app)
├── docker-compose.yml
└── README.md
```

## 6 Evaluation

### 6.1 Automated tests

Run the unit tests from `helpmate-backend/` with pytest [5]:

```bash
pytest
```

The tests cover the API, the ingest pipeline, knowledge-base search, the router, and session reset.

### 6.2 Answer quality

To score answer quality, start the backend and run:

```bash
python eval/run_eval.py
```

It asks 32 fixed questions (14 support, 10 advising, 8 learning) and checks each answer for the right agent, the expected facts, a cited source from the expected website, no hedging, and response time.

### 6.3 Student-facing measures

We also plan to evaluate Helpmate with students on:

- accuracy of responses;
- student feedback, collected through the "Was this helpful?" buttons in the chat;
- how useful students find it;
- time it saves students.

## 7 Limitations and Future Work

- The keyword router can send a question to the wrong agent when the wording is unusual. A learned classifier could improve routing.
- The knowledge base covers only the 105 listed sources; new offices or pages must be added to `sources.json`.
- Some catalog pages load their content with JavaScript, so saved PDF copies are used for them.
- The demo login stores accounts only in the browser and is not real authentication.

## 8 Disclaimer

Helpmate gives general guidance based on Morgan State information. Always confirm important details, such as deadlines, requirements, and immigration rules (CPT/OPT), with the right office or your advisor.

## 9 Team Contributions

- **Oluwajomiloju King and Tehya Purifoy**: backend and AI agent integration
- **Reagan Green**: frontend (chat interface)
- **Kyndal Maclin**: idle chat session cleanup and backend

Course: COSC 490, Morgan State University

## References

[1] Anthropic. 2026. Claude API Documentation. Retrieved December 2, 2026 from https://docs.claude.com

[2] Anthropic. 2026. Anthropic Python SDK. Retrieved December 2, 2026 from https://github.com/anthropics/anthropic-sdk-python

[3] Docker Inc. 2026. Docker Compose Documentation. Retrieved December 2, 2026 from https://docs.docker.com/compose/

[4] Mathieu Fenniak and pypdf contributors. 2026. pypdf Documentation. Retrieved December 2, 2026 from https://pypdf.readthedocs.io

[5] Holger Krekel and pytest-dev team. 2026. pytest: helps you write better programs. Retrieved December 2, 2026 from https://docs.pytest.org

[6] Patrick Lewis, Ethan Perez, Aleksandra Piktus, Fabio Petroni, Vladimir Karpukhin, Naman Goyal, Heinrich Küttler, Mike Lewis, Wen-tau Yih, Tim Rocktäschel, Sebastian Riedel, and Douwe Kiela. 2020. Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks. In *Advances in Neural Information Processing Systems 33 (NeurIPS 2020)*. 9459–9474.

[7] Dirk Merkel. 2014. Docker: Lightweight Linux Containers for Consistent Development and Deployment. *Linux Journal* 2014, 239, Article 2 (March 2014).

[8] Morgan State University. 2026. Department of Computer Science. Retrieved December 2, 2026 from https://www.morgan.edu/computer-science

[9] Morgan State University. 2020. Academic Advising Manual. Center for Academic Success and Achievement. Retrieved December 2, 2026 from https://www.morgan.edu/Documents/ADMINISTRATION/CENTERS/CASA/AcademicAdvisingManual-Revised08262020.pdf

[10] Morgan State University. 2026. Office of International Students and Scholars: Employment. Retrieved December 2, 2026 from https://www.morgan.edu/international-students-and-scholars-(oiss)/employment

[11] Morgan State University. 2026. Peer BEARS: Need a Tutor. Retrieved December 2, 2026 from https://www.morgan.edu/peerbears/need-a-tutor

[12] NGINX. 2026. nginx Documentation. Retrieved December 2, 2026 from https://nginx.org/en/docs/

[13] Sebastián Ramírez. 2026. FastAPI. Retrieved December 2, 2026 from https://fastapi.tiangolo.com

[14] Leonard Richardson. 2026. Beautiful Soup Documentation. Retrieved December 2, 2026 from https://www.crummy.com/software/BeautifulSoup/bs4/doc/

[15] Stephen Robertson and Hugo Zaragoza. 2009. The Probabilistic Relevance Framework: BM25 and Beyond. *Foundations and Trends in Information Retrieval* 3, 4 (2009), 333–389. https://doi.org/10.1561/1500000019

The full list of the 105 university sources used to build the knowledge base is in `helpmate-backend/app/data/sources.json`.
