from django.contrib.auth.models import User
from django.db import models


class Ticket(models.Model):
    """Model representing an IT support ticket."""

    PRIORITY_CHOICES = [
        ("Low", "Low"),
        ("Medium", "Medium"),
        ("High", "High"),
    ]

    STATUS_CHOICES = [
        ("Pending", "Pending"),
        ("In Progress", "In Progress"),
        ("Resolved", "Resolved"),
    ]

    ticket_number = models.CharField(
        max_length=20,
        unique=True,
        blank=True,
    )

    client_name = models.CharField(max_length=100)

    phone_number = models.CharField(max_length=100)

    issue_title = models.CharField(max_length=200)

    description = models.TextField()

    priority = models.CharField(
        max_length=20,
        choices=PRIORITY_CHOICES,
        default="Low",
    )

    assigned_to = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_tickets",
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="Pending",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        """Generate a ticket number automatically when creating a ticket."""
        if not self.ticket_number:
            last_ticket = self.__class__.objects.order_by("id").last()
            next_id = last_ticket.id + 1 if last_ticket else 1
            self.ticket_number = f"TKT-{next_id:04d}"

        super().save(*args, **kwargs)

    def __str__(self):
        return self.ticket_number