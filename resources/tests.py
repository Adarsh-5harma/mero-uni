import json
from io import StringIO
from unittest.mock import patch

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.urls import reverse
import requests

from accounts.models import User
from .curriculum import CURRICULUM, PROGRAM_CODE, seed_curriculum
from .models import Bookmark, Program, Resource, ResourceType, Semester, Subject


class ResourceWorkflowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='student', password='strong-pass-123')
        self.program = Program.objects.create(
            name='Test Program', code='TEST-PROG', institute='IT',
        )
        self.semester = Semester.objects.create(
            number=1, name='First Semester', program=self.program,
        )
        self.subject = Subject.objects.create(name='Programming', code='TST101', semester=self.semester)
        self.resource_type = ResourceType.objects.create(name='Notes', slug='notes')

    def make_resource(self, status=Resource.Status.APPROVED):
        return Resource.objects.create(
            title='Python Notes', subject=self.subject, resource_type=self.resource_type,
            uploaded_by=self.user, status=status,
            file=SimpleUploadedFile('notes.pdf', b'%PDF test'),
        )

    def test_pending_resource_is_not_public(self):
        resource = self.make_resource(Resource.Status.PENDING)
        response = self.client.get(reverse('resource_detail', args=[resource.pk]))
        self.assertEqual(response.status_code, 404)

    def test_authenticated_student_submission_is_pending(self):
        self.client.login(username='student', password='strong-pass-123')
        response = self.client.post(reverse('submit_resource'), {
            'title': 'Algorithms', 'description': 'Revision notes',
            'subject': self.subject.pk, 'resource_type': self.resource_type.pk,
            'file': SimpleUploadedFile('algorithms.pdf', b'%PDF test'),
        })
        self.assertRedirects(response, reverse('profile'))
        submission = Resource.objects.get(title='Algorithms')
        self.assertEqual(submission.status, Resource.Status.PENDING)
        self.assertEqual(submission.uploaded_by, self.user)

    def test_user_can_add_and_remove_bookmark(self):
        resource = self.make_resource()
        self.client.login(username='student', password='strong-pass-123')
        url = reverse('toggle_bookmark', args=[resource.pk])
        self.client.post(url)
        self.assertTrue(Bookmark.objects.filter(user=self.user, resource=resource).exists())
        self.client.post(url)
        self.assertFalse(Bookmark.objects.filter(user=self.user, resource=resource).exists())

    def test_submission_rejects_unsupported_file(self):
        self.client.login(username='student', password='strong-pass-123')
        response = self.client.post(reverse('submit_resource'), {
            'title': 'Unsafe', 'subject': self.subject.pk,
            'resource_type': self.resource_type.pk,
            'file': SimpleUploadedFile('program.exe', b'not allowed'),
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Upload a PDF, Word, PowerPoint, or text document.')

    def test_public_resource_navigation_and_search(self):
        resource = self.make_resource()
        self.assertEqual(self.client.get(reverse('home')).status_code, 200)
        self.assertEqual(self.client.get(reverse('semester_detail', args=[self.semester.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse('subject_detail', args=[self.subject.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse('resource_detail', args=[resource.pk])).status_code, 200)
        with patch('resources.views.search_ai_service', return_value=[{'resource_id': resource.pk}]):
            search = self.client.get(reverse('search_resources'), {'q': 'Python'})
        self.assertContains(search, resource.title)

    def test_institute_page_lists_programs(self):
        response = self.client.get(reverse('institute_detail', args=['IT']))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.program.name)

    def test_unknown_institute_returns_404(self):
        self.assertEqual(self.client.get(reverse('institute_detail', args=['NOPE'])).status_code, 404)

    def test_program_page_lists_semesters(self):
        response = self.client.get(reverse('program_detail', args=[self.program.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.semester.name)

    def test_home_lists_institutes_once(self):
        response = self.client.get(reverse('home'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Institute of Engineering')
        self.assertContains(response, 'Institute of Tourism')

    def test_semester_numbers_are_unique_per_program(self):
        numbers = list(self.program.semesters.values_list('number', flat=True))
        self.assertEqual(len(numbers), len(set(numbers)))

    def test_download_responds_and_increments_counter(self):
        resource = self.make_resource()
        response = self.client.get(reverse('download_resource', args=[resource.pk]))
        self.assertEqual(response.status_code, 200)
        list(response.streaming_content)
        resource.refresh_from_db()
        self.assertEqual(resource.download_count, 1)

    def test_download_serves_as_attachment(self):
        resource = self.make_resource()

        response = self.client.get(reverse('download_resource', args=[resource.pk]))

        self.assertTrue(response['Content-Disposition'].startswith('attachment'))
        list(response.streaming_content)

    def test_preview_serves_pdf_inline(self):
        resource = self.make_resource()

        response = self.client.get(reverse('preview_resource', args=[resource.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertTrue(response['Content-Disposition'].startswith('inline'))
        list(response.streaming_content)

    def test_preview_allows_same_origin_framing(self):
        resource = self.make_resource()

        response = self.client.get(reverse('preview_resource', args=[resource.pk]))

        self.assertEqual(response['X-Frame-Options'], 'SAMEORIGIN')
        list(response.streaming_content)

    def test_pages_allow_same_origin_framing(self):
        response = self.client.get(reverse('home'))

        self.assertEqual(response['X-Frame-Options'], 'SAMEORIGIN')

    def test_preview_hides_pending_resources(self):
        resource = self.make_resource(status=Resource.Status.PENDING)

        response = self.client.get(reverse('preview_resource', args=[resource.pk]))

        self.assertEqual(response.status_code, 404)

    def test_preview_rejects_non_previewable_types(self):
        resource = self.make_resource()
        resource.file = SimpleUploadedFile('notes.docx', b'docx test')
        resource.save(update_fields=['file'])

        response = self.client.get(reverse('preview_resource', args=[resource.pk]))

        self.assertEqual(response.status_code, 404)

    def test_resource_detail_embeds_inline_preview(self):
        resource = self.make_resource()

        response = self.client.get(reverse('resource_detail', args=[resource.pk]))

        self.assertContains(response, reverse('preview_resource', args=[resource.pk]))
        self.assertContains(response, '<iframe')

    @patch('resources.views.search_ai_service')
    def test_search_results_are_deduplicated_by_resource(self, search):
        first = self.make_resource()
        second = Resource.objects.create(
            title='Second Notes', subject=self.subject, resource_type=self.resource_type,
            uploaded_by=self.user, file=SimpleUploadedFile('second.pdf', b'%PDF test'),
        )
        # Several chunks from the same resource, interleaved with another.
        search.return_value = [
            {'resource_id': first.pk, 'text': 'chunk 1'},
            {'resource_id': first.pk, 'text': 'chunk 2'},
            {'resource_id': second.pk, 'text': 'chunk 3'},
            {'resource_id': first.pk, 'text': 'chunk 4'},
        ]

        response = self.client.get(reverse('search_resources'), {'q': 'notes'})

        self.assertContains(response, first.title, count=1)
        self.assertContains(response, second.title, count=1)
        html = response.content.decode()
        # Best match keeps its position: the first-ranked resource is listed first.
        self.assertLess(html.index(first.title), html.index(second.title))

    def test_profile_and_submission_pages_render_when_logged_in(self):
        self.client.login(username='student', password='strong-pass-123')
        self.assertEqual(self.client.get(reverse('profile')).status_code, 200)
        self.assertEqual(self.client.get(reverse('submit_resource')).status_code, 200)


class CurriculumSeedTests(TestCase):
    expected_subjects = sum(len(courses) for courses in CURRICULUM.values())

    def setUp(self):
        self.program, _ = Program.objects.get_or_create(
            code=PROGRAM_CODE,
            defaults={
                'name': 'B.Tech in Computer Science & AI',
                'institute': 'IT',
            },
        )
        # Migration 0005 seeds the curriculum in the test database too;
        # start each test from an empty ladder (rolled back afterwards).
        Semester.objects.all().delete()

    def test_seed_creates_every_course_in_its_official_semester(self):
        stats = seed_curriculum(Program, Semester, Subject)

        self.assertEqual(stats['subjects_created'], self.expected_subjects)
        self.assertEqual(Subject.objects.count(), self.expected_subjects)
        self.assertEqual(Semester.objects.filter(program=self.program).count(), 8)

        semester_of = dict(Subject.objects.values_list('code', 'semester__number'))
        self.assertEqual(semester_of['BAI101'], 1)
        self.assertEqual(semester_of['BAINC1'], 4)
        self.assertEqual(semester_of['BAI355'], 6)
        self.assertEqual(semester_of['BAI406'], 7)
        self.assertEqual(semester_of['BAI499'], 8)

    def test_seed_is_idempotent(self):
        seed_curriculum(Program, Semester, Subject)
        stats = seed_curriculum(Program, Semester, Subject)

        self.assertEqual(stats['subjects_created'], 0)
        self.assertEqual(stats['subjects_updated'], 0)
        self.assertEqual(stats['semesters_created'], 0)
        self.assertEqual(Subject.objects.count(), self.expected_subjects)

    def test_seed_keeps_existing_descriptions_by_default(self):
        semester = Semester.objects.create(number=1, name='Semester 1', program=self.program)
        Subject.objects.create(
            name='Mathematics I', code='BAI101', semester=semester,
            description='Lecturer-authored description.',
        )

        seed_curriculum(Program, Semester, Subject)

        self.assertEqual(
            Subject.objects.get(code='BAI101').description,
            'Lecturer-authored description.',
        )

    def test_seed_fills_blank_descriptions(self):
        semester = Semester.objects.create(number=1, name='Semester 1', program=self.program)
        Subject.objects.create(name='Mathematics I', code='BAI101', semester=semester)

        seed_curriculum(Program, Semester, Subject)

        self.assertTrue(Subject.objects.get(code='BAI101').description)

    def test_update_descriptions_overwrites_existing_text(self):
        semester = Semester.objects.create(number=1, name='Semester 1', program=self.program)
        Subject.objects.create(
            name='Mathematics I', code='BAI101', semester=semester,
            description='Old text.',
        )

        seed_curriculum(Program, Semester, Subject, update_descriptions=True)

        self.assertNotEqual(Subject.objects.get(code='BAI101').description, 'Old text.')

    def test_seed_moves_subject_to_the_official_semester(self):
        wrong_semester = Semester.objects.create(number=8, name='Semester 8', program=self.program)
        Subject.objects.create(name='Mathematics I', code='BAI101', semester=wrong_semester)

        seed_curriculum(Program, Semester, Subject)

        self.assertEqual(Subject.objects.get(code='BAI101').semester.number, 1)

    def test_dry_run_reports_changes_without_writing(self):
        stats = seed_curriculum(Program, Semester, Subject, dry_run=True)

        self.assertEqual(stats['subjects_created'], self.expected_subjects)
        self.assertEqual(Subject.objects.count(), 0)

    def test_prune_removes_subjects_outside_the_curriculum(self):
        seed_curriculum(Program, Semester, Subject)
        semester = Semester.objects.get(program=self.program, number=1)
        Subject.objects.create(name='Legacy Programming', code='CSC101', semester=semester)
        Subject.objects.create(name='Junk', code='SB', semester=semester)
        Subject.objects.create(name='Calculus', code='MTH101', semester=semester)

        stats = seed_curriculum(Program, Semester, Subject, prune=True)

        self.assertEqual(stats['subjects_pruned'], 3)
        self.assertFalse(Subject.objects.filter(code__in=['CSC101', 'SB', 'MTH101']).exists())
        self.assertEqual(Subject.objects.count(), self.expected_subjects)

    def test_prune_only_touches_the_target_program(self):
        seed_curriculum(Program, Semester, Subject)
        other_program, _ = Program.objects.get_or_create(
            code='BTECH-IT',
            defaults={'name': 'B.Tech in Information Technology', 'institute': 'IT'},
        )
        other_semester = Semester.objects.create(
            number=1, name='Semester 1', program=other_program,
        )
        Subject.objects.create(name='IT Fundamentals', code='IT101', semester=other_semester)

        seed_curriculum(Program, Semester, Subject, prune=True)

        self.assertTrue(Subject.objects.filter(code='IT101').exists())

    def test_prune_cascades_resources_of_removed_subjects(self):
        seed_curriculum(Program, Semester, Subject)
        semester = Semester.objects.get(program=self.program, number=1)
        legacy = Subject.objects.create(name='Legacy', code='CSC101', semester=semester)
        user = User.objects.create_user(username='uploader', password='strong-pass-123')
        resource_type = ResourceType.objects.create(name='Notes', slug='notes')
        Resource.objects.create(
            title='Legacy notes', subject=legacy, resource_type=resource_type,
            uploaded_by=user, file=SimpleUploadedFile('legacy.pdf', b'%PDF test'),
        )

        seed_curriculum(Program, Semester, Subject, prune=True)

        self.assertFalse(Resource.objects.filter(title='Legacy notes').exists())

    def test_dry_run_with_prune_deletes_nothing(self):
        seed_curriculum(Program, Semester, Subject)
        semester = Semester.objects.get(program=self.program, number=1)
        Subject.objects.create(name='Legacy', code='CSC101', semester=semester)

        stats = seed_curriculum(Program, Semester, Subject, prune=True, dry_run=True)

        self.assertEqual(stats['subjects_pruned'], 1)
        self.assertTrue(Subject.objects.filter(code='CSC101').exists())

    def test_command_fails_cleanly_when_program_is_missing(self):
        Program.objects.all().delete()

        with self.assertRaises(CommandError):
            call_command('seed_curriculum')

    def test_command_seeds_the_curriculum(self):
        call_command('seed_curriculum')

        self.assertEqual(Subject.objects.count(), self.expected_subjects)


class ChatInterfaceTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(username='student', password='strong-pass-123')
        self.program = Program.objects.create(
            name='Chat Program', code='CHAT-PROG', institute='IT',
        )
        self.semester = Semester.objects.create(
            number=1, name='First Semester', program=self.program,
        )
        self.subject = Subject.objects.create(
            name='Programming', code='CHT101', semester=self.semester,
        )
        self.resource_type = ResourceType.objects.create(name='Notes', slug='notes')
        self.resource = Resource.objects.create(
            title='Python Notes', subject=self.subject, resource_type=self.resource_type,
            uploaded_by=self.user, file=SimpleUploadedFile('notes.pdf', b'%PDF test'),
        )

    def post_chat(self, payload):
        return self.client.post(
            reverse('chat_api'),
            data=json.dumps(payload),
            content_type='application/json',
        )

    def ai_reply(self, citations=None, is_grounded=True):
        return {
            'answer': 'A stack is LIFO [Resource: %s].' % self.resource.pk,
            'citations': citations if citations is not None else [
                {'resource_id': str(self.resource.pk), 'snippet': 'LIFO'},
            ],
            'is_grounded': is_grounded,
        }

    def test_chat_page_renders(self):
        response = self.client.get(reverse('chat'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'MeroUni Academic AI')

    def test_chat_page_prefills_question_from_query_string(self):
        response = self.client.get(reverse('chat'), {'q': 'What is a stack?'})

        self.assertContains(response, 'What is a stack?')

    def test_chat_page_truncates_very_long_prefill(self):
        response = self.client.get(reverse('chat'), {'q': 'x' * 5000})

        self.assertContains(response, 'x' * 1000)
        self.assertNotContains(response, 'x' * 1001)

    def test_home_page_offers_ai_learning_entry_points(self):
        response = self.client.get(reverse('home'))

        self.assertContains(response, 'AI-Powered Learning')
        self.assertContains(response, reverse('chat'))
        self.assertContains(response, 'Ask AI')

    @patch('resources.views.ask_ai_service')
    def test_chat_api_returns_answer_with_citation_links(self, ask):
        ask.return_value = self.ai_reply()

        response = self.post_chat({'message': 'What is a stack?'})

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['answer'], self.ai_reply()['answer'])
        self.assertTrue(body['is_grounded'])
        self.assertEqual(body['citations'], [{
            'resource_id': self.resource.pk,
            'title': 'Python Notes',
            'subject': 'Programming',
            'url': reverse('resource_detail', args=[self.resource.pk]),
            'snippet': 'LIFO',
        }])
        ask.assert_called_once_with('What is a stack?', history=[], resource_id=None)

    @patch('resources.views.ask_ai_service')
    def test_chat_api_drops_citations_for_missing_resources(self, ask):
        ask.return_value = self.ai_reply(citations=[
            {'resource_id': '999999', 'snippet': 'gone'},
        ])

        response = self.post_chat({'message': 'q'})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['citations'], [])

    @patch('resources.views.ask_ai_service')
    def test_chat_api_deduplicates_citations(self, ask):
        ask.return_value = self.ai_reply(citations=[
            {'resource_id': str(self.resource.pk), 'snippet': 'a'},
            {'resource_id': str(self.resource.pk), 'snippet': 'b'},
        ])

        response = self.post_chat({'message': 'q'})

        self.assertEqual(len(response.json()['citations']), 1)

    @patch('resources.views.ask_ai_service')
    def test_chat_api_forwards_recent_history(self, ask):
        ask.return_value = self.ai_reply()
        turns = [f'Student: question {i}' for i in range(8)]

        self.post_chat({'message': 'follow-up', 'history': turns})

        ask.assert_called_once_with('follow-up', history=turns[-6:], resource_id=None)

    @patch('resources.views.ask_ai_service')
    def test_chat_api_ignores_non_string_history(self, ask):
        ask.return_value = self.ai_reply()

        self.post_chat({'message': 'q', 'history': [{'role': 'user'}, 'valid turn', 42]})

        ask.assert_called_once_with('q', history=['valid turn'], resource_id=None)

    def test_chat_api_rejects_empty_message(self):
        response = self.post_chat({'message': '   '})

        self.assertEqual(response.status_code, 400)
        self.assertIn('Type a question', response.json()['error'])

    def test_chat_api_rejects_too_long_message(self):
        response = self.post_chat({'message': 'x' * 1001})

        self.assertEqual(response.status_code, 400)

    def test_chat_api_rejects_invalid_json(self):
        response = self.client.post(
            reverse('chat_api'), data='not json', content_type='application/json',
        )

        self.assertEqual(response.status_code, 400)

    @patch('resources.views.ask_ai_service')
    def test_chat_api_reports_service_failure(self, ask):
        ask.return_value = {'error': 'The AI service is offline.'}

        response = self.post_chat({'message': 'q'})

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()['error'], 'The AI service is offline.')

    def test_chat_api_requires_post(self):
        self.assertEqual(self.client.get(reverse('chat_api')).status_code, 405)

    def test_resource_detail_renders_for_authenticated_user(self):
        # Regression: the page linked to a removed 'resource_assistant' URL.
        self.client.force_login(self.user)

        response = self.client.get(reverse('resource_detail', args=[self.resource.pk]))

        self.assertEqual(response.status_code, 200)

    def test_resource_assistant_page_renders_for_resource(self):
        response = self.client.get(reverse('resource_assistant', args=[self.resource.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'AI Study Assistant')
        self.assertContains(response, 'Python Notes')

    def test_assistant_page_shows_generated_questions(self):
        self.resource.suggested_questions = ['What is sampling?', 'Explain standard error.']
        self.resource.save(update_fields=['suggested_questions'])

        response = self.client.get(reverse('resource_assistant', args=[self.resource.pk]))

        self.assertContains(response, 'What is sampling?')
        self.assertContains(response, 'Explain standard error.')
        self.assertNotContains(response, 'Generate exam questions')

    def test_assistant_page_falls_back_to_static_questions(self):
        response = self.client.get(reverse('resource_assistant', args=[self.resource.pk]))

        self.assertContains(response, 'Summarize this resource')

    def test_resource_assistant_returns_404_for_missing_resource(self):
        response = self.client.get(reverse('resource_assistant', args=[999999]))

        self.assertEqual(response.status_code, 404)

    def test_resource_assistant_hides_pending_resources(self):
        self.resource.status = Resource.Status.PENDING
        self.resource.save(update_fields=['status'])

        response = self.client.get(reverse('resource_assistant', args=[self.resource.pk]))

        self.assertEqual(response.status_code, 404)

    @patch('resources.views.ask_ai_service')
    def test_chat_api_scopes_to_resource(self, ask):
        ask.return_value = self.ai_reply()

        response = self.post_chat({'message': 'Summarize', 'resource_id': self.resource.pk})

        self.assertEqual(response.status_code, 200)
        ask.assert_called_once_with('Summarize', history=[], resource_id=self.resource.pk)

    @patch('resources.views.ask_ai_service')
    def test_chat_api_rejects_invisible_resource(self, ask):
        self.resource.status = Resource.Status.PENDING
        self.resource.save(update_fields=['status'])

        response = self.post_chat({'message': 'q', 'resource_id': self.resource.pk})

        self.assertEqual(response.status_code, 404)
        ask.assert_not_called()

    @patch('resources.views.ask_ai_service')
    def test_chat_api_rejects_invalid_resource_id(self, ask):
        response = self.post_chat({'message': 'q', 'resource_id': 'not-a-number'})

        self.assertEqual(response.status_code, 400)
        ask.assert_not_called()


class RateLimitTests(TestCase):
    def setUp(self):
        cache.clear()

    def post_chat(self, ip='127.0.0.1'):
        return self.client.post(
            reverse('chat_api'),
            data=json.dumps({'message': 'hello'}),
            content_type='application/json',
            REMOTE_ADDR=ip,
        )

    @patch('resources.views.ask_ai_service')
    @patch('resources.views.CHAT_RATE_LIMIT', 2)
    def test_chat_api_is_rate_limited(self, ask):
        ask.return_value = {'answer': 'a', 'citations': [], 'is_grounded': True}

        self.assertEqual(self.post_chat().status_code, 200)
        self.assertEqual(self.post_chat().status_code, 200)
        response = self.post_chat()

        self.assertEqual(response.status_code, 429)
        self.assertIn('too quickly', response.json()['error'])
        self.assertEqual(ask.call_count, 2)

    @patch('resources.views.ask_ai_service')
    @patch('resources.views.CHAT_RATE_LIMIT', 1)
    def test_chat_limit_is_per_client_address(self, ask):
        ask.return_value = {'answer': 'a', 'citations': [], 'is_grounded': True}

        self.assertEqual(self.post_chat(ip='10.0.0.1').status_code, 200)
        self.assertEqual(self.post_chat(ip='10.0.0.1').status_code, 429)
        self.assertEqual(self.post_chat(ip='10.0.0.2').status_code, 200)

    @patch('resources.views.search_ai_service')
    @patch('resources.views.SEARCH_RATE_LIMIT', 2)
    def test_search_is_rate_limited(self, search):
        search.return_value = []

        for _ in range(2):
            self.assertEqual(
                self.client.get(reverse('search_resources'), {'q': 'python'}).status_code,
                200,
            )
        response = self.client.get(reverse('search_resources'), {'q': 'python'})

        self.assertEqual(response.status_code, 429)
        self.assertContains(response, 'too quickly', status_code=429)
        self.assertEqual(search.call_count, 2)


class AiServiceClientTests(TestCase):
    @patch('resources.services.requests.post')
    def test_ask_ai_service_sends_resource_scope_and_history(self, post):
        from .services import ask_ai_service

        post.return_value.status_code = 200
        post.return_value.json.return_value = {
            'answer': 'a', 'citations': [], 'is_grounded': True,
        }

        result = ask_ai_service('q', history=['Student: hi'], resource_id=5)

        self.assertEqual(result, {'answer': 'a', 'citations': [], 'is_grounded': True})
        self.assertEqual(
            post.call_args.kwargs['json'],
            {'query': 'q', 'history': ['Student: hi'], 'resource_id': 5},
        )

    @override_settings(AI_SERVICE_URL='http://ai.internal:9999')
    @patch('resources.services.requests.post')
    def test_ai_service_url_comes_from_settings(self, post):
        from .services import RAG_TIMEOUT_SECONDS, ask_ai_service

        post.return_value.status_code = 200
        post.return_value.json.return_value = {
            'answer': 'a', 'citations': [], 'is_grounded': False,
        }

        ask_ai_service('q')

        self.assertEqual(post.call_args.args[0], 'http://ai.internal:9999/rag')
        self.assertEqual(post.call_args.kwargs['timeout'], RAG_TIMEOUT_SECONDS)

    @patch(
        'resources.services.requests.post',
        side_effect=requests.exceptions.ConnectionError,
    )
    def test_ask_ai_service_explains_offline_state(self, post):
        from .services import ask_ai_service

        result = ask_ai_service('q')

        self.assertIn('Ollama', result['error'])
        self.assertIn('FastAPI', result['error'])


class ResourceAdminActionTests(TestCase):
    def setUp(self):
        self.admin_user = User.objects.create_superuser(
            username='root', email='root@example.com', password='Strong-pass-123!',
        )
        self.client.force_login(self.admin_user)
        self.student = User.objects.create_user(username='susan', password='strong-pass-123')
        self.program = Program.objects.create(
            name='Admin Program', code='ADMIN-PROG', institute='IT',
        )
        self.semester = Semester.objects.create(
            number=1, name='Semester 1', program=self.program,
        )
        self.subject = Subject.objects.create(
            name='Programming', code='ADM101', semester=self.semester,
        )
        self.resource_type = ResourceType.objects.create(name='Notes', slug='notes')
        self.resource = Resource.objects.create(
            title='Pending notes', subject=self.subject, resource_type=self.resource_type,
            uploaded_by=self.student, status=Resource.Status.PENDING,
            file=SimpleUploadedFile('pending.pdf', b'%PDF test'),
        )

    def run_action(self, action):
        return self.client.post(
            reverse('admin:resources_resource_changelist'),
            {'action': action, '_selected_action': [str(self.resource.pk)]},
        )

    def test_approve_action(self):
        response = self.run_action('approve_resources')

        self.assertEqual(response.status_code, 302)
        self.resource.refresh_from_db()
        self.assertEqual(self.resource.status, Resource.Status.APPROVED)

    def test_reject_action(self):
        response = self.run_action('reject_resources')

        self.assertEqual(response.status_code, 302)
        self.resource.refresh_from_db()
        self.assertEqual(self.resource.status, Resource.Status.REJECTED)

    def test_status_is_visible_in_the_changelist(self):
        response = self.client.get(reverse('admin:resources_resource_changelist'))

        self.assertContains(response, 'Pending review')
        self.assertContains(response, 'Pending notes')


class VectorStoreSignalTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='student', password='strong-pass-123')
        self.program = Program.objects.create(
            name='Signal Program', code='SIG-PROG', institute='IT',
        )
        self.semester = Semester.objects.create(
            number=1, name='Semester 1', program=self.program,
        )
        self.subject = Subject.objects.create(
            name='Programming', code='SIG101', semester=self.semester,
        )
        self.resource_type = ResourceType.objects.create(name='Notes', slug='notes')
        self.resource = Resource.objects.create(
            title='Signal Notes', subject=self.subject, resource_type=self.resource_type,
            uploaded_by=self.user, file=SimpleUploadedFile('signal.pdf', b'%PDF test'),
        )

    @override_settings(TESTING=False)
    @patch('resources.signals.requests.delete')
    def test_deleting_resource_removes_it_from_vector_store(self, delete):
        pk = self.resource.pk

        self.resource.delete()

        delete.assert_called_once()
        self.assertTrue(delete.call_args.args[0].endswith(f'/resources/{pk}'))

    @override_settings(TESTING=False)
    @patch('resources.signals.requests.delete', side_effect=Exception('service down'))
    def test_vector_store_failure_does_not_block_deletion(self, delete):
        pk = self.resource.pk

        self.resource.delete()

        self.assertFalse(Resource.objects.filter(pk=pk).exists())

    @override_settings(TESTING=False)
    @patch('resources.signals.suggest_questions', return_value=[])
    @patch('resources.signals.requests.post')
    @patch('resources.signals.extract_pdf_metadata')
    def test_new_upload_is_ingested_as_multipart(self, extract, post, suggest):
        extract.return_value = {'resource_type': 'notes', 'subject': 'Programming'}
        post.return_value.status_code = 200

        resource = Resource.objects.create(
            title='New Upload', subject=self.subject, resource_type=self.resource_type,
            uploaded_by=self.user, file=SimpleUploadedFile('new.pdf', b'%PDF test'),
        )

        post.assert_called_once()
        self.assertTrue(post.call_args.args[0].endswith('/ingest'))
        self.assertIn('files', post.call_args.kwargs)
        self.assertEqual(post.call_args.kwargs['data']['resource_id'], resource.pk)
        self.assertEqual(post.call_args.kwargs['data']['subject'], 'Programming')
        self.assertEqual(post.call_args.kwargs['data']['semester'], 1)

    @override_settings(TESTING=False)
    @patch('resources.signals.requests.post')
    @patch('resources.signals.suggest_questions')
    @patch('resources.signals.extract_pdf_metadata')
    def test_upload_stores_suggested_questions(self, extract, suggest, post):
        extract.return_value = {'resource_type': 'notes', 'subject': 'Programming'}
        suggest.return_value = ['What is X?', 'Why Y?', 'How Z?']
        post.return_value.status_code = 200

        resource = Resource.objects.create(
            title='With Questions', subject=self.subject, resource_type=self.resource_type,
            uploaded_by=self.user, file=SimpleUploadedFile('questions.pdf', b'%PDF test'),
        )

        resource.refresh_from_db()
        self.assertEqual(resource.suggested_questions, ['What is X?', 'Why Y?', 'How Z?'])

    @patch('resources.signals.requests.delete')
    def test_no_ai_calls_during_tests_by_default(self, delete):
        self.resource.delete()

        delete.assert_not_called()


class CheckIngestionCommandTests(TestCase):
    @patch('resources.management.commands.check_ingestion.requests.get')
    def test_reports_chunk_count(self, get):
        get.return_value.status_code = 200
        get.return_value.json.return_value = {'resource_id': 38, 'chunks': 13}
        out = StringIO()

        call_command('check_ingestion', 38, stdout=out)

        self.assertIn('13 chunks indexed', out.getvalue())
        self.assertTrue(get.call_args.args[0].endswith('/resources/38/chunks'))

    @patch('resources.management.commands.check_ingestion.requests.get')
    def test_warns_when_no_chunks(self, get):
        get.return_value.status_code = 200
        get.return_value.json.return_value = {'resource_id': 99, 'chunks': 0}
        out = StringIO()

        call_command('check_ingestion', 99, stdout=out)

        self.assertIn('no chunks indexed', out.getvalue())

    @patch(
        'resources.management.commands.check_ingestion.requests.get',
        side_effect=requests.exceptions.ConnectionError,
    )
    def test_fails_cleanly_when_ai_service_is_down(self, get):
        with self.assertRaises(CommandError):
            call_command('check_ingestion', 38)

    @patch('resources.management.commands.check_ingestion.requests.get')
    def test_fails_on_error_response(self, get):
        get.return_value.status_code = 500
        get.return_value.text = 'boom'

        with self.assertRaises(CommandError):
            call_command('check_ingestion', 38)


class AboutPageTests(TestCase):
    def test_about_lists_only_the_lead_developer(self):
        response = self.client.get(reverse('about'))

        self.assertContains(response, 'Adarsh Sharma')
        self.assertContains(response, 'Mr_Ikigai')
        self.assertNotContains(response, 'Reetika Khadka')
        self.assertNotContains(response, 'Manas Rana')


class IngestResourcesCommandTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='student', password='strong-pass-123')
        self.program = Program.objects.create(
            name='Ingest Program', code='ING-PROG', institute='IT',
        )
        self.semester = Semester.objects.create(
            number=1, name='Semester 1', program=self.program,
        )
        self.subject = Subject.objects.create(
            name='Programming', code='ING101', semester=self.semester,
        )
        self.resource_type = ResourceType.objects.create(name='Notes', slug='notes')
        self.resource = Resource.objects.create(
            title='Indexed notes', subject=self.subject, resource_type=self.resource_type,
            uploaded_by=self.user, file=SimpleUploadedFile('notes.pdf', b'%PDF test'),
        )

    @patch('resources.management.commands.ingest_resources.requests.post')
    @patch('resources.management.commands.ingest_resources.requests.get')
    def test_ingests_resource_without_chunks(self, get, post):
        get.return_value.status_code = 200
        get.return_value.json.return_value = {'resource_id': self.resource.pk, 'chunks': 0}
        post.return_value.status_code = 200
        post.return_value.json.return_value = {
            'status': 'ingested', 'resource_id': self.resource.pk, 'chunks': 5,
        }
        out = StringIO()

        call_command('ingest_resources', '--resource-id', str(self.resource.pk), stdout=out)

        self.assertIn('5 chunks indexed', out.getvalue())
        self.assertTrue(post.call_args.args[0].endswith('/ingest'))
        self.assertEqual(post.call_args.kwargs['data']['resource_id'], self.resource.pk)

    @patch('resources.management.commands.ingest_resources.requests.post')
    @patch('resources.management.commands.ingest_resources.requests.get')
    def test_skips_resource_already_indexed(self, get, post):
        get.return_value.status_code = 200
        get.return_value.json.return_value = {'resource_id': self.resource.pk, 'chunks': 13}

        call_command('ingest_resources', '--resource-id', str(self.resource.pk))

        post.assert_not_called()

    @patch('resources.management.commands.ingest_resources.requests.post')
    @patch('resources.management.commands.ingest_resources.requests.get')
    def test_force_reingests_indexed_resource(self, get, post):
        get.return_value.status_code = 200
        get.return_value.json.return_value = {'resource_id': self.resource.pk, 'chunks': 13}
        post.return_value.status_code = 200
        post.return_value.json.return_value = {'chunks': 14}

        call_command(
            'ingest_resources', '--resource-id', str(self.resource.pk), '--force',
        )

        post.assert_called_once()

    @patch(
        'resources.management.commands.ingest_resources.requests.get',
        side_effect=requests.exceptions.ConnectionError,
    )
    def test_fails_cleanly_when_ai_service_is_down(self, get):
        with self.assertRaises(CommandError):
            call_command('ingest_resources', '--resource-id', str(self.resource.pk))

    @patch('resources.management.commands.ingest_resources.requests.post')
    @patch('resources.management.commands.ingest_resources.requests.get')
    def test_reports_ingestion_errors(self, get, post):
        get.return_value.status_code = 200
        get.return_value.json.return_value = {'resource_id': self.resource.pk, 'chunks': 0}
        post.return_value.status_code = 400
        post.return_value.text = 'No readable text found.'
        out = StringIO()

        call_command('ingest_resources', '--resource-id', str(self.resource.pk), stdout=out)

        self.assertIn('1 failed', out.getvalue())


class ResourceTypeFilterTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='student', password='strong-pass-123')
        self.notes = ResourceType.objects.create(name='Notes', slug='notes')
        self.program = Program.objects.create(
            name='Filter Program', code='FILTER-PROG', institute='IT',
        )
        self.sem1 = Semester.objects.create(number=1, name='Semester 1', program=self.program)
        self.sem8 = Semester.objects.create(number=8, name='Semester 8', program=self.program)
        self.subject1 = Subject.objects.create(name='Math', code='FLT101', semester=self.sem1)
        self.subject8 = Subject.objects.create(name='AI', code='FLT801', semester=self.sem8)
        self.resource1 = Resource.objects.create(
            title='Math Notes', subject=self.subject1, resource_type=self.notes,
            uploaded_by=self.user, file=SimpleUploadedFile('math.pdf', b'%PDF test'),
        )
        self.resource8 = Resource.objects.create(
            title='AI Notes', subject=self.subject8, resource_type=self.notes,
            uploaded_by=self.user, file=SimpleUploadedFile('ai.pdf', b'%PDF test'),
        )

    def get_page(self, **params):
        params.setdefault('institution', 'IT')
        return self.client.get(reverse('resources_by_type', args=['notes']), params)

    def test_shows_institution_selection_without_institution(self):
        response = self.get_page(institution='')

        self.assertContains(response, 'Select your institute')
        self.assertContains(response, '?institution=ENG')
        self.assertContains(response, '?institution=IT')
        self.assertNotContains(response, self.resource8.title)

    def test_shows_institution_selection_for_unknown_institution(self):
        response = self.get_page(institution='NOPE')

        self.assertContains(response, 'Select your institute')

    def test_lists_only_resources_of_selected_institution(self):
        eng_program = Program.objects.create(
            name='Engineering Program', code='FILTER-ENG', institute='ENG',
        )
        eng_semester = Semester.objects.create(
            number=1, name='Semester 1', program=eng_program,
        )
        eng_subject = Subject.objects.create(
            name='Physics', code='FLT-ENG101', semester=eng_semester,
        )
        Resource.objects.create(
            title='Engineering Physics Notes', subject=eng_subject,
            resource_type=self.notes, uploaded_by=self.user,
            file=SimpleUploadedFile('eng.pdf', b'%PDF test'),
        )

        it_page = self.get_page()
        eng_page = self.get_page(institution='ENG')

        self.assertContains(it_page, 'AI Notes')
        self.assertNotContains(it_page, 'Engineering Physics Notes')
        self.assertContains(eng_page, 'Engineering Physics Notes')
        self.assertNotContains(eng_page, 'AI Notes')

    def test_semester_buttons_only_show_semesters_with_resources(self):
        # This institution only has notes in semesters 1 and 8.
        html = self.get_page().content.decode()

        self.assertIn('&semester=1', html)
        self.assertIn('&semester=8', html)
        self.assertNotIn('&semester=2', html)
        self.assertNotIn('&semester=7', html)

    def test_semester_filter_buttons_are_unique(self):
        # Every program has its own Semester rows; the buttons must not repeat.
        html = self.get_page(semester=8).content.decode()

        for number in (1, 8):
            self.assertEqual(
                html.count(f'&semester={number}"'), 1,
                f'Semester {number} button rendered more than once',
            )

    def test_active_semester_button_is_highlighted(self):
        html = self.get_page(semester=8).content.decode()

        self.assertRegex(html, r'href="[^"]*semester=8"[^>]*btn-primary')
        self.assertRegex(html, r'href="[^"]*semester=1"[^>]*btn-outline-primary')

    def test_all_semesters_is_active_without_filter(self):
        html = self.get_page().content.decode()

        self.assertRegex(
            html, r'href="/type/notes/\?institution=IT"\s+class="btn btn-sm btn-primary"'
        )

    def test_invalid_semester_filter_falls_back_to_all(self):
        response = self.get_page(semester=99)

        self.assertEqual(response.context['current_semester'], '')
        self.assertContains(response, self.resource1.title)
        self.assertContains(response, self.resource8.title)

    def test_semester_filter_still_filters_resources(self):
        response = self.get_page(semester=8)

        self.assertContains(response, self.resource8.title)
        self.assertNotContains(response, self.resource1.title)

    def test_breadcrumb_shows_institution_and_change_link(self):
        response = self.get_page()

        self.assertContains(response, 'Institute of IT')
        self.assertContains(response, 'Change Institution')
        self.assertContains(response, f'href="{reverse("resources_by_type", args=["notes"])}"')

    def test_navigation_carries_institution_to_other_types(self):
        response = self.get_page()

        self.assertContains(response, '/type/question-bank/?institution=IT')
        self.assertContains(response, '/type/lab-solutions/?institution=IT')

    def test_pagination_preserves_institution(self):
        for index in range(11):
            Resource.objects.create(
                title=f'Extra Notes {index}', subject=self.subject8,
                resource_type=self.notes, uploaded_by=self.user,
                file=SimpleUploadedFile(f'extra{index}.pdf', b'%PDF test'),
            )

        response = self.get_page()
        html = response.content.decode()

        self.assertEqual(response.context['page_obj'].paginator.count, 13)
        self.assertIn('?page=2&institution=IT', html)
