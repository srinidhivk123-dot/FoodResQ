
# FoodResQ

**AI-Powered Food Waste Rescue and Redistribution System**

FoodResQ is a platform designed to reduce food waste by connecting food donors with NGOs that can redistribute surplus food to people in need.

The system aims to support efficient food donation management, NGO matching, volunteer coordination, and transparent donation tracking.

## Problem Statement

Restaurants, food businesses, and other donors often have surplus food that goes unused, while NGOs need reliable ways to identify and collect available food donations.

FoodResQ aims to bridge this gap through a centralized digital platform.

## Features and Roadmap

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
| Data analysis and machine learning | Python statistics, linear regression |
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
│   ├── matching/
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

### 6. Apply database migrations

```bash
alembic upgrade head
```

### 7. Run the application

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

Tests use isolated in-memory and temporary file-based SQLite databases.

## Donation Lifecycle

The donation lifecycle follows these states.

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

Each transition is validated and recorded in the donation audit trail.

## Phase 3 NGO matching

1. A verified NGO creates a pickup profile with `POST /ngo/profile` and records each food need with `POST /ngo/requirements`.
2. A donor creates an available donation with pickup latitude and longitude.
3. An admin previews `GET /admin/donations/{id}/recommendations`. The response includes ranked requirements, score explanations and rejection reasons. Previewing reserves nothing.
4. The admin selects a requirement with `POST /admin/donations/{id}/matches` and a body such as `{"requirement_id": 7}`. Confirmation checks eligibility again and reserves the full donation quantity.
5. The NGO checks `GET /ngo/matches` and responds with `POST /ngo/matches/{match_id}/accept` or `POST /ngo/matches/{match_id}/decline`. An admin can release a pending match with `POST /admin/matches/{match_id}/release`.

Declining or releasing a pending match makes an unexpired donation available again. Acceptance keeps capacity reserved through delivery. Delivery reduces the outstanding need or deactivates a fulfilled requirement. Cancellation and expiry free capacity. Admins can run `POST /donations/expire-due` to close overdue donations and inspect match history with `GET /admin/donations/{id}/matches`.

Eligibility requires compatible food and units, remaining need, sufficient capacity and enough time to collect within the NGO's pickup radius. Travel time uses straight-line distance, configured speed, pickup preparation time and a safety buffer. See `.env.example` for the travel settings and scoring weights.

## Phase 4 volunteer coordination

1. A volunteer creates or replaces their profile with `PUT /volunteer/profile` using a body such as `{"transport":"bicycle","available":true}`. Use `GET /volunteer/profile` to read it.
2. An admin lists available volunteers with `GET /admin/volunteers`. For an accepted donation, send `{"volunteer_id":7}` to `POST /admin/donations/{donation_id}/assign`.
3. The volunteer checks `GET /volunteer/assignments` for the pickup address and NGO coordinates. Only one assignment can be active per volunteer. Switching availability off stops future assignments and leaves the current one in place.
4. The assigned volunteer calls `POST /volunteer/assignments/{donation_id}/pickup` followed by `POST /volunteer/assignments/{donation_id}/deliver`. Delivery closes the match and updates the NGO requirement.

Cancellation, expiry and delivery free the volunteer and hide the location details from assignment history. Admins can still finish legacy donations that were already assigned or picked up before the Phase 4 migration.

## Phase 5 admin analytics

After applying migrations, run `python -m scripts.create_admin` from the project
root to create an admin account if needed. The command prompts for a name, email
and password. It leaves existing accounts unchanged.

Start the application, open [the admin dashboard](http://127.0.0.1:8000/admin/dashboard)
and sign in with an existing admin account. The page keeps the access token in
memory. Refresh the report with the Refresh button or use Save JSON to download
the current report. Reloading the page requires signing in again.

The dashboard uses `GET /admin/analytics?period=30d` with an admin bearer token.
The available periods are `7d`, `30d`, `90d` and `all` (default). Each rolling
window selects donations by creation time in UTC and shows their current outcomes.
A donation created before the window and delivered today is excluded.

- Delivery rate divides delivered donations by all donations in the selection.
- Food rescued sums delivered quantities separately for each trimmed, lowercased unit.
- NGO totals count match attempts, including releases and declines. A rematched
  donation can contribute multiple attempts but only one completed delivery.
- Volunteer totals count assignment records, including cancellations and expirations.
  Legacy deliveries without an assignment count only in the donation totals.

## Phase 6 surplus forecasting

Donors and admins can call `POST /predictions/surplus` with a bearer token.
The following example returns an estimate of 18 surplus meals.

```json
{
  "service_date": "2026-12-25",
  "venue": "canteen",
  "expected_guests": 100,
  "prepared_meals": 110
}
```

Use a local service date and a venue of `canteen`, `restaurant` or `event`.
The simulator covers 30–500 expected guests and prepared quantities between
100% and 125% of expected guests. These bounds describe the experiment.
The estimate is a whole number between zero and the prepared quantity.
No donation, match or delivery is created. Admins can retrieve the fitted
parameters and evaluation with `GET /predictions/evaluation`.

**Synthetic data only.** The generator simulates one service per venue per day
in 2025 with seed 2026. It never reads the application database. Attendance
patterns are built into the simulator, so the scores below cannot establish
accuracy for actual donors. Surplus here means prepared meals left over,
regardless of whether they are suitable for donation.

The training code uses the first 275 days (825 services) to fit linear regressions
of meals consumed against expected guests for each venue and weekday/weekend
combination. It subtracts predicted consumption from meals prepared. The final
90 days (270 services) are reserved for evaluation. Lower errors are better.

| Method | Mean absolute error (meals) | Root mean squared error (meals) |
|---|---:|---:|
| Prepared minus expected guests | 35.470 | 44.777 |
| Training surplus fraction times prepared meals | 19.996 | 26.802 |
| Linear regression by venue and day type | 12.767 | 17.687 |

The API loads the bundled JSON model. To regenerate both the CSV and the model
from the project root, run the following command and restart the API.

```bash
python -m ai.prediction.train --csv ai/prediction/synthetic_meals.csv
```

## Phase 7 coordination assistant

Sign in as an admin at `/admin/dashboard`, enter a donation ID and choose
**Review donation**. The equivalent API call is
`POST /admin/donations/{donation_id}/briefing` with an admin bearer token
and a JSON body of `{}`. Local briefings work with the base requirements.

- Available donations show the matching engine's ranked requirements.
- Matched donations await an NGO decision.
- Accepted donations show active, available volunteers with no current assignment.
  The list is ordered by ID. An admin checks transport suitability.
- Assigned and picked-up donations show the next confirmation step.
- Closed donations and overdue donations awaiting pickup return HTTP 409.

Briefings are read-only snapshots. Recheck availability before acting.
Admins still confirm matches and assignments through the Phase 3 and 4
endpoints. The NGO accepts or declines, and the assigned volunteer confirms
pickup and delivery. The assistant has no tools to perform these actions.

### Optional Amazon Bedrock summaries

1. Run `python -m pip install -r requirements-agents.txt` in the virtual environment.
2. Configure AWS credentials outside the repository using a local AWS profile
   or an execution role. Allow `bedrock:InvokeModel` for the selected model.
3. Set `BEDROCK_REGION` and `BEDROCK_MODEL_ID` in the app environment for a
   model supporting non-streaming Converse. Restart the app.
4. Select **Request Bedrock summary** before reviewing, or send
   `{"use_bedrock":true}`. AWS usage charges may apply.

Each opt-in request creates a fresh Strands agent. The prompt contains the
status, fixed review step, time remaining, candidate counts, top score and
estimated pickup time. It excludes names, IDs, locations, transport descriptions
and donor text. Treat the returned text as advisory. If configuration, SDK or
inference is unavailable, the API keeps local results and reports
`summary_status` as `unavailable`. Default requests report `local`.

The optional SDK test stubs the AWS client and requires no live model call.
See the [Strands Bedrock provider](https://strandsagents.com/docs/api/python/strands.models.bedrock/)
and [AWS Converse guide](https://docs.aws.amazon.com/bedrock/latest/userguide/conversation-inference.html).

## Development Status

The application includes **Phase 7 coordination assistance**.

Completed:
- Initial FastAPI application setup.
- Environment-based configuration.
- SQLAlchemy database connection.
- Health and root API endpoints.
- Alembic initialization.
- Pytest configuration and initial automated tests.
- Git ignore configuration.
- Authentication and role-based access control.
- Donation management, lifecycle and audit history.
- NGO profiles, requirements, recommendations, reservations and match responses.
- Volunteer availability, manual assignment, pickup and delivery confirmation.
- Admin dashboard, period filters, delivery metrics and JSON reports.
- Synthetic meal data, surplus prediction API and baseline comparisons.
- Read-only donation briefings and optional Strands summaries via Amazon Bedrock.

Planned:
- Donor, NGO and volunteer interfaces.
- Real-world model validation and live Bedrock evaluation.
- Deployment and documentation.

## Important Notes

- AI-generated actions involving donation acceptance or delivery confirmation will require human approval.
- Machine learning experiments will use clearly labelled synthetic data unless real datasets are available.
- Model performance will be compared against simple baseline approaches.

## License

This project is developed for academic and educational purposes.
