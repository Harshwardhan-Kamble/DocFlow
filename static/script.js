document.addEventListener('DOMContentLoaded', () => {
    const fileInput = document.getElementById('file-input');
    const fileNameDisplay = document.getElementById('file-name');
    const uploadStatus = document.getElementById('upload-status');
    const resetBtn = document.getElementById('reset-btn');
    const queryInput = document.getElementById('query-input');
    const queryBtn = document.getElementById('query-btn');
    const resultsSection = document.getElementById('results-section');
    const loading = document.getElementById('loading');
    const answerText = document.getElementById('answer-text');
    const sourcesContainer = document.getElementById('sources-container');
    const sourcesList = document.getElementById('sources-list');

    // Handle File Selection and Upload
    fileInput.addEventListener('change', async (e) => {
        const file = e.target.files[0];
        if (!file) return;

        fileNameDisplay.textContent = `Selected: ${file.name}`;
        uploadStatus.className = '';
        uploadStatus.textContent = 'Uploading and processing...';

        const formData = new FormData();
        formData.append('file', file);

        try {
            const response = await fetch('/ingest-pdf', {
                method: 'POST',
                body: formData
            });

            const result = await response.json();

            if (response.ok) {
                uploadStatus.className = 'success';
                uploadStatus.textContent = `Document processed successfully. It's now ready for questions.`;
            } else {
                throw new Error(result.detail || 'Upload failed');
            }
        } catch (err) {
            uploadStatus.className = 'error';
            uploadStatus.textContent = `Error: ${err.message}`;
        }
    });

    // Handle Reset Database
    resetBtn.addEventListener('click', async () => {
        if (!confirm('Are you sure you want to clear the entire database? This will remove all processed documents.')) return;

        resetBtn.disabled = true;
        uploadStatus.textContent = 'Clearing database...';

        try {
            const response = await fetch('/clear-database', { method: 'POST' });
            if (response.ok) {
                uploadStatus.className = 'success';
                uploadStatus.textContent = 'Database cleared successfully. You can now upload a fresh document.';
                fileNameDisplay.textContent = '';
                resultsSection.hidden = true;
            } else {
                throw new Error('Failed to clear database');
            }
        } catch (err) {
            uploadStatus.className = 'error';
            uploadStatus.textContent = `Error: ${err.message}`;
        } finally {
            resetBtn.disabled = false;
        }
    });

    // Handle Query Submission
    const submitQuery = async () => {
        const query = queryInput.value.trim();
        if (!query) return;

        // Reset UI
        resultsSection.hidden = false;
        loading.hidden = false;
        answerText.textContent = '';
        sourcesContainer.hidden = true;
        queryBtn.disabled = true;

        try {
            const response = await fetch('/query', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ query: query, top_k: 5 })
            });

            const result = await response.json();

            if (response.ok) {
                answerText.textContent = result.answer;
                if (result.sources && result.sources.length > 0) {
                    sourcesContainer.hidden = false;
                    sourcesList.textContent = result.sources.join(', ');
                }
            } else {
                throw new Error(result.detail || 'Query failed');
            }
        } catch (err) {
            answerText.innerHTML = `<span class="error">Error: ${err.message}</span>`;
        } finally {
            loading.hidden = true;
            queryBtn.disabled = false;
        }
    };

    queryBtn.addEventListener('click', submitQuery);
    queryInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') submitQuery();
    });
});
