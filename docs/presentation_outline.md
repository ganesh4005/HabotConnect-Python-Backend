# HabotConnect Hiring Project – Presentation Outline

## Slide 1 – Title
- HabotConnect Hiring Project
- LSA Service Booking Backend
- Ganesh Bommalapally
- Python Backend Developer

## Slide 2 – Problem & Requirements
- Parent books an LSA
- Search LSAs by skill and availability
- Prevent double-bookings
- Process payment events
- Automated tests and CI

## Slide 3 – Architecture
- Django REST Framework
- Serializers
- API Views
- Service layer
- ORM/database
- External payment integration

## Slide 4 – Django MVT Choice
- Model: persistence/schema
- View: API handling
- Serializer: validation
- Service layer: business rules
- Why Django: mature ORM, migrations, DRF ecosystem

## Slide 5 – Database Schema
- Parent
- LSAProfile
- BookingRequest
- One-to-many relationships
- Indexes

## Slide 6 – Booking API
- POST /api/v1/bookings/
- Payload validation
- Future time validation
- Active LSA validation
- Overlap detection
- 201 / 400 / 409 responses
- 409 is reserved for booking conflicts

## Slide 7 – Preventing Double Booking
- Overlap formula
- transaction.atomic
- select_for_update
- Why application-only validation is insufficient under concurrency

## Slide 8 – LSA Search
- GET /api/v1/lsas/search/
- Skill filtering
- Optional availability filtering
- Invalid datetime validation
- Correlated EXISTS subquery

## Slide 9 – N+1 Problem
- Bad approach: loop over LSAs and query bookings
- Good approach: one SQL query with EXISTS
- Indexes supporting booking lookup

## Slide 10 – Payment Integration
- requests library
- timeout
- exception handling
- payment.success -> CONFIRMED
- payment.failed -> FAILED

## Slide 11 – Testing
- pytest
- success case
- edge case
- failure case
- webhook test
- availability test

## Slide 12 – CI/CD
- GitHub Actions
- Trigger on push and pull request
- MySQL 8 service
- Install dependencies
- Run migrations
- Run pytest

## Slide 13 – Error Handling & Logging
- Validation errors
- 404 for missing booking
- 409 for booking conflicts
- 502 for payment integration failure
- structured/logged operational events

## Slide 14 – Demo
- Create/search LSA
- Create booking
- Attempt overlapping booking
- Send payment success webhook
- Run pytest

## Slide 15 – Summary
- Secure/structured API design
- Transactional booking protection
- SQL-level availability filtering
- Automated testing
- Clear documentation
