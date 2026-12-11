from django.core.management.base import BaseCommand, CommandError

from resources.curriculum import PROGRAM_CODE, seed_curriculum
from resources.models import Program, Semester, Subject


class Command(BaseCommand):
    help = (
        'Seed the official LTU B.Tech CS&AI curriculum (semesters and subjects). '
        'Idempotent - safe to run after every deploy or curriculum update.'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--program',
            default=PROGRAM_CODE,
            help=f'Program code to seed (default: {PROGRAM_CODE}).',
        )
        parser.add_argument(
            '--update-descriptions',
            action='store_true',
            help='Overwrite existing subject descriptions with the curriculum text.',
        )
        parser.add_argument(
            '--prune',
            action='store_true',
            help=(
                'Delete subjects of this program that are not in the curriculum '
                '(also deletes their resources and bookmarks).'
            ),
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Report what would change without writing to the database.',
        )

    def handle(self, *args, **options):
        try:
            stats = seed_curriculum(
                Program,
                Semester,
                Subject,
                program_code=options['program'],
                update_descriptions=options['update_descriptions'],
                prune=options['prune'],
                dry_run=options['dry_run'],
            )
        except Program.DoesNotExist:
            raise CommandError(
                f"Program '{options['program']}' does not exist. "
                'Run the program seed migration or create it in the admin first.'
            )

        prefix = '[dry run] ' if options['dry_run'] else ''
        self.stdout.write(self.style.SUCCESS(
            f"{prefix}Curriculum synced for {options['program']}: "
            f"{stats['semesters_created']} semesters created, "
            f"{stats['subjects_created']} subjects created, "
            f"{stats['subjects_updated']} updated, "
            f"{stats['subjects_unchanged']} unchanged"
            + (f", {stats['subjects_pruned']} pruned." if options['prune'] else '.')
        ))
