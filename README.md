# Helpmate

Helpmate is an AI support assistant for computer science students at Morgan State University. Students can ask questions in a chat interface and get answers drawn from approved Morgan State information, with links so they can confirm the details themselves.

Helpmate is built mainly for freshmen and sophomores. Juniors and seniors can use it too, especially for careers, internships, graduate school, and clubs. It is meant to point students in the right direction, not to replace professors, advisors, or university staff.

Developed as a course project for COSC 490 at Morgan State University.

## What Helpmate covers

- **Academic advising**: course planning, requirements, and who to contact
- **Learning support**: tutoring and study resources
- **Campus services**: offices and student services on campus
- **Career readiness**: resumes, career fairs, and job preparation
- **Internships**: finding and applying for internships
- **Graduate school**: planning and applying for graduate programs
- **Clubs and organizations**: CS-related student groups
- **International students**: scholarships, OISS, CPT, and OPT

## How it works

```
Browser (frontend/index.html)
        │  user message
        ▼
Backend API  ──►  AI agent (Claude Sonnet)
        │              │
        ◄──────────────┘
        │  answer + links
        ▼
Chat page shows the response
```

- **Frontend**: a chat page (`frontend/index.html`) where students type questions.
- **Backend**: receives messages from the chat page, passes them to the AI agent along with Helpmate's instructions and Morgan State information, and sends the reply back.
- **AI agent**: powered by Anthropic's Claude Sonnet model.

## Getting started

The easiest way to run Helpmate is with Docker, so it works the same way on any machine.

### Prerequisites

- [Docker](https://docs.docker.com/get-docker/) and Docker Compose
- An [Anthropic API key](https://console.anthropic.com/)

### 1. Clone the repository

```bash
git clone https://github.com/<your-username>/helpmate.git
cd helpmate
```

### 2. Add your API key

Create a file named `.env` in the project root:

```env
ANTHROPIC_API_KEY=your_api_key_here
```

Do not commit this file. It should already be listed in `.gitignore`.

### 3. Build and run

```bash
docker compose up --build
```

### 4. Open Helpmate

Go to **http://localhost:8000** in your browser and start chatting.

To stop it, press `Ctrl+C` in the terminal, or run:

```bash
docker compose down
```

## Project structure

```
helpmate/
├── frontend/
│   └── index.html        # Chat interface
├── backend/              # API server and AI agent logic
├── Dockerfile
├── docker-compose.yml
├── .env                  # Your API key (not committed)
└── README.md
```

## Evaluation

Helpmate is being evaluated on:

- Accuracy of responses
- Student feedback
- How useful students find it
- Time it saves students

## Disclaimer

Helpmate gives general guidance based on Morgan State information. Always confirm important details, such as deadlines, requirements, and immigration rules (CPT/OPT), with the right office or your advisor.

## Team

- **Oluwajomiloju King and Tehya Purifoy** backend and AI agent integration
- **Reagan Green**: frontend (chat interface)
- **Kyndal Maclin** : Idle chat session clean up 

Course: COSC 490, Morgan State University
