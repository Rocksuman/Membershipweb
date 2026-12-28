import base64
import hashlib
import hmac
import secrets
import time

def create_session(secret, lifetime=3600):
    payload = f"{int(time.time()) + lifetime}.{secrets.token_urlsafe(24)}"
    sig = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return payload + "." + sig

def valid_session(secret, token):
    try:
        expiry, nonce, sig = token.split(".")
        payload = expiry + "." + nonce
        expected = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
        return int(expiry) > int(time.time()) and hmac.compare_digest(expected, sig)
    except (AttributeError, ValueError, TypeError):
        return False

def csrf_token(secret, session):
    return hmac.new(secret.encode(), ("csrf:" + session).encode(), hashlib.sha256).hexdigest()

def check_credentials(username, password, expected_username, expected_password):
    return hmac.compare_digest(username.encode(), expected_username.encode()) & hmac.compare_digest(password.encode(), expected_password.encode())
