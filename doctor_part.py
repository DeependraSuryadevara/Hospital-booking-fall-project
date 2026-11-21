# ============================================================
# DOCTOR ROLE - paste these pieces into the existing main.py
# ============================================================

# ------------------------------------------------------------
# 0 · CHANGES TO EXISTING LINES
# ------------------------------------------------------------
# (a) top of main.py: add this import
from datetime import date

# (b) SECTION 1 · SETTINGS: add "doctor" to the valid roles
VALID_ROLES = ["patient", "receptionist", "doctor", "admin"]


# ------------------------------------------------------------
# 3 · MODELS  (paste into section 3)
# ------------------------------------------------------------
class FeeIn(BaseModel):
    fee: int = Field(..., ge=0, le=10000)


# ------------------------------------------------------------
# 4 · HELPERS  (paste into section 4)
# ------------------------------------------------------------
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
# 5 · ENDPOINTS  (paste into section 5)
# ------------------------------------------------------------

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


# ============================================================
# TEST ROWS FOR YOUR CHECKLIST (clean start, starter data)
# ============================================================
# 1  GET  /doctor/1/profile (doctor)                       -> 200, Dr. Anita Rao
# 2  GET  /doctor/1/profile (no X-Role)                    -> 401
# 3  GET  /doctor/1/profile (patient)                      -> 403
# 4  GET  /doctor/99/profile (doctor)                      -> 404
# 5  PATCH /doctor/1/fee {"fee": 900} (doctor)             -> 200, fee 900
# 6  PATCH /doctor/1/fee {"fee": -5} (doctor)              -> 422
# 7  GET  /doctor/2/appointments?status=booked (doctor)    -> 200, 1 appointment (id 2)
# 8  GET  /doctor/2/schedule?today=2026-12-01 (doctor)     -> 200, appointment 2
# 9  PATCH /doctor/2/appointments/2/complete (no today)    -> 409 (future, if today is before 2026-12-05)
# 10 PATCH /doctor/2/appointments/2/complete?today=2026-12-05 -> 200, status completed
# 11 PATCH /doctor/2/appointments/2/complete again         -> 409 (not booked any more)
# 12 PATCH /doctor/1/appointments/3/cancel (doctor 1)      -> 403 (belongs to doctor 3)
# 13 PATCH /doctor/3/appointments/3/cancel (doctor 3)      -> 200, status cancelled
# 14 PATCH /doctor/3/appointments/3/cancel again           -> 409
# 15 PATCH /doctor/1/appointments/99/cancel                -> 404
# 16 GET  /doctor/1/patients (doctor)                      -> 200, Arjun Shetty with completed_count 1
# 17 GET  /doctor/1/stats (doctor)                         -> 200, completed 1, total_earnings 800
