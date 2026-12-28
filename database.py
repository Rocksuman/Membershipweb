from pymongo import MongoClient, ASCENDING
def connect(config):
    client = MongoClient(config["mongo_uri"], serverSelectionTimeoutMS=5000)
    db = client[config["database"]]
    db.pages.create_index("slug", unique=True)
    db.members.create_index([("page_id", ASCENDING), ("expires", ASCENDING)])
    return client, db
