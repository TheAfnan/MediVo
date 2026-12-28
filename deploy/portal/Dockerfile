FROM node:22-bookworm-slim AS web
WORKDIR /web
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY index.html tsconfig.json ./
COPY public public
COPY src src
RUN npm run build -- --mode portal

FROM python:3.12-slim-bookworm AS compiler
WORKDIR /build
RUN sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources \
 && apt-get update && apt-get install -y --no-install-recommends g++ cmake make ca-certificates
RUN python -c "import urllib.request;urllib.request.urlretrieve('https://codeload.github.com/ggml-org/whisper.cpp/tar.gz/refs/tags/v1.8.2','source.tar.gz')" \
 && echo 'bcee25589bb8052d9e155369f6759a05729a2022d2a8085c1aa4345108523077  source.tar.gz' | sha256sum -c - \
 && tar -xzf source.tar.gz --strip-components=1 \
 && cmake -S . -B out -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=OFF -DGGML_OPENMP=OFF -DBUILD_SHARED_LIBS=OFF -DWHISPER_BUILD_TESTS=OFF -DWHISPER_BUILD_EXAMPLES=OFF \
 && cmake --build out --target ggml -j2
COPY deploy/portal/build_asr.sh deploy/portal/recognize.cpp ./
RUN sh build_asr.sh recognize.cpp out /build/recognize

FROM python:3.12-slim-bookworm AS models
WORKDIR /app
COPY server/__init__.py server/download_models.py server/models.sha256 ./server/
RUN python -m server.download_models --prompts-only
COPY deploy/portal/fetch_models.py deploy/portal/whisper.sha256 ./
RUN python fetch_models.py

FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 MEDIVO_LIGHT_SPEECH=1 MEDIVO_COLD=1 \
    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MALLOC_ARENA_MAX=2 MEDIVO_PORTAL_SPEECH=1
WORKDIR /app
ENV MEDIVO_QUICK_SPEECH=1
RUN sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources \
 && apt-get update && apt-get install -y --no-install-recommends espeak-ng \
 && apt-get clean
COPY requirements.txt ./
RUN pip install --no-cache-dir -c requirements.txt fastapi uvicorn 'psycopg[binary]' pgserver cryptography langgraph piper-tts numpy onnxruntime \
 && useradd -m -u 10001 medivo \
 && install -d -m 0700 -o medivo -g medivo /app/.runtime
COPY server /app/server
COPY --from=web /web/dist /app/dist
COPY --from=models --chown=medivo:medivo /app/.models /app/.models
COPY --from=compiler /build/recognize /app/recognize
COPY licenses/whisper*.txt /app/licenses/
USER medivo
EXPOSE 10000
CMD ["python", "-m", "server.portal"]
