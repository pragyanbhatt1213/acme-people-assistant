# Acme People

Acme People is an employee self-service app for profile details, leave balances,
leave history, and company leave policy. The frontend is React and TypeScript;
the API is FastAPI; PostgreSQL stores employee and policy data.

## Demo video

[Watch the Acme People walkthrough & edge-case demo (Google Drive)](https://drive.google.com/drive/folders/1nZGFpYCIpVkajYtbdhCnOUimacD6NeG9?usp=sharing)

## Run the app

You need Docker Desktop with Docker Compose. From the project folder, create
your local environment file:

```powershell
Copy-Item .env.example .env
```

Set `GEMINI_API_KEY` in `.env` to enable free-text questions. The example value
is a placeholder: the app can start without a real key, and quick actions still
work, but free-text chat will be unavailable.

Start the full app with one command:

```powershell
docker compose up --build
```

Open [http://localhost:5173](http://localhost:5173) and choose an employee to
sign in. This project uses mock login for the demo; no password is requested.
The first start builds the containers, creates the database schema, seeds the
demo data, and starts the backend and frontend. Check
[http://localhost:8000/health](http://localhost:8000/health) if you want to
confirm the API is ready.

Quick-action buttons for profile, balance, and history go directly to the
backend and do not call Gemini. Free-text chat uses Gemini to choose an allowed
action; the backend retrieves and verifies the data and builds the response.

To run in the background, use `docker compose up -d --build`. Stop the services
with `docker compose down`; this keeps the database volume.

## Configuration

`.env.example` lists the available environment variables. Important settings:

- `GEMINI_API_KEY`: Gemini API key for free-text chat.
- `GEMINI_MODEL`: model used for the primary chat attempt.
- `POSTGRES_PASSWORD` and `APP_DB_PASSWORD`: local database passwords; replace
  the example values for any shared or deployed environment.
- `GEMINI_TIMEOUT_SECONDS`, `LLM_TOTAL_DEADLINE_SECONDS`, and
  `LLM_MAX_RETRIES`: control Gemini request timing and retries.

Do not commit `.env` or paste credentials into issues, screenshots, or videos.
If Gemini is unavailable, the chat reports a temporary error; the UI may offer
a retry with the alternate model. Quick actions remain available.

## Tests

For backend tests, install Python 3.11 and the development requirements, then
start PostgreSQL:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements-dev.txt
docker compose up -d db
Set-Location backend
python -m pytest -m "not live_gemini" -q
ruff check app tests
Set-Location ..
```

For frontend tests and the TypeScript check:

```powershell
npm --prefix frontend ci
npm --prefix frontend test
npm --prefix frontend run lint
```

Live Gemini tests are separate and require a working `GEMINI_API_KEY`:

```powershell
Set-Location backend
python -m pytest -m live_gemini -s -q
Set-Location ..
```

If GNU Make is installed, `make test` runs the backend suite and
`make test-frontend` runs the frontend tests.

## Project notes

[Design note](DESIGN_NOTE.md)
