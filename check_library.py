"""
check_library.py  -  runs the whole test checklist against a RUNNING Library API
=================================================================================
You do NOT need to understand every line of this file. It does by machine what
the checklist in the guide asks you to do by hand in /docs: send a request, and
compare the status code (and sometimes the reply) with what we expect.

HOW TO USE IT
    1. Stop the server, delete books.json, members.json and loans.json
       (the script needs a CLEAN start), then start the server again:
            uvicorn main:app
    2. In a second terminal (once):   pip install requests
    3. Run:                           python check_library.py
       To test a server on another port:  python check_library.py http://127.0.0.1:8010
    4. Every line says PASS or FAIL. To run it again, repeat from step 1.

The restart test cannot be automated here. Do it by hand at the end:
stop the server, start it again, and call GET /books and GET /loans.
"""
import sys
from datetime import date, timedelta

import requests

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
LIB = {"X-Role": "librarian"}
MEM = {"X-Role": "member"}

passed = 0
failed = 0


def check(name, response, expected_status, test=None):
    """Compare the status code, and (if `test` is given) the reply body."""
    global passed, failed
    ok = response.status_code == expected_status
    if ok and test is not None:
        ok = test(response.json())
    if ok:
        passed = passed + 1
        print("PASS  " + name)
    else:
        failed = failed + 1
        print("FAIL  " + name + "   (got " + str(response.status_code) +
              ", expected " + str(expected_status) + ")   " + response.text[:150])


def get(path, headers=None):
    return requests.get(BASE + path, headers=headers)


def post(path, body=None, headers=None):
    return requests.post(BASE + path, json=body, headers=headers)


def patch(path, body, headers=None):
    return requests.patch(BASE + path, json=body, headers=headers)


def delete(path, headers=None):
    return requests.delete(BASE + path, headers=headers)


today = date.today()

# ---------------------------------------------------------------- clean start?
try:
    start_books = get("/books").json()
    start_members = get("/members", LIB).json()
    start_loans = get("/loans", LIB).json()
except requests.exceptions.ConnectionError:
    print("Cannot reach the server at " + BASE + ". Is it running?")
    sys.exit(1)
if len(start_books) != 4 or len(start_members) != 2 or len(start_loans) != 0:
    print("The data is not a clean start. Stop the server, delete books.json,")
    print("members.json and loans.json, start the server again, then re-run.")
    sys.exit(1)

print("\n--- 1. Health and browsing (no role needed) ---")
check("GET /health", get("/health"), 200)
check("GET /books lists the 4 starter books", get("/books"), 200, lambda d: len(d) == 4)
check("GET /books shows available_copies", get("/books/1"), 200,
      lambda d: d["copies"] == 2 and d["available_copies"] == 2)
check("GET /books?author=nehru filters by author", get("/books?author=nehru"), 200, lambda d: len(d) == 1)
check("GET /books?only_available=true", get("/books?only_available=true"), 200, lambda d: len(d) == 4)
check("GET /books/99 unknown book", get("/books/99"), 404)

print("\n--- 2. Roles on adding a book ---")
new_book = {"title": "Malgudi Days", "author": "R. K. Narayan", "year": 1943, "copies": 2}
check("POST /books without a role -> 401", post("/books", new_book), 401)
check("POST /books as member -> 403", post("/books", new_book, MEM), 403)
check("POST /books as librarian -> 201", post("/books", new_book, LIB), 201,
      lambda d: d["id"] == 5 and d["available_copies"] == 2)
check("POST /books duplicate -> 409", post("/books", new_book, LIB), 409)

print("\n--- 3. Validation (422) ---")
check("year too small", post("/books", {"title": "X", "author": "Y", "year": 5}, LIB), 422)
check("title missing", post("/books", {"author": "Y", "year": 2000}, LIB), 422)
check("copies is 0", post("/books", {"title": "X", "author": "Y", "year": 2000, "copies": 0}, LIB), 422)

print("\n--- 4. Changing a book ---")
check("PATCH year as librarian", patch("/books/5", {"year": 1944}, LIB), 200, lambda d: d["year"] == 1944)
check("PATCH as member -> 403", patch("/books/5", {"year": 1950}, MEM), 403)
check("PATCH copies 0 -> 422", patch("/books/5", {"copies": 0}, LIB), 422)
check("PATCH unknown book -> 404", patch("/books/99", {"year": 1950}, LIB), 404)

print("\n--- 5. Members ---")
meera = {"name": "Meera Nair", "email": "meera@example.com"}
check("POST /members as librarian", post("/members", meera, LIB), 201, lambda d: d["id"] == 3)
check("POST /members duplicate email (any case) -> 409",
      post("/members", {"name": "Meera N", "email": "MEERA@example.com"}, LIB), 409)
check("POST /members bad email -> 422", post("/members", {"name": "Zed Zed", "email": "nope"}, LIB), 422)
check("POST /members as member -> 403", post("/members", meera, MEM), 403)
check("GET /members as librarian", get("/members", LIB), 200, lambda d: len(d) == 3)
check("GET /members as member -> 403", get("/members", MEM), 403)
check("GET /members/1 as member", get("/members/1", MEM), 200)
check("GET /members/1 without a role -> 401", get("/members/1"), 401)
check("GET /members/99 -> 404", get("/members/99", MEM), 404)

print("\n--- 6. Borrowing: happy path and the rules ---")
check("member 1 borrows book 1", post("/loans", {"book_id": 1, "member_id": 1}, MEM), 201,
      lambda d: d["id"] == 1 and d["due_on"] == (today + timedelta(days=14)).isoformat()
      and d["returned_on"] is None and d["fine"] == 0)
check("same member, same book again -> 409", post("/loans", {"book_id": 1, "member_id": 1}, MEM), 409)
check("member 1 borrows book 2", post("/loans", {"book_id": 2, "member_id": 1}, MEM), 201)
check("member 1 borrows book 3 (third book)", post("/loans", {"book_id": 3, "member_id": 1}, MEM), 201)
check("member 1 borrows a 4th book -> 409 (limit)", post("/loans", {"book_id": 4, "member_id": 1}, MEM), 409)
check("book 2 has one copy, already out -> 409", post("/loans", {"book_id": 2, "member_id": 2}, MEM), 409)
check("book 2 now shows 0 available", get("/books/2"), 200, lambda d: d["available_copies"] == 0)
check("only_available hides books 2 and 3 (their only copy is out)", get("/books?only_available=true"), 200,
      lambda d: [b["id"] for b in d] == [1, 4, 5])
check("borrow unknown book -> 404", post("/loans", {"book_id": 99, "member_id": 2}, MEM), 404)
check("borrow for unknown member -> 404", post("/loans", {"book_id": 4, "member_id": 99}, MEM), 404)
check("borrow with book_id 0 -> 422", post("/loans", {"book_id": 0, "member_id": 2}, MEM), 422)
check("borrow without a role -> 401", post("/loans", {"book_id": 4, "member_id": 2}), 401)
check("member 2 borrows book 1 (second copy)", post("/loans", {"book_id": 1, "member_id": 2}, MEM), 201,
      lambda d: d["id"] == 4)

print("\n--- 7. Deleting is protected ---")
check("delete book 1 while on loan -> 409", delete("/books/1", LIB), 409)
check("delete member 1 while holding books -> 409", delete("/members/1", LIB), 409)
check("delete a book as member -> 403", delete("/books/5", MEM), 403)

print("\n--- 8. Looking at loans ---")
check("GET /members/1/loans", get("/members/1/loans", MEM), 200, lambda d: len(d) == 3)
check("GET /members/99/loans -> 404", get("/members/99/loans", MEM), 404)
check("GET /loans?status=active", get("/loans?status=active", LIB), 200, lambda d: len(d) == 4)
check("GET /loans as member -> 403", get("/loans", MEM), 403)
check("GET /loans?status=bogus -> 422", get("/loans?status=bogus", LIB), 422)

print("\n--- 9. Time travel with ?today= (overdue) ---")
day14 = (today + timedelta(days=14)).isoformat()
day15 = (today + timedelta(days=15)).isoformat()
check("on the due date nothing is overdue", get("/loans?status=overdue&today=" + day14, LIB), 200,
      lambda d: len(d) == 0)
check("one day after, all 4 are overdue", get("/loans?status=overdue&today=" + day15, LIB), 200,
      lambda d: len(d) == 4)
check("stats counts overdue too", get("/stats?today=" + day15, LIB), 200, lambda d: d["overdue_loans"] == 4)

print("\n--- 10. Returning and fines ---")
check("return loan 1 on time: fine 0", post("/loans/1/return", None, MEM), 200,
      lambda d: d["fine"] == 0 and d["returned_on"] == today.isoformat())
check("return loan 1 again -> 409", post("/loans/1/return", None, MEM), 409)
check("return unknown loan -> 404", post("/loans/99/return", None, MEM), 404)
day20 = (today + timedelta(days=20)).isoformat()
check("return loan 2 six days late: fine 12", post("/loans/2/return?today=" + day20, None, MEM), 200,
      lambda d: d["fine"] == 12)
yesterday = (today - timedelta(days=1)).isoformat()
check("return before the borrow date -> 400", post("/loans/3/return?today=" + yesterday, None, MEM), 400)
check("return loan 3 on time", post("/loans/3/return", None, MEM), 200, lambda d: d["fine"] == 0)
check("return loan 4 as librarian", post("/loans/4/return", None, LIB), 200)
check("book 2 is free again", get("/books/2"), 200, lambda d: d["available_copies"] == 1)
check("member 1 can borrow again", post("/loans", {"book_id": 4, "member_id": 1}, MEM), 201)
check("return that loan", post("/loans/5/return", None, MEM), 200)

print("\n--- 11. The report ---")
check("GET /stats as member -> 403", get("/stats", MEM), 403)
check("GET /stats as librarian", get("/stats", LIB), 200,
      lambda d: d == {"titles": 5, "copies": 9, "members": 3, "active_loans": 0,
                      "overdue_loans": 0, "total_fines": 12, "most_borrowed_book_id": 1})

print("\n--- 12. Deleting when allowed ---")
check("delete book 5 (never borrowed)", delete("/books/5", LIB), 204)
check("book 5 is gone", get("/books/5"), 404)
check("delete member 1 (nothing on loan)", delete("/members/1", LIB), 204)
check("member 1 is gone", get("/members/1", LIB), 404)

print("\nPassed: " + str(passed) + "   Failed: " + str(failed))
print("Now do the restart test by hand: stop the server, start it, call GET /books and GET /loans.")
sys.exit(1 if failed > 0 else 0)
