import base64
import io
import logging
from datetime import date, timedelta

from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

from .models import User, Book, IssuedLog

logger = logging.getLogger('LibraryBot.Web')

# Fine and loan settings (keep consistent with desktop app)
DAILY_FINE_RATE = 5.0
LOAN_DAYS = 14


def index(request):
    return render(request, 'bot/index.html')


def _match_face(image_file) -> str | None:
    try:
        import face_recognition
        from PIL import Image
        img = face_recognition.load_image_file(image_file)
        encs = face_recognition.face_encodings(img)
        if not encs:
            return None

        target = encs[0]
        # Compare with registered faces in registered_faces/
        import os
        faces_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'registered_faces')
        if not os.path.isdir(faces_dir):
            return None
        for fname in os.listdir(faces_dir):
            if not fname.lower().endswith(('.jpg', '.png', '.jpeg')):
                continue
            fpath = os.path.join(faces_dir, fname)
            try:
                known = face_recognition.load_image_file(fpath)
                encs2 = face_recognition.face_encodings(known)
                if not encs2:
                    continue
                matches = face_recognition.compare_faces([encs2[0]], target, tolerance=0.55)
                if matches[0]:
                    return os.path.splitext(fname)[0]
            except Exception:
                continue
    except Exception as exc:
        logger.error('Face match error: %s', exc)
    return None


def _decode_barcode(image_file) -> str | None:
    try:
        from pyzbar.pyzbar import decode
        from PIL import Image
        img = Image.open(image_file).convert('RGB')
        res = decode(img)
        if not res:
            return None
        return res[0].data.decode('utf-8').strip()
    except Exception as exc:
        logger.error('Barcode decode error: %s', exc)
        return None


@csrf_exempt
def api_face_auth(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=400)
    img = request.FILES.get('image')
    if not img:
        return JsonResponse({'error': 'image file required'}, status=400)
    name = _match_face(img)
    return JsonResponse({'name': name})


@csrf_exempt
def api_barcode_scan(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=400)
    img = request.FILES.get('image')
    if not img:
        return JsonResponse({'error': 'image file required'}, status=400)
    isbn = _decode_barcode(img)
    return JsonResponse({'isbn': isbn})


@csrf_exempt
def api_search(request):
    q = request.GET.get('q', '')
    if not q:
        return JsonResponse({'results': []})
    books = Book.objects.filter(title__icontains=q) | Book.objects.filter(author__icontains=q) | Book.objects.filter(genre__icontains=q) | Book.objects.filter(isbn__icontains=q)
    out = [{'title': b.title, 'author': b.author, 'isbn': b.isbn, 'available': b.available} for b in books[:50]]
    return JsonResponse({'results': out})


@csrf_exempt
def api_issue(request):
    data = request.POST
    user_name = data.get('user')
    isbn = data.get('isbn')
    if not user_name or not isbn:
        return JsonResponse({'error': 'user and isbn required'}, status=400)
    try:
        user = User.objects.get(name=user_name)
        book = Book.objects.get(isbn=isbn)
    except User.DoesNotExist:
        return JsonResponse({'error': 'user not found'}, status=404)
    except Book.DoesNotExist:
        return JsonResponse({'error': 'book not found'}, status=404)
    if not book.available:
        return JsonResponse({'error': 'book not available'}, status=400)
    issue_date = date.today()
    due = issue_date + timedelta(days=LOAN_DAYS)
    tx = IssuedLog.objects.create(user=user, book=book, issue_date=issue_date, due_date=due)
    book.available = False
    book.save()
    return JsonResponse({'message': f"Issued '{book.title}' to {user.name}", 'due_date': due.isoformat()})


@csrf_exempt
def api_return(request):
    data = request.POST
    user_name = data.get('user')
    isbn = data.get('isbn')
    if not user_name or not isbn:
        return JsonResponse({'error': 'user and isbn required'}, status=400)
    try:
        user = User.objects.get(name=user_name)
        book = Book.objects.get(isbn=isbn)
    except (User.DoesNotExist, Book.DoesNotExist):
        return JsonResponse({'error': 'user or book not found'}, status=404)
    loan = IssuedLog.objects.filter(user=user, book=book, status='Issued').first()
    if not loan:
        return JsonResponse({'error': 'no active loan found'}, status=404)
    today = date.today()
    overdue = max(0, (today - loan.due_date).days)
    fine = round(overdue * DAILY_FINE_RATE, 2)
    loan.return_date = today
    loan.fine_amount = fine
    loan.status = 'Returned'
    loan.save()
    book.available = True
    book.save()
    return JsonResponse({'message': f"Returned '{book.title}'. Fine: ₹{fine}", 'fine': fine})


@csrf_exempt
def api_chat(request):
    import json
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=400)
    payload = json.loads(request.body.decode('utf-8'))
    text = payload.get('message', '')
    user = payload.get('user')

    # Basic intent parsing via regex
    import re
    t = text.lower()
    if re.search(r"(?:is there|do you have|search for|find|look for)", t):
        # search
        m = re.search(r"(?:on|about)\s+(.+)", t)
        q = m.group(1) if m else text
        books = Book.objects.filter(title__icontains=q)[:5]
        if not books:
            reply = f"I couldn't find books for '{q}'."
        else:
            lines = [f"Found {books.count()} result(s):"]
            for b in books:
                status = 'Available' if b.available else 'Checked out'
                lines.append(f"{b.title} by {b.author} — {status}")
            reply = '\n'.join(lines)
        return JsonResponse({'reply': reply})

    if re.search(r"\b(issue|borrow|checkout|return)\b", t):
        # direct commands that require scanned ISBN in frontend; instruct user
        return JsonResponse({'reply': 'Please scan the book barcode first, then say issue or return.'})

    if re.search(r"(my loans|status|what books do i have)", t):
        if not user:
            return JsonResponse({'reply': 'Please authenticate first via Face Login.'})
        try:
            u = User.objects.get(name=user)
        except User.DoesNotExist:
            return JsonResponse({'reply': 'User not found.'})
        loans = IssuedLog.objects.filter(user=u, status='Issued')
        if not loans:
            return JsonResponse({'reply': f'{user} has no active loans.'})
        lines = [f'{user} has {loans.count()} active loan(s):']
        for loan in loans:
            dd = loan.due_date.isoformat()
            lines.append(f"{loan.book.title} — due {dd}")
        return JsonResponse({'reply': '\n'.join(lines)})

    # Fallback: optional AI integration (developer can configure HF / OpenAI keys via env)
    # For now, echo politely
    return JsonResponse({'reply': f"Sorry, I didn't understand '{text}'. Try 'Search for <topic>' or 'What books do I have'."})
