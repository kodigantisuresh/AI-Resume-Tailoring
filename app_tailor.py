import os
import uuid
import json
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from services.tailor_service import TailorService
from utils.doc_utils import get_text_from_file, create_tailored_docx

app = FastAPI(title="Resume Tailor AI")

# CORS setup
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# Initialize service
tailor_service = TailorService()

# Ensure directories exist
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

@app.middleware("http")
async def add_no_cache_header(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response

# Mount frontend
app.mount("/static", StaticFiles(directory="frontend/tailor"), name="static")

@app.get("/")
async def read_root():
    return FileResponse("frontend/tailor/index.html")

@app.post("/tailor")
async def tailor_resume(
    resume: UploadFile = File(...),
    jd_text: str = Form(None),
    jd_file: UploadFile = File(None)
):
    # 1. Handle JD input (text or file)
    final_jd_text = ""
    if jd_text:
        final_jd_text = jd_text
    elif jd_file:
        jd_path = os.path.join(UPLOAD_DIR, f"jd_{uuid.uuid4()}_{jd_file.filename}")
        with open(jd_path, "wb") as f:
            f.write(await jd_file.read())
        final_jd_text = get_text_from_file(jd_path)
    
    if not final_jd_text:
        raise HTTPException(status_code=400, detail="Job Description is required")

    # 2. Save and Parse Resume
    resume_path = os.path.join(UPLOAD_DIR, f"resume_{uuid.uuid4()}_{resume.filename}")
    with open(resume_path, "wb") as f:
        f.write(await resume.read())
    
    resume_text = get_text_from_file(resume_path)

    try:
        # 3. Process with AI
        result = tailor_service.process_tailoring(final_jd_text, resume_text)
        modifications = result.get("modifications", {})
        
        print(f"DEBUG: Modifications found: {json.dumps(modifications, indent=2)}")
        
        if not modifications:
            return JSONResponse({
                "message": "Resume already matches the JD perfectly! No additions needed.",
                "download_url": None,
                "jd_skills": result.get("jd_skills", []),
                "missing_skills": []
            })

        # 4. Generate updated document
        output_filename = f"Tailored_{resume.filename.rsplit('.', 1)[0]}.docx"
        output_path = os.path.join(UPLOAD_DIR, output_filename)
        
        create_tailored_docx(resume_path, output_path, modifications)
        
        return {
            "message": "Resume tailored successfully!",
            "download_url": f"/download/{output_filename}",
            "modifications": modifications,
            "jd_skills": result.get("jd_skills", []),
            "missing_skills": result.get("missing_skills", []),
            "project_details": result.get("project_details", [])
        }
        
    except Exception as e:
        print(f"Error in tailoring process: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/download/{filename}")
async def download_file(filename: str):
    file_path = os.path.join(UPLOAD_DIR, filename)
    if os.path.exists(file_path):
        return FileResponse(
            path=file_path, 
            filename=filename, 
            media_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
        )
    raise HTTPException(status_code=404, detail="File not found")

if __name__ == "__main__":
    import uvicorn
    print("\n" + "="*50)
    print("RESUME TAILOR AI IS STARTING")
    print("Open your browser at: http://localhost:8000")
    print("="*50 + "\n")
    uvicorn.run(app, host="127.0.0.1", port=8000)
