from fastapi import FastAPI, HTTPException, Query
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


class SortBy(str, enum.Enum):
    title = "title"
    year = "year"


class LoanStatus(str, enum.Enum):
    active = "active"
    returned = "returned"
    overdue = "overdue"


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


class BookList(BaseModel):
    count: int
    books: list[Book]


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


class MemberWithLoans(Member):
    active_loans: int


class MemberList(BaseModel):
    count: int
    members: list[MemberWithLoans]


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

    if "copies" in attribute:
        on_loan = value["copies"] - value["available"]
        if attribute["copies"] < on_loan:
            raise HTTPException(status_code=409, detail="copies cannot be less than copies on loan")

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

    active = sum(
        1 for loan in state["loans"]
        if loan["book_id"] == book_id and loan["returned_on"] is None
    )
    if active > 0:
        raise HTTPException(status_code=409, detail="Book has active loans")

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


class LoanList(BaseModel):
    count: int
    loans: list[Loan]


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


def get_book_or_none(book_id: int):
    for b in state["books"]:
        if b["id"] == book_id:
            return b
    return None


def get_member_or_none(member_id: int):
    for m in state["members"]:
        if m["id"] == member_id:
            return m
    return None


def is_overdue(loan, as_of: date) -> bool:
    return loan["returned_on"] is None and loan["due_on"] < as_of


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


@app.get("/books")
async def list_books(
    search: Optional[str] = None,
    genre: Optional[Genre] = None,
    min_year: Optional[int] = None,
    max_year: Optional[int] = None,
    available_only: Optional[bool] = None,
    sort: Optional[SortBy] = None,
    limit: int = Query(default=10, ge=1, le=50),
) -> BookList:
    if min_year is not None and max_year is not None and min_year > max_year:
        raise HTTPException(status_code=400, detail="min_year cannot exceed max_year")

    books = list(state["books"])

    if search is not None:
        q = search.lower()
        books = [b for b in books if q in b["title"].lower() or q in b["author"].lower()]

    if genre is not None:
        books = [b for b in books if b["genre"] == genre]

    if min_year is not None:
        books = [b for b in books if b["year"] >= min_year]

    if max_year is not None:
        books = [b for b in books if b["year"] <= max_year]

    if available_only is True:
        books = [b for b in books if b["available"] > 0]

    if sort == SortBy.title:
        books.sort(key=lambda b: b["title"].lower())
    elif sort == SortBy.year:
        books.sort(key=lambda b: b["year"], reverse=True)

    books = books[:limit]

    return {"count": len(books), "books": books}


@app.get("/members")
async def list_members(
    search: Optional[str] = None,
    has_active_loans: Optional[bool] = None,
    limit: int = Query(default=10, ge=1, le=50),
) -> MemberList:
    members = list(state["members"])

    if search is not None:
        q = search.lower()
        members = [m for m in members if q in m["name"].lower() or q in m["email"].lower()]

    def active_count(member_id: int) -> int:
        return sum(
            1 for loan in state["loans"]
            if loan["member_id"] == member_id and loan["returned_on"] is None
        )

    if has_active_loans is True:
        members = [m for m in members if active_count(m["id"]) > 0]
    elif has_active_loans is False:
        members = [m for m in members if active_count(m["id"]) == 0]

    members = members[:limit]

    result = [{**m, "active_loans": active_count(m["id"])} for m in members]

    return {"count": len(result), "members": result}


@app.get("/loans")
async def list_loans(
    member_id: Optional[int] = None,
    book_id: Optional[int] = None,
    status: Optional[LoanStatus] = None,
    as_of: Optional[date] = None,
    limit: int = Query(default=10, ge=1, le=50),
) -> LoanList:
    as_of_date = as_of or date.today()
    loans = list(state["loans"])

    if member_id is not None:
        loans = [l for l in loans if l["member_id"] == member_id]

    if book_id is not None:
        loans = [l for l in loans if l["book_id"] == book_id]

    if status == LoanStatus.active:
        loans = [l for l in loans if l["returned_on"] is None]
    elif status == LoanStatus.returned:
        loans = [l for l in loans if l["returned_on"] is not None]
    elif status == LoanStatus.overdue:
        loans = [l for l in loans if is_overdue(l, as_of_date)]

    loans.sort(key=lambda l: l["id"], reverse=True)

    loans = loans[:limit]

    return {"count": len(loans), "loans": loans}


class OverdueItem(BaseModel):
    loan_id: int
    member_id: int
    member_name: str
    book_id: int
    book_title: str
    due_on: date
    days_overdue: int
    fee_so_far: float


class OverdueReport(BaseModel):
    as_of: date
    count: int
    total_fees: float
    overdue: list[OverdueItem]


@app.get("/reports/overdue")
async def overdue_report(as_of: Optional[date] = None) -> OverdueReport:
    as_of_date = as_of or date.today()

    items = []
    for loan in state["loans"]:
        if loan["returned_on"] is not None:
            continue
        if loan["due_on"] >= as_of_date:
            continue

        member = get_member_or_none(loan["member_id"])
        book = get_book_or_none(loan["book_id"])

        member_name = member["name"] if member else ""
        book_title = book["title"] if book else ""

        days_overdue = (as_of_date - loan["due_on"]).days
        fee_so_far = days_overdue * 5.0

        items.append({
            "loan_id": loan["id"],
            "member_id": loan["member_id"],
            "member_name": member_name,
            "book_id": loan["book_id"],
            "book_title": book_title,
            "due_on": loan["due_on"],
            "days_overdue": days_overdue,
            "fee_so_far": fee_so_far,
        })

    items.sort(key=lambda x: (-x["days_overdue"], x["loan_id"]))

    total_fees = sum(x["fee_so_far"] for x in items)

    return {
        "as_of": as_of_date,
        "count": len(items),
        "total_fees": total_fees,
        "overdue": items,
    }


class PopularBook(BaseModel):
    book_id: int
    title: str
    times_borrowed: int


class PopularReport(BaseModel):
    books: list[PopularBook]


@app.get("/reports/popular-books")
async def popular_books(limit: int = Query(default=5, ge=1, le=20)) -> PopularReport:
    counts = {}
    for loan in state["loans"]:
        book = get_book_or_none(loan["book_id"])
        if book is None:
            continue
        counts[book["id"]] = counts.get(book["id"], 0) + 1

    books = []
    for book_id, times in counts.items():
        book = get_book_or_none(book_id)
        books.append({
            "book_id": book_id,
            "title": book["title"],
            "times_borrowed": times,
        })

    books.sort(key=lambda b: (-b["times_borrowed"], b["title"].lower()))
    books = books[:limit]

    return {"books": books}


class HistoryLoan(Loan):
    book_title: Optional[str] = None


class MemberHistory(BaseModel):
    member: Member
    total_loans: int
    active: int
    returned: int
    total_late_fees: float
    loans: list[HistoryLoan]


@app.get("/members/{member_id}/history")
async def member_history(member_id: int) -> MemberHistory:
    member = get_member_or_none(member_id)
    if member is None:
        raise HTTPException(status_code=404, detail="Member not found")

    member_loans = [l for l in state["loans"] if l["member_id"] == member_id]
    member_loans.sort(key=lambda l: l["id"], reverse=True)

    active = sum(1 for l in member_loans if l["returned_on"] is None)
    returned = sum(1 for l in member_loans if l["returned_on"] is not None)

    total_late_fees = 0.0
    history = []
    for loan in member_loans:
        book = get_book_or_none(loan["book_id"])
        book_title = book["title"] if book else None

        if loan["returned_on"] is not None:
            late_days = max(0, (loan["returned_on"] - loan["due_on"]).days)
            total_late_fees += late_days * 5.0

        history.append({**loan, "book_title": book_title})

    return {
        "member": member,
        "total_loans": len(member_loans),
        "active": active,
        "returned": returned,
        "total_late_fees": total_late_fees,
        "loans": history,
    }