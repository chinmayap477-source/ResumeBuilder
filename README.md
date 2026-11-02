# Resume Builder

A small, session based Flask application for creating a professional resume and exporting it as a selectable, A4 PDF. It has no account system or database. Resume information and photo references are kept in the signed browser session; uploaded photos are stored temporarily and stale files are removed after two hours.

## Requirements

- Python 3.10 or newer
- pip

## Run locally

Open a terminal in this folder and run:

```bash
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS / Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000. Flask's development server is intended for local coursework use. Set `FLASK_SECRET_KEY` to a long random value and configure a production WSGI server before hosting publicly.

## Deploy

The project includes a `Procfile`, `wsgi.py`, and `Dockerfile` for common Python hosting platforms. For a container deployment, build from this folder and set a strong, persistent `FLASK_SECRET_KEY` in the host's environment settings. The app listens on the host-provided `PORT` (or 8080 in a local container).

Keep it to one running process and one replica: session data is held in memory and is intentionally temporary, so a restart clears active sessions. Uploaded photos are temporary files and may be cleared when the host replaces the container. No database or persistent volume is required for the intended workflow.

### Free Render deployment

`render.yaml` defines a free Python web service. To deploy it, put this project folder in a Git repository, push it to GitHub or another supported Git provider, then create a Blueprint in the Render Dashboard and connect that repository. Render will read the Blueprint, install `requirements.txt`, generate `FLASK_SECRET_KEY`, and deploy the service.

Render's free web services sleep after 15 minutes without traffic and take about a minute to wake on the next visit. Their filesystem is temporary, so uploaded photos can disappear after a sleep, restart, or redeploy. That matches this app's no-permanent-storage workflow.

## Workflow

1. Enter personal details, summary, education, experience, skills, projects, credentials, and optional details.
2. Pick from six layouts: Modern Professional, Classic Professional, Fresher Academic, Fresher Modern, Corporate Executive, and Professional Experience.
3. Customize type, color, section visibility and order, and photo options in the live preview.
4. Review the basic information checker, edit as needed, then download the A4 PDF.

## Project structure

- `app.py` — Flask routes, session workflow, and request handling
- `templates/` — Jinja pages and resume renderer
- `static/` — responsive styling and repeatable form/live preview behavior
- `utils/validators.py` — email, phone, completeness, and small offline spelling checks
- `utils/image_handler.py` — image validation, conversion, and size limits
- `utils/pdf_generator.py` — ReportLab PDF creation
- `uploads/` — temporary normalized profile photos

The application uses an ephemeral server-side PDF buffer and no permanent resume store. Session data expires after two hours. The small spelling checker only flags a short list of common misspellings and is not a grammar checker.
