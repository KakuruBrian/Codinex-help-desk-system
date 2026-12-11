
from django.apps import AppConfig
from django.db.models.signals import post_migrate


def create_user_roles(sender, **kwargs):
    """
    Create the default user groups after database migrations.
    """

    from django.contrib.auth.models import Group

    roles = [
        "Manager",
        "Support Agent",
        "Technician",
        "Requester",
    ]

    for role_name in roles:
        Group.objects.get_or_create(name=role_name)


class SupportConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "support"

    def ready(self):
        post_migrate.connect(
            create_user_roles,
            sender=self,
            dispatch_uid="support.create_user_roles",
        )
