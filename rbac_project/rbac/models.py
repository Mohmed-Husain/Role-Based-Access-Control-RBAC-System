from django.contrib.auth.models import AbstractUser
from django.db import models


class Permission(models.Model):
    """
    An atomic capability in the system.

    Example: name="Create Invoice", codename="invoice:create"
    Codenames follow the pattern <resource>:<action> for clarity.
    """

    name = models.CharField(max_length=100, unique=True)
    codename = models.CharField(
        max_length=100,
        unique=True,
        help_text="Machine-readable identifier, e.g. 'invoice:create'",
    )
    description = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["codename"]

    def __str__(self):
        return f"{self.name} ({self.codename})"


class Role(models.Model):
    """
    A named collection of permissions.

    Users are assigned roles; they inherit all permissions that
    role contains. A user can hold multiple roles.
    """

    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, default="")
    permissions = models.ManyToManyField(
        Permission,
        blank=True,
        related_name="roles",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class User(AbstractUser):
    """
    Custom user model. Email is the login field.

    Extends AbstractUser to keep all of Django's built-in
    auth machinery while adding the RBAC roles relationship.
    """

    email = models.EmailField(unique=True)
    roles = models.ManyToManyField(
        Role,
        blank=True,
        related_name="users",
    )

    USERNAME_FIELD = "email"
    # username is still required for Django admin compatibility
    REQUIRED_FIELDS = ["username"]

    class Meta:
        ordering = ["email"]

    def __str__(self):
        return self.email

    # ------------------------------------------------------------------
    # Permission helpers
    # ------------------------------------------------------------------

    def has_rbac_permission(self, codename: str) -> bool:
        """
        Return True if this user holds any role that contains
        a permission with the given codename.

        Uses a single DB query with JOINs — no Python loops.
        """
        return self.roles.filter(
            permissions__codename=codename
        ).exists()

    def get_all_permissions_qs(self):
        """
        Return a QuerySet of all Permission objects this user has
        via any of their roles (deduplicated).
        """
        return Permission.objects.filter(
            roles__users=self
        ).distinct()
