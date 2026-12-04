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
  mongodb/            MongoDB notification views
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

User schema migrations live in `app/user/migrations` and track their revision in the separate `user_alembic_version` table. They include only `users`, `packages`, `user_ratings`, and `blacklist_tokens`; other app tables are not managed by this migration directory.

Create a user migration from inside the backend container:

```bash
poetry run flask --app main:app db --directory app/user/migrations migrate -m "describe_user_schema_change"
poetry run flask --app main:app db --directory app/user/migrations upgrade
```

For an existing development database where these tables already exist, establish the new migration baseline with `stamp` instead of running the initial migration:

```bash
poetry run flask --app main:app db --directory app/user/migrations stamp head
```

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