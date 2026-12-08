
# FoodResQ

**AI-Powered Food Waste Rescue and Redistribution System**

FoodResQ is a platform designed to reduce food waste by connecting food donors with NGOs that can redistribute surplus food to people in need.

The system aims to support efficient food donation management, NGO matching, volunteer coordination, and transparent donation tracking.

## Problem Statement

Restaurants, food businesses, and other donors often have surplus food that goes unused, while NGOs need reliable ways to identify and collect available food donations.

FoodResQ aims to bridge this gap through a centralized digital platform.

## Planned Features

- Role-based access for donors, NGOs, volunteers, and administrators.
- Food donation creation and management.
- Donation lifecycle tracking.
- NGO matching using configurable weighted criteria.
- Volunteer assignment and delivery coordination.
- Admin dashboard and analytics.
- AI-powered surplus prediction and matching assistance.
- Human approval for critical AI-proposed actions.

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, FastAPI |
| Database | SQLite (MySQL-ready) |
| ORM | SQLAlchemy 2.x |
| Database migrations | Alembic |
| Authentication | JWT, bcrypt |
| Validation | Pydantic |
| Testing | Pytest |
| Data analysis | Pandas, NumPy |
| Machine Learning | Scikit-learn |
| AI Agents | Strands Agents SDK, Amazon Bedrock |
| Frontend | HTML, CSS, JavaScript |

## Project Structure

```text
FoodResQ/
├── ai/
│   ├── agents/
│   └── tools/
├── alembic/
│   └── versions/
├── app/
│   ├── core/
│   ├── database/
│   ├── dependencies/
│   ├── models/
│   ├── routers/
│   ├── schemas/
│   └── services/
├── tests/
├── .env.example
├── .gitignore
├── alembic.ini
├── requirements.txt
└── README.md
```

## Setup Instructions

### 1. Clone the repository

```bash
git clone https://github.com/srinidhivk123-dot/FoodResQ.git
cd FoodResQ
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

### 3. Activate the environment

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Configure environment variables

Create a `.env` file in the project root using `.env.example` as the template.

### 6. Run the application

```bash
uvicorn app.main:app --reload
```

Backend:

http://127.0.0.1:8000

API documentation:

http://127.0.0.1:8000/docs

## Running Tests

Run the automated test suite:

```bash
pytest -v
```

Tests use an isolated in-memory SQLite database to avoid modifying the development database.

## Donation Lifecycle

The planned donation lifecycle is:

```text
Available
    ↓
Matched
    ↓
Accepted
    ↓
Assigned
    ↓
Picked Up
    ↓
Delivered
```

Additional states include Expired and Cancelled.

All lifecycle transitions will be validated and recorded in an audit trail.

## Development Status

The project is currently in **Phase 0: Foundation and Setup**.

Completed:
- Initial FastAPI application setup.
- Environment-based configuration.
- SQLAlchemy database connection.
- Health and root API endpoints.
- Alembic initialization.
- Pytest configuration and initial automated tests.
- Git ignore configuration.

Planned:
- Authentication and role-based access control.
- Donation management and lifecycle.
- NGO matching engine.
- Volunteer coordination.
- Analytics and frontend.
- Machine learning and AI agents.
- Deployment and documentation.

## Important Notes

- AI-generated actions involving donation acceptance or delivery confirmation will require human approval.
- Machine learning experiments will use clearly labelled synthetic data unless real datasets are available.
- Model performance will be compared against simple baseline approaches.

## License

This project is developed for academic and educational purposes.
