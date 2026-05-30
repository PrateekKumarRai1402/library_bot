from django.contrib import admin

from .models import BookItem, LoanRecord, SecurityAudit, StudentProfile


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = ('student_id', 'full_name', 'grade', 'section', 'academic_session', 'registered_at')
    search_fields = ('student_id', 'first_name', 'last_name', 'academic_session')
    list_filter = ('grade', 'section')


@admin.register(BookItem)
class BookItemAdmin(admin.ModelAdmin):
    list_display = ('isbn', 'title', 'author', 'stock_count', 'total_stock', 'shelf_location')
    search_fields = ('title', 'author', 'isbn')
    list_filter = ('genre',)


@admin.register(LoanRecord)
class LoanRecordAdmin(admin.ModelAdmin):
    list_display = ('reference_code', 'student', 'book', 'issued_at', 'due_at', 'returned_at', 'status', 'fine_amount')
    list_filter = ('status',)
    search_fields = ('reference_code', 'student__student_id', 'student__last_name', 'book__title')


@admin.register(SecurityAudit)
class SecurityAuditAdmin(admin.ModelAdmin):
    list_display = ('event_time', 'student', 'event_type', 'outcome')
    list_filter = ('event_type', 'outcome')
    search_fields = ('details',)
