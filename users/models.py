from django.contrib.auth.models import AbstractUser, Group, Permission
from django.db import models


class User(AbstractUser):
    # Reuse the existing auth tables, IDs, password hashes and admin history.
    groups = models.ManyToManyField(
        Group, blank=True, related_name="user_set",
        related_query_name="user", db_table="auth_user_groups",
        verbose_name="группы",
        help_text="Права пользователя определяются также его группами.",
    )
    user_permissions = models.ManyToManyField(
        Permission, blank=True, related_name="user_set",
        related_query_name="user", db_table="auth_user_user_permissions",
        verbose_name="права пользователя",
        help_text="Индивидуальные разрешения пользователя.",
    )

    class Meta(AbstractUser.Meta):
        db_table = "auth_user"
        swappable = "AUTH_USER_MODEL"

    @property
    def name(self):
        return self.first_name or self.username
