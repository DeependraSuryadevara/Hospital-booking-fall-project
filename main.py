<<<<<<< Updated upstream
"""
main.py  -  Library Management API  (a COMPLETE small project)
================================================================
WHAT THIS PROGRAM IS
    A worked example of what a finished group project looks like. It has:
      * three kinds of data (MODELS):  books, members, loans
      * two ROLES:                      librarian and member
      * business RULES:                 borrow limit, loan period, fines
      * data that SURVIVES a restart:   three JSON files, no database
    Everything in it uses ideas from our classes: dictionaries, lists, loops,
    functions, API endpoints, Pydantic models, status codes and file handling.

HOW TO RUN IT
    1. Install once:      pip install "fastapi==0.115.6" "uvicorn==0.34.0"
    2. Start the server:  uvicorn main:app --reload
    3. Open:              http://127.0.0.1:8000/docs
    4. The first start creates books.json, members.json and loans.json next to
       this file. To start again from scratch: stop the server, delete the
       three files, start the server.

HOW THE ROLES WORK (a simple stand-in for a real login)
    Every request may carry a HEADER named X-Role. Its value is either
        librarian   (runs the library: books, members, reports)
        member      (borrows and returns books)
    In /docs, every endpoint that needs a role shows an "x-role" box. Type the
    role there. Real systems use passwords and tokens; here the header keeps the
    idea simple.
        no header, or an unknown role  ->  401 (we do not know who you are)
        a known role that is not allowed -> 403 (we know you, but you may not)

THE RULES OF THIS LIBRARY
    * A loan lasts 14 days.
    * A member may hold at most 3 books at the same time.
    * A member cannot borrow a second copy of a book they already hold.
    * A book can only be borrowed while a copy is free.
    * A book that is returned late costs 2 rupees for every late day.
    * A book or a member with books still on loan cannot be deleted.

TESTING HELP
    Some endpoints accept an optional ?today=YYYY-MM-DD. It makes the server
    PRETEND that today is that date, so that you can test late returns and
    overdue loans without waiting 15 days.
"""
=======
from datetime import date
from typing import Literal, Optional
>>>>>>> Stashed changes
import json
import os
from datetime import date, timedelta
from typing import Literal

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

<<<<<<< Updated upstream
app = FastAPI(
    title="Library Management API",
    description="A complete example project: books, members, loans, two roles, "
                "rules and data saved in JSON files.",
    version="1.0",
)
=======
app = FastAPI(title="Hospital Booking API - Admin and Doctor parts")
>>>>>>> Stashed changes

# =====================================================================
# SECTION 1 - SETTINGS
# Rules that may change live in ONE place, as named constants.
# To change the loan period you edit one line, not ten.
# =====================================================================
LOAN_DAYS = 14          # how long a member may keep a book
MAX_ACTIVE_LOANS = 3    # how many books one member may hold at once
FINE_PER_DAY = 2        # rupees for every day a book is returned late

<<<<<<< Updated upstream
# =====================================================================
# SECTION 2 - STORAGE (file handling, as in the last class)
# One JSON file per kind of data. The same two helper functions
# (load_data and save_data) serve all three files.
# =====================================================================
=======
VALID_ROLES = ["patient", "receptionist", "doctor", "admin"]
>>>>>>> Stashed changes

# LIBRARY_DATA is an optional setting used only for testing; by default the
# files sit next to this program, wherever the server is started from.
DATA_FOLDER = os.environ.get("LIBRARY_DATA", os.path.dirname(os.path.abspath(__file__)))
BOOKS_FILE = os.path.join(DATA_FOLDER, "books.json")
MEMBERS_FILE = os.path.join(DATA_FOLDER, "members.json")
LOANS_FILE = os.path.join(DATA_FOLDER, "loans.json")

# What the library contains on the very first start.
STARTER_BOOKS = [
    {"id": 1, "title": "Wings of Fire", "author": "A. P. J. Abdul Kalam", "year": 1999, "copies": 2},
    {"id": 2, "title": "The Discovery of India", "author": "Jawaharlal Nehru", "year": 1946, "copies": 1},
    {"id": 3, "title": "Train to Pakistan", "author": "Khushwant Singh", "year": 1956, "copies": 1},
    {"id": 4, "title": "The God of Small Things", "author": "Arundhati Roy", "year": 1997, "copies": 3},
]
STARTER_MEMBERS = [
    {"id": 1, "name": "Asha Rao", "email": "asha@example.com"},
    {"id": 2, "name": "Ravi Kumar", "email": "ravi@example.com"},
]
# A loan looks like this (dates are saved as text, "2026-11-20"):
#   {"id": 1, "book_id": 1, "member_id": 2, "borrowed_on": "2026-11-07",
#    "due_on": "2026-11-21", "returned_on": None, "fine": 0}
# returned_on is None while the book is still with the member.


def save_data(path, data):
    """Write a whole list into a JSON file (replacing what was there)."""
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)


def load_data(path, starter):
    """Read a list from a JSON file. If the file does not exist yet, create it
    from `starter` (a copy, so that the starter list itself never changes)."""
    if not os.path.exists(path):
        starting_list = []
        for item in starter:
            starting_list.append(dict(item))
        save_data(path, starting_list)
        return starting_list
    # EXCEPTION HANDLING (a later class): if the file is damaged, json.load
    # crashes here. A try/except around this block is where you will handle it.
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


# Load everything ONCE when the server starts. From now on these three lists
# are the working copy; every change is also saved to its file.
books = load_data(BOOKS_FILE, STARTER_BOOKS)
members = load_data(MEMBERS_FILE, STARTER_MEMBERS)
loans = load_data(LOANS_FILE, [])


# =====================================================================
# SECTION 3 - MODELS (Pydantic)
# "In" models describe what a caller SENDS. "Out" models describe what we
# send BACK. FastAPI checks both automatically.
# =====================================================================
class BookIn(BaseModel):
    """What the librarian sends to add a book."""
    title: str = Field(min_length=1, max_length=100, examples=["Malgudi Days"])
    author: str = Field(min_length=1, examples=["R. K. Narayan"])
    year: int = Field(ge=1000, le=2100, examples=[1943])
    copies: int = Field(default=1, ge=1, le=100, examples=[2])


class BookUpdate(BaseModel):
    """What the librarian may send to change SOME fields of a book (PATCH)."""
    title: str | None = Field(default=None, min_length=1, max_length=100)
    author: str | None = Field(default=None, min_length=1)
    year: int | None = Field(default=None, ge=1000, le=2100)
    copies: int | None = Field(default=None, ge=1, le=100)


class BookOut(BaseModel):
    """A book as we send it back. available_copies is CALCULATED, not stored."""
    id: int
    title: str
    author: str
    year: int
    copies: int
    available_copies: int


class MemberIn(BaseModel):
    """What the librarian sends to register a member."""
    name: str = Field(min_length=2, max_length=60, examples=["Meera Nair"])
    # pattern= is a REGULAR EXPRESSION: here "something@something.something".
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", examples=["meera@example.com"])


class MemberOut(BaseModel):
    id: int
    name: str
    email: str


class LoanIn(BaseModel):
    """What a caller sends to borrow a book."""
    book_id: int = Field(gt=0, examples=[1])
    member_id: int = Field(gt=0, examples=[1])


class LoanOut(BaseModel):
    id: int
    book_id: int
    member_id: int
    borrowed_on: str
    due_on: str
    returned_on: str | None
    fine: int


<<<<<<< Updated upstream
# =====================================================================
# SECTION 4 - HELPER FUNCTIONS
# Small functions that the endpoints share. Writing each idea ONCE keeps
# the endpoints short and the rules consistent.
# =====================================================================
def check_role(x_role, allowed):
    """Stop the request unless the X-Role header is one of the `allowed` roles."""
    if x_role not in ("librarian", "member"):
=======
class PatientOut(BaseModel):
    id: int
    name: str
    phone: str


class AppointmentOut(BaseModel):
    id: int
    doctor_id: int
    patient_id: int
    date: str
    time: str
    status: str
    fee: int


# doctor part
class FeeIn(BaseModel):
    fee: int = Field(..., ge=0, le=10000)


# ------------------------------------------------------------
# 4 · HELPERS
# ------------------------------------------------------------
def check_admin(x_role):
    if x_role is None or x_role not in VALID_ROLES:
>>>>>>> Stashed changes
        raise HTTPException(status_code=401,
                            detail="Send the header X-Role with the value librarian or member")
    if x_role not in allowed:
        raise HTTPException(status_code=403,
                            detail="The role '" + x_role + "' is not allowed to do this")


def find_book(book_id):
    """Return the book with this id, or stop with 404."""
    for book in books:
        if book["id"] == book_id:
            return book
    raise HTTPException(status_code=404, detail="Book not found")


def find_member(member_id):
    """Return the member with this id, or stop with 404."""
    for member in members:
        if member["id"] == member_id:
            return member
    raise HTTPException(status_code=404, detail="Member not found")


def find_loan(loan_id):
    """Return the loan with this id, or stop with 404."""
    for loan in loans:
        if loan["id"] == loan_id:
            return loan
    raise HTTPException(status_code=404, detail="Loan not found")


def next_id(items):
    """The next free id for a list of dictionaries: highest id + 1."""
    return max([item["id"] for item in items], default=0) + 1


def active_loans_of_book(book_id):
    """How many copies of this book are on loan right now."""
    count = 0
    for loan in loans:
        if loan["book_id"] == book_id and loan["returned_on"] is None:
            count = count + 1
    return count


<<<<<<< Updated upstream
def active_loans_of_member(member_id):
    """How many books this member holds right now."""
    count = 0
    for loan in loans:
        if loan["member_id"] == member_id and loan["returned_on"] is None:
            count = count + 1
    return count


def book_view(book):
    """A book plus its calculated available_copies (the stored book is unchanged)."""
    view = dict(book)
    view["available_copies"] = book["copies"] - active_loans_of_book(book["id"])
    return view


def pick_today(today):
    """Today's date, unless the caller asked us to pretend it is another day."""
    if today is None:
        return date.today()
    return today


def calculate_fine(due_on, returned_on):
    """Rupees owed: FINE_PER_DAY for every day after the due date."""
    days_late = (returned_on - due_on).days
    if days_late <= 0:
        return 0
    return days_late * FINE_PER_DAY


# =====================================================================
# SECTION 5 - ENDPOINTS
# Each endpoint: (1) check the role, (2) check the rules, (3) change the
# data, (4) SAVE, (5) reply.
# =====================================================================

# ---------- health (no role needed) ----------
@app.get("/health", tags=["system"], summary="Is the server alive?")
=======
# ---------- doctor part helpers ----------
def check_doctor(x_role, doctor_id):
    # 401 = we do not know who you are, 403 = you are not a doctor
    if x_role is None or x_role not in VALID_ROLES:
        raise HTTPException(status_code=401,
                            detail="Send the header X-Role with a valid role")
    if x_role != "doctor":
        raise HTTPException(status_code=403,
                            detail="Only a doctor may do this")
    # 404 if this doctor does not exist
    return find_doctor(doctor_id)


def find_appointment(appointment_id):
    for a in appointments:
        if a["id"] == appointment_id:
            return a
    raise HTTPException(status_code=404, detail="Appointment not found")


def check_own_appointment(appointment, doctor_id):
    # a doctor may act only on their own appointments
    if appointment["doctor_id"] != doctor_id:
        raise HTTPException(status_code=403,
                            detail="This appointment belongs to another doctor")


def get_today(today):
    # ?today=2026-12-05 pretends that this is today (for testing)
    if today is None:
        return date.today()
    try:
        return date.fromisoformat(today)
    except ValueError:
        raise HTTPException(status_code=422,
                            detail="today must look like 2026-12-05")


# ------------------------------------------------------------
# 5 · ENDPOINTS
# ------------------------------------------------------------
@app.get("/health")
>>>>>>> Stashed changes
def health():
    return {"status": "ok"}


<<<<<<< Updated upstream
# ---------- books ----------
# Browsing books needs no role: anyone may look at the catalogue.
@app.get("/books", response_model=list[BookOut], tags=["books"], summary="List books")
def list_books(author: str | None = None, only_available: bool = False):
=======
# ============================================================
# ADMIN PART
# ============================================================

# ---------- HOSPITALS ----------
@app.get("/hospitals", response_model=list[HospitalOut])
def list_hospitals(x_role: Optional[str] = Header(default=None),
                   city: Optional[str] = None):
    check_admin(x_role)
>>>>>>> Stashed changes
    result = []
    for book in books:
        if author is not None and author.lower() not in book["author"].lower():
            continue
        view = book_view(book)
        if only_available and view["available_copies"] == 0:
            continue
        result.append(view)
    return result


@app.get("/books/{book_id}", response_model=BookOut, tags=["books"], summary="Get one book")
def get_book(book_id: int):
    return book_view(find_book(book_id))


@app.post("/books", status_code=201, response_model=BookOut, tags=["books"],
          summary="Add a book (librarian)")
def add_book(body: BookIn, x_role: str | None = Header(default=None)):
    check_role(x_role, ["librarian"])
    for book in books:
        if book["title"].lower() == body.title.lower() and book["author"].lower() == body.author.lower():
            raise HTTPException(status_code=409, detail="This book is already in the library")
    book = {"id": next_id(books), "title": body.title, "author": body.author,
            "year": body.year, "copies": body.copies}
    books.append(book)
    save_data(BOOKS_FILE, books)
    return book_view(book)


@app.patch("/books/{book_id}", response_model=BookOut, tags=["books"],
           summary="Change some fields of a book (librarian)")
def update_book(book_id: int, body: BookUpdate, x_role: str | None = Header(default=None)):
    check_role(x_role, ["librarian"])
    book = find_book(book_id)
    changes = body.model_dump(exclude_none=True)       # only the fields that were sent
    if "copies" in changes and changes["copies"] < active_loans_of_book(book_id):
        raise HTTPException(status_code=409, detail="More copies are on loan than you want to keep")
    for key, value in changes.items():
        book[key] = value
    save_data(BOOKS_FILE, books)
    return book_view(book)


@app.delete("/books/{book_id}", status_code=204, tags=["books"],
            summary="Delete a book (librarian)")
def delete_book(book_id: int, x_role: str | None = Header(default=None)):
    check_role(x_role, ["librarian"])
    book = find_book(book_id)
    if active_loans_of_book(book_id) > 0:
        raise HTTPException(status_code=409, detail="Some copies are still on loan")
    books.remove(book)
    save_data(BOOKS_FILE, books)


# ---------- members ----------
@app.post("/members", status_code=201, response_model=MemberOut, tags=["members"],
          summary="Register a member (librarian)")
def add_member(body: MemberIn, x_role: str | None = Header(default=None)):
    check_role(x_role, ["librarian"])
    email = body.email.lower()
    for member in members:
        if member["email"] == email:
            raise HTTPException(status_code=409, detail="This email is already registered")
    member = {"id": next_id(members), "name": body.name, "email": email}
    members.append(member)
    save_data(MEMBERS_FILE, members)
    return member


@app.get("/members", response_model=list[MemberOut], tags=["members"],
         summary="List members (librarian)")
def list_members(x_role: str | None = Header(default=None)):
    check_role(x_role, ["librarian"])
    return members


@app.get("/members/{member_id}", response_model=MemberOut, tags=["members"],
         summary="Get one member (librarian or member)")
def get_member(member_id: int, x_role: str | None = Header(default=None)):
    check_role(x_role, ["librarian", "member"])
    return find_member(member_id)


@app.delete("/members/{member_id}", status_code=204, tags=["members"],
            summary="Delete a member (librarian)")
def delete_member(member_id: int, x_role: str | None = Header(default=None)):
    check_role(x_role, ["librarian"])
    member = find_member(member_id)
    if active_loans_of_member(member_id) > 0:
        raise HTTPException(status_code=409, detail="This member still holds books")
    members.remove(member)
    save_data(MEMBERS_FILE, members)


@app.get("/members/{member_id}/loans", response_model=list[LoanOut], tags=["members"],
         summary="All loans of one member (librarian or member)")
def member_loans(member_id: int, x_role: str | None = Header(default=None)):
    check_role(x_role, ["librarian", "member"])
    find_member(member_id)                              # 404 if there is no such member
    result = []
    for loan in loans:
        if loan["member_id"] == member_id:
            result.append(loan)
    return result


# ---------- loans ----------
@app.post("/loans", status_code=201, response_model=LoanOut, tags=["loans"],
          summary="Borrow a book (member or librarian)")
def borrow_book(body: LoanIn, x_role: str | None = Header(default=None),
                today: date | None = None):
    check_role(x_role, ["member", "librarian"])
    book = find_book(body.book_id)                      # 404 if unknown
    find_member(body.member_id)                         # 404 if unknown

    # The rules, checked in this order; the FIRST one that fails stops the request.
    for loan in loans:
        if (loan["book_id"] == body.book_id and loan["member_id"] == body.member_id
                and loan["returned_on"] is None):
            raise HTTPException(status_code=409, detail="This member already holds this book")
    if active_loans_of_member(body.member_id) >= MAX_ACTIVE_LOANS:
        raise HTTPException(status_code=409,
                            detail="Limit reached: a member may hold " + str(MAX_ACTIVE_LOANS) + " books")
    if active_loans_of_book(body.book_id) >= book["copies"]:
        raise HTTPException(status_code=409, detail="No copy of this book is free")

    borrowed = pick_today(today)
    due = borrowed + timedelta(days=LOAN_DAYS)
    loan = {"id": next_id(loans), "book_id": body.book_id, "member_id": body.member_id,
            "borrowed_on": borrowed.isoformat(), "due_on": due.isoformat(),
            "returned_on": None, "fine": 0}
    loans.append(loan)
    save_data(LOANS_FILE, loans)
    return loan


@app.post("/loans/{loan_id}/return", response_model=LoanOut, tags=["loans"],
          summary="Return a book (member or librarian)")
def return_book(loan_id: int, x_role: str | None = Header(default=None),
                today: date | None = None):
    check_role(x_role, ["member", "librarian"])
    loan = find_loan(loan_id)
    if loan["returned_on"] is not None:
        raise HTTPException(status_code=409, detail="This loan was already returned")
    returned = pick_today(today)
    if returned < date.fromisoformat(loan["borrowed_on"]):
        raise HTTPException(status_code=400, detail="A book cannot be returned before it was borrowed")
    loan["returned_on"] = returned.isoformat()
    loan["fine"] = calculate_fine(date.fromisoformat(loan["due_on"]), returned)
    save_data(LOANS_FILE, loans)
    return loan


# `Literal[...]` limits a value to a fixed list. Anything else gives 422 for free,
# and /docs shows a drop-down.
@app.get("/loans", response_model=list[LoanOut], tags=["loans"],
         summary="List loans, optionally filtered (librarian)")
def list_loans(status: Literal["active", "returned", "overdue"] | None = None,
               today: date | None = None, x_role: str | None = Header(default=None)):
    check_role(x_role, ["librarian"])
    now = pick_today(today)
    result = []
    for loan in loans:
        is_active = loan["returned_on"] is None
        is_overdue = is_active and date.fromisoformat(loan["due_on"]) < now
        if status == "active" and not is_active:
            continue
        if status == "returned" and is_active:
            continue
        if status == "overdue" and not is_overdue:
            continue
        result.append(loan)
    return result


# ---------- report ----------
@app.get("/stats", tags=["system"], summary="Library report (librarian)")
def stats(today: date | None = None, x_role: str | None = Header(default=None)):
    check_role(x_role, ["librarian"])
    now = pick_today(today)

    active = 0
    overdue = 0
    total_fines = 0
    times_borrowed = {}                                  # book_id -> how many loans
    for loan in loans:
        total_fines = total_fines + loan["fine"]
        times_borrowed[loan["book_id"]] = times_borrowed.get(loan["book_id"], 0) + 1
        if loan["returned_on"] is None:
            active = active + 1
            if date.fromisoformat(loan["due_on"]) < now:
                overdue = overdue + 1

    # Most borrowed book: highest count; on a tie the smaller id wins.
    most_borrowed = None
    best_count = 0
    for book_id in sorted(times_borrowed):
        if times_borrowed[book_id] > best_count:
            best_count = times_borrowed[book_id]
            most_borrowed = book_id

    total_copies = 0
    for book in books:
        total_copies = total_copies + book["copies"]

    return {
        "titles": len(books),
        "copies": total_copies,
        "members": len(members),
        "active_loans": active,
        "overdue_loans": overdue,
        "total_fines": total_fines,
        "most_borrowed_book_id": most_borrowed,
    }
<<<<<<< Updated upstream
=======


@app.get("/history")
def all_patients_history(x_role: Optional[str] = Header(default=None)):
    check_admin(x_role)
    result = []
    for p in patients:
        completed = 0
        not_met = 0
        for a in appointments:
            if a["patient_id"] == p["id"]:
                if a["status"] == "completed":
                    completed += 1
                elif a["status"] == "booked":
                    not_met += 1
        result.append({
            "patient_id": p["id"],
            "name": p["name"],
            "completed_count": completed,
            "booked_not_met_count": not_met,
        })
    return result


# ============================================================
# DOCTOR PART
# ============================================================

# ---------- DOCTOR: PROFILE ----------
@app.get("/doctor/{doctor_id}/profile", response_model=DoctorOut)
def doctor_profile(doctor_id: int,
                   x_role: Optional[str] = Header(default=None)):
    doctor = check_doctor(x_role, doctor_id)
    return doctor


@app.patch("/doctor/{doctor_id}/fee", response_model=DoctorOut)
def doctor_change_fee(doctor_id: int, body: FeeIn,
                      x_role: Optional[str] = Header(default=None)):
    doctor = check_doctor(x_role, doctor_id)
    # old appointments keep the fee they were booked with
    doctor["fee"] = body.fee
    save_data(DOCTOR_FILE, doctors)
    return doctor


# ---------- DOCTOR: APPOINTMENTS ----------
@app.get("/doctor/{doctor_id}/appointments", response_model=list[AppointmentOut])
def doctor_appointments(doctor_id: int,
                        x_role: Optional[str] = Header(default=None),
                        status: Optional[Literal["booked", "completed", "cancelled"]] = Query(default=None),
                        date_filter: Optional[str] = Query(default=None, alias="date")):
    check_doctor(x_role, doctor_id)
    result = []
    for a in appointments:
        if a["doctor_id"] != doctor_id:
            continue
        if status is not None and a["status"] != status:
            continue
        if date_filter is not None and a["date"] != date_filter:
            continue
        result.append(a)
    return result


@app.patch("/doctor/{doctor_id}/appointments/{appointment_id}/complete",
           response_model=AppointmentOut)
def doctor_complete_appointment(doctor_id: int, appointment_id: int,
                                x_role: Optional[str] = Header(default=None),
                                today: Optional[str] = None):
    check_doctor(x_role, doctor_id)
    appointment = find_appointment(appointment_id)
    check_own_appointment(appointment, doctor_id)
    # rule 1: only a booked appointment can be completed
    if appointment["status"] != "booked":
        raise HTTPException(status_code=409,
                            detail="Only a booked appointment can be completed")
    # rule 2: a future appointment cannot be completed
    if date.fromisoformat(appointment["date"]) > get_today(today):
        raise HTTPException(status_code=409,
                            detail="This appointment is in the future")
    appointment["status"] = "completed"
    save_data(APPOINTMENT_FILE, appointments)
    return appointment


@app.patch("/doctor/{doctor_id}/appointments/{appointment_id}/cancel",
           response_model=AppointmentOut)
def doctor_cancel_appointment(doctor_id: int, appointment_id: int,
                              x_role: Optional[str] = Header(default=None)):
    check_doctor(x_role, doctor_id)
    appointment = find_appointment(appointment_id)
    check_own_appointment(appointment, doctor_id)
    # rule: completed or already cancelled appointments cannot be cancelled
    if appointment["status"] != "booked":
        raise HTTPException(status_code=409,
                            detail="Only a booked appointment can be cancelled")
    appointment["status"] = "cancelled"
    save_data(APPOINTMENT_FILE, appointments)
    return appointment


# ---------- DOCTOR: SCHEDULE ----------
@app.get("/doctor/{doctor_id}/schedule", response_model=list[AppointmentOut])
def doctor_schedule(doctor_id: int,
                    x_role: Optional[str] = Header(default=None),
                    today: Optional[str] = None):
    # booked appointments from today onwards, earliest first
    check_doctor(x_role, doctor_id)
    today_date = get_today(today)
    result = []
    for a in appointments:
        if a["doctor_id"] != doctor_id or a["status"] != "booked":
            continue
        if date.fromisoformat(a["date"]) >= today_date:
            result.append(a)
    result.sort(key=lambda a: (a["date"], a["time"]))
    return result


# ---------- DOCTOR: PATIENTS ----------
@app.get("/doctor/{doctor_id}/patients")
def doctor_patients(doctor_id: int,
                    x_role: Optional[str] = Header(default=None)):
    # every patient who has an appointment with this doctor, with counts
    check_doctor(x_role, doctor_id)
    result = []
    for p in patients:
        completed = 0
        booked = 0
        for a in appointments:
            if a["doctor_id"] == doctor_id and a["patient_id"] == p["id"]:
                if a["status"] == "completed":
                    completed += 1
                elif a["status"] == "booked":
                    booked += 1
        if completed > 0 or booked > 0:
            result.append({
                "patient_id": p["id"],
                "name": p["name"],
                "phone": p["phone"],
                "completed_count": completed,
                "booked_count": booked,
            })
    return result


# ---------- DOCTOR: REPORT ----------
@app.get("/doctor/{doctor_id}/stats")
def doctor_stats(doctor_id: int,
                 x_role: Optional[str] = Header(default=None)):
    check_doctor(x_role, doctor_id)
    booked = 0
    completed = 0
    cancelled = 0
    earnings = 0
    patient_ids = []
    for a in appointments:
        if a["doctor_id"] != doctor_id:
            continue
        if a["status"] == "booked":
            booked += 1
        elif a["status"] == "completed":
            completed += 1
            earnings += a["fee"]  # fee copied into the appointment
        else:
            cancelled += 1
        if a["status"] != "cancelled" and a["patient_id"] not in patient_ids:
            patient_ids.append(a["patient_id"])
    return {
        "doctor_id": doctor_id,
        "booked": booked,
        "completed": completed,
        "cancelled": cancelled,
        "total_earnings": earnings,
        "unique_patients": len(patient_ids),
    }
>>>>>>> Stashed changes
