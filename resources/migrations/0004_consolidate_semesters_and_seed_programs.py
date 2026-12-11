"""Consolidate duplicate semesters and seed the LTU institute/program structure."""
import django.db.models.deletion
from django.db import migrations, models

DEFAULT_PROGRAM = {
    'code': 'BTECH-CSAI',
    'name': 'B.Tech in Computer Science & AI',
    'institute': 'IT',
    'degree_level': 'bachelor',
    'total_semesters': 8,
    'description': 'Bachelor of Technology in Computer Science and Artificial Intelligence',
}

EXTRA_PROGRAMS = [
    ('BTECH-CE', 'B.Tech in Civil Engineering', 'ENG', 'bachelor', 8,
     'Bachelor of Technology in Civil Engineering'),
    ('BTECH-CO', 'B.Tech in Computer Engineering', 'ENG', 'bachelor', 8,
     'Bachelor of Technology in Computer Engineering'),
    ('BTECH-IT', 'B.Tech in Information Technology', 'IT', 'bachelor', 8,
     'Bachelor of Technology in Information Technology'),
    ('MTECH-CS', 'M.Tech in Computer Science', 'IT', 'master', 4,
     'Master of Technology in Computer Science'),
    ('MTECH-IT', 'M.Tech in Information Technology', 'IT', 'master', 4,
     'Master of Technology in Information Technology'),
    ('BSC-AG', 'B.Sc. in Agriculture', 'AGRI', 'bachelor', 8,
     'Bachelor of Science in Agriculture'),
    ('BSC-FOR', 'B.Sc. in Forestry', 'FOREST', 'bachelor', 8,
     'Bachelor of Science in Forestry'),
    ('BTTM', 'Bachelor of Travel & Tourism Management', 'TOUR', 'bachelor', 8,
     'Bachelor of Travel and Tourism Management'),
]


def consolidate_semesters(apps, schema_editor):
    Program = apps.get_model('resources', 'Program')
    Semester = apps.get_model('resources', 'Semester')
    Subject = apps.get_model('resources', 'Subject')

    default_program, _ = Program.objects.get_or_create(
        code=DEFAULT_PROGRAM['code'],
        defaults={
            'name': DEFAULT_PROGRAM['name'],
            'institute': DEFAULT_PROGRAM['institute'],
            'degree_level': DEFAULT_PROGRAM['degree_level'],
            'total_semesters': DEFAULT_PROGRAM['total_semesters'],
            'description': DEFAULT_PROGRAM['description'],
            'is_active': True,
        },
    )

    # Collapse every duplicated semester number into one canonical row,
    # repointing subjects (and therefore resources) before deleting extras.
    for number in range(1, 9):
        rows = list(Semester.objects.filter(number=number).order_by('id'))
        if rows:
            keep = rows[0]
        else:
            keep = Semester.objects.create(
                number=number, name=f'Semester {number}', program=default_program
            )
        Subject.objects.filter(semester__number=number).exclude(semester=keep).update(semester=keep)
        Semester.objects.filter(number=number).exclude(id=keep.id).delete()
        keep.program = default_program
        keep.name = f'Semester {number}'
        keep.save(update_fields=['program', 'name'])

    # Seed the other LTU programs with an empty semester ladder.
    for code, name, institute, level, total, description in EXTRA_PROGRAMS:
        program, _ = Program.objects.get_or_create(
            code=code,
            defaults={
                'name': name,
                'institute': institute,
                'degree_level': level,
                'total_semesters': total,
                'description': description,
                'is_active': True,
            },
        )
        for number in range(1, program.total_semesters + 1):
            Semester.objects.get_or_create(
                program=program, number=number, defaults={'name': f'Semester {number}'}
            )


class Migration(migrations.Migration):

    atomic = False

    dependencies = [
        ('resources', '0003_program_alter_semester_options_alter_semester_number_and_more'),
    ]

    operations = [
        migrations.RunPython(consolidate_semesters, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='semester',
            name='program',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='semesters',
                to='resources.program',
            ),
        ),
    ]
