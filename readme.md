# Django Wallet-Based Per-Minute Session Billing

## Overview

A Django REST Framework backend for prepaid 1:1 consultation sessions.

Users can:
- Maintain a prepaid wallet.
- Recharge their wallet through a mock payment callback.
- Create consultation sessions with providers.
- Start and end accepted sessions.
- Pay for sessions through per-minute wallet deductions.

The system automatically completes a session when the wallet cannot cover the next billable minute.

## Technology Stack

- Python
- Django
- Django REST Framework
- PostgreSQL (SQLite can be used for local development)
- Django ORM

## Project Setup

### 1. Clone the repository

```bash
git clone <your-repository-url>
cd django-wallet-billing
```

### 2. Create and activate a virtual environment

macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure the database

Create a PostgreSQL database:

```bash
createdb wallet_billing
```

Set the database environment variables:

```bash
export DB_NAME=wallet_billing
export DB_USER=postgres
export DB_PASSWORD=
export DB_HOST=localhost
export DB_PORT=5432
```

Use the database settings configured in `config/settings.py`. SQLite can also be configured for local development.

### 5. Run migrations

```bash
python manage.py makemigrations
python manage.py migrate
```

### 6. Create an administrator

```bash
python manage.py createsuperuser
```

### 7. Start the development server

```bash
python manage.py runserver
```

API base URL:

`http://127.0.0.1:8000/api/`

## Main API Endpoints
## 5. Test the API

You can test the user registration API using **Postman**, **Thunder Client**, or **cURL**.

### Register a Normal User

**Method:** `POST`

**Endpoint:**
```http
http://127.0.0.1:8000/api/accounts/register/
```

**Request Body (JSON):**
```json
{
    "username": "testuser",
    "password": "test12345",
    "role": "USER"
}
```

**Expected Response:**
```json
{
    "id": 1,
    "username": "testuser",
    "role": "USER"
}
```

### Register a Provider

**Method:** `POST`

**Endpoint:**
```http
http://127.0.0.1:8000/api/accounts/register/
```

**Request Body (JSON):**
```json
{
    "username": "testprovider",
    "password": "test12345",
    "role": "PROVIDER"
}
```

**Expected Response:**
```json
{
    "id": 2,
    "username": "testprovider",
    "role": "PROVIDER"
}
```

### Important Notes

- `USER` represents a normal user.
- `PROVIDER` represents a service provider.
- Each username must be unique.
- Passwords are securely hashed before being stored in the database.
- The API returns the user's ID, username, and role. It does not expose the password.

### Wallet

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/wallet/` | View wallet balance |
| POST | `/api/wallet/recharge/` | Initiate a mock recharge |
| POST | `/api/wallet/recharge/callback/` | Complete a mock recharge |

Example recharge request:

```json
{
  "amount": "500.00"
}
```

Example mock callback:

```json
{
  "reference": "YOUR_RECHARGE_REFERENCE",
  "status": "success"
}
```

### Consultation Sessions

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/sessions/` | Create a session |
| POST | `/api/sessions/<id>/assign/` | Assign a provider |
| POST | `/api/sessions/<id>/accept/` | Provider accepts |
| POST | `/api/sessions/<id>/start/` | User starts |
| POST | `/api/sessions/<id>/bill/` | Trigger billing |
| POST | `/api/sessions/<id>/end/` | End the session |

Example assignment request:

```json
{
  "provider_id": 2,
  "per_minute_cost": "50.00"
}
```

Authentication is required for protected endpoints. The project distinguishes USER and PROVIDER roles. The mock callback is intentionally simplified for this assignment.

## Session State Machine

```mermaid
stateDiagram-v2
    [*] --> unassigned
    unassigned --> assigned: Assign provider
    assigned --> accepted_by_provider: Provider accepts
    accepted_by_provider --> in_progress: User starts
    in_progress --> completed: User ends
    in_progress --> completed: Provider ends
    in_progress --> completed: Insufficient balance
```

Invalid state transitions are rejected with HTTP 400.

## Billing Logic

- The per-minute price is stored on the session.
- Only completed whole minutes are billed.
- Each billed minute is recorded separately.
- A unique database constraint prevents duplicate billing records for the same session minute.
- Wallet deductions and billing records are handled inside a database transaction.
- If the wallet cannot cover the next minute, the session is completed by the system.
- Wallet balance is never allowed to become negative.

Example:

| Detail | Value |
|---|---:|
| Per-minute cost | ₹50 |
| Wallet balance | ₹300 |
| Billable duration | 2 minutes |
| Total deduction | ₹100 |
| Remaining balance | ₹200 |

## Important Implementation Decisions

1. **Database transactions:** Wallet updates and billing records are committed together to prevent inconsistent financial data.
2. **Idempotent recharge:** A recharge is credited only while its transaction is pending. Repeated successful callbacks do not credit it again.
3. **Idempotent billing:** Each session minute has a unique billing record.
4. **Session concurrency:** A database constraint prevents a user from having multiple active sessions.
5. **Minimum starting balance:** A user must have at least five times the session's per-minute cost before starting.
6. **Billing precision:** This implementation bills completed whole minutes. Partial minutes are not rounded up.
7. **Mock payment:** The callback simulates a payment provider. A real gateway would require webhook signature verification.

## Running Automated Tests

Run:

```bash
python manage.py test wallet sessions
```

The test suite covers:

- Insufficient balance at session start.
- Successful recharge and two-minute session billing.
- Automatic session completion when funds are insufficient.
- Invalid state transitions.
- Duplicate recharge callbacks.
- Duplicate billing requests.

## AI Tool Disclosure

AI tools were used as development assistance for planning, implementation guidance, documentation, and test-case preparation. The implementation and its behavior should be reviewed and understood by the developer before submission.

## Scope

This project implements the backend requirements for the assignment.

Real payment gateway integration, frontend UI, real-time chat, WebRTC, production background workers, and multi-currency support are outside the assignment scope.
