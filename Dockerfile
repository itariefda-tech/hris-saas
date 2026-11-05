FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FLASK_ENV=production \
    PORT=5010

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    fonts-crosextra-carlito \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && pip install --no-cache-dir gunicorn

COPY . .

EXPOSE 5010

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5010/healthz', timeout=3).read()" || exit 1

CMD ["gunicorn", "--access-logfile", "-", "--error-logfile", "-", "--capture-output", "-b", "0.0.0.0:5010", "app:create_app()"]
