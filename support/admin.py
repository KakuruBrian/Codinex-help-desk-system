from django.contrib import admin

from .models import Ticket


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    """Admin configuration for support tickets."""

    list_display = (
        "ticket_number",
        "client_name",
        "phone_number",
        "priority",
        "status",
        "created_at",
    )

    list_filter = (
        "priority",
        "status",
    )

    search_fields = (
        "ticket_number",
        "client_name",
        "phone_number",
    )