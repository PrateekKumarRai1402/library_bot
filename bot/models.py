import json
from datetime import timedelta

import numpy as np
from django.db import models
from django.utils import timezone


def serialize_face_print(face_vector: np.ndarray) -> str:
    array = np.asarray(face_vector, dtype=float)
    if array.shape != (128,):
        raise ValueError('Face print must be a 128-dimension vector')
    return json.dumps(array.tolist(), separators=(',', ':'))


def deserialize_face_print(serialized: str) -> np.ndarray:
    if not serialized:
        return None
    data = json.loads(serialized)
    array = np.asarray(data, dtype=float)
    if array.shape != (128,):
        raise ValueError('Stored face print must be 128-dimension')
    return array


class StudentProfile(models.Model):
    student_id = models.CharField(max_length=32, unique=True)
    first_name = models.CharField(max_length=80)
    last_name = models.CharField(max_length=80)
    grade = models.PositiveSmallIntegerField()
    section = models.CharField(max_length=8)
    email = models.EmailField(blank=True, null=True)
    academic_session = models.CharField(max_length=32, blank=True)
    face_print_json = models.TextField(blank=True, null=True)
    face_photo_path = models.CharField(max_length=300, blank=True, null=True)
    registered_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['grade', 'section', 'last_name', 'first_name']

    def __str__(self):
        return f'{self.full_name} [{self.student_id}]'

    @property
    def full_name(self) -> str:
        return f'{self.first_name} {self.last_name}'

    @property
    def session_label(self) -> str:
        return f'{self.grade}-{self.section}'

    @property
    def is_enrolled(self) -> bool:
        return bool(self.face_print_json)

    def set_face_print(self, face_vector: np.ndarray) -> None:
        self.face_print_json = serialize_face_print(face_vector)

    def get_face_print(self) -> np.ndarray:
        return deserialize_face_print(self.face_print_json)


class BookItem(models.Model):
    isbn = models.CharField(max_length=32, unique=True)
    title = models.CharField(max_length=300)
    author = models.CharField(max_length=200, blank=True, null=True)
    genre = models.CharField(max_length=120, blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    shelf_row = models.CharField(max_length=6)
    shelf_column = models.CharField(max_length=6)
    total_stock = models.PositiveIntegerField(default=1)
    stock_count = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['title', 'author']

    def __str__(self):
        return f'{self.title} ({self.isbn})'

    @property
    def shelf_location(self) -> str:
        return f'Row {self.shelf_row} · Column {self.shelf_column}'

    @property
    def is_available(self) -> bool:
        return self.stock_count > 0


class LoanRecord(models.Model):
    STATUS_CHOICES = [
        ('Active', 'Active'),
        ('Returned', 'Returned'),
        ('Security Fraud', 'Security Fraud'),
    ]

    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE)
    book = models.ForeignKey(BookItem, on_delete=models.CASCADE)
    issued_at = models.DateTimeField(default=timezone.now)
    due_at = models.DateTimeField()
    returned_at = models.DateTimeField(blank=True, null=True)
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default='Active')
    fine_amount = models.DecimalField(max_digits=8, decimal_places=2, default=0.0)
    reference_code = models.CharField(max_length=64, blank=True)

    class Meta:
        ordering = ['-issued_at']

    def __str__(self):
        return f'{self.student.full_name} → {self.book.title} [{self.status}]'

    @property
    def is_active(self) -> bool:
        return self.status == 'Active' and self.returned_at is None

    def mark_returned(self, return_date=None, fine=0.0):
        self.returned_at = return_date or timezone.now()
        self.fine_amount = fine
        self.status = 'Returned'
        self.save()

    def is_overdue(self) -> bool:
        return self.is_active and timezone.now() > self.due_at

    def compute_due_date(self):
        return self.issued_at + timedelta(days=14)


class SecurityAudit(models.Model):
    EVENT_TYPES = [
        ('Gatekeeper', 'Gatekeeper'),
        ('Lending', 'Lending'),
        ('Session Validation', 'Session Validation'),
        ('System', 'System'),
    ]
    OUTCOMES = [
        ('Success', 'Success'),
        ('Security Fraud', 'Security Fraud'),
        ('No Match', 'No Match'),
        ('Failure', 'Failure'),
    ]

    student = models.ForeignKey(StudentProfile, on_delete=models.SET_NULL, blank=True, null=True)
    event_time = models.DateTimeField(default=timezone.now)
    event_type = models.CharField(max_length=32, choices=EVENT_TYPES)
    outcome = models.CharField(max_length=32, choices=OUTCOMES)
    details = models.TextField(blank=True)

    class Meta:
        ordering = ['-event_time']

    def __str__(self):
        student_text = self.student.full_name if self.student else 'Unknown'
        return f'{self.event_time.isoformat()} | {student_text} | {self.outcome}'
