FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

# Scraping (Playwright + Chromium) é opcional: aumenta a imagem em ~500 MB.
ARG INSTALL_PLAYWRIGHT=false

COPY pyproject.toml ./
COPY app ./app
RUN pip install --upgrade pip \
 && pip install . \
 && if [ "$INSTALL_PLAYWRIGHT" = "true" ]; then \
      pip install "playwright>=1.45" && playwright install --with-deps chromium; \
    fi

COPY alembic.ini ./
COPY alembic ./alembic

RUN useradd --create-home appuser
USER appuser

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"

CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers"]
