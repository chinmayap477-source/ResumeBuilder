import re

EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
PHONE_RE = re.compile(r"^[+()\d.\-\s]{7,24}$")


def check_resume(data):
    warnings = []
    personal = data.get("personal", {})
    if not personal.get("name", "").strip():
        warnings.append("Add your full name.")
    email = personal.get("email", "").strip()
    if not email:
        warnings.append("Add an email address.")
    elif not EMAIL_RE.match(email):
        warnings.append("Check the email address format.")
    phone = personal.get("phone", "").strip()
    if not phone:
        warnings.append("Add a phone number.")
    elif not PHONE_RE.match(phone) or sum(c.isdigit() for c in phone) < 7:
        warnings.append("Check the phone number; include at least seven digits.")
    if not data.get("summary", "").strip():
        warnings.append("A professional summary helps employers understand your profile.")
    for i, row in enumerate(data.get("education", []), 1):
        if not row.get("degree", "").strip() or not row.get("institution", "").strip():
            warnings.append(f"Complete the degree and institution in education entry {i}.")
    for i, row in enumerate(data.get("experience", []), 1):
        if not row.get("title", "").strip() or not row.get("company", "").strip():
            warnings.append(f"Complete the job title and company in experience entry {i}.")
    # A small offline typo check, deliberately limited to common mistakes.
    common = {" teh": " the", " recieve": " receive", " seperate": " separate", " occured": " occurred", " responsibile": " responsible", " experiance": " experience"}
    text = " ".join([data.get("summary", "")] + [r.get("description", "") for r in data.get("projects", [])] + [r.get("responsibilities", "") for r in data.get("experience", [])]).lower()
    found = [f"“{wrong.strip()}” may be a spelling mistake (consider “{right.strip()}”)." for wrong, right in common.items() if wrong in " " + text]
    warnings.extend(found)
    return warnings
