
from django.urls import path

from . import views


urlpatterns = [
    # Home
    path("", views.home, name="home"),

    # Authentication and Registration
    path("register/", views.register, name="register"),

    # Dashboard
    path("dashboard/", views.dashboard, name="dashboard"),
    path("reports/", views.reports, name="reports"),
    path("reports/pdf/", views.export_reports_pdf, name="export_reports_pdf"),

    # Ticket Management
    path("tickets/", views.tickets, name="tickets"),
    path("create/", views.create_ticket, name="create_ticket"),

    path(
        "ticket/<int:pk>/",
        views.ticket_detail,
        name="ticket_detail",
    ),

    path(
        "ticket/<int:pk>/message/",
        views.send_ticket_message,
        name="send_ticket_message",
    ),

    path("update/<int:pk>/", views.update_ticket, name="update_ticket"),
    path("delete/<int:pk>/", views.delete_ticket, name="delete_ticket"),

    # Printing and Export
    path(
        "ticket/<int:pk>/pdf/",
        views.export_ticket_pdf,
        name="export_ticket_pdf",
    ),

    path(
        "print/<int:pk>/",
        views.print_ticket,
        name="print_ticket",
    ),


    path("notifications/", views.notifications, name="notifications"),

    path(
        "notifications/<int:pk>/read/",
        views.mark_notification_read,
        name="mark_notification_read",
    ),

    path(
        "notifications/mark-all-read/",
        views.mark_all_notifications_read,
        name="mark_all_notifications_read",
    ),

    path(
        "notifications/<int:pk>/open/",
        views.open_notification,
        name="open_notification",
    ),

    path("chat/", views.chat_inbox, name="chat_inbox"),

    path(
        "chat/<int:pk>/",
        views.chat_conversation,
        name="chat_conversation",
    ),

    path(
        "chat/start/<int:user_id>/",
        views.start_private_chat,
        name="start_private_chat",
    ),

    path(
        "chat/<int:pk>/send/",
        views.send_chat_message,
        name="send_chat_message",
    ),

    path(
        "chat/widget/conversations/",
        views.chat_widget_conversations,
        name="chat_widget_conversations",
    ),

    path(
        "chat/widget/<int:pk>/messages/",
        views.chat_widget_messages,
        name="chat_widget_messages",
    ),

    path(
        "chat/widget/<int:pk>/send/",
        views.chat_widget_send,
        name="chat_widget_send",
    ),   
    

]
