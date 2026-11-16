# Library Management API

A complete small Python API project: books, members, loans, two roles (librarian and member),
rules (borrow limit, loan period, fines) and data saved in JSON files. No database.

## Run
    pip install -r requirements.txt
    uvicorn main:app --reload
Open http://127.0.0.1:8000/docs

The first start creates `books.json`, `members.json` and `loans.json` next to `main.py`.
**Clean start:** stop the server, delete those three files, start the server.

## Roles
Send a header `X-Role: librarian` or `X-Role: member` (in /docs, type it into the `x-role` box).
No header or an unknown role gives 401; a known role that is not allowed gives 403.
`GET /health`, `GET /books` and `GET /books/{id}` need no role.

## Rules
Loan = 14 days. A member holds at most 3 books. No second copy of the same book for one member.
A copy must be free. Late return = Rs 2 per late day. No deleting a book on loan or a member holding books.
(Constants at the top of `main.py`.)

## Testing
1. Clean start (see above).
2. Follow the happy-path and break-it tables in the Project Guide, Section 5, in /docs.
3. Or run the automatic checks (needs a clean start): `python check_library.py`
   (66 checks; optional argument: server URL, e.g. `python check_library.py http://127.0.0.1:8010`)
4. Restart test by hand: stop the server, start it, check `GET /books` and `GET /loans` still show your data.

`?today=YYYY-MM-DD` on borrow, return, `GET /loans` and `GET /stats` pretends today is that date,
so late returns and overdue loans can be tested without waiting.

## Files
- `main.py` - the whole API, five sections: settings, storage, models, helpers, endpoints
- `check_library.py` - automatic test checklist
- `requirements.txt`, `.gitignore`
