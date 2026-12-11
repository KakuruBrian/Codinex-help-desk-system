
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import Group

from .models import Ticket


User = get_user_model()


class RegistrationForm(UserCreationForm):
    """Form for registering new platform users."""

    first_name = forms.CharField(
        max_length=150,
        required=True,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Enter your first name",
                "autocomplete": "given-name",
            }
        ),
    )

    last_name = forms.CharField(
        max_length=150,
        required=True,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Enter your last name",
                "autocomplete": "family-name",
            }
        ),
    )

    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(
            attrs={
                "class": "form-control",
                "placeholder": "Enter your email address",
                "autocomplete": "email",
            }
        ),
    )

    class Meta:
        model = User
        fields = [
            "first_name",
            "last_name",
            "username",
            "email",
            "password1",
            "password2",
        ]

        widgets = {
            "username": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Choose a username",
                    "autocomplete": "username",
                }
            ),
        }

    def clean_email(self):
        email = self.cleaned_data["email"].strip()

        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "An account with this email address already exists."
            )

        return email

    def save(self, commit=True):
        user = super().save(commit=False)

        user.first_name = self.cleaned_data["first_name"]
        user.last_name = self.cleaned_data["last_name"]
        user.email = self.cleaned_data["email"]

        if commit:
            user.save()
            self.save_m2m()

            requester_group, _ = Group.objects.get_or_create(
                name="Requester"
            )
            user.groups.add(requester_group)

        return user


class TicketForm(forms.ModelForm):
    """Full ticket form for managers and support agents."""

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

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        technician_group = Group.objects.filter(
            name="Technician"
        ).first()

        if technician_group:
            self.fields["assigned_to"].queryset = (
                User.objects.filter(
                    groups=technician_group,
                    is_active=True,
                )
                .distinct()
                .order_by("username")
            )
        else:
            self.fields["assigned_to"].queryset = User.objects.none()

        self.fields["assigned_to"].required = False


class RequesterTicketForm(forms.ModelForm):
    """Ticket creation form for requesters."""

    class Meta:
        model = Ticket

        fields = [
            "client_name",
            "phone_number",
            "issue_title",
            "description",
            "priority",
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
        }


class TechnicianTicketUpdateForm(forms.ModelForm):
    """Restricted form for technicians updating assigned tickets."""

    class Meta:
        model = Ticket

        fields = ["status"]

        widgets = {
            "status": forms.Select(
                attrs={"class": "form-select"}
            ),
        }
