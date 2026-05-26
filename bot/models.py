from django.db import models
from django.utils import timezone


class User(models.Model):
    name = models.CharField(max_length=150, unique=True)
    face_path = models.CharField(max_length=300, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    joined_on = models.DateField(default=timezone.now)

    def __str__(self):
        return self.name


class Book(models.Model):
    isbn = models.CharField(max_length=32, unique=True)
    title = models.CharField(max_length=300)
    author = models.CharField(max_length=200, blank=True, null=True)
    genre = models.CharField(max_length=120, blank=True, null=True)
    available = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.title} ({self.isbn})"


class IssuedLog(models.Model):
    STATUS_CHOICES = [('Issued', 'Issued'), ('Returned', 'Returned')]

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    issue_date = models.DateField(default=timezone.now)
    due_date = models.DateField()
    return_date = models.DateField(blank=True, null=True)
    fine_amount = models.DecimalField(max_digits=8, decimal_places=2, default=0.0)
    condition = models.CharField(max_length=50, default='Good')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='Issued')

    def __str__(self):
        return f"{self.user} - {self.book} [{self.status}]"
