# FastAPI Practice

My hands-on practice repo for learning to **write** backend code with FastAPI, not just read it. The goal is to build the skill of going from a blank page to working endpoints.

## How I practice

1. Write numbered plan comments first (input / output / steps).
2. Try to code it without looking anything up.
3. Test every endpoint and error case in `/docs`.
4. Get a review, fix the issues, and retype the fixed version from memory.
5. Commit one milestone at a time.

## Roadmap

| Level | Focus | Status |
|---|---|---|
| 1 | Routes, path/query/body params, in-memory state, error handling (no DB, no models) | In progress |
| 2 | Pydantic models, validation, response models | Not started |
| 3 | In-memory CRUD with models | Not started |
| 4 | SQLite and an ORM | Not started |
| 5 | Relationships, pagination, filtering | Not started |
| 6 | Auth, dependencies, middleware, background tasks | Not started |
| 7 | Testing, async, project structure | Not started |

## Projects

| Project | Level | Description | Status |
|---|---|---|---|
| [expense-tracker](level-1/expense-tracker) | 1 | Expense tracker API with filters, reports, and budgets | Milestone 1 of 3 done |

## Repo structure

```
FastAPI/
├── level-1/
│   └── expense-tracker/
│       ├── main.py
│       ├── requirements.txt
│       └── README.md
├── .gitignore
└── README.md
```

## Running a project

```powershell
cd level-1\expense-tracker
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn main:app --reload
```

Then open http://127.0.0.1:8000/docs for the interactive API docs.

## Tools

- Python, FastAPI, Uvicorn
- Ruff (formatting): `ruff format main.py`
