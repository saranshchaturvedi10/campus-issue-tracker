# Campus Issue Tracker

A full-stack web app where students report campus issues (WiFi, plumbing, projectors) and admins track and resolve them. Built with FastAPI and SQLite, with JWT authentication, role-based access control, and a plain HTML/CSS/JavaScript frontend.

![API docs](docs-screenshot.png)
![App](app-screenshot.png)

## Features
- Register and log in (passwords hashed with bcrypt)
- JWT token authentication
- Two roles: **student** and **admin**
- Students can create tickets and see only their own
- Admins can see all tickets and change ticket status (open, in_progress, closed)
- Admins cannot create tickets (enforced by the API, not just hidden in the UI)
- Keyword search, status filter and pagination on tickets
- Web frontend: login, create tickets, search, filter, pagination, admin status control
- Proper error handling: 400, 401, 403, 404
- Parameterized SQL queries to prevent SQL injection
- User text escaped in the frontend to prevent XSS
- 15 automated tests with pytest

## Tech stack
Python, FastAPI, SQLite, PyJWT, bcrypt, HTML/CSS/JavaScript, pytest

## Run locally
```
git clone https://github.com/saranshchaturvedi10/campus-issue-tracker.git
cd campus-issue-tracker
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```
Then open http://127.0.0.1:8000 for the app, or http://127.0.0.1:8000/docs to try the API directly.

## Run the tests
```
pytest -v
```

## Configuration
Both are optional locally, and recommended when deploying:

| Variable | Purpose |
|----------|---------|
| `SECRET_KEY` | Key used to sign JWT tokens. Use a random string of 32+ characters in production. |
| `ADMIN_USERNAME` | The account that registers with this exact username becomes an admin. |

## API endpoints
| Method | Endpoint | Who can use it |
|--------|----------|----------------|
| GET | / | Anyone (serves the web app) |
| POST | /register | Anyone |
| POST | /login | Anyone |
| GET | /me | Logged-in users |
| POST | /tickets | Students only |
| GET | /tickets | Students see own tickets, admins see all. Supports `status`, `search`, `page`, `page_size` |
| GET | /tickets/{id} | Ticket owner or admin |
| PUT | /tickets/{id}/status | Admin only |

## Making an admin
New accounts are students by default. Either set the `ADMIN_USERNAME` environment variable before that user registers, or promote an existing user:
```
sqlite3 tickets.db "UPDATE users SET role='admin' WHERE username='your_username';"
```

## Planned
AI-based ticket triage, Docker, and deployment.