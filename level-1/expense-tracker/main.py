from fastapi import FastAPI, HTTPException

app = FastAPI()

state = {"expenses": [], "next_id": 1, "budgets": {}}


async def validate(data: dict):
    title = data.get("title")
    amount = data.get("amount")
    category = data.get("category")
    date = data.get("date")

    if not isinstance(title, str) or title.strip() == "":
        raise HTTPException(status_code=400, detail="title is required")

    if amount is None:
        raise HTTPException(status_code=400, detail="amount is required")

    if isinstance(amount, bool) or not isinstance(amount, (int, float)) or amount <= 0:
        raise HTTPException(status_code=400, detail="amount must be positive")

    if not isinstance(category, str) or category.strip() == "":
        category = "other"

    if not isinstance(date, str) or date.strip() == "":
        date = "2026-12-27"

    if len(date) != 10 or date[4] != "-" or date[7] != "-":
        raise HTTPException(status_code=400, detail="date must be YYYY-MM-DD")

    return {
        "id": state["next_id"],
        "title": title.strip(),
        "amount": amount,
        "category": category.strip().lower(),
        "date": date,
    }


@app.post("/expenses", status_code=201)
async def add_expenses(data: dict) -> dict:
    data = await validate(data)

    state["expenses"].append(data)
    state["next_id"] += 1

    return data


async def find_expense(expense_id):

    for i in state["expenses"]:
        if i["id"] == expense_id:
            return i

    raise HTTPException(status_code=404, detail="Expense not found")


@app.get("/expenses/{expense_id}")
async def get_expenses(expense_id: int) -> dict:
    return await find_expense(expense_id)


@app.delete("/expenses/{expense_id}")
async def delete_expense(expense_id: int):

    expense = await find_expense(expense_id)
    state["expenses"].remove(expense)

    return {"deleted": expense_id}


@app.put("/expenses/{expense_id}")
async def update_expenses(expense_id: int, data: dict):
    expense = await find_expense(expense_id)

    title = data.get("title", expense["title"])
    amount = data.get("amount", expense["amount"])
    category = data.get("category", expense["category"])
    date = data.get("date", expense["date"])

    if not isinstance(title, str) or title.strip() == "":
        title = expense["title"]

    if amount is None:
        amount = expense["amount"]

    if isinstance(amount, bool) or not isinstance(amount, (int, float)) or amount <= 0:
        raise HTTPException(status_code=400, detail="amount must be positive")

    if not isinstance(category, str) or category.strip() == "":
        category = expense["category"]

    if not isinstance(date, str) or date.strip() == "":
        date = expense["date"]

    if len(date) != 10 or date[4] != "-" or date[7] != "-":
        raise HTTPException(status_code=400, detail="date must be YYYY-MM-DD")

    expense["title"] = title.strip()
    expense["amount"] = amount
    expense["category"] = category.strip().lower()
    expense["date"] = date

    return expense
