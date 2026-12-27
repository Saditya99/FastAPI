from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
import enum
from typing import Optional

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


state = {"books": [], "members": [], "next_book_id": 1, "next_member_id": 1}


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