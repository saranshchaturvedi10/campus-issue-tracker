# Campus Issue Tracker

A REST API where students report campus issues (WiFi, plumbing, projectors) and admins track and resolve them. Built with FastAPI and SQLite, with JWT authentication and role-based access control.

![API docs](docs-screenshot.png)

## Features
- Register and log in (passwords hashed with bcrypt)
- JWT token authentication
- Two roles: **student** and **admin**
- Students can create tickets and see only their own
- Admins can see all tickets and change ticket status (open, in_progress, closed)
- Proper error handling: 400, 401, 403, 404
- Parameterized SQL queries to prevent SQL injection
- 9 automated tests with pytest

## Tech stack
Python, FastAPI, SQLite, PyJWT, bcrypt, pytest

## Run locally
```
git clone https://github.com/saranshchaturvedi10/campus-issue-tracker.git
cd campus-issue-tracker
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```
Then open http://127.0.0.1:8000/docs to try the API.

## Run the tests
```
pytest -v
```

## API endpoints
| Method | Endpoint | Who can use it |
|--------|----------|----------------|
| POST | /register | Anyone |
| POST | /login | Anyone |
| GET | /me | Logged-in users |
| POST | /tickets | Logged-in users |
| GET | /tickets | Students see own tickets, admins see all |
| GET | /tickets/{id} | Ticket owner or admin |
| PUT | /tickets/{id}/status | Admin only |

## Making an admin
New accounts are always students. To promote one:
```
sqlite3 tickets.db "UPDATE users SET role='admin' WHERE username='your_username';"
```

## Planned
Search and filtering, a simple web frontend, AI-based ticket triage, Docker, and deployment.