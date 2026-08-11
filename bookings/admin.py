from django.contrib import admin
from .models import BookingRequest, LSAProfile, Parent

admin.site.register(Parent)
admin.site.register(LSAProfile)
admin.site.register(BookingRequest)
