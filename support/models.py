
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

    # Registered account that submitted the ticket.
    # Nullable to preserve tickets created in Version 1.
    requester = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="requested_tickets",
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


class TicketMessage(models.Model):
    """A message exchanged within a support ticket."""

    ticket = models.ForeignKey(
        Ticket,
        on_delete=models.CASCADE,
        related_name="messages",
    )

    sender = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ticket_messages_sent",
    )

    content = models.TextField()

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Message on {self.ticket.ticket_number}"


class Notification(models.Model):
    """Notification delivered to an individual user."""

    NOTIFICATION_TYPES = [
        ("assignment", "Ticket Assignment"),
        ("message", "New Message"),
        ("status", "Status Update"),
    ]

    recipient = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="notifications",
    )

    ticket = models.ForeignKey(
        Ticket,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notifications",
    )

    notification_type = models.CharField(
        max_length=20,
        choices=NOTIFICATION_TYPES,
    )

    title = models.CharField(max_length=200)

    message = models.TextField()

    is_read = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.title} - {self.recipient.username}"



class TicketActivity(models.Model):
    """Records important events in a ticket's lifecycle."""

    ACTIVITY_TYPES = [
        ("created", "Ticket Created"),
        ("assigned", "Technician Assigned"),
        ("reassigned", "Technician Reassigned"),
        ("status_changed", "Status Changed"),
    ]

    ticket = models.ForeignKey(
        Ticket,
        on_delete=models.CASCADE,
        related_name="activities",
    )

    performed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ticket_activities",
    )

    activity_type = models.CharField(
        max_length=30,
        choices=ACTIVITY_TYPES,
    )

    description = models.TextField()

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return (
            f"{self.get_activity_type_display()} "
            f"- {self.ticket.ticket_number}"
        )



class ChatConversation(models.Model):
    """Represents a staff group or private conversation."""

    CONVERSATION_TYPES = [
        ("group", "Group Chat"),
        ("direct", "Private Chat"),
    ]

    conversation_type = models.CharField(
        max_length=10,
        choices=CONVERSATION_TYPES,
    )

    name = models.CharField(
        max_length=150,
        blank=True,
    )

    # Unique identifier prevents duplicate conversations.
    # Examples: staff-general, direct-3-7
    conversation_key = models.CharField(
        max_length=100,
        unique=True,
    )

    participants = models.ManyToManyField(
        User,
        through="ConversationParticipant",
        related_name="staff_conversations",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return self.name or self.conversation_key


class ConversationParticipant(models.Model):
    """Tracks membership and read status in a conversation."""

    conversation = models.ForeignKey(
        ChatConversation,
        on_delete=models.CASCADE,
        related_name="memberships",
    )

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="conversation_memberships",
    )

    joined_at = models.DateTimeField(auto_now_add=True)

    last_read_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["conversation", "user"],
                name="unique_conversation_participant",
            )
        ]

    def __str__(self):
        return (
            f"{self.user.username} - "
            f"{self.conversation}"
        )


class ChatMessage(models.Model):
    """Stores messages exchanged in staff conversations."""

    conversation = models.ForeignKey(
        ChatConversation,
        on_delete=models.CASCADE,
        related_name="chat_messages",
    )

    sender = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="staff_chat_messages",
    )

    content = models.TextField()

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return (
            f"{self.sender.username}: "
            f"{self.content[:40]}"
        )
