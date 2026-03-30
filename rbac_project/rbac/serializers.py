from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import Permission, Role, User


# ---------------------------------------------------------------------------
# Permission
# ---------------------------------------------------------------------------

class PermissionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Permission
        fields = ["id", "name", "codename", "description", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


# ---------------------------------------------------------------------------
# Role
# ---------------------------------------------------------------------------

class RoleSerializer(serializers.ModelSerializer):
    """Full role representation including nested permissions."""

    permissions = PermissionSerializer(many=True, read_only=True)
    permission_ids = serializers.PrimaryKeyRelatedField(
        queryset=Permission.objects.all(),
        many=True,
        write_only=True,
        source="permissions",
        required=False,
    )

    class Meta:
        model = Role
        fields = [
            "id", "name", "description",
            "permissions",      # read  – nested objects
            "permission_ids",   # write – list of IDs
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class RoleMinimalSerializer(serializers.ModelSerializer):
    """Lightweight role view used inside User responses."""

    class Meta:
        model = Role
        fields = ["id", "name"]


# ---------------------------------------------------------------------------
# User
# ---------------------------------------------------------------------------

class UserSerializer(serializers.ModelSerializer):
    """
    Read/write user serializer.
    On write, accepts role_ids (list of PKs).
    On read, returns nested role objects.
    """

    roles = RoleMinimalSerializer(many=True, read_only=True)
    role_ids = serializers.PrimaryKeyRelatedField(
        queryset=Role.objects.all(),
        many=True,
        write_only=True,
        source="roles",
        required=False,
    )
    password = serializers.CharField(
        write_only=True,
        required=True,
        validators=[validate_password],
    )

    class Meta:
        model = User
        fields = [
            "id", "username", "email", "password",
            "roles",      # read
            "role_ids",   # write
            "is_active", "date_joined",
        ]
        read_only_fields = ["id", "date_joined"]

    def create(self, validated_data):
        roles = validated_data.pop("roles", [])
        password = validated_data.pop("password")
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        if roles:
            user.roles.set(roles)
        return user

    def update(self, instance, validated_data):
        roles = validated_data.pop("roles", None)
        password = validated_data.pop("password", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        if password:
            instance.set_password(password)
        instance.save()
        if roles is not None:
            instance.roles.set(roles)
        return instance


# ---------------------------------------------------------------------------
# Dedicated request/response bodies for custom actions
# ---------------------------------------------------------------------------

class AssignRolesSerializer(serializers.Serializer):
    """Request body for PATCH /users/{id}/assign_roles/"""

    role_ids = serializers.PrimaryKeyRelatedField(
        queryset=Role.objects.all(),
        many=True,
    )


class CheckPermissionSerializer(serializers.Serializer):
    """Request body for GET /users/{id}/check_permission/?codename=..."""

    codename = serializers.CharField(max_length=100)


class PermissionCheckResponseSerializer(serializers.Serializer):
    """Response shape for the permission check endpoint."""

    user_id = serializers.IntegerField()
    email = serializers.EmailField()
    codename = serializers.CharField()
    has_permission = serializers.BooleanField()
    matched_roles = serializers.ListField(child=serializers.CharField())
