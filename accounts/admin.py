from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User

@admin.register(User)
class MeroUniUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ('Academic profile', {'fields': ('role', 'institute', 'department', 'year_level', 'current_semester')}),
        ('Google account', {'fields': ('google_sub',)}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Academic profile', {'fields': ('email', 'role', 'institute', 'current_semester')}),
    )
    list_display = UserAdmin.list_display + ('role', 'institute', 'current_semester')
    list_filter = UserAdmin.list_filter + ('role',)
    readonly_fields = ('google_sub',)
