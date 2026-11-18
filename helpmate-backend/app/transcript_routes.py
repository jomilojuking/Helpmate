"""HTTP routes for the transcript checker: an upload page and the analysis API.

Nothing is stored on disk. The results of an upload are kept in memory for an
hour so the student can ask follow-up questions, then forgotten.
"""
from __future__ import annotations

import logging
import secrets
import time
from pathlib import Path
from typing import Dict, Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from .transcript import (NARRATIVE_SYSTEM, CourseCatalog, ai_prompt, analyze, parse_courses,
                         parse_courses_with_llm, plain_summary, read_upload)

log = logging.getLogger("helpmate.transcript")

MAX_BYTES = 6 * 1024 * 1024
KEEP_SECONDS = 3600
PAGE = Path(__file__).parent / "static" / "transcript.html"

ASK_SYSTEM = (
    "You are Helpmate, helping a Morgan State computer science student understand their own transcript "
    "results. Use ONLY the transcript facts and the Morgan State passages given. Answer the exact question "
    "first, in plain text (no markdown symbols), under 120 words. Never invent courses, grades, "
    "prerequisites or policies; for anything not in the facts, name the one office or person to ask. "
    "End plan or policy answers with a one-line reminder to confirm with their academic advisor."
)


class AskBody(BaseModel):
    token: str
    question: str = Field(min_length=1, max_length=500)


def register_transcript(app: FastAPI, kb, llm) -> None:
    store: Dict[str, dict] = {}

    def forget_old() -> None:
        now = time.time()
        for token in [t for t, v in store.items() if v["expires"] < now]:
            del store[token]

    @app.get("/transcript-page", response_class=HTMLResponse)
    def transcript_page():
        return HTMLResponse(PAGE.read_text(encoding="utf-8"))

    @app.post("/transcript")
    async def transcript(request: Request):
        forget_old()
        data = await request.body()
        if not data:
            raise HTTPException(400, "No file or text received.")
        if len(data) > MAX_BYTES:
            raise HTTPException(413, "That file is too large (6 MB limit).")
        try:
            text = read_upload(data)
        except ValueError as exc:
            raise HTTPException(400, str(exc))
        except Exception:
            log.warning("could not read an uploaded transcript")
            raise HTTPException(400, "I could not read that file. Try the PDF from Banner or paste the text.")

        attempts, read_by = parse_courses(text), "pattern"
        if len(attempts) < 3 and llm is not None:
            attempts, read_by = parse_courses_with_llm(text, llm), "ai"
        if not attempts:
            raise HTTPException(
                422, "I could not find any courses in that file. Use your unofficial transcript "
                     "(a text PDF from Banner) or paste its text.")

        result = analyze(attempts, CourseCatalog(kb.entries))
        summary = plain_summary(result)
        if llm is not None:
            written = llm.generate(NARRATIVE_SYSTEM, ai_prompt(result))
            if written:
                summary = written
        token = secrets.token_urlsafe(16)
        store[token] = {"expires": time.time() + KEEP_SECONDS, "analysis": result}
        return {"token": token, "read_by": read_by, "summary": summary, "analysis": result,
                "disclaimer": "This is a planning aid based on an unofficial transcript and the "
                              f"{result['catalog']}. Your academic advisor and Degree Works make the final decision.",
                "kept_for_minutes": KEEP_SECONDS // 60}

    @app.post("/transcript/ask")
    def ask(body: AskBody):
        forget_old()
        item: Optional[dict] = store.get(body.token)
        if not item:
            raise HTTPException(404, "That upload has expired. Please upload your transcript again.")
        result = item["analysis"]
        if llm is None:
            return {"answer": plain_summary(result), "sources": []}
        hits = kb.search(body.question, ["advising"], 3)
        passages = "\n\n".join(f"[{e.title}]\n{e.text[:1200]}" for e, _ in hits)
        prompt = (f"Transcript facts:\n{ai_prompt(result)}\n\nMorgan State passages:\n{passages or '(none)'}\n\n"
                  f"Student question: {body.question}")
        answer = llm.generate(ASK_SYSTEM, prompt) or plain_summary(result)
        seen, sources = set(), []
        for e, _ in hits:
            if e.url and e.url not in seen:
                seen.add(e.url)
                sources.append({"title": e.page_title or e.title, "url": e.url})
        return {"answer": answer, "sources": sources}
