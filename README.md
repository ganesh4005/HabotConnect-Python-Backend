# HabotConnect – Junior Python Backend Developer Hiring Project

**Candidate:** Ganesh Bommalapally  
**Role:** Python Backend Developer

## Overview

This project implements the LSA Service Booking module requested in the HabotConnect Hiring Project Form.

### Included

- Django + Django REST Framework
- Parent, LSAProfile and BookingRequest relational models
- Committed Django migration (`bookings/migrations/0001_initial.py`)
- MySQL-ready configuration
- Booking creation API
- LSA skill and availability search API
- Overlap/double-booking validation
- Transactional concurrency protection with `select_for_update()`
- Payment success/failure webhook
- Mock third-party payment integration using `requests`
- Pytest test suite
- GitHub Actions CI using MySQL 8
- Database indexes and SQL-level query optimization
- Technical documentation

## Architecture

The project follows Django's **MVT architecture** with a small service layer:

- **Model:** database schema and persistence
- **View:** HTTP/API request handling
- **Serializer:** request/response validation and representation
- **Service:** transactional booking business logic
- **Integration:** external service communication

This keeps business logic out of HTTP views and makes the booking workflow easier to test.

## Database Design

### Parent
Stores parent/customer information.

### LSAProfile
Stores Learning Support Assistant information, skills and hourly rate.

### BookingRequest
Connects a Parent to an LSA and stores the requested time window and booking/payment state.

Relationships:

```text
Parent 1 -------- * BookingRequest * -------- 1 LSAProfile
```

### Payment representation

The detailed Hiring Project implementation section specifies three primary entities: Parent, LSA_Profile and Booking_Request. Payment processing is therefore represented by the booking's payment status and `payment_reference`, while payment events are handled through the webhook integration.

## Why JSON skills?

The assignment specifies three primary entities. To avoid introducing an additional Skill entity/table, `LSAProfile.skills` is stored as a JSON array, for example:

```json
["English", "Reading", "Mathematics"]
```

On MySQL 8+, Django's JSONField `contains` lookup uses MySQL JSON operations.

## API

### POST `/api/v1/bookings/`

Request:

```json
{
  "parent": 1,
  "lsa": 1,
  "start_time": "2026-08-12T10:00:00+05:30",
  "end_time": "2026-08-12T11:00:00+05:30"
}
```

Success: `201 Created`

The endpoint validates:

- Future start time
- End time after start time
- Active LSA
- No overlapping pending/confirmed booking

A booking conflict returns `409 Conflict`.

### GET `/api/v1/lsas/search/`

Search by skill:

```text
/api/v1/lsas/search/?skill=English
```

Search by skill and requested availability:

```text
/api/v1/lsas/search/?skill=English&start_time=2026-08-12T10:00:00+05:30&end_time=2026-08-12T11:00:00+05:30
```

Behavior:

- `skill` is required.
- If `start_time` and `end_time` are omitted, the API returns active LSAs matching the skill.
- If one datetime is supplied, the API returns `400 Bad Request`.
- Invalid datetime values return `400 Bad Request`.
- If both are supplied, the API excludes LSAs with overlapping `PENDING` or `CONFIRMED` bookings.

### POST `/api/payments/webhook/`

Example:

```json
{
  "booking_id": 1,
  "event": "payment.success",
  "payment_reference": "PAY-123"
}
```

Payment success changes the booking to `CONFIRMED`; payment failure changes the booking to `FAILED`.

The webhook also protects booking state transitions. A failed/cancelled booking cannot be confirmed, and a confirmed/cancelled booking cannot be marked failed.

## N+1 Query Optimization

The availability endpoint does not retrieve all LSAs and then query bookings individually.

Instead, the database performs the availability check using a correlated `EXISTS` query:

```python
overlapping = BookingRequest.objects.filter(
    lsa=OuterRef("pk"),
    status__in=["PENDING", "CONFIRMED"],
    start_time__lt=end,
    end_time__gt=start,
)

LSAProfile.objects.filter(
    is_active=True,
    skills__contains=[skill],
).annotate(
    is_busy=Exists(overlapping)
).filter(is_busy=False)
```

This keeps the filtering inside SQL and avoids an application-level N+1 loop.

Indexes are added to:

- `BookingRequest(lsa, start_time, end_time)`
- `BookingRequest(status)`
- `LSAProfile(is_active)`

The unique email constraints already create uniqueness indexes, so redundant explicit email indexes are not added.

## Double-Booking Protection

The overlap formula is:

```text
existing.start < requested.end
AND
existing.end > requested.start
```

The final creation operation runs inside `transaction.atomic()` and locks the selected LSA row using `select_for_update()`. This protects against two concurrent requests both passing an availability check and creating a double-booking.

## HTTP Response Summary

| Scenario | Status |
|---|---:|
| Booking created | 201 Created |
| Invalid booking payload | 400 Bad Request |
| Booking conflict/double-booking | 409 Conflict |
| Missing booking in webhook | 404 Not Found |
| Payment integration failure | 502 Bad Gateway |
| Valid payment webhook | 200 OK |

## Setup

### 1. Create virtual environment

```bash
python -m venv .venv
```

Windows:

```bash
.venv\Scripts\activate
```

Linux/macOS:

```bash
source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment

Copy `.env.example` to `.env` and update the database credentials.

For MySQL:

```sql
CREATE DATABASE habot CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

### 4. Apply the committed migration

```bash
python manage.py migrate
```

No `makemigrations` step is required for a fresh checkout because the initial migration is committed in the repository. If models are changed later, generate and commit a new migration.

### 5. Run server

```bash
python manage.py runserver
```

## Local mock payment gateway

The assignment includes a small local mock payment gateway so the payment webhook can be demonstrated without depending on an external service. Start it in a second terminal:

```bash
python mock_payment_server.py
```

It listens on `http://127.0.0.1:9000/mock-payment`. Set `PAYMENT_GATEWAY_URL` to that URL in `.env`. The Django webhook calls this service to verify the payment event before updating the booking status.

## Testing

Run:

```bash
pytest -q
```

The suite covers success, edge and failure cases including:

1. Successful booking
2. Overlapping booking returns `409`
3. Past booking rejection
4. Skill-based LSA search
5. Busy LSA exclusion during a requested time range
6. Skill search without a time range
7. Invalid search datetime rejection
8. Missing paired datetime rejection
9. Inactive LSA rejection
10. Successful payment webhook
11. Failed payment webhook
12. Missing booking webhook

## GitHub Actions

The workflow in `.github/workflows/tests.yml`:

1. Starts MySQL 8 as a service
2. Installs Python dependencies
3. Runs Django migrations
4. Runs the pytest suite
5. Executes on pushes and pull requests

Using MySQL in CI is intentional because the application uses MySQL JSON operations for skill filtering.

## Production considerations

For a production deployment, I would additionally add:

- Webhook signature verification
- Authentication/authorization
- Rate limiting
- Idempotency keys for payment webhooks
- Structured JSON logging
- Secret management
- Database connection pooling
- Monitoring/alerting
- Additional database-specific integration tests
