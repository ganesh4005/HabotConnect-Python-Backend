from datetime import timedelta
from unittest.mock import patch

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from bookings.models import BookingRequest, LSAProfile, Parent


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def parent():
    return Parent.objects.create(
        name="Test Parent",
        email="parent@example.com",
        phone="9999999999",
    )


@pytest.fixture
def lsa():
    return LSAProfile.objects.create(
        name="Test LSA",
        email="lsa@example.com",
        skills=["English", "Reading"],
        hourly_rate=500,
        is_active=True,
    )


@pytest.mark.django_db
def test_create_booking_success(client, parent, lsa):
    start = timezone.now() + timedelta(days=1)
    end = start + timedelta(hours=1)

    response = client.post(
        "/api/v1/bookings/",
        {
            "parent": parent.id,
            "lsa": lsa.id,
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
        },
        format="json",
    )

    assert response.status_code == 201
    assert response.data["status"] == "PENDING"


@pytest.mark.django_db
def test_reject_overlapping_booking(client, parent, lsa):
    start = timezone.now() + timedelta(days=1)
    end = start + timedelta(hours=1)

    BookingRequest.objects.create(
        parent=parent,
        lsa=lsa,
        start_time=start,
        end_time=end,
        status=BookingRequest.Status.CONFIRMED,
    )

    response = client.post(
        "/api/v1/bookings/",
        {
            "parent": parent.id,
            "lsa": lsa.id,
            "start_time": (start + timedelta(minutes=30)).isoformat(),
            "end_time": (end + timedelta(minutes=30)).isoformat(),
        },
        format="json",
    )

    assert response.status_code == 409
    assert "detail" in response.data


@pytest.mark.django_db
def test_reject_past_booking(client, parent, lsa):
    start = timezone.now() - timedelta(hours=2)
    end = timezone.now() - timedelta(hours=1)

    response = client.post(
        "/api/v1/bookings/",
        {
            "parent": parent.id,
            "lsa": lsa.id,
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
        },
        format="json",
    )

    assert response.status_code == 400


@pytest.mark.django_db
def test_search_lsa_by_skill(client, lsa):
    response = client.get("/api/v1/lsas/search/?skill=English")

    assert response.status_code == 200
    assert len(response.data) == 1
    assert response.data[0]["id"] == lsa.id


@pytest.mark.django_db
def test_search_excludes_busy_lsa(client, parent, lsa):
    start = timezone.now() + timedelta(days=1)
    end = start + timedelta(hours=1)

    BookingRequest.objects.create(
        parent=parent,
        lsa=lsa,
        start_time=start,
        end_time=end,
        status=BookingRequest.Status.CONFIRMED,
    )

    response = client.get(
        "/api/v1/lsas/search/",
        {
            "skill": "English",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
        },
    )

    assert response.status_code == 200
    assert response.data == []


@pytest.mark.django_db
@patch("bookings.views.verify_payment_event", return_value=True)
def test_payment_success_webhook(mock_verify, client, parent, lsa):
    start = timezone.now() + timedelta(days=2)
    end = start + timedelta(hours=1)

    booking = BookingRequest.objects.create(
        parent=parent,
        lsa=lsa,
        start_time=start,
        end_time=end,
    )

    response = client.post(
        "/api/payments/webhook/",
        {
            "booking_id": booking.id,
            "event": "payment.success",
            "payment_reference": "PAY-123",
        },
        format="json",
    )

    booking.refresh_from_db()
    assert response.status_code == 200
    assert booking.status == BookingRequest.Status.CONFIRMED
    assert booking.payment_reference == "PAY-123"


@pytest.mark.django_db
def test_search_by_skill_without_time_range_returns_active_matching_lsa(client, parent, lsa):
    start = timezone.now() + timedelta(days=1)
    end = start + timedelta(hours=1)
    BookingRequest.objects.create(
        parent=parent,
        lsa=lsa,
        start_time=start,
        end_time=end,
        status=BookingRequest.Status.CONFIRMED,
    )

    response = client.get("/api/v1/lsas/search/?skill=English")

    assert response.status_code == 200
    assert [item["id"] for item in response.data] == [lsa.id]


@pytest.mark.django_db
def test_search_rejects_invalid_datetime(client):
    response = client.get(
        "/api/v1/lsas/search/",
        {"skill": "English", "start_time": "not-a-date", "end_time": "also-not-a-date"},
    )

    assert response.status_code == 400
    assert "valid ISO-8601" in response.data["detail"]


@pytest.mark.django_db
def test_search_requires_both_datetimes(client):
    response = client.get(
        "/api/v1/lsas/search/",
        {"skill": "English", "start_time": timezone.now().isoformat()},
    )

    assert response.status_code == 400
    assert "both start_time and end_time" in response.data["detail"]


@pytest.mark.django_db
def test_inactive_lsa_cannot_be_booked(client, parent, lsa):
    lsa.is_active = False
    lsa.save(update_fields=["is_active"])

    start = timezone.now() + timedelta(days=1)
    end = start + timedelta(hours=1)
    response = client.post(
        "/api/v1/bookings/",
        {
            "parent": parent.id,
            "lsa": lsa.id,
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
        },
        format="json",
    )

    assert response.status_code == 400
    assert "lsa" in response.data


@pytest.mark.django_db
@patch("bookings.views.verify_payment_event", return_value=True)
def test_payment_failure_webhook(mock_verify, client, parent, lsa):
    start = timezone.now() + timedelta(days=2)
    end = start + timedelta(hours=1)

    booking = BookingRequest.objects.create(
        parent=parent,
        lsa=lsa,
        start_time=start,
        end_time=end,
    )

    response = client.post(
        "/api/payments/webhook/",
        {
            "booking_id": booking.id,
            "event": "payment.failed",
            "payment_reference": "PAY-FAIL-123",
        },
        format="json",
    )

    booking.refresh_from_db()
    assert response.status_code == 200
    assert booking.status == BookingRequest.Status.FAILED
    assert booking.payment_reference == "PAY-FAIL-123"


@pytest.mark.django_db
def test_payment_webhook_missing_booking_returns_404(client):
    response = client.post(
        "/api/payments/webhook/",
        {
            "booking_id": 999999,
            "event": "payment.success",
            "payment_reference": "PAY-404",
        },
        format="json",
    )

    assert response.status_code == 404
    assert response.data["detail"] == "Booking not found."
