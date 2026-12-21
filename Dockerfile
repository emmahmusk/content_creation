FROM node:22-bookworm-slim AS asset-build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY static ./static
COPY scripts/build-assets.mjs ./scripts/build-assets.mjs
RUN npm run build:assets

FROM python:3.13-slim
COPY --from=node:22-bookworm-slim /usr/local/bin/node /usr/local/bin/node
ENV YOUTUBE_JS_RUNTIME=node
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
COPY --from=asset-build /app/.asset_build ./.asset_build
RUN SECRET_KEY=build-only-static-key-1234567890-abcdefghij-1234567890 python manage.py collectstatic --noinput --ignore='*.map'
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--timeout", "120"]
