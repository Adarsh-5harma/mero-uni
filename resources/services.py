import os

import requests
from django.conf import settings


# A local 7B model on CPU can take minutes: the /rag pipeline makes several
# LLM calls (history rewrite, HyDE draft, final answer) on a cold model.
RAG_TIMEOUT_SECONDS = 300


def _ai_url(path):
    """Build an AI service endpoint URL from the single configured base URL."""
    return f"{settings.AI_SERVICE_URL}{path}"


def _connection_error(context):
    print(
        f"❌ Connection Error ({context}): AI service unreachable at "
        f"{settings.AI_SERVICE_URL}. Is FastAPI running?"
    )


def extract_pdf_metadata(file_path):
    """
    Sends a PDF file to the FastAPI AI microservice.
    Returns the extracted metadata JSON or None if it fails.
    """
    if not os.path.exists(file_path):
        print(f"❌ File not found: {file_path}")
        return None

    print(f"🚀 Sending {os.path.basename(file_path)} to AI Service...")

    try:
        with open(file_path, 'rb') as f:
            files = {'file': (os.path.basename(file_path), f, 'application/pdf')}

            # Send the file (timeout is generous because the local AI is slow)
            response = requests.post(_ai_url('/extract'), files=files, timeout=120)

        if response.status_code == 200:
            print("✅ AI Extraction successful!")
            return response.json()

        print(f"❌ AI Service Error {response.status_code}: {response.text}")
        return None

    except requests.exceptions.ConnectionError:
        _connection_error('extract')
        return None
    except requests.exceptions.Timeout:
        print("❌ Timeout: The AI took too long to process the PDF.")
        return None
    except Exception as e:
        print(f"❌ Unexpected Error: {e}")
        return None


def search_ai_service(query, n_results=3):
    """
    Sends a query to the FastAPI AI microservice to get semantic search results.
    """
    print(f"🔍 Asking AI Service for: {query}")

    try:
        response = requests.post(
            _ai_url('/search'),
            json={"query": query},
            timeout=30
        )

        if response.status_code == 200:
            data = response.json()
            return data.get('results', [])

        print(f"❌ AI Search Error: {response.text}")
        return []

    except requests.exceptions.ConnectionError:
        _connection_error('search')
        return []
    except Exception as e:
        print(f"❌ Unexpected Error: {e}")
        return []


def suggest_questions(file_path):
    """
    Asks the AI service for starter study questions about a PDF.

    Returns a list of question strings (possibly empty).
    """
    if not os.path.exists(file_path):
        print(f"❌ File not found: {file_path}")
        return []

    try:
        with open(file_path, 'rb') as f:
            files = {'file': (os.path.basename(file_path), f, 'application/pdf')}
            response = requests.post(_ai_url('/suggest'), files=files, timeout=120)

        if response.status_code == 200:
            return response.json().get('questions', [])

        print(f"❌ AI Suggest Error {response.status_code}: {response.text}")
        return []

    except requests.exceptions.ConnectionError:
        _connection_error('suggest')
        return []
    except Exception as e:
        print(f"❌ Unexpected Error: {e}")
        return []


def ask_ai_service(question, history=None, resource_id=None):
    """
    Sends a question to the FastAPI RAG endpoint and returns the grounded answer.

    Returns a dict with 'answer', 'citations' and 'is_grounded' on success,
    or {'error': '<friendly message>'} when the AI service cannot answer.
    """
    payload = {"query": question}
    if history:
        payload["history"] = history[-6:]
    if resource_id is not None:
        payload["resource_id"] = resource_id

    print(f"💬 Asking RAG Service: {question}")

    try:
        response = requests.post(_ai_url('/rag'), json=payload, timeout=RAG_TIMEOUT_SECONDS)

        if response.status_code == 200:
            data = response.json()
            return {
                'answer': data.get('answer', ''),
                'citations': data.get('citations', []),
                'is_grounded': bool(data.get('is_grounded', False)),
            }

        print(f"❌ AI RAG Error {response.status_code}: {response.text}")
        return {'error': 'The AI could not answer that right now. Please try again.'}

    except requests.exceptions.ConnectionError:
        _connection_error('rag')
        return {
            'error': "I'm having trouble connecting to the AI brain right now. "
                     "Please ensure the local Ollama server and FastAPI service are running."
        }
    except requests.exceptions.Timeout:
        print("❌ Timeout: The AI took too long to answer.")
        return {'error': 'The AI took too long to answer. Please try a shorter question.'}
    except Exception as e:
        print(f"❌ Unexpected Error: {e}")
        return {'error': 'Something went wrong while contacting the AI service.'}
