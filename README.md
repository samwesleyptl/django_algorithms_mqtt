# HVAC Energy Efficiency Calculator

A Django-based platform for real-time HVAC data ingestion via MQTT, historical data retrieval from AWS MongoDB, AC algorithm version management, performance evaluation, and energy-efficient automation.

## Architecture

```
┌─────────────┐    ┌──────────────┐    ┌────────────────────┐
│ HVAC Devices │───▶│ MQTT Broker  │───▶│  MQTT Listener     │
│ (Sensors)    │    │ (Mosquitto)  │    │  (Django Command)  │
└─────────────┘    └──────────────┘    └────────┬───────────┘
                                                │
┌─────────────┐    ┌──────────────┐    ┌────────▼───────────┐
│ AWS MongoDB  │───▶│ MongoDB Sync │───▶│   PostgreSQL DB    │
│ (Historical) │    │ (Celery)     │    │   (Django Models)  │
└─────────────┘    └──────────────┘    └────────┬───────────┘
                                                │
                                       ┌────────▼───────────┐
                                       │  Django Web + API   │
                                       │  - Dashboard        │
                                       │  - REST API         │
                                       │  - Calculator       │
                                       └────────────────────┘
```

## Features

- **MQTT Data Ingestion** — Real-time sensor data from HVAC devices via paho-mqtt
- **MongoDB Integration** — Pull historical data from AWS MongoDB/DocumentDB
- **Algorithm Management** — CRUD operations for AC control algorithm versions
- **Performance Evaluation** — Compute COP, EER, SEER metrics and efficiency grades
- **Energy Calculator** — Estimate savings from efficiency improvements
- **Web Dashboard** — Modern dark-theme UI with live statistics
- **REST API** — Full programmatic access to all platform features
- **Docker Compose** — Complete local development stack

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Backend | Django 4.2, Django REST Framework |
| Database | PostgreSQL 16 |
| Document Store | MongoDB 7 |
| Message Broker | Mosquitto MQTT, Redis |
| Task Queue | Celery + Celery Beat |
| Monitoring | Flower, django-prometheus |
| Deployment | Docker, docker-compose, Gunicorn |

## Quick Start

### 1. Clone and configure

```bash
cp .env.example .env
# Edit .env with your settings
```

### 2. Start with Docker Compose

```bash
docker-compose up --build -d
```

This starts: PostgreSQL, Redis, MongoDB, Mosquitto MQTT, Django web, MQTT listener, Celery worker, Celery beat, and Flower.

### 3. Create admin user & load sample data

```bash
docker-compose exec web python manage.py createsuperuser
docker-compose exec web python scripts/generate_sample_data.py
```

### 4. Access the platform

| Service | URL |
|---------|-----|
| Dashboard | http://localhost:8000 |
| Admin | http://localhost:8000/admin/ |
| API | http://localhost:8000/api/v1/ |
| Flower | http://localhost:5555 |
| Metrics | http://localhost:8000/metrics |

## API Reference

### Algorithms

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/algorithms/` | List all algorithms |
| POST | `/api/v1/algorithms/` | Create algorithm |
| GET | `/api/v1/algorithms/<id>/` | Algorithm detail |
| PUT | `/api/v1/algorithms/<id>/` | Update algorithm |
| DELETE | `/api/v1/algorithms/<id>/` | Delete algorithm |
| POST | `/api/v1/algorithms/<id>/activate/` | Activate algorithm |

### Devices

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/devices/` | List all devices |
| POST | `/api/v1/devices/` | Register device |
| GET | `/api/v1/devices/<id>/` | Device detail |
| GET | `/api/v1/devices/<id>/readings/` | Recent readings |

### Evaluations

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/evaluate/` | Run evaluation |
| POST | `/api/v1/evaluate/compare/` | Compare algorithms |
| GET | `/api/v1/evaluations/` | List evaluations |
| GET | `/api/v1/evaluations/<id>/` | Evaluation detail |

### Calculator & Dashboard

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/calculator/` | Calculate savings |
| GET | `/api/v1/dashboard/stats/` | Dashboard stats |

## Management Commands

```bash
# Start MQTT listener for real-time data ingestion
python manage.py start_mqtt_listener

# Sync historical data from AWS MongoDB
python manage.py sync_mongodb --days 30

# Sync specific device
python manage.py sync_mongodb --device hvac-001 --days 7
```

## Project Structure

```
django_algorithms_latest/
├── config/                    # Django project settings
│   ├── settings.py            # Main configuration
│   ├── urls.py                # Root URL routing
│   ├── celery.py              # Celery app config
│   └── wsgi.py / asgi.py
├── hvac_app/                  # Main application
│   ├── models.py              # Database models
│   ├── serializers.py         # DRF serializers
│   ├── api_views.py           # REST API views
│   ├── api_urls.py            # API URL routing
│   ├── views.py               # Template views
│   ├── web_urls.py            # Web URL routing
│   ├── tasks.py               # Celery tasks
│   ├── admin.py               # Admin configuration
│   ├── services/
│   │   ├── mqtt_client.py     # MQTT ingestion service
│   │   ├── mongodb_client.py  # MongoDB retrieval service
│   │   └── energy_calculator.py # Efficiency calculations
│   └── management/commands/
│       ├── start_mqtt_listener.py
│       └── sync_mongodb.py
├── templates/                 # Django templates
├── static/                    # CSS and JavaScript
├── tests/                     # Test suite
├── scripts/                   # Utility scripts
├── mosquitto/                 # MQTT broker config
├── docker-compose.yml
├── Dockerfile
└── requirements.txt
```

## License

MIT
"# django_algorithms_mqtt" 
