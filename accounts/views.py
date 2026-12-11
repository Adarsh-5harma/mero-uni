import hmac
import secrets
from urllib.parse import urlencode

import requests
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.db import IntegrityError
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.text import slugify

from .forms import LoginForm, SignUpForm
from .models import User

LOGIN_MAX_ATTEMPTS = 5
LOGIN_LOCKOUT_SECONDS = 5 * 60

GOOGLE_AUTH_URL = 'https://accounts.google.com/o/oauth2/v2/auth'
GOOGLE_TOKEN_URL = 'https://oauth2.googleapis.com/token'
GOOGLE_USERINFO_URL = 'https://openidconnect.googleapis.com/v1/userinfo'
GOOGLE_HTTP_TIMEOUT = 15
OAUTH_BACKEND = 'django.contrib.auth.backends.ModelBackend'


def _login_attempt_key(request, username):
    """Throttle failed logins per client address and username."""
    return f'login-attempts:{request.META.get("REMOTE_ADDR", "unknown")}:{username.strip().lower()}'


def _google_configured():
    return bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET)


def _google_redirect_uri(request):
    return settings.GOOGLE_OAUTH_REDIRECT_URI or request.build_absolute_uri(
        reverse('google_callback')
    )


def _safe_next(request, next_url):
    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return next_url
    return ''


def _unique_username(email):
    base = slugify(email.split('@')[0])[:140] or 'student'
    candidate = base
    suffix = 1
    while User.objects.filter(username__iexact=candidate).exists():
        suffix += 1
        candidate = f'{base}-{suffix}'
    return candidate


def signup_view(request):
    if request.user.is_authenticated:
        return redirect('profile')

    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f'Welcome to MeroUni, {user.username}!')
            return redirect('profile')
    else:
        form = SignUpForm()
    return render(request, 'accounts/signup.html', {
        'form': form,
        'google_enabled': _google_configured(),
    })


def login_view(request):
    if request.user.is_authenticated:
        return redirect('profile')

    next_url = request.POST.get('next') or request.GET.get('next') or ''
    form = LoginForm(request, data=request.POST or None)
    locked_out = False

    if request.method == 'POST':
        key = _login_attempt_key(request, request.POST.get('username', ''))
        attempts = cache.get(key, 0)

        if attempts >= LOGIN_MAX_ATTEMPTS:
            locked_out = True
        elif form.is_valid():
            cache.delete(key)
            login(request, form.get_user())
            messages.success(request, 'Logged in successfully.')
            return redirect(_safe_next(request, next_url) or 'profile')
        else:
            cache.set(key, attempts + 1, LOGIN_LOCKOUT_SECONDS)

    return render(request, 'accounts/login.html', {
        'form': form,
        'next': next_url,
        'locked_out': locked_out,
        'google_enabled': _google_configured(),
    })


def google_login(request):
    """Start the Google OAuth 2.0 / OpenID Connect flow."""
    if request.user.is_authenticated:
        return redirect('profile')
    if not _google_configured():
        messages.error(request, 'Google sign-in is not configured.')
        return redirect('login')

    state = secrets.token_urlsafe(32)
    request.session['google_oauth_state'] = state
    next_url = _safe_next(request, request.GET.get('next', ''))
    if next_url:
        request.session['google_oauth_next'] = next_url
    else:
        request.session.pop('google_oauth_next', None)

    params = {
        'client_id': settings.GOOGLE_CLIENT_ID,
        'redirect_uri': _google_redirect_uri(request),
        'response_type': 'code',
        'scope': 'openid email profile',
        'state': state,
        'prompt': 'select_account',
    }
    return redirect(f'{GOOGLE_AUTH_URL}?{urlencode(params)}')


def google_callback(request):
    """Handle Google's redirect: verify state, exchange the code, sign the user in."""
    if request.user.is_authenticated:
        return redirect('profile')

    state = request.GET.get('state', '')
    expected_state = request.session.pop('google_oauth_state', '')
    next_url = request.session.pop('google_oauth_next', '')

    if request.GET.get('error'):
        messages.info(request, 'Google sign-in was cancelled.')
        return redirect('login')
    if not expected_state or not hmac.compare_digest(state, expected_state):
        messages.error(request, 'Google sign-in could not be verified. Please try again.')
        return redirect('login')

    code = request.GET.get('code')
    if not code:
        messages.error(request, 'Google did not return an authorization code.')
        return redirect('login')

    try:
        token_response = requests.post(GOOGLE_TOKEN_URL, data={
            'code': code,
            'client_id': settings.GOOGLE_CLIENT_ID,
            'client_secret': settings.GOOGLE_CLIENT_SECRET,
            'redirect_uri': _google_redirect_uri(request),
            'grant_type': 'authorization_code',
        }, timeout=GOOGLE_HTTP_TIMEOUT)
        token_response.raise_for_status()
        access_token = token_response.json().get('access_token')
        if not access_token:
            raise ValueError('Google returned no access token.')

        userinfo_response = requests.get(
            GOOGLE_USERINFO_URL,
            headers={'Authorization': f'Bearer {access_token}'},
            timeout=GOOGLE_HTTP_TIMEOUT,
        )
        userinfo_response.raise_for_status()
        info = userinfo_response.json()
    except (requests.RequestException, ValueError):
        messages.error(request, 'Could not reach Google right now. Please try again.')
        return redirect('login')

    email = (info.get('email') or '').strip()
    if not email or not info.get('email_verified'):
        messages.error(request, 'Your Google account email is not verified.')
        return redirect('login')

    google_sub = info.get('sub') or None

    user = User.objects.filter(google_sub=google_sub).first() if google_sub else None
    if user is None:
        user = User.objects.filter(email__iexact=email).first()

    if user is None:
        try:
            user = User(username=_unique_username(email), email=email, google_sub=google_sub)
            user.set_unusable_password()
            user.save()
        except IntegrityError:
            # A concurrent callback created the account first - reuse it.
            user = (
                User.objects.filter(google_sub=google_sub).first() if google_sub else None
            ) or User.objects.filter(email__iexact=email).first()
            if user is None:
                messages.error(request, 'Could not create your account. Please try again.')
                return redirect('login')
        else:
            messages.success(request, f'Welcome to MeroUni, {user.username}!')
    else:
        if not user.is_active:
            messages.error(request, 'This account is disabled. Contact the administrator.')
            return redirect('login')
        if user.google_sub and google_sub and user.google_sub != google_sub:
            messages.error(request, 'This email is already linked to a different Google account.')
            return redirect('login')
        if google_sub and not user.google_sub:
            user.google_sub = google_sub
            user.save(update_fields=['google_sub'])
        messages.success(request, f'Welcome back, {user.username}!')

    login(request, user, backend=OAUTH_BACKEND)
    return redirect(next_url or 'profile')


def logout_view(request):
    logout(request)
    return redirect('home')


@login_required
def profile_view(request):
    submissions = request.user.uploaded_resources.select_related('subject', 'resource_type')
    bookmarks = request.user.bookmarks.select_related('resource', 'resource__subject')
    return render(request, 'accounts/profile.html', {
        'submissions': submissions,
        'bookmarks': bookmarks,
    })
