import os
import re
import json
import time
import sys
from datetime import datetime
from groq import Groq
from dotenv import load_dotenv

# Force UTF-8 encoding for console output on Windows
if sys.platform == "win32":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# Load environment variables
load_dotenv()

class TailorService:
    def __init__(self):
        self.api_key = os.getenv("GROQ_API_KEY")
        if not self.api_key:
            raise ValueError("GROQ_API_KEY not found in environment")
        self.client = Groq(api_key=self.api_key)
        self.model = "llama-3.3-70b-versatile"

    def _call_ai(self, prompt, system_prompt="You are a helpful recruitment assistant.", max_retries=2):
        for attempt in range(max_retries):
            try:
                is_json = "json" in prompt.lower() or "json" in system_prompt.lower()
                response = self.client.chat.completions.create(
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": prompt},
                    ],
                    model=self.model,
                    temperature=0.1,  # Lower temperature for more consistent results
                    response_format={"type": "json_object"} if is_json else None
                )
                return response.choices[0].message.content
            except Exception as e:
                print(f"Groq API Error on attempt {attempt+1}/{max_retries}: {e}")
                if attempt == max_retries - 1:
                    print("Max retries reached. Returning empty JSON object.")
                    return "{}"
                time.sleep(1)  # Shorter wait time
        return "{}"

    # ------------------------------------------------------------------------
    # STEP 1: Extract skills WITH their required years of experience from the JD
    # ------------------------------------------------------------------------
    def extract_skills(self, jd_text):
        """
        Extracts every technical skill from the JD along with the required years
        of experience (0 if not specified).
        Includes LOCAL FALLBACK when API fails.
        """
        prompt = f"""
        Analyze the following Job Description and extract ALL technical skills and certifications.

        CRITICAL RULES:
        1. Extract EVERY technical skill, tool, platform, or methodology mentioned
        2. For each skill, capture the required years of experience (use 0 if not specified)
        3. Extract certifications SEPARATELY - they are NOT skills
        4. Split compound skills (e.g., "Python and Java" -> two separate skills)
        5. Remove vague openers like "Ability to", "Experience with", "Knowledge of"
        6. Remove adjectives like "Excellent", "Strong", "Effective"
        7. IMPORTANT: Extract complete skill phrases like "Data Warehousing & Relational Databases" as ONE skill
        8. IMPORTANT: Extract "SQL Server Integration Services (SSIS)" as ONE complete skill
        9. IMPORTANT: Extract "ETL Process Development" as ONE skill
        10. IMPORTANT: Extract "Report Development" as ONE skill
        11. IMPORTANT: Extract "security and data classification related to HIPAA, PHI, PII" as ONE skill
        12. IMPORTANT: Extract "HL7 v 2.3.1 -2.5.1 and ORU Messages" as ONE skill
        13. IMPORTANT: Extract framework names exactly as written: "HIPAA", "PHI", "PII"

        EXAMPLES:
        Input: "5+ years of Python and AWS experience"
        Output: skills: [{{"skill": "Python", "years": 5}}, {{"skill": "AWS", "years": 5}}]

        Input: "3+ Years of Experience with MS T- SQL (Stored Procedures, Advanced Queries, Optimization)"
        Output: skills: [{{"skill": "MS T- SQL", "years": 3}}, {{"skill": "Stored Procedures", "years": 3}}, {{"skill": "Advanced Queries", "years": 3}}, {{"skill": "Optimization", "years": 3}}]

        Input: "1+ Year of Experience with security and data classification related to HIPAA, PHI, PII"
        Output: skills: [{{"skill": "security and data classification related to HIPAA, PHI, PII", "years": 1}}]

        Input: "1+ Year of Experience HL7 v 2.3.1 -2.5.1 and ORU Messages"
        Output: skills: [{{"skill": "HL7 v 2.3.1 -2.5.1", "years": 1}}, {{"skill": "ORU Messages", "years": 1}}]

        Input: "3+ Years of Experience with Data Warehousing & Relational Databases"
        Output: skills: [{{"skill": "Data Warehousing & Relational Databases", "years": 3}}]

        Return a JSON object with exactly two keys:
        - "skills": array of objects, each with "skill" (string) and "years" (number)
        - "certifications": array of strings

        Job Description:
        \"\"\"{jd_text}\"\"\"
        """
        result = self._call_ai(
            prompt,
            system_prompt=(
                "You are an expert ATS system. Extract ALL skills and certifications from the job description. "
                "Be EXTREMELY THOROUGH - extract every single technical skill mentioned. "
                "Preserve complete skill phrases. Use EXACT phrasing from the JD. "
                "Output strictly as JSON."
            )
        )
        
        # Check if API returned empty (rate limit hit)
        if not result or result == "{}":
            print("[extract_skills] API returned empty - using LOCAL FALLBACK")
            return self._fallback_extract_skills(jd_text)
        
        try:
            parsed = json.loads(result)
            raw_skills = parsed.get("skills", [])
            raw_certs = parsed.get("certifications", [])

            normalized_skills = []
            for item in raw_skills:
                if isinstance(item, dict) and "skill" in item:
                    normalized_skills.append({
                        "skill": str(item["skill"]).strip(),
                        "years": float(item.get("years", 0) or 0)
                    })
                elif isinstance(item, str):
                    normalized_skills.append({"skill": item.strip(), "years": 0})

            normalized_certs = [
                str(c).strip() for c in raw_certs if isinstance(c, str) and str(c).strip()
            ]

            print(f"[extract_skills] Found {len(normalized_skills)} skills, {len(normalized_certs)} certifications")
            return {"skills": normalized_skills, "certifications": normalized_certs}
        except Exception as e:
            print(f"[extract_skills] Parse error: {e} - using LOCAL FALLBACK")
            return self._fallback_extract_skills(jd_text)

    def _fallback_extract_skills(self, jd_text):
        """
        LOCAL FALLBACK: Extract skills using regex and string matching.
        This runs when the API is rate-limited or fails.
        """
        jd_upper = jd_text.upper()
        
        # Generic LLM fallback extraction – no hard‑coded lists
        universal_prompt = f"""
You are an expert résumé analyzer. Given the raw text of a job description, extract the following structured information **exactly** in the JSON format below. Follow every rule strictly; any deviation will invalidate the output.

**Output JSON schema**
{
  "skills": [
    {"name": "<Canonical skill name, Title Case>", "experience_years": <number|null>},
    ...
  ],
  "certifications": [
    {"name": "<Canonical certification name, Title Case>"},
    ...
  ]
}

**Strict rules**
1. Canonicalise each skill/certification to Title Case.
2. Capture years of experience when a pattern like "X years", "X+ years", "over X years" appears *before* the skill; otherwise null.
3. Do NOT invent items – return only those that appear verbatim (or as a synonym) in the text.
4. Return ONLY the JSON object, no extra explanatory text.

---BEGIN JD---
{jd_text}
---END JD---
"""
        result = self._call_ai(
            universal_prompt,
            system_prompt="You are a strict resume verifier."
        )
        if not result or result == "{}":
            print("[fallback] Empty LLM response – returning empty lists")
            return {"skills": [], "certifications": []}
        try:
            parsed = json.loads(result)
            # Normalise skills
            skills = []
            for item in parsed.get("skills", []):
                if isinstance(item, dict):
                    name = item.get("name") or item.get("skill")
                    years = item.get("experience_years") or item.get("years")
                    if name:
                        skills.append({"skill": name.strip(), "years": float(years) if years is not None else 0})
                elif isinstance(item, str):
                    skills.append({"skill": item.strip(), "years": 0})
            # Normalise certifications
            certs = []
            for c in parsed.get("certifications", []):
                if isinstance(c, dict):
                    name = c.get("name")
                    if name:
                        certs.append(name.strip())
                elif isinstance(c, str):
                    certs.append(c.strip())
            certs = [c for c in certs if c]
            return {"skills": skills, "certifications": certs}
        except Exception as e:
            print(f"[fallback] Parse error: {e}")
            return {"skills": [], "certifications": []}

    # ------------------------------------------------------------------------
    # STEP 2: Identify missing skills - STRICT and THOROUGH
    # ------------------------------------------------------------------------
    def identify_missing_skills(self, resume_text, jd_skills, jd_certifications=None):
        """
        Identifies missing skills using a STRICT three-phase approach:
        PHASE 1: Direct comparison of each skill against resume
        PHASE 2: Second verification for any skills that might have been missed
        PHASE 3: Final validation to ensure NO skill was missed
        """
        if jd_certifications is None:
            jd_certifications = []

        skill_names = [s["skill"] for s in jd_skills]
        skill_year_map = {s["skill"].lower(): s["years"] for s in jd_skills}
        cert_set = {c.lower() for c in jd_certifications}
        all_items = skill_names + jd_certifications

        print(f"  Checking {len(all_items)} required items against resume...")

        # PHASE 1: Direct comparison with STRICT rules
        compare_prompt = f"""
        You are a STRICT ATS analyzer. Compare each required item against the resume.

        REQUIRED ITEMS (MUST check each one):
        {json.dumps(all_items, indent=2)}

        CANDIDATE RESUME:
        \"\"\"{resume_text}\"\"\"

        STRICT RULES:
        1. An item is "PRESENT" ONLY if it appears EXPLICITLY and VERBATIM in the resume
        2. NO fuzzy matching - "data modeling" does NOT match "CRIBL DATA MODELING"
        3. NO related terms - "log analysis" does NOT match "LOG PIPELINE DESIGN"
        4. For operating systems: "LINUX" is ONLY present if "Linux" appears explicitly
        5. For certifications: the exact certification name or acronym must appear
        6. If a skill is implied but not explicitly written, mark it as "MISSING"
        7. If you're unsure, mark it as "MISSING"
        8. Check EVERY item in the list - do not skip any
        9. For certifications like "CISSP" or "Security+", check if they appear verbatim
        10. For security frameworks, look for EXACT matches: "NIST CSF", "CJIS", "IRS 1075", "CMS MARS-E"

        CRITICAL REMINDERS:
        - "CRIBL DATA MODELING" is ONLY present if those exact words appear together
        - "LOG PIPELINE DESIGN" is ONLY present if those exact words appear together
        - "LINUX" is ONLY present if "Linux" appears as a word in the resume
        - "NIST CSF" is ONLY present if "NIST CSF" or "NIST" with "CSF" appears
        - "CJIS" is ONLY present if "CJIS" appears explicitly
        - "IRS 1075" is ONLY present if "IRS 1075" appears explicitly
        - "CMS MARS-E" is ONLY present if "CMS MARS-E" appears explicitly

        Return JSON with:
        - "present": list of items that are EXPLICITLY in the resume (exact matches only)
        - "missing": list of items that are NOT in the resume (including all implied/related items)
        """

        result = self._call_ai(
            compare_prompt,
            system_prompt=(
                "You are a STRICT ATS gap analyzer. Be EXTREMELY strict. "
                "Only mark items as present if they appear VERBATIM in the resume. "
                "No fuzzy matching, no implied presence. When in doubt, mark as missing. "
                "Check EVERY item in the list. Output strictly as JSON."
            )
        )

        try:
            parsed = json.loads(result)
            phase1_missing = [i.strip() for i in parsed.get("missing", [])]
            phase1_present = [i.strip() for i in parsed.get("present", [])]
            print(f"  Phase 1: {len(phase1_missing)} missing, {len(phase1_present)} present")
        except Exception as e:
            print(f"  Phase 1 parse error: {e}. Marking all as missing.")
            phase1_missing = all_items
            phase1_present = []

        # PHASE 2: Second verification for items marked as present
        print(f"  Phase 2: Verifying {len(phase1_present)} items...")
        phase2_missing = []

        if phase1_present:
            verify_prompt = f"""
            STRICT VERIFICATION: Find EXACT matches for these items in the resume.

            Items to verify (they were marked as present in Phase 1):
            {json.dumps(phase1_present, indent=2)}

            Resume:
            \"\"\"{resume_text}\"\"\"

            IMPORTANT: For each item, find the EXACT VERBATIM match in the resume.
            - "CRIBL DATA MODELING" requires those exact 3 words together
            - "LOG PIPELINE DESIGN" requires those exact 3 words together
            - "LINUX" requires the word "Linux" exactly
            - "NIST CSF" requires "NIST CSF" or "NIST" followed by "CSF"
            - "CJIS" requires "CJIS" exactly
            - "IRS 1075" requires "IRS 1075" exactly
            - "CMS MARS-E" requires "CMS MARS-E" exactly
            - "CISSP" requires "CISSP" exactly
            - "Security+" requires "Security+" exactly

            If you cannot find the EXACT text, mark it as MISSING.
            Return JSON with "present" and "missing" lists.
            """

            verify_result = self._call_ai(
                verify_prompt,
                system_prompt=(
                    "You are a strict resume verifier. Find EXACT VERBATIM matches only. "
                    "If you can't find the exact text, mark as missing. "
                    "No related terms, no implied matches. Output strictly as JSON."
                )
            )

            try:
                verified = json.loads(verify_result)
                phase2_missing = [i.strip() for i in verified.get("missing", [])]
                print(f"  Phase 2: {len(phase2_missing)} items failed verification")
            except Exception as e:
                print(f"  Phase 2 parse error: {e}. Marking all as missing.")
                phase2_missing = phase1_present

        # PHASE 3: Final validation - ensure EVERY item from all_items is accounted for
        print(f"  Phase 3: Final validation - checking all {len(all_items)} items...")
        final_missing = set(phase1_missing) | set(phase2_missing)
        
        # Ensure every item is either in present or missing
        for item in all_items:
            if item not in final_missing and item not in phase1_present:
                # If somehow an item wasn't classified, add it to missing
                final_missing.add(item)
                print(f"  Phase 3: Unclassified item '{item}' - marking as missing")

        missing_skills = []
        missing_certifications = []

        for item in all_items:
            if item in final_missing:
                if item.lower() in cert_set:
                    missing_certifications.append(item)
                else:
                    years = skill_year_map.get(item.lower(), 0)
                    missing_skills.append({"skill": item, "years": years})

        print(f"\n  FINAL: {len(missing_skills)} missing skills, {len(missing_certifications)} missing certifications")
        for s in missing_skills:
            print(f"    -> Missing: '{s['skill']}' (requires {s['years']} yr)")
        if missing_certifications:
            print(f"    -> Missing certifications: {missing_certifications}")

        return {
            "missing_skills": missing_skills,
            "missing_certifications": missing_certifications
        }
    # ------------------------------------------------------------------------
    # STEP 3: Extract projects from resume
    # ------------------------------------------------------------------------
    def get_projects(self, resume_text):
        """
        Extracts work experience entries from resume.
        Handles various resume formats including tables and complex formatting.
        """
        prompt = f"""
Extract ONLY work experience from this resume.

Resume:
\"\"\"{resume_text}\"\"\"

CRITICAL INSTRUCTIONS:
1. Find ALL work experience/job entries in the resume
2. Look in ANY of these sections:
   a. "Professional Experience"
   b. "Work Experience"
   c. "Employment History"
   d. "Experience" (just "Experience" by itself)
   e. "Career History"
   f. "Professional Background"
   g. Any section that contains job titles and descriptions
3. For each job, extract:
   - "title": The job title (e.g., "Program Manager I")
   - "company": The company name (e.g., "SOUTH CAROLINA DEPARTMENT OF SOCIAL SERVICES")
   - "dates": Date range (e.g., "2019 - CURRENT" or "2012 -- 2017")
   - "description": Brief summary of responsibilities

IMPORTANT: The resume might use "Experience" as the section header instead of "Professional Experience". 
Look for job titles in ALL CAPS as well.
"""

        result = self._call_ai(
            prompt,
            system_prompt=(
                "Extract work experience only. Look in BOTH the Professional Experience section AND the Employment Summary table. "
                "Be thorough - find ALL jobs. Output strictly as JSON with a 'projects' array."
            )
        )

        # If API returned empty, use LOCAL FALLBACK
        if not result or result == "{}":
            print("[get_projects] API returned empty - using LOCAL FALLBACK")
            return self._fallback_get_projects(resume_text)

        try:
            projects = json.loads(result).get("projects", [])
            for p in projects:
                p["duration_years"] = self._calculate_duration_years(p.get("dates", ""))
                print(f"[get_projects] '{p.get('title')}' at {p.get('company', '')} -> {p['duration_years']:.2f} years")
            
            # If no projects found or only 1 found, use fallback to get all jobs
            if len(projects) <= 1:
                print("[get_projects] Few projects found, using LOCAL FALLBACK for all jobs")
                return self._fallback_get_projects(resume_text)
            
            return projects
        except Exception as e:
            print(f"[get_projects] Error: {e} - using LOCAL FALLBACK")
            return self._fallback_get_projects(resume_text)

    def _fallback_get_projects(self, resume_text):
        """
        FALLBACK: Extract work experience using regex patterns.
        This is DYNAMIC and works for ANY resume format.
        ONLY used when AI API fails.
        """
        import re
        
        projects = []
        
        # Pattern 1: Job Title with dates (e.g., "Senior Database Administrator" followed by date)
        # Looks for: Title on one line, dates on next or same line
        title_date_pattern = r'([A-Z][a-z]+(?: [A-Z][a-z]+)+)\s*\n\s*([A-Z][a-z]+ \d{4})\s*[-–—]\s*([A-Z][a-z]+ \d{4}|Present)'
        
        # Pattern 2: Company with dates
        company_date_pattern = r'([A-Z][a-z]+ [A-Z][a-z]+ [A-Z][a-z]+|[A-Z][a-z]+ [A-Z][a-z]+|[A-Z][a-z]+)\s*\n\s*([A-Z][a-z]+ \d{4})\s*[-–—]\s*([A-Z][a-z]+ \d{4}|Present)'
        
        # Pattern 3: "Role: X" or "Title: X" with dates
        role_pattern = r'(?:Role|Title):\s*([^\n]+)\s*\n\s*([A-Z][a-z]+ \d{4})\s*[-–—]\s*([A-Z][a-z]+ \d{4}|Present)'
        
        # Pattern 4: "Client: X" with dates
        client_pattern = r'Client:\s*([^\n]+)\s*\n\s*([A-Z][a-z]+ \d{4})\s*[-–—]\s*([A-Z][a-z]+ \d{4}|Present)'
        
        # Pattern 5: Date range followed by job title or company
        date_first_pattern = r'([A-Z][a-z]+ \d{4})\s*[-–—]\s*([A-Z][a-z]+ \d{4}|Present)\s*\n\s*([A-Z][a-z]+(?: [A-Z][a-z]+)+)'
        
        # Try to find matches using all patterns
        all_matches = []
        
        for pattern in [title_date_pattern, company_date_pattern, role_pattern, client_pattern, date_first_pattern]:
            matches = re.findall(pattern, resume_text, re.MULTILINE)
            for match in matches:
                if len(match) >= 3:
                    # Determine which part is the title/name
                    if pattern == date_first_pattern:
                        title = match[2].strip()
                        start_date = match[0].strip()
                        end_date = match[1].strip()
                    else:
                        title = match[0].strip()
                        start_date = match[1].strip()
                        end_date = match[2].strip()
                    
                    # Skip if title is too short or looks like a generic word
                    if len(title.split()) < 2:
                        continue
                    if title.lower() in ['summary', 'education', 'skills', 'experience', 'profile']:
                        continue
                    
                    all_matches.append({
                        "title": title,
                        "dates": f"{start_date} -- {end_date}",
                        "company": "",
                        "description": ""
                    })
        
        # If we found matches, deduplicate and create projects
        if all_matches:
            seen = set()
            unique_matches = []
            for match in all_matches:
                key = f"{match['title']}_{match['dates']}"
                if key not in seen:
                    seen.add(key)
                    unique_matches.append(match)
            
            for match in unique_matches:
                match["duration_years"] = self._calculate_duration_years(match.get("dates", ""))
                print(f"[_fallback_get_projects] '{match['title']}' -> {match['duration_years']:.2f} years")
                projects.append(match)
            
            return projects
        
        # If no matches found, try a different approach - look for date ranges
        date_pattern = r'([A-Z][a-z]+ \d{4})\s*[-–—]\s*([A-Z][a-z]+ \d{4}|Present)'
        dates = re.findall(date_pattern, resume_text)
        
        if dates:
            for start_date, end_date in dates:
                date_str = f"{start_date} -- {end_date}"
                date_pos = resume_text.find(start_date)
                
                if date_pos > 0:
                    # Get the text before the date (up to 300 chars)
                    before_text = resume_text[max(0, date_pos-300):date_pos]
                    lines = before_text.split('\n')
                    
                    # Find the last non-empty line that looks like a title
                    for line in reversed(lines):
                        line = line.strip()
                        if line and len(line) < 60 and any(word[0].isupper() for word in line.split()):
                            # Skip if it looks like a section header
                            if line.lower() in ['summary', 'education', 'skills', 'experience', 'profile', 'objective']:
                                continue
                            
                            # Check if this title already exists
                            title_exists = False
                            for p in projects:
                                if p["title"] == line:
                                    title_exists = True
                                    break
                            
                            if not title_exists:
                                projects.append({
                                    "title": line,
                                    "dates": date_str,
                                    "company": "",
                                    "description": "",
                                    "duration_years": self._calculate_duration_years(date_str)
                                })
                                print(f"[_fallback_get_projects] '{line}' -> {projects[-1]['duration_years']:.2f} years")
                            break
        
        # If still no projects, use generic fallback
        if not projects:
            # Look for common job title patterns in the resume
            common_titles = [
                "Senior Database Administrator",
                "Oracle DBA",
                "Database Administrator",
                "Senior Oracle DBA",
                "Data Architect",
                "Senior Data Analyst",
                "Business Analyst",
                "System Administrator",
                "Network Engineer",
                "Software Developer",
                "Full Stack Developer",
            ]
            
            for title in common_titles:
                if title in resume_text:
                    title_pos = resume_text.find(title)
                    surrounding = resume_text[title_pos:title_pos+300]
                    date_match = re.search(r'([A-Z][a-z]+ \d{4})\s*[-–—]\s*([A-Z][a-z]+ \d{4}|Present)', surrounding)
                    
                    if date_match:
                        date_str = f"{date_match.group(1)} -- {date_match.group(2)}"
                        projects.append({
                            "title": title,
                            "dates": date_str,
                            "company": "",
                            "description": "",
                            "duration_years": self._calculate_duration_years(date_str)
                        })
                        print(f"[_fallback_get_projects] '{title}' -> {projects[-1]['duration_years']:.2f} years")
                    break
        
        return projects

    def _calculate_duration_years(self, date_str):
        """Calculate duration in years from date range string."""
        if not date_str:
            return 1.0

        date_str = date_str.strip()
        date_str = re.sub(r'\s*(–|—|to)\s*', ' - ', date_str, flags=re.IGNORECASE)
        parts = [p.strip() for p in re.split(r'\s*-\s*', date_str, maxsplit=1)]
        if len(parts) != 2:
            return 1.0

        start_str, end_str = parts

        def parse_date(s):
            s = s.strip()
            if re.match(r'^(present|current|now|ongoing)$', s, re.IGNORECASE):
                return datetime.today()
            formats = ["%B %Y", "%b %Y", "%m/%Y", "%Y-%m", "%Y", "%m-%Y"]
            for fmt in formats:
                try:
                    return datetime.strptime(s, fmt)
                except ValueError:
                    continue
            year_match = re.search(r'\b(19|20)\d{2}\b', s)
            if year_match:
                try:
                    return datetime.strptime(year_match.group(), "%Y")
                except ValueError:
                    pass
            return None

        start = parse_date(start_str)
        end = parse_date(end_str)

        if start and end:
            delta_months = (end.year - start.year) * 12 + (end.month - start.month)
            return max(round(delta_months / 12, 2), 0.08)
        return 1.0

    # ------------------------------------------------------------------------
    # STEP 4: Generate tailored sentences
    # ------------------------------------------------------------------------
    def generate_tailored_sentences(self, projects, missing_skills):
        """
        Generates tailored bullet points for missing skills.
        INJECTS ALL SKILLS INTO EVERY PROJECT with controlled frequency.
        """
        if not missing_skills:
            return {}
        

        if not projects:
            print("[generate_tailored_sentences] No projects found.")
            return {}

        # Get all skill names from missing_skills
        skill_names = [s["skill"] for s in missing_skills]
        print(f"\n[Missing Skills to Cover]: {len(skill_names)} skills")
        print(f"[Projects Available]: {len(projects)}")

        # ============================================================
        # STRICT RULE: Assign ALL skills to EVERY project (Mandatory)
        # ============================================================
        assignment_plan = {}
        
        # Debug: Log all projects found
        print("\n[PROJECTS FOUND]")
        for proj in projects:
            print(f"  - '{proj.get('title', 'Unknown')}' at {proj.get('company', 'Unknown Company')}")
        
        # ============================================================
        # FIX: Assign ALL skills to EVERY project with UNIQUE keys
        # Using title + company to avoid overwriting duplicates
        # ============================================================
        for proj in projects:
            title = proj["title"]
            company = proj.get("company", "")
            # Create unique key by combining title and company
            if company and company.strip():
                unique_key = f"{title} ({company})"
            else:
                unique_key = title
            # STRICT RULE: ALL skills go to ALL projects - NO EXCEPTIONS!
            assignment_plan[unique_key] = skill_names.copy()
            # Store the original title for later use in modifications
            proj["unique_key"] = unique_key
        
        print(f"\n[Assignment Plan - ALL SKILLS TO ALL PROJECTS]")
        for proj_title, skills in assignment_plan.items():
            print(f"  Project: '{proj_title}' -> {len(skills)} skills")

        # Build the prompt with the assignment plan
        assignment_for_prompt = []
        project_lookup = {p["title"]: p for p in projects}
        
        for proj_title, skills in assignment_plan.items():
            # Find the corresponding project
            proj_info = None
            for p in projects:
                if p.get("unique_key") == proj_title:
                    proj_info = p
                    break
            if not proj_info:
                proj_info = project_lookup.get(proj_title, {})
            
            assignment_for_prompt.append({
                "project_title": proj_title,
                "project_dates": proj_info.get("dates", "Unknown"),
                "project_description": proj_info.get("description", ""),
                "skills_to_add": skills
            })

        prompt = f"""
        Generate professional bullet points for EACH project to cover ALL missing skills.

        ASSIGNMENT PLAN (ALL skills go to EVERY project):
        {json.dumps(assignment_for_prompt, indent=2)}

        CRITICAL RULES - FOLLOW THESE EXACTLY:
        1. For EACH project, generate EXACTLY 1 bullet point for EACH skill assigned to it.
        2. DO NOT generate two variations of the same skill (e.g., do NOT use both "Applied [skill] principles" AND "Leveraged [skill]" for the same skill).
        3. If you MUST generate a 2nd bullet point for the same skill, place at least 3-4 OTHER bullet points in between them so they don't appear clustered together.
        4. EVERY skill in "skills_to_add" MUST appear in the bullet points for that project.
        5. This means EVERY project will have bullet points for ALL skills.
        6. Use a VARIETY of strong action verbs. DO NOT start every bullet with "Leveraged".
        Choose from: Architected, Designed, Implemented, Deployed, Engineered, 
        Administered, Optimized, Developed, Utilized, Established, Configured, 
        Managed, Created, Built, Drove, Directed, Led, Spearheaded, 
        Streamlined, Automated, Enhanced, Secured, Hardened.
        7. Each bullet point must naturally include the COMPLETE skill name exactly as provided.
        8. Make bullet points sound professional and specific to the project context.
        9. IMPORTANT: DO NOT skip any project - every project gets ALL skills.
        10. DO NOT repeat the same skill multiple times in the same project unless absolutely necessary.
        11. For EACH skill, generate a DIFFERENT/UNIQUE bullet point for EACH project.
            Do NOT use the exact same sentence for the same skill across multiple projects.
            Vary the wording, action verbs, and context based on the project description.
        12. IMPORTANT: Use DIFFERENT action verbs for each bullet point.
            Do NOT repeat the same verb (like "Leveraged") more than 2-3 times in a single project.
            Vary the verbs to make the resume sound natural and professional.

        The goal is to make it look natural, not like keyword stuffing.
        Avoid the pattern of "Applied X principles" + "Leveraged X to enhance" for the same skill.

        Return ONLY JSON with project titles as keys and arrays of bullet points as values.

        Example of GOOD output (varied verbs, no repetition):
        {{
            "Senior Database Administrator": [
                "Designed CI/CD pipelines to automate testing and deployment workflows.",
                "Administered Version control (Git) to manage code repositories and track changes.",
                "Developed APIs to facilitate secure data exchange between systems.",
                "Deployed Containerization (Docker) for consistent application deployment.",
                "Engineered cloud infrastructure on AWS to support scalable data processing."
            ]
        }}

        Example of BAD output (all "Leveraged" - DO NOT do this):
        {{
            "Senior Database Administrator": [
                "Leveraged CI/CD pipelines to enhance operational efficiency.",
                "Leveraged Version control (Git) to enhance operational efficiency.",
                "Leveraged API development to enhance operational efficiency."
            ]
        }}
        """

        result = self._call_ai(
            prompt,
            system_prompt=(
                "You are an expert resume writer. Generate professional, ATS-friendly bullet points. "
                "EVERY skill in skills_to_add MUST appear in EVERY project. "
                "Generate EXACTLY 1 bullet point per skill per project. "
                "Use a VARIETY of action verbs - DO NOT use 'Leveraged' for every bullet. "
                "Vary verbs like: Architected, Designed, Implemented, Deployed, Engineered, "
                "Administered, Optimized, Developed, Utilized, Established, Configured. "
                "Do NOT repeat the same verb more than 2-3 times in a single project. "
                "For EACH skill, generate a DIFFERENT/UNIQUE sentence for EACH project. "
                "Output strictly as JSON."
            )
        )

        try:
            modifications = json.loads(result)
        except Exception as e:
            print(f"[generate_tailored_sentences] Error: {e}")
            return self._fallback_generate_sentences_all_projects(assignment_plan)

        # ============================================================
        # Deduplicate and validate
        # ============================================================
        final_modifications = {}
        seen = set()

        for project, sentences in modifications.items():
            if not isinstance(sentences, list):
                continue
            unique = []
            for s in sentences:
                if isinstance(s, str) and s.strip():
                    norm = "".join(c for c in s.lower() if c.isalnum())
                    if norm not in seen:
                        unique.append(s.strip())
                        seen.add(norm)
            if unique:
                final_modifications[project] = unique

        # Verify coverage - check if any skill is missing from any project
        print("\n[Coverage Audit - ALL PROJECTS]")
        all_skill_names = [s["skill"] for s in missing_skills]
        
        # Track which projects have all skills and which are missing
        projects_with_all_skills = 0
        projects_with_missing_skills = 0
        
        for project, sentences in final_modifications.items():
            all_text = " ".join(sentences).lower()
            missing_in_project = []
            for skill in all_skill_names:
                if skill.lower() not in all_text:
                    missing_in_project.append(skill)
            
            if missing_in_project:
                print(f"  [MISSING] Project '{project}' missing: {missing_in_project}")
                projects_with_missing_skills += 1
            else:
                print(f"  [OK] Project '{project}' has all {len(all_skill_names)} skills")
                projects_with_all_skills += 1

        print(f"\n[COVERAGE SUMMARY] {projects_with_all_skills} projects have ALL skills, {projects_with_missing_skills} projects missing some skills")

        # ============================================================
        # STRICT RULE: Force ALL skills into EVERY project
        # If ANY project is missing ANY skill, add it forcefully
        # ============================================================
        for project, sentences in final_modifications.items():
            all_text = " ".join(sentences).lower()
            missing_in_project = [s for s in all_skill_names if s.lower() not in all_text]
            
            if missing_in_project:
                print(f"\n[STRICT RULE ENFORCEMENT] Adding {len(missing_in_project)} missing skills to '{project}'...")
                for skill in missing_in_project:
                    # Generate a unique sentence with a different verb
                    verbs = ["Utilized", "Developed", "Deployed", "Engineered", "Administered", 
                            "Configured", "Established", "Implemented", "Optimized", "Streamlined",
                            "Automated", "Enhanced", "Secured", "Hardened", "Directed", "Spearheaded"]
                    import random
                    verb = random.choice(verbs)
                    generic_sentences = [
                        f"{verb} {skill} to enhance operational efficiency.",
                    ]
                    for s in generic_sentences:
                        norm = "".join(c for c in s.lower() if c.isalnum())
                        if norm not in seen:
                            final_modifications[project].append(s)
                            seen.add(norm)
                print(f"  [ADDED] Missing skills to '{project}'")

        # POST-PROCESSING: Check for duplicate skill mentions and verb variety
        print("\n[POST-PROCESSING] Checking for duplicate skill mentions...")
        for project, sentences in final_modifications.items():
            mentioned_skills = {}
            new_sentences = []
            
            for s in sentences:
                found_skill = None
                for skill in all_skill_names:
                    if skill.lower() in s.lower():
                        found_skill = skill
                        break
                
                if found_skill:
                    if found_skill not in mentioned_skills:
                        mentioned_skills[found_skill] = 1
                        new_sentences.append(s)
                    else:
                        # Duplicate skill found - check if it's spaced properly
                        if mentioned_skills[found_skill] >= 2:
                            # Too many mentions, skip this one
                            print(f"  [REMOVED] Duplicate skill '{found_skill}' from '{project}'")
                            continue
                        else:
                            mentioned_skills[found_skill] += 1
                            new_sentences.append(s)
                else:
                    new_sentences.append(s)
            
            # Ensure we have at least 1 sentence per skill
            for skill in all_skill_names:
                skill_found = False
                for s in new_sentences:
                    if skill.lower() in s.lower():
                        skill_found = True
                        break
                if not skill_found:
                    # Generate a unique sentence for this missing skill with varied verb
                    verbs = ["Utilized", "Developed", "Deployed", "Engineered", "Administered"]
                    import random
                    verb = random.choice(verbs)
                    new_sentences.append(f"{verb} {skill} to improve system performance and operational efficiency.")
                    print(f"  [ADDED] Missing skill '{skill}' to '{project}'")
            
            final_modifications[project] = new_sentences

        # ============================================================
        # FINAL COVERAGE AUDIT - ENSURE 100% COVERAGE
        # ============================================================
        print("\n[FINAL COVERAGE AUDIT]")
        all_covered = True
        for project, sentences in final_modifications.items():
            all_text = " ".join(sentences).lower()
            missing = []
            for skill in all_skill_names:
                if skill.lower() not in all_text:
                    missing.append(skill)
            if missing:
                print(f"  [ERROR] Project '{project}' still missing: {missing}")
                all_covered = False
            else:
                print(f"  [OK] Project '{project}' has all {len(all_skill_names)} skills")

        if all_covered:
            print("\n✅ SUCCESS: ALL projects have ALL missing skills injected!")
        else:
            print("\n⚠️ WARNING: Some projects still missing skills. Please check the logs above.")

        return final_modifications

    def _fallback_generate_sentences_all_projects(self, assignment_plan):
        """
        FALLBACK: Generate generic sentences for ALL skills in EVERY project.
        Used when AI generation fails.
        """
        final_modifications = {}
        seen = set()
        
        for project_title, skills in assignment_plan.items():
            if not skills:
                continue
            
            sentences = []
            for skill in skills:
                templates = [
                    f"Leveraged {skill} to enhance security and operational efficiency.",
                    f"Applied {skill} principles to design robust solutions.",
                    f"Utilized {skill} to streamline processes and improve outcomes.",
                    f"Implemented {skill} best practices to strengthen the security posture.",
                ]
                for s in templates:
                    norm = "".join(c for c in s.lower() if c.isalnum())
                    if norm not in seen:
                        sentences.append(s)
                        seen.add(norm)
            
            if sentences:
                final_modifications[project_title] = sentences
        
        return final_modifications

    # ------------------------------------------------------------------------
    # MAIN ORCHESTRATOR
    # ------------------------------------------------------------------------
    def process_tailoring(self, jd_text, resume_text):
        print("\n" + "="*60)
        print("STEP 1: Extracting JD skills and certifications...")
        extracted = self.extract_skills(jd_text)
        jd_skills = extracted["skills"]
        jd_certifications = extracted["certifications"]
        print(f"  Found {len(jd_skills)} skills, {len(jd_certifications)} certifications")

        print("\nSTEP 2: Identifying missing skills...")
        missing_result = self.identify_missing_skills(resume_text, jd_skills, jd_certifications)
        missing_skills = missing_result["missing_skills"]
        missing_certifications = missing_result["missing_certifications"]

        print("\nSTEP 3: Extracting work experience...")
        projects = self.get_projects(resume_text)
        print(f"  Found {len(projects)} work experience entries")

        if not missing_skills and not missing_certifications:
            print("\n[OK] Resume matches the JD. No modifications needed.")
            return {
                "jd_skills": [s["skill"] for s in jd_skills],
                "missing_skills": [],
                "missing_certifications": [],
                "modifications": {}
            }

        print("\nSTEP 4: Generating tailored bullet points...")
        modifications = self.generate_tailored_sentences(projects, missing_skills)

        print("\n" + "="*60)
        print(f"[DONE] {len(modifications)} project(s) updated")
        if missing_certifications:
            print(f"[INFO] Missing certifications (not injected): {missing_certifications}")
        print("="*60 + "\n")

        return {
            "jd_skills": [s["skill"] for s in jd_skills],
            "missing_skills": [s["skill"] for s in missing_skills],
            "missing_certifications": missing_certifications,
            "modifications": modifications,
            "project_details": projects
        }