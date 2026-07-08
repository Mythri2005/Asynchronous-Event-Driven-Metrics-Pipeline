# Asynchronous Event-Driven Metrics Pipeline

A high-performance, scalable metrics ingestion and processing system built with Python, Flask, RabbitMQ, and MongoDB.

## Architecture Overview

```
┌─────────────────┐
│   API Client    │
└────────┬────────┘
         │
    HTTP POST
         │
    ┌────▼────────────────────────────┐
    │      Flask API Server           │
    │   - Metrics Ingestion           │
    │   - RESTful Endpoints           │
    └────┬─────────────────────────┬──┘
         │                         │
    MongoDB                   RabbitMQ
    (Storage)              (Message Queue)
         │                         │
         │                    ┌────▼──────────────┐
         │                    │ Metrics Worker    │
         │                    │ - Batch Process   │
         │                    │ - Analytics       │
         │                    │ - Alert Generation│
         │                    └────┬──────────────┘
         │                         │
         └────────────┬────────────┘
                      │
                   MongoDB
                  (Analytics)
```

## Key Features

- **Asynchronous Architecture**: Decoupled ingestion from storage and processing using RabbitMQ
- **High-Throughput Data Pipeline**: Optimized for handling large volumes of metrics
- **Advanced Analytics**: Pandas and NumPy powered analytics engine
- **Intelligent Alerting**: Automated anomaly detection and alert triggering
- **Scalable Storage**: MongoDB with optimized schema for time-series data
- **RESTful API**: Clean, well-documented endpoints
- **Docker Support**: Full containerization for easy deployment

## Prerequisites

- Python 3.11+
- Docker & Docker Compose (optional)
- RabbitMQ (if not using Docker)
- MongoDB (if not using Docker)

## Installation

### 1. Clone or navigate to the project

```bash
cd "Asynchronous Event-Driven Metrics Pipeline"
```

### 2. Create virtual environment

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment

```bash
cp .env.example .env
# Edit .env with your configuration
```

## Usage

### Option 1: Using Docker Compose (Recommended)

```bash
docker-compose up -d
```

This starts:
- RabbitMQ (port 5672, management UI on 15672)
- MongoDB (port 27017)
- Flask API (port 5000)
- Metrics Worker

### Option 2: Manual Setup

#### Start RabbitMQ
```bash
# Using Docker
docker run -d -p 5672:5672 -p 15672:15672 rabbitmq:3.12-management
```

#### Start MongoDB
```bash
# Using Docker
docker run -d -p 27017:27017 mongo:7.0
```

#### Start API Server
```bash
python -m flask run
```

#### Start Worker (in another terminal)
```bash
python -m src.worker.worker
```

## API Endpoints

### Health Check
```bash
GET /api/health
GET /api/health/ready
```

### Metrics
```bash
# Queue metric for asynchronous storage and processing
POST /api/metrics
{
  "server_id": "server-1",
  "metric_type": "cpu_usage",
  "value": 75.5,
  "unit": "percent"
}

# Successful ingestion returns 202 Accepted with a generated metric id.
# The worker writes the metric to MongoDB after consuming it from RabbitMQ.

# List metrics
GET /api/metrics?limit=100&offset=0

# Get metric by ID
GET /api/metrics/{metric_id}

# Get metrics by type
GET /api/metrics/type/{metric_type}?limit=100
```

### Alerts
```bash
# List recent alerts
GET /api/alerts?limit=50

# Get unresolved alerts
GET /api/alerts/unresolved?server_id=server-1

# Resolve alert
POST /api/alerts/{alert_id}/resolve

# Alert statistics
GET /api/alerts/statistics?days=7
```

## Testing

Run tests with pytest:

```bash
pytest tests/ -v
pytest tests/ --cov=src  # With coverage
```

## Configuration

Key environment variables in `.env`:

```env
# API
FLASK_ENV=development
API_HOST=0.0.0.0
API_PORT=5000

# RabbitMQ
RABBITMQ_HOST=localhost
RABBITMQ_PORT=5672
RABBITMQ_USER=guest
RABBITMQ_PASSWORD=guest

# MongoDB
MONGODB_HOST=localhost
MONGODB_PORT=27017
MONGODB_DATABASE=metrics_db

# Worker
WORKER_BATCH_SIZE=100
WORKER_PROCESSING_INTERVAL=10
ALERT_THRESHOLD=90
```

## Project Structure

```
src/
├── api/              # Flask application
│   ├── app.py        # Application factory
│   └── routes.py     # API endpoints
├── worker/           # Metrics processing worker
│   └── worker.py     # Worker service
├── models/           # MongoDB models
│   └── metric.py     # Metric and Alert models
├── config/           # Configuration management
│   └── settings.py   # Environment-based settings
└── utils/            # Utility modules
    ├── rabbitmq.py   # RabbitMQ client
    ├── analytics.py  # Analytics engine
    └── logger.py     # Logging setup

tests/                # Test suite
├── conftest.py       # Pytest fixtures
├── test_api.py       # API tests
├── test_analytics.py # Analytics tests
└── test_worker.py    # Worker batch processing tests
```

## Performance Optimizations

- **Dynamic MongoDB Schema**: Handles unstructured time-series data efficiently
- **Batch Processing**: Worker processes and stores metrics in configurable batches (default: 100)
- **Indexes**: Optimized database indexes for common queries
- **Connection Pooling**: RabbitMQ and MongoDB connection pooling
- **Write Throughput Benchmarking**: `scripts/benchmark_storage.py` compares individual writes with worker-style batch writes so throughput gains, including the 35% target, can be measured against the local MongoDB deployment

Run the benchmark with MongoDB available:

```bash
python scripts/benchmark_storage.py --count 10000 --batch-size 100
```

Sample local benchmark result on 2026-07-08 with 10,000 metrics and batch size 100:

```text
Individual writes: 40.474s
Batch writes:      0.817s
Improvement:       97.98%
```

## Example: Sending Metrics

```bash
curl -X POST http://localhost:5000/api/metrics \
  -H "Content-Type: application/json" \
  -d '{
    "server_id": "server-1",
    "metric_type": "cpu_usage",
    "value": 85.5,
    "unit": "percent"
  }'
```

## Monitoring

- RabbitMQ Management UI: http://localhost:15672 (guest/guest)
- MongoDB admin tools: Use MongoDB Compass for GUI

## Development

### Adding New Metrics

1. Define metric schema in the API request
2. Worker automatically processes and stores
3. Alerts trigger based on configured thresholds

### Customizing Analytics

Edit `src/utils/analytics.py` to add custom aggregations:

```python
@staticmethod
def custom_metric(metrics):
    # Your custom analytics logic
    pass
```

## Troubleshooting

### Workers not processing metrics
1. Check RabbitMQ connection: `docker ps` (verify rabbitmq is running)
2. Check logs: `docker-compose logs worker`
3. Verify queue declarations in worker startup

### MongoDB connection errors
1. Verify MongoDB is running and accessible
2. Check credentials in `.env`
3. Ensure database exists: `mongo --eval "db.createCollection('metrics')"`

### High CPU/Memory usage
1. Adjust `WORKER_BATCH_SIZE` in `.env`
2. Reduce `WORKER_PROCESSING_INTERVAL`
3. Scale worker instances with Docker replicas

## License

MIT License

## Support

For issues and questions, please refer to the documentation or create an issue.
