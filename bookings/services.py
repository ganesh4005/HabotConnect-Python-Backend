import logging
from django.db import transaction
from .models import BookingRequest, LSAProfile

logger = logging.getLogger(__name__)


class BookingConflict(Exception):
    """Raised when an LSA becomes unavailable during booking creation."""


@transaction.atomic
def create_booking(*, parent, lsa, start_time, end_time):
    # Lock the LSA row so two concurrent booking requests cannot both
    # pass the overlap check and create a double-booking.
    locked_lsa = LSAProfile.objects.select_for_update().get(pk=lsa.pk)

    if not locked_lsa.is_active:
        raise BookingConflict("LSA is not active.")

    overlap = BookingRequest.objects.filter(
        lsa=locked_lsa,
        status__in=[
            BookingRequest.Status.PENDING,
            BookingRequest.Status.CONFIRMED,
        ],
        start_time__lt=end_time,
        end_time__gt=start_time,
    ).exists()

    if overlap:
        raise BookingConflict("The selected LSA already has an overlapping session.")

    booking = BookingRequest.objects.create(
        parent=parent,
        lsa=locked_lsa,
        start_time=start_time,
        end_time=end_time,
        status=BookingRequest.Status.PENDING,
    )

    logger.info(
        "Booking created: booking_id=%s parent_id=%s lsa_id=%s",
        booking.id,
        parent.id,
        locked_lsa.id,
    )
    return booking
