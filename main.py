import json
import os

from fastapi import FastAPI, Header, HTTPException, Query
from pydantic import BaseModel, Field

app = FastAPI(title="Hospital Booking API - Admin part")

# ------------------------------------------------------------
# 1 · SETTINGS
# ------------------------------------------------------------
# The system has ONE hospital. Its details are fixed here.
HOSPITAL = {
    "name": "City Care Hospital",
    "city": "Bengaluru",
    "address": "12 MG Road, Bengaluru",
    "phone": "08012345678",
}

DOCTOR_FILE = "doctors.json"
PATIENT_FILE = "patients.json"
APPOINTMENT_FILE = "appointments.json"

VALID_ROLES = ["patient", "receptionist", "admin"]
STATUS_PATTERN = "^(booked|completed|cancelled)$"

# ------------------------------------------------------------
# 2 · STORAGE
# ------------------------------------------------------------
STARTER_DOCTORS = [
    {"id": 1, "name": "Dr. Anita Rao", "speciality": "Cardiology", "fee": 800},
    {"id": 2, "name": "Dr. Ravi Kumar", "speciality": "Orthopedics", "fee": 600},
    {"id": 3, "name": "Dr. Sneha Iyer", "speciality": "Pediatrics", "fee": 500},
]

STARTER_PATIENTS = [
    {"id": 1, "name": "Arjun Shetty", "phone": "9876543210"},
    {"id": 2, "name": "Meera Nair", "phone": "9123456780"},
]

STARTER_APPOINTMENTS = [
    {"id": 1, "doctor_id": 1, "patient_id": 1, "date": "2026-11-10",
     "time": "10:00", "status": "completed", "fee": 800},
    {"id": 2, "doctor_id": 2, "patient_id": 1, "date": "2026-12-05",
     "time": "11:00", "status": "booked", "fee": 600},
    {"id": 3, "doctor_id": 3, "patient_id": 2, "date": "2026-12-06",
     "time": "09:30", "status": "booked", "fee": 500},
]


def save_data(filename, data):
    file = open(filename, "w")
    json.dump(data, file, indent=2)
    file.close()


def load_data(filename, starter):
    # first start: create the file with starter data
    if not os.path.exists(filename):
        save_data(filename, starter)
        return list(starter)
    # missing or damaged file must not crash the server
    try:
        file = open(filename, "r")
        data = json.load(file)
        file.close()
        return data
    except Exception:
        save_data(filename, starter)
        return list(starter)


doctors = load_data(DOCTOR_FILE, STARTER_DOCTORS)
patients = load_data(PATIENT_FILE, STARTER_PATIENTS)
appointments = load_data(APPOINTMENT_FILE, STARTER_APPOINTMENTS)


# ------------------------------------------------------------
# 3 · MODELS
# ------------------------------------------------------------
class DoctorIn(BaseModel):
    name: str = Field(..., min_length=2, max_length=60)
    speciality: str = Field(..., min_length=2, max_length=60)
    fee: int = Field(..., ge=0, le=10000)


class DoctorOut(BaseModel):
    id: int
    name: str
    speciality: str
    fee: int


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


# ------------------------------------------------------------
# 4 · HELPERS
# ------------------------------------------------------------
def check_admin(x_role):
    if x_role is None or x_role not in VALID_ROLES:
        raise HTTPException(status_code=401,
                            detail="Send the header X-Role with a valid role")
    if x_role != "admin":
        raise HTTPException(status_code=403,
                            detail="Only admin may do this")


def find_doctor(doctor_id):
    for d in doctors:
        if d["id"] == doctor_id:
            return d
    raise HTTPException(status_code=404, detail="Doctor not found")


def find_patient(patient_id):
    for p in patients:
        if p["id"] == patient_id:
            return p
    raise HTTPException(status_code=404, detail="Patient not found")


def next_id(items):
    biggest = 0
    for item in items:
        if item["id"] > biggest:
            biggest = item["id"]
    return biggest + 1


def doctor_has_booked_appointments(doctor_id):
    for a in appointments:
        if a["doctor_id"] == doctor_id and a["status"] == "booked":
            return True
    return False


# ------------------------------------------------------------
# 5 · ENDPOINTS
# ------------------------------------------------------------
@app.get("/health")
def health():
    return {"status": "ok"}


# ---------- HOSPITAL (only one) ----------
@app.get("/hospital")
def get_hospital(x_role: str | None = Header(default=None)):
    check_admin(x_role)
    booked = 0
    for a in appointments:
        if a["status"] == "booked":
            booked += 1
    result = dict(HOSPITAL)
    result["doctors"] = len(doctors)
    result["patients"] = len(patients)
    result["booked_appointments"] = booked
    return result


# ---------- DOCTORS ----------
@app.get("/doctors", response_model=list[DoctorOut])
def list_doctors(x_role: str | None = Header(default=None),
                 speciality: str | None = None):
    check_admin(x_role)
    result = []
    for d in doctors:
        if speciality is not None and d["speciality"].lower() != speciality.lower():
            continue
        result.append(d)
    return result


@app.get("/doctors/{doctor_id}", response_model=DoctorOut)
def get_doctor(doctor_id: int, x_role: str | None = Header(default=None)):
    check_admin(x_role)
    return find_doctor(doctor_id)


@app.post("/doctors", response_model=DoctorOut, status_code=201)
def add_doctor(body: DoctorIn, x_role: str | None = Header(default=None)):
    check_admin(x_role)
    # the same doctor cannot be added twice
    for d in doctors:
        if d["name"].lower() == body.name.lower():
            raise HTTPException(status_code=409,
                                detail="This doctor already exists")
    new_doctor = {
        "id": next_id(doctors),
        "name": body.name,
        "speciality": body.speciality,
        "fee": body.fee,
    }
    doctors.append(new_doctor)
    save_data(DOCTOR_FILE, doctors)
    return new_doctor


@app.delete("/doctors/{doctor_id}", status_code=204)
def remove_doctor(doctor_id: int, x_role: str | None = Header(default=None)):
    check_admin(x_role)
    doctor = find_doctor(doctor_id)
    # a doctor with upcoming (booked) appointments cannot be removed
    if doctor_has_booked_appointments(doctor_id):
        raise HTTPException(status_code=409,
                            detail="Doctor still has booked appointments")
    doctors.remove(doctor)
    save_data(DOCTOR_FILE, doctors)


# ---------- PATIENTS (customer data) ----------
@app.get("/patients", response_model=list[PatientOut])
def list_patients(x_role: str | None = Header(default=None)):
    check_admin(x_role)
    return patients


@app.get("/patients/{patient_id}", response_model=PatientOut)
def get_patient(patient_id: int, x_role: str | None = Header(default=None)):
    check_admin(x_role)
    return find_patient(patient_id)


# ---------- HISTORY ----------
# status=booked    -> appointed, patient has not met the doctor yet
# status=completed -> appointed and already met
# status=cancelled -> cancelled
@app.get("/appointments", response_model=list[AppointmentOut])
def list_appointments(x_role: str | None = Header(default=None),
                      status: str | None = Query(default=None, pattern=STATUS_PATTERN),
                      doctor_id: int | None = None):
    check_admin(x_role)
    result = []
    for a in appointments:
        if status is not None and a["status"] != status:
            continue
        if doctor_id is not None and a["doctor_id"] != doctor_id:
            continue
        result.append(a)
    return result


@app.get("/patients/{patient_id}/history")
def patient_history(patient_id: int,
                    x_role: str | None = Header(default=None)):
    check_admin(x_role)
    patient = find_patient(patient_id)

    completed = []
    not_met = []
    cancelled = []
    for a in appointments:
        if a["patient_id"] != patient_id:
            continue
        if a["status"] == "completed":
            completed.append(a)
        elif a["status"] == "booked":
            not_met.append(a)
        else:
            cancelled.append(a)

    return {
        "patient": patient,
        "completed": completed,
        "booked_not_met": not_met,
        "cancelled": cancelled,
    }


@app.get("/history")
def all_patients_history(x_role: str | None = Header(default=None)):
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