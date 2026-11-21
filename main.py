import json
import os
import datetime

from fastapi import FastAPI, Header, HTTPException, Query
from pydantic import BaseModel, Field

app = FastAPI(title="Hospital Booking API - Admin and Doctor parts")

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

DATA_FOLDER = os.path.dirname(os.path.abspath(__file__))
DOCTOR_FILE = os.path.join(DATA_FOLDER, "doctors.json")
PATIENT_FILE = os.path.join(DATA_FOLDER, "patients.json")
APPOINTMENT_FILE = os.path.join(DATA_FOLDER, "appointments.json")

VALID_ROLES = ["patient", "receptionist", "doctor", "admin"]
VALID_STATUSES = ["booked", "completed", "cancelled"]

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


def copy_starter(starter):
    # a real copy, so changing the data never changes the starter lists
    result = []
    for item in starter:
        result.append(dict(item))
    return result


def load_data(filename, starter):
    # first start: create the file with starter data
    if not os.path.exists(filename):
        starting_list = copy_starter(starter)
        save_data(filename, starting_list)
        return starting_list
    # missing or damaged file must not crash the server
    try:
        file = open(filename, "r")
        data = json.load(file)
        file.close()
        if not isinstance(data, list):
            raise ValueError("file does not hold a list")
        return data
    except Exception:
        starting_list = copy_starter(starter)
        save_data(filename, starting_list)
        return starting_list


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


class FeeIn(BaseModel):
    fee: int = Field(..., ge=0, le=10000)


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
def check_role(x_role, allowed):
    """401 if the role is missing or unknown, 403 if it is not in `allowed`."""
    if x_role is None or x_role not in VALID_ROLES:
        raise HTTPException(status_code=401,
                            detail="Send the header X-Role with a valid role")
    if x_role not in allowed:
        raise HTTPException(status_code=403,
                            detail="The role '" + x_role + "' is not allowed to do this")


def check_admin(x_role):
    check_role(x_role, ["admin"])


def check_status(status):
    # ?status= must be one of VALID_STATUSES (422 otherwise)
    if status is not None and status not in VALID_STATUSES:
        raise HTTPException(status_code=422,
                            detail="status must be booked, completed or cancelled")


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


def find_appointment(appointment_id):
    for a in appointments:
        if a["id"] == appointment_id:
            return a
    raise HTTPException(status_code=404, detail="Appointment not found")


def get_today(today):
    # ?today=2026-12-05 pretends that this is today (for testing)
    if today is None:
        return datetime.date.today()
    try:
        return datetime.date.fromisoformat(today)
    except ValueError:
        raise HTTPException(status_code=422,
                            detail="today must look like 2026-12-05")


def check_doctor(x_role, doctor_id):
    # 401 unknown role, 403 not a doctor, 404 no such doctor
    check_role(x_role, ["doctor"])
    return find_doctor(doctor_id)


def check_own_appointment(appointment, doctor_id):
    # a doctor may act only on their own appointments
    if appointment["doctor_id"] != doctor_id:
        raise HTTPException(status_code=403,
                            detail="This appointment belongs to another doctor")


def next_id(items):
    biggest = 0
    for item in items:
        if item["id"] > biggest:
            biggest = item["id"]
    return biggest + 1


def next_doctor_id():
    # also look at appointments, so the id of a removed doctor is never reused
    biggest = next_id(doctors) - 1
    for a in appointments:
        if a["doctor_id"] > biggest:
            biggest = a["doctor_id"]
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
def get_hospital(x_role: str = Header(default=None)):
    check_admin(x_role)
    booked = 0
    for a in appointments:
        if a["status"] == "booked":
            booked += 1
    return {
        "name": HOSPITAL["name"],
        "city": HOSPITAL["city"],
        "address": HOSPITAL["address"],
        "phone": HOSPITAL["phone"],
        "doctors": len(doctors),
        "patients": len(patients),
        "booked_appointments": booked,
    }


# ---------- DOCTORS ----------
@app.get("/doctors", response_model=list[DoctorOut])
def list_doctors(x_role: str = Header(default=None),
                 speciality: str = Query(default=None)):
    check_admin(x_role)
    result = []
    for d in doctors:
        if speciality is not None and d["speciality"].lower() != speciality.lower():
            continue
        result.append(d)
    return result


@app.get("/doctors/{doctor_id}", response_model=DoctorOut)
def get_doctor(doctor_id: int, x_role: str = Header(default=None)):
    check_admin(x_role)
    return find_doctor(doctor_id)


@app.post("/doctors", response_model=DoctorOut, status_code=201)
def add_doctor(body: DoctorIn, x_role: str = Header(default=None)):
    check_admin(x_role)
    # the same doctor cannot be added twice
    for d in doctors:
        if d["name"].lower() == body.name.lower():
            raise HTTPException(status_code=409,
                                detail="This doctor already exists")
    new_doctor = {
        "id": next_doctor_id(),
        "name": body.name,
        "speciality": body.speciality,
        "fee": body.fee,
    }
    doctors.append(new_doctor)
    save_data(DOCTOR_FILE, doctors)
    return new_doctor


@app.delete("/doctors/{doctor_id}", status_code=204)
def remove_doctor(doctor_id: int, x_role: str = Header(default=None)):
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
def list_patients(x_role: str = Header(default=None)):
    check_admin(x_role)
    return patients


@app.get("/patients/{patient_id}", response_model=PatientOut)
def get_patient(patient_id: int, x_role: str = Header(default=None)):
    check_admin(x_role)
    return find_patient(patient_id)


# ---------- HISTORY ----------
# status=booked    -> appointed, patient has not met the doctor yet
# status=completed -> appointed and already met
# status=cancelled -> cancelled
@app.get("/appointments", response_model=list[AppointmentOut])
def list_appointments(x_role: str = Header(default=None),
                      status: str = Query(default=None),
                      doctor_id: int = Query(default=None)):
    check_admin(x_role)
    check_status(status)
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
                    x_role: str = Header(default=None)):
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
def all_patients_history(x_role: str = Header(default=None)):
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
def doctor_profile(doctor_id: int, x_role: str = Header(default=None)):
    return check_doctor(x_role, doctor_id)


@app.patch("/doctor/{doctor_id}/fee", response_model=DoctorOut)
def doctor_change_fee(doctor_id: int, body: FeeIn,
                      x_role: str = Header(default=None)):
    doctor = check_doctor(x_role, doctor_id)
    doctor["fee"] = body.fee      # old appointments keep the fee they were booked with
    save_data(DOCTOR_FILE, doctors)
    return doctor


# ---------- DOCTOR: APPOINTMENTS ----------
@app.get("/doctor/{doctor_id}/appointments", response_model=list[AppointmentOut])
def doctor_appointments(doctor_id: int,
                        x_role: str = Header(default=None),
                        status: str = Query(default=None),
                        date_filter: str = Query(default=None, alias="date")):
    check_doctor(x_role, doctor_id)
    check_status(status)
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
                                x_role: str = Header(default=None),
                                today: str = Query(default=None)):
    check_doctor(x_role, doctor_id)
    appointment = find_appointment(appointment_id)
    check_own_appointment(appointment, doctor_id)
    if appointment["status"] != "booked":
        raise HTTPException(status_code=409,
                            detail="Only a booked appointment can be completed")
    if datetime.date.fromisoformat(appointment["date"]) > get_today(today):
        raise HTTPException(status_code=409,
                            detail="This appointment is in the future")
    appointment["status"] = "completed"
    save_data(APPOINTMENT_FILE, appointments)
    return appointment


@app.patch("/doctor/{doctor_id}/appointments/{appointment_id}/cancel",
           response_model=AppointmentOut)
def doctor_cancel_appointment(doctor_id: int, appointment_id: int,
                              x_role: str = Header(default=None)):
    check_doctor(x_role, doctor_id)
    appointment = find_appointment(appointment_id)
    check_own_appointment(appointment, doctor_id)
    if appointment["status"] != "booked":
        raise HTTPException(status_code=409,
                            detail="Only a booked appointment can be cancelled")
    appointment["status"] = "cancelled"
    save_data(APPOINTMENT_FILE, appointments)
    return appointment


# ---------- DOCTOR: SCHEDULE ----------
@app.get("/doctor/{doctor_id}/schedule", response_model=list[AppointmentOut])
def doctor_schedule(doctor_id: int,
                    x_role: str = Header(default=None),
                    today: str = Query(default=None)):
    # booked appointments from today onwards, earliest first
    check_doctor(x_role, doctor_id)
    today_date = get_today(today)
    result = []
    for a in appointments:
        if a["doctor_id"] != doctor_id or a["status"] != "booked":
            continue
        if datetime.date.fromisoformat(a["date"]) >= today_date:
            result.append(a)
    result.sort(key=lambda a: (a["date"], a["time"]))
    return result


# ---------- DOCTOR: PATIENTS ----------
@app.get("/doctor/{doctor_id}/patients")
def doctor_patients(doctor_id: int, x_role: str = Header(default=None)):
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
def doctor_stats(doctor_id: int, x_role: str = Header(default=None)):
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
            earnings += a["fee"]      # fee was copied into the appointment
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