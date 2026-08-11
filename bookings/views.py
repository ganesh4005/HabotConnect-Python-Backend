import logging
from django.db import transaction
from django.db.models import Exists, OuterRef
from django.utils.dateparse import parse_datetime
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .integrations import verify_payment_event
from .models import BookingRequest, LSAProfile
from .serializers import (
    BookingCreateSerializer,
    BookingResponseSerializer,
    LSASerializer,
)
from .services import BookingConflict, create_booking

logger = logging.getLogger(__name__)


class BookingCreateView(APIView):
    def post(self, request):
        serializer = BookingCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            booking = create_booking(**serializer.validated_data)
        except BookingConflict as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_409_CONFLICT,
            )

        return Response(
            BookingResponseSerializer(booking).data,
            status=status.HTTP_201_CREATED,
        )


class LSASearchView(APIView):
    def get(self, request):
        skill = request.query_params.get("skill")
        start_raw = request.query_params.get("start_time")
        end_raw = request.query_params.get("end_time")

        if not skill:
            return Response(
                {"detail": "skill query parameter is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # A time range is optional. If supplied, both values must be present
        # and valid. When no time range is supplied, the endpoint returns all
        # active LSAs matching the requested skill instead of treating every
        # historical/future booking as making the LSA unavailable.
        if bool(start_raw) != bool(end_raw):
            return Response(
                {"detail": "Provide both start_time and end_time together."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        start = parse_datetime(start_raw) if start_raw else None
        end = parse_datetime(end_raw) if end_raw else None

        if (start_raw and start is None) or (end_raw and end is None):
            return Response(
                {"detail": "start_time and end_time must be valid ISO-8601 datetimes."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if start and end and end <= start:
            return Response(
                {"detail": "end_time must be later than start_time."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        queryset = LSAProfile.objects.filter(
            is_active=True,
            skills__contains=[skill],
        )

        if start and end:
            overlapping = BookingRequest.objects.filter(
                lsa=OuterRef("pk"),
                status__in=[
                    BookingRequest.Status.PENDING,
                    BookingRequest.Status.CONFIRMED,
                ],
                start_time__lt=end,
                end_time__gt=start,
            )

            # JSONField contains translates to JSON_CONTAINS on MySQL.
            # Exists keeps the availability check inside SQL and avoids an
            # application-level loop/N+1 query pattern.
            queryset = queryset.annotate(is_busy=Exists(overlapping)).filter(
                is_busy=False
            )

        queryset = queryset.order_by("id")

        return Response(LSASerializer(queryset, many=True).data)


class PaymentWebhookView(APIView):
    authentication_classes = []
    permission_classes = []

    def post(self, request):
        payload = request.data
        booking_id = payload.get("booking_id")
        event = payload.get("event")
        payment_reference = payload.get("payment_reference")

        if not booking_id or event not in {"payment.success", "payment.failed"}:
            return Response(
                {"detail": "Invalid webhook payload."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            booking = BookingRequest.objects.get(pk=booking_id)
        except BookingRequest.DoesNotExist:
            return Response(
                {"detail": "Booking not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if not verify_payment_event(payload):
            return Response(
                {"detail": "Payment verification failed."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        with transaction.atomic():
            booking = (
                BookingRequest.objects.select_for_update()
                .get(pk=booking_id)
            )

            if event == "payment.success":
                if booking.status == BookingRequest.Status.FAILED:
                    return Response(
                        {"detail": "A failed booking cannot be confirmed."},
                        status=status.HTTP_409_CONFLICT,
                    )
                if booking.status == BookingRequest.Status.CANCELLED:
                    return Response(
                        {"detail": "A cancelled booking cannot be confirmed."},
                        status=status.HTTP_409_CONFLICT,
                    )
                booking.status = BookingRequest.Status.CONFIRMED
                booking.payment_reference = payment_reference or booking.payment_reference
            else:
                if booking.status == BookingRequest.Status.CONFIRMED:
                    return Response(
                        {"detail": "A confirmed booking cannot be marked as failed."},
                        status=status.HTTP_409_CONFLICT,
                    )
                if booking.status == BookingRequest.Status.CANCELLED:
                    return Response(
                        {"detail": "A cancelled booking cannot be marked as failed."},
                        status=status.HTTP_409_CONFLICT,
                    )
                booking.status = BookingRequest.Status.FAILED
                if payment_reference:
                    booking.payment_reference = payment_reference

            booking.save(update_fields=["status", "payment_reference"])
        logger.info(
            "Payment webhook processed: booking_id=%s event=%s",
            booking.id,
            event,
        )

        return Response(
            {"booking_id": booking.id, "status": booking.status},
            status=status.HTTP_200_OK,
        )
