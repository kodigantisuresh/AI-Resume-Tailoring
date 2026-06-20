import os
import json
from groq import Groq
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class TailorService:
    def __init__(self):
        self.api_key = os.getenv("GROQ_API_KEY")
        if not self.api_key:
            raise ValueError("GROQ_API_KEY not found in environment")
        self.client = Groq(api_key=self.api_key)
        self.model = "llama-3.3-70b-versatile"

    def _call_ai(self, prompt, system_prompt="You are a helpful recruitment assistant."):
        response = self.client.chat.completions.create(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
            model=self.model,
            response_format={"type": "json_object"} if "json" in prompt.lower() else None
        )
        return response.choices[0].message.content

    def extract_skills(self, jd_text):
        prompt = f"""
        Extract a list of ONLY the core technical skills, tools, and platforms from the following Job Description. 
        STRICT FILTERING: 
        1. STRIP away all years of experience requirements (e.g., '10+ years of' or '5+ years of' or '7 years in').
        2. STRIP away all introductory phrases (e.g., 'Ability to', 'Experience with', 'Strong knowledge of').
        3. STRIP away all descriptors (e.g., 'Excellent', 'Strong', 'Effective').
        4. SMART SPLITTING: If a requirement contains 'AND', 'OR', or '&', split them into separate, individual skills.
        
        Example: '5+ YEARS OF EXPERIENCE IN TECHNICAL WRITING AND SOP DOCUMENTATION' should be extracted as: 'TECHNICAL WRITING', 'SOP DOCUMENTATION'.
        Return the result as a JSON object with a key 'skills' which is an array of strings.
        
        Job Description:
        {jd_text}
        """
        result = self._call_ai(prompt, system_prompt="Extract ONLY the core technical skill names. Strip away years, descriptors, and 'ability to' phrases.")
        try:
            return json.loads(result).get("skills", [])
        except:
            return []

    def identify_missing_skills(self, resume_text, jd_skills):
        prompt = f"""
        Given the following list of required skills (full phrases): {jd_skills}
        And the following candidate resume text:
        {resume_text}
        
        Identify which of the required skills are NOT mentioned or implied in the resume. 
        MANDATORY: Preserve the EXACT FULL PHRASING of the skills provided in the list above.
        Return the result as a JSON object with a key 'missing_skills' which is an array of strings.
        """
        result = self._call_ai(prompt, system_prompt="Identify missing technical skills using EXACT JD PHRASING. Do not shorten.")
        try:
            return json.loads(result).get("missing_skills", [])
        except:
            return []

    def get_projects(self, resume_text):
        prompt = f"""
        Identify ONLY the 'Experience', 'Work History', or 'Employment' section in the following resume.
        DO NOT include the 'Education', 'Certifications', 'Profile', 'Summary', 'Academic Background', or 'Objective' sections.
        
        List each job role/project title and its EXACT DATES/TIMEFRAME (e.g., 'Jan 2020 - Dec 2022').
        IMPORTANT: Keep the title and dates SEPARATE. Do not put the dates inside the title string.
        Return the result as a JSON object with a key 'projects' which is an array of objects, 
        each with 'title', 'dates', and 'description' keys.
        
        Resume:
        {resume_text}
        """
        result = self._call_ai(prompt, system_prompt="Extract ONLY work experience job titles and dates as JSON. Explicitly IGNORE Education, Certifications, and Summary sections.")
        try:
            return json.loads(result).get("projects", [])
        except:
            return []

    def generate_tailored_sentences(self, projects, missing_skills):
        if not missing_skills:
            return {}

        prompt = f"""
        I want to update a candidate's resume projects to include missing skills and satisfy experience requirements.
        
        Missing Requirements (includes skills and required years of experience): 
        {missing_skills}
        
        Existing Projects (with dates):
        {json.dumps(projects, indent=2)}
        
        TASK:
        1. MANDATORY: Every single skill listed in the "Missing Requirements" above MUST be included in the final output. 
        2. FREQUENCY: For EACH missing skill, you MUST generate between 3 to 7 unique sentences. Ensure every skill appears at least twice in total.
        3. DISTRIBUTION: You MUST distribute these occurrences for each skill across different projects from the list above. Do not cluster them in one place.
        4. NATURAL INTEGRATION: Use the exact skill name provided, but weave it NATURALLY into a professional sentence. Avoid robotic phrases like "My ability to..." or "I have the...". Instead, use action-oriented phrasing (e.g., "Leveraged [Skill] to...", "Utilized [Skill] for...", "Expertly applied [Skill] in...").
        5. NO DUPLICATES: Every sentence MUST be unique and phrased differently. DO NOT repeat the exact same sentence or phrasing across different projects or within the same project. REPETITION IS A FAILURE.
        6. CONTEXT: Write natural-sounding, professional sentences specific to the project context.
        7. IMPORTANT: Break each skill/task into its OWN separate sentence. 
        8. NO FORMATTING: Return ONLY plain text. Do NOT use bolding (**), italics, or any markdown.
        
        Return the result as a JSON object where:
        - The keys are the EXACT project titles provided above.
        - The values are an ARRAY of strings (each string is a single separate sentence/bullet point for that project).
        
        Example format:
        {{
            "Project Title A": [
                "Detailed sentence including Skill X...",
                "Professional sentence including Skill Y..."
            ],
            "Project Title B": [
                "Unique sentence including Skill X in this context...",
                "Another unique sentence including Skill Y..."
            ]
        }}
        """
        result = self._call_ai(prompt, system_prompt="Generate unique resume additions as a JSON array of sentences per project. REPETITION IS FORBIDDEN.")
        try:
            modifications = json.loads(result)
            # HARD LOCK DEDUPLICATION: Catch even "near-duplicates" by normalizing text
            final_modifications = {}
            seen_normalized = set()
            
            for project, sentences in modifications.items():
                unique_list = []
                for s in sentences:
                    # Clean and normalize for comparison (removes spaces/punctuation)
                    norm_s = "".join(char for char in s.lower() if char.isalnum())
                    if s.strip() and norm_s not in seen_normalized:
                        unique_list.append(s.strip())
                        seen_normalized.add(norm_s)
                if unique_list:
                    final_modifications[project] = unique_list
            return final_modifications
        except:
            return {}

    def process_tailoring(self, jd_text, resume_text):
        jd_skills = self.extract_skills(jd_text)
        missing_skills = self.identify_missing_skills(resume_text, jd_skills)
        
        projects = self.get_projects(resume_text)
        
        if not missing_skills:
            return {
                "jd_skills": jd_skills,
                "missing_skills": [],
                "modifications": {}
            }
            
        modifications = self.generate_tailored_sentences(projects, missing_skills)
        
        return {
            "jd_skills": jd_skills,
            "missing_skills": missing_skills,
            "modifications": modifications,
            "project_details": projects
        }
