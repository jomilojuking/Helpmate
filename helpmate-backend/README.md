# Helpmate Backend

Backend for Helpmate, an AI support system for Morgan State University computer science students (mainly freshmen and sophomores).

```
morgan.edu pages ──(python -m app.ingest)──> site_cache.json ──> Knowledge Base
                                                                      │
Student -> /chat -> Question Router -> Advising Agent ────────────────┤
                                    -> Support Agent  ────────────────┤  (each searches its own categories)
                                    -> Learning Agent ────────────────┘
```

**Nothing about Morgan State is written into the code.** The advising and support knowledge is pulled from the pages listed in `app/data/sources.json`, and every answer cites the page it came from and when it was last read.

## First run

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env              # set HELPMATE_USER_AGENT (add your email); ANTHROPIC_API_KEY is optional

python -m app.ingest              # fetch the Morgan pages -> app/data/site_cache.json (needs internet)
uvicorn app.main:app --reload     # http://localhost:8000/docs
```

Check that it worked:

```bash
curl -s localhost:8000/kb/status          # per-page status, last read time, entry count, errors
curl -s localhost:8000/chat -H 'content-type: application/json' \
  -d '{"message": "What do I take my first semester?"}'
```

Run tests: `pytest`

## How the website ingestion works

`python -m app.ingest` reads `app/data/sources.json`, and for each page it:

1. **Fetches** it politely: identifies itself with `HELPMATE_USER_AGENT`, obeys `robots.txt`, waits `HELPMATE_REQUEST_DELAY` seconds between requests.
2. **Extracts** the readable text from HTML (drops nav, scripts, footers; keeps headings, lists, and table rows) or from a PDF.
3. **Splits** it into short, single-topic chunks (about 150 words) so search finds the right passage.
4. **Stores** each chunk with its source URL, category, and `fetched_at`. `verified` is true when the page is on morgan.edu.

It is safe to re-run. A page that fails keeps its previous entries (status `stale`) instead of being wiped, and one bad page never stops the others.

| Status | Meaning |
|---|---|
| `updated` / `unchanged` | Fetched fine; content changed or didn't |
| `fallback` | Live fetch failed, so the saved copy listed under `fallback_file` was used |
| `stale` | Fetch failed; older entries from the last good run are still being served |
| `failed` | Fetch failed and there is nothing to fall back on |

`--only URL` re-ingests a single page: `python -m app.ingest --only https://morgan.edu/finaid/scholarships`

### Keeping it current

- `HELPMATE_REFRESH_HOURS=24` (default) re-ingests in the background on startup when the cache is older than that, and swaps the new index in without a restart.
- Set `HELPMATE_ADMIN_TOKEN` to enable `POST /admin/refresh` (send it in the `X-Admin-Token` header) to refresh on demand.
- Or run `python -m app.ingest` from a scheduled job.

### Adding or changing pages

Edit `app/data/sources.json`:

```json
{"url": "https://www.morgan.edu/...", "category": "advising|support",
 "tags": ["extra", "search", "words"],
 "selector": "main .content",            // optional: CSS selector if the page text comes out wrong
 "fallback_file": "fallback/page.pdf"}   // optional: saved copy used if the live fetch fails
```

URL words are added as search tags automatically. The two catalog sources have PDF fallbacks in `app/data/fallback/` because catalog pages often load their content with JavaScript, which a plain fetch can't see. If a page ingests as `failed` with "page has no readable text", print it to PDF, drop it in `fallback/`, and set `fallback_file`.

## Pieces

| Piece | File |
|---|---|
| API (`/chat`, `/agents`, `/kb/search`, `/kb/status`, `/admin/refresh`, `/feedback`, `/health`) | `app/main.py` |
| Router (keyword scoring; course codes like COSC 220 count toward advising) | `app/router.py` |
| Orchestrator (per-session history; vague follow-ups stay with the last agent) | `app/orchestrator.py` |
| Agents | `app/agents/` |
| Knowledge base (BM25 search, title bonus, a few synonyms like junior -> third year) | `app/knowledge_base.py` |
| Ingestion (fetch, extract, chunk, cache) | `app/ingest/` |
| Optional LLM (`ANTHROPIC_API_KEY`); without it agents quote the retrieved pages with their links | `app/llm.py` |

`app/data/learning.json` holds a handful of general CS explanations (recursion, Big O, debugging, ...) for the Learning Agent. They are not from the website and are marked unverified.

## Things to know

- The catalog's own pages disagree in places (for example the sequence lists COSC 241 where the program page lists COSC 243, and elective counts differ between pages). Ingestion keeps what each page says, and the agents are told to send students to their advisor and DegreeWorks to confirm.
- Retrieval is keyword-based. If it misses on real student questions, the next step is embeddings; the agents only depend on `KnowledgeBase.search`.
- Before any public deployment: add auth and rate limiting, and ask the university whether crawling the site is okay (put a contact address in the user agent).
