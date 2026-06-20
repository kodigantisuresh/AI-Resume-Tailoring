document.addEventListener('DOMContentLoaded', () => {
    const dropZone = document.getElementById('drop-zone');
    const resumeInput = document.getElementById('resume-file');
    const tailorBtn = document.getElementById('tailor-btn');
    const loader = document.getElementById('loader');
    const resultSection = document.getElementById('result-section');
    const resultMessage = document.getElementById('result-message');
    const modsList = document.getElementById('modifications-list');
    const downloadBtn = document.getElementById('download-btn');
    const previewBtn = document.getElementById('preview-btn');
    const previewModal = document.getElementById('preview-modal');
    const previewContainer = document.getElementById('preview-container');
    const closePreview = document.getElementById('close-preview');

    let selectedResume = null;
    let currentDownloadUrl = null;

    dropZone.addEventListener('click', () => resumeInput.click());
    // ... existing drop zone and input listeners ...
    dropZone.addEventListener('dragover', (e) => { e.preventDefault(); dropZone.classList.add('active'); });
    dropZone.addEventListener('dragleave', () => dropZone.classList.remove('active'));
    dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        dropZone.classList.remove('active');
        if (e.dataTransfer.files.length) {
            selectedResume = e.dataTransfer.files[0];
            dropZone.querySelector('p').textContent = `Selected: ${selectedResume.name}`;
        }
    });

    resumeInput.addEventListener('change', (e) => {
        if (e.target.files.length) {
            selectedResume = e.target.files[0];
            dropZone.querySelector('p').textContent = `Selected: ${selectedResume.name}`;
        }
    });

    // Close preview modal
    closePreview.addEventListener('click', () => {
        previewModal.classList.add('hidden');
        document.body.style.overflow = 'auto';
    });

    previewModal.addEventListener('click', (e) => {
        if (e.target === previewModal) closePreview.click();
    });

    previewBtn.addEventListener('click', async () => {
        if (!currentDownloadUrl) {
            alert("No tailored resume found. Please process again.");
            return;
        }
        
        console.log("DEBUG: Starting preview for:", currentDownloadUrl);
        loader.classList.remove('hidden');
        
        try {
            // Ensure docx library is loaded
            if (typeof docx === 'undefined') {
                throw new Error("The preview library is still loading. Please wait a moment and try again.");
            }

            const response = await fetch(currentDownloadUrl);
            if (!response.ok) throw new Error("Could not fetch the file from server.");
            
            const blob = await response.blob();
            
            // Clear and prepare container
            previewContainer.innerHTML = '<div id="rendering-msg" style="color: #1e293b; text-align: center; padding: 2rem;">Rendering Resume...</div>';
            
            // Render the docx
            await docx.renderAsync(blob, previewContainer);
            
            // Success - Show modal
            const msg = document.getElementById('rendering-msg');
            if (msg) msg.remove();
            
            loader.classList.add('hidden');
            previewModal.classList.remove('hidden');
            document.body.style.overflow = 'hidden';
            console.log("DEBUG: Preview rendered successfully.");
            
        } catch (err) {
            loader.classList.add('hidden');
            console.error('Preview error:', err);
            alert(`Preview Error: ${err.message}`);
        }
    });

    tailorBtn.addEventListener('click', async () => {
        const jdText = document.getElementById('jd-text').value;
        if (!selectedResume) { alert('Please upload your resume first.'); return; }
        if (!jdText) { alert('Please provide a Job Description.'); return; }

        const formData = new FormData();
        formData.append('resume', selectedResume);
        if (jdText) formData.append('jd_text', jdText);

        loader.classList.remove('hidden');
        resultSection.classList.add('hidden');

        try {
            const response = await fetch('/tailor', { method: 'POST', body: formData });
            const data = await response.json();
            if (!response.ok) throw new Error(data.detail || 'Failed');

            loader.classList.add('hidden');
            resultSection.classList.remove('hidden');
            resultMessage.textContent = data.message;
            
            // Clear previous mods
            modsList.innerHTML = '';
            
            // 1. Show Detected Missing Skills
            if (data.missing_skills && data.missing_skills.length > 0) {
                const skillsDiv = document.createElement('div');
                skillsDiv.className = 'skills-info';
                skillsDiv.innerHTML = `
                    <h4>Skills Missing from Resume:</h4>
                    <div class="skills-tags">
                        ${data.missing_skills.map(skill => `<span class="skill-tag">${skill}</span>`).join('')}
                    </div>
                    <p class="explanation">Found in JD but not in your original resume.</p>
                `;
                modsList.appendChild(skillsDiv);
            }

            // 2. Show New Additions (Modifications)
            if (data.modifications && Object.keys(data.modifications).length > 0) {
                const additionsHeader = document.createElement('h4');
                additionsHeader.textContent = 'Auto-Generated Additions to Projects:';
                additionsHeader.style.marginTop = '2rem';
                additionsHeader.style.marginBottom = '1rem';
                modsList.appendChild(additionsHeader);

                Object.entries(data.modifications).forEach(([title, additions]) => {
                    const item = document.createElement('div');
                    item.className = 'mod-item';
                    
                    const project = data.project_details?.find(p => {
                        const pTitle = p.title.toLowerCase().trim();
                        const mTitle = title.toLowerCase().trim();
                        return pTitle === mTitle || pTitle.includes(mTitle) || mTitle.includes(pTitle);
                    });
                    const dates = project ? project.dates : '';
                    const additionsArray = Array.isArray(additions) ? additions : [additions];

                    const highlightedAdditions = additionsArray.map(text => {
                        let processedOutput = String(text || "");
                        if (data.missing_skills && Array.isArray(data.missing_skills)) {
                            data.missing_skills.forEach(skill => {
                                if (skill && typeof skill === 'string') {
                                    const skillName = skill.split(' (')[0];
                                    if (skillName && skillName.trim()) {
                                        try {
                                            const escapedSkill = skillName.replace(/[.*+?^${{}}()|[\]\\]/g, '\\$&');
                                            const regex = new RegExp(`(${escapedSkill})`, 'gi');
                                            processedOutput = processedOutput.replace(regex, '<span class="skill-highlight">$1</span>');
                                        } catch (regexErr) { console.warn(regexErr); }
                                    }
                                }
                            });
                        }
                        return processedOutput;
                    });

                    item.innerHTML = `
                        <div class="mod-header">
                            <span class="mod-title">${title}</span>
                            ${dates ? `<span class="mod-dates">${dates}</span>` : ''}
                        </div>
                        ${highlightedAdditions.map(hText => `<p class="mod-text">${hText}</p>`).join('')}
                    `;
                    modsList.appendChild(item);
                });
            }
            if (data.download_url) {
                downloadBtn.href = data.download_url;
                currentDownloadUrl = data.download_url;
            }
        } catch (error) {
            loader.classList.add('hidden');
            alert(`Error: ${error.message}`);
        }
    });

    // Handle Enter keypress
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            // If in textarea, allow newline with Enter, 
            // but if focused elsewhere or no text, could trigger Process.
            // For now, let's make it simple: trigger Process if not in textarea.
            if (document.activeElement.tagName !== 'TEXTAREA') {
                e.preventDefault();
                tailorBtn.click();
            }
        }
    });
});
