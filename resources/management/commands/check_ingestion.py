from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

import requests


class Command(BaseCommand):
    help = 'Check how many chunks the AI vector store has indexed for a resource.'

    def add_arguments(self, parser):
        parser.add_argument('resource_id', type=int, help='Django Resource id to inspect.')

    def handle(self, *args, **options):
        resource_id = options['resource_id']
        url = f'{settings.AI_SERVICE_URL}/resources/{resource_id}/chunks'

        try:
            response = requests.get(url, timeout=15)
        except requests.exceptions.ConnectionError:
            raise CommandError(
                f'AI service unreachable at {settings.AI_SERVICE_URL}. Is FastAPI running?'
            )
        except requests.exceptions.Timeout:
            raise CommandError(f'AI service timed out at {settings.AI_SERVICE_URL}.')

        if response.status_code != 200:
            raise CommandError(
                f'AI service returned {response.status_code}: {response.text}'
            )

        chunks = response.json().get('chunks', 0)
        if chunks:
            self.stdout.write(self.style.SUCCESS(
                f'✅ resource {resource_id}: {chunks} chunks indexed'
            ))
        else:
            self.stdout.write(self.style.WARNING(
                f'⚠️ resource {resource_id}: no chunks indexed - re-ingest the PDF'
            ))
