from django.contrib.auth import get_user_model
from django.db import models
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib.auth.models import User
from django.utils import timezone
from django.http import JsonResponse
from datetime import datetime, time, timedelta
from xml.sax.saxutils import escape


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

from .forms import (
    RegistrationForm,
    RequesterTicketForm,
    TechnicianTicketUpdateForm,
    TicketForm,
)
from .models import Ticket, TicketMessage, Notification, TicketActivity
from django.views.decorators.http import require_POST
from .models import (
    ChatConversation,
    ConversationParticipant,
    ChatMessage,
)

def is_staff_chat_user(user):
    """Check whether a user can access internal staff chat."""

    if not user.is_authenticated or not user.is_active:
        return False

    if user.is_superuser:
        return True

    return user.groups.filter(
        name__in=["Manager", "Support Agent", "Technician"]
    ).exists()


def get_user_role(user):
    """Return the user's highest-level application role."""

    if user.is_superuser:
        return "Manager"

    role_priority = [
        "Manager",
        "Support Agent",
        "Technician",
        "Requester",
    ]

    user_groups = set(
        user.groups.values_list("name", flat=True)
    )

    for role in role_priority:
        if role in user_groups:
            return role

    # Accounts without a staff group receive requester-level access.
    return "Requester"


def can_manage_tickets(user):
    """Check whether a user can manage all tickets."""

    return (
        user.is_superuser
        or user.groups.filter(
            name__in=["Manager", "Support Agent"]
        ).exists()
    )


def get_visible_tickets(user):
    """Return only tickets the user is permitted to access."""

    if can_manage_tickets(user):
        return Ticket.objects.all()

    role = get_user_role(user)

    if role == "Technician":
        return Ticket.objects.filter(assigned_to=user)

    return Ticket.objects.filter(requester=user)


def home(request):
    """Redirect users to their appropriate landing page."""

    if request.user.is_authenticated:
        return redirect("dashboard")

    return redirect("login")


def register(request):
    """Register a new requester account."""

    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        form = RegistrationForm(request.POST)

        if form.is_valid():
            form.save()

            messages.success(
                request,
                "Your account has been created successfully. You can now log in.",
            )

            return redirect("login")

    else:
        form = RegistrationForm()

    return render(
        request,
        "registration/register.html",
        {"form": form},
    )



@login_required
def dashboard(request):
    """Display a dashboard based on the user's ticket access."""

    tickets = get_visible_tickets(request.user)

    # Retrieve notifications belonging to the logged-in user.
    user_notifications = Notification.objects.filter(
        recipient=request.user
    ).select_related("ticket")

    context = {
        "total_tickets": tickets.count(),

        "pending_tickets": tickets.filter(
            status="Pending"
        ).count(),

        "progress_tickets": tickets.filter(
            status="In Progress"
        ).count(),

        "resolved_tickets": tickets.filter(
            status="Resolved"
        ).count(),

        "recent_tickets": tickets.order_by("-created_at")[:5],

        "user_role": get_user_role(request.user),

        # Notification information
        "recent_notifications": user_notifications[:5],

        "unread_notifications_count": user_notifications.filter(
            is_read=False
        ).count(),
    }

    return render(
        request,
        "support/dashboard.html",
        context,
    )


@login_required
def reports(request):
    """Display role-based IT support reports and analytics."""

    role = get_user_role(request.user)

    # Requesters cannot access management reports.
    if role == "Requester":
        return HttpResponseForbidden(
            "You do not have permission to access reports."
        )

    # Start with tickets visible to the logged-in user.
    tickets = get_visible_tickets(request.user)

    # Date filters.
    start_date = request.GET.get("start_date", "").strip()
    end_date = request.GET.get("end_date", "").strip()

    if start_date:
        try:
            start = datetime.strptime(
                start_date, "%Y-%m-%d"
            ).date()

            start_datetime = timezone.make_aware(
                datetime.combine(start, time.min)
            )

            tickets = tickets.filter(
                created_at__gte=start_datetime
            )
        except ValueError:
            start_date = ""

    if end_date:
        try:
            end = datetime.strptime(
                end_date, "%Y-%m-%d"
            ).date()

            end_datetime = timezone.make_aware(
                datetime.combine(end, time.max)
            )

            tickets = tickets.filter(
                created_at__lte=end_datetime
            )
        except ValueError:
            end_date = ""

    # Summary statistics.
    total_tickets = tickets.count()

    pending_tickets = tickets.filter(
        status="Pending"
    ).count()

    progress_tickets = tickets.filter(
        status="In Progress"
    ).count()

    resolved_tickets = tickets.filter(
        status="Resolved"
    ).count()

    resolution_rate = (
        round((resolved_tickets / total_tickets) * 100, 1)
        if total_tickets else 0
    )

    # Priority distribution.
    priority_data = tickets.values(
        "priority"
    ).annotate(
        total=Count("id")
    ).order_by("priority")

    # Ticket creation trends: last 7 days.
    today = timezone.localdate()
    trend_start = today - timedelta(days=6)

    trend_tickets = tickets.filter(
        created_at__date__gte=trend_start,
        created_at__date__lte=today,
    )

    daily_data = trend_tickets.values(
        "created_at__date"
    ).annotate(
        total=Count("id")
    ).order_by("created_at__date")

    daily_lookup = {
        item["created_at__date"]: item["total"]
        for item in daily_data
    }

    ticket_trends = []

    for day_offset in range(7):
        current_day = trend_start + timedelta(
            days=day_offset
        )

        ticket_trends.append({
            "date": current_day.strftime("%d %b"),
            "total": daily_lookup.get(current_day, 0),
        })

    priority_labels = [
        item["priority"] for item in priority_data
    ]

    priority_totals = [
        item["total"] for item in priority_data
    ]
        

    # Technician performance.
    technician_performance = None

    if role in ["Manager", "Support Agent"]:
        technician_performance = (
            tickets.filter(
                assigned_to__isnull=False
            ).values(
                "assigned_to__username"
            ).annotate(
                total=Count("id"),
                resolved=Count(
                    "id",
                    filter=Q(status="Resolved")
                ),
                pending=Count(
                    "id",
                    filter=Q(status="Pending")
                ),
                in_progress=Count(
                    "id",
                    filter=Q(status="In Progress")
                ),
            ).order_by("-total")
        )

    context = {
        "user_role": role,
        "start_date": start_date,
        "end_date": end_date,

        "total_tickets": total_tickets,
        "pending_tickets": pending_tickets,
        "progress_tickets": progress_tickets,
        "resolved_tickets": resolved_tickets,
        "resolution_rate": resolution_rate,

        "priority_data": priority_data,
        "ticket_trends": ticket_trends,
        "technician_performance": technician_performance,
        "priority_labels": priority_labels,
        "priority_totals": priority_totals,
    }

    return render(
        request,
        "support/reports.html",
        context,
    )



@login_required
def tickets(request):
    """Display tickets available to the logged-in user."""

    search = request.GET.get("search", "").strip()

    ticket_list = get_visible_tickets(
        request.user
    ).order_by("-created_at")

    if search:
        ticket_list = ticket_list.filter(
            Q(issue_title__icontains=search)
            | Q(client_name__icontains=search)
            | Q(phone_number__icontains=search)
            | Q(ticket_number__icontains=search)
        )

    return render(
        request,
        "support/tickets.html",
        {
            "tickets": ticket_list,
            "search": search,
            "user_role": get_user_role(request.user),
        },
    )


def get_management_user_ids():
    """Return IDs of all active managers and support agents."""

    User = get_user_model()

    return set(
        User.objects.filter(
            is_active=True
        ).filter(
            Q(is_superuser=True) |
            Q(groups__name__in=["Manager", "Support Agent"])
        ).values_list("id", flat=True).distinct()
    )






@login_required
def create_ticket(request):
    """Allow requesters and authorized staff to create tickets."""

    role = get_user_role(request.user)

    if role == "Technician":
        return HttpResponseForbidden(
            "Technicians cannot create tickets. "
            "Please work on tickets assigned to you."
        )

    if can_manage_tickets(request.user):
        form_class = TicketForm
    else:
        form_class = RequesterTicketForm

    if request.method == "POST":
        form = form_class(request.POST)

        if form.is_valid():
            ticket = form.save(commit=False)

            ticket.requester = request.user

            if not can_manage_tickets(request.user):
                ticket.assigned_to = None
                ticket.status = "Pending"

            ticket.save()

            # Record ticket creation.
            TicketActivity.objects.create(
                ticket=ticket,
                performed_by=request.user,
                activity_type="created",
                description=(
                    f"{request.user.username} created "
                    f"ticket {ticket.ticket_number}."
                ),
            )

            # Notify managers and support agents.
            management_users = get_management_user_ids()
            management_users.discard(request.user.id)

            for recipient_id in management_users:
                Notification.objects.create(
                    recipient_id=recipient_id,
                    ticket=ticket,
                    notification_type="assignment",
                    title=f"New Ticket: {ticket.ticket_number}",
                    message=(
                        f"{request.user.username} created "
                        f"ticket {ticket.ticket_number}."
                    ),
                )

            # Notify assigned technician.
            if (
                ticket.assigned_to_id
                and ticket.assigned_to_id != request.user.id
            ):
                Notification.objects.create(
                    recipient_id=ticket.assigned_to_id,
                    ticket=ticket,
                    notification_type="assignment",
                    title=f"New Assignment: {ticket.ticket_number}",
                    message=(
                        f"You have been assigned ticket "
                        f"{ticket.ticket_number}."
                    ),
                )

                TicketActivity.objects.create(
                    ticket=ticket,
                    performed_by=request.user,
                    activity_type="assigned",
                    description=(
                        f"{request.user.username} assigned "
                        f"the ticket to "
                        f"{ticket.assigned_to.username}."
                    ),
                )

            messages.success(
                request,
                f"Ticket {ticket.ticket_number} created successfully.",
            )

            return redirect("tickets")

    else:
        form = form_class()

    return render(
        request,
        "support/ticket_form.html",
        {
            "form": form,
            "user_role": role,
        },
    )







@login_required
def update_ticket(request, pk):
    """Update tickets and record their activity history."""

    ticket = get_object_or_404(
        get_visible_tickets(request.user),
        pk=pk,
    )

    role = get_user_role(request.user)

    if can_manage_tickets(request.user):
        form_class = TicketForm

    elif role == "Technician" and ticket.assigned_to_id == request.user.id:
        form_class = TechnicianTicketUpdateForm

    else:
        return HttpResponseForbidden(
            "You do not have permission to update this ticket."
        )

    if request.method == "POST":

        # Capture original values before form validation.
        old_assigned_to_id = ticket.assigned_to_id
        old_assigned_to_name = (
            ticket.assigned_to.username
            if ticket.assigned_to else None
        )
        old_status = ticket.status

        form = form_class(
            request.POST,
            instance=ticket,
        )

        if form.is_valid():

            updated_ticket = form.save()

            new_assigned_to_id = updated_ticket.assigned_to_id
            new_status = updated_ticket.status

            # -----------------------------------
            # 1. RECORD ASSIGNMENT OR REASSIGNMENT
            # -----------------------------------

            if old_assigned_to_id != new_assigned_to_id:

                if new_assigned_to_id:
                    new_assigned_to_name = (
                        updated_ticket.assigned_to.username
                    )

                    if old_assigned_to_id:
                        activity_type = "reassigned"
                        description = (
                            f"{request.user.username} reassigned "
                            f"the ticket from {old_assigned_to_name} "
                            f"to {new_assigned_to_name}."
                        )
                    else:
                        activity_type = "assigned"
                        description = (
                            f"{request.user.username} assigned "
                            f"the ticket to {new_assigned_to_name}."
                        )

                    TicketActivity.objects.create(
                        ticket=updated_ticket,
                        performed_by=request.user,
                        activity_type=activity_type,
                        description=description,
                    )

                    # Notify the newly assigned technician.
                    if new_assigned_to_id != request.user.id:
                        Notification.objects.create(
                            recipient_id=new_assigned_to_id,
                            ticket=updated_ticket,
                            notification_type="assignment",
                            title=(
                                f"Ticket Assigned: "
                                f"{updated_ticket.ticket_number}"
                            ),
                            message=(
                                f"You have been assigned ticket "
                                f"{updated_ticket.ticket_number}."
                            ),
                        )

            # -----------------------------------
            # 2. RECORD STATUS CHANGES
            # -----------------------------------

            if old_status != new_status:

                TicketActivity.objects.create(
                    ticket=updated_ticket,
                    performed_by=request.user,
                    activity_type="status_changed",
                    description=(
                        f"{request.user.username} changed the status "
                        f"from {old_status} to {new_status}."
                    ),
                )

                # Notify the requester.
                if (
                    updated_ticket.requester_id
                    and updated_ticket.requester_id != request.user.id
                ):
                    Notification.objects.create(
                        recipient_id=updated_ticket.requester_id,
                        ticket=updated_ticket,
                        notification_type="status",
                        title=(
                            f"Ticket Status Updated: "
                            f"{updated_ticket.ticket_number}"
                        ),
                        message=(
                            f"Your ticket {updated_ticket.ticket_number} "
                            f"status changed from {old_status} "
                            f"to {new_status}."
                        ),
                    )

                # Notify management when a ticket is resolved.
                if new_status == "Resolved":

                    management_users = get_management_user_ids()
                    management_users.discard(request.user.id)

                    for recipient_id in management_users:
                        Notification.objects.create(
                            recipient_id=recipient_id,
                            ticket=updated_ticket,
                            notification_type="status",
                            title=(
                                f"Ticket Resolved: "
                                f"{updated_ticket.ticket_number}"
                            ),
                            message=(
                                f"Ticket {updated_ticket.ticket_number} "
                                f"has been resolved by "
                                f"{request.user.username}."
                            ),
                        )

            messages.success(
                request,
                "Ticket updated successfully.",
            )

            return redirect(
                "ticket_detail",
                pk=updated_ticket.pk,
            )

    else:
        form = form_class(instance=ticket)

    return render(
        request,
        "support/ticket_form.html",
        {
            "form": form,
            "ticket": ticket,
            "user_role": role,
        },
    )





@login_required
def ticket_detail(request, pk):
    """Display a ticket and its conversation to authorized users."""

    ticket = get_object_or_404(
        get_visible_tickets(request.user),
        pk=pk,
    )

    conversation_messages = (
        ticket.messages
        .select_related("sender")
        .all()
    )

    return render(
        request,
        "support/ticket_detail.html",
        {
            "ticket": ticket,
            "conversation_messages": conversation_messages,
            "user_role": get_user_role(request.user),
            "can_manage": can_manage_tickets(request.user),
        },
    )




@login_required
@require_POST
def send_ticket_message(request, pk):
    """Allow authorized ticket participants to send messages."""

    ticket = get_object_or_404(
        get_visible_tickets(request.user),
        pk=pk,
    )

    content = request.POST.get("content", "").strip()

    if not content:
        messages.error(request, "Please enter a message before sending.")
        return redirect("ticket_detail", pk=ticket.pk)

    if len(content) > 10000:
        messages.error(request, "Your message is too long.")
        return redirect("ticket_detail", pk=ticket.pk)

    TicketMessage.objects.create(
        ticket=ticket,
        sender=request.user,
        content=content,
    )

    recipients = set()

    if can_manage_tickets(request.user):

        if ticket.requester_id:
            recipients.add(ticket.requester_id)

        if ticket.assigned_to_id:
            recipients.add(ticket.assigned_to_id)

    elif get_user_role(request.user) == "Technician":

        if ticket.requester_id:
            recipients.add(ticket.requester_id)

    else:

        if ticket.assigned_to_id:
            recipients.add(ticket.assigned_to_id)

    # Notify managers and support agents.
    recipients.update(get_management_user_ids())

    # Never notify the sender.
    recipients.discard(request.user.id)

    for recipient_id in recipients:
        Notification.objects.create(
            recipient_id=recipient_id,
            ticket=ticket,
            notification_type="message",
            title=f"New message: {ticket.ticket_number}",
            message=(
                f"{request.user.username} sent a new message "
                f"on ticket {ticket.ticket_number}."
            ),
        )

    messages.success(request, "Your message has been sent.")

    return redirect("ticket_detail", pk=ticket.pk)


@login_required
def delete_ticket(request, pk):
    """Allow only managers and support agents to delete tickets."""

    if not can_manage_tickets(request.user):
        return HttpResponseForbidden(
            "You do not have permission to delete tickets."
        )

    ticket = get_object_or_404(Ticket, pk=pk)

    if request.method == "POST":
        ticket.delete()

        messages.success(
            request,
            "Ticket deleted successfully.",
        )

        return redirect("tickets")

    return render(
        request,
        "support/delete_confirm.html",
        {"ticket": ticket},
    )


@login_required
def print_ticket(request, pk):
    """Display an authorized ticket in printable format."""

    ticket = get_object_or_404(
        get_visible_tickets(request.user),
        pk=pk,
    )

    return render(
        request,
        "support/print_ticket.html",
        {"ticket": ticket},
    )


@login_required
def export_ticket_pdf(request, pk):
    """Export an authorized ticket as a PDF."""

    ticket = get_object_or_404(
        get_visible_tickets(request.user),
        pk=pk,
    )

    response = HttpResponse(
        content_type="application/pdf"
    )

    response["Content-Disposition"] = (
        f'attachment; filename="{ticket.ticket_number}.pdf"'
    )

    doc = SimpleDocTemplate(response)
    styles = getSampleStyleSheet()
    elements = []

    elements.append(
        Paragraph(
            "<b>Codinex Computers Limited</b>",
            styles["Title"],
        )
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
        [
            "Technician",
            str(ticket.assigned_to or "Not Assigned"),
        ],
        ["Created", str(ticket.created_at)],
    ]

    table = Table(
        data,
        colWidths=[2.2 * inch, 4.2 * inch],
    )

    table.setStyle(
        TableStyle(
            [
                (
                    "BACKGROUND",
                    (0, 0),
                    (0, -1),
                    colors.lightblue,
                ),
                (
                    "GRID",
                    (0, 0),
                    (-1, -1),
                    1,
                    colors.grey,
                ),
                (
                    "FONTNAME",
                    (0, 0),
                    (-1, -1),
                    "Helvetica",
                ),
                (
                    "BOTTOMPADDING",
                    (0, 0),
                    (-1, -1),
                    8,
                ),
            ]
        )
    )

    elements.append(table)
    elements.append(Spacer(1, 20))

    elements.append(
        Paragraph(
            "<b>Issue Description</b>",
            styles["Heading2"],
        )
    )

    elements.append(
        Paragraph(
            ticket.description,
            styles["BodyText"],
        )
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


@login_required
def export_reports_pdf(request):
    """Export role-based IT support analytics as a PDF."""

    role = get_user_role(request.user)

    # Requesters are not allowed to access reports.
    if role == "Requester":
        return HttpResponseForbidden(
            "You do not have permission to export reports."
        )

    # Respect the user's ticket visibility permissions.
    tickets = get_visible_tickets(request.user)

    # Apply the same date filters used on the Reports page.
    start_date = request.GET.get("start_date", "").strip()
    end_date = request.GET.get("end_date", "").strip()

    if start_date:
        try:
            start = datetime.strptime(
                start_date, "%Y-%m-%d"
            ).date()

            start_datetime = timezone.make_aware(
                datetime.combine(start, time.min)
            )

            tickets = tickets.filter(
                created_at__gte=start_datetime
            )

        except ValueError:
            start_date = ""

    if end_date:
        try:
            end = datetime.strptime(
                end_date, "%Y-%m-%d"
            ).date()

            end_datetime = timezone.make_aware(
                datetime.combine(end, time.max)
            )

            tickets = tickets.filter(
                created_at__lte=end_datetime
            )

        except ValueError:
            end_date = ""

    # Calculate report statistics.
    total_tickets = tickets.count()
    pending_tickets = tickets.filter(status="Pending").count()
    progress_tickets = tickets.filter(status="In Progress").count()
    resolved_tickets = tickets.filter(status="Resolved").count()

    resolution_rate = (
        round((resolved_tickets / total_tickets) * 100, 1)
        if total_tickets else 0
    )

    priority_data = tickets.values("priority").annotate(
        total=Count("id")
    ).order_by("priority")

    # Create PDF response.
    response = HttpResponse(
        content_type="application/pdf"
    )

    response["Content-Disposition"] = (
        'attachment; filename="codinex_support_report.pdf"'
    )

    doc = SimpleDocTemplate(
        response,
        rightMargin=40,
        leftMargin=40,
        topMargin=40,
        bottomMargin=40,
    )

    styles = getSampleStyleSheet()
    elements = []

    # Report heading.
    elements.append(
        Paragraph(
            "<b>Codinex Computers Limited</b>",
            styles["Title"],
        )
    )

    elements.append(
        Paragraph(
            "IT Help Desk - Reports &amp; Analytics",
            styles["Heading2"],
        )
    )

    elements.append(Spacer(1, 12))

    elements.append(
        Paragraph(
            f"<b>Generated:</b> "
            f"{timezone.localtime().strftime('%d %B %Y, %H:%M')}",
            styles["Normal"],
        )
    )

    elements.append(
        Paragraph(
            f"<b>Generated by:</b> {escape(request.user.username)}",
            styles["Normal"],
        )
    )

    date_range = (
        f"{start_date or 'Beginning'} to "
        f"{end_date or 'Present'}"
    )

    elements.append(
        Paragraph(
            f"<b>Report period:</b> {date_range}",
            styles["Normal"],
        )
    )

    elements.append(Spacer(1, 20))

    # Summary statistics.
    elements.append(
        Paragraph(
            "<b>Ticket Summary</b>",
            styles["Heading2"],
        )
    )

    summary_data = [
        ["Metric", "Total"],
        ["Total Tickets", str(total_tickets)],
        ["Pending Tickets", str(pending_tickets)],
        ["In Progress Tickets", str(progress_tickets)],
        ["Resolved Tickets", str(resolved_tickets)],
        ["Resolution Rate", f"{resolution_rate}%"],
    ]

    summary_table = Table(
        summary_data,
        colWidths=[4.2 * inch, 2.0 * inch],
    )

    summary_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("PADDING", (0, 0), (-1, -1), 8),
            ("ALIGN", (1, 1), (1, -1), "CENTER"),
        ])
    )

    elements.append(summary_table)
    elements.append(Spacer(1, 20))

    # Priority distribution.
    elements.append(
        Paragraph(
            "<b>Priority Distribution</b>",
            styles["Heading2"],
        )
    )

    priority_table_data = [
        ["Priority", "Number of Tickets"]
    ]

    for item in priority_data:
        priority_table_data.append([
            escape(item["priority"]),
            str(item["total"]),
        ])

    if not priority_data:
        priority_table_data.append([
            "No data available",
            "0",
        ])

    priority_table = Table(
        priority_table_data,
        colWidths=[4.2 * inch, 2.0 * inch],
    )

    priority_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("PADDING", (0, 0), (-1, -1), 8),
            ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ])
    )

    elements.append(priority_table)
    elements.append(Spacer(1, 20))

    # Technician performance is visible to management roles only.
    if role in ["Manager", "Support Agent"]:

        elements.append(
            Paragraph(
                "<b>Technician Performance</b>",
                styles["Heading2"],
            )
        )

        technician_data = [
            [
                "Technician",
                "Assigned",
                "Resolved",
                "Pending",
                "In Progress",
            ]
        ]

        performance = tickets.filter(
            assigned_to__isnull=False
        ).values(
            "assigned_to__username"
        ).annotate(
            total=Count("id"),
            resolved=Count(
                "id",
                filter=Q(status="Resolved"),
            ),
            pending=Count(
                "id",
                filter=Q(status="Pending"),
            ),
            in_progress=Count(
                "id",
                filter=Q(status="In Progress"),
            ),
        ).order_by("-total")

        for technician in performance:
            technician_data.append([
                escape(technician["assigned_to__username"]),
                str(technician["total"]),
                str(technician["resolved"]),
                str(technician["pending"]),
                str(technician["in_progress"]),
            ])

        if not performance:
            technician_data.append([
                "No data available", "-", "-", "-", "-"
            ])

        technician_table = Table(
            technician_data,
            colWidths=[
                1.65 * inch,
                0.9 * inch,
                0.9 * inch,
                0.9 * inch,
                1.15 * inch,
            ],
            repeatRows=1,
        )

        technician_table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("PADDING", (0, 0), (-1, -1), 6),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ])
        )

        elements.append(technician_table)

    elements.append(Spacer(1, 25))

    elements.append(
        Paragraph(
            "Generated by Codinex Help Desk System",
            styles["Italic"],
        )
    )

    doc.build(elements)

    return response


@login_required
def notifications(request):
    """Show only notifications belonging to the logged-in user."""

    user_notifications = Notification.objects.filter(
        recipient=request.user
    ).select_related("ticket")

    unread_count = user_notifications.filter(is_read=False).count()

    return render(
        request,
        "support/notifications.html",
        {
            "user_notifications": user_notifications,
            "unread_count": unread_count,
        },
    )


@login_required
@require_POST
def mark_notification_read(request, pk):
    """Mark one of the user's notifications as read."""

    notification = get_object_or_404(
        Notification,
        pk=pk,
        recipient=request.user,
    )

    notification.is_read = True
    notification.save(update_fields=["is_read"])

    return redirect("notifications")


@login_required
@require_POST
def mark_all_notifications_read(request):
    """Mark all notifications belonging to the user as read."""

    Notification.objects.filter(
        recipient=request.user,
        is_read=False,
    ).update(is_read=True)

    messages.success(request, "All notifications marked as read.")

    return redirect("notifications")


@login_required
def open_notification(request, pk):
    """Open the ticket linked to a notification, if the user can access it."""

    notification = get_object_or_404(
        Notification,
        pk=pk,
        recipient=request.user,
    )

    notification.is_read = True
    notification.save(update_fields=["is_read"])

    if notification.ticket_id:
        ticket = get_visible_tickets(request.user).filter(
            pk=notification.ticket_id
        ).first()

        if ticket:
            return redirect("ticket_detail", pk=ticket.pk)

    messages.info(request, "The related ticket is no longer available.")
    return redirect("notifications")

def get_or_create_staff_group():
    """Get or create the main Codinex staff group."""

    conversation, created = ChatConversation.objects.get_or_create(
        conversation_key="codinex-staff-general",
        defaults={
            "conversation_type": "group",
            "name": "Codinex Staff",
        },
    )

    return conversation

def sync_staff_chat_members():
    """Ensure all eligible staff members belong to the staff group."""

    staff_group = get_or_create_staff_group()

    staff_users = User.objects.filter(
        is_active=True
    ).filter(
        models.Q(is_superuser=True) |
        models.Q(groups__name__in=[
            "Manager",
            "Support Agent",
            "Technician",
        ])
    ).distinct()

    for user in staff_users:
        ConversationParticipant.objects.get_or_create(
            conversation=staff_group,
            user=user,
        )

    return staff_group



@login_required
def chat_inbox(request):
    """Display all conversations available to a staff member."""

    if not is_staff_chat_user(request.user):
        return HttpResponseForbidden(
            "You do not have access to staff chat."
        )

    staff_group = sync_staff_chat_members()

    conversations = ChatConversation.objects.filter(
        participants=request.user
    ).prefetch_related(
        "participants",
        "chat_messages",
    ).distinct()

    staff_users = User.objects.filter(
        is_active=True
    ).filter(
        Q(is_superuser=True) |
        Q(groups__name__in=[
            "Manager",
            "Support Agent",
            "Technician",
        ])
    ).exclude(
        id=request.user.id
    ).distinct().order_by("username")

    return render(
        request,
        "support/chat_inbox.html",
        {
            "conversations": conversations,
            "staff_users": staff_users,
            "staff_group": staff_group,
        },
    )


@login_required
def chat_conversation(request, pk):
    """Display a conversation if the user is a participant."""

    if not is_staff_chat_user(request.user):
        return HttpResponseForbidden(
            "You do not have access to staff chat."
        )

    conversation = get_object_or_404(
        ChatConversation,
        pk=pk,
        participants=request.user,
    )

    membership = get_object_or_404(
        ConversationParticipant,
        conversation=conversation,
        user=request.user,
    )

    membership.last_read_at = timezone.now()
    membership.save(update_fields=["last_read_at"])

    chat_messages = conversation.chat_messages.select_related(
        "sender"
    ).all()

    other_participants = conversation.participants.exclude(
        id=request.user.id
    )

    return render(
        request,
        "support/chat_conversation.html",
        {
            "conversation": conversation,
            "chat_messages": chat_messages,
            "other_participants": other_participants,
        },
    )


@login_required
@require_POST
def start_private_chat(request, user_id):
    """Start or retrieve a private conversation with another staff member."""

    if not is_staff_chat_user(request.user):
        return HttpResponseForbidden(
            "You do not have access to staff chat."
        )

    other_user = get_object_or_404(
        User,
        pk=user_id,
        is_active=True,
    )

    if not is_staff_chat_user(other_user):
        return HttpResponseForbidden(
            "You can only chat with authorized staff members."
        )

    if other_user.id == request.user.id:
        return redirect("chat_inbox")

    first_id, second_id = sorted(
        [request.user.id, other_user.id]
    )

    conversation_key = f"direct-{first_id}-{second_id}"

    conversation, created = ChatConversation.objects.get_or_create(
        conversation_key=conversation_key,
        defaults={
            "conversation_type": "direct",
            "name": "",
        },
    )

    ConversationParticipant.objects.get_or_create(
        conversation=conversation,
        user=request.user,
    )

    ConversationParticipant.objects.get_or_create(
        conversation=conversation,
        user=other_user,
    )

    return redirect(
        "chat_conversation",
        pk=conversation.pk,
    )


@login_required
@require_POST
def send_chat_message(request, pk):
    """Send a message to a conversation the user belongs to."""

    if not is_staff_chat_user(request.user):
        return HttpResponseForbidden(
            "You do not have access to staff chat."
        )

    conversation = get_object_or_404(
        ChatConversation,
        pk=pk,
        participants=request.user,
    )

    content = request.POST.get("content", "").strip()

    if not content:
        return redirect(
            "chat_conversation",
            pk=conversation.pk,
        )

    if len(content) > 10000:
        return HttpResponseForbidden(
            "Message is too long."
        )

    ChatMessage.objects.create(
        conversation=conversation,
        sender=request.user,
        content=content,
    )

    conversation.save(update_fields=["updated_at"])

    return redirect(
        "chat_conversation",
        pk=conversation.pk,
    )



@login_required
def chat_widget_conversations(request):
    """Return conversations and unread counts for the chat popup."""

    if not is_staff_chat_user(request.user):
        return JsonResponse({"error": "Access denied."}, status=403)

    sync_staff_chat_members()

    conversations = ChatConversation.objects.filter(
        participants=request.user
    ).prefetch_related("participants", "chat_messages").distinct()

    results = []

    for conversation in conversations:
        membership = ConversationParticipant.objects.get(
            conversation=conversation,
            user=request.user,
        )

        unread_messages = ChatMessage.objects.filter(
            conversation=conversation
        ).exclude(sender=request.user)

        if membership.last_read_at:
            unread_messages = unread_messages.filter(
                created_at__gt=membership.last_read_at
            )

        last_message = conversation.chat_messages.order_by(
            "-created_at"
        ).first()

        if conversation.conversation_type == "group":
            title = conversation.name
        else:
            other_user = conversation.participants.exclude(
                id=request.user.id
            ).first()
            title = other_user.username if other_user else "Private Chat"

        results.append({
            "id": conversation.id,
            "title": title,
            "type": conversation.conversation_type,
            "unread": unread_messages.count(),
            "last_message": (
                last_message.content[:60] if last_message else "No messages yet"
            ),
        })

    return JsonResponse({"conversations": results})


@login_required
def chat_widget_messages(request, pk):
    """Return messages for a selected conversation."""

    if not is_staff_chat_user(request.user):
        return JsonResponse({"error": "Access denied."}, status=403)

    conversation = get_object_or_404(
        ChatConversation,
        pk=pk,
        participants=request.user,
    )

    membership = get_object_or_404(
        ConversationParticipant,
        conversation=conversation,
        user=request.user,
    )

    membership.last_read_at = timezone.now()
    membership.save(update_fields=["last_read_at"])

    messages = conversation.chat_messages.select_related(
        "sender"
    ).all()

    results = [
        {
            "id": message.id,
            "sender": message.sender.username,
            "content": message.content,
            "mine": message.sender_id == request.user.id,
            "created_at": timezone.localtime(
                message.created_at
            ).strftime("%H:%M"),
        }
        for message in messages
    ]

    return JsonResponse({
        "conversation_id": conversation.id,
        "messages": results,
    })


@login_required
@require_POST
def chat_widget_send(request, pk):
    """Send a message from the popup."""

    if not is_staff_chat_user(request.user):
        return JsonResponse({"error": "Access denied."}, status=403)

    conversation = get_object_or_404(
        ChatConversation,
        pk=pk,
        participants=request.user,
    )

    content = request.POST.get("content", "").strip()

    if not content:
        return JsonResponse(
            {"error": "Message cannot be empty."},
            status=400,
        )

    if len(content) > 10000:
        return JsonResponse(
            {"error": "Message is too long."},
            status=400,
        )

    message = ChatMessage.objects.create(
        conversation=conversation,
        sender=request.user,
        content=content,
    )

    conversation.save(update_fields=["updated_at"])

    return JsonResponse({
        "success": True,
        "message": {
            "id": message.id,
            "sender": message.sender.username,
            "content": message.content,
            "mine": True,
            "created_at": timezone.localtime(
                message.created_at
            ).strftime("%H:%M"),
        },
    })



