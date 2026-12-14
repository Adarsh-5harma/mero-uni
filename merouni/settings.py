"""
Django settings for merouni project.
"""

from pathlib import Path
import os
import sys
from environ import Env

# Initialize environment variables
env = Env(
    DEBUG=(bool, False),
    ENVIRONMENT=(str, 'production'),
)
Env.read_env()  # Reads .env file if exists

# Build paths
BASE_DIR = Path(__file__).resolve().parent.parent

# True while running `manage.py test` - signals skip external AI calls.
TESTING = len(sys.argv) > 1 and sys.argv[1] == 'test'

# SECURITY
SECRET_KEY = env('SECRET_KEY')
DEBUG = env('DEBUG') if env('ENVIRONMENT') == 'development' else False

# For production: tighten this! For now during dev + deploy testing:
ALLOWED_HOSTS = env.list('ALLOWED_HOSTS', default=['*'])

# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Third-party (uncomment when ready)
    # 'cloudinary_storage',
    # 'cloudinary',
    # 'admin_honeypot',

    # Your apps
    'accounts',
    'resources',
]

GEMINI_API_KEY = env('GEMINI_API_KEY', default='')
GEMINI_MODEL = env('GEMINI_MODEL', default='gemini-2.5-flash')
AI_MAX_SOURCE_CHARS = env.int('AI_MAX_SOURCE_CHARS', default=100000)

# Base URL of the FastAPI AI service (ai_service/). Override in .env if the
# service runs on another host/port.
AI_SERVICE_URL = env('AI_SERVICE_URL', default='http://127.0.0.1:8002').rstrip('/')

AUTH_USER_MODEL = 'accounts.User'  # Custom user model

# Google sign-in (OAuth 2.0 / OpenID Connect). Leave empty to hide the button.
GOOGLE_CLIENT_ID = env('GOOGLE_CLIENT_ID', default='')
GOOGLE_CLIENT_SECRET = env('GOOGLE_CLIENT_SECRET', default='')
# Optional override; by default the callback URL is built from the request.
GOOGLE_OAUTH_REDIRECT_URI = env('GOOGLE_OAUTH_REDIRECT_URI', default='')


MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',   # Must be high in list
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'merouni.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'resources.context_processors.institutes',
            ],
        },
    },
]

WSGI_APPLICATION = 'merouni.wsgi.application'

# Database
DATABASES = {
    'default': env.db('DATABASE_URL')
}

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# Internationalization
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Kathmandu'      # Nepal time — better for your users!
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'

# Media files (uploads)
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# Default primary key
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Security headers (always on)
X_FRAME_OPTIONS = 'SAMEORIGIN'   # our own pages may frame previews; other sites may not
SECURE_CONTENT_TYPE_NOSNIFF = True

# HTTPS-only hardening for production. Skipped while running tests, since
# the test client speaks plain HTTP and SSL redirects would break every test.
if not DEBUG and not TESTING:
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000          # 1 year
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    # Enable only once every subdomain is HTTPS - browsers remember preload.
    SECURE_HSTS_PRELOAD = False
    # cPanel/Apache terminates TLS and forwards the original scheme.
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
