FROM python:3.12.13-slim

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

RUN apt-get update && apt-get install -y \
    gdal-bin libgdal-dev libgeos-dev proj-bin proj-data \
    && rm -rf /var/lib/apt/lists/*

COPY . .

COPY --chmod=755 entrypoint.sh entrypoint.sh

ENV PYTHONUNBUFFERED=1

EXPOSE 8001
