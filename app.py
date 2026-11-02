from flask import Flask, render_template, request, redirect, url_for, session, send_file, flash, abort
from flask.sessions import SessionInterface, SessionMixin
from werkzeug.datastructures import CallbackDict
from pathlib import Path
from datetime import timedelta
import secrets, os
from io import BytesIO
import hashlib
from itsdangerous import BadSignature, URLSafeTimedSerializer
from utils.validators import check_resume, EMAIL_RE, PHONE_RE
from utils.image_handler import save_photo
from utils.pdf_generator import create_pdf

ROOT = Path(__file__).resolve().parent
UPLOADS = ROOT / "uploads"
UPLOADS.mkdir(exist_ok=True)
app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax", MAX_CONTENT_LENGTH=5*1024*1024, PERMANENT_SESSION_LIFETIME=timedelta(hours=2))

_sessions = {}

class ResumeSession(CallbackDict, SessionMixin):
    def __init__(self, initial=None, sid=None, new=False):
        def on_update(self): self.modified = True
        super().__init__(initial, on_update)
        self.sid, self.new, self.modified = sid, new, False

class MemorySessionInterface(SessionInterface):
    """Short lived in-memory session data; the browser cookie contains only a signed opaque id."""
    session_class = ResumeSession
    def get_signing_serializer(self, app):
        if not app.secret_key: return None
        return URLSafeTimedSerializer(app.secret_key, salt="resume-builder-session", serializer=app.json, signer_kwargs={"key_derivation":"hmac", "digest_method":hashlib.sha1})
    def open_session(self, app, request):
        serializer = self.get_signing_serializer(app)
        token = request.cookies.get(self.get_cookie_name(app))
        sid = None
        if token and serializer:
            try: sid = serializer.loads(token, max_age=int(app.permanent_session_lifetime.total_seconds()))
            except BadSignature: pass
        record = _sessions.get(sid) if sid else None
        if record:
            record["touched"] = __import__("time").time()
            return self.session_class(dict(record["data"]), sid=sid)
        return self.session_class(sid=secrets.token_urlsafe(32), new=True)
    def save_session(self, app, sess, response):
        name = self.get_cookie_name(app)
        if not sess:
            _sessions.pop(sess.sid, None)
            response.delete_cookie(name, domain=self.get_cookie_domain(app), path=self.get_cookie_path(app), samesite="Lax")
            return
        if sess.modified or sess.new:
            now = __import__("time").time()
            _sessions[sess.sid] = {"data":dict(sess), "touched":now}
            serializer = self.get_signing_serializer(app)
            response.set_cookie(name, serializer.dumps(sess.sid), max_age=int(app.permanent_session_lifetime.total_seconds()), httponly=True, secure=request_is_secure(), samesite="Lax", domain=self.get_cookie_domain(app), path=self.get_cookie_path(app))

def request_is_secure():
    from flask import request as current_request
    return current_request.is_secure

app.session_interface = MemorySessionInterface()

TEMPLATES = [
    {"id":"modern", "name":"Modern Professional", "group":"General", "description":"A crisp two-column profile with a strong typographic header."},
    {"id":"classic", "name":"Classic Professional", "group":"General", "description":"A traditional single-column format with clear hierarchy."},
    {"id":"fresher_academic", "name":"Fresher Academic", "group":"Fresher", "description":"Education and projects lead in this focused graduate layout."},
    {"id":"fresher_modern", "name":"Fresher Modern", "group":"Fresher", "description":"A compact contemporary layout for early-career candidates."},
    {"id":"corporate_executive", "name":"Corporate Executive", "group":"Experienced", "description":"A measured executive profile with a prominent summary."},
    {"id":"professional_experience", "name":"Professional Experience", "group":"Experienced", "description":"A career timeline emphasizing roles and measurable impact."},
]
STEPS = ["Personal", "Summary", "Education", "Experience", "Skills", "Projects", "Credentials", "More"]
ALLOWED_FONTS = {"Inter", "DM Sans", "Georgia", "Times New Roman", "Calibri"}

def get_data():
    return session.setdefault("resume", {"personal":{}, "summary":"", "education":[], "experience":[], "skills":[], "projects":[], "certifications":[], "achievements":[], "languages":[], "interests":[], "volunteer":[], "publications":[], "custom":[]})

def rows(prefix, fields):
    cols = {field:request.form.getlist(f"{prefix}_{field}[]") for field in fields}
    size = max((len(v) for v in cols.values()), default=0)
    return [{field: values[i].strip() if i < len(values) else "" for field, values in cols.items()} for i in range(size) if any(i < len(v) and v[i].strip() for v in cols.values())]

@app.before_request
def make_session_permanent():
    session.permanent = True
    import time
    cutoff = time.time() - 2*60*60
    for sid, record in list(_sessions.items()):
        if record.get("touched", 0) < cutoff:
            _sessions.pop(sid, None)
    for candidate in UPLOADS.glob("*.jpg"):
        try:
            if candidate.stat().st_mtime < cutoff: candidate.unlink()
        except OSError: pass
    active_photo = session.get("resume", {}).get("personal", {}).get("photo")
    if active_photo:
        try: (UPLOADS / active_photo).touch()
        except OSError: pass

@app.route("/")
def home(): return render_template("index.html")

@app.route("/create")
def create():
    previous = session.get("resume", {}).get("personal", {}).get("photo")
    if previous: (UPLOADS / previous).unlink(missing_ok=True)
    session.clear()
    session["resume"] = {"personal":{}, "summary":"", "education":[], "experience":[], "skills":[], "projects":[], "certifications":[], "achievements":[], "languages":[], "interests":[], "volunteer":[], "publications":[], "custom":[]}
    return redirect(url_for("step", number=1))

@app.route("/step/<int:number>", methods=["GET", "POST"])
def step(number):
    if not 1 <= number <= 8: abort(404)
    data = get_data()
    if request.method == "POST":
        if number == 1:
            p = {k:request.form.get(k, "").strip() for k in ["name","title","email","phone","location","linkedin","website"]}
            if not p["name"]: flash("Please add your full name.", "error")
            elif p["email"] and not EMAIL_RE.match(p["email"]): flash("Enter a valid email address.", "error")
            elif p["phone"] and (not PHONE_RE.match(p["phone"]) or sum(c.isdigit() for c in p["phone"]) < 7): flash("Enter a phone number with at least seven digits.", "error")
            else:
                old = data.get("personal", {}).get("photo")
                image = request.files.get("photo")
                try:
                    new = save_photo(image, UPLOADS)
                    if new and old: (UPLOADS / old).unlink(missing_ok=True)
                    if new: p["photo"] = new
                    elif old: p["photo"] = old
                    data["personal"] = p
                    session.modified = True
                    return redirect(url_for("step", number=2))
                except ValueError as exc: flash(str(exc), "error")
        elif number == 2:
            data["summary"] = request.form.get("summary", "").strip(); session.modified=True
            return redirect(url_for("step", number=3))
        elif number == 3:
            data["education"] = rows("edu", ["degree","institution","location","start","end","grade"]); session.modified=True
            return redirect(url_for("step", number=4))
        elif number == 4:
            data["experience"] = rows("job", ["title","company","duration","responsibilities","achievements"]); session.modified=True
            return redirect(url_for("step", number=5))
        elif number == 5:
            data["skills"] = [x.strip() for x in request.form.get("skills", "").split(",") if x.strip()]; session.modified=True
            return redirect(url_for("step", number=6))
        elif number == 6:
            data["projects"] = rows("project", ["name","description","technologies","url"]); session.modified=True
            return redirect(url_for("step", number=7))
        elif number == 7:
            data["certifications"] = rows("cert", ["certification","organization","date","url"])
            data["achievements"] = [{"text":v.strip()} for v in request.form.get("achievements", "").splitlines() if v.strip()]; session.modified=True
            return redirect(url_for("step", number=8))
        else:
            data["languages"] = [{"text":v.strip()} for v in request.form.get("languages", "").splitlines() if v.strip()]
            data["interests"] = [{"text":v.strip()} for v in request.form.get("interests", "").splitlines() if v.strip()]
            data["volunteer"] = rows("vol", ["title","organization","duration","details"])
            data["publications"] = rows("pub", ["title","details","url"])
            data["custom"] = rows("custom", ["title","text"]); session.modified=True
            return redirect(url_for("select_template"))
    return render_template("step.html", number=number, steps=STEPS, data=data)

@app.route("/templates", methods=["GET","POST"])
def select_template():
    if request.method == "POST":
        chosen = request.form.get("template")
        if chosen not in {x["id"] for x in TEMPLATES}: abort(400)
        session["template"] = chosen
        return redirect(url_for("customize"))
    return render_template("templates.html", templates=TEMPLATES, selected=session.get("template", "modern"))

@app.route("/customize", methods=["GET","POST"])
def customize():
    data = get_data()
    defaults = {"font":"Inter", "font_size":10, "heading_size":16, "text_color":"#303638", "heading_color":"#202b31", "accent":"#334b5c", "visible_sections":["summary","experience","education","skills","projects","certifications","achievements","languages","interests","volunteer","publications","custom"], "section_order":["summary","experience","education","skills","projects","certifications","achievements","languages","interests","volunteer","publications","custom"], "photo_visible":True,"photo_position":"right","photo_size":100}
    settings = session.get("settings", defaults)
    if request.method == "POST":
        font = request.form.get("font", "Inter")
        if font not in ALLOWED_FONTS: font = "Inter"
        settings = {"font":font, "font_size":request.form.get("font_size",10), "heading_size":request.form.get("heading_size",16), "text_color":request.form.get("text_color","#303638"), "heading_color":request.form.get("heading_color","#202b31"), "accent":request.form.get("accent","#334b5c"), "visible_sections":request.form.getlist("visible_sections"), "section_order":[x for x in request.form.get("section_order", "").split(",") if x], "photo_visible":"photo_visible" in request.form, "photo_position":request.form.get("photo_position","right"), "photo_size":request.form.get("photo_size",100)}
        session["settings"] = settings; session.modified=True
        if request.form.get("action") == "finish": return redirect(url_for("preview"))
    sections = ["summary","experience","education","skills","projects","certifications","achievements","languages","interests","volunteer","publications","custom"]
    return render_template("customize.html", data=data, settings=settings, sections=sections, template_id=session.get("template", "modern"), warning_count=len(check_resume(data)))

@app.route("/preview")
def preview():
    data=get_data(); warnings=check_resume(data)
    return render_template("preview.html", data=data, settings=session.get("settings", {}), template_id=session.get("template","modern"), warnings=warnings)

@app.route("/download")
def download():
    data=get_data(); stream=BytesIO()
    create_pdf(stream, data, session.get("template","modern"), session.get("settings",{}), UPLOADS)
    stream.seek(0)
    return send_file(stream, as_attachment=True, download_name="resume.pdf", mimetype="application/pdf")

@app.route("/remove-photo", methods=["POST"])
def remove_photo():
    data=get_data(); photo=data.get("personal",{}).pop("photo",None)
    if photo: (UPLOADS/photo).unlink(missing_ok=True)
    session.modified=True
    return redirect(request.referrer or url_for("step",number=1))

@app.route("/photo/<filename>")
def photo(filename):
    # Only serve photos referenced by this browser session.
    if filename != session.get("resume", {}).get("personal", {}).get("photo"): abort(404)
    return send_file(UPLOADS / filename, mimetype="image/jpeg", max_age=0)

@app.route("/edit")
def edit(): return redirect(url_for("step",number=1))

@app.after_request
def no_store(response):
    response.headers["Cache-Control"] = "no-store"
    return response

if __name__ == "__main__":
    app.run(debug=True)
