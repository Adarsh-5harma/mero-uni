from django.contrib import admin, messages
from .models import Program, Semester, Subject, ResourceType, Resource, Bookmark

@admin.register(Program)
class ProgramAdmin(admin.ModelAdmin):
    list_display = ['code', 'name', 'institute', 'degree_level', 'total_semesters', 'is_active']
    list_filter = ['institute', 'degree_level', 'is_active']
    search_fields = ['name', 'code']
    ordering = ['institute', 'name']

@admin.register(Semester)
class SemesterAdmin(admin.ModelAdmin):
    list_display = ['program', 'number', 'name']
    list_filter = ['program__institute', 'program', 'number']
    search_fields = ['name', 'program__name', 'program__code']
    ordering = ['program', 'number']

@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ['code', 'name', 'semester']
    list_filter = ['semester__program', 'semester']
    search_fields = ['name', 'code', 'description']
    ordering = ['semester', 'name']

@admin.register(ResourceType)
class ResourceTypeAdmin(admin.ModelAdmin):
    list_display = ['name', 'description']
    search_fields = ['name', 'description']

@admin.action(description='Approve selected resources')
def approve_resources(modeladmin, request, queryset):
    updated = queryset.update(status=Resource.Status.APPROVED)
    modeladmin.message_user(request, f'{updated} resource(s) approved.', messages.SUCCESS)


@admin.action(description='Reject selected resources')
def reject_resources(modeladmin, request, queryset):
    updated = queryset.update(status=Resource.Status.REJECTED)
    modeladmin.message_user(request, f'{updated} resource(s) rejected.', messages.WARNING)


@admin.register(Resource)
class ResourceAdmin(admin.ModelAdmin):
    list_display = ['title', 'subject', 'resource_type', 'uploaded_by', 'status', 'uploaded_at', 'download_count']
    list_filter = ['status', 'resource_type', 'subject__semester', 'subject', 'is_active', 'uploaded_at']
    search_fields = ['title', 'description', 'subject__name', 'subject__code']
    readonly_fields = ['uploaded_at', 'updated_at', 'download_count']
    ordering = ['-uploaded_at']
    actions = [approve_resources, reject_resources]
    list_per_page = 25
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('title', 'description', 'subject', 'resource_type')
        }),
        ('File', {
            'fields': ('file',)
        }),
        ('Status', {
            'fields': ('status', 'moderation_note', 'is_active')
        }),
        ('Metadata', {
            'fields': ('uploaded_by', 'uploaded_at', 'updated_at', 'download_count'),
            'classes': ('collapse',)
        }),
    )
    
    def save_model(self, request, obj, form, change):
        if not change:  # If creating new object
            obj.uploaded_by = request.user
        super().save_model(request, obj, form, change)

@admin.register(Bookmark)
class BookmarkAdmin(admin.ModelAdmin):
    list_display = ['user', 'resource', 'created_at']
    search_fields = ['user__username', 'resource__title']

