# Taxi Client API

A modern Django-based backend for a taxi/client platform with real-time communication, geospatial support, async task processing, and REST APIs.

## Features

- Django 6 backend architecture
- REST API with Django REST Framework
- Real-time communication using Django Channels
- Async background jobs with Celery
- Redis integration for caching and task queues
- PostgreSQL support with Psycopg 3
- Geospatial and GIS capabilities
- Kafka integration for event streaming
- JWT authentication support
- GeoIP and IP tracking utilities
- OpenAPI/Swagger documentation with DRF Spectacular
- OTP and phone number authentication support
- Leaflet map integration
- Testing support with Pytest
---

## Tech Stack

### Backend
- Python 3.12+
- Django 6
- Django REST Framework
- Django Channels
- Celery
- Redis
- PostgreSQL

### Geospatial
- GeoPandas
- Django REST Framework GIS
- Django Leaflet
- Polyline

### Messaging & Streaming
- Apache Kafka (`confluent-kafka`)

### Authentication & Security
- JWT (`pyjwt`)
- Django OTP
- Phone number validation

### Development Tools
- Pytest
- Ruff
- Locust
- Jupyter Notebook

---

## Installation


### Install Dependencies no DEV

Using `uv`:

```bash
uv export --format requirements.txt --no-dev > requirements.txt
```

### Spinning up the image 
```bash
docker compose up --build taxi_client_backend -d
```

---

## Environment Variables

Create a `.env` file in the project root based on `.env.example` file .

Example:

```bash
cp .env.example .env
```

---

## Database Setup

Run migrations:

```bash
python manage.py migrate
```

Create a superuser:

```bash
python manage.py createsuperuser
```


---

## API Documentation

DRF Spectacular provides OpenAPI schema generation.

Possible endpoints:

- `/api/schema/`
- `/api/docs/`
- `/api/redoc/`

---

## Testing

Run tests using Pytest:

```bash
pytest
```

---

## Code Quality

Lint using Ruff:

```bash
ruff check .
```

---

## Project Structure

```text
taxi-client/
├── taxi_client/
├── tests/
├── pyproject.toml
├── README.md
```

---

## Development Dependencies

Installed development tools include:

- Pytest
- Pytest-Django
- Ruff
- Locust
- Jupyter Notebook
- Model Bakery

---

## Requirements

- Python 3.12+
- PostgreSQL
- Redis
- Kafka (optional)

---

## Contributing

1. Fork the repository
2. Create a feature branch
3. Commit your changes
4. Push to your branch
5. Open a pull request


***
This is a service in microservice project, and still in active dev
it is not in the last state.
***