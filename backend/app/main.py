import os

import psycopg
from fastapi import Depends, FastAPI

from .auth import router as auth_router
from .deps import require_role
from .models import User
from .problems import staff_router as problems_staff_router
from .problems import student_router as problems_student_router
from .submissions import staff_router as submissions_staff_router
from .submissions import student_router as submissions_student_router
from .workspace import router as workspace_router
from .workspace import staff_router as workspace_staff_router

app = FastAPI(title="Online Code Judge")
app.include_router(auth_router)
app.include_router(problems_staff_router)
app.include_router(problems_student_router)
app.include_router(submissions_student_router)
app.include_router(submissions_staff_router)
app.include_router(workspace_router)
app.include_router(workspace_staff_router)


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


# Temporary endpoints, only to test role protection. We'll delete them later.
@app.get("/admin/ping")
def admin_ping(user: User = Depends(require_role("admin"))):
    return {"message": f"Hello admin {user.full_name}"}


@app.get("/teacher/ping")
def teacher_ping(user: User = Depends(require_role("teacher", "admin"))):
    return {"message": f"Hello {user.role} {user.full_name}"}
