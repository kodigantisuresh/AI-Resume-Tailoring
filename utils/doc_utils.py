import os
import re
import subprocess
import tempfile
from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
import PyPDF2
from pdf2docx import Converter

# Hardcode the LibreOffice path (since we know it's installed)
LIBREOFFICE_PATH = r"C:\Program Files\LibreOffice\program\soffice.exe"

def convert_doc_to_docx(input_path, output_path):
    """Convert .doc to .docx using LibreOffice"""
    if not os.path.exists(LIBREOFFICE_PATH):
        print(f"ERROR: LibreOffice not found at: {LIBREOFFICE_PATH}")
        print("Please install LibreOffice from: https://www.libreoffice.org/download/download/")
        return False
    
    try:
        # LibreOffice command to convert to docx
        cmd = [
            LIBREOFFICE_PATH,
            '--headless',
            '--convert-to', 'docx',
            '--outdir', os.path.dirname(output_path),
            input_path
        ]
        
        print(f"DEBUG: Running LibreOffice conversion...")
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        
        # LibreOffice creates the file with the same name in the output directory
        expected_output = os.path.join(
            os.path.dirname(output_path),
            os.path.basename(input_path).replace('.doc', '.docx')
        )
        
        if os.path.exists(expected_output):
            # Rename to the desired output path
            if os.path.exists(output_path):
                os.remove(output_path)
            os.rename(expected_output, output_path)
            print(f"DEBUG: LibreOffice successfully converted .doc to .docx")
            return True
        else:
            print(f"ERROR: LibreOffice conversion failed. Output not found.")
            print(f"Expected: {expected_output}")
            return False
            
    except subprocess.TimeoutExpired:
        print("ERROR: LibreOffice conversion timed out after 120 seconds")
        return False
    except Exception as e:
        print(f"ERROR: LibreOffice conversion error: {e}")
        return False

def extract_text_from_pdf(file_path):
    """Extract text from PDF files using PyPDF2"""
    text = ""
    try:
        with open(file_path, "rb") as file:
            reader = PyPDF2.PdfReader(file)
            for page in reader.pages:
                text += page.extract_text() + "\n"
    except Exception as e:
        print(f"Error extracting PDF: {e}")
    return text

def extract_text_from_docx(file_path):
    """Extract text from DOCX files using python-docx"""
    text = ""
    try:
        doc = Document(file_path)
        for para in doc.paragraphs:
            text += para.text + "\n"
    except Exception as e:
        print(f"Error extracting DOCX: {e}")
    return text

def extract_text_from_doc(file_path):
    """
    Extract text from legacy .doc files by converting to .docx first using LibreOffice.
    This is the MOST RELIABLE method on Windows.
    """
    # Create temp file for conversion
    temp_dir = os.path.dirname(file_path)
    temp_docx = os.path.join(temp_dir, f"temp_{os.path.basename(file_path).replace('.doc', '.docx')}")
    
    # Try LibreOffice conversion first (BEST method)
    if convert_doc_to_docx(file_path, temp_docx):
        try:
            text = extract_text_from_docx(temp_docx)
            # Clean up temp file
            if os.path.exists(temp_docx):
                os.remove(temp_docx)
            if text and text.strip():
                print(f"DEBUG: LibreOffice extraction successful: {len(text)} chars")
                return text
        except Exception as e:
            print(f"ERROR: Failed to read converted docx: {e}")
            if os.path.exists(temp_docx):
                try: os.remove(temp_docx)
                except: pass
    
    # Method 2: Try textract as fallback
    try:
        import textract
        text = textract.process(file_path).decode('utf-8', errors='ignore')
        if text and text.strip():
            print(f"DEBUG: textract extracted {len(text)} chars")
            return text
    except ImportError:
        print("WARNING: textract not installed (optional)")
    except Exception as e:
        print(f"WARNING: textract failed: {e}")
    
    # Method 3: Try antiword (Linux/Mac only)
    try:
        result = subprocess.run(
            ['antiword', file_path],
            capture_output=True,
            text=True,
            timeout=30
        )
        if result.returncode == 0 and result.stdout and result.stdout.strip():
            print(f"DEBUG: antiword extracted {len(result.stdout)} chars")
            return result.stdout
    except (subprocess.TimeoutExpired, FileNotFoundError, Exception) as e:
        pass
    
    # Method 4: Try catdoc (Linux/Mac only)
    try:
        result = subprocess.run(
            ['catdoc', file_path],
            capture_output=True,
            text=True,
            timeout=30
        )
        if result.returncode == 0 and result.stdout and result.stdout.strip():
            print(f"DEBUG: catdoc extracted {len(result.stdout)} chars")
            return result.stdout
    except (subprocess.TimeoutExpired, FileNotFoundError, Exception) as e:
        pass
    
    # Method 5: Final fallback - read as binary and clean
    try:
        with open(file_path, 'rb') as f:
            raw_data = f.read()
        
        # Try UTF-8 decode
        text = raw_data.decode('utf-8', errors='ignore')
        
        # Clean up binary garbage
        import string
        printable = set(string.printable)
        clean_text = ''.join(c for c in text if c in printable or c in '\n\r\t')
        clean_text = clean_text.replace('\x00', '')
        
        # Check if we have meaningful content
        keywords = ['experience', 'education', 'skills', 'summary', 'professional']
        if any(kw in clean_text.lower() for kw in keywords):
            print(f"DEBUG: Fallback extraction found {len(clean_text)} readable chars")
            return clean_text
        else:
            # Try Latin-1 encoding
            try:
                text = raw_data.decode('latin-1', errors='ignore')
                clean_text = ''.join(c for c in text if c in printable or c in '\n\r\t')
                clean_text = clean_text.replace('\x00', '')
                if any(kw in clean_text.lower() for kw in keywords):
                    print(f"DEBUG: Latin-1 fallback found {len(clean_text)} chars")
                    return clean_text
            except:
                pass
            print("WARNING: No readable text found in .doc file")
            return ""
    except Exception as e:
        print(f"ERROR: Fallback extraction failed: {e}")
        return ""

def get_text_from_file(file_path):
    """Extract text from various file formats including .doc, .docx, .pdf"""
    ext = os.path.splitext(file_path)[1].lower()
    
    if ext == ".pdf":
        return extract_text_from_pdf(file_path)
    elif ext == ".docx":
        return extract_text_from_docx(file_path)
    elif ext == ".doc":
        return extract_text_from_doc(file_path)
    else:
        # For .txt, .rtf, etc.
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                return f.read()
        except Exception as e:
            print(f"Error reading file: {e}")
            return ""

def normalize_all_bullets_font(doc):
    """
    Find ALL bullet points in the document and apply consistent font style.
    FIX: Uses BLACK color for ALL bullet points (not header colors).
    Forces color at the XML level to ensure it's applied.
    """
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    
    bullet_prefixes = ['•', '·', 'o', '-', '*', '➢', '>', '»', '●']
    
    # ============================================================
    # STEP 1: Find reference font name and size from EXISTING bullets
    # ============================================================
    reference_font_name = 'Calibri'
    reference_font_size = Pt(10)
    
    # Look for existing bullet points to copy their font
    for para in doc.paragraphs:
        text = para.text.strip()
        if text and any(text.startswith(p) for p in bullet_prefixes):
            if para.runs:
                r_run = para.runs[0]
                if r_run.font.name:
                    reference_font_name = r_run.font.name
                if r_run.font.size:
                    try:
                        if hasattr(r_run.font.size, 'pt'):
                            reference_font_size = Pt(r_run.font.size.pt)
                        else:
                            reference_font_size = Pt(10)
                    except:
                        reference_font_size = Pt(10)
                break
    
    # ============================================================
    # STEP 2: FORCE BLACK color for ALL bullet points
    # ============================================================
    # Use BLACK as the default color for ALL bullet points
    reference_font_color = RGBColor(0, 0, 0)  # BLACK
    color_hex = "000000"  # BLACK
    
    size_pt = reference_font_size.pt if hasattr(reference_font_size, 'pt') else reference_font_size
    print(f"DEBUG: Reference font: '{reference_font_name}' size {size_pt}pt, FORCING COLOR: BLACK ({color_hex})")
    
    # ============================================================
    # STEP 3: Apply to ALL bullet points (FORCE COLOR AT XML LEVEL)
    # ============================================================
    normalized_count = 0
    
    # Get all paragraphs (including newly inserted ones)
    all_paragraphs = list(doc.paragraphs)
    
    for para in all_paragraphs:
        text = para.text.strip()
        if text and any(text.startswith(p) for p in bullet_prefixes):
            if para.runs:
                for run in para.runs:
                    # Set font properties
                    run.font.name = reference_font_name
                    run.font.size = reference_font_size
                    run.font.bold = False
                    run.font.italic = False
                    run.font.underline = False
                    
                    # ============================================================
                    # FORCE BLACK COLOR - METHOD 1: Normal way
                    # ============================================================
                    try:
                        run.font.color.rgb = reference_font_color
                    except:
                        pass
                    
                    # ============================================================
                    # FORCE BLACK COLOR - METHOD 2: XML level (ALWAYS DO THIS)
                    # ============================================================
                    try:
                        rPr = run._element.get_or_add_rPr()
                        # Remove existing color elements
                        for color_elem in rPr.findall(qn('w:color')):
                            rPr.remove(color_elem)
                        # Add new color element with BLACK
                        color = OxmlElement('w:color')
                        color.set(qn('w:val'), color_hex)  # 000000 = BLACK
                        rPr.append(color)
                    except:
                        pass
                    
                    # ============================================================
                    # FORCE BLACK COLOR - METHOD 3: Style level
                    # ============================================================
                    try:
                        if para.style:
                            if para.style.font:
                                para.style.font.color.rgb = reference_font_color
                    except:
                        pass
                        
                normalized_count += 1
    
    print(f"DEBUG: Normalized {normalized_count} bullet points with BLACK color (000000)")
    return normalized_count

def create_tailored_docx(original_path, output_path, project_modifications):
    ext = os.path.splitext(original_path)[1].lower()
    work_path = original_path
    temp_docx = None
    
    # For .doc files, we need to convert to docx first
    if ext == ".doc":
        print(f"DEBUG: Converting .doc to .docx for '{original_path}'")
        temp_docx = original_path.replace(".doc", "_temp.docx")
        if convert_doc_to_docx(original_path, temp_docx):
            work_path = temp_docx
            print(f"DEBUG: Successfully converted .doc to .docx")
        else:
            print(f"ERROR: Could not convert .doc file. Using original.")
            work_path = original_path
    
    elif ext == ".pdf":
        print(f"DEBUG: Converting PDF to DOCX using pdf2docx for '{original_path}'")
        temp_docx = original_path.replace(".pdf", "_temp.docx")
        try:
            cv = Converter(original_path)
            cv.convert(temp_docx, start=0, end=None)
            cv.close()
            work_path = temp_docx
        except Exception as e:
            print(f"Error converting PDF: {e}")
        
    try:
        doc = Document(work_path)

        def normalize(text):
            """Remove all non-alphanumeric characters for robust matching"""
            if not text: return ""
            return re.sub(r'[^a-z0-9]', '', text.lower())

        def get_resolved_font(paragraph):
            """
            Walks up the style hierarchy to extract the EXACT font name and size
            from the original bullet point, so we can forcefully apply it.
            """
            # 1. Check explicit run formatting first (highest priority)
            if paragraph.runs:
                r = paragraph.runs[0]
                if r.font.name and r.font.size:
                    return r.font.name, r.font.size
                    
            # 2. Check the paragraph's style hierarchy
            style = paragraph.style
            while style:
                if style.font:
                    name = style.font.name
                    size = style.font.size
                    if name and size:
                        return name, size
                style = style.base_style
                
            # 3. Fallback to document's 'Normal' style
            try:
                normal = doc.styles['Normal']
                if normal.font.name and normal.font.size:
                    return normal.font.name, normal.font.size
            except:
                pass
                
            return "Times New Roman", Pt(12)  # Ultimate fallback for Word

        def apply_style_from_reference(new_p, ref_para):
            """
            Copy ALL style and formatting properties from ref_para to new_p.
            This ensures bullet points align perfectly with the original resume.
            FIX: Ensures proper indentation and alignment for ALL bullet points.
            """
            if not ref_para:
                return
            
            # ============================================================
            # STEP 1: Copy the paragraph style
            # ============================================================
            new_p.style = ref_para.style
            
            # ============================================================
            # STEP 2: Copy ALL paragraph formatting properties
            # ============================================================
            if ref_para.paragraph_format:
                # Alignment
                if ref_para.paragraph_format.alignment is not None:
                    new_p.paragraph_format.alignment = ref_para.paragraph_format.alignment
                
                # Left indent - CRITICAL for bullet alignment
                if ref_para.paragraph_format.left_indent is not None:
                    new_p.paragraph_format.left_indent = ref_para.paragraph_format.left_indent
                else:
                    new_p.paragraph_format.left_indent = Pt(36)  # Default for bullets
                
                # Right indent
                if ref_para.paragraph_format.right_indent is not None:
                    new_p.paragraph_format.right_indent = ref_para.paragraph_format.right_indent
                
                # First line indent - CRITICAL for bullet alignment
                if ref_para.paragraph_format.first_line_indent is not None:
                    new_p.paragraph_format.first_line_indent = ref_para.paragraph_format.first_line_indent
                else:
                    new_p.paragraph_format.first_line_indent = Pt(-18)  # Default for bullets
                
                # Space before
                if ref_para.paragraph_format.space_before is not None:
                    new_p.paragraph_format.space_before = ref_para.paragraph_format.space_before
                else:
                    new_p.paragraph_format.space_before = Pt(0)
                
                # Space after - CRITICAL for spacing between bullets
                if ref_para.paragraph_format.space_after is not None:
                    new_p.paragraph_format.space_after = ref_para.paragraph_format.space_after
                else:
                    new_p.paragraph_format.space_after = Pt(0)
                
                # Line spacing
                if ref_para.paragraph_format.line_spacing is not None:
                    new_p.paragraph_format.line_spacing = ref_para.paragraph_format.line_spacing
                else:
                    new_p.paragraph_format.line_spacing = 1.0
                
                # Line spacing rule
                if ref_para.paragraph_format.line_spacing_rule is not None:
                    new_p.paragraph_format.line_spacing_rule = ref_para.paragraph_format.line_spacing_rule
                else:
                    new_p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
                
                # Keep with next - prevents extra space between bullets
                if ref_para.paragraph_format.keep_with_next is not None:
                    new_p.paragraph_format.keep_with_next = ref_para.paragraph_format.keep_with_next
            
            # ============================================================
            # STEP 3: Copy tab stops
            # ============================================================
            if ref_para.paragraph_format and ref_para.paragraph_format.tab_stops:
                try:
                    new_p.paragraph_format.tab_stops.clear_all()
                    for tab_stop in ref_para.paragraph_format.tab_stops:
                        try:
                            new_p.paragraph_format.tab_stops.add_tab_stop(
                                tab_stop.position,
                                tab_stop.alignment if hasattr(tab_stop, 'alignment') else None,
                                tab_stop.leader if hasattr(tab_stop, 'leader') else None
                            )
                        except:
                            new_p.paragraph_format.tab_stops.add_tab_stop(Pt(36))
                except:
                    try:
                        new_p.paragraph_format.tab_stops.clear_all()
                        new_p.paragraph_format.tab_stops.add_tab_stop(Pt(36))
                    except:
                        pass
            
            # ============================================================
            # STEP 4: Copy font properties from reference (BUT FORCE BLACK)
            # ============================================================
            if ref_para.runs and new_p.runs:
                r_run = ref_para.runs[0]
                for n_run in new_p.runs:
                    # Font name
                    if r_run.font.name:
                        n_run.font.name = r_run.font.name
                    else:
                        n_run.font.name = "Calibri"
                    
                    # Font size
                    if r_run.font.size:
                        n_run.font.size = r_run.font.size
                    else:
                        n_run.font.size = Pt(10)
                    
                    # FIX: FORCE BLACK color for ALL bullet points
                    n_run.font.color.rgb = RGBColor(0, 0, 0)  # BLACK
                    # Force via XML as well
                    try:
                        from docx.oxml.ns import qn
                        from docx.oxml import OxmlElement
                        rPr = n_run._element.get_or_add_rPr()
                        for color_elem in rPr.findall(qn('w:color')):
                            rPr.remove(color_elem)
                        color = OxmlElement('w:color')
                        color.set(qn('w:val'), "000000")
                        rPr.append(color)
                    except:
                        pass
                    
                    # Style attributes
                    n_run.font.bold = False
                    n_run.font.italic = False
                    n_run.font.underline = False
            
            # ============================================================
            # STEP 5: Ensure NO extra spacing is added
            # ============================================================
            try:
                new_p.paragraph_format.space_before = Pt(0)
                new_p.paragraph_format.space_after = Pt(0)
            except:
                pass

        def inject_into_paragraphs(paragraphs, title, additions):
            """Core logic to find a title, skip header lines, and inject bullet points"""
            
            # ============================================================
            # FIX: Clean the title to remove company name in parentheses
            # This allows matching "Product Owner / Creatio Developer (TMF Health Quality Institute)"
            # against "Product Owner / Creatio Developer" in the resume
            # ============================================================
            clean_title = title
            # Remove company name in parentheses at the end
            # e.g., "Product Owner / Creatio Developer (TMF Health Quality Institute)" → "Product Owner / Creatio Developer"
            match = re.match(r'^(.+?)\s*\([^)]+\)$', title)
            if match:
                clean_title = match.group(1).strip()
            else:
                # If no parentheses, just use as-is
                clean_title = title
            
            t_norm = normalize(clean_title)
            t_parts = clean_title.split('/')
            t_norm_alt = normalize(t_parts[0]) if len(t_parts) > 1 else t_norm
            
            # Create multiple variations of the title for flexible matching
            title_variations = []
            title_variations.append(t_norm)  # Full normalized title
            
            # Add each part separately (for titles with slashes)
            for part in t_parts:
                part_norm = normalize(part.strip())
                if len(part_norm) > 3:  # Only add meaningful parts
                    title_variations.append(part_norm)
            
            # Add common variations
            # For "Network Security SME", also try "network security" and "security sme"
            if "Network Security SME" in title:
                title_variations.append(normalize("Network Security"))
                title_variations.append(normalize("Security SME"))
            
            # For "IT/OT Specialist", add variations
            if "IT/OT" in title:
                title_variations.append(normalize("ITOT"))
                title_variations.append(normalize("IT Specialist"))
                title_variations.append(normalize("OT Specialist"))
            
            # ============================================================
            # FIX: Handle Oracle DBA titles with variations
            # ============================================================
            # Handle "Senior Oracle Database Administrator" variations
            if "Senior Oracle Database Administrator" in title:
                title_variations.append(normalize("Senior Oracle DBA"))
                title_variations.append(normalize("Oracle DBA"))
                title_variations.append(normalize("Oracle Database Administrator"))
                # Remove "(Contractor)" suffix variations
                title_variations.append(normalize("Senior Oracle Database Administrator Contractor"))
            
            if "Senior Oracle DBA" in title:
                title_variations.append(normalize("Senior Oracle Database Administrator"))
                title_variations.append(normalize("Oracle Database Administrator"))
            
            # Handle "Senior TECH LEAD" variations
            if "Senior TECH LEAD" in title:
                title_variations.append(normalize("Senior Tech Lead"))
                title_variations.append(normalize("Tech Lead"))
                title_variations.append(normalize("Advance Support Team"))
                title_variations.append(normalize("Senior TECH LEAD Advance Support Team"))
            
            # Handle "Onsite Oracle Support Engineer" variations
            if "Onsite Oracle Support Engineer" in title:
                title_variations.append(normalize("Oracle Support Engineer"))
                title_variations.append(normalize("Onsite Oracle Support"))
            
            # Handle "Senior Database Administrator" variations
            if "Senior Database Administrator" in title and "Oracle" not in title:
                title_variations.append(normalize("Database Administrator"))
                title_variations.append(normalize("Senior DBA"))
            
            # Remove common suffixes for matching
            # This handles cases where the document has "(Contractor)" but the title doesn't
            title_without_suffix = re.sub(r'\s*\([^)]*\)', '', title).strip()
            if title_without_suffix != title:
                title_variations.append(normalize(title_without_suffix))
            
            # Remove duplicates
            title_variations = list(set(title_variations))
            
            # ============================================================
            # SMART SECTION DETECTION - Track work vs non-work sections
            # ============================================================
            in_forbidden_section = False
            work_section_found = False
            section_boundary_detected = False
            
            # Indicators for work sections
            work_indicators = [
    "experience",      # → "Professional Experience", "Work Experience", "Experience"
    "work",            # → "Work History", "Work Experience"
    "employment",      # → "Employment History"
    "position",        # → "Positions Held"
    "role",            # → "Roles"
    "client",          # → "Client Projects"
    "project",         # → "Projects"
    "contract",        # → "Contract Work"
    "assignment",      # → "Assignments"
    "consultant",      # → "Consulting"
    "senior",          # → "Senior Engineer"
    "lead",            # → "Lead Developer"
    "architect",       # → "Architect"
    "engineer",        # → "Engineer"
    "developer",       # → "Developer"
    "analyst",         # → "Analyst"
    "manager",         # → "Manager"
    "director",        # → "Director"
    "specialist",      # → "Specialist"
    "booz",            # → "Booz Allen Hamilton"
    "allen",           # → "Booz Allen Hamilton"
    "hamilton",        # → "Booz Allen Hamilton"
    "army",            # → "US Army"
    "research",        # → "Research"
    "lab",             # → "Lab"
    "hpc",             # → "High Performance Computing"
    "program",         # → "Program Manager"
    "office",          # → "Office"
    "security",        # → "Security"
    "earlier",         # → "EARLIER CAREER"
    "coordinator",     # → "Program Coordinator" (for Nakia Griffin)
    "caregiver",       # → "Personal Caregiver" (for Nakia Griffin)
]
            
            # Indicators for non-work sections (should be skipped)
            skip_indicators = [
    "summary",         # → "Professional Summary"
    "profile",         # → "Profile"
    "objective",       # → "Objective"
    "overview",        # → "Overview"
    "introduction",    # → "Introduction"
    "certification",   # → "Certifications"
    "competency",      # → "Core Competencies"
    "skill",           # → "Skills"
    "tool",            # → "Tools"
    "technology",      # → "Technologies"
    "education",       # → "Education"
    "training",        # → "Training"
    "reference",       # → "References"
    "accomplishment",  # → "Accomplishments"
    "award",           # → "Awards"
    "honor",           # → "Honors"
    "additional",      # → "Additional Information"
    "detail",          # → "Details"
    "qualification",   # → "Qualifications"
    "core",            # → "Core"
    "executive",       # → "Executive Summary"
    "career",          # → "Career"
    "highlights",      # → "Career Highlights"
    "professional"     # → "Professional Experience"
]

            matched = False
            for p_idx, para in enumerate(paragraphs):
                p_text = para.text.strip()
                if not p_text: continue
                p_norm = normalize(p_text)
                p_lower = p_text.lower()

                # ============================================================
                # SMART DETECTION: Detect section boundaries
                # ============================================================
                # Check if this is a section header (short text)
                is_section_header = len(p_text.split()) < 8
                
                if is_section_header:
                    # Check if it's a work section header
                    is_work_header = False
                    for indicator in work_indicators:
                        if indicator in p_lower:
                            is_work_header = True
                            break
                    
                    # Check if it's a skip section header
                    is_skip_header = False
                    for indicator in skip_indicators:
                        if indicator in p_lower:
                            is_skip_header = True
                            break
                    
                    # Update section state
                    # FIX: WORK headers take priority over SKIP headers
                    if is_work_header:
                        in_forbidden_section = False
                        work_section_found = True
                        print(f"DEBUG: Entered WORK section: '{p_text[:40]}...'")
                    elif is_skip_header:
                        in_forbidden_section = True
                        work_section_found = False
                        print(f"DEBUG: Entered SKIP section: '{p_text[:40]}...'")
                    elif not is_work_header and not is_skip_header:
                        if not work_section_found:
                            in_forbidden_section = True
                            print(f"DEBUG: Unknown section, marking as SKIP: '{p_text[:40]}...'")
                        else:
                            in_forbidden_section = False

                # ============================================================
                # STRICT RULE: Skip if in forbidden section
                # ============================================================
                if in_forbidden_section:
                    continue

                # ============================================================
                # STRICT RULE: Only allow injection if work section has been found
                # ============================================================
                if not work_section_found:
                    continue

                # --- IMPROVED MATCHING LOGIC ---
                is_match = False

                # 1. Check if any variation matches the paragraph text
                for variation in title_variations:
                    if variation in p_norm:
                        is_match = True
                        break

                # ============================================================
                # FIX 3: Handle ALL CAPS and unusual formatting
                # ============================================================

                # 10. Special case: Handle ALL CAPS titles (e.g., "PROGRAM MANAGER I")
                if not is_match:
                    # Check if the paragraph text in ALL CAPS matches the title
                    p_upper = p_text.upper()
                    clean_title_upper = clean_title.upper()
                    if clean_title_upper in p_upper:
                        is_match = True
                        print(f"DEBUG: Matched via ALL CAPS: '{clean_title_upper}' in '{p_upper[:50]}...'")

                # 11. Special case: Handle titles with Roman numerals (e.g., "Program Manager I")
                if not is_match:
                    import re
                    # Remove Roman numerals from title for matching
                    title_no_roman = re.sub(r'\s+[IVXLCDM]+$', '', clean_title).strip()
                    if title_no_roman != clean_title:
                        title_no_roman_norm = normalize(title_no_roman)
                        if title_no_roman_norm in p_norm:
                            is_match = True
                            print(f"DEBUG: Matched title without Roman numeral: '{title_no_roman}'")

                # 12. Special case: Handle titles with extra spaces or special characters
                if not is_match:
                    # Try matching with all non-alphanumeric characters removed
                    p_alnum = re.sub(r'[^a-zA-Z0-9]', '', p_text)
                    title_alnum = re.sub(r'[^a-zA-Z0-9]', '', clean_title)
                    if title_alnum.lower() in p_alnum.lower():
                        is_match = True
                        print(f"DEBUG: Matched via alphanumeric-only: '{title_alnum}'")
                
                # 2. If no match yet, check if ALL parts of the title appear in the paragraph
                if not is_match:
                    all_parts_present = True
                    for part in t_parts:
                        part_norm = normalize(part.strip())
                        if len(part_norm) > 3 and part_norm not in p_norm:
                            all_parts_present = False
                            break
                    if all_parts_present and len(t_parts) > 1:
                        is_match = True
                
                # 3. Special case: "Network Security SME" - check for key terms
                if not is_match and "Network Security SME" in title:
                    if "network" in p_lower and "security" in p_lower and ("sme" in p_lower or "security" in p_lower):
                        is_match = True
                
                # 4. Special case: "IT/OT Specialist" - check for "it/ot" or "itot"
                if not is_match and "IT/OT" in title:
                    if "it/ot" in p_lower or "itot" in p_lower or "it specialist" in p_lower or "ot specialist" in p_lower:
                        is_match = True
                
                # 5. Special case: "Network architect" - check for variations
                if not is_match and "Network architect" in title:
                    if "network architect" in p_lower or "cloud specialist" in p_lower:
                        is_match = True
                
                # 6. Special case: "Senior Oracle Database Administrator" - check for partial matches
                if not is_match and "Senior Oracle Database Administrator" in title:
                    if "senior oracle" in p_lower and "database" in p_lower and "administrator" in p_lower:
                        is_match = True
                    if "oracle dba" in p_lower and "senior" in p_lower:
                        is_match = True
                    if "senior oracle dba" in p_lower:
                        is_match = True
                
                # 7. Special case: "Senior TECH LEAD" - check for partial matches
                if not is_match and "Senior TECH LEAD" in title:
                    if "tech lead" in p_lower and "senior" in p_lower:
                        is_match = True
                    if "advance support" in p_lower:
                        is_match = True
                    if "senior tech lead" in p_lower:
                        is_match = True
                    if "advance support team" in p_lower:
                        is_match = True
                
                # 8. Special case: "Onsite Oracle Support Engineer" - check for partial matches
                if not is_match and "Onsite Oracle Support Engineer" in title:
                    if "onsite oracle" in p_lower and "support" in p_lower:
                        is_match = True
                    if "oracle support engineer" in p_lower:
                        is_match = True
                
                # 9. Special case: "Senior Oracle DBA" - check for partial matches
                if not is_match and "Senior Oracle DBA" in title:
                    if "senior oracle" in p_lower and "dba" in p_lower:
                        is_match = True
                    if "oracle dba" in p_lower and "senior" in p_lower:
                        is_match = True
                # --- END IMPROVED MATCHING LOGIC ---

                if is_match:
                    # Set matched = True IMMEDIATELY when match is found
                    matched = True
                    print(f"DEBUG: MATCH FOUND for '{title}' in WORK section: '{p_text[:50]}...'")
                    
                    # SMART PLACEMENT: Skip over "Header" lines (Dates, Locations)
                    insert_idx = p_idx + 1
                    header_keywords = [
    "present", "20", "19", "18", "17", "16", "15", "14", "13", "12", "11", "10", "09", "08", "07", "06", "05", "04", "03", "02", "01", "00",
    "january", "february", "march", "april", "may", "june", 
    "july", "august", "september", "october", "november", "december",
    "jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec",
    " _ ", " - ", "client:", "company:", "location", "remote", "hybrid", "onsite",
    "platforms:", "platforms", "charlotte", "nc", "ny", "ca", "tx", "fl", "il", "pa", "oh", "mi", "nj", "va", "wa", "ma", "co", "az", "or", "tn",
    "united states", "usa", "remote", "hybrid", "onsite", "office", "headquarters"
]
                    # Check up to 10 paragraphs ahead for header lines
                    for i in range(1, 10):
                        if p_idx + i < len(paragraphs):
                            next_p = paragraphs[p_idx + i]
                            next_text = next_p.text.lower()
                            next_text_clean = next_p.text.strip()

                            # ============================================================
                            # CRITICAL FIX: Check if this is a NEW SECTION HEADER
                            # If it is, STOP skipping and inject BEFORE it
                            # ============================================================
                            is_new_section = False
                            # Check if the line is a section header (short text)
                            if len(next_text_clean.split()) < 8:
                                # Common section headers that should STOP the skip
                                section_headers = [
                                    "education", "certifications", "skills", "summary", "profile",
                                    "experience", "employment", "work", "professional", "accomplishments",
                                    "awards", "publications", "references", "additional", "languages",
                                    "interests", "volunteer", "community", "leadership", "training",
                                    "certificates", "licenses", "clearance", "security", "earlier career",
                                    "professional experience", "work experience", "employment history"
                                ]
                                for header in section_headers:
                                    if header in next_text:
                                        is_new_section = True
                                        print(f"DEBUG: DETECTED NEW SECTION HEADER: '{next_text_clean[:30]}...' - STOPPING SKIP")
                                        break
                            
                            if is_new_section:
                                # Inject BEFORE the new section header
                                insert_idx = p_idx + i
                                break

                            # Check if this is a bullet point (should NOT be skipped)
                            bullet_prefixes = ['•', '·', 'o', '-', '*', '➢', '>', '»', '●']
                            if next_text_clean and any(next_text_clean.startswith(p) for p in bullet_prefixes):
                                # Found a bullet point - inject BEFORE it
                                print(f"DEBUG: Found bullet point, stopping skip: '{next_text_clean[:30]}...'")
                                insert_idx = p_idx + i
                                break

                            # ============================================================
                            # Header detection - skip location and date lines
                            # ============================================================
                            is_header_line = False
                            
                            # Check for date patterns (years, months)
                            if any(kw in next_text for kw in header_keywords):
                                is_header_line = True
                            
                            # Check for location patterns (city, state, remote, hybrid)
                            if len(next_text_clean.split()) < 8:
                                location_indicators = ["charlotte", "nc", "ny", "ca", "tx", "fl", "il", "pa", "oh", "mi", "nj", "va", "wa", "ma", "co", "az", "or", "tn", "remote", "hybrid", "onsite", "office"]
                                if any(indicator in next_text.lower() for indicator in location_indicators):
                                    is_header_line = True
                            
                            # Check if it's a short line that looks like a location/date
                            if len(next_text_clean.split()) <= 4 and any(char.isdigit() for char in next_text_clean):
                                is_header_line = True
                            
                            if is_header_line:
                                insert_idx = p_idx + i + 1
                                print(f"DEBUG: Skipping header/location line: '{next_p.text[:30]}...'")
                            else:
                                break  # Found the first non-header line
                    
                    # Reference para for styling – pick the nearest existing bullet paragraph with a run
                    bullet_prefix = "•"
                    ref_para = None
                    # Prefer the paragraph at insert_idx (the line after any header we skipped)
                    if insert_idx < len(paragraphs):
                        candidate = paragraphs[insert_idx]
                        if candidate.runs:
                            ref_para = candidate
                        else:
                            # Walk backwards until we find a paragraph that contains a run (existing bullet)
                            walk_idx = insert_idx - 1
                            while walk_idx >= 0:
                                if paragraphs[walk_idx].runs:
                                    ref_para = paragraphs[walk_idx]
                                    break
                                walk_idx -= 1
                    # Fallback to the paragraph right after the title if still not found
                    if ref_para is None and p_idx + 1 < len(paragraphs):
                        if paragraphs[p_idx + 1].runs:
                            ref_para = paragraphs[p_idx + 1]
                    # Final fallback – use the title paragraph itself
                    if ref_para is None:
                        ref_para = para
                    # Determine bullet prefix based on the reference paragraph's first character
                    stripped = ref_para.text.strip()
                    if stripped and (stripped[0] in ["·", "o", "-", "*", "•", "➢", ">", "»", "●"] or ord(stripped[0]) > 127):
                        bullet_prefix = "•" if ord(stripped[0]) > 127 else stripped[0]
                    
                    if type(additions) != list: 
                        additions = [additions]
                    
                    # Inject sentences in reverse order to maintain correct order
                    for addition in reversed(additions):
                        new_text = f"{bullet_prefix} {addition}"
                        if insert_idx < len(paragraphs):
                            new_p = paragraphs[insert_idx].insert_paragraph_before(new_text)
                            # CRITICAL: Copy ALL formatting from reference
                            apply_style_from_reference(new_p, ref_para)
                        else:
                            new_p = paragraphs[-1].insert_paragraph_before(new_text)
                            apply_style_from_reference(new_p, ref_para)
                    
                    print(f"DEBUG: SUCCESSFULLY INJECTED {len(additions)} sentences for '{title}' in WORK section")
                    break # STOP SEARCHING FOR THIS TITLE ONCE INJECTED
            
            return matched

        # Define injected_titles BEFORE using it
        injected_titles = set()

        # Step 1: Process Main Body Paragraphs
        for title, additions in project_modifications.items():
            if inject_into_paragraphs(doc.paragraphs, title, additions):
                injected_titles.add(title)

        # ============================================================
        # FIX: Step 2: Process ALL Tables Recursively
        # This is CRITICAL for resumes that use tables!
        # ============================================================
        def scan_tables_for_injection(container, injected_titles_set):
            """Recursively scan all tables in the document"""
            if not hasattr(container, 'tables'):
                return
            
            for table in container.tables:
                for row in table.rows:
                    for cell in row.cells:
                        # Check if any title matches in this cell's paragraphs
                        for title, additions in project_modifications.items():
                            if title in injected_titles_set:
                                continue
                            
                            if inject_into_paragraphs(cell.paragraphs, title, additions):
                                injected_titles_set.add(title)
                                print(f"DEBUG: Injected into table cell for '{title}'")
                        
                        # Recursively check nested tables
                        scan_tables_for_injection(cell, injected_titles_set)

        # Scan ALL tables in the document
        scan_tables_for_injection(doc, injected_titles)

        # ============================================================
        # Step 3: NORMALIZE ALL BULLET POINTS FONT
        # This is the NEW logic that fixes the font issue
        # ============================================================
        print("DEBUG: Normalizing all bullet points font...")
        normalized_count = normalize_all_bullets_font(doc)
        print(f"DEBUG: Font normalization complete. {normalized_count} bullet points updated.")

        # Step 4: FINAL CLEANUP - Remove empty space, forced page breaks, and garbage text
        page_pattern = re.compile(r'^page\s+\d+$', re.IGNORECASE)
        
        for para in list(doc.paragraphs):
            p_text = para.text.strip()
            
            # 1. Remove hard page breaks/section breaks often inserted by PDF conversion
            if 'w:br' in para._element.xml and 'type="page"' in para._element.xml:
                para._element.clear_content() 
            
            # 2. Remove "Page X" labels that were pushed into the content
            if page_pattern.match(p_text):
                p_element = para._element
                if p_element.getparent() is not None:
                    p_element.getparent().remove(p_element)
                continue

            # 3. Sanitize non-standard bullet characters at the start of paragraphs only
            if p_text and ord(p_text[0]) > 127:
                para.text = "• " + p_text[1:].strip()
            
            # 4. Remove accidental empty paragraphs that create "gaps"
            if not p_text and len(para.runs) == 0:
                p_element = para._element
                if p_element.getparent() is not None:
                    p_element.getparent().remove(p_element)

        doc.save(output_path)
        print(f"DEBUG: Aggressive Injection Complete. Titles Injected: {len(injected_titles)}/{len(project_modifications)}")
        for t in project_modifications.keys():
            if t not in injected_titles:
                print(f"WARNING: Could not find job title '{t}' in the document.")
        
    finally:
        # Cleanup temporary files
        if temp_docx and os.path.exists(temp_docx):
            try:
                os.remove(temp_docx)
                print(f"DEBUG: Cleaned up temp file: {temp_docx}")
            except:
                pass
            
    return output_path