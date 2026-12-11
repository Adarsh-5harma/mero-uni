import os

import requests
from django.conf import settings
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .models import Resource, ResourceType, Subject
from .services import extract_pdf_metadata, suggest_questions


def _ai_sync_enabled():
    """Skip network side effects while running the test suite."""
    return not getattr(settings, 'TESTING', False)


@receiver(post_save, sender=Resource)
def auto_extract_metadata(sender, instance, created, **kwargs):
    if not (created and instance.file and _ai_sync_enabled()):
        return

    pdf_path = instance.file.path

    # 1. Get Metadata from AI
    ai_data = extract_pdf_metadata(pdf_path)
    if not ai_data:
        return

    print(f"🤖 AI Extracted Data: {ai_data}")

    try:
        instance.resource_type = ResourceType.objects.get(slug=ai_data['resource_type'])
    except ResourceType.DoesNotExist:
        print(f"⚠️ ResourceType '{ai_data['resource_type']}' not found.")

    try:
        instance.subject = Subject.objects.get(name__iexact=ai_data['subject'])
    except Subject.DoesNotExist:
        print(f"⚠️ Subject '{ai_data['subject']}' not found.")

    # Persist the metadata so the vector store entry can reference it.
    instance.save()

    # Generate starter questions for the study assistant.
    questions = suggest_questions(pdf_path)
    if questions:
        instance.suggested_questions = questions
        instance.save(update_fields=['suggested_questions'])

    # 2. Send the PDF to the vector store (multipart - matches /ingest).
    print("📥 Sending to Vector DB...")
    try:
        with open(pdf_path, 'rb') as handle:
            response = requests.post(
                f"{settings.AI_SERVICE_URL}/ingest",
                files={'file': (os.path.basename(pdf_path), handle, 'application/pdf')},
                data={
                    'resource_id': instance.pk,
                    'subject': instance.subject.name if instance.subject_id else '',
                    'resource_type': instance.resource_type.name if instance.resource_type_id else '',
                    'semester': instance.subject.semester.number if instance.subject_id else '',
                },
                timeout=120,
            )
        if response.status_code == 200:
            print("✅ Vector DB updated.")
        else:
            print(f"❌ Vector DB Error {response.status_code}: {response.text}")
    except Exception as e:
        print(f"❌ Vector DB Error: {e}")


@receiver(post_delete, sender=Resource)
def remove_from_vector_store(sender, instance, **kwargs):
    """Keep ChromaDB in sync when a resource is deleted."""
    if not _ai_sync_enabled():
        return
    try:
        requests.delete(
            f"{settings.AI_SERVICE_URL}/resources/{instance.pk}",
            timeout=30,
        )
        print(f"🗑️ Removed resource {instance.pk} from Vector DB.")
    except Exception as e:
        print(f"❌ Could not remove resource {instance.pk} from Vector DB: {e}")
