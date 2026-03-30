# Role-Based Access Control (RBAC) System
### RD Tech Innovation – Software Engineer Intern Assignment

---

## Table of Contents
1. [Architecture Overview](#architecture-overview)
2. [Project Structure](#project-structure)
3. [Setup Instructions](#setup-instructions)
4. [Database Schema](#database-schema)
5. [Source Code](#source-code)
   - [models.py](#modelspy)
   - [serializers.py](#serializerspy)
   - [views.py](#viewspy)
   - [urls.py](#urlspy)
   - [admin.py](#adminpy)
   - [settings.py](#settingspy)
   - [requirements.txt](#requirementstxt)
6. [API Reference](#api-reference)
7. [Assumptions](#assumptions)

---

## Architecture Overview

This system implements a **custom Role-Based Access Control (RBAC)** layer on top of Django's authentication system. The design follows a three-tier principal hierarchy:

```
User  ──(M2M)──►  Role  ──(M2M)──►  Permission
```

**Key Design Decisions:**

- **Custom User model** extending `AbstractUser` — email is the login identifier. Swapping auth early avoids painful migrations later.
- **Separation of Role and Permission** — a Permission is a single atomic capability (e.g., `invoice:create`). A Role groups permissions (e.g., `Accountant`). Users get roles, not permissions directly. This is standard RBAC (NIST model).
- **Codename-based permission checks** — permissions are identified by a machine-readable `codename` (e.g., `user:delete`) rather than a display name, making programmatic checks clean and refactor-safe.
- **JWT Authentication** — stateless, production-grade auth via `djangorestframework-simplejwt`.
- **ViewSets + Routers** — DRF's `ModelViewSet` gives full CRUD with minimal boilerplate. Custom `@action` decorators handle the non-standard `check_permission` and `assign_role` endpoints.

---

## Project Structure

```
rbac_project/
│
├── manage.py
├── requirements.txt
├── .env.example
│
├── rbac_project/               # Django project config
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
│
└── rbac/                       # Core RBAC application
    ├── __init__.py
    ├── admin.py
    ├── models.py
    ├── serializers.py
    ├── views.py
    ├── urls.py
    └── migrations/
        └── __init__.py
```

---

## Setup Instructions

### Prerequisites
- Python 3.10+
- pip

### 1. Clone & create virtual environment

```bash
git clone https://github.com/YOUR_USERNAME/rbac-system.git
cd rbac-system

python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment

```bash
cp .env.example .env
# Edit .env and set your SECRET_KEY and DB settings
```

`.env.example`:
```env
SECRET_KEY=your-secret-key-here-change-in-production
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost
```

### 4. Apply migrations & create superuser

```bash
python manage.py makemigrations rbac
python manage.py migrate
python manage.py createsuperuser
```

### 5. (Optional) Load sample data

```bash
python manage.py shell < seed_data.py
```

### 6. Run the server

```bash
python manage.py runserver
```

API is now live at `http://127.0.0.1:8000/api/`

### 7. Obtain a JWT token

```bash
curl -X POST http://127.0.0.1:8000/api/token/ \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@example.com", "password": "yourpassword"}'
```

Use the returned `access` token as `Authorization: Bearer <token>` on all subsequent requests.

---

## Database Schema

```
┌─────────────────────────────┐
│           User              │
│─────────────────────────────│
│ id           (PK)           │
│ username     (unique)       │
│ email        (unique, login)│
│ password                    │
│ is_active                   │
│ date_joined                 │
└───────────────┬─────────────┘
                │ M2M (user_roles)
                ▼
┌─────────────────────────────┐
│           Role              │
│─────────────────────────────│
│ id           (PK)           │
│ name         (unique)       │
│ description                 │
│ created_at                  │
│ updated_at                  │
└───────────────┬─────────────┘
                │ M2M (role_permissions)
                ▼
┌─────────────────────────────┐
│        Permission           │
│─────────────────────────────│
│ id           (PK)           │
│ name         (unique)       │
│ codename     (unique)       │
│ description                 │
│ created_at                  │
│ updated_at                  │
└─────────────────────────────┘
```

**Junction Tables (auto-created by Django):**
- `rbac_user_roles` — User ↔ Role
- `rbac_role_permissions` — Role ↔ Permission

---

## Source Code

---

### `models.py`

```python
"""
rbac/models.py

Core data models for the RBAC system.
Three entities: Permission, Role, User.
"""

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
```

---

### `serializers.py`

```python
"""
rbac/serializers.py

Serializers handle validation and data shaping for the API layer.
"""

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
```

---

### `views.py`

```python
"""
rbac/views.py

ViewSets for Permission, Role, and User resources.
Custom @action methods handle role assignment and permission checks.
"""

from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.response import Response

from .models import Permission, Role, User
from .serializers import (
    AssignRolesSerializer,
    PermissionSerializer,
    RoleSerializer,
    UserSerializer,
)


class PermissionViewSet(viewsets.ModelViewSet):
    """
    Full CRUD for Permission objects.

    Only admin users may create / modify / delete permissions.
    Any authenticated user may list/retrieve.

    Endpoints (auto-generated by router):
        GET     /api/permissions/
        POST    /api/permissions/
        GET     /api/permissions/{id}/
        PUT     /api/permissions/{id}/
        PATCH   /api/permissions/{id}/
        DELETE  /api/permissions/{id}/
    """

    queryset = Permission.objects.all()
    serializer_class = PermissionSerializer

    def get_permissions(self):
        """Read operations are open to authenticated users; writes require admin."""
        if self.action in ("list", "retrieve"):
            return [IsAuthenticated()]
        return [IsAdminUser()]


class RoleViewSet(viewsets.ModelViewSet):
    """
    Full CRUD for Role objects.

    Endpoints:
        GET     /api/roles/
        POST    /api/roles/
        GET     /api/roles/{id}/
        PUT     /api/roles/{id}/
        PATCH   /api/roles/{id}/
        DELETE  /api/roles/{id}/
    """

    queryset = Role.objects.prefetch_related("permissions").all()
    serializer_class = RoleSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsAuthenticated()]
        return [IsAdminUser()]


class UserViewSet(viewsets.ModelViewSet):
    """
    Full CRUD for User objects plus two custom actions:
      - assign_roles   → replace the user's role set
      - check_permission → query whether a user can do something

    Endpoints:
        GET     /api/users/
        POST    /api/users/
        GET     /api/users/{id}/
        PUT     /api/users/{id}/
        PATCH   /api/users/{id}/
        DELETE  /api/users/{id}/
        PATCH   /api/users/{id}/assign_roles/
        GET     /api/users/{id}/check_permission/?codename=<codename>
    """

    queryset = User.objects.prefetch_related("roles__permissions").all()
    serializer_class = UserSerializer

    def get_permissions(self):
        # Allow anyone to register (create). Everything else needs auth.
        if self.action == "create":
            return []
        if self.action in ("destroy", "assign_roles"):
            return [IsAdminUser()]
        return [IsAuthenticated()]

    # ------------------------------------------------------------------
    # Custom action: Assign roles to a user
    # ------------------------------------------------------------------

    @action(detail=True, methods=["patch"], url_path="assign_roles")
    def assign_roles(self, request, pk=None):
        """
        PATCH /api/users/{id}/assign_roles/

        Body:
            { "role_ids": [1, 2, 3] }

        Replaces the user's current role set entirely with the provided IDs.
        Send an empty list to strip all roles.
        """
        user = self.get_object()
        serializer = AssignRolesSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        roles = serializer.validated_data["role_ids"]
        user.roles.set(roles)

        return Response(
            {
                "detail": f"Roles updated for user '{user.email}'.",
                "assigned_roles": [{"id": r.id, "name": r.name} for r in user.roles.all()],
            },
            status=status.HTTP_200_OK,
        )

    # ------------------------------------------------------------------
    # Custom action: Check if a user has a given permission
    # ------------------------------------------------------------------

    @action(detail=True, methods=["get"], url_path="check_permission")
    def check_permission(self, request, pk=None):
        """
        GET /api/users/{id}/check_permission/?codename=invoice:create

        Returns whether the target user holds a permission with the
        given codename, plus which roles granted it.

        Query param:
            codename  (required) — permission codename to check

        Response:
            {
                "user_id": 3,
                "email": "alice@example.com",
                "codename": "invoice:create",
                "has_permission": true,
                "matched_roles": ["Accountant", "Manager"]
            }
        """
        user = self.get_object()
        codename = request.query_params.get("codename", "").strip()

        if not codename:
            return Response(
                {"detail": "Query parameter 'codename' is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Find which of the user's roles grant this permission
        matched_roles = user.roles.filter(
            permissions__codename=codename
        ).values_list("name", flat=True)

        return Response(
            {
                "user_id": user.id,
                "email": user.email,
                "codename": codename,
                "has_permission": matched_roles.exists(),
                "matched_roles": list(matched_roles),
            },
            status=status.HTTP_200_OK,
        )
```

---

### `urls.py`

```python
"""
rbac/urls.py

Registers all ViewSets with a DRF DefaultRouter.
The router auto-generates standard REST routes plus our @action routes.
"""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import PermissionViewSet, RoleViewSet, UserViewSet

router = DefaultRouter()
router.register(r"permissions", PermissionViewSet, basename="permission")
router.register(r"roles", RoleViewSet, basename="role")
router.register(r"users", UserViewSet, basename="user")

urlpatterns = [
    path("", include(router.urls)),
]
```

---

### `rbac_project/urls.py`

```python
"""
rbac_project/urls.py — Root URL configuration.
"""

from django.contrib import admin
from django.urls import include, path
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)

urlpatterns = [
    path("admin/", admin.site.urls),

    # JWT authentication endpoints
    path("api/token/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("api/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),

    # RBAC API
    path("api/", include("rbac.urls")),
]
```

---

### `admin.py`

```python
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
```

---

### `settings.py`

```python
"""
rbac_project/settings.py

Django project settings with JWT auth configuration.
Sensitive values are read from environment variables via python-decouple.
"""

from pathlib import Path
from datetime import timedelta
from decouple import config

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = config("SECRET_KEY", default="change-me-in-production")
DEBUG = config("DEBUG", default=True, cast=bool)
ALLOWED_HOSTS = config("ALLOWED_HOSTS", default="127.0.0.1,localhost").split(",")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third-party
    "rest_framework",
    "rest_framework_simplejwt",
    # Local
    "rbac",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "rbac_project.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "rbac_project.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

# Tell Django to use our custom User model
AUTH_USER_MODEL = "rbac.User"

# -----------------------------------------------------------------------
# Django REST Framework
# -----------------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
}

# -----------------------------------------------------------------------
# Simple JWT
# -----------------------------------------------------------------------
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(hours=1),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "AUTH_HEADER_TYPES": ("Bearer",),
}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
```

---

### `requirements.txt`

```
Django==5.0.6
djangorestframework==3.15.1
djangorestframework-simplejwt==5.3.1
python-decouple==3.8
```

---

### `seed_data.py` (Optional – Demo Data)

```python
"""
seed_data.py

Run with: python manage.py shell < seed_data.py
Creates sample permissions, roles, and a test user to demonstrate the system.
"""

from rbac.models import Permission, Role, User

# ── Permissions ──────────────────────────────────────────────────────────────
perms = [
    ("View Users",    "user:view",    "Can view user list"),
    ("Create User",   "user:create",  "Can create new users"),
    ("Delete User",   "user:delete",  "Can delete users"),
    ("View Invoices", "invoice:view", "Can view invoices"),
    ("Create Invoice","invoice:create","Can create invoices"),
    ("Approve Invoice","invoice:approve","Can approve invoices"),
]

perm_objects = {}
for name, codename, desc in perms:
    p, _ = Permission.objects.get_or_create(
        codename=codename,
        defaults={"name": name, "description": desc}
    )
    perm_objects[codename] = p
    print(f"  Permission: {p}")

# ── Roles ─────────────────────────────────────────────────────────────────────
admin_role, _ = Role.objects.get_or_create(
    name="Admin",
    defaults={"description": "Full system access"}
)
admin_role.permissions.set(perm_objects.values())

accountant_role, _ = Role.objects.get_or_create(
    name="Accountant",
    defaults={"description": "Invoice management"}
)
accountant_role.permissions.set([
    perm_objects["invoice:view"],
    perm_objects["invoice:create"],
    perm_objects["invoice:approve"],
])

viewer_role, _ = Role.objects.get_or_create(
    name="Viewer",
    defaults={"description": "Read-only access"}
)
viewer_role.permissions.set([
    perm_objects["user:view"],
    perm_objects["invoice:view"],
])

print(f"\n  Roles created: Admin, Accountant, Viewer")

# ── Test User ─────────────────────────────────────────────────────────────────
if not User.objects.filter(email="alice@example.com").exists():
    alice = User.objects.create_user(
        username="alice",
        email="alice@example.com",
        password="testpass123",
    )
    alice.roles.set([accountant_role])
    print(f"\n  User created: alice@example.com  (role: Accountant)")
    print("  Test: GET /api/users/{alice.id}/check_permission/?codename=invoice:create")

print("\nSeed complete.")
```

---

## API Reference

### Authentication

All endpoints (except `POST /api/users/` registration and token routes) require:
```
Authorization: Bearer <access_token>
```

### Token Endpoints

| Method | URL | Description |
|--------|-----|-------------|
| POST | `/api/token/` | Obtain JWT token pair |
| POST | `/api/token/refresh/` | Refresh access token |

**Login request:**
```json
POST /api/token/
{
  "email": "admin@example.com",
  "password": "yourpassword"
}
```

---

### Permissions API

| Method | URL | Auth | Description |
|--------|-----|------|-------------|
| GET    | `/api/permissions/`      | Any auth user | List all permissions |
| POST   | `/api/permissions/`      | Admin only    | Create permission |
| GET    | `/api/permissions/{id}/` | Any auth user | Get single permission |
| PUT    | `/api/permissions/{id}/` | Admin only    | Full update |
| PATCH  | `/api/permissions/{id}/` | Admin only    | Partial update |
| DELETE | `/api/permissions/{id}/` | Admin only    | Delete permission |

**Create Permission:**
```json
POST /api/permissions/
{
  "name": "Create Invoice",
  "codename": "invoice:create",
  "description": "Allows creation of new invoices"
}
```

**Response:**
```json
{
  "id": 1,
  "name": "Create Invoice",
  "codename": "invoice:create",
  "description": "Allows creation of new invoices",
  "created_at": "2024-01-15T10:30:00Z",
  "updated_at": "2024-01-15T10:30:00Z"
}
```

---

### Roles API

| Method | URL | Auth | Description |
|--------|-----|------|-------------|
| GET    | `/api/roles/`      | Any auth user | List all roles |
| POST   | `/api/roles/`      | Admin only    | Create role |
| GET    | `/api/roles/{id}/` | Any auth user | Get single role |
| PUT    | `/api/roles/{id}/` | Admin only    | Full update |
| PATCH  | `/api/roles/{id}/` | Admin only    | Partial update |
| DELETE | `/api/roles/{id}/` | Admin only    | Delete role |

**Create Role with permissions:**
```json
POST /api/roles/
{
  "name": "Accountant",
  "description": "Manages invoices",
  "permission_ids": [1, 2, 3]
}
```

**Response (permissions are nested objects on read):**
```json
{
  "id": 2,
  "name": "Accountant",
  "description": "Manages invoices",
  "permissions": [
    { "id": 1, "name": "View Invoices", "codename": "invoice:view", ... },
    { "id": 2, "name": "Create Invoice", "codename": "invoice:create", ... }
  ],
  "created_at": "2024-01-15T10:35:00Z",
  "updated_at": "2024-01-15T10:35:00Z"
}
```

---

### Users API

| Method | URL | Auth | Description |
|--------|-----|------|-------------|
| GET    | `/api/users/`      | Any auth user | List all users |
| POST   | `/api/users/`      | Public        | Register new user |
| GET    | `/api/users/{id}/` | Any auth user | Get single user |
| PUT    | `/api/users/{id}/` | Any auth user | Full update |
| PATCH  | `/api/users/{id}/` | Any auth user | Partial update |
| DELETE | `/api/users/{id}/` | Admin only    | Delete user |
| PATCH  | `/api/users/{id}/assign_roles/`        | Admin only    | Set user's roles |
| GET    | `/api/users/{id}/check_permission/`    | Any auth user | Check permission |

**Register User:**
```json
POST /api/users/
{
  "username": "alice",
  "email": "alice@example.com",
  "password": "securepass123",
  "role_ids": [2]
}
```

**Assign Roles:**
```json
PATCH /api/users/3/assign_roles/
{
  "role_ids": [1, 2]
}
```

**Response:**
```json
{
  "detail": "Roles updated for user 'alice@example.com'.",
  "assigned_roles": [
    { "id": 1, "name": "Admin" },
    { "id": 2, "name": "Accountant" }
  ]
}
```

**Check Permission:**
```
GET /api/users/3/check_permission/?codename=invoice:create
```

**Response (has permission):**
```json
{
  "user_id": 3,
  "email": "alice@example.com",
  "codename": "invoice:create",
  "has_permission": true,
  "matched_roles": ["Accountant", "Admin"]
}
```

**Response (no permission):**
```json
{
  "user_id": 4,
  "email": "bob@example.com",
  "codename": "invoice:create",
  "has_permission": false,
  "matched_roles": []
}
```

---

## Assumptions

1. **Custom Permission model** — Django's built-in `Permission` model is tightly coupled to `ContentType` (the ORM model system). Since this is a standalone RBAC system, a custom `Permission` model gives full control over codename format, descriptions, and API representation.

2. **Email-based login** — A common production convention; email is unique by nature unlike usernames. `username` is retained for Django admin compatibility.

3. **SQLite for development** — Trivial to swap for PostgreSQL in production by changing the `DATABASES` setting in `settings.py`. No code changes needed.

4. **Role assignment replaces, not appends** — `PATCH /assign_roles/` calls `user.roles.set(...)`, which replaces the entire role set. This is intentional; it makes the operation idempotent and predictable. Append-only behavior would require a separate `add_role` endpoint.

5. **Admin-only writes** — Creating/editing permissions and roles is restricted to `is_staff` users to prevent privilege escalation. In production, a finer-grained `IsAdminUser`-equivalent custom permission class would be appropriate.

6. **No direct user-permission assignment** — Permissions are only granted via roles, not directly on users. This is the clean RBAC model. If `user:permission` direct assignment is needed later, it can be layered on top.

7. **JWT expiry** — Access tokens expire in 1 hour; refresh tokens in 7 days. These are configurable via `SIMPLE_JWT` in `settings.py`.
