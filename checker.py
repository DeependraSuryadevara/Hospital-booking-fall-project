"""
check_hospital.py  -  runs the whole test checklist against a RUNNING Hospital Booking API
==========================================================================================
You do NOT need to understand every line of this file. It does by machine what
you would otherwise do by hand in /docs: send a request, and compare the status
code (and sometimes the reply) with what we expect.

HOW TO USE IT
    1. Stop the server. In the folder that holds main.py, delete hospitals.json,
       doctors.json, patients.json and appointments.json (the script needs a
       CLEAN start), then start the server again:
            uvicorn main:app
    2. In a second terminal (once):   pip install requests
    3. Run:                           python check_hospital.py
       To test a server on another port:  python check_hospital.py http://127.0.0.1:8010
    4. Every line says PASS or FAIL. To run it again, repeat from step 1.

The restart test cannot be automated here. Do it by hand at the end:
stop the server, start it again, and call GET /hospitals and GET /appointments
with the header X-Role: admin.
"""
import sys
from datetime import date, timedelta

import requests

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
ADMIN = {"X-Role": "admin"}
DOC = {"X-Role": "doctor"}
PAT = {"X-Role": "patient"}

passed = 0
failed = 0


def check(name, response, expected_status, test=None):
    """Compare the status code, and (if `test` is given) the reply body."""
    global passed, failed
    ok = response.status_code == expected_status
    if ok and test is not None:
        try:
            ok = test(response.json())
        except Exception:
            ok = False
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


def patch(path, body=None, headers=None):
    return requests.patch(BASE + path, json=body, headers=headers)


def delete(path, headers=None):
    return requests.delete(BASE + path, headers=headers)


def ids(items):
    return [x["id"] for x in items]


# New bookings are made 30 days from the real today, so they are always in the future.
today = date.today()
FUTURE = (today + timedelta(days=30)).isoformat()
YESTERDAY = (today - timedelta(days=1)).isoformat()
# The starter appointments have fixed dates (2026-11-10, 2026-12-05, 2026-12-06).
# Tests about them pretend that "today" is a fixed date with ?today=.
BEFORE_START = "2026-12-01"

# ---------------------------------------------------------------- clean start?
try:
    start_hospitals = get("/hospitals", ADMIN).json()
    start_doctors = get("/doctors", ADMIN).json()
    start_patients = get("/patients", ADMIN).json()
    start_appointments = get("/appointments", ADMIN).json()
except requests.exceptions.ConnectionError:
    print("Cannot reach the server at " + BASE + ". Is it running?")
    sys.exit(1)
if (len(start_hospitals) != 2 or len(start_doctors) != 3
        or len(start_patients) != 2 or len(start_appointments) != 3):
    print("The data is not a clean start. Stop the server, delete hospitals.json,")
    print("doctors.json, patients.json and appointments.json, start the server again, then re-run.")
    sys.exit(1)

print("\n--- 1. Roles ---")
check("GET /hospitals without a role -> 401", get("/hospitals"), 401)
check("GET /hospitals with an unknown role -> 401", get("/hospitals", {"X-Role": "nurse"}), 401)
check("GET /hospitals as patient -> 403", get("/hospitals", PAT), 403)
check("GET /hospitals as doctor -> 403", get("/hospitals", DOC), 403)

print("\n--- 2. Admin: hospitals ---")
check("GET /hospitals lists the 2 starter hospitals", get("/hospitals", ADMIN), 200, lambda d: len(d) == 2)
check("GET /hospitals?city=bengaluru (any case)", get("/hospitals?city=bengaluru", ADMIN), 200,
      lambda d: ids(d) == [1])
check("GET /hospitals/1", get("/hospitals/1", ADMIN), 200, lambda d: d["name"] == "City Care Hospital")
check("GET /hospitals/99 -> 404", get("/hospitals/99", ADMIN), 404)
sunrise = {"name": "Sunrise Clinic", "city": "Mangaluru"}
check("POST /hospitals as doctor -> 403", post("/hospitals", sunrise, DOC), 403)
check("POST /hospitals as admin -> 201", post("/hospitals", sunrise, ADMIN), 201, lambda d: d["id"] == 3)
check("POST /hospitals duplicate (any case) -> 409",
      post("/hospitals", {"name": "SUNRISE clinic", "city": "mangaluru"}, ADMIN), 409)
check("POST /hospitals name too short -> 422", post("/hospitals", {"name": "A", "city": "Udupi"}, ADMIN), 422)
check("POST /hospitals city missing -> 422", post("/hospitals", {"name": "Lake View"}, ADMIN), 422)

print("\n--- 3. Admin: doctors ---")
check("GET /doctors lists the 3 starter doctors", get("/doctors", ADMIN), 200, lambda d: len(d) == 3)
check("GET /doctors?speciality=cardiology", get("/doctors?speciality=cardiology", ADMIN), 200,
      lambda d: ids(d) == [1])
check("GET /doctors?hospital_id=1", get("/doctors?hospital_id=1", ADMIN), 200, lambda d: ids(d) == [1, 2])
check("GET /doctors/3", get("/doctors/3", ADMIN), 200, lambda d: d["name"] == "Dr. Sneha Iyer")
check("GET /doctors/99 -> 404", get("/doctors/99", ADMIN), 404)
kiran = {"name": "Dr. Kiran Shetty", "speciality": "Dermatology", "fee": 700, "hospital_id": 3}
check("POST /doctors as admin -> 201", post("/doctors", kiran, ADMIN), 201,
      lambda d: d["id"] == 4 and d["fee"] == 700)
check("POST /doctors same name, same hospital -> 409",
      post("/doctors", dict(kiran, name="DR. KIRAN SHETTY"), ADMIN), 409)
check("POST /doctors unknown hospital -> 404", post("/doctors", dict(kiran, hospital_id=99), ADMIN), 404)
check("POST /doctors fee -1 -> 422", post("/doctors", dict(kiran, fee=-1), ADMIN), 422)
check("POST /doctors fee 20000 -> 422", post("/doctors", dict(kiran, fee=20000), ADMIN), 422)
check("POST /doctors hospital_id 0 -> 422", post("/doctors", dict(kiran, hospital_id=0), ADMIN), 422)
check("POST /doctors as patient -> 403", post("/doctors", kiran, PAT), 403)

print("\n--- 4. Admin: patients and history ---")
check("GET /patients", get("/patients", ADMIN), 200, lambda d: len(d) == 2)
check("GET /patients/2", get("/patients/2", ADMIN), 200, lambda d: d["name"] == "Meera Nair")
check("GET /patients/99 -> 404", get("/patients/99", ADMIN), 404)
check("GET /patients as patient -> 403", get("/patients", PAT), 403)
check("GET /appointments", get("/appointments", ADMIN), 200, lambda d: len(d) == 3)
check("GET /appointments?status=booked", get("/appointments?status=booked", ADMIN), 200,
      lambda d: ids(d) == [2, 3])
check("GET /appointments?doctor_id=1", get("/appointments?doctor_id=1", ADMIN), 200, lambda d: ids(d) == [1])
check("GET /appointments?status=bogus -> 422", get("/appointments?status=bogus", ADMIN), 422)
check("GET /patients/1/history", get("/patients/1/history", ADMIN), 200,
      lambda d: ids(d["completed"]) == [1] and ids(d["booked_not_met"]) == [2] and d["cancelled"] == [])
check("GET /patients/99/history -> 404", get("/patients/99/history", ADMIN), 404)
check("GET /history", get("/history", ADMIN), 200,
      lambda d: d[0] == {"patient_id": 1, "name": "Arjun Shetty",
                         "completed_count": 1, "booked_not_met_count": 1}
      and d[1]["completed_count"] == 0 and d[1]["booked_not_met_count"] == 1)

print("\n--- 5. Patient: profile and finding a doctor ---")
check("GET /patient/1/profile", get("/patient/1/profile", PAT), 200, lambda d: d["name"] == "Arjun Shetty")
check("GET /patient/1/profile as doctor -> 403", get("/patient/1/profile", DOC), 403)
check("GET /patient/1/profile without a role -> 401", get("/patient/1/profile"), 401)
check("GET /patient/99/profile -> 404", get("/patient/99/profile", PAT), 404)
check("GET /patient/1/hospitals?city=mysuru", get("/patient/1/hospitals?city=mysuru", PAT), 200,
      lambda d: ids(d) == [2])
check("GET /patient/1/doctors?speciality=pediatrics", get("/patient/1/doctors?speciality=pediatrics", PAT), 200,
      lambda d: ids(d) == [3])
check("GET /patient/1/doctors?hospital_id=3 (the new doctor)", get("/patient/1/doctors?hospital_id=3", PAT), 200,
      lambda d: ids(d) == [4])

print("\n--- 6. Patient: booking and its rules ---")
check("patient 2 books doctor 1", post("/patient/2/appointments",
      {"doctor_id": 1, "date": FUTURE, "time": "10:00"}, PAT), 201,
      lambda d: d["id"] == 4 and d["status"] == "booked" and d["fee"] == 800)
check("doctor 1 already booked at that time -> 409", post("/patient/1/appointments",
      {"doctor_id": 1, "date": FUTURE, "time": "10:00"}, PAT), 409)
check("patient 2 already busy at that time -> 409", post("/patient/2/appointments",
      {"doctor_id": 2, "date": FUTURE, "time": "10:00"}, PAT), 409)
check("booking in the past -> 409", post("/patient/1/appointments",
      {"doctor_id": 2, "date": YESTERDAY, "time": "10:00"}, PAT), 409)
check("date that does not exist (Feb 30) -> 422", post("/patient/1/appointments",
      {"doctor_id": 2, "date": "2027-02-30", "time": "10:00"}, PAT), 422)
check("time 25:00 -> 422", post("/patient/1/appointments",
      {"doctor_id": 2, "date": FUTURE, "time": "25:00"}, PAT), 422)
check("doctor_id 0 -> 422", post("/patient/1/appointments",
      {"doctor_id": 0, "date": FUTURE, "time": "10:00"}, PAT), 422)
check("unknown doctor -> 404", post("/patient/1/appointments",
      {"doctor_id": 99, "date": FUTURE, "time": "10:00"}, PAT), 404)
check("unknown patient -> 404", post("/patient/99/appointments",
      {"doctor_id": 2, "date": FUTURE, "time": "10:00"}, PAT), 404)
check("booking as admin -> 403", post("/patient/1/appointments",
      {"doctor_id": 2, "date": FUTURE, "time": "10:00"}, ADMIN), 403)
check("patient 1 books doctor 4", post("/patient/1/appointments",
      {"doctor_id": 4, "date": FUTURE, "time": "11:00"}, PAT), 201,
      lambda d: d["id"] == 5 and d["fee"] == 700)
check("patient 2's appointments, earliest first", get("/patient/2/appointments", PAT), 200,
      lambda d: ids(d) == [3, 4])
check("patient 1's booked appointments", get("/patient/1/appointments?status=booked", PAT), 200,
      lambda d: ids(d) == [2, 5])
check("patient appointments ?status=bogus -> 422", get("/patient/1/appointments?status=bogus", PAT), 422)

print("\n--- 7. Doctor: fee ---")
check("doctor 1 changes fee to 900", patch("/doctor/1/fee", {"fee": 900}, DOC), 200, lambda d: d["fee"] == 900)
check("change fee as admin -> 403", patch("/doctor/1/fee", {"fee": 900}, ADMIN), 403)
check("fee -5 -> 422", patch("/doctor/1/fee", {"fee": -5}, DOC), 422)
check("unknown doctor -> 404", patch("/doctor/99/fee", {"fee": 900}, DOC), 404)
check("appointment 4 keeps the old fee 800", get("/patient/2/appointments", PAT), 200,
      lambda d: [a["fee"] for a in d if a["id"] == 4] == [800])

print("\n--- 8. Doctor: appointments and schedule ---")
check("doctor 1's appointments", get("/doctor/1/appointments", DOC), 200, lambda d: ids(d) == [1, 4])
check("doctor 1's completed appointments", get("/doctor/1/appointments?status=completed", DOC), 200,
      lambda d: ids(d) == [1])
check("doctor 1's appointments on 2026-11-10", get("/doctor/1/appointments?date=2026-11-10", DOC), 200,
      lambda d: ids(d) == [1])
check("doctor 1's appointments as patient -> 403", get("/doctor/1/appointments", PAT), 403)
check("doctor 2's schedule on " + BEFORE_START, get("/doctor/2/schedule?today=" + BEFORE_START, DOC), 200,
      lambda d: ids(d) == [2])
check("doctor 2's schedule after the appointment day is empty",
      get("/doctor/2/schedule?today=2026-12-06", DOC), 200, lambda d: d == [])
check("doctor 1's schedule skips completed ones", get("/doctor/1/schedule?today=" + BEFORE_START, DOC), 200,
      lambda d: ids(d) == [4])
check("schedule with a bad ?today= -> 422", get("/doctor/1/schedule?today=yesterday", DOC), 422)

print("\n--- 9. Doctor: completing and cancelling ---")
check("doctor 2 completes doctor 3's appointment -> 403",
      patch("/doctor/2/appointments/3/complete?today=2026-12-06", None, DOC), 403)
check("complete a future appointment -> 409",
      patch("/doctor/1/appointments/4/complete", None, DOC), 409)
check("complete an unknown appointment -> 404",
      patch("/doctor/1/appointments/99/complete", None, DOC), 404)
check("doctor 2 completes appointment 2 on its day",
      patch("/doctor/2/appointments/2/complete?today=2026-12-05", None, DOC), 200,
      lambda d: d["status"] == "completed")
check("complete it again -> 409",
      patch("/doctor/2/appointments/2/complete?today=2026-12-05", None, DOC), 409)
check("doctor cancels a completed appointment -> 409",
      patch("/doctor/1/appointments/1/cancel", None, DOC), 409)
check("doctor 1 cancels doctor 2's appointment -> 403",
      patch("/doctor/1/appointments/2/cancel", None, DOC), 403)

print("\n--- 10. Doctor: patients and report ---")
check("doctor 1's patients", get("/doctor/1/patients", DOC), 200,
      lambda d: d == [
          {"patient_id": 1, "name": "Arjun Shetty", "phone": "9876543210",
           "completed_count": 1, "booked_count": 0},
          {"patient_id": 2, "name": "Meera Nair", "phone": "9123456780",
           "completed_count": 0, "booked_count": 1}])
check("doctor 2's stats", get("/doctor/2/stats", DOC), 200,
      lambda d: d == {"doctor_id": 2, "booked": 0, "completed": 1, "cancelled": 0,
                      "total_earnings": 600, "unique_patients": 1})
check("doctor 1's stats", get("/doctor/1/stats", DOC), 200,
      lambda d: d["booked"] == 1 and d["completed"] == 1 and d["total_earnings"] == 800
      and d["unique_patients"] == 2)
check("stats as admin -> 403", get("/doctor/1/stats", ADMIN), 403)

print("\n--- 11. Patient: cancelling ---")
check("patient 1 cancels patient 2's appointment -> 403",
      patch("/patient/1/appointments/3/cancel?today=" + BEFORE_START, None, PAT), 403)
check("cancel an appointment that is in the past -> 409",
      patch("/patient/2/appointments/3/cancel?today=2026-12-10", None, PAT), 409)
check("patient 2 cancels appointment 3 before its day",
      patch("/patient/2/appointments/3/cancel?today=" + BEFORE_START, None, PAT), 200,
      lambda d: d["status"] == "cancelled")
check("cancel it again -> 409",
      patch("/patient/2/appointments/3/cancel?today=" + BEFORE_START, None, PAT), 409)
check("cancel an unknown appointment -> 404", patch("/patient/1/appointments/99/cancel", None, PAT), 404)
check("patient 1 cancels appointment 5", patch("/patient/1/appointments/5/cancel", None, PAT), 200,
      lambda d: d["status"] == "cancelled")
check("the freed slot can be booked again", post("/patient/1/appointments",
      {"doctor_id": 4, "date": FUTURE, "time": "11:00"}, PAT), 201, lambda d: d["id"] == 6)

print("\n--- 12. Deleting is protected ---")
check("delete hospital 1 while it has doctors -> 409", delete("/hospitals/1", ADMIN), 409)
check("delete doctor 1 with a booked appointment -> 409", delete("/doctors/1", ADMIN), 409)
check("delete doctor 4 with a booked appointment -> 409", delete("/doctors/4", ADMIN), 409)
check("delete a doctor as doctor -> 403", delete("/doctors/4", DOC), 403)
check("delete hospital 3 while doctor 4 works there -> 409", delete("/hospitals/3", ADMIN), 409)

print("\n--- 13. Deleting when allowed ---")
check("patient 1 cancels appointment 6", patch("/patient/1/appointments/6/cancel", None, PAT), 200)
check("delete doctor 4 (nothing booked)", delete("/doctors/4", ADMIN), 204)
check("doctor 4 is gone", get("/doctors/4", ADMIN), 404)
check("delete hospital 3 (no doctors left)", delete("/hospitals/3", ADMIN), 204)
check("hospital 3 is gone", get("/hospitals/3", ADMIN), 404)
check("delete unknown hospital -> 404", delete("/hospitals/99", ADMIN), 404)

print("\n--- 14. The final picture ---")
check("cancelled appointments", get("/appointments?status=cancelled", ADMIN), 200,
      lambda d: ids(d) == [3, 5, 6])
check("history after everything", get("/history", ADMIN), 200,
      lambda d: d == [
          {"patient_id": 1, "name": "Arjun Shetty", "completed_count": 2, "booked_not_met_count": 0},
          {"patient_id": 2, "name": "Meera Nair", "completed_count": 0, "booked_not_met_count": 1}])

print("\nPassed: " + str(passed) + "   Failed: " + str(failed))
print("Now do the restart test by hand: stop the server, start it, and call")
print("GET /hospitals and GET /appointments with the header X-Role: admin.")
sys.exit(1 if failed > 0 else 0)