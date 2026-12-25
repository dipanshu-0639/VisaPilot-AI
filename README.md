# VisaPilot AI

[Open VisaPilot](https://visapilot-ai.duckdns.org) · [Architecture](#architecture) · [Run locally](#run-locally) · [Evaluation](#evaluation)

VisaPilot helps travellers from India prepare tourist visa paperwork and plan trips to **Japan, Singapore, Thailand and the UAE**. A traveller can save an application, check documents against trip dates, ask questions against a destination guide and download a daily itinerary.

**Demo use only.** Use fictional documents and sample details. Readiness reflects checklist progress and evidence. VisaPilot cannot predict approval, submit applications or collect government fees. Check current requirements with official sources before travel.

## Try a Japan trip

1. Choose Japan, select a student profile and enter future travel dates. Sign in with a test account and save the trip.
2. Open Documents in sample mode. Compare a fictional booking with the passport reference and check whether the return date matches the trip.
3. Review each flagged field. Leave a missing document unchecked so the remaining work stays visible.
4. Save a day plan, reopen the application from the dashboard and export the itinerary PDF. Confirm that the dates and activities match the saved trip.

## What the application does

| Area | Behaviour |
| --- | --- |
| Explore | Search by country or city, filter destinations, shortlist options and compare dated guide information. |
| Guided application | Carry dates and applicant profile into an eight-step plan. Estimate group fees and save reminder progress in the current browser. |
| Documents | Extract passport fields, validate the machine-readable zone (MRZ) and compare supporting files against the selected trip. A human reviews the result. |
| Visa guide | Retrieve local guide evidence with source links. Use Gemini where configured, with local guidance when generation is unavailable. |
| Forms | Prepare reviewed PDF drafts for Japan and Singapore. Other destinations do not have the same passport autofill workflow. |
| Travel planner | Edit daily stops, move map pins and compare spending against an INR budget. Export itinerary and expense reports. |

## Architecture

The EC2 host runs Nginx. It serves the compiled React app and forwards API requests to FastAPI on the same origin. The browser never needs a public database or API port.

```mermaid
flowchart TD
    B["Desktop or mobile browser"] -->|HTTPS| N
    subgraph EC2["AWS EC2 · Ubuntu"]
      N["Nginx · TLS and rate limits"] -->|Static files| UI["React and TypeScript build"]
      N -->|"/api/ via 127.0.0.1:8000"| API
      subgraph DC["Docker Compose"]
        API["FastAPI · JWT authentication"] -->|SQLAlchemy| DB[("PostgreSQL 16")]
        API --> OCR["PaddleOCR and document checks"]
        API --> RAG["Guide retrieval · LangChain and FAISS"]
        API --> PDF["PDF renderer"]
      end
      DB --> VOL[("Persistent volume")]
      MAP["Read-only map assets"] --> PDF
      GUIDES["Local guide snapshots"] --> RAG
    end
    RAG -. Optional generation .-> G["Gemini API"]
```

- **Accounts and trips** use PostgreSQL, SQLAlchemy and Alembic migrations. The application uses Argon2id password hashing and bearer tokens. Some guide progress stays in the browser.
- **Documents** use a separate Python environment for OCR. Review extracted fields before generating a draft. Form drafts and itinerary exports are separate workflows.
- **Guide answers** use dated local notes with source links. Gemini is optional. The local guide path remains available without a model key.
- **Deployment** uses GitHub Actions for API tests, frontend compilation and Docker image builds. Deployment to EC2 is manual. DuckDNS updates run under systemd and Certbot manages certificate renewal.

## Evaluation

Local MLflow runs compared the first retrieved topic with the expected topic on the same 32 questions.

| Retrieval method | First topic correct | Median retrieval time | Peak worker RSS |
| --- | ---: | ---: | ---: |
| TF-IDF | 18/32 | 0.4 ms | 187.2 MiB |
| Hybrid with MiniLM | 17/32 | 20.3 ms | 441.6 MiB |

TF-IDF remains a useful baseline on this small set. A one-question gap gives little evidence about which approach generalises. These timings exclude answer generation. A larger evaluation should include paraphrases, ambiguous queries and questions outside the guide.

A separate mobile PaddleOCR run found the expected phrase in five synthetic samples with a median time of 2.60 seconds. This checks a narrow extraction task. Real passport accuracy remains unmeasured.

DVC tracks a four-file guide snapshot using an S3 remote. The running application reads local files under `data/visa_guides`. Updating the tracked snapshot and updating the runtime guides are separate steps.

## Run locally

These commands target the complete Windows project, including the backend, migrations, destination data and templates. Use Python 3.12, Node.js 22.12+ with npm and a running local PostgreSQL server. Run commands in PowerShell from the repository root. Skip provisioning for an existing installation.

### 1. Prepare the environments

```powershell
py -3.12 -m venv .venv-api
py -3.12 -m venv venv312
py -3.12 -m venv .venv-rag
.\.venv-api\Scripts\python.exe -m pip install -r requirements-api.txt
.\venv312\Scripts\python.exe -m pip install -r requirements.txt
.\.venv-rag\Scripts\python.exe -m pip install -r requirements-langchain.txt
npm.cmd --prefix frontend ci
```

Check the complete project's worker configuration for any machine-specific OCR engine, retrieval model, index or PDF template setup. The guide worker may require a separate initial data build. Keep the three environments separate.

### 2. Initialise a fresh database

In psql as a local database administrator, run the following once. The password prompt avoids putting a password in the command.

```sql
CREATE ROLE visapilot_user LOGIN;
\password visapilot_user
CREATE DATABASE visapilot_db OWNER visapilot_user;
```

Return to PowerShell. The local connection expects 127.0.0.1 on port 5432.

```powershell
.\.venv-api\Scripts\python.exe -m backend.database.configure
.\.venv-api\Scripts\python.exe -m backend.auth.configure
.\.venv-api\Scripts\python.exe -m alembic upgrade head
```

The first two commands configure the local database password and signing key. Keep the root `.env` private. Optional Gemini configuration uses `GEMINI_API_KEY` and `GEMINI_MODEL`. Never put secrets in Vite variables.

### 3. Start the two services

Terminal 1

```powershell
.\.venv-api\Scripts\python.exe -m uvicorn backend.api.main:app --host 127.0.0.1 --port 8000
```

Terminal 2

```powershell
npm.cmd --prefix frontend run dev
```

Open [Explore](http://127.0.0.1:5173), check [database health](http://127.0.0.1:8000/api/v1/database/health) and inspect [API docs](http://127.0.0.1:8000/docs). The health response should include `"database": "connected"`. It tests the database connection only.

## Deployment checks

The local setup above uses Vite. The deployed site serves the compiled frontend from Nginx. The EC2 override files and host configuration may need to be supplied separately.

| Check | Expected result |
| --- | --- |
| Open the dashboard after signing in again | The saved Japan application appears |
| Request applications, profile or chat status without a token from an allowed client | HTTP 401 |
| Download an itinerary after recreating the API container | The PDF opens and contains the selected dates |
| Check the certificate renewal configuration | The Certbot dry run succeeds |

### Troubleshooting a PDF export failure

An itinerary export returned HTTP 500 because the API container could not read `/app/frontend/src/kmap/places.json`. The file existed on the host. The EC2 Compose override makes the directory available to the API through a read-only bind mount.

```yaml
services:
  api:
    volumes:
      - ./frontend/src/kmap:/app/frontend/src/kmap:ro
```

Merge the entry into the existing API volumes list. Preserve other mounts. After recreating the API service, check that the JSON catalogue and destination images are readable inside the container, then open a newly exported PDF.

## Before a wider release

- Add a PDF export regression test against the packaged API and verify it on a clean deployment.
- Test account isolation with two fictional users and document retention and deletion behaviour.
- Practise a database restore and add alerts for repeated export failures and provider quota errors.

Keep credentials, uploads, backups and generated documents out of Git. Preserve [map and image attribution](frontend/src/kmap/SOURCES.md).
