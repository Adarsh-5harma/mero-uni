from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, urlparse

import requests
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import User


class AuthPageTests(TestCase):
    def test_login_page_renders(self):
        self.assertEqual(self.client.get(reverse('login')).status_code, 200)

    def test_signup_page_renders(self):
        response = self.client.get(reverse('signup'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Create your account')


class LoginTests(TestCase):
    password = 'Strong-pass-123!'

    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(username='student', password=self.password)

    def login(self, **overrides):
        data = {'username': 'student', 'password': self.password}
        data.update(overrides)
        return self.client.post(reverse('login'), data)

    def test_valid_login_redirects_to_profile(self):
        response = self.login()

        self.assertRedirects(response, reverse('profile'))
        self.assertEqual(int(self.client.session['_auth_user_id']), self.user.pk)

    def test_invalid_login_shows_error_and_does_not_log_in(self):
        response = self.login(password='wrong-password')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Please enter a correct')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_missing_fields_do_not_crash(self):
        response = self.client.post(reverse('login'), {})

        self.assertEqual(response.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_inactive_user_cannot_log_in(self):
        self.user.is_active = False
        self.user.save(update_fields=['is_active'])

        response = self.login()

        self.assertNotIn('_auth_user_id', self.client.session)
        # Same generic error as a wrong password - inactive accounts are not revealed.
        self.assertContains(response, 'Please enter a correct')

    def test_login_redirects_to_safe_next(self):
        response = self.client.post(
            reverse('login') + '?next=/submit/', {'username': 'student', 'password': self.password},
        )

        self.assertRedirects(response, '/submit/')

    def test_login_ignores_external_next(self):
        response = self.client.post(
            reverse('login') + '?next=https://evil.example.com/',
            {'username': 'student', 'password': self.password},
        )

        self.assertRedirects(response, reverse('profile'))

    def test_authenticated_user_is_redirected_from_login(self):
        self.client.force_login(self.user)

        self.assertRedirects(self.client.get(reverse('login')), reverse('profile'))

    def test_lockout_after_repeated_failures(self):
        for _ in range(5):
            self.client.post(reverse('login'), {'username': 'student', 'password': 'wrong'})

        response = self.login()

        self.assertNotIn('_auth_user_id', self.client.session)
        self.assertContains(response, 'Too many failed attempts')

    def test_successful_login_clears_failure_counter(self):
        for _ in range(4):
            self.client.post(reverse('login'), {'username': 'student', 'password': 'wrong'})

        self.assertRedirects(self.login(), reverse('profile'))

        cache.clear()
        self.client.logout()
        for _ in range(4):
            self.client.post(reverse('login'), {'username': 'student', 'password': 'wrong'})
        self.assertRedirects(self.login(), reverse('profile'))


class SignupTests(TestCase):
    password = 'Strong-pass-123!'

    def setUp(self):
        cache.clear()

    def signup(self, **overrides):
        data = {
            'username': 'newstudent',
            'email': 'student@example.com',
            'institute': 'IT',
            'current_semester': 7,
            'password1': self.password,
            'password2': self.password,
        }
        data.update(overrides)
        return self.client.post(reverse('signup'), data)

    def test_signup_creates_user_and_logs_in(self):
        response = self.signup()

        self.assertRedirects(response, reverse('profile'))
        user = User.objects.get(username='newstudent')
        self.assertEqual(user.institute, 'IT')
        self.assertEqual(user.current_semester, 7)
        self.assertEqual(int(self.client.session['_auth_user_id']), user.pk)

    def test_public_signup_cannot_choose_teacher_role(self):
        self.signup(role=User.Role.TEACHER)

        self.assertEqual(User.objects.get(username='newstudent').role, User.Role.STUDENT)

    def test_duplicate_email_is_rejected(self):
        User.objects.create_user(username='other', email='student@example.com', password=self.password)

        response = self.signup()

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'An account with this email already exists.')
        self.assertFalse(User.objects.filter(username='newstudent').exists())

    def test_duplicate_username_is_rejected(self):
        User.objects.create_user(username='NewStudent', password=self.password)

        response = self.signup()

        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(email='student@example.com').exists())

    def test_password_mismatch_is_rejected(self):
        response = self.signup(password2='Different-pass-123!')

        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username='newstudent').exists())

    def test_common_password_is_rejected(self):
        self.signup(password1='password', password2='password')

        self.assertFalse(User.objects.filter(username='newstudent').exists())

    def test_email_is_required(self):
        self.signup(email='')

        self.assertFalse(User.objects.filter(username='newstudent').exists())

    def test_authenticated_user_is_redirected_from_signup(self):
        user = User.objects.create_user(username='existing', password=self.password)
        self.client.force_login(user)

        self.assertRedirects(self.client.get(reverse('signup')), reverse('profile'))


class UserRoleTests(TestCase):
    password = 'Strong-pass-123!'

    def test_superuser_role_is_admin(self):
        user = User.objects.create_superuser(
            username='root', email='root@example.com', password=self.password,
        )

        self.assertEqual(user.role, User.Role.ADMIN)

    def test_staff_user_role_is_admin(self):
        user = User.objects.create_user(
            username='staff', password=self.password, is_staff=True,
        )

        self.assertEqual(user.role, User.Role.ADMIN)

    def test_regular_user_keeps_student_role(self):
        user = User.objects.create_user(username='student', password=self.password)

        self.assertEqual(user.role, User.Role.STUDENT)

    def test_existing_superuser_is_marked_admin_on_save(self):
        user = User.objects.create_user(username='later', password=self.password)
        user.is_superuser = True

        user.save()

        user.refresh_from_db()
        self.assertEqual(user.role, User.Role.ADMIN)

    def test_admin_role_survives_partial_save(self):
        user = User.objects.create_superuser(
            username='root', email='root@example.com', password=self.password,
        )
        user.last_name = 'Updated'

        user.save(update_fields=['last_name'])

        user.refresh_from_db()
        self.assertEqual(user.role, User.Role.ADMIN)
        self.assertEqual(user.last_name, 'Updated')


@override_settings(GOOGLE_CLIENT_ID='test-client-id', GOOGLE_CLIENT_SECRET='test-client-secret')
class GoogleAuthTests(TestCase):
    def setUp(self):
        cache.clear()

    def start_flow(self, next_url=None):
        session = self.client.session
        session['google_oauth_state'] = 'expected-state'
        if next_url:
            session['google_oauth_next'] = next_url
        session.save()

    def callback(self, info=None, state='expected-state'):
        token_response = MagicMock()
        token_response.json.return_value = {'access_token': 'access-token'}
        userinfo_response = MagicMock()
        userinfo_response.json.return_value = info or {
            'email': 'new@example.com', 'email_verified': True, 'sub': 'google-sub-1',
        }
        with patch('accounts.views.requests.post', return_value=token_response), \
             patch('accounts.views.requests.get', return_value=userinfo_response):
            return self.client.get(
                reverse('google_callback'), {'state': state, 'code': 'auth-code'},
            )

    def test_google_button_hidden_without_configuration(self):
        with override_settings(GOOGLE_CLIENT_ID='', GOOGLE_CLIENT_SECRET=''):
            response = self.client.get(reverse('login'))

        self.assertNotContains(response, 'Continue with Google')

    def test_google_button_shown_when_configured(self):
        self.assertContains(self.client.get(reverse('login')), 'Continue with Google')
        self.assertContains(self.client.get(reverse('signup')), 'Continue with Google')

    def test_google_login_redirects_with_state_and_scope(self):
        response = self.client.get(reverse('google_login'))

        self.assertEqual(response.status_code, 302)
        location = urlparse(response['Location'])
        params = parse_qs(location.query)
        self.assertEqual(location.netloc, 'accounts.google.com')
        self.assertEqual(params['client_id'], ['test-client-id'])
        self.assertEqual(params['response_type'], ['code'])
        self.assertIn('email', params['scope'][0])
        self.assertEqual(params['state'][0], self.client.session['google_oauth_state'])
        self.assertEqual(
            params['redirect_uri'][0],
            'http://testserver' + reverse('google_callback'),
        )

    def test_google_login_keeps_safe_next(self):
        self.client.get(reverse('google_login'), {'next': '/submit/'})

        self.assertEqual(self.client.session['google_oauth_next'], '/submit/')

    def test_google_login_drops_external_next(self):
        self.client.get(reverse('google_login'), {'next': 'https://evil.example.com/'})

        self.assertNotIn('google_oauth_next', self.client.session)

    def test_google_login_disabled_without_configuration(self):
        with override_settings(GOOGLE_CLIENT_ID='', GOOGLE_CLIENT_SECRET=''):
            response = self.client.get(reverse('google_login'))

        self.assertRedirects(response, reverse('login'))
        self.assertEqual(User.objects.count(), 0)

    def test_google_login_skipped_when_authenticated(self):
        user = User.objects.create_user(username='existing', password='Strong-pass-123!')
        self.client.force_login(user)

        self.assertRedirects(self.client.get(reverse('google_login')), reverse('profile'))

    def test_callback_rejects_wrong_state(self):
        self.start_flow()

        response = self.callback(state='wrong-state')

        self.assertRedirects(response, reverse('login'))
        self.assertEqual(User.objects.count(), 0)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_callback_creates_user_and_logs_in(self):
        self.start_flow()

        response = self.callback()

        self.assertRedirects(response, reverse('profile'))
        user = User.objects.get(email='new@example.com')
        self.assertEqual(user.google_sub, 'google-sub-1')
        self.assertFalse(user.has_usable_password())
        self.assertEqual(user.role, User.Role.STUDENT)
        self.assertEqual(int(self.client.session['_auth_user_id']), user.pk)

    def test_callback_links_existing_account_by_email(self):
        existing = User.objects.create_user(
            username='local', email='new@example.com', password='Strong-pass-123!',
        )
        self.start_flow()

        self.callback()

        existing.refresh_from_db()
        self.assertEqual(existing.google_sub, 'google-sub-1')
        self.assertEqual(int(self.client.session['_auth_user_id']), existing.pk)

    def test_callback_rejects_unverified_email(self):
        self.start_flow()

        response = self.callback(info={
            'email': 'new@example.com', 'email_verified': False, 'sub': 'google-sub-1',
        })

        self.assertRedirects(response, reverse('login'))
        self.assertEqual(User.objects.count(), 0)

    def test_callback_rejects_email_linked_to_other_google_account(self):
        User.objects.create_user(
            username='local', email='new@example.com', password='Strong-pass-123!',
            google_sub='other-sub',
        )
        self.start_flow()

        response = self.callback()

        self.assertRedirects(response, reverse('login'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_callback_handles_google_outage(self):
        self.start_flow()

        with patch('accounts.views.requests.post', side_effect=requests.ConnectionError):
            response = self.client.get(
                reverse('google_callback'), {'state': 'expected-state', 'code': 'auth-code'},
            )

        self.assertRedirects(response, reverse('login'))
        self.assertEqual(User.objects.count(), 0)

    def test_callback_generates_unique_username(self):
        User.objects.create_user(username='new', password='Strong-pass-123!')
        self.start_flow()

        self.callback()

        self.assertTrue(
            User.objects.filter(username='new-2', email='new@example.com').exists()
        )

    def test_callback_redirects_to_next(self):
        self.start_flow(next_url='/submit/')

        self.assertRedirects(self.callback(), '/submit/')

    def test_inactive_linked_user_is_not_logged_in(self):
        existing = User.objects.create_user(
            username='local', email='new@example.com', password='Strong-pass-123!',
        )
        existing.is_active = False
        existing.save(update_fields=['is_active'])
        self.start_flow()

        response = self.callback()

        self.assertRedirects(response, reverse('login'))
        self.assertNotIn('_auth_user_id', self.client.session)
