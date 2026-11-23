"""Run once: creates demo users and equipment in data/*.json"""
import json
from werkzeug.security import generate_password_hash as h
def save(name, rows):
    with open(f"data/{name}.json", "w") as f: json.dump(rows, f, indent=2)
save("users", [
  {"id":1,"name":"LCO Staff","email":"admin@lco.edu","password_hash":h("admin123"),"role":"admin","position":"Equipment Room Staff","phone":"0917 000 0001","created_on":"2026-11-01"},
  {"id":4,"name":"LCO Super Admin","email":"superadmin@lco.edu","password_hash":h("super123"),"role":"superadmin","position":"System Administrator","phone":"","created_on":"2026-11-01"},
  {"id":2,"name":"Student","email":"student@lco.edu","password_hash":h("student123"),"role":"student","student_id":"2024-0001","created_on":"2026-11-01","section":"Grade 10-A","warned":False,"warning_comment":"","blocked":False},
  {"id":3,"name":"Maria Santos","email":"student2@lco.edu","password_hash":h("student123"),"role":"student","student_id":"2024-0002","created_on":"2026-11-01","section":"Grade 10-B","warned":False,"warning_comment":"","blocked":False}])
save("equipment", [
  {"id":1,"name":"HDMI Cable","category":"Cables","total":5,"available":5,"condition":"Good","price":350,"icon":"🔌","damaged":0},
  {"id":2,"name":"Projector","category":"Display","total":2,"available":2,"condition":"Good","price":15000,"icon":"📽️","damaged":0},
  {"id":3,"name":"Laptop","category":"Computers","total":3,"available":3,"condition":"Good","price":35000,"icon":"💻","damaged":0},
  {"id":4,"name":"Extension Cord","category":"Power","total":4,"available":4,"condition":"Good","price":250,"icon":"🔌","damaged":0}])
save("reservations", [])
save("penalties", [])
save("appointments", [])
save("settings", [{"id":1,"unavailable":["12:00","12:15","12:30","12:45"]}])   # 12:00 PM closed (demo)
# demo security question for the sample students (answer: lco)
from services.security_service import norm_answer
_users = json.load(open("data/users.json"))
for _u in _users:
    if _u["role"] == "student":
        _u["security_question"] = "What was the name of your first pet?"
        _u["security_answer_hash"] = h(norm_answer("lco"))
json.dump(_users, open("data/users.json", "w"), indent=2)
print("Sample data created.")
