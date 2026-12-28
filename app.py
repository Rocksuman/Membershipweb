import io
import re
import time
import hmac
import secrets
from contextlib import asynccontextmanager
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from bson import ObjectId
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from PIL import Image, UnidentifiedImageError
from pymongo.errors import DuplicateKeyError, PyMongoError
from config import load_config
from database import connect
from security import create_session, valid_session, csrf_token, check_credentials
import views

BASE = Path(__file__).resolve().parent
RESERVED = {"admin", "static", "login", "logout", "photo", "health", "docs", "redoc", "openapi", "favicon"}
Image.MAX_IMAGE_PIXELS = 12_000_000
attempts = {}

@asynccontextmanager
async def lifespan(app):
    app.state.config = load_config()
    client, app.state.db = connect(app.state.config)
    try:
        yield
    finally:
        client.close()

app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")

@app.middleware("http")
async def headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'self'"
    if request.url.path.startswith(("/admin", "/login", "/logout")):
        response.headers["Cache-Control"] = "no-store"
    return response

@app.exception_handler(PyMongoError)
async def db_error(request, exc):
    return HTMLResponse(views.layout("Service unavailable", "<h1>Database unavailable</h1><p>Please try again later.</p>"), status_code=503)

def db(r): return r.app.state.db
def cfg(r): return r.app.state.config
def html(s, code=200): return HTMLResponse(s, status_code=code)
def redirect(path): return RedirectResponse(path, status_code=303)
def cookie(resp, name, value, r, age):
    resp.set_cookie(name, value, max_age=age, secure=cfg(r)["secure"], httponly=True, samesite="strict")
def session(r):
    token = r.cookies.get("studio_session", "")
    return token if valid_session(cfg(r)["secret"], token) else None
def auth(r):
    token = session(r)
    if not token:
        raise HTTPException(303, headers={"Location": "/login"})
    return token
def csrf(r, form):
    token = auth(r)
    if not hmac.compare_digest(str(form.get("csrf", "")), csrf_token(cfg(r)["secret"], token)):
        raise HTTPException(403, "Invalid form token.")
    return token
def page_by_slug(r, slug):
    p = db(r).pages.find_one({"slug": slug})
    if not p:
        raise HTTPException(404, "Page not found")
    return p
def token(r): return csrf_token(cfg(r)["secret"], auth(r))

@app.get("/health")
def health(r: Request):
    db(r).command("ping")
    return {"status": "ok"}
@app.get("/")
def home(r: Request):
    return html(views.home(list(db(r).pages.find({"active": True}, {"photo": 0}))))

@app.get("/login")
def login_page(r: Request):
    if session(r):
        return redirect("/admin")
    nonce = secrets.token_urlsafe(32)
    resp = html(views.login(token=nonce))
    cookie(resp, "studio_login", nonce, r, 900)
    return resp

@app.post("/login")
async def login_submit(r: Request):
    form = await r.form()
    nonce = r.cookies.get("studio_login", "")
    if not nonce or not hmac.compare_digest(nonce, str(form.get("csrf", ""))):
        raise HTTPException(403, "Invalid login form. Reload and try again.")
    now = time.monotonic()
    ip = r.client.host if r.client else "unknown"
    for addr, history in list(attempts.items()):
        if now - history[0] > 300:
            attempts.pop(addr, None)
    started, count = attempts.get(ip, (now, 0))
    if count >= 8:
        raise HTTPException(429, "Too many attempts. Try again in five minutes.")
    attempts[ip] = (started, count + 1)
    if not check_credentials(str(form.get("username", "")), str(form.get("password", "")), cfg(r)["username"], cfg(r)["password"]):
        return html(views.login(error="Incorrect username or password.", token=nonce), 401)
    attempts.pop(ip, None)
    resp = redirect("/admin")
    cookie(resp, "studio_session", create_session(cfg(r)["secret"]), r, 3600)
    resp.delete_cookie("studio_login")
    return resp

@app.post("/logout")
async def logout(r: Request):
    csrf(r, await r.form())
    resp = redirect("/login")
    resp.delete_cookie("studio_session")
    return resp

@app.get("/admin")
def admin(r: Request):
    return html(views.dashboard(list(db(r).pages.find({}, {"photo": 0})), token(r)))

@app.get("/admin/new")
def new(r: Request):
    return html(views.editor(None, token(r)))

@app.get("/admin/edit/{slug}")
def edit(r: Request, slug: str):
    auth(r)
    return html(views.editor(page_by_slug(r, slug), token(r)))

@app.post("/admin/save")
async def save(r: Request):
    form = await r.form(max_files=1, max_fields=100)
    csrf(r, form)
    old = str(form.get("old_slug", ""))
    name = str(form.get("name", "")).strip()
    slug = str(form.get("slug", "")).strip().lower()
    description = str(form.get("description", "")).strip()
    labels, prices, durations = [form.getlist(k) for k in ("label", "price", "duration")]
    if not name or len(name) > 80 or len(description) > 1000 or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug) or len(slug)>60 or slug in RESERVED:
        raise HTTPException(400, "Invalid name, description or URL slug.")
    if not 1 <= len(labels) <= 20 or len(labels) != len(prices) or len(labels) != len(durations):
        raise HTTPException(400, "Provide 1–20 complete plans.")
    plans = []
    for label, price, duration in zip(labels, prices, durations):
        try:
            amount = Decimal(str(price))
            if not amount.is_finite() or not 0 <= amount <= 1000000:
                raise ValueError()
        except (InvalidOperation, ValueError):
            raise HTTPException(400, "Invalid plan price.")
        label, duration = str(label).strip(), str(duration).strip()
        if not label or not duration or len(label)>50 or len(duration)>50:
            raise HTTPException(400, "Invalid plan label or duration.")
        plans.append({"label": label, "price": float(amount.quantize(Decimal("0.01"))), "duration": duration})
    data = {"name": name, "slug": slug, "description": description, "active": form.get("active") == "yes", "plans": plans}
    upload = form.get("photo")
    if getattr(upload, "filename", ""):
        raw = await upload.read(2_000_001)
        if len(raw) > 2_000_000:
            raise HTTPException(413, "Image exceeds 2 MB.")
        try:
            with Image.open(io.BytesIO(raw)) as image:
                if image.format not in {"PNG", "JPEG", "WEBP"}:
                    raise ValueError()
                image.thumbnail((600, 600))
                out = io.BytesIO()
                image.convert("RGB").save(out, format="JPEG", quality=85)
                data["photo"] = out.getvalue()
                data["has_photo"] = True
        except (ValueError, OSError, UnidentifiedImageError, Image.DecompressionBombError):
            raise HTTPException(400, "Invalid image.")
    try:
        if old:
            existing = page_by_slug(r, old)
            db(r).pages.update_one({"_id": existing["_id"]}, {"$set": data})
        else:
            db(r).pages.insert_one(data)
    except DuplicateKeyError:
        raise HTTPException(409, "That URL already exists. Choose another slug.")
    return redirect("/admin")

@app.post("/admin/delete/{slug}")
async def delete(r: Request, slug: str):
    csrf(r, await r.form())
    p = page_by_slug(r, slug)
    db(r).members.delete_many({"page_id": p["_id"]})
    db(r).pages.delete_one({"_id": p["_id"]})
    return redirect("/admin")

@app.get("/admin/members/{slug}")
def member_list(r: Request, slug: str):
    auth(r)
    p = page_by_slug(r, slug)
    records = list(db(r).members.find({"page_id": p["_id"]}).sort("expires", 1).limit(1000))
    return html(views.members(p, records, token(r), date.today().isoformat()))

@app.post("/admin/members/{slug}")
async def member_add(r: Request, slug: str):
    form = await r.form()
    csrf(r, form)
    p = page_by_slug(r, slug)
    name, expires = str(form.get("name", "")).strip(), str(form.get("expires", ""))
    try:
        expires = date.fromisoformat(expires).isoformat()
    except ValueError:
        raise HTTPException(400, "Use a valid date.")
    if not name or len(name)>80:
        raise HTTPException(400, "Invalid display name.")
    db(r).members.insert_one({"page_id": p["_id"], "name": name, "expires": expires})
    return redirect("/admin/members/" + p["slug"])

@app.post("/admin/member-delete/{record_id}")
async def member_delete(r: Request, record_id: str):
    csrf(r, await r.form())
    if not ObjectId.is_valid(record_id):
        raise HTTPException(400, "Invalid record.")
    m = db(r).members.find_one_and_delete({"_id": ObjectId(record_id)})
    p = db(r).pages.find_one({"_id": m["page_id"]}) if m else None
    return redirect("/admin/members/" + p["slug"] if p else "/admin")

@app.get("/photo/{slug}")
def photo(r: Request, slug: str):
    p = page_by_slug(r, slug)
    if not p.get("active") and not session(r):
        raise HTTPException(404)
    if not p.get("photo"):
        raise HTTPException(404)
    return Response(p["photo"], media_type="image/jpeg", headers={"Cache-Control": "private, max-age=60"})

@app.get("/{slug}")
def public(r: Request, slug: str):
    p = page_by_slug(r, slug)
    if not p.get("active"):
        raise HTTPException(404)
    return html(views.public_page(p))
