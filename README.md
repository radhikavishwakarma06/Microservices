# Day 8 – Microservices-Based Job Processing System

## Project Overview

A backend microservices application built using FastAPI. The system separates API Gateway and job processing responsibilities into independent services.

The API Gateway handles user authentication and client requests, while the Processing Service manages job creation and background execution using ARQ workers.

The application uses PostgreSQL for persistent storage and Redis for background job queuing.

## Architecture

The application follows a microservices architecture.

```text
                Client
                  |
                  v
          API Gateway (8000)
                  |
          Authentication
          JWT Authorization
                  |
                  v
        Processing Service (8001)
                  |
             PostgreSQL
                  |
             Redis Queue
                  |
                  v
              ARQ Worker
                  |
          Background Job Execution
```

### Services

**1. Gateway Service**

* Handles client requests.
* User registration and login.
* JWT-based authentication and authorization.
* Communicates with the Processing Service using HTTPX.
* Implements request IDs, timeouts, retries, and structured error responses.

**2. Processing Service**

* Handles internal job creation and retrieval.
* Validates internal service credentials.
* Stores job information in PostgreSQL.
* Enqueues background jobs using ARQ and Redis.
* Provides health and readiness endpoints.

**3. ARQ Worker**

* Processes background jobs asynchronously.
* Updates job status.
* Handles retries and failures.

**4. PostgreSQL**

* Stores Gateway user and authentication data.
* Stores Processing Service job records.

**5. Redis**

* Acts as the background job queue for ARQ.

## Technology Stack

| Category              | Technologies           |
| --------------------- | ---------------------- |
| Backend               | Python, FastAPI        |
| Database              | PostgreSQL             |
| ORM                   | SQLAlchemy             |
| Migrations            | Alembic                |
| Authentication        | JWT, HTTPBearer        |
| Password Hashing      | Argon2                 |
| HTTP Client           | HTTPX                  |
| Background Processing | ARQ                    |
| Message Queue         | Redis                  |
| Containerization      | Docker, Docker Compose |
| Testing               | Pytest, HTTPX          |
| API Testing           | Postman                |
| API Documentation     | Swagger UI             |

## Project Structure

```text
Day8_Microservices/
│
├── gateway_service/
│   ├── app/
│   │   ├── routers/
│   │   ├── schemas/
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── dependencies.py
│   │   ├── logger.py
│   │   ├── main.py
│   │   ├── models.py
│   │   └── security.py
│   ├── migrations/
│   ├── tests/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── .env.example
│
├── processing_service/
│   ├── app/
│   │   ├── routers/
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── dependencies.py
│   │   ├── logger.py
│   │   ├── main.py
│   │   ├── models.py
│   │   ├── redis.py
│   │   ├── schemas.py
│   │   └── worker.py
│   ├── migrations/
│   ├── tests/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── .env.example
│
├── postgres/
│   └── init/
│
├── docker-compose.yml
├── .env.example
└── .gitignore
```

## Setup Instructions

### Prerequisites

* Python 3.12+
* Docker Desktop
* Docker Compose
* Git

### 1. Clone the Repository

```bash
git clone <your-github-repository-url>
cd Day8_Microservices
```

### 2. Configure Environment Variables

Create local environment files from the examples:

**Windows CMD:**

```cmd
copy .env.example .env
copy gateway_service\.env.example gateway_service\.env
copy processing_service\.env.example processing_service\.env
```

Update the environment variables with appropriate local development values.

Do not commit actual `.env` files or credentials.

### 3. Run with Docker Compose

Build and start all services:

```bash
docker compose up --build -d
```

Check running containers:

```bash
docker compose ps
```

View logs:

```bash
docker compose logs -f
```

Stop services:

```bash
docker compose down
```

### 4. Access the Application

| Service            | Address                            |
| ------------------ | ---------------------------------- |
| Gateway API        | http://localhost:8000              |
| Gateway Swagger UI | http://localhost:8000/docs         |
| Processing Service | Internal Docker network, port 8001 |
| PostgreSQL         | Docker container                   |
| Redis              | localhost:6379                     |

## Testing

Run Gateway Service tests:

```bash
python -m pytest gateway_service/tests -v
```

Run Processing Service tests:

```bash
python -m pytest processing_service/tests -v
```

Use the appropriate service virtual environment and test configuration when running tests locally.
