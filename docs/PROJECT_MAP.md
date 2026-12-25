# VisaPilot project map

## Start here

Use Python 3.12 from the project root. Start FastAPI with
`./.venv-api/Scripts/python.exe -m uvicorn backend.api.main:app --host 127.0.0.1 --port 8000`
and run `npm.cmd run dev` from `frontend` in another terminal.

## Code ownership

- `backend/api/main.py` mounts routes. Application routes load the planner and expense handlers. Keep the route registration imports.
- `backend/api/gemini_settings.py` reads planner and spending-tip configuration on demand. Chat runs separately in the RAG worker.
- `backend/auth` handles sign-in. `backend/database` owns SQLAlchemy models and Alembic migrations.
- `backend/services` contains document, OCR, visa, form and readiness logic. Retrieval lives in `visa_rag`.
- `frontend/src/main.tsx` owns navigation. Dashboard, Planner, Expenses, Passport, Draft and Verification are feature components. Shared requests and trip types live in `frontend/src/shared/api.ts`.
- `frontend/src/kmap` includes assets also used by PDF export. Keep it available to the API.
- `data` holds guides, rules and PDF templates. Keep real documents outside this tree.

## Runtime separation

Keep .venv-api for FastAPI, venv312 for document workers and .venv-rag for retrieval. Install their separate requirements independently. Avoid merging pins across environments. Keep the frontend lock file.
The root .env belongs on your machine. Review tracked files before sharing. Git ignore rules do not remove tracked content or clean repository history.
Use only fictional documents for tests. The cleanup leaves uploads and generated forms untouched.

## Regression checks from PowerShell

    .\.venv-api\Scripts\python.exe -m unittest discover -s api_tests -v
    .\venv312\Scripts\python.exe -m unittest discover -s tests -v
    .\.venv-rag\Scripts\python.exe -m unittest discover -s tests/rag -v
    npm.cmd --prefix frontend run build

Run checks with servers stopped. Restart after success and verify a saved itinerary, map and expense report.
