import os
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

import bcrypt
import jwt
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel, Field

app = FastAPI()
DB_NAME = "tickets.db"
SECRET_KEY = os.environ.get(
    "SECRET_KEY", "dev-only-secret-key-do-not-use-in-production-123456"
)
ALGORITHM = "HS256"
TOKEN_MINUTES = 60

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/login")


# ---------- Database ----------
def get_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'student'
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            owner_id INTEGER NOT NULL,
            FOREIGN KEY (owner_id) REFERENCES users (id)
        )
        """
    )
    conn.commit()
    conn.close()


init_db()


# ---------- Request shapes ----------
class RegisterData(BaseModel):
    username: str = Field(min_length=3, max_length=30)
    password: str = Field(min_length=6, max_length=72)


class Ticket(BaseModel):
    title: str
    description: str


class StatusUpdate(BaseModel):
    status: str


# ---------- Auth helpers ----------
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode(), password_hash.encode())


def create_token(user_id: int) -> str:
    expires = datetime.now(timezone.utc) + timedelta(minutes=TOKEN_MINUTES)
    payload = {"sub": str(user_id), "exp": expires}
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user(token: str = Depends(oauth2_scheme)):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    conn = get_connection()
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    if row is None:
        raise HTTPException(status_code=401, detail="User not found")
    return dict(row)


def require_admin(user: dict = Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Admins only")
    return user


# ---------- Routes ----------
@app.get("/", include_in_schema=False)
def home():
    return FileResponse(Path(__file__).parent / "index.html")


@app.post("/register")
def register(data: RegisterData):
    admin_username = os.environ.get("ADMIN_USERNAME")
    role = "admin" if admin_username and data.username == admin_username else "student"
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
            (data.username, hash_password(data.password), role),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        raise HTTPException(status_code=400, detail="Username already taken")
    conn.close()
    return {"message": "Account created", "username": data.username, "role": role}


@app.post("/login")
def login(form: OAuth2PasswordRequestForm = Depends()):
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM users WHERE username = ?", (form.username,)
    ).fetchone()
    conn.close()
    if row is None or not verify_password(form.password, row["password_hash"]):
        raise HTTPException(status_code=401, detail="Wrong username or password")
    return {"access_token": create_token(row["id"]), "token_type": "bearer"}


@app.get("/me")
def me(user: dict = Depends(get_current_user)):
    return {"id": user["id"], "username": user["username"], "role": user["role"]}


@app.post("/tickets")
def create_ticket(ticket: Ticket, user: dict = Depends(get_current_user)):
    if user["role"] == "admin":
        raise HTTPException(status_code=403, detail="Admins cannot report issues")
    conn = get_connection()
    cursor = conn.execute(
        "INSERT INTO tickets (title, description, owner_id) VALUES (?, ?, ?)",
        (ticket.title, ticket.description, user["id"]),
    )
    conn.commit()
    row = conn.execute(
        "SELECT * FROM tickets WHERE id = ?", (cursor.lastrowid,)
    ).fetchone()
    conn.close()
    return dict(row)


@app.get("/tickets")
def list_tickets(
    status: str | None = None,
    search: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    user: dict = Depends(get_current_user),
):
    conditions = []
    params = []

    if user["role"] != "admin":
        conditions.append("owner_id = ?")
        params.append(user["id"])
    if status is not None:
        if status not in ("open", "in_progress", "closed"):
            raise HTTPException(status_code=400, detail="Invalid status")
        conditions.append("status = ?")
        params.append(status)
    if search:
        conditions.append("(title LIKE ? OR description LIKE ?)")
        params.extend([f"%{search}%", f"%{search}%"])

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""

    conn = get_connection()
    total = conn.execute(
        f"SELECT COUNT(*) FROM tickets {where}", params
    ).fetchone()[0]
    rows = conn.execute(
        f"SELECT * FROM tickets {where} ORDER BY id DESC LIMIT ? OFFSET ?",
        params + [page_size, (page - 1) * page_size],
    ).fetchall()
    conn.close()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "tickets": [dict(r) for r in rows],
    }


@app.get("/tickets/{ticket_id}")
def get_ticket(ticket_id: int, user: dict = Depends(get_current_user)):
    conn = get_connection()
    row = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    conn.close()
    if row is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    if user["role"] != "admin" and row["owner_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Not your ticket")
    return dict(row)


@app.put("/tickets/{ticket_id}/status")
def update_status(
    ticket_id: int, update: StatusUpdate, admin: dict = Depends(require_admin)
):
    if update.status not in ("open", "in_progress", "closed"):
        raise HTTPException(status_code=400, detail="Invalid status")
    conn = get_connection()
    cursor = conn.execute(
        "UPDATE tickets SET status = ? WHERE id = ?", (update.status, ticket_id)
    )
    conn.commit()
    if cursor.rowcount == 0:
        conn.close()
        raise HTTPException(status_code=404, detail="Ticket not found")
    row = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    conn.close()
    return dict(row)



def test_admin_cannot_create_ticket(client):
    register_and_login(client, "boss")
    make_admin("boss")
    admin = register_and_login(client, "boss")
    response = client.post(
        "/tickets", json={"title": "x", "description": "y"}, headers=admin
    )
    assert response.status_code == 403