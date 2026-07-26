from django import forms

from .models import Ticket


class TicketForm(forms.ModelForm):
    """Form for creating and updating support tickets."""

    class Meta:
        model = Ticket

        fields = [
            "client_name",
            "phone_number",
            "issue_title",
            "description",
            "priority",
            "assigned_to",
            "status",
        ]

        widgets = {
            "client_name": forms.TextInput(
                attrs={"class": "form-control"}
            ),
            "phone_number": forms.TextInput(
                attrs={"class": "form-control"}
            ),
            "issue_title": forms.TextInput(
                attrs={"class": "form-control"}
            ),
            "description": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 4,
                }
            ),
            "priority": forms.Select(
                attrs={"class": "form-select"}
            ),
            "assigned_to": forms.Select(
                attrs={"class": "form-select"}
            ),
            "status": forms.Select(
                attrs={"class": "form-select"}
            ),
        }