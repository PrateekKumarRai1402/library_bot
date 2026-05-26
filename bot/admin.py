from django.contrib import admin
from .models import User, Book, IssuedLog


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'email', 'joined_on')


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'author', 'isbn', 'available')
    search_fields = ('title', 'author', 'isbn')


@admin.register(IssuedLog)
class IssuedLogAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'book', 'issue_date', 'due_date', 'return_date', 'fine_amount', 'status')
    list_filter = ('status',)
