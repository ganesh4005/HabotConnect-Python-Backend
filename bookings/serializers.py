from django.utils import timezone
from rest_framework import serializers
from .models import BookingRequest, LSAProfile, Parent


class ParentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Parent
        fields = ["id", "name", "email", "phone"]


class LSASerializer(serializers.ModelSerializer):
    class Meta:
        model = LSAProfile
        fields = ["id", "name", "email", "skills", "hourly_rate", "is_active"]


class BookingCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = BookingRequest
        fields = ["parent", "lsa", "start_time", "end_time"]

    def validate(self, attrs):
        start = attrs["start_time"]
        end = attrs["end_time"]

        if start <= timezone.now():
            raise serializers.ValidationError(
                {"start_time": "Booking must start in the future."}
            )

        if end <= start:
            raise serializers.ValidationError(
                {"end_time": "end_time must be later than start_time."}
            )

        lsa = attrs["lsa"]
        if not lsa.is_active:
            raise serializers.ValidationError({"lsa": "LSA is not active."})

        # Overlap detection intentionally happens in the transactional service
        # layer. Returning the conflict from the service as HTTP 409 keeps the
        # API semantics consistent and, more importantly, performs the final
        # check while the selected LSA row is locked.
        return attrs


class BookingResponseSerializer(serializers.ModelSerializer):
    parent = ParentSerializer(read_only=True)
    lsa = LSASerializer(read_only=True)

    class Meta:
        model = BookingRequest
        fields = [
            "id",
            "parent",
            "lsa",
            "start_time",
            "end_time",
            "status",
            "payment_reference",
            "created_at",
        ]
