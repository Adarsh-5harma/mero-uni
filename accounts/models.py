from django.contrib.auth.models import AbstractUser
from django.db import models


# LTU Institutes (constituent institutes of Lumbini Technological University)
LTU_INSTITUTE_CHOICES = [
    ('ENG', 'Institute of Engineering'),
    ('IT', 'Institute of IT'),
    ('AGRI', 'Institute of Agriculture'),
    ('FOREST', 'Institute of Forestry'),
    ('TOUR', 'Institute of Tourism'),
]


# LTU Degree Programs - Per Official Portal
LTU_DEPARTMENT_CHOICES = [
    ('IENG', 'Institute of Engineering'),
    ('IIT', 'Institute of IT'),
    ('IAG', 'Institute of Agriculture'),
    ('IFOR', 'Institute of Forestry'),
    ('ITOUR', 'Institute of Tourism'),
]

# LTU Academic Levels
LTU_ACADEMIC_LEVEL_CHOICES = [
    (1, 'First Year'),
    (2, 'Second Year'),
    (3, 'Third Year'),
    (4, 'Fourth Year'),
    (5, 'Fifth Year - Postgraduate'),
    (6, 'Sixth Year - Postgraduate'),
]


class User(AbstractUser):
    class Role(models.TextChoices):
        STUDENT = 'student', 'Student'
        TEACHER = 'teacher', 'Teacher'
        FACULTY = 'faculty', 'Faculty'
        STAFF = 'staff', 'Staff'
        ADMIN = 'admin', 'Admin'

    role = models.CharField(max_length=10, choices=Role.choices, default=Role.STUDENT)
    department = models.CharField(
        max_length=10,
        choices=LTU_DEPARTMENT_CHOICES,
        blank=True,
        null=True,
        help_text="LTU department affiliation"
    )
    institute = models.CharField(
        max_length=10,
        choices=LTU_INSTITUTE_CHOICES,
        blank=True,
        null=True,
        help_text="LTU institute affiliation"
    )
    # LTU Academic Levels
    year_level = models.PositiveSmallIntegerField(
        default=1,
        choices=LTU_ACADEMIC_LEVEL_CHOICES,
        help_text="LTU academic year (1-4 for undergrad, 5-6 for postgraduate)"
    )
    current_semester = models.PositiveSmallIntegerField(
        default=1,
        choices=[(i, f'Semester {i}') for i in range(1, 9)],
        null=True,
        blank=True,
        help_text="Current semester within year level"
    )
    google_sub = models.CharField(
        max_length=255,
        unique=True,
        null=True,
        blank=True,
        help_text="Google account identifier (OpenID Connect 'sub' claim)",
    )

    @property
    def can_moderate_resources(self):
        return self.is_staff or self.role in [
            self.Role.TEACHER, self.Role.FACULTY, self.Role.STAFF, self.Role.ADMIN,
        ]

    @property
    def is_ltu_student(self):
        return self.role == self.Role.STUDENT and self.department is not None

    def save(self, *args, **kwargs):
        """Keep the role in sync with Django's privilege flags."""
        if self.is_superuser or self.is_staff:
            self.role = self.Role.ADMIN
            update_fields = kwargs.get('update_fields')
            if update_fields is not None and 'role' not in update_fields:
                kwargs['update_fields'] = set(update_fields) | {'role'}
        super().save(*args, **kwargs)

    def get_full_department(self):
        """Return full department name from choice."""
        if self.department:
            dict_map = dict(LTU_DEPARTMENT_CHOICES)
            return dict_map.get(self.department, self.department)
        return "Not specified"

    def get_full_institute(self):
        """Return full institute name from choice."""
        if self.institute:
            dict_map = dict(LTU_INSTITUTE_CHOICES)
            return dict_map.get(self.institute, self.institute)
        return "Not specified"
