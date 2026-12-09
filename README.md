# HelperAI Chat

A React chat interface migrated to a Python FastAPI backend with MongoDB persistence.

## Stack

- React 18, Vite, Tailwind CSS, and TypeScript-ready JavaScript components
- FastAPI and Uvicorn
- MongoDB with Motor
- Gemini as the AI provider
- Tavily for web search on time-sensitive questions
- Docker Compose for MongoDB and the API

## Local setup

Create and configure the backend environment file:

```powershell
if (-not (Test-Path .\backend\.env)) {
  Copy-Item .\backend\.env.example .\backend\.env
}
```

Replace the placeholder MongoDB passwords in `backend/.env` with strong values,
set `GEMINI_API_KEY` from Google AI Studio, and set `JWT_SECRET_KEY` to a new
random value (for example,
`python -c "import secrets; print(secrets.token_urlsafe(48))"`). The same file
is used by the backend and Docker Compose. Keep an existing `backend/.env` so
local credentials and configuration are preserved.

The backend also reads `backend/.env.local` for local-only overrides. Keep
credential files out of source control. Configure `GEMINI_MODEL` if you want to
use a model other than the default `gemini-2.5-flash`. Gemini requests are made
by FastAPI; the API key is never included in the frontend bundle.

## Real-time web search

Time-sensitive Gemini questions (for example, requests about today's news,
latest versions, weather, or current prices) use Tavily Search before Gemini.
General questions continue to use Gemini directly. Search results are treated
as untrusted evidence, and successful searches display clickable source links
below the answer. If search is disabled, fails, returns no sources, or reaches
the daily cap, HelperAI reports that instead of presenting an ungrounded answer
as current.

Set these backend-only environment variables:

```text
TAVILY_API_KEY=your_tavily_key
WEB_SEARCH_ENABLED=true
WEB_SEARCH_DAILY_LIMIT=5
```

The app uses Tavily's **Basic Search** (`search_depth=basic`) with one request
per eligible question, no retries, and at most five results. Basic Search costs
one Tavily credit per query. A MongoDB atomic counter enforces a global limit
of five searches per UTC day across all app users; failed search attempts also
consume a slot so concurrent requests cannot exceed the cap. The counter resets
on the next UTC day. Tavily describes its free plan on its
[quickstart](https://docs.tavily.com/documentation/quickstart), which currently
lists 1,000 API credits per month for the free tier; confirm the allowance in
your account because plans can change. The app cap allows at most 155 search
attempts in a 31-day month. Requests ask Tavily to fetch pages live
(`max_age_hours=0`); Tavily documents live fetching as best-effort on
non-paying plans. If unavailable, HelperAI reports the failure and does not
present an ungrounded answer as current. This integration does not enable
pay-as-you-go or change your subscription.

For successful searches, the backend sends its UTC retrieval time and any
publication dates Tavily returned with source metadata. Gemini is instructed
to answer from those results only, cite matching source numbers, distinguish
conflicting or uncertain evidence, and avoid filling in missing figures.
Gold, weather, stock, news, and general-current questions have dedicated
response guidance; domain-specific values are reported only when present in
the results. Retrieval time is not the same as a source publication time.

Do not add `TAVILY_API_KEY` to any `VITE_` variable. For Docker Compose, use
the backend environment file as usual; set `WEB_SEARCH_ENABLED=true` there to
enable searching. No Tavily key or search credential is sent to the browser.

## API request limits and timeouts

The API stores rate-limit counters in MongoDB so limits apply across API
workers. Defaults allow 12 chat requests per user per minute, 10 sign-in
attempts per client IP per 15 minutes, and 5 registrations per client IP per
hour. Requests over a limit receive HTTP 429 and a `Retry-After` header. The
existing global Tavily cap still limits searches to 5 per UTC day.

MongoDB connection and socket timeouts default to 5 seconds for server
selection, 5 seconds for connection establishment, and 15 seconds for socket
operations. Gemini requests remain bounded by the existing 120-second timeout;
Tavily requests use a 12-second timeout and a 4-second connection timeout.
These limits can be changed with the `*_RATE_*` and
`MONGODB_*_TIMEOUT_MS` settings in `backend/.env`.

Sign-in and registration limits use the client address supplied by the ASGI
server. In deployments behind a proxy, configure trusted proxy handling so the
server supplies the real client address; do not trust arbitrary forwarded-IP
headers.

Start MongoDB and install frontend dependencies:

```powershell
docker compose --env-file backend/.env up -d mongodb
npm install --prefix frontend
```

Install and start the API and frontend:

```powershell
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
pip install -r backend/requirements.txt
npm --prefix frontend run dev:full
```

Open `http://localhost:5173`.

## Run the API and MongoDB with Docker

Docker Compose runs MongoDB and the Gemini/Tavily-backed API:

```powershell
docker compose --env-file backend/.env up --build
```

The API is available at `http://localhost:8000`; Swagger documentation is at `http://localhost:8000/docs`.
Run the frontend separately with `npm --prefix frontend run dev`.

## Structure

```text
frontend/
  api/
  src/
  package.json
  vite.config.js
backend/
  app/
  requirements.txt
  .env.example
docker-compose.yml
mongo-init.js
README.md
```

The backend application contains:

```text
backend/app/
  main.py
  config.py
  database.py
  models.py
  routers/
  services/
```
