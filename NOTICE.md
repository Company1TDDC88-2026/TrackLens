# NOTICE

TrackLens\
Copyright (c) 2026 Company1, TDDC88, Linköping University

TrackLens is released under the MIT licence, see [LICENSE.md](LICENSE.md). It
uses the third-party software below, each under its own licence. None of it
is copied into this repository: it is installed when the image is built
(`Dockerfile`, `docker-compose.yml`) or when the package is installed with pip
and npm. The licences were read from the installed packages' metadata on
2026-12-09.

## Python packages

From `pyproject.toml`, with their dependencies:

| Package | Licence |
|---|---|
| aiohttp | Apache-2.0 AND MIT |
| alembic | MIT |
| fastapi | MIT |
| psycopg | LGPL-3.0-only, used unmodified, as a library |
| psycopg-binary | LGPL-3.0-only; includes libpq and its libraries, each under its own licence |
| psycopg-pool | LGPL-3.0-only, used unmodified, as a library |
| uvicorn | BSD-3-Clause |
| aiohappyeyeballs | PSF-2.0 |
| aiosignal | Apache-2.0 |
| annotated-doc | MIT |
| annotated-types | MIT |
| anyio | MIT |
| attrs | MIT |
| click | BSD-3-Clause |
| frozenlist | Apache-2.0 |
| h11 | MIT |
| idna | BSD-3-Clause |
| mako | MIT |
| markupsafe | BSD-3-Clause |
| multidict | Apache-2.0 |
| propcache | Apache-2.0 |
| pydantic | MIT |
| pydantic-core | MIT |
| sqlalchemy | MIT |
| starlette | BSD-3-Clause |
| typing-extensions | PSF-2.0 |
| typing-inspection | MIT |
| yarl | Apache-2.0 |

## Operator UI

From `src/frontend/package.json`. Included in the built UI:

| Package | Licence |
|---|---|
| react | MIT |
| react-dom | MIT |
| scheduler | MIT |

Used only to build the UI and not included in it: vite and
@vitejs/plugin-react (MIT), and their dependencies (MIT, Apache-2.0,
BSD-3-Clause, ISC and MPL-2.0).

## Container images

| Image or software | Licence and use |
|---|---|
| python:3.12-slim | Debian 13 and Python (PSF-2.0). Every Debian package in the image has its licence in `/usr/share/doc/<package>/copyright` inside the image. |
| FFmpeg | Installed from Debian (package `ffmpeg`), built with `--enable-gpl`, so GPL-2.0-or-later. TrackLens runs the `ffmpeg` and `ffprobe` programs as separate processes and does not link to FFmpeg's libraries. |
| node:24-slim | Node.js (MIT), used only in the build stage that builds the UI; it is not in the final image. |
| postgres:17.11 | PostgreSQL (PostgreSQL License), run by `docker-compose.yml` as the event store. |
