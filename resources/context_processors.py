"""Template context shared across all pages."""

from accounts.models import LTU_INSTITUTE_CHOICES


def institutes(request):
    """Expose the LTU institute list to the navigation bar."""
    return {'nav_institutes': LTU_INSTITUTE_CHOICES}
