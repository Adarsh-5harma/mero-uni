from vector_store import search_vector_store
from schemas import SearchQuery

import sys
import os
import shutil
sys.path.append(".")

from fastapi import FastAPI, UploadFile, File, HTTPException
import pymupdf
import ollama
from schemas import ResourceMetadata

app = FastAPI(title="MeroUni AI Service")

@app.get("/")
def health_check():
    return {"status": "AI Service is running"}

@app.post("/extract", response_model=ResourceMetadata)
async def extract_metadata(file: UploadFile = File(...)):
    # 1. Check if the file is a PDF
    if not file.filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed.")

    # 2. Save the uploaded file temporarily to disk
    temp_file_path = f"temp_{file.filename}"
    with open(temp_file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    try:
        # 3. Read the PDF using PyMuPDF
        doc = pymupdf.open(temp_file_path)
        if len(doc) == 0:
            raise HTTPException(status_code=400, detail="PDF is empty.")

        # Get text from Page 1 and 2 (skip page 0 if it's a cover image, but let's just grab first 2)
        text = ""
        for page_num in range(min(2, len(doc))):
            text += doc[page_num].get_text()
        
        if len(text.strip()) < 50:
            raise HTTPException(status_code=400, detail="No readable text found. PDF might be a scanned image.")

        # 4. Send to Local Ollama
        response = ollama.chat(
            model='qwen2.5-coder:3b',
            messages=[
                {
                    'role': 'user', 
                    'content': f'Extract metadata from this text: {text[:1500]}'
                }
            ],
            format=ResourceMetadata.model_json_schema(),
            options={
                'num_predict': 300, 
                'temperature': 0.0, 
            },
            think=False 
        )
        
        # 5. Validate the output with Pydantic
        metadata = ResourceMetadata.model_validate_json(response['message']['content'])
        
        return metadata

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    
    finally:
        # Close the PyMuPDF document to release the Windows file lock
        try:
            doc.close()
        except:
            pass
        
        # Now it's safe to delete the temp file
        if os.path.exists(temp_file_path):
            os.remove(temp_file_path)

@app.post("/search")
async def search_documents(request: SearchQuery):
    print(f"🔍 Searching for: {request.query}")
    
    try:
        # 1. Get the top 3 chunks from ChromaDB
        results = search_vector_store(request.query, n_results=3)
        
        # Extract the text from the results
        context_text = "\n\n".join(results['documents'][0])
        
        # 2. Ask Ollama to generate an answer based ONLY on the context
        print("🤖 Generating answer with Qwen...")
        prompt = f"""
        You are a helpful university AI assistant for MeroUni. 
        Answer the student's question using ONLY the context provided below. 
        If the answer is not in the context, say "I could not find the answer in the provided documents."
        Keep the answer concise and clear.
        
        Context:
        {context_text}
        
        Student Question: {request.query}
        """
        
        response = ollama.chat(
            model='qwen2.5-coder:3b',
            messages=[{'role': 'user', 'content': prompt}],
            options={'temperature': 0.2}, # Slight creativity for natural language
            think=False # Keep it fast
        )
        
        ai_answer = response['message']['content']
        
        # 3. Format the response for Django
        formatted_results = []
        for i in range(len(results['documents'][0])):
            formatted_results.append({
                "text": results['documents'][0][i],
                "page": results['metadatas'][0][i]['page'],
                "resource_id": results['metadatas'][0][i]['resource_id'],
            })
            
        return {
            "answer": ai_answer,
            "results": formatted_results
        }
        
    except Exception as e:
        print(f"❌ Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))