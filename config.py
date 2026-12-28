import os
def load_config():
    cfg = {
        "mongo_uri": os.getenv("MONGODB_URI", ""),
        "database": os.getenv("MONGODB_DATABASE", "membership_studio"),
        "username": os.getenv("ADMIN_USERNAME", "admin"),
        "password": os.getenv("ADMIN_PASSWORD", ""),
        "secret": os.getenv("SESSION_SECRET", ""),
        "secure": os.getenv("COOKIE_SECURE", "1") != "0",
    }
    if not cfg["mongo_uri"] or len(cfg["password"]) < 12 or len(cfg["secret"]) < 32:
        raise RuntimeError("Set MONGODB_URI, ADMIN_PASSWORD (12+ characters) and SESSION_SECRET (32+ characters).")
    return cfg
