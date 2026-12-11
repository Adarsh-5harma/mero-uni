"""Seed the official LTU B.Tech CS&AI curriculum subjects.

The curriculum itself lives in ``resources.curriculum`` so the same data is
available to the ``seed_curriculum`` management command. This migration
makes a fresh deployment self-contained; later curriculum changes can be
applied with the command.
"""
from django.db import migrations

from resources.curriculum import seed_curriculum


def seed_csai_curriculum(apps, schema_editor):
    seed_curriculum(
        apps.get_model('resources', 'Program'),
        apps.get_model('resources', 'Semester'),
        apps.get_model('resources', 'Subject'),
    )


class Migration(migrations.Migration):

    dependencies = [
        ('resources', '0004_consolidate_semesters_and_seed_programs'),
    ]

    operations = [
        migrations.RunPython(seed_csai_curriculum, migrations.RunPython.noop),
    ]
