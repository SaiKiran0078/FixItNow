# Stage 1: build the React app
FROM node:26-alpine AS web
ARG VITE_MAP_TILE_URL=""
ARG VITE_MAP_ATTRIBUTION=""
ENV VITE_MAP_TILE_URL=${VITE_MAP_TILE_URL} VITE_MAP_ATTRIBUTION=${VITE_MAP_ATTRIBUTION}
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend ./
RUN npm run build

# Stage 2: FastAPI serves the API and the built React app from one origin
FROM python:3.14-slim
WORKDIR /srv
ENV APP_ENV=production PYTHONUNBUFFERED=1
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend ./backend
COPY --from=web /web/dist ./frontend/dist
WORKDIR /srv/backend
RUN useradd -m app && chown -R app /srv
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request as u; u.urlopen('http://localhost:8000/api/health')" || exit 1
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
