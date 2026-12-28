FROM node:22-bookworm-slim AS web
WORKDIR /web
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY deploy/portal/package*.json ./deploy/portal/
RUN npm ci --prefix deploy/portal --ignore-scripts --no-audit --no-fund
COPY index.html tsconfig.json ./
COPY public public
COPY src src
RUN npm run build -- --mode portal && mkdir -p dist/whisper \
 && cp deploy/portal/node_modules/@huggingface/transformers/dist/transformers.min.js \
       deploy/portal/node_modules/@huggingface/transformers/dist/ort-wasm-simd-threaded.jsep.* dist/whisper/
COPY deploy/portal/dictation.js /web/dist/whisper/

FROM python:3.12-slim-bookworm AS models
WORKDIR /app
COPY server/__init__.py server/download_models.py server/models.sha256 ./server/
RUN python -m server.download_models --prompts-only
COPY deploy/portal/fetch_models.py deploy/portal/whisper.sha256 ./
RUN python fetch_models.py

FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 MEDIVO_LIGHT_SPEECH=1 MEDIVO_COLD=1 \
    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MALLOC_ARENA_MAX=2
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -c requirements.txt fastapi uvicorn 'psycopg[binary]' pgserver cryptography langgraph piper-tts numpy onnxruntime \
 && useradd -m -u 10001 medivo \
 && install -d -m 0700 -o medivo -g medivo /app/.runtime
COPY server /app/server
COPY --from=web /web/dist /app/dist
COPY --from=models --chown=medivo:medivo /app/.models /app/.models
COPY --from=models /app/whisper /app/dist/whisper
USER medivo
EXPOSE 10000
CMD ["python", "-m", "server.portal"]
