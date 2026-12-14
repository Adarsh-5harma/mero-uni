from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Count, Q
from django.core.paginator import Paginator
from django.http import FileResponse, Http404, JsonResponse
from django.urls import reverse
from django.views.decorators.http import require_POST
from django.conf import settings
import json
import os

from accounts.models import LTU_INSTITUTE_CHOICES
from .models import Program, Semester, Subject, Resource, ResourceType
from .models import Bookmark
from .forms import ResourceSubmissionForm
from .throttling import client_key, is_rate_limited

INSTITUTE_ICONS = {
    'ENG': 'bi-gear-wide-connected',
    'IT': 'bi-cpu',
    'AGRI': 'bi-flower1',
    'FOREST': 'bi-tree',
    'TOUR': 'bi-compass',
}

# Per-client limits for the endpoints that call the (expensive) AI service.
RATE_LIMIT_WINDOW_SECONDS = 5 * 60
SEARCH_RATE_LIMIT = 30
CHAT_RATE_LIMIT = 20

def visible_resources():
    return Resource.objects.filter(is_active=True, status=Resource.Status.APPROVED)

def home(request):
    """Home page view: browse institutes (faculties) first."""
    programs = Program.objects.filter(is_active=True)
    institute_cards = []
    for code, label in LTU_INSTITUTE_CHOICES:
        institute_programs = programs.filter(institute=code)
        institute_cards.append({
            'code': code,
            'label': label,
            'icon': INSTITUTE_ICONS.get(code, 'bi-mortarboard'),
            'program_count': institute_programs.count(),
            'semester_count': Semester.objects.filter(program__in=institute_programs).count(),
        })
    recent_resources = visible_resources().order_by('-uploaded_at')[:6]
    resource_types = ResourceType.objects.all()
    context = {
        'institute_cards': institute_cards,
        'recent_resources': recent_resources,
        'resource_types': resource_types,
    }
    return render(request, 'resources/home.html', context)

def institute_detail(request, code):
    """List the degree programs offered by one institute (faculty)."""
    institute_name = dict(LTU_INSTITUTE_CHOICES).get(code)
    if not institute_name:
        raise Http404("Institute not found")

    programs = (
        Program.objects.filter(institute=code, is_active=True)
        .annotate(
            subject_count=Count('semesters__subjects', distinct=True),
            resource_count=Count(
                'semesters__subjects__resources',
                filter=Q(
                    semesters__subjects__resources__is_active=True,
                    semesters__subjects__resources__status=Resource.Status.APPROVED,
                ),
                distinct=True,
            ),
        )
        .order_by('name')
    )
    context = {
        'institute_code': code,
        'institute_name': institute_name,
        'institute_icon': INSTITUTE_ICONS.get(code, 'bi-mortarboard'),
        'programs': programs,
    }
    return render(request, 'resources/institute_detail.html', context)

def program_detail(request, program_id):
    """Semester ladder for one degree program."""
    program = get_object_or_404(Program, pk=program_id, is_active=True)
    semesters = (
        program.semesters.annotate(
            subject_count=Count('subjects', distinct=True),
            resource_count=Count(
                'subjects__resources',
                filter=Q(
                    subjects__resources__is_active=True,
                    subjects__resources__status=Resource.Status.APPROVED,
                ),
                distinct=True,
            ),
        )
        .order_by('number')
    )
    context = {
        'program': program,
        'semesters': semesters,
    }
    return render(request, 'resources/program_detail.html', context)

def semester_detail(request, semester_id):
    """Semester detail page showing subjects"""
    semester = get_object_or_404(Semester.objects.select_related('program'), pk=semester_id)
    subjects = semester.subjects.annotate(resource_count=Count('resources')).order_by('name')

    context = {
        'semester': semester,
        'subjects': subjects,
    }
    return render(request, 'resources/semester_detail.html', context)

def subject_detail(request, subject_id):
    """Subject detail page showing resources"""
    subject = get_object_or_404(Subject, id=subject_id)
    resources = visible_resources().filter(subject=subject).order_by('-uploaded_at')
    
    # Filter by resource type if specified
    resource_type = request.GET.get('type')
    if resource_type:
        resources = resources.filter(resource_type__name__icontains=resource_type)
    
    # Pagination
    paginator = Paginator(resources, 12)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    # Get all resource types for filtering
    resource_types = ResourceType.objects.all()
    
    context = {
        'subject': subject,
        'page_obj': page_obj,
        'resource_types': resource_types,
        'current_type': resource_type,
    }
    return render(request, 'resources/subject_detail.html', context)

def resource_detail(request, pk):
    """Resource detail page"""
    resource = get_object_or_404(visible_resources(), pk=pk)
    
    is_bookmarked = request.user.is_authenticated and Bookmark.objects.filter(
        user=request.user, resource=resource
    ).exists()
    related_resources = visible_resources().filter(subject=resource.subject).exclude(pk=resource.pk)[:5]
    context = {
        'resource': resource,
        'is_bookmarked': is_bookmarked,
        'related_resources': related_resources,
        'previewable': bool(resource.file) and os.path.splitext(
            resource.file.name
        )[1].lower() in PREVIEWABLE_EXTENSIONS,
    }
    return render(request, 'resources/resource_detail.html', context)

def download_resource(request, pk):
    """Download resource file"""
    resource = get_object_or_404(visible_resources(), pk=pk)
    
    # Get file path
    file_path = resource.file.path
    
    if os.path.exists(file_path):
        resource.increment_download_count()
        return FileResponse(open(file_path, 'rb'), as_attachment=True, filename=os.path.basename(file_path))
    else:
        raise Http404("File not found")


# Only these types are safe (and useful) to render inline in the browser.
PREVIEWABLE_EXTENSIONS = {
    '.pdf': 'application/pdf',
    '.txt': 'text/plain',
}


def preview_resource(request, pk):
    """Serve a resource file inline so it can be previewed in an iframe."""
    resource = get_object_or_404(visible_resources(), pk=pk)
    if not resource.file:
        raise Http404("File not found")

    extension = os.path.splitext(resource.file.name)[1].lower()
    content_type = PREVIEWABLE_EXTENSIONS.get(extension)
    if not content_type:
        raise Http404("Preview is not available for this file type")

    file_path = resource.file.path
    if not os.path.exists(file_path):
        raise Http404("File not found")

    response = FileResponse(open(file_path, 'rb'), content_type=content_type)
    response['Content-Disposition'] = f'inline; filename="{os.path.basename(file_path)}"'
    return response

from .services import search_ai_service, ask_ai_service

def search_resources(request):
    query = request.GET.get('q', '')

    if query and is_rate_limited(
        client_key(request, 'search'), SEARCH_RATE_LIMIT, RATE_LIMIT_WINDOW_SECONDS
    ):
        return render(request, 'resources/search_results.html', {
            'query': query,
            'total_results': 0,
            'page_obj': [],
            'rate_limited': True,
        }, status=429)

    if query:
        # 1. Get semantic results from FastAPI
        ai_results = search_ai_service(query)
        
        # 2. Extract the resource IDs from the AI results
        resource_ids = [res['resource_id'] for res in ai_results]
        
        # 3. Fetch those specific resources from the database
        # We use 'in' to get them, but we want to keep the AI's ranking order!
        resources = Resource.objects.filter(pk__in=resource_ids, is_active=True, status='approved')
        
        # Re-sort them to match the AI's ranking
        resource_dict = {res.pk: res for res in resources}
        ranked_resources = [resource_dict[rid] for rid in resource_ids if rid in resource_dict]
        
        # Pagination logic (we just wrap our ranked list in a fake page_obj for the template)
        from django.core.paginator import Paginator
        paginator = Paginator(ranked_resources, 10) # 10 results per page
        page_number = request.GET.get('page')
        page_obj = paginator.get_page(page_number)
        
        context = {
            'page_obj': page_obj,
            'query': query,
            'total_results': len(ranked_resources),
        }
    else:
        # If no query, show all approved resources
        resources = Resource.objects.filter(is_active=True, status='approved')
        from django.core.paginator import Paginator
        paginator = Paginator(resources, 10)
        page_number = request.GET.get('page')
        page_obj = paginator.get_page(page_number)
        
        context = {
            'page_obj': page_obj,
            'query': query,
            'total_results': resources.count(),
        }

    return render(request, 'resources/search_results.html', context)

def resources_by_type(request, type_slug):
    """Browse resources by type, scoped to one institute (faculty)."""
    type_mapping = {
        'notes': 'Notes',
        'question-bank': 'Question Bank',
        'lab-solutions': 'Lab Solutions',
        'assignments': 'Assignments',
        'past-papers': 'Past Papers',
        'syllabus': 'Syllabus',
    }

    type_name = type_mapping.get(type_slug)
    if not type_name:
        raise Http404("Resource type not found")

    resource_type = get_object_or_404(ResourceType, name=type_name)
    resources = visible_resources().filter(resource_type=resource_type).order_by('-uploaded_at')

    # Institution is the first step: without it, show the selection screen.
    institution = request.GET.get('institution', '').strip().upper()
    institution_name = dict(LTU_INSTITUTE_CHOICES).get(institution)

    if not institution_name:
        counts = {
            row['subject__semester__program__institute']: row['total']
            for row in (
                resources.order_by()
                .values('subject__semester__program__institute')
                .annotate(total=Count('id'))
            )
        }
        institutes = [
            {
                'code': code,
                'label': label,
                'icon': INSTITUTE_ICONS.get(code, 'bi-mortarboard'),
                'resource_count': counts.get(code, 0),
            }
            for code, label in LTU_INSTITUTE_CHOICES
        ]
        return render(request, 'resources/select_institution.html', {
            'resource_type': resource_type,
            'institutes': institutes,
        })

    resources = resources.filter(subject__semester__program__institute=institution)

    # Only semesters that actually have this resource type in this institution.
    semester_numbers = sorted(set(
        resources.values_list('subject__semester__number', flat=True)
    ))

    semester = request.GET.get('semester', '').strip()
    if semester and semester not in {str(number) for number in semester_numbers}:
        semester = ''
    if semester:
        resources = resources.filter(subject__semester__number=semester)

    # Pagination
    paginator = Paginator(resources, 12)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'resource_type': resource_type,
        'page_obj': page_obj,
        'semesters': semester_numbers,
        'current_semester': semester,
        'current_institution': institution,
        'current_institution_name': institution_name,
    }
    return render(request, 'resources/resources_by_type.html', context)

def about(request):
    return render(request, 'resources/about.html')


@login_required
def submit_resource(request):
    if request.method == 'POST':
        form = ResourceSubmissionForm(request.POST, request.FILES)
        if form.is_valid():
            resource = form.save(commit=False)
            resource.uploaded_by = request.user
            resource.status = Resource.Status.PENDING
            resource.is_active = True
            resource.save()
            messages.success(request, 'Resource submitted and sent for review.')
            return redirect('profile')
    else:
        form = ResourceSubmissionForm()
    return render(request, 'resources/submit_resource.html', {'form': form})


@login_required
def toggle_bookmark(request, pk):
    if request.method != 'POST':
        raise Http404
    resource = get_object_or_404(visible_resources(), pk=pk)
    bookmark, created = Bookmark.objects.get_or_create(user=request.user, resource=resource)
    if not created:
        bookmark.delete()
        messages.info(request, 'Bookmark removed.')
    else:
        messages.success(request, 'Resource bookmarked.')
    return redirect('resource_detail', pk=pk)


CHAT_MAX_MESSAGE_LENGTH = 1000


def chat(request):
    """RAG-powered chat page grounded in the uploaded course materials."""
    initial_question = (request.GET.get('q') or '').strip()[:CHAT_MAX_MESSAGE_LENGTH]
    return render(request, 'resources/chat.html', {
        'max_message_length': CHAT_MAX_MESSAGE_LENGTH,
        'initial_question': initial_question,
    })


def resource_assistant(request, pk):
    """AI study assistant scoped to one resource."""
    resource = get_object_or_404(visible_resources(), pk=pk)
    initial_question = (request.GET.get('q') or '').strip()[:CHAT_MAX_MESSAGE_LENGTH]
    return render(request, 'resources/chat.html', {
        'max_message_length': CHAT_MAX_MESSAGE_LENGTH,
        'initial_question': initial_question,
        'assistant_resource': resource,
    })


@require_POST
def chat_api(request):
    """JSON endpoint used by the chat page: asks the RAG service and links citations."""
    if is_rate_limited(client_key(request, 'chat'), CHAT_RATE_LIMIT, RATE_LIMIT_WINDOW_SECONDS):
        return JsonResponse(
            {'error': 'You are sending messages too quickly. Please wait a few minutes.'},
            status=429,
        )

    try:
        payload = json.loads(request.body or b'{}')
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid request body.'}, status=400)
    if not isinstance(payload, dict):
        return JsonResponse({'error': 'Invalid request body.'}, status=400)

    message = (payload.get('message') or '').strip()
    if not message:
        return JsonResponse({'error': 'Type a question first.'}, status=400)
    if len(message) > CHAT_MAX_MESSAGE_LENGTH:
        return JsonResponse(
            {'error': f'Questions are limited to {CHAT_MAX_MESSAGE_LENGTH} characters.'},
            status=400,
        )

    history = [
        turn for turn in (payload.get('history') or [])
        if isinstance(turn, str) and turn.strip()
    ][-6:]

    resource_id = payload.get('resource_id')
    if resource_id is not None:
        try:
            resource_id = int(resource_id)
        except (TypeError, ValueError):
            return JsonResponse({'error': 'Invalid resource.'}, status=400)
        if not visible_resources().filter(pk=resource_id).exists():
            return JsonResponse({'error': 'Resource not found.'}, status=404)

    reply = ask_ai_service(message, history=history, resource_id=resource_id)
    if 'error' in reply:
        return JsonResponse(reply, status=503)

    # Only cite resources that exist and are publicly visible, with a stable order.
    resource_ids = set()
    for citation in reply['citations']:
        if not isinstance(citation, dict):
            continue
        try:
            resource_ids.add(int(citation.get('resource_id')))
        except (TypeError, ValueError):
            continue

    resource_map = {
        resource.pk: resource
        for resource in visible_resources().filter(pk__in=resource_ids)
    }

    citations = []
    seen_ids = set()
    for citation in reply['citations']:
        if not isinstance(citation, dict):
            continue
        try:
            resource_id = int(citation.get('resource_id'))
        except (TypeError, ValueError):
            continue
        if resource_id in seen_ids or resource_id not in resource_map:
            continue
        seen_ids.add(resource_id)
        resource = resource_map[resource_id]
        citations.append({
            'resource_id': resource.pk,
            'title': resource.title,
            'subject': resource.subject.name,
            'url': reverse('resource_detail', args=[resource.pk]),
            'snippet': (citation.get('snippet') or '')[:300],
        })

    return JsonResponse({
        'answer': reply['answer'],
        'citations': citations,
        'is_grounded': reply['is_grounded'],
    })

