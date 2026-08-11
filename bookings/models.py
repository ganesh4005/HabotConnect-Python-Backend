from django.core.exceptions import ValidationError
from django.db import models


class Parent(models.Model):
    name = models.CharField(max_length=120)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=20, blank=True)

    class Meta:
        db_table = "parents"

    def __str__(self):
        return self.name


class LSAProfile(models.Model):
    name = models.CharField(max_length=120)
    email = models.EmailField(unique=True)
    skills = models.JSONField(default=list)
    hourly_rate = models.DecimalField(max_digits=10, decimal_places=2)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "lsa_profiles"
        indexes = [
            models.Index(fields=["is_active"]),
        ]

    def clean(self):
        if not isinstance(self.skills, list):
            raise ValidationError({"skills": "skills must be a JSON list."})

    def __str__(self):
        return self.name


class BookingRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        CONFIRMED = "CONFIRMED", "Confirmed"
        FAILED = "FAILED", "Failed"
        CANCELLED = "CANCELLED", "Cancelled"

    parent = models.ForeignKey(
        Parent, on_delete=models.CASCADE, related_name="bookings"
    )
    lsa = models.ForeignKey(
        LSAProfile, on_delete=models.PROTECT, related_name="bookings"
    )
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING
    )
    payment_reference = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "booking_requests"
        indexes = [
            models.Index(fields=["lsa", "start_time", "end_time"]),
            models.Index(fields=["status"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(end_time__gt=models.F("start_time")),
                name="booking_end_after_start",
            ),
        ]

    def clean(self):
        if self.end_time <= self.start_time:
            raise ValidationError("end_time must be later than start_time.")

    def __str__(self):
        return f"Booking #{self.pk} - {self.lsa.name}"
