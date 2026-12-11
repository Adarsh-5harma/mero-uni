"""Official LTU B.Tech in Computer Science & AI curriculum.

Single source of truth for the programme's semesters and subjects, used by
the ``seed_curriculum`` management command and by data migration 0005.

Course codes are the official LTU codes from the curriculum document
(Program Code: 01-102). Elective options are all seeded under their semester
so students can find resources for whichever elective they take.
"""
from dataclasses import dataclass

PROGRAM_CODE = 'BTECH-CSAI'


@dataclass(frozen=True)
class Course:
    code: str
    name: str
    description: str = ''


CURRICULUM = {
    1: [
        Course(
            'BAI101', 'Mathematics I',
            'Limits and continuity, differentiation and its applications, integration, '
            'vector algebra, analytic geometry, vector-valued functions, multivariable calculus.',
        ),
        Course(
            'BAI102', 'English Communication',
            'Reading comprehension, sentence construction and writing mechanics, technical '
            'writing and reports, oral communication.',
        ),
        Course(
            'BAI103', 'Physics of Computing',
            'Semiconductors and devices, gates and integrated circuits, sequential machines, '
            'processors and systems, input/output, emerging technologies.',
        ),
        Course(
            'BAI104', 'Foundations of Information Technology',
            'Computer systems and hardware, software, data representation, DBMS fundamentals, '
            'networks, the Internet, computer security, emerging technologies.',
        ),
        Course(
            'BAI105', 'C Programming',
            'Introduction to programming using C - syntax, control structures, arrays, '
            'strings, pointers, functions, file handling.',
        ),
    ],
    2: [
        Course(
            'BAI151', 'Mathematics II',
            'Infinite series, linear programming, ordinary differential equations, multiple '
            'integrals, matrices, vector spaces, matrix applications, orthogonality and '
            'least squares.',
        ),
        Course(
            'BAI152', 'Discrete Mathematics',
            'Logic and proofs, number theory, induction and recursion, counting and '
            'recurrence relations, graphs and trees, relations.',
        ),
        Course(
            'BAI153', 'Operating System',
            'OS concepts and structures, process management and deadlocks, memory management '
            'and virtual memory, file systems, I/O management, security.',
        ),
        Course(
            'BAI154', 'OOP in Java',
            'Java fundamentals, classes and objects, inheritance and interfaces, exception '
            'handling, packages and modules, essential Java classes, file I/O.',
        ),
        Course(
            'BAI155', 'Digital Logic',
            'Number systems and codes, Boolean algebra and logic gates, K-map simplification, '
            'combinational circuits, sequential circuits, registers and counters.',
        ),
    ],
    3: [
        Course(
            'BAI201', 'Statistics',
            'Descriptive statistics, probability, random variables, probability distributions, '
            'sampling and estimation, hypothesis testing, correlation and regression.',
        ),
        Course(
            'BAI202', 'Database Management System',
            'Database concepts, ER model, relational model, SQL, normalization, transaction '
            'processing, concurrency control, recovery.',
        ),
        Course(
            'BAI203', 'Web Technology',
            'Web essentials and protocols, HTML and CSS, client-side JavaScript, server-side '
            'PHP, web application security.',
        ),
        Course(
            'BAI204', 'Data Structure & Algorithms',
            'Arrays, linked lists, stacks, queues, recursion, sorting, searching and hashing, '
            'trees, graphs.',
        ),
        Course(
            'BAI205', 'Microprocessor and Computer Architecture',
            'Microprocessor fundamentals, Intel 8085 architecture and assembly, computer '
            'organization, microprogrammed control, CPU, computer arithmetic, I/O and memory, '
            'pipelining.',
        ),
        Course(
            'BAI206', 'System Analysis and Design',
            'System development life cycles, system concept formation, requirement analysis, '
            'DFDs, process descriptions, implementation and maintenance, object modelling '
            'with UML.',
        ),
    ],
    4: [
        Course(
            'BAI251', 'Research Methodology',
            'Research basics and ethics, research problems and literature review, research '
            'design and methods, advanced methodology, proposal and report writing, '
            'publishing research papers.',
        ),
        Course(
            'BAI252', 'Python Programming',
            'Python basics, object-oriented programming, scripting, database connectivity, '
            'web development with a framework.',
        ),
        Course(
            'BAI253', 'Theory of Computation',
            'Automata theory, finite automata, regular expressions, context-free grammars, '
            'pushdown automata, Turing machines.',
        ),
        Course(
            'BAI254', 'Numerical Method',
            'Nonlinear equations, interpolation and least squares, linear algebraic equations, '
            'numerical differentiation and integration, ODEs, PDEs.',
        ),
        Course(
            'BAI255', 'Software Engineering',
            'Software processes, agile development, requirements engineering, system modeling, '
            'architectural design, design and implementation, testing, evolution, project '
            'management.',
        ),
        Course(
            'BAI290', 'Project I',
            'Project-based learning - problem identification, system analysis and design, '
            'implementation and testing of a small software project.',
        ),
        Course(
            'BAINC1', 'UI/UX Design',
            'User experience fundamentals, UX design and research, prototyping, visual/UI '
            'design. Non-credit course.',
        ),
    ],
    5: [
        Course(
            'BAI301', 'Artificial Intelligence',
            'Introduction to AI, intelligent agents, problem solving, knowledge '
            'representation, machine learning, NLP applications, future trends.',
        ),
        Course(
            'BAI302', 'Design & Analysis of Algorithms',
            'Algorithm analysis and asymptotic notation, recurrences, iterative algorithms, '
            'divide and conquer, greedy algorithms, dynamic programming, backtracking, '
            'number theoretic algorithms, NP-completeness.',
        ),
        Course(
            'BAI303', 'Compiler Design',
            'Compiler structure and phases, lexical analysis, syntax analysis and parsing, '
            'semantic analysis and syntax-directed translation, intermediate code '
            'generation, code generation and optimization.',
        ),
        Course(
            'BAI304', 'Data Science',
            'Python data tools, statistics, regression and ANOVA, data analysis and '
            'visualization, machine learning, machine learning in the cloud.',
        ),
        Course(
            'BAI305', 'Computer Graphics',
            'Graphics systems, 2D graphics and transformations, 3D graphics, viewing and '
            'projections, multimedia system design, hypermedia.',
        ),
        Course(
            'BAI306', 'Data Communication & Computer Networks',
            'Network models, physical layer, data link layer, network layer and routing, '
            'transport layer, application layer protocols and tools.',
        ),
    ],
    6: [
        Course(
            'BAI351', 'Artificial Neural Networks',
            'Neural network characteristics, single layer perceptrons, multi-layer '
            'perceptrons, special networks, self-organization maps.',
        ),
        Course(
            'BAI352', 'Cloud Computing',
            'Cloud computing concepts and evolution, service delivery models, deployment '
            'models, cloud technologies and virtualization, cloud security, performance, '
            'big data and IoT, case studies.',
        ),
        Course(
            'BAI353', 'Cryptography & Network Security',
            'Security fundamentals, classical and modern ciphers, hash functions and MACs, '
            'digital signatures, user authentication, network security, endpoint security, '
            'cloud and IoT security.',
        ),
        Course(
            'BAI354', 'Image Processing',
            'Digital image fundamentals, intensity transformations, spatial and frequency '
            'domain filtering, restoration, compression, morphology, segmentation, '
            'representation and object recognition.',
        ),
        Course(
            'BAI355', 'Integrated GIS and Remote Sensing',
            'Geospatial foundations, data models and acquisition, coordinate systems and '
            'georeferencing, spatial databases, remote sensing processing, advanced '
            'geospatial analysis, cartographic output. Elective I option.',
        ),
        Course(
            'BAI356', 'Data Visualization and Interpretation',
            'Visualization principles, visual encoding and graphical foundations, visual '
            'aesthetics, exploratory data analysis, storytelling with data, responsible '
            'and trustworthy visualization. Elective I option.',
        ),
        Course(
            'BAI357', 'IoT and Its Application',
            'IoT architecture and protocols, hardware platforms and sensors, communication '
            'and networking, data analytics and visualization, security fundamentals, '
            'use cases and mini-projects. Elective I option.',
        ),
    ],
    7: [
        Course(
            'BAI401', 'IT Project Management',
            'Project management and ICT for development, IT project selection and effort '
            'estimation, activity planning and risk, monitoring and control, IT project '
            'teams, software quality.',
        ),
        Course(
            'BAI402', 'Machine Learning',
            'Supervised learning, neural networks, unsupervised learning, reinforcement '
            'learning, deep unsupervised learning, time series processing, deep '
            'reinforcement learning.',
        ),
        Course(
            'BAI403', 'Blockchain Technology',
            'Blockchain fundamentals, cryptography and consensus, architecture and data '
            'structures, Ethereum and smart contracts, Solidity, DApps, interoperability, '
            'security, scalability, real-world applications.',
        ),
        Course(
            'BAI404', 'Application of GIS and Remote Sensing using Python',
            'Python programming refresher, functions and data structures, advanced Python, '
            'coordinate transformations and raster handling, spatial data processing with '
            'GeoPandas/Shapely, spatial analysis and watershed modelling. Elective II option.',
        ),
        Course(
            'BAI405', 'Computer Vision',
            'Image formation and processing, feature extraction and matching, deep learning '
            'for vision, 3D vision, optimization and deployment, applications and emerging '
            'trends. Elective II option.',
        ),
        Course(
            'BAI406', 'Ethics and Policy for Data Science',
            'Ethics in data science, data privacy and protection, intellectual property '
            'rights, ethical data guidelines, surveillance and AI ethics, case studies. '
            'Elective II option.',
        ),
        Course(
            'BAI445', 'Capstone Project',
            'Capstone project - comprehensive implementation of concepts learned over four '
            'years.',
        ),
    ],
    8: [
        Course(
            'BAI451', 'IT Entrepreneurship',
            'Business processes and information systems, enterprise systems, IT and strategy, '
            'managing IT, e-strategy, IT strategy for IT companies, entrepreneurship in Nepal.',
        ),
        Course(
            'BAI452', 'Natural Language Processing',
            'NLP introduction and language modeling, word-level analysis, syntactic analysis, '
            'lexical semantics, discourse, NLP applications.',
        ),
        Course(
            'BAI499', 'Internship',
            'Professional internship - practical industry experience.',
        ),
    ],
}


def seed_curriculum(program_model, semester_model, subject_model,
                    program_code=PROGRAM_CODE, update_descriptions=False,
                    prune=False, dry_run=False):
    """Create or refresh the CS&AI curriculum for one program.

    Idempotent: subjects are matched by their official course code, so
    running it repeatedly never duplicates rows. Existing subjects keep
    their descriptions unless ``update_descriptions`` is set (blank
    descriptions are always filled from the curriculum).

    With ``prune``, subjects of this program that are not in the curriculum
    are deleted (this also deletes their resources and bookmarks) - only
    for this program, never for other programs sharing the database.

    ``program_model``, ``semester_model`` and ``subject_model`` are model
    classes - real models from the command, historical models from a
    migration - so the same logic works in both contexts.

    Returns a stats dictionary with the number of semesters/subjects
    created, updated, left unchanged and pruned.
    """
    program = program_model.objects.get(code=program_code)
    stats = {
        'semesters_created': 0,
        'subjects_created': 0,
        'subjects_updated': 0,
        'subjects_unchanged': 0,
        'subjects_pruned': 0,
    }

    for number, courses in CURRICULUM.items():
        semester, created = semester_model.objects.get_or_create(
            program=program,
            number=number,
            defaults={'name': f'Semester {number}'},
        )
        if created:
            stats['semesters_created'] += 1

        for course in courses:
            subject = subject_model.objects.filter(code=course.code).first()
            if subject is None:
                stats['subjects_created'] += 1
                if not dry_run:
                    subject_model.objects.create(
                        code=course.code,
                        name=course.name,
                        semester=semester,
                        description=course.description,
                    )
                continue

            changes = {}
            if subject.name != course.name:
                changes['name'] = course.name
            if subject.semester_id != semester.id:
                changes['semester'] = semester
            if course.description and (
                not subject.description or update_descriptions
            ):
                changes['description'] = course.description

            if changes:
                stats['subjects_updated'] += 1
                if not dry_run:
                    for field, value in changes.items():
                        setattr(subject, field, value)
                    subject.save(update_fields=list(changes))
            else:
                stats['subjects_unchanged'] += 1

    if prune:
        curriculum_codes = [course.code for courses in CURRICULUM.values() for course in courses]
        extras = subject_model.objects.filter(
            semester__program=program,
        ).exclude(code__in=curriculum_codes)
        stats['subjects_pruned'] = extras.count()
        if not dry_run:
            extras.delete()

    return stats
