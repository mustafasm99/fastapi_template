# ⚡ FastAPI Template

A production-ready FastAPI backend to start new projects from. It is the core of
[student-ai](https://github.com/mustafasm99/student-ai), extracted back into a template: async
SQLModel, real authentication, per-user data isolation, migrations, tests, Docker and CI.

## ✨ What you get

- **Async all the way**: SQLAlchemy 2 / SQLModel with `aiosqlite` (default) or PostgreSQL (`asyncpg`), one session per request.
- **Authentication that is safe by default**
  - argon2id password hashes, constant-time sign-in (no "user exists" timing leak)
  - opaque session tokens, stored **hashed**, in an HttpOnly cookie for browsers or `Authorization: Bearer` for mobile/scripts
  - list devices, sign a device out, password change signs other devices out
  - sign-in rate limiting, CSRF origin check on writes, `ADMIN_EMAILS` for the first admins
- **`BaseController` / `OwnedController`**: generic CRUD and pagination; `OwnedController` scopes every query to the signed-in user, so one user can never read or change another's rows (they get 404).
- **`BaseRouter`**: one class per resource, routes listed in one place.
- **Safe errors**: every error is `{"detail": ...}`; validation errors never echo the input (passwords), unhandled errors never leak SQL.
- **Alembic migrations**, applied automatically on startup (`AUTO_MIGRATE`).
- **Health checks**: `/health` (liveness) and `/health/ready` (database reachable + migration version).
- **Logging**: console + rotating `logs/app.log` and `logs/error.log`; request lines without bodies, cookies or secrets.
- **Settings** validated with pydantic-settings; production refuses to start with a weak `SECRET_KEY`, insecure cookies or `*` CORS.
- **Tests** (pytest + httpx, a fresh database per test), **ruff**, **Dockerfile** (non-root, healthcheck), **docker-compose** with PostgreSQL, **GitHub Actions** CI.

## 📁 Structure

```
backend/
├── app/
│   ├── main.py                 # app, middleware, lifespan (auto-migrate)
│   ├── core/
│   │   ├── settings.py         # all configuration (.env)
│   │   ├── security.py         # passwords, sessions, CurrentUser / AdminUser, CSRF, rate limit
│   │   └── errors.py           # AppError, NotFoundError, ... and the error handlers
│   ├── db/                     # engine, per-request session (DBSession), migrations runner
│   ├── models/                 # SQLModel tables (import new ones in models/__init__.py)
│   ├── schemas/                # request / response models
│   ├── controller/             # business logic (BaseController, OwnedController, ...)
│   ├── endpoints/              # routers (BaseRouter, auth, items, health)
│   └── logger/
├── alembic/                    # migrations
├── tests/
├── Dockerfile
├── requirements.txt / requirements-dev.txt
└── .env.example
```

## 🚀 Quick start

Python 3.12+.

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows;  source .venv/bin/activate elsewhere
pip install -r requirements-dev.txt
cp .env.example .env            # adjust if needed; the defaults work for local SQLite
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs. The database (`backend/data/app.db`) and its tables are created on first start.

With Docker and PostgreSQL instead:

```bash
docker compose up --build
```

## 🔐 Using the auth

| Method | Path | |
|---|---|---|
| POST | `/api/v1/auth/sign-up` | create an account, sets the session cookie |
| POST | `/api/v1/auth/sign-in` | sets the session cookie (browsers) |
| POST | `/api/v1/auth/token` | returns `{token}` for `Authorization: Bearer` (mobile, scripts) |
| POST | `/api/v1/auth/sign-out` | ends this session |
| GET | `/api/v1/auth/me` | the signed-in user |
| POST | `/api/v1/auth/me/password` | change password, signs out other devices |
| GET / DELETE | `/api/v1/auth/sessions[/{id}]` | list devices / sign one out |

Protect a route by asking for the user:

```python
from app.core.security import AdminUser, CurrentUser

async def my_route(user: CurrentUser): ...     # 401 if signed out
async def admin_route(user: AdminUser): ...    # 403 if not an admin
```

A browser frontend on another origin must be listed in `CORS_ORIGINS` and send requests with `credentials: "include"`.

## 🧩 Adding a resource

`items` is the worked example; copy its five files:

1. **Model**: `app/models/item_model.py`. Inherit `OwnedModel` for per-user data (adds `owner_id`) or `DbBaseModel` for global data. Import it in `app/models/__init__.py`.
2. **Schemas**: `app/schemas/item.py` (`ItemCreate`, `ItemPatch`, `ItemOut`). Never expose the table model directly as input.
3. **Controller**: `app/controller/item_controller.py`

   ```python
   class ItemController(OwnedController[Item]):
       entity = "item"
       def __init__(self, session, user):
           super().__init__(Item, session, user)
   ```

   Inherited: `get`, `require` (404 if missing / not yours), `create`, `update`, `delete`, `read(page, per_page, *conditions)`. Put your business logic here as extra methods.
4. **Router**: `app/endpoints/items_router.py`, then include it in `app/endpoints/main.py`.
5. **Migration**:

   ```bash
   alembic revision --autogenerate -m "add items"
   alembic upgrade head        # or just restart the API
   ```

6. **Test**: `tests/test_items.py`. Use the `client` / `other` fixtures (two signed-in users) to check isolation.

## 🧪 Checks

```bash
cd backend
pytest -q
ruff check . && ruff format --check .
```

CI runs the same on every push and pull request, then builds the Docker image.

## ⚙️ Configuration

Everything is in `backend/.env` (see `.env.example`). For production at minimum:

```
PROJECT_STATUS=production
SECRET_KEY=<python -c "import secrets; print(secrets.token_urlsafe(48))">
SESSION_COOKIE_SECURE=true
CORS_ORIGINS=https://your-frontend.example
DATABASE_URL=postgresql://user:password@host:5432/db
```

Never commit `.env`.

## 📄 License

MIT

## 👨‍💻 Author

**Mustafa Saad**
GitHub: [@mustafasm99](https://github.com/mustafasm99)
LinkedIn: [Mustafa Saad](https://www.linkedin.com/in/mustafa-saad-5b154b109/)
