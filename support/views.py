from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from .forms import TicketForm
from .models import Ticket


def home(request):
    """Redirect users to the appropriate landing page."""
    if request.user.is_authenticated:
        return redirect("dashboard")
    return redirect("login")


@login_required
def dashboard(request):
    """Display the main dashboard."""
    tickets = Ticket.objects.all()

    context = {
        "total_tickets": tickets.count(),
        "pending_tickets": tickets.filter(status="Pending").count(),
        "progress_tickets": tickets.filter(status="In Progress").count(),
        "resolved_tickets": tickets.filter(status="Resolved").count(),
        "recent_tickets": tickets.order_by("-created_at")[:5],
    }

    return render(request, "support/dashboard.html", context)


@login_required
def tickets(request):
    """Display all support tickets."""
    search = request.GET.get("search")

    tickets = Ticket.objects.all().order_by("-created_at")

    if search:
        tickets = (
            Ticket.objects.filter(issue_title__icontains=search)
            | Ticket.objects.filter(client_name__icontains=search)
            | Ticket.objects.filter(phone_number__icontains=search)
        ).order_by("-created_at")

    return render(
        request,
        "support/tickets.html",
        {
            "tickets": tickets,
            "search": search,
        },
    )


@login_required
def create_ticket(request):
    """Create a new support ticket."""
    if request.method == "POST":
        form = TicketForm(request.POST)

        if form.is_valid():
            form.save()
            messages.success(request, "Ticket created successfully.")
            return redirect("tickets")
    else:
        form = TicketForm()

    return render(
        request,
        "support/ticket_form.html",
        {"form": form},
    )


@login_required
def update_ticket(request, pk):
    """Update an existing support ticket."""
    ticket = get_object_or_404(Ticket, pk=pk)

    if request.method == "POST":
        form = TicketForm(request.POST, instance=ticket)

        if form.is_valid():
            form.save()
            messages.success(request, "Ticket updated successfully.")
            return redirect("tickets")
    else:
        form = TicketForm(instance=ticket)

    return render(
        request,
        "support/ticket_form.html",
        {"form": form},
    )


@login_required
def ticket_detail(request, pk):
    """Display a single ticket."""
    ticket = get_object_or_404(Ticket, pk=pk)

    return render(
        request,
        "support/ticket_detail.html",
        {"ticket": ticket},
    )


@login_required
def delete_ticket(request, pk):
    """Delete a support ticket."""
    ticket = get_object_or_404(Ticket, pk=pk)

    if request.method == "POST":
        ticket.delete()
        messages.success(request, "Ticket deleted successfully.")
        return redirect("tickets")

    return render(
        request,
        "support/delete_confirm.html",
        {"ticket": ticket},
    )


@login_required
def print_ticket(request, pk):
    """Display a printable version of a ticket."""
    ticket = get_object_or_404(Ticket, pk=pk)

    return render(
        request,
        "support/print_ticket.html",
        {"ticket": ticket},
    )


@login_required
def export_ticket_pdf(request, pk):
    """Export a ticket as a PDF."""
    ticket = get_object_or_404(Ticket, pk=pk)

    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = (
        f'attachment; filename="{ticket.ticket_number}.pdf"'
    )

    doc = SimpleDocTemplate(response)
    styles = getSampleStyleSheet()
    elements = []

    elements.append(
        Paragraph("<b>Codinex Computers Limited</b>", styles["Title"])
    )

    elements.append(
        Paragraph(
            "IT Help Desk Ticket Management System",
            styles["Heading2"],
        )
    )

    elements.append(Spacer(1, 20))

    elements.append(
        Paragraph(
            f"<b>Ticket Number:</b> {ticket.ticket_number}",
            styles["Normal"],
        )
    )

    elements.append(Spacer(1, 15))

    data = [
        ["Client", ticket.client_name],
        ["Phone Number", ticket.phone_number],
        ["Issue Title", ticket.issue_title],
        ["Priority", ticket.priority],
        ["Status", ticket.status],
        ["Technician", ticket.assigned_to or "Not Assigned"],
        ["Created", str(ticket.created_at)],
    ]

    table = Table(data, colWidths=[2.2 * inch, 4.2 * inch])

    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightblue),
                ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )

    elements.append(table)
    elements.append(Spacer(1, 20))

    elements.append(
        Paragraph("<b>Issue Description</b>", styles["Heading2"])
    )

    elements.append(
        Paragraph(ticket.description, styles["BodyText"])
    )

    elements.append(Spacer(1, 25))

    elements.append(
        Paragraph(
            "Generated by Codinex Help Desk System",
            styles["Italic"],
        )
    )

    doc.build(elements)

    return response