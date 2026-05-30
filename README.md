# Face Recognition Digital Librarian Kiosk

This repository contains a production-style Django REST backend and Streamlit kiosk interface for an autonomous face recognition and barcode-driven library lending system.

## Quick Start

1. Create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

2. Install the Python dependencies:

```powershell
pip install -r requirements.txt
```

3. Run Django migrations and start the backend server:

```powershell
python manage.py migrate
python manage.py createsuperuser  # optional
python manage.py runserver
```

4. Start the kiosk UI in another terminal:

```powershell
streamlit run streamlit_kiosk.py
```

5. Open the browser at the Streamlit URL shown in the terminal (typically `http://localhost:8501`).

## Architecture Overview

- `librarybot_web/` — Django project configuration and settings.
- `bot/` — API app containing models, serializers, endpoints, utilities, templates, and static kiosk UI assets.
- `streamlit_kiosk.py` — Streamlit-based kiosk frontend.
- `requirements.txt` — backend and kiosk dependencies.
- `data/library.db` — SQLite database file created after migration.

## Core Features

- Face login using `face-recognition` and Euclidean vector matching with a strict threshold.
- Custom face print serialization from 128-d NumPy arrays into JSON strings for persistent storage.
- Barcode ISBN scanning with `pyzbar` to support autonomous book checkout.
- Book catalog management with shelf row/column layout and stock count tracking.
- Automated active school session validation and fraud blocking.
- Secure checkout flow that decrements inventory and logs 14-day loan transactions.
- Streamlit kiosk UI with camera capture, flow guidance, and Tailwind-style presentation.

## API Endpoints

- `POST /api/v1/gatekeeper/face-auth/` — authenticates a student by face snapshot.
- `POST /api/v1/lending/checkout/` — accepts a barcode image and student ID, then issues a loan.
- `GET /api/v1/session/status/` — returns the current active school session windows.
- `GET /api/v1/catalog/` — returns the current book catalog.

## Running the Backend

```powershell
python manage.py migrate
python manage.py runserver
```

Then visit `http://127.0.0.1:8000/` for the web kiosk frontend or use the Streamlit kiosk interface.

## Running the Streamlit Kiosk

```powershell
streamlit run streamlit_kiosk.py
```

The kiosk interface supports:

- Live face capture for secure authentication.
- Physical barcode scanning from the webcam.
- Real-time due date display and shelf location confirmation.
- Session state management and sign-out.

## Notes on Face Enrollment

Face vectors are stored as JSON strings in the database. To register new students, add face encodings using the Django admin or a custom enrollment workflow.

## System Requirements

- Python 3.10+ recommended
- Webcam access for browser/Streamlit capture
- `dlib`/`face-recognition` dependencies require `cmake` and a C++ build environment on some platforms
- `pyzbar` may require a native zbar library on Linux/macOS

## Troubleshooting

- `ModuleNotFoundError: face_recognition` — install `cmake`, `dlib`, and `face-recognition`.
- `ModuleNotFoundError: pyzbar` — install `pyzbar`; on Linux install `libzbar0`.
- Camera access denied — allow the browser to use the webcam.
- Session blocked as `SECURITY_FRAUD` — the detected profile is not matched to the current active school session.

## Next Steps

- Add an enrollment endpoint for face print capture.
- Extend the frontend with user loan history and automated return reminders.
- Harden production deployment with HTTPS and CSRF protections.
