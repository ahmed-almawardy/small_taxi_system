# 🚕 Taxi Driver

A backend service for managing taxi drivers, built with **FastAPI** and an async Python stack. It handles driver registration, geolocation tracking, area assignment, vehicle management, notifications, and real-time event streaming via Kafka.

---

## Table of Contents

- [Features](#features)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
  - [Prerequisites](#prerequisites)
  - [Environment Variables](#environment-variables)
  - [Running with Docker](#running-with-docker)
  - [Running Locally](#running-locally)
- [Database Migrations](#database-migrations)
- [Testing](#testing)
- [Linting](#linting)
- [Key Schemas](#key-schemas)

---

## Features

- Driver registration and management (create, read, update)
- Phone number validation for multiple regions (Egypt, USA, Russia)
- Geolocation tracking using PostGIS and GeoAlchemy2
- Area assignment via OpenStreetMap data (Nominatim integration)
- Vehicle management with tier support
- Driver notifications
- Real-time event streaming with Kafka
- JWT-based authentication
- Paginated API responses
- Sentry error monitoring

---

## Tech Stack

| Layer | Technology |
|---|---|
| Framework | FastAPI + Uvicorn |
| Database | PostgreSQL (asyncpg) + PostGIS |
| ORM / Migrations | SQLAlchemy 2.0 + Alembic |
| Caching | Redis (hiredis) |
| Message Broker | Apache Kafka (aiokafka) |
| Geospatial | GeoAlchemy2, Shapely, GeoPy, PyProj |
| Geocoding | Nominatim |
| Validation | Pydantic v2 + pydantic-settings |
| Auth | python-jose (JWT) + passlib |
| Monitoring | Sentry SDK |
| Dev Tools | Ruff, pytest, pytest-asyncio, Locust |
| Package Manager | uv |

---

## Project Structure

```
taxi-driver/
├── db/
│   └── models.py          # SQLAlchemy ORM models (Tiers enum, etc.)
├── services/              # Business logic layer
├── schemas.py             # Pydantic request/response schemas
├── settings.py            # App & test settings (pydantic-settings)
├── main.py                # Application entrypoint
├── Dockerfile
├── pyproject.toml
├── .env                   # Production environment variables
└── .env.test              # Test environment variables
```

---

## Getting Started

### Prerequisites

- Python 3.12+
- [uv](https://github.com/astral-sh/uv) package manager
- Docker & Docker Compose (for containerised setup)
- PostgreSQL with PostGIS extension
- Apache Kafka
- Redis

### Environment Variables

Copy the example env file and fill in your values:

```bash
cp _env .env
```

| Variable | Description | Example |
|---|---|---|
| `APP_PORT` | Port the app listens on | `8000` |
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
| `NOMINATIM_URL` | Nominatim geocoding API URL | `http://nominatim:8080` |
| `SENTRY_DSN` | Sentry DSN for error tracking | `https://...` |

### Running with Docker

```bash
docker build -t taxi-driver .
docker run --env-file .env -p 8000:8000 taxi-driver
```

For a full stack (app + Postgres + Kafka + Redis + Nominatim), use Docker Compose if a `docker-compose.yml` is available in your setup.

### Running Locally

```bash
# Install dependencies
uv sync

# Start the app
uv run python main.py
```

---

## Database Migrations

Migrations are managed by Alembic:

```bash
# Generate a new migration
uv run alembic revision --autogenerate -m "message"

# Apply migrations
uv run alembic upgrade head

# Rollback one step
uv run alembic downgrade -1
```

---

## Testing

Tests use pytest with asyncio support. Copy the test env file before running:

```bash
cp _env.test .env.test
```

> **Note:** The test environment points to port `5433` (external Docker port) and uses a separate `postgres` database.

```bash
# Run all tests
uv run pytest

# Run with verbose output
uv run pytest -v
```

Load testing is available via Locust:

```bash
uv run locust
```

---

## Linting

This project uses [Ruff](https://github.com/astral-sh/ruff) for linting and formatting:

```bash
# Check for issues
uv run ruff check .

# Auto-fix issues
uv run ruff check . --fix

# Format code
uv run ruff format .
```

---

## Key Schemas

### Driver

| Schema | Purpose |
|---|---|
| `DriverCreateModel` | Create a new driver (phone + name) |
| `DriverModelRead` | Read driver with notifications and area |
| `AreaDriverModelRead` | Driver with assigned location details |

### Vehicle

| Schema | Purpose |
|---|---|
| `CreateVehicleSchema` | Register a vehicle (model, number, color, tier, driver) |
| `ReadVehicleSchema` | Read vehicle details including ID |

### Geospatial

| Purpose | Schema |
|---|---|
| GeoJSON Point — update driver location | `GeoLocationRequestModel` |
| GeoJSON Polygon — define a working area | `GeoAreaRequestModel` |
| Simple lat/lng update with driver ID | `LocationUpdateInSchema` |

### Notifications

| Schema | Purpose |
|---|---|
| `DriverNotificationModel` | Lightweight notification (no nested driver) |
| `NotificationModel` | Full notification with nested driver info |

---

### Phone Number Regions

Supported driver phone regions (configurable via `allowed_phone_regions`):

- 🇪🇬 Egypt (`EG`)
- 🇺🇸 United States (`US`)
- 🇷🇺 Russia (`RU`)


> **Note**: The project is not at its final state, but still in dev, and new fatures
> will be added in the near feature.