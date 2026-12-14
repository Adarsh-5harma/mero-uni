from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('institute/<str:code>/', views.institute_detail, name='institute_detail'),
    path('program/<int:program_id>/', views.program_detail, name='program_detail'),
    path('semester/<int:semester_id>/', views.semester_detail, name='semester_detail'),
    path('subject/<int:subject_id>/', views.subject_detail, name='subject_detail'),
    path('resource/<int:pk>/', views.resource_detail, name='resource_detail'),
    path('resource/<int:pk>/assistant/', views.resource_assistant, name='resource_assistant'),
    path('download/<int:pk>/', views.download_resource, name='download_resource'),
    path('resource/<int:pk>/preview/', views.preview_resource, name='preview_resource'),
    path('search/', views.search_resources, name='search_resources'),
    path('chat/', views.chat, name='chat'),
    path('chat/api/', views.chat_api, name='chat_api'),
    path('type/<str:type_slug>/', views.resources_by_type, name='resources_by_type'),
    path('about/', views.about, name='about'),
    path('submit/', views.submit_resource, name='submit_resource'),
    path('resource/<int:pk>/bookmark/', views.toggle_bookmark, name='toggle_bookmark'),
]

