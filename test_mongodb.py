"""Optional connectivity check: set MONGODB_URL_KEY before running this file."""
import os

def main():
    uri = os.getenv("MONGODB_URL_KEY") or os.getenv("MONGO_DB_URL")
    if not uri:
        raise SystemExit("Set MONGODB_URL_KEY or MONGO_DB_URL to test MongoDB.")
    from pymongo import MongoClient
    with MongoClient(uri, serverSelectionTimeoutMS=5000) as client:
        client.admin.command("ping")
    print("MongoDB connection succeeded.")


if __name__ == "__main__":
    main()
