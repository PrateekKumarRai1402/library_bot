Library Bot — Django Web Conversion
=================================

This workspace contains a Django-based web version of the Library Bot prototype.

Quick start (development):

1. Create and activate a virtualenv (recommended):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

2. Install dependencies:

```powershell
pip install -r requirements.txt
```

3. Run migrations and start the dev server:

```powershell
python manage.py migrate
python manage.py createsuperuser  # optional: create admin user
python manage.py runserver
```

4. Open http://127.0.0.1:8000/ in a modern browser. Use the Admin panel at /admin/.

Notes:
- Face recognition and barcode decoding run server-side upon image upload. Ensure `registered_faces/` contains representative images (e.g. `Rahul.jpg`).
- Browser microphone uses the Web Speech API for speech-to-text and browser SpeechSynthesis for TTS.
- For AI-enhanced conversational replies, integrate an external API (OpenAI or Hugging Face); see `bot/views.py` for the chat endpoint.
# 📚 Library Bot (P07) — Setup & Usage Guide

## Project Structure

```
library_bot/
├── main.py                        ← Entry point
├── requirements.txt               ← pip dependencies
├── library_bot.log                ← Runtime log (auto-created)
├── data/
│   └── library.db                 ← SQLite database (auto-created)
├── registered_faces/              ← Place user face images here
│   ├── Rahul.jpg
│   └── Priya.jpg
└── modules/
    ├── __init__.py
    ├── database.py                ← SQLite ledger (users/books/loans)
    ├── biometric_auth.py          ← Face-ID via webcam
    ├── barcode_scanner.py         ← ISBN scanning via webcam + pyzbar
    ├── voice_nlp.py               ← Mic input + intent parsing + TTS
    ├── transaction_manager.py     ← Issue/Return business logic
    └── dashboard.py               ← Tkinter admin dashboard (main UI)
```

---

## 1 · Prerequisites

| Requirement | Notes |
|-------------|-------|
| Python 3.9+ | Tested on 3.10 / 3.11 |
| Webcam | USB or built-in |
| Microphone | Built-in or USB |
| Speakers | For TTS output |
| cmake + C++ build tools | Required by `dlib` → `face-recognition` |

### Windows (cmake + dlib pre-built wheels)
```
pip install cmake
pip install dlib
pip install face-recognition
```

### Linux
```
sudo apt-get install python3-dev cmake build-essential libboost-all-dev
```

### macOS
```
brew install cmake boost
```

---

## 2 · Installation

```bash
# 1. Clone / unzip the project
cd library_bot

# 2. Create a virtual environment (recommended)
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. (Linux) Install pyzbar system library
sudo apt-get install libzbar0
```

---

## 3 · Registering Faces

Place a clear, well-lit `.jpg` or `.png` face photograph named after the
user in the `registered_faces/` folder:

```
registered_faces/
├── Rahul.jpg      ← logs in as "Rahul"
└── Priya.jpg      ← logs in as "Priya"
```

The file name (without extension) becomes the user name matched in the DB.

Alternatively, click **Add User** in the dashboard and use **Face Login**
which will capture a new face on-the-fly (see `FaceAuthenticator.register_face`).

---

## 4 · Running the Application

```bash
python main.py
```

The Tkinter dashboard will open.  Demo data (7 books, 3 users) is seeded
automatically on first run.

---

## 5 · Hands-Free Workflow

### Step 1 — Authenticate
1. Click **🔒 Face Login**.
2. Look at the webcam — your face is matched against `registered_faces/`.
3. On success, the top-right shows your name.

### Step 2 — Scan a Book
1. Click **📷 Scan ISBN**.
2. Hold the book's barcode up to the webcam.
3. The decoded ISBN appears below the camera preview.

### Step 3 — Voice Commands
Click **🎙 Voice Command** and say one of:

| Intent | Example utterance |
|--------|-------------------|
| Search | *"Is there a book on machine learning?"* |
| Issue  | *"Issue this book"* / *"Borrow this book"* |
| Return | *"Return this book"* |
| Status | *"What books do I have?"* / *"My fines"* |
| Help   | *"Help"* |
| Quit   | *"Quit"* / *"Goodbye"* |

---

## 6 · Database Schema

```sql
users       (user_id, name, face_path, email, joined_on)
books       (book_id, isbn, title, author, genre, available)
issued_logs (log_id, user_id, book_id, issue_date, due_date,
             return_date, fine_amount, condition, status)
```

Fine rate: **₹5.00 / day** overdue.  Loan period: **14 days**.

---

## 7 · Module Summary

| Module | Class | Purpose |
|--------|-------|---------|
| `database.py` | `DatabaseManager` | All SQLite CRUD + fine calculation |
| `biometric_auth.py` | `FaceAuthenticator` | Webcam face-recognition login |
| `barcode_scanner.py` | `BarcodeScanner` | Webcam ISBN barcode decoding |
| `voice_nlp.py` | `SpeechListener`, `TextToSpeech` | Mic input + intent parsing + TTS |
| `transaction_manager.py` | `TransactionManager` | Issue/Return business logic |
| `dashboard.py` | `LibraryBotDashboard` | Tkinter GUI dashboard |

---

## 8 · Troubleshooting

| Problem | Fix |
|---------|-----|
| `ModuleNotFoundError: face_recognition` | `pip install cmake dlib face-recognition` |
| `ModuleNotFoundError: pyzbar` | `pip install pyzbar` + Linux: `sudo apt-get install libzbar0` |
| Microphone not found | Check OS microphone permissions; install `pyaudio` |
| TTS not speaking | `pip install pyttsx3`; on Linux: `sudo apt-get install espeak` |
| Camera blank / no preview | Ensure PIL is installed: `pip install Pillow` |
| Google Speech fails | Check internet; or use `use_sphinx=True` for offline mode |
