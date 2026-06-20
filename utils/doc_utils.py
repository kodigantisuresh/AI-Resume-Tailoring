import os
from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
import PyPDF2
from pdf2docx import Converter

def extract_text_from_pdf(file_path):
    # Still useful for AI analysis in TailorService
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
    text = ""
    try:
        doc = Document(file_path)
        for para in doc.paragraphs:
            text += para.text + "\n"
    except Exception as e:
        print(f"Error extracting DOCX: {e}")
    return text

def get_text_from_file(file_path):
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".pdf":
        return extract_text_from_pdf(file_path)
    elif ext == ".docx":
        return extract_text_from_docx(file_path)
    else:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()

import re

def create_tailored_docx(original_path, output_path, project_modifications):
    ext = os.path.splitext(original_path)[1].lower()
    work_path = original_path
    temp_docx = None
    
    if ext == ".pdf":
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

        def apply_style_from_reference(new_p, ref_para):
            """Copy style and font properties from ref_para to new_p, forcing professional black text"""
            if not ref_para: return
            new_p.style = ref_para.style
            
            # WIPE AND RESET: Clear all hidden PDF formatting that causes the "staircase" effect
            new_p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
            new_p.paragraph_format.tab_stops.clear_all() # Delete all hidden/messy tab stops
            
            # PERFECT ALIGNMENT: Force standard professional indentation (Screenshot 2 look)
            # We set a tab stop at 36pt to match the left_indent
            new_p.paragraph_format.tab_stops.add_tab_stop(Pt(36)) 
            new_p.paragraph_format.left_indent = Pt(36) # 0.5 inches total
            new_p.paragraph_format.first_line_indent = Pt(-18) # -0.25 inches hanging
            
            # STRICT: Force absolute zero gaps to prevent "large space" issue
            new_p.paragraph_format.space_before = Pt(0)
            new_p.paragraph_format.space_after = Pt(0)
            new_p.paragraph_format.line_spacing = 1.0 
            new_p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
            
            if ref_para.runs and new_p.runs:
                r_run = ref_para.runs[0]
                for n_run in new_p.runs:
                    n_run.font.name = r_run.font.name
                    n_run.font.size = r_run.font.size
                    n_run.font.bold = False 
                    n_run.font.italic = False 
                    n_run.font.underline = False
                    n_run.font.color.rgb = RGBColor(0, 0, 0)

        def inject_into_paragraphs(paragraphs, title, additions):
            """Core logic to find a title, skip header lines, and inject bullet points"""
            t_norm = normalize(title)
            t_parts = title.split('/')
            t_norm_alt = normalize(t_parts[0]) if len(t_parts) > 1 else t_norm
            
            # SECTION AWARENESS: track if we are in a forbidden section (Education, Summary, etc.)
            in_forbidden_section = False
            forbidden_keywords = ["education", "academic", "certification", "profile", "summary", "objective", "contact", "references"]
            work_keywords = ["experience", "work", "employment", "history", "projects"]

            matched = False
            for p_idx, para in enumerate(paragraphs):
                p_text = para.text.strip()
                if not p_text: continue
                p_norm = normalize(p_text)
                p_lower = p_text.lower()

                # Detect Section Headers (usually short)
                if len(p_text.split()) < 4:
                    if any(kw in p_lower for kw in forbidden_keywords):
                        in_forbidden_section = True
                    elif any(kw in p_lower for kw in work_keywords):
                        in_forbidden_section = False

                if in_forbidden_section:
                    continue

                if (t_norm in p_norm or (len(t_norm_alt) > 10 and t_norm_alt in p_norm)) and len(p_text.split()) < 75:
                    print(f"DEBUG: MATCH FOUND for '{title}'")
                    
                    # SMART PLACEMENT: Skip over "Header" lines (Dates, Locations)
                    # We look ahead up to 3 paragraphs to find where the actual bullets start
                    insert_idx = p_idx + 1
                    header_keywords = ["present", "20", "19", "january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december", " – ", " - "]
                    
                    for i in range(1, 4):
                        if p_idx + i < len(paragraphs):
                            next_p = paragraphs[p_idx + i]
                            next_text = next_p.text.lower()

                            # STOP SIGN: Don't skip past a new section boundary (e.g., EDUCATION)
                            if len(next_text.split()) < 4 and any(kw in next_text for kw in forbidden_keywords):
                                break

                            # If it looks like a date or location, or is part of the header block
                            if any(kw in next_text for kw in header_keywords) or (len(next_text.split()) < 5 and not next_text.startswith((".", "•", "·", "o", "-", "*"))):
                                insert_idx = p_idx + i + 1
                                print(f"DEBUG: Skipping header line: '{next_p.text[:30]}...'")
                            else:
                                break # Found the first non-header line
                    
                    # Reference para for styling (the one at our insertion point or below)
                    ref_para = None
                    bullet_prefix = "•"
                    if insert_idx < len(paragraphs):
                        ref_para = paragraphs[insert_idx]
                        stripped = ref_para.text.strip()
                        # Enhanced detection: if it starts with a known bullet or a weird symbol from PDF
                        if stripped and (stripped[0] in ["·", "o", "-", "*", "•", "➢"] or ord(stripped[0]) > 127):
                            bullet_prefix = "•" if ord(stripped[0]) > 127 else stripped[0]
                    elif p_idx + 1 < len(paragraphs):
                        ref_para = paragraphs[p_idx+1]
                    
                    if type(additions) != list: additions = [additions]
                    for addition in reversed(additions):
                        # USE TAB: Using a tab (\t) ensures perfect alignment with the new tab stop
                        new_text = f"{bullet_prefix}\t{addition}"
                        if insert_idx < len(paragraphs):
                            new_p = paragraphs[insert_idx].insert_paragraph_before(new_text)
                        else:
                            continue 
                        apply_style_from_reference(new_p, ref_para)
                    matched = True
                    break # STOP SEARCHING FOR THIS TITLE ONCE INJECTED
            return matched

        # Track which titles we successfully injected
        injected_titles = set()

        # Step 1: Process Main Body Paragraphs
        for title, additions in project_modifications.items():
            if inject_into_paragraphs(doc.paragraphs, title, additions):
                injected_titles.add(title)

        # Step 2: Process All Tables Recursively
        def scan_tables(container):
            if not hasattr(container, 'tables'): return
            for table in container.tables:
                for row in table.rows:
                    for cell in row.cells:
                        # Check titles in this cell
                        for title, additions in project_modifications.items():
                            # Skip if already injected elsewhere to prevent duplicates
                            if title in injected_titles: continue
                            
                            if inject_into_paragraphs(cell.paragraphs, title, additions):
                                injected_titles.add(title)
                        # Recurse into nested tables
                        scan_tables(cell)

        scan_tables(doc)

        # Step 3: FINAL CLEANUP - Remove empty space, forced page breaks, and garbage text
        # This allows the resume to grow naturally and removes PDF-conversion "leftovers"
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
        # Cleanup temporary file
        if temp_docx and os.path.exists(temp_docx):
            try: os.remove(temp_docx)
            except: pass
            
    return output_path
