from rest_framework import serializers

from .models import BookItem, LoanRecord, StudentProfile


class StudentProfileSerializer(serializers.ModelSerializer):
    session_label = serializers.CharField(source='session_label', read_only=True)
    full_name = serializers.CharField(source='full_name', read_only=True)

    class Meta:
        model = StudentProfile
        fields = [
            'student_id',
            'first_name',
            'last_name',
            'grade',
            'section',
            'academic_session',
            'email',
            'full_name',
            'session_label',
        ]


class BookItemSerializer(serializers.ModelSerializer):
    shelf_location = serializers.CharField(source='shelf_location', read_only=True)
    is_available = serializers.BooleanField(source='is_available', read_only=True)

    class Meta:
        model = BookItem
        fields = [
            'isbn',
            'title',
            'author',
            'genre',
            'description',
            'total_stock',
            'stock_count',
            'shelf_location',
            'is_available',
        ]


class LoanRecordSerializer(serializers.ModelSerializer):
    student = StudentProfileSerializer(read_only=True)
    book = BookItemSerializer(read_only=True)

    class Meta:
        model = LoanRecord
        fields = [
            'reference_code',
            'student',
            'book',
            'issued_at',
            'due_at',
            'returned_at',
            'status',
            'fine_amount',
        ]
