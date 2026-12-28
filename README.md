# Membership Studio
A FastAPI + MongoDB website for managing original or authorized membership pages. This project is for informational plan listings and manual membership tracking only. It does NOT implement payment processing, online checkout, or external channel actions.

## Features
- Responsive homepage and separate public URL for every published page.
- Admin sign-in with signed, expiring cookies and form CSRF protection.
- Create, edit, publish/unpublish and delete pages.
- Custom URL slug, description, and uploaded logo/photo.
- Multiple editable plan names, durations and informational prices.
- Manual membership records with expiry-date status and deletion.
- MongoDB persistence, unique URL slugs, environment-based private credentials.

## Run locally
1. Install Python 3.11+ and a MongoDB database.
2. Open a terminal in this project. Create and activate a virtual environment:
   - Linux/macOS: `python -m venv .venv` then `source .venv/bin/activate`
   - Windows: `python -m venv .venv` then `.venv\Scripts\activate`
3. Install: `pip install -r requirements.txt`
4. Set the environment variables listed in .env.example. For example, on Linux/macOS copy it with `cp .env.example .env`, replace the example values with your own, then run `set -a; source .env; set +a`. Do not commit .env. On Windows set the equivalent environment variables in PowerShell.
   - MONGODB_URI: your private connection URI.
   - MONGODB_DATABASE: database name.
   - ADMIN_USERNAME: admin login name.
   - ADMIN_PASSWORD: unique, strong password (at least 12 characters).
   - SESSION_SECRET: generate a random secret with `python -c "import secrets; print(secrets.token_hex(32))"`.
   - COOKIE_SECURE=0 only for local HTTP testing; use 1 on HTTPS hosting.
5. Run: `uvicorn app:app --host 127.0.0.1 --port 8000`
6. Open `http://127.0.0.1:8000/admin`. Sign in and create a page.

## URLs
- Homepage: /
- Admin: /admin
- Example membership page: /creator-club (after you create that slug)
- Health endpoint: /health

## Hosting configuration
render.yaml includes an example service definition. Actual service availability and hosting plan limits depend on the provider. Keep credentials in the hosting environment settings (never public GitHub files). Deploy behind HTTPS, with COOKIE_SECURE=1. The database server must allow connections from the backend; use narrowly scoped database permissions and network access.

## Verification and limits
Unit tests cover signed session tokens and HTML escaping. Run `python -m unittest discover -s tests`.
The application still needs an actual MongoDB instance and dependencies installed before full end-to-end testing. This is a starter project, not a security-audited production service. Login attempt limits are process-local; a production service should add centralized rate limiting, logging, backups, and security review. Membership expiry is displayed as status, not used to control access to another service. The listing shows up to 1,000 members per page.
