# 🚕 Small Taxi System

A microservices-based taxi platform composed of two independently deployable Python services — **Taxi Driver** and **Taxi Client** — wired together through Kafka, Redis, and PostGIS, coordinated via Docker Compose.

---

## Table of Contents

- [Architecture Overview](#architecture-overview)
- [Services](#services)
- [Infrastructure](#infrastructure)
- [Getting Started](#getting-started)
  - [Prerequisites](#prerequisites)
  - [Environment Setup](#environment-setup)
  - [Running the Full Stack](#running-the-full-stack)
  - [Service Ports](#service-ports)
- [taxi\_driver — Details](#taxi_driver--details)
  - [Tech Stack](#tech-stack)
  - [Key Features](#key-features)
  - [Environment Variables](#environment-variables)
  - [Database Migrations](#database-migrations)
  - [Testing](#testing)
  - [Linting](#linting)
- [taxi\_client — Details](#taxi_client--details)
- [Project Structure](#project-structure)

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                      Docker Network                         │
│                   taxi_system_network                       │
│                                                             │
│  ┌──────────────┐     Kafka      ┌──────────────────────┐  │
│  │  taxi_driver │◄──────────────►│    taxi_client       │  │
│  │  (FastAPI)   │                │  (Django + Celery)   │  │
│  │   :8000      │                │      :8001           │  │
│  └──────┬───────┘                └──────────┬───────────┘  │
│         │                                   │              │
│  ┌──────▼───────┐                ┌──────────▼───────────┐  │
│  │taxi_driver_db│                │   taxi_client_db     │  │
│  │ PostGIS :5433│                │   PostGIS :5432      │  │
│  └──────────────┘                └──────────────────────┘  │
│                                                             │
│  ┌────────────┐  ┌──────────────┐  ┌────────────────────┐  │
│  │   Redis    │  │  Nominatim   │  │     Kafka UI       │  │
│  │   :6379    │  │    :8080     │  │      :8003         │  │
│  └────────────┘  └──────────────┘  └────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

---

## Services

**`taxi_driver`** — the driver-facing backend. Handles driver registration, real-time geolocation, vehicle assignment, area/zone management, and driver notifications. Built on FastAPI with a fully async stack.

**`taxi_client`** — the passenger-facing backend. Handles client-side operations and communicates with the driver service over Kafka. Uses Celery with Celery Beat for background and scheduled task processing.

---

## Infrastructure

| Service | Image / Source | Role |
|---|---|---|
| `taxi_driver_db` | `postgis/postgis:17-3.6-alpine` | Driver database with geospatial support |
| `taxi_client_db` | `postgis/postgis:17-3.6-alpine` | Client database with geospatial support |
| `kafka_cn` | Custom KRaft build (`./kafka/`) | Event broker — no Zookeeper required |
| `kafka_ui` | `provectuslabs/kafka-ui` | Kafka management UI |
| `redis` | `redis:7.4` | Shared cache and Celery broker |
| `nominatim` | Custom build (`./nominatim/`) | Self-hosted OpenStreetMap geocoding |

---

## Getting Started

### Prerequisites

- Docker & Docker Compose
- Python 3.12+ (local development only)
- [uv](https://github.com/astral-sh/uv) package manager (for `taxi_driver` local development)

### Environment Setup

**Root level** (shared Redis password):
```bash
cp .env.example .env
# Set REDIS_PASSWORD in .env
```

**`taxi_driver` service:**
```bash
cp taxi_driver/_env taxi_driver/.env
cp taxi_driver/_env.test taxi_driver/.env.test
# Fill in values for both files
```

**`taxi_driver` database** — create `taxi_driver/.db.env`:
```env
POSTGRES_USER=taxi_driver_db_user
POSTGRES_PASSWORD=taxi_driver_password
POSTGRES_DB=taxi_driver_database
```

**`taxi_client` service** — create `taxi_client/.env` and `taxi_client/.db.env` with Django settings and PostGIS credentials respectively.

**Nominatim** — create `nominatim/.env` with your OSM data import configuration.

### Running the Full Stack

```bash
docker compose up --build
```

To bring up individual services:

```bash
# Driver service + its database
docker compose up taxi_driver_backend taxi_driver_db

# Client service + all its dependencies
docker compose up taxi_client_backend taxi_client_db redis kafka_cn taxi_client_celery
```

### Service Ports

| Service | Host Port | Description |
|---|---|---|
| `taxi_driver_backend` | `8000` | Driver API (FastAPI) |
| `taxi_client_backend` | `8001` | Client API (Django) |
| `taxi_driver_db` | `5433` | Driver PostgreSQL |
| `taxi_client_db` | `5432` | Client PostgreSQL |
| `nominatim` | `8080` | Geocoding API |
| `kafka_cn` | `9092` | Kafka broker |
| `kafka_ui` | `8003` | Kafka management UI |
| `redis` | `6379` | Redis |

---

## `taxi_driver` — Details

### Tech Stack

| Layer | Technology |
|---|---|
| Framework | FastAPI + Uvicorn |
| Database | PostgreSQL + PostGIS (asyncpg) |
| ORM / Migrations | SQLAlchemy 2.0 + Alembic |
| Caching | Redis (hiredis) |
| Message Broker | Apache Kafka (aiokafka) |
| Geospatial | GeoAlchemy2, Shapely, GeoPy, PyProj, geojson-pydantic |
| Geocoding | Nominatim (self-hosted) |
| Validation | Pydantic v2 + pydantic-settings |
| Auth | python-jose (JWT) + passlib |
| Monitoring | Sentry SDK |
| Package Manager | uv |
| Dev Tools | Ruff, pytest, pytest-asyncio, Locust |

### Key Features

- Driver registration with multi-region phone validation (🇪🇬 Egypt · 🇺🇸 USA · 🇷🇺 Russia)
- Real-time geolocation updates via GeoJSON Point payloads
- Area/zone assignment from OpenStreetMap data via Nominatim
- Vehicle management with tier classification
- Driver notifications (read/unread tracking)
- JWT-based authentication
- Paginated API responses
- Sentry error tracking

### Environment Variables

| Variable | Description | Example |
|---|---|---|
| `APP_PORT` | Port the service binds to | `8000` |
| `APP_LISTEN` | Bind address | `0.0.0.0` |
| `APP_SECRET` | JWT secret key | `changeme` |
| `APP_DEBUG` | Enable debug mode | `true` |
| `APP_WORKERS_COUNT` | Uvicorn worker count | `2` |
| `APP_RELOAD` | Enable hot reload | `true` |
| `DB_HOST` | PostgreSQL host | `taxi_driver_db` |
| `DB_PORT` | PostgreSQL port | `5432` |
| `DB_USER` | Database user | `taxi_driver_db_user` |
| `DB_PASSWORD` | Database password | `taxi_driver_password` |
| `DB_NAME` | Database name | `taxi_driver_database` |
| `KAFKA_HOST` | Kafka broker host | `kafka_cn` |
| `KAFKA_PORT` | Kafka broker port | `9092` |
| `NOMINATIM_URL` | Nominatim API base URL | `http://nominatim:8080` |
| `SENTRY_DSN` | Sentry DSN for error tracking | `https://...` |

### Database Migrations

```bash
cd taxi_driver

# Generate a new migration
uv run alembic revision --autogenerate -m "your message"

# Apply all pending migrations
uv run alembic upgrade head

# Roll back one step
uv run alembic downgrade -1
```

### Testing

Tests use a separate database accessed on host port `5433` (the externally mapped port of `taxi_driver_db`). Make sure the database container is running before executing tests.

```bash
cd taxi_driver

# Run all tests
uv run pytest

# Verbose output
uv run pytest -v
```

Load testing with Locust:

```bash
uv run locust
```

### Linting

```bash
cd taxi_driver

# Check for issues
uv run ruff check .

# Auto-fix
uv run ruff check . --fix

# Format
uv run ruff format .
```

---

## `taxi_client` — Details

The client service is a Django application with Celery handling async and scheduled tasks (via Celery Beat). It has its own isolated PostGIS database and shares the Kafka broker and Redis instance with the driver service.

The `entrypoint.sh` script manages Django startup (migrations, static files, server launch). The Celery worker and Beat scheduler both run inside the `taxi_client_celery` container.

**Startup dependency order:**

```
kafka_cn → redis → taxi_client_db → taxi_client_celery → taxi_client_backend
```

---

## Project Structure

```
small_taxi_system/
├── taxi_driver/            # FastAPI driver-facing service
│   ├── db/                 # SQLAlchemy models
│   ├── services/           # Business logic
│   ├── schemas.py          # Pydantic request/response schemas
│   ├── settings.py         # App & test settings
│   ├── main.py             # Entry point
│   ├── Dockerfile
│   ├── pyproject.toml
│   ├── _env                # Example .env
│   └── _env.test           # Example .env for tests
├── taxi_client/            # Django passenger-facing service
│   ├── entrypoint.sh
│   └── Dockerfile
├── kafka/                  # Custom Kafka KRaft build
├── nominatim/              # Self-hosted Nominatim build
├── redis.conf              # Redis configuration
├── docker-compose.yml      # Full stack orchestration
└── .env.example            # Root env template (REDIS_PASSWORD)
```
