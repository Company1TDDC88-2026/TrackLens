# BUILD THE OPERATOR UI
# node:24-slim (Node 24.21.0)
FROM node:24-slim@sha256:d6aa754f16b3197301076f047b5def2f02ea1dbbc2ca920407d46d7ec7f87b20 AS ui

WORKDIR /ui

COPY src/frontend/package.json src/frontend/package-lock.json ./
RUN npm ci

COPY src/frontend/ ./
# Empty, so the UI calls the API on its own origin: the API serves this build (UI_DIR).
RUN VITE_API_URL= npm run build

# RUN PYTHON APPLICATION
FROM python:3.12-slim@sha256:2f17fc044b579bab302c2e8054d3a686e2cb9a83de48e70534b94cd8ebbe06a9

# ffmpeg: the video buffer and the clip service
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid app --create-home --shell /usr/sbin/nologin app

WORKDIR /app

COPY pyproject.toml .
COPY src/main/python ./src/main/python

RUN pip install --no-cache-dir '.[capture,store,api]'

# alembic.ini finds the migrations in ./src; the camera config is config/camera_1.json
COPY alembic.ini .
COPY config ./config
COPY --from=ui /ui/dist ./ui

ENV UI_DIR=/app/ui

# Where docker-compose.yml mounts its volumes. A new Docker volume takes the
# owner of its folder in the image, so the app user can write to it.
RUN mkdir /data /video /frames && chown app:app /data /video /frames

USER app:app

# The API by default. Every process runs as python -m company1.<module>, see
# docs/deployment/README.md; migrations run with alembic upgrade head.
CMD ["python", "-m", "company1.api.app"]
