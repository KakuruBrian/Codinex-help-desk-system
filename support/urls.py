from django.urls import path

from . import views


urlpatterns = [
    # Home
    path("", views.home, name="home"),

    # Dashboard
    path("dashboard/", views.dashboard, name="dashboard"),

    # Ticket Management
    path("tickets/", views.tickets, name="tickets"),
    path("create/", views.create_ticket, name="create_ticket"),
    path("ticket/<int:pk>/", views.ticket_detail, name="ticket_detail"),
    path("update/<int:pk>/", views.update_ticket, name="update_ticket"),
    path("delete/<int:pk>/", views.delete_ticket, name="delete_ticket"),

    # Printing & Export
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
]