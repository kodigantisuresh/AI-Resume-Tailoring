# Resume Tailor AI

An advanced, end-to-end AI-powered document manipulation system designed to autonomously align candidate resumes with specific job descriptions. By leveraging Large Language Models (LLMs) and deep DOM/DOCX structural parsing, it identifies skill gaps and dynamically injects highly contextual, professionally generated bullet points directly into the candidate's work experience sections.

## 🚀 Tech Stack
- **Backend**: Python, FastAPI, Uvicorn
- **AI Integration**: Groq API (`llama-3.3-70b-versatile`)
- **Document Processing**: `python-docx`, `pdf2docx`, `PyPDF2`
- **Frontend**: Vanilla HTML5, CSS3 (Glassmorphism design), Vanilla JavaScript (ES6+), `docx-preview`, `JSZip`

## 🧠 System Architecture & Workflow

### Backend Process
1. **API Layer**: FastAPI endpoints receive multipart form data (the resume file and the Job Description text/file).
2. **Text Extraction**: Converts PDF to DOCX on the fly (if needed) and extracts raw text using `PyPDF2`/`python-docx`.
3. **AI Pipeline (Groq / Llama 3.3 70B)**:
   - **Extraction**: Parses the JD to isolate core technical skills, stripping away fluff and experience requirements.
   - **Gap Analysis**: Compares extracted JD skills against the parsed resume text to identify missing keywords.
   - **Contextual Generation**: Extracts project history (Titles and Dates) from the resume and generates unique, contextually relevant bullet points incorporating the missing skills. Enforces strict deduplication.
4. **Document Injection**: Deep-parses the DOCX XML structure. Locates the correct project sections, safely skips headers/metadata, and injects the AI-generated bullet points while perfectly inheriting the document's original font, spacing, and styling constraints. 
5. **Sanitization**: Cleans up PDF-conversion artifacts (e.g., rogue page breaks, staircase formatting).

### Frontend Process
1. **User Interface**: A modern, responsive glassmorphism UI built with Vanilla CSS variables and grid layouts.
2. **Interaction**: Drag-and-drop zone for file uploads handling `change` and `drop` events.
3. **Asynchronous Processing**: Uses `fetch` API to send multipart data to the FastAPI backend and display an interactive loading state.
4. **Dynamic Rendering**: Parses the JSON response to visually highlight the missing skills and the newly generated project bullet points directly in the DOM.
5. **In-Browser Preview**: Leverages `docx-preview` and `JSZip` to fetch the processed `.docx` blob and render a live visual preview of the tailored document without requiring Microsoft Word.

## ⚙️ Installation & Usage

1. **Clone the repository** and navigate to the project root.
2. **Set up Environment Variables**:
   Create a `.env` file in the root directory:
   ```env
   GROQ_API_KEY=your_groq_api_key_here
   ```
3. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```
4. **Run the Server**:
   ```bash
   python app_tailor.py
   ```
5. **Access the Application**:
   Open your browser and navigate to `http://localhost:8000`.
