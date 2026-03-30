"""
rbac/admin.py

Registers models with Django admin for easy data inspection
and manual management during development.
"""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import Permission, Role, User


@admin.register(Permission)
class PermissionAdmin(admin.ModelAdmin):
    list_display = ["name", "codename", "description", "created_at"]
    search_fields = ["name", "codename"]
    ordering = ["codename"]


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ["name", "description", "permission_count", "created_at"]
    search_fields = ["name"]
    filter_horizontal = ["permissions"]

    def permission_count(self, obj):
        return obj.permissions.count()
    permission_count.short_description = "# Permissions"


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ["email", "username", "is_staff", "is_active", "role_list"]
    search_fields = ["email", "username"]
    filter_horizontal = ["roles", "groups", "user_permissions"]

    # Add 'roles' to the fieldsets from BaseUserAdmin
    fieldsets = BaseUserAdmin.fieldsets + (
        ("RBAC Roles", {"fields": ("roles",)}),
    )

    def role_list(self, obj):
        return ", ".join(r.name for r in obj.roles.all()) or "—"
    role_list.short_description = "Roles"
