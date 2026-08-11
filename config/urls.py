from django.urls import include, path

urlpatterns = [
    path("api/v1/", include("bookings.urls")),
    path("api/payments/", include("bookings.payment_urls")),
]
