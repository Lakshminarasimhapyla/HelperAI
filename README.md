# HelperAI Chat

A React chat interface migrated to a Python FastAPI backend with MongoDB persistence.

## Stack

- React 18, Vite, Tailwind CSS, and TypeScript-ready JavaScript components
- FastAPI and Uvicorn
- MongoDB with Motor
- Ollama as the local AI provider
- Groq as an optional cloud provider
- Docker Compose for MongoDB and the API

## Local setup

Install Ollama and pull a model:

```powershell
ollama pull llama3.2
```

Create and configure the backend environment file:

```powershell
if (-not (Test-Path .\backend\.env)) {
  Copy-Item .\backend\.env.example .\backend\.env
}
```

Replace the placeholder MongoDB passwords in `backend/.env` with strong values,
and set `JWT_SECRET_KEY` to a new random value (for example,
`python -c "import secrets; print(secrets.token_urlsafe(48))"`). The same file
is used by the backend and Docker Compose. Keep an existing `backend/.env` so
local credentials and configuration are preserved.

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

The API container can access Ollama installed on Windows through `host.docker.internal`:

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
