from django.contrib import admin

from .models import Parcel


@admin.register(Parcel)
class ParcelAdmin(admin.ModelAdmin):
    list_display = ("tracking_number", "origin", "destination", "status", "updated_at")
    search_fields = ("tracking_number", "origin", "destination")
    list_filter = ("status",)
    readonly_fields = ("created_at", "updated_at")
