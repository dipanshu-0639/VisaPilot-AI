FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1 HOME=/home/pilot FASTEMBED_CACHE_PATH=/home/pilot/fastembed
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libgomp1 libsm6 libxext6 libxrender1 libglx0 ca-certificates fonts-dejavu-core && rm -rf /var/lib/apt/lists/* && useradd --create-home --uid 10001 pilot
COPY requirements-api.txt ./
RUN python -m venv .venv-api && .venv-api/bin/python -m pip install -r requirements-api.txt && .venv-api/bin/python -m pip check
COPY requirements-langchain.txt ./
RUN python -m venv .venv-rag && .venv-rag/bin/python -m pip install -r requirements-langchain.txt && .venv-rag/bin/python -m pip check
COPY requirements.txt deploy13b/ocr.generated.txt ./
RUN sed -i 's/^numpy==.*/numpy==2.3.5/' requirements.txt && python -m venv venv312 && venv312/bin/python -m pip install -r requirements.txt -r ocr.generated.txt && venv312/bin/python -m pip check
COPY backend/ ./backend/
COPY deploy13b/db_image.py /tmp/db_image.py
RUN python /tmp/db_image.py && mkdir -p uploads generated_forms && chown pilot:pilot uploads generated_forms
USER pilot
RUN venv312/bin/python -c "import cv2,pymupdf,numpy,paddle,paddleocr; assert cv2.data.haarcascades" && .venv-rag/bin/python -c "import langchain_core,fastembed,faiss" && .venv-api/bin/python -c "import fastapi,sqlalchemy,psycopg,argon2,jwt"
CMD ["/app/.venv-api/bin/python","-m","uvicorn","backend.api.main:app","--host","0.0.0.0","--port","8000","--workers","1","--no-access-log"]


