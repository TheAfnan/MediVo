FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 MEDIVO_LINE_HOST=0.0.0.0
WORKDIR /app
COPY requirements.txt /app/
# Telephone speech is rendered by the carrier. No Whisper or Piper models are needed.
RUN pip install --no-cache-dir -c requirements.txt fastapi uvicorn 'psycopg[binary]' pgserver cryptography langgraph twilio \
 && useradd -m -u 10001 medivo \
 && install -d -m 0700 -o medivo -g medivo /app/.runtime
COPY --chown=medivo:medivo server /app/server
USER medivo
EXPOSE 3109
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/healthz' % os.getenv('PORT', '3109'), timeout=3)"
CMD ["python", "-m", "server.gateway"]
