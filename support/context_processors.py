
from .models import Notification
from .models import ChatMessage, ConversationParticipant

def notification_context(request):
    if not request.user.is_authenticated:
        return {
            "navbar_notifications": [],
            "navbar_unread_count": 0,
        }

    user_notifications = Notification.objects.filter(
        recipient=request.user
    ).select_related("ticket")

    return {
        "navbar_notifications": user_notifications[:5],
        "navbar_unread_count": user_notifications.filter(
            is_read=False
        ).count(),
    }


def staff_chat_context(request):
    user = request.user

    staff_chat_enabled = (
        user.is_authenticated
        and user.is_active
        and (
            user.is_superuser
            or user.groups.filter(
                name__in=["Manager", "Support Agent", "Technician"]
            ).exists()
        )
    )

    unread_chat_count = 0

    if staff_chat_enabled:
        memberships = ConversationParticipant.objects.filter(
            user=user
        ).select_related("conversation")

        for membership in memberships:
            messages = ChatMessage.objects.filter(
                conversation=membership.conversation
            ).exclude(sender=user)

            if membership.last_read_at:
                messages = messages.filter(
                    created_at__gt=membership.last_read_at
                )

            unread_chat_count += messages.count()

    return {
        "staff_chat_enabled": staff_chat_enabled,
        "unread_chat_count": unread_chat_count,
    }