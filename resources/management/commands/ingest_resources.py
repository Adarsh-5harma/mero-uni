import os

import requests
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from resources.models import Resource


class Command(BaseCommand):
    help = 'Index resource PDFs into the AI vector store (backfill after failed uploads).'

    def add_arguments(self, parser):
        parser.add_argument(
            '--resource-id', type=int, action='append', dest='resource_ids',
            help='Only these resource ids (repeatable).',
        )
        parser.add_argument(
            '--force', action='store_true',
            help='Re-ingest even when chunks already exist.',
        )
        parser.add_argument(
            '--timeout', type=int, default=900,
            help='HTTP timeout per resource in seconds (default 900).',
        )

    def chunk_count(self, resource_id):
        response = requests.get(
            f'{settings.AI_SERVICE_URL}/resources/{resource_id}/chunks', timeout=15,
        )
        if response.status_code != 200:
            raise CommandError(
                f'Could not read chunk count for resource {resource_id}: '
                f'{response.status_code} {response.text}'
            )
        return response.json().get('chunks', 0)

    def handle(self, *args, **options):
        resources = Resource.objects.exclude(file='').order_by('pk')
        if options['resource_ids']:
            resources = resources.filter(pk__in=options['resource_ids'])

        if not resources:
            self.stdout.write(self.style.WARNING('No resources with files found.'))
            return

        ingested = skipped = failed = 0
        for resource in resources:
            path = resource.file.path
            if not os.path.exists(path):
                self.stdout.write(self.style.WARNING(
                    f'⚠️ resource {resource.pk}: file missing on disk, skipped'
                ))
                failed += 1
                continue

            try:
                existing = self.chunk_count(resource.pk)
            except requests.exceptions.ConnectionError:
                raise CommandError(
                    f'AI service unreachable at {settings.AI_SERVICE_URL}. Is FastAPI running?'
                )

            if existing and not options['force']:
                self.stdout.write(
                    f'✅ resource {resource.pk}: already indexed ({existing} chunks), skipped'
                )
                skipped += 1
                continue

            self.stdout.write(f'📥 ingesting resource {resource.pk}: {resource.title}...')
            try:
                with open(path, 'rb') as handle:
                    response = requests.post(
                        f'{settings.AI_SERVICE_URL}/ingest',
                        files={'file': (os.path.basename(path), handle, 'application/pdf')},
                        data={
                            'resource_id': resource.pk,
                            'subject': resource.subject.name,
                            'resource_type': resource.resource_type.name,
                            'semester': resource.subject.semester.number,
                        },
                        timeout=options['timeout'],
                    )
            except requests.exceptions.Timeout:
                self.stdout.write(self.style.ERROR(
                    f'❌ resource {resource.pk}: ingestion timed out after {options["timeout"]}s'
                ))
                failed += 1
                continue
            except requests.exceptions.ConnectionError:
                raise CommandError(
                    f'AI service unreachable at {settings.AI_SERVICE_URL}. Is FastAPI running?'
                )

            if response.status_code == 200:
                chunks = response.json().get('chunks', 0)
                self.stdout.write(self.style.SUCCESS(
                    f'✅ resource {resource.pk}: {chunks} chunks indexed'
                ))
                ingested += 1
            else:
                self.stdout.write(self.style.ERROR(
                    f'❌ resource {resource.pk}: {response.status_code} {response.text}'
                ))
                failed += 1

        self.stdout.write(
            f'Done: {ingested} ingested, {skipped} skipped, {failed} failed.'
        )
