# Interview Consultant Assignment (Django + OpenAI)

This project implements the requested pre-interview assignment end-to-end:

1. Dockerized Django app with SQL database (PostgreSQL via Docker Compose).
2. Cloud deployment instructions (Azure App Service first, AWS fallback).
3. Interviewer chatbot that asks dynamic questions.
4. Simulation of 100 conversations between two LLM agents.
5. Automated analysis to extract the most important company action.
6. Authenticated API endpoint exposing that recommendation.
7. Username/password authentication via HTTP Basic Auth.

## Security Note

The OpenAI key shared in chat should be treated as compromised. Rotate it before submission and use a fresh key in `.env`.

## Project Structure

- `interviews/services/simulation.py`: interviewer + employee multi-agent simulation.
- `interviews/services/analysis.py`: aggregation algorithm for board recommendation.
- `interviews/management/commands/run_assignment_pipeline.py`: runs simulation + analysis.
- `interviews/views.py`: authenticated endpoint for board recommendation.

## Quick Start (Local)

### 1) Configure environment

```bash
cp .env.example .env
```

Edit `.env` and set:

- `OPENAI_API_KEY`
- `DJANGO_API_USERNAME`
- `DJANGO_API_PASSWORD`

If running without Docker/PostgreSQL, set:

- `DJANGO_USE_SQLITE=true`
- `POSTGRES_DB=` (empty)

### 2) Start app + DB

```bash
docker compose up --build -d
```

### 3) Run the full assignment pipeline

```bash
docker compose exec web python manage.py run_assignment_pipeline --count 100 --questions 6
```

Notes:
- Questions are clamped to 5-10 to satisfy the assignment requirement.
- Default model is `gpt-4.1-nano` to stay within low token cost.

### 4) Test endpoint

```bash
curl -u "$DJANGO_API_USERNAME:$DJANGO_API_PASSWORD" http://localhost:8000/api/v1/board-recommendation/
```

Health check:

```bash
curl http://localhost:8000/api/v1/health/
```

## API Endpoint (Step 6 + 7)

- URL: `GET /api/v1/board-recommendation/`
- Auth: HTTP Basic Auth (`username/password`)
- Optional filters:
  - `?department=<department_name>`
  - `?theme=<canonical_theme>`
- Response includes:
  - `most_important_thing`
  - `supporting_rationale`
  - `most_common_theme`
  - `conversations_analyzed`
  - `details`

## Advanced Insights API

- URL: `GET /api/v1/board-report/`
- Auth: HTTP Basic Auth (`username/password`)
- Optional filters:
  - `?department=<department_name>`
  - `?theme=<canonical_theme>`
- Response includes:
  - `executive_summary`
  - `top_3_priorities`
  - `tensions`
  - `plan_30_60_90`
  - `confidence_overall`
  - `generation_mode` (`llm_enriched` or `deterministic`)

## Snapshot History API

- URL: `GET /api/v1/board-history/`
- Auth: HTTP Basic Auth (`username/password`)
- Response includes:
  - recent snapshots with mode/confidence/theme
  - trend comparison between latest and previous snapshot

## Manual Refresh API

- URL: `POST /api/v1/admin/run-analysis/`
- Auth: HTTP Basic Auth (`username/password`)
- Body (optional):
  - `limit` (default `100`)
  - `no_llm_insights` (`true/false`)
  - `insight_model` (optional model override)

## Bonus Frontend (Board Dashboard)

- URL: `GET /api/v1/board-dashboard/`
- Auth: HTTP Basic Auth (`username/password`)
- Shows:
  - executive recommendation
  - theme distribution
  - pie-chart view of theme share
  - filter controls (department/theme)
  - snapshot history and trend compare
  - top candidate actions
  - board-oriented visual summary

## Useful Commands

### Create/update API user

```bash
python manage.py create_api_user --username board_user --password board_password
```

### Run only simulation

```bash
python manage.py simulate_conversations --count 100 --questions 6
```

### Run only analysis

```bash
python manage.py analyze_conversations --limit 100
```

## Deployment (Step 2)

### Azure App Service (preferred)

1. Build and push image to Azure Container Registry:

```bash
az group create --name interview-assignment-rg --location westeurope
az acr create --resource-group interview-assignment-rg --name <acr_name> --sku Basic
az acr login --name <acr_name>
docker build -t <acr_name>.azurecr.io/interview-assignment:latest .
docker push <acr_name>.azurecr.io/interview-assignment:latest
```

2. Create App Service plan and web app:

```bash
az appservice plan create --name interview-plan --resource-group interview-assignment-rg --is-linux --sku B1
az webapp create --resource-group interview-assignment-rg --plan interview-plan --name <unique_webapp_name> --deployment-container-image-name <acr_name>.azurecr.io/interview-assignment:latest
```

3. Configure environment variables in App Service:

- `DJANGO_SECRET_KEY`
- `DJANGO_DEBUG=false`
- `DJANGO_ALLOWED_HOSTS=<unique_webapp_name>.azurewebsites.net`
- `OPENAI_API_KEY=<rotated_key>`
- `DJANGO_API_USERNAME`
- `DJANGO_API_PASSWORD`
- Postgres variables (`POSTGRES_*`) if using managed PostgreSQL
  - for Azure PostgreSQL set `POSTGRES_SSLMODE=require`

4. Set startup command if needed:

```bash
gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 2
```

### AWS fallback (Elastic Beanstalk)

- Use Docker platform.
- Supply same env vars in EB console.
- Ensure security group allows HTTP (80/443).
- Attach managed PostgreSQL (RDS) and set `POSTGRES_*` env vars.

## Timeline Feasibility

A 1-week timeline (deadline: **March 9, 2026**) is reasonable for this scope. This codebase is structured so you can deliver an MVP in the first 1-2 days and spend remaining time polishing deployment, tests, and demo quality.

## Suggested Submission Artifacts (Step 8 + 9)

1. Live endpoint URL + basic auth credentials.
2. Public/private GitHub repository link.
3. A short README section with:
   - exact model used,
   - final recommendation output,
   - rough OpenAI spend.
