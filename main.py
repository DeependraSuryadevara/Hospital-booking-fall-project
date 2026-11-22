import json
import os
import datetime

from fastapi import FastAPI, Header, HTTPException, Query
from pydantic import BaseModel, Field

app = FastAPI(title="Hospital Booking API - Admin, Doctor and Patient parts")

# ============================================================
# SECTION 1 - SETTINGS
# ============================================================
VALID_ROLES = ["patient", "receptionist", "doctor", "admin"]
VALID_STATUSES_PATTERN = "^(booked|completed|cancelled)$"

DATA_FOLDER = os.path.dirname(os.path.abspath(__file__))
HOSPITAL_FILE = os.path.join(DATA_FOLDER, "hospitals.json")
DOCTOR_FILE = os.path.join(DATA_FOLDER, "doctors.json")
PATIENT_FILE = os.path.join(DATA_FOLDER, "patients.json")
APPOINTMENT_FILE = os.path.join(DATA_FOLDER, "appointments.json")

# ============================================================
# SECTION 2 - STORAGE
# ============================================================
STARTER_HOSPITALS = [
    {"id": 1, "name": "City Care Hospital", "city": "Bengaluru"},
    {"id": 2, "name": "Green Valley Hospital", "city": "Mysuru"},
]

STARTER_DOCTORS = [
    {"id": 1, "name": "Dr. Anita Rao", "speciality": "Cardiology", "fee": 800, "hospital_id": 1},
    {"id": 2, "name": "Dr. Ravi Kumar", "speciality": "Orthopedics", "fee": 600, "hospital_id": 1},
    {"id": 3, "name": "Dr. Sneha Iyer", "speciality": "Pediatrics", "fee": 500, "hospital_id": 2},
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


def save_data(path, data):
    """Write a whole list into a JSON file."""
    file = open(path, "w", encoding="utf-8")
    json.dump(data, file, indent=2, ensure_ascii=False)
    file.close()


def copy_starter(starter):
    """A copy of the starter list, so the starter itself never changes."""
    result = []
    for item in starter:
        result.append(dict(item))
    return result


def load_data(path, starter):
    """Read a list from a JSON file.
    Missing file -> create it from the starter data.
    Damaged file -> recreate it from the starter data (server must not crash)."""
    if not os.path.exists(path):
        starting_list = copy_starter(starter)
        save_data(path, starting_list)
        return starting_list
    try:
        file = open(path, "r", encoding="utf-8")
        data = json.load(file)
        file.close()
        if not isinstance(data, list):
            raise ValueError("file does not hold a list")
        return data
    except Exception:
        starting_list = copy_starter(starter)
        save_data(path, starting_list)
        return starting_list


hospitals = load_data(HOSPITAL_FILE, STARTER_HOSPITALS)
doctors = load_data(DOCTOR_FILE, STARTER_DOCTORS)
patients = load_data(PATIENT_FILE, STARTER_PATIENTS)
appointments = load_data(APPOINTMENT_FILE, STARTER_APPOINTMENTS)


# ============================================================
# SECTION 3 - MODELS
# ============================================================
class HospitalIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    city: str = Field(min_length=2, max_length=60)


class HospitalOut(BaseModel):
    id: int
    name: str
    city: str


class DoctorIn(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    speciality: str = Field(min_length=2, max_length=60)
    fee: int = Field(ge=0, le=10000)
    hospital_id: int = Field(gt=0)


class DoctorOut(BaseModel):
    id: int
    name: str
    speciality: str
    fee: int
    hospital_id: int


class FeeIn(BaseModel):
    fee: int = Field(ge=0, le=10000)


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


# ============================================================
# SECTION 4 - HELPERS
# ============================================================
def check_role(x_role, allowed):
    """401 if the role is missing or unknown, 403 if it is not in `allowed`."""
    if x_role is None or x_role not in VALID_ROLES:
        raise HTTPException(status_code=401,
                            detail="Send the header X-Role with a valid role")
    if x_role not in allowed:
        raise HTTPException(status_code=403,
                            detail="The role '" + x_role + "' is not allowed to do this")


def find_hospital(hospital_id):
    for h in hospitals:
        if h["id"] == hospital_id:
            return h
    raise HTTPException(status_code=404, detail="Hospital not found")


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


def next_id(items):
    """Highest id + 1."""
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


def get_today(today):
    """?today=2026-12-05 pretends that this is today (for testing)."""
    if today is None:
        return datetime.date.today()
    try:
        return datetime.date.fromisoformat(today)
    except ValueError:
        raise HTTPException(status_code=422,
                            detail="today must look like 2026-12-05")


def check_doctor(x_role, doctor_id):
    """401 unknown role, 403 not a doctor, 404 no such doctor."""
    check_role(x_role, ["doctor"])
    return find_doctor(doctor_id)


def check_own_appointment(appointment, doctor_id):
    """A doctor may act only on their own appointments."""
    if appointment["doctor_id"] != doctor_id:
        raise HTTPException(status_code=403,
                            detail="This appointment belongs to another doctor")


# ============================================================
# SECTION 5 - ENDPOINTS
# ============================================================
@app.get("/health")
def health():
    return {"status": "ok"}


# ============================================================
# ADMIN PART
# ============================================================

# ---------- ADMIN: HOSPITALS ----------
@app.get("/hospitals", response_model=list[HospitalOut])
def list_hospitals(x_role: str | None = Header(default=None),
                   city: str | None = None):
    check_role(x_role, ["admin"])
    result = []
    for h in hospitals:
        if city is None or h["city"].lower() == city.lower():
            result.append(h)
    return result


@app.get("/hospitals/{hospital_id}", response_model=HospitalOut)
def get_hospital(hospital_id: int, x_role: str | None = Header(default=None)):
    check_role(x_role, ["admin"])
    return find_hospital(hospital_id)


@app.post("/hospitals", response_model=HospitalOut, status_code=201)
def add_hospital(body: HospitalIn, x_role: str | None = Header(default=None)):
    check_role(x_role, ["admin"])
    for h in hospitals:
        if h["name"].lower() == body.name.lower() and h["city"].lower() == body.city.lower():
            raise HTTPException(status_code=409, detail="This hospital already exists")
    new_hospital = {"id": next_id(hospitals), "name": body.name, "city": body.city}
    hospitals.append(new_hospital)
    save_data(HOSPITAL_FILE, hospitals)
    return new_hospital


@app.delete("/hospitals/{hospital_id}", status_code=204)
def remove_hospital(hospital_id: int, x_role: str | None = Header(default=None)):
    check_role(x_role, ["admin"])
    hospital = find_hospital(hospital_id)
    for d in doctors:
        if d["hospital_id"] == hospital_id:
            raise HTTPException(status_code=409,
                                detail="Remove the doctors of this hospital first")
    hospitals.remove(hospital)
    save_data(HOSPITAL_FILE, hospitals)


# ---------- ADMIN: DOCTORS ----------
@app.get("/doctors", response_model=list[DoctorOut])
def list_doctors(x_role: str | None = Header(default=None),
                 speciality: str | None = None,
                 hospital_id: int | None = None):
    check_role(x_role, ["admin"])
    result = []
    for d in doctors:
        if speciality is not None and d["speciality"].lower() != speciality.lower():
            continue
        if hospital_id is not None and d["hospital_id"] != hospital_id:
            continue
        result.append(d)
    return result


@app.get("/doctors/{doctor_id}", response_model=DoctorOut)
def get_doctor(doctor_id: int, x_role: str | None = Header(default=None)):
    check_role(x_role, ["admin"])
    return find_doctor(doctor_id)


@app.post("/doctors", response_model=DoctorOut, status_code=201)
def add_doctor(body: DoctorIn, x_role: str | None = Header(default=None)):
    check_role(x_role, ["admin"])
    find_hospital(body.hospital_id)          # 404 if the hospital does not exist
    for d in doctors:
        if d["name"].lower() == body.name.lower() and d["hospital_id"] == body.hospital_id:
            raise HTTPException(status_code=409,
                                detail="This doctor already works in this hospital")
    new_doctor = {
        "id": next_id(doctors),
        "name": body.name,
        "speciality": body.speciality,
        "fee": body.fee,
        "hospital_id": body.hospital_id,
    }
    doctors.append(new_doctor)
    save_data(DOCTOR_FILE, doctors)
    return new_doctor


@app.delete("/doctors/{doctor_id}", status_code=204)
def remove_doctor(doctor_id: int, x_role: str | None = Header(default=None)):
    check_role(x_role, ["admin"])
    doctor = find_doctor(doctor_id)
    if doctor_has_booked_appointments(doctor_id):
        raise HTTPException(status_code=409,
                            detail="Doctor still has booked appointments")
    doctors.remove(doctor)
    save_data(DOCTOR_FILE, doctors)


# ---------- ADMIN: PATIENTS ----------
@app.get("/patients", response_model=list[PatientOut])
def list_patients(x_role: str | None = Header(default=None)):
    check_role(x_role, ["admin"])
    return patients


@app.get("/patients/{patient_id}", response_model=PatientOut)
def get_patient(patient_id: int, x_role: str | None = Header(default=None)):
    check_role(x_role, ["admin"])
    return find_patient(patient_id)


# ---------- ADMIN: HISTORY ----------
# booked    = appointed, patient has not met the doctor yet
# completed = appointed and already met
@app.get("/appointments", response_model=list[AppointmentOut])
def list_appointments(x_role: str | None = Header(default=None),
                      status: str | None = Query(default=None, pattern=VALID_STATUSES_PATTERN),
                      doctor_id: int | None = None):
    check_role(x_role, ["admin"])
    result = []
    for a in appointments:
        if status is not None and a["status"] != status:
            continue
        if doctor_id is not None and a["doctor_id"] != doctor_id:
            continue
        result.append(a)
    return result


@app.get("/patients/{patient_id}/history")
def patient_history(patient_id: int, x_role: str | None = Header(default=None)):
    check_role(x_role, ["admin"])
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
    check_role(x_role, ["admin"])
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
def doctor_profile(doctor_id: int, x_role: str | None = Header(default=None)):
    return check_doctor(x_role, doctor_id)


@app.patch("/doctor/{doctor_id}/fee", response_model=DoctorOut)
def doctor_change_fee(doctor_id: int, body: FeeIn,
                      x_role: str | None = Header(default=None)):
    doctor = check_doctor(x_role, doctor_id)
    doctor["fee"] = body.fee      # old appointments keep the fee they were booked with
    save_data(DOCTOR_FILE, doctors)
    return doctor


# ---------- DOCTOR: APPOINTMENTS ----------
@app.get("/doctor/{doctor_id}/appointments", response_model=list[AppointmentOut])
def doctor_appointments(doctor_id: int,
                        x_role: str | None = Header(default=None),
                        status: str | None = Query(default=None, pattern=VALID_STATUSES_PATTERN),
                        date_filter: str | None = Query(default=None, alias="date")):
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
                                x_role: str | None = Header(default=None),
                                today: str | None = None):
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
                              x_role: str | None = Header(default=None)):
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
                    x_role: str | None = Header(default=None),
                    today: str | None = None):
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
def doctor_patients(doctor_id: int, x_role: str | None = Header(default=None)):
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
def doctor_stats(doctor_id: int, x_role: str | None = Header(default=None)):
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


# ============================================================
# PATIENT PART
# ============================================================

class BookIn(BaseModel):
    doctor_id: int = Field(gt=0)
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")       # e.g. 2026-12-05
    time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")  # e.g. 09:30


def check_patient(x_role, patient_id):
    """401 unknown role, 403 not a patient, 404 no such patient."""
    check_role(x_role, ["patient"])
    return find_patient(patient_id)


def doctor_slot_taken(doctor_id, date, time):
    for a in appointments:
        if (a["doctor_id"] == doctor_id and a["date"] == date
                and a["time"] == time and a["status"] == "booked"):
            return True
    return False


def patient_slot_taken(patient_id, date, time):
    for a in appointments:
        if (a["patient_id"] == patient_id and a["date"] == date
                and a["time"] == time and a["status"] == "booked"):
            return True
    return False


# ---------- PATIENT: PROFILE ----------
@app.get("/patient/{patient_id}/profile", response_model=PatientOut)
def patient_profile(patient_id: int, x_role: str | None = Header(default=None)):
    return check_patient(x_role, patient_id)


# ---------- PATIENT: FIND A HOSPITAL AND A DOCTOR ----------
@app.get("/patient/{patient_id}/hospitals", response_model=list[HospitalOut])
def patient_list_hospitals(patient_id: int,
                           x_role: str | None = Header(default=None),
                           city: str | None = None):
    check_patient(x_role, patient_id)
    result = []
    for h in hospitals:
        if city is None or h["city"].lower() == city.lower():
            result.append(h)
    return result


@app.get("/patient/{patient_id}/doctors", response_model=list[DoctorOut])
def patient_list_doctors(patient_id: int,
                         x_role: str | None = Header(default=None),
                         speciality: str | None = None,
                         hospital_id: int | None = None):
    check_patient(x_role, patient_id)
    result = []
    for d in doctors:
        if speciality is not None and d["speciality"].lower() != speciality.lower():
            continue
        if hospital_id is not None and d["hospital_id"] != hospital_id:
            continue
        result.append(d)
    return result


# ---------- PATIENT: APPOINTMENTS ----------
@app.post("/patient/{patient_id}/appointments", response_model=AppointmentOut,
          status_code=201)
def patient_book_appointment(patient_id: int, body: BookIn,
                             x_role: str | None = Header(default=None),
                             today: str | None = None):
    check_patient(x_role, patient_id)
    doctor = find_doctor(body.doctor_id)            # 404 if the doctor does not exist
    try:
        appointment_date = datetime.date.fromisoformat(body.date)
    except ValueError:
        raise HTTPException(status_code=422,
                            detail="date must be a real date like 2026-12-05")
    if appointment_date < get_today(today):
        raise HTTPException(status_code=409,
                            detail="Cannot book an appointment in the past")
    if doctor_slot_taken(body.doctor_id, body.date, body.time):
        raise HTTPException(status_code=409,
                            detail="This doctor is already booked at this time")
    if patient_slot_taken(patient_id, body.date, body.time):
        raise HTTPException(status_code=409,
                            detail="You already have an appointment at this time")
    new_appointment = {
        "id": next_id(appointments),
        "doctor_id": body.doctor_id,
        "patient_id": patient_id,
        "date": body.date,
        "time": body.time,
        "status": "booked",
        "fee": doctor["fee"],        # the fee today, copied into the appointment
    }
    appointments.append(new_appointment)
    save_data(APPOINTMENT_FILE, appointments)
    return new_appointment


@app.get("/patient/{patient_id}/appointments", response_model=list[AppointmentOut])
def patient_list_appointments(patient_id: int,
                              x_role: str | None = Header(default=None),
                              status: str | None = Query(default=None,
                                                         pattern=VALID_STATUSES_PATTERN)):
    check_patient(x_role, patient_id)
    result = []
    for a in appointments:
        if a["patient_id"] != patient_id:
            continue
        if status is not None and a["status"] != status:
            continue
        result.append(a)
    result.sort(key=lambda a: (a["date"], a["time"]))
    return result


@app.patch("/patient/{patient_id}/appointments/{appointment_id}/cancel",
           response_model=AppointmentOut)
def patient_cancel_appointment(patient_id: int, appointment_id: int,
                               x_role: str | None = Header(default=None),
                               today: str | None = None):
    check_patient(x_role, patient_id)
    appointment = find_appointment(appointment_id)
    if appointment["patient_id"] != patient_id:
        raise HTTPException(status_code=403,
                            detail="This appointment belongs to another patient")
    if appointment["status"] != "booked":
        raise HTTPException(status_code=409,
                            detail="Only a booked appointment can be cancelled")
    if datetime.date.fromisoformat(appointment["date"]) < get_today(today):
        raise HTTPException(status_code=409,
                            detail="This appointment is in the past")
    appointment["status"] = "cancelled"
    save_data(APPOINTMENT_FILE, appointments)
    return appointment
