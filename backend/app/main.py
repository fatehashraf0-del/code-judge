import os

import psycopg
from fastapi import FastAPI

app = FastAPI(title="Online Code Judge")


def check_database() -> str:
    try:
        with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=3) as conn:
            conn.execute("SELECT 1")
        return "ok"
    except Exception:
        return "down"


@app.get("/health")
def health():
    return {"status": "ok", "database": check_database()}