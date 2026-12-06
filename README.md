# Jyaswa Backend

Jyaswa is Newari word which means person who knows how to work. Jyaswa is a Flask-based REST API for a business listing and web portal platform. It includes user authentication, business listings and categories, locations and geohashes, blog content, reports, device registration, push notifications, package management, and Stripe payments.

The application is served by Uvicorn through an ASGI middleware and can use Celery with Redis for background jobs and scheduled tasks.

## Tech Stack

- Python 3.12+ (development Docker image: Python 3.13)
- Flask 3
- Flask-SQLAlchemy and PostgreSQL
- Flask-Migrate / Alembic
- Flask-JWT-Extended
- Celery and Redis
- Hypercorn / Uvicorn ASGI server
- Stripe
- Firebase Cloud Messaging
- SendGrid SMTP
- DigitalOcean Spaces / S3-compatible object storage
- MongoDB support
- Docker and Docker Compose

## Features

- User registration, login, password reset, OTP verification, and Google authentication
- Admin user management and package management
- Business listings, categories, tags, images, and view tracking
- Geographic locations and geohash-based radius queries
- Blog posts, comments, FAQs, tips, legal advice, and events
- User and listing reports
- Device registration and push notifications
- Stripe checkout and webhook handling
- Celery tasks for account activation and temporary credential cleanup

## Project Structure

```text
app/
  blog/               Blog, comments, FAQ, events, tips, and legal advice
  business_listing/   Listings, categories, tags, images, and view counts
  device/             Device registration
  fcm/                Firebase notification helpers
  location/           Location and geohash support
  report/             User and content reporting
  shared/             Database, configuration, mail, storage, JWT, and utilities
  stripe_payment/     Stripe routes and webhook integration
  tasks/              Celery application and background tasks
  user/               Users, admins, ratings, authentication, and packages
main.py               Application and ASGI entry point
pyproject.toml        Python and Poetry dependencies
docker-compose.yml    API, Redis, Celery worker, and Celery Beat services
```

## Prerequisites

### Local Python setup

- Python 3.12 or newer
- Poetry
- PostgreSQL
- Redis
- Optional: SendGrid, Firebase, Stripe, MongoDB, and DigitalOcean Spaces credentials

### Docker setup

- Docker
- Docker Compose

## Environment Configuration

Create a `.env` file in the project root. The application loads environment variables automatically through `python-dotenv`.

```dotenv
# Database
SQLALCHEMY_DATABASE_URI=postgresql://postgres:password@localhost:5432/jyaswa

# Authentication
JWT_SECRET_KEY=replace-with-a-long-random-secret
JWT_KEY=replace-with-an-other-long-random-secret

# Celery and Redis
CELERY_BROKER_URL=redis://redis:6379/0
CELERY_RESULT_BACKEND=redis://redis:6379/0

# Email / SendGrid
MAIL_USERNAME=apikey
MAIL_PASSWORD=replace-with-sendgrid-api-key
MAIL_DEFAULT_SENDER=noreply@example.com

# Application URLs
HOST=http://localhost:3000
ADMIN_HOST=http://localhost:3000

# Google OAuth
GOOGLE_CLIENT_ID=your-google-client-id
GOOGLE_CLIENT_SECRET=your-google-client-secret

# Firebase
FIREBASE_CRED_PATH=your-base64-encoded-firebase-credentials
FCM_KEY=your-fcm-server-key

# DigitalOcean Spaces / S3-compatible storage
DO_SPACES_ACCESS_KEY=your-access-key
DO_SPACES_SECRET_KEY=your-secret-key
DO_SPACES_REGION=sfo3
DO_SPACES_BUCKET=your-bucket

# MongoDB
MONGO_DB=jyaswa
MONGO_DB_URI=mongodb://localhost:27017

# Stripe
STRIPE_PUBLIC_KEY=pk_test_replace_me
STRIPE_SECRET_KEY=sk_test_replace_me
STRIPE_WEBHOOK_SECRET=whsec_replace_me

# Pagination and application behavior
USER_ACTIVATION_DELAY_MIN=1
MAX_NUMBER_OF_FAILED_LOGIN_ATTEMPTS=3
NEW_USER_OTP_EXPIRE_TIME=600
ORDER_BY=order_by
SEARCH_BY=search
PAGE=page
PER_PAGE=per_page
DEFAULT_PAGE=1
DEFAULT_PER_PAGE=10
DEFAULT_RADIUS=5
DEFAULT_PRECISION=9
MAX_LISTINGS_FOR_NON_PACKAGE_WEEKLY=5
```

Do not commit real credentials or secrets to source control.

For the Firestore collection layout, see
[docs/firebase-collections.md](docs/firebase-collections.md). Notification
document payloads and delivery flows are described in
[docs/firestore-notifications.md](docs/firestore-notifications.md).

## Local Installation

Install dependencies:

```bash
poetry install
```

Run the API with Uvicorn:

```bash
poetry run uvicorn main:jyaswa_app --host 0.0.0.0 --port 8000 --reload
```

The API will be available at `http://localhost:8000`.

### Admin panel

Open `http://localhost:8000/admin-panel/` and sign in with an active,
verified `ADMIN` account. The panel provides read-only User and Business
Listing views; account changes remain handled through the existing admin API.
Login is CSRF-protected and limited to five attempts per minute.

Set a unique `FLASK_SECRET_KEY` in the runtime environment for session signing.
For HTTPS deployments, set `SESSION_COOKIE_SECURE=true`.

To create an admin in the database configured for the app, run this inside the
backend container and follow the prompts:

```bash
docker compose exec backend poetry run python -m scripts.create_admin_user
```

The script requires a unique email, prompts for the password without echoing it,
and asks for confirmation before writing. It creates an active, verified
`ADMIN` account without setting `is_root_user`.

### Seed local test data

Create a local SQLite database containing separate sample users, subscription
packages, and business listings:

```bash
poetry run python -m scripts.seed_test_data
```

The database is created at `instance/test_data.sqlite3`. Sample data is kept
in separate modules under `scripts/seed_data/`: `users.py`, `packages.py`, and
`business_listings.py`. The seeded accounts are `test.user@example.test` and
`test.agent@example.test`; both use password `TestUser123!` by default. The
script is idempotent and only accepts SQLite database URIs. Use
`--database-uri` or `--password` to override the defaults.

Test the seeder and verify the full seed flow without creating a database file:

```bash
poetry run python -m unittest tests.test_seed_test_data -v
poetry run python -m scripts.seed_test_data --database-uri sqlite:///:memory:
```

To test only the business-listing samples and their owner/agent assignments:

```bash
poetry run python -m unittest tests.test_seed_business_listings -v
```

The unit tests use an in-memory SQLite database and check that seeding creates
two accounts, three packages, and two listings; that passwords are hashed and
the user, starter package, and listing-agent relationships are set; and that
running the seeder twice does not create duplicates. The first command reports
each test as `ok` when it passes. The second runs the complete seeding command
and prints the generated sample record IDs as JSON.

The business-listing tests separately verify the sample property values,
active/approval states, ownership and agent links, and that reseeding keeps
exactly two listings.

Run the business-listing API route tests with:

```bash
poetry run python -m unittest tests.test_business_listing_routes -v
```

These tests check that every registered business-listing route has a test case
and exercise its current JSON, validation, or authentication response. External
tag-service calls are mocked so the suite does not require Firebase access.

Run the user and business-listing route suites together:

```bash
poetry run python -m unittest -v tests.test_user_routes tests.test_business_listing_routes
```

These `unittest` cases create a fresh in-memory SQLite database, seed dummy
users, packages, and listings, and exercise each registered route method/path.
They also check authenticated user flows such as login, profile, package,
wishlist, ratings, listing reads, and view counts. No persistent database is
created by this test command.

To create or refresh the persistent local sample database, run:

```bash
poetry run python -m scripts.seed_test_data
```

The test database is separate from the database configured for the running
application; do not point test data at a production database.

Run the Celery worker:

```bash
poetry run celery -A app.tasks.celery worker -E -l INFO
```

Run the Celery scheduler:

```bash
poetry run celery -A app.tasks.celery beat -l INFO
```

## Docker Development

Start the API, Redis, Celery worker, and Celery Beat:

```bash
docker compose up --build
```

Stop and remove the containers:

```bash
docker compose down
```

The API is published on `http://localhost:8000` and Redis on `localhost:6380`.

## Database Setup

User, business-listing, blog, device, and report migrations each have an independent Alembic history and version table. User migrations cover `users`, `packages`, `user_ratings`, and `blacklist_tokens`. Business-listing migrations cover listing, category, image, tag, view, and location tables; location tables are managed there rather than in a separate location migration. Blog migrations cover blogs, blog images/comments, FAQs, legal advice, tips, and events. Device and report migrations cover `devices` and `reports`, respectively.

Generate and apply migrations from inside the backend container. Run user migrations before business-listing and blog migrations because those tables have foreign keys to users:

```bash
poetry run flask --app main:app db --directory app/user/migrations migrate -m "describe_user_schema_change"
poetry run flask --app main:app db --directory app/user/migrations upgrade

poetry run flask --app main:app db --directory app/business_listing/migrations migrate -m "describe_business_listing_change"
poetry run flask --app main:app db --directory app/business_listing/migrations upgrade

poetry run flask --app main:app db --directory app/blog/migrations migrate -m "describe_blog_schema_change"
poetry run flask --app main:app db --directory app/blog/migrations upgrade

poetry run flask --app main:app db --directory app/device/migrations migrate -m "describe_device_schema_change"
poetry run flask --app main:app db --directory app/device/migrations upgrade

poetry run flask --app main:app db --directory app/report/migrations migrate -m "describe_report_schema_change"
poetry run flask --app main:app db --directory app/report/migrations upgrade
```

For an existing development database, use `stamp` only after verifying that the tables for the stamped revision already exist with the expected schema. For example, an existing database with the original business-listing tables but without `business_listing_views` or `business_tags` should be stamped at the original revision, then upgraded:

```bash
poetry run flask --app main:app db --directory app/user/migrations stamp head
poetry run flask --app main:app db --directory app/business_listing/migrations stamp 428ef8f63ef8
poetry run flask --app main:app db --directory app/business_listing/migrations upgrade
```

Use `stamp head` for a new app chain only when all tables in that chain already exist at the expected schema.

## API Route Areas

Main blueprint prefixes registered by the application include:

| Area | URL prefix |
| --- | --- |
| Users | `/user` |
| User ratings | `/user/rating` |
| User packages | `/user/package` |
| Admin | `/admin` |
| Business listings | `/business-listing` |
| Listing images | `/business-image` |
| Listing categories | `/business-list-categories` |
| Listing tags | `/business-tags` |
| Blog | `/blog` |
| Blog images | `/blog-image` |
| Blog comments | `/blog-comment` |
| FAQs | `/faq` |
| Legal advice | `/legal_advices` |
| Tips | `/tips` |
| Events | `/event` |
| Locations | `/location` |
| Devices | `/device` |
| Reports | `/report` |
| Stripe | `/stripe` |

## Application Entry Point

`main.py` creates the Flask application and wraps it with `AsyncioWSGIMiddleware` for ASGI servers:

```text
ASGI server -> jyaswa_app -> Flask application
```

The entry point also redirects the bare `jyaswa.com` host to `www.jyaswa.com` using HTTP 301.

## Production Considerations

- Use a managed PostgreSQL database and configure SSL as needed.
- Use a persistent Redis instance for Celery.
- Store Firebase credentials and all API secrets outside source control.
- Configure Stripe webhook endpoints to use `/stripe` routes.
- Mount persistent media/static storage when deploying containers.
- Run migrations as a controlled deployment step.
- Disable reload mode and use process supervision or a container orchestration platform in production.

## Deployment

The repository includes development and staging Dockerfiles plus Docker Compose configuration. Staging CI/CD configuration builds an image and deploys a container with persistent mounts for media and static files.

Common image build commands:

```bash
docker build -f Dockerfile.dev -t jyaswa-backend:dev .
docker build -f Dockerfile.stagging -t jyaswa-backend:staging .
```