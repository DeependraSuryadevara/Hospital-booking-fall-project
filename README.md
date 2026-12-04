# Hospital Booking API

A FastAPI backend for booking hospital appointments, with three role-based parts: **Admin**, **Doctor** and **Patient**. Data is stored in JSON files, so no database setup is needed.

## Setup

```bash
pip install fastapi uvicorn
uvicorn main:app --reload
```

Replace `main` with your file's name. Interactive docs are at `http://127.0.0.1:8000/docs`.

On first run, `hospitals.json`, `doctors.json`, `patients.json` and `appointments.json` are created next to the code with starter data. Delete a file to reset it.

## Authentication

There is no login. Every request sends a role in the `X-Role` header:

| Role | Access |
|------|--------|
| `admin` | Hospitals, doctors, patients, appointments, history |
| `doctor` | Own fee, appointments, schedule, patients, stats |
| `patient` | Own profile, search, booking, cancelling |

Errors: `401` missing or invalid role, `403` role not allowed, `404` not found, `409` rule conflict, `422` invalid input.

## Endpoints

**Admin**
- `GET/POST /hospitals`, `GET/DELETE /hospitals/{id}`
- `GET/POST /doctors`, `GET/DELETE /doctors/{id}`
- `GET /patients`, `GET /patients/{id}`
- `GET /appointments` (filter by `status`, `doctor_id`)
- `GET /patients/{id}/history`, `GET /history`

**Doctor** (`/doctor/{doctor_id}/...`)
- `PATCH /fee` change consultation fee
- `GET /appointments` (filter by `status`, `date`)
- `PATCH /appointments/{id}/complete`, `PATCH /appointments/{id}/cancel`
- `GET /schedule` upcoming booked appointments
- `GET /patients`, `GET /stats`

**Patient** (`/patient/{patient_id}/...`)
- `GET /profile`
- `GET /hospitals`, `GET /doctors` (filter by `city`, `speciality`, `hospital_id`)
- `POST /appointments` book, `GET /appointments` list
- `PATCH /appointments/{id}/cancel`

## Business Rules

- A hospital cannot be deleted while it has doctors.
- A doctor cannot be deleted while they have booked appointments.
- No double booking: a doctor or a patient cannot have two booked appointments at the same date and time.
- Past dates cannot be booked, and future appointments cannot be completed.
- The doctor's fee is copied into the appointment when booked, so later fee changes do not affect old appointments.
- Appointment statuses: `booked`, `completed`, `cancelled`.

## Testing Tip

Endpoints that depend on the current date accept `?today=YYYY-MM-DD` to simulate a different date.

Example:

```bash
curl -H "X-Role: admin" http://127.0.0.1:8000/hospitals
```