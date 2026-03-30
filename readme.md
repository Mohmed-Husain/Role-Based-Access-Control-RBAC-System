# Role-Based Access Control (RBAC) System
### RD Tech Innovation – Software Engineer Intern Assignment

---

## Table of Contents
1. [Architecture Overview](#architecture-overview)
2. [Project Structure](#project-structure)
3. [Setup Instructions](#setup-instructions)
4. [Database Schema](#database-schema)
5. [API Reference](#api-reference)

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

DATABASE_URL=""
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

{
  "name": "View Invoice",
  "codename": "invoice:view",
  "description": "Can view invoices"
}


{
  "name": "Delete User",
  "codename": "user:delete",
  "description": "Can delete users"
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
  "permission_ids": [1, 2]
}

POST /api/roles/
{
  "name": "Admin",
  "description": "Full access",
  "permission_ids": [1, 2, 3]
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
  "password": "testpass123"
}

POST /api/users/
{
  "username": "bob",
  "email": "bob@example.com",
  "password": "testpass123"
}
```

**Assign Roles:**
```json
PATCH /api/users/2/assign_roles/
{
  "role_ids": [1]
}

PATCH /api/users/1/assign_roles/
{
  "role_ids": [2]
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

