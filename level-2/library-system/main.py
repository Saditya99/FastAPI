from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
import enum
from typing import Optional
from datetime import date, timedelta


app = FastAPI()


class Genre(str, enum.Enum):
    Fiction = "fiction"
    NonFiction = "non_fiction"
    Science = "science"
    History = "history"
    Other = "other"


class BookIn(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    author: str = Field(min_length=1, max_length=50)
    year: int = Field(ge=1450, le=2100)
    genre: Genre = Field(default=Genre.Other)
    copies: int = Field(ge=1, le=100, default=1)


class BookUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=100)
    author: Optional[str] = Field(default=None, min_length=1, max_length=50)
    year: Optional[int] = Field(default=None, ge=1450, le=2100)
    genre: Optional[Genre] = Field(default=None)
    copies: Optional[int] = Field(default=None, ge=1, le=100)


class Book(BookIn):
    id: int
    available: int


EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class MemberIn(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    email: str = Field(pattern=EMAIL_PATTERN)
    max_loans: int = Field(default=3, ge=1, le=10)


class MemberUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=50)
    email: Optional[str] = Field(default=None, pattern=EMAIL_PATTERN)
    max_loans: Optional[int] = Field(default=None, ge=1, le=10)


class Member(MemberIn):
    id: int


state = {
    "books": [], "members": [], "loans": [],
    "next_book_id": 1, "next_member_id": 1, "next_loan_id": 1,
}

@app.post("/books", status_code=201)
async def insert(data: BookIn) -> Book:
    book = {
        "id": state["next_book_id"],
        **data.model_dump(),
        "available": data.copies,
    }
    state["books"].append(book)
    state["next_book_id"] += 1
    return book


@app.get("/books/{book_id}")
async def search(book_id: int):
    for i in state["books"]:
        if i["id"] == book_id:
            return i
    raise HTTPException(status_code=404, detail="Book not found")


@app.patch("/books/{book_id}")
async def update_book(book_id: int, data: BookUpdate):
    value = await search(book_id)

    attribute = data.model_dump(exclude_unset=True)

    if not attribute:
        raise HTTPException(status_code=400, detail="No fields to update")

    for i, j in attribute.items():
        if j is None:
            raise HTTPException(status_code=400, detail=f"{i} cannot be null")

    for i, j in attribute.items():
        if i == "copies":
            diff = j - value["copies"]
            value["copies"] = j
            value["available"] += diff
        else:
            value[i] = j

    return value


@app.delete("/books/{book_id}")
async def delete_book(book_id: int):
    value = await search(book_id)
    state["books"].remove(value)
    return {"deleted": book_id}


@app.post("/members", status_code=201)
async def insert_member(data: MemberIn) -> Member:
    member = {"id": state["next_member_id"], **data.model_dump()}
    state["members"].append(member)
    state["next_member_id"] += 1
    return member


@app.get("/members/{member_id}")
async def find_member(member_id: int):
    for i in state["members"]:
        if i["id"] == member_id:
            return i
    raise HTTPException(status_code=404, detail="Member not found")


@app.patch("/members/{member_id}")
async def update_member(member_id: int, data: MemberUpdate):
    value = await find_member(member_id)

    attribute = data.model_dump(exclude_unset=True)

    if not attribute:
        raise HTTPException(status_code=400, detail="No fields to update")

    for i, j in attribute.items():
        if j is None:
            raise HTTPException(status_code=400, detail=f"{i} cannot be null")

    for i, j in attribute.items():
        value[i] = j

    return value


class LoanIn(BaseModel):
    member_id: int = Field(gt=0)
    book_id: int = Field(gt=0)
    borrowed_on: Optional[date] = Field(default=None)


class ReturnIn(BaseModel):
    returned_on: Optional[date] = Field(default=None)


class Loan(BaseModel):
    id: int = Field(gt=0)
    book_id: int = Field(gt=0)
    member_id: int = Field(gt=0)
    borrowed_on: date = Field(default=None)
    returned_on: Optional[date] = Field(default=None)
    due_on: date = Field(default=None)


class ReturnResult(BaseModel):
    loan: Loan
    late_days: int
    fee: float


def find_loan(member_id: int, book_id: int):
    for loan in state["loans"]:
        if (loan["member_id"] == member_id
                and loan["book_id"] == book_id
                and loan["returned_on"] is None):
            return loan
    return None


def get_loan_by_id(loan_id: int):
    for loan in state["loans"]:
        if loan["id"] == loan_id:
            return loan
    raise HTTPException(status_code=404, detail="Loan not found")


@app.post("/loans", status_code=201)
async def get_loan(data: LoanIn) -> Loan:
    try:
        member = await find_member(data.member_id)
    except HTTPException:
        raise HTTPException(status_code=404, detail="Member not found")

    try:
        book = await search(data.book_id)
    except HTTPException:
        raise HTTPException(status_code=404, detail="Book not found")

    if find_loan(data.member_id, data.book_id) is not None:
        raise HTTPException(status_code=409, detail="Already borrowed this book")

    active = sum(
        1 for loan in state["loans"]
        if loan["member_id"] == data.member_id and loan["returned_on"] is None
    )
    if active >= member["max_loans"]:
        raise HTTPException(status_code=409, detail="Loan limit reached")

    if book["available"] <= 0:
        raise HTTPException(status_code=409, detail="No copies available")

    borrowed_on = data.borrowed_on or date.today()
    due_on = borrowed_on + timedelta(days=14)

    loan = {
        "id": state["next_loan_id"],
        "book_id": data.book_id,
        "member_id": data.member_id,
        "borrowed_on": borrowed_on,
        "returned_on": None,
        "due_on": due_on,
    }
    state["loans"].append(loan)
    state["next_loan_id"] += 1

    book["available"] -= 1

    return loan


@app.post("/loans/{loan_id}/return")
async def return_loan(loan_id: int, data: ReturnIn) -> ReturnResult:
    loan = get_loan_by_id(loan_id)

    if loan["returned_on"] is not None:
        raise HTTPException(status_code=400, detail="Loan already returned")

    returned_on = data.returned_on or date.today()

    if returned_on < loan["borrowed_on"]:
        raise HTTPException(status_code=400, detail="returned_on cannot be before borrowed_on")

    loan["returned_on"] = returned_on

    book = await search(loan["book_id"])
    book["available"] += 1

    late_days = max(0, (returned_on - loan["due_on"]).days)
    fee = late_days * 5.0

    return {"loan": loan, "late_days": late_days, "fee": fee}


@app.get("/loans/{loan_id}")
async def get_loan_by_id_route(loan_id: int) -> Loan:
    return get_loan_by_id(loan_id)