(function() {
    'use strict';

    const stateEl = document.getElementById('contrib-state');
    const countyEl = document.getElementById('contrib-county');
    const btnRecord = document.getElementById('btn-record');
    const btnStop = document.getElementById('btn-stop');
    const btnUpload = document.getElementById('btn-upload');
    const btnRerecord = document.getElementById('btn-rerecord');
    const btnSubmit = document.getElementById('btn-submit');
    const fileInput = document.getElementById('file-input');
    const videoArea = document.getElementById('video-area');
    const placeholder = document.getElementById('video-placeholder');
    const previewWrap = document.getElementById('video-preview');
    const previewPlayer = document.getElementById('preview-player');
    const cameraPreview = document.getElementById('camera-preview');
    const cameraPlayer = document.getElementById('camera-player');
    const fileInfo = document.getElementById('file-info');
    const statusEl = document.getElementById('contrib-status');
    const countyDataEl = document.getElementById('county-data');
    const countyData = countyDataEl ? JSON.parse(countyDataEl.textContent) : {};

    let videoBlob = null;
    let videoFile = null;
    let mediaRecorder = null;
    let recordedChunks = [];
    let cameraStream = null;

    // ── State → County dropdown ──
    stateEl.addEventListener('change', function() {
        const st = this.value;
        countyEl.innerHTML = '';
        if (!st || !countyData[st]) {
            countyEl.innerHTML = '<option value="">No counties found</option>';
            countyEl.disabled = true;
            return;
        }
        countyEl.disabled = false;
        countyEl.innerHTML = '<option value="">Select county...</option>';
        countyData[st].forEach(function(c) {
            const opt = document.createElement('option');
            opt.value = c;
            opt.textContent = c;
            countyEl.appendChild(opt);
        });
        updateSubmitState();
    });

    countyEl.addEventListener('change', updateSubmitState);

    // ── Record ──
    btnRecord.addEventListener('click', async function() {
        try {
            cameraStream = await navigator.mediaDevices.getUserMedia({ video: true, audio: true });
        } catch (e) {
            showStatus('Camera access denied. Please allow camera and microphone access.', 'error');
            return;
        }
        cameraPlayer.srcObject = cameraStream;
        placeholder.style.display = 'none';
        previewWrap.style.display = 'none';
        cameraPreview.style.display = 'block';

        recordedChunks = [];
        const mimeType = MediaRecorder.isTypeSupported('video/webm;codecs=vp9,opus')
            ? 'video/webm;codecs=vp9,opus'
            : 'video/webm';
        mediaRecorder = new MediaRecorder(cameraStream, { mimeType: mimeType });
        mediaRecorder.ondataavailable = function(e) {
            if (e.data.size > 0) recordedChunks.push(e.data);
        };
        mediaRecorder.onstop = function() {
            stopCamera();
            videoBlob = new Blob(recordedChunks, { type: 'video/webm' });
            videoFile = null;
            showPreview(URL.createObjectURL(videoBlob), formatBytes(videoBlob.size));
        };
        mediaRecorder.start(1000);
    });

    btnStop.addEventListener('click', function() {
        if (mediaRecorder && mediaRecorder.state !== 'inactive') {
            mediaRecorder.stop();
        }
    });

    // ── Upload ──
    btnUpload.addEventListener('click', function() {
        fileInput.click();
    });

    fileInput.addEventListener('change', function() {
        const f = this.files[0];
        if (!f) return;
        if (f.size > 100 * 1024 * 1024) {
            showStatus('File must be under 100MB.', 'error');
            fileInput.value = '';
            return;
        }
        videoFile = f;
        videoBlob = null;
        showPreview(URL.createObjectURL(f), f.name + ' (' + formatBytes(f.size) + ')');
    });

    // ── Re-record ──
    btnRerecord.addEventListener('click', function() {
        resetVideo();
    });

    // ── Submit ──
    btnSubmit.addEventListener('click', async function() {
        const state = stateEl.value;
        const county = countyEl.value;
        if (!state || !county) {
            showStatus('Please select a state and county.', 'error');
            return;
        }
        if (!videoBlob && !videoFile) {
            showStatus('Please record or upload a video first.', 'error');
            return;
        }

        btnSubmit.disabled = true;
        btnSubmit.textContent = 'Uploading...';

        const fd = new FormData();
        fd.append('state', state);
        fd.append('county', county);
        fd.append('name', document.getElementById('contrib-name').value.trim());
        fd.append('email', document.getElementById('contrib-email').value.trim());

        if (videoBlob) {
            fd.append('video', videoBlob, 'recording.webm');
        } else {
            fd.append('video', videoFile);
        }

        try {
            const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]')?.value
                || document.cookie.split(';').map(c => c.trim()).find(c => c.startsWith('csrftoken='))?.split('=')[1]
                || '';
            const resp = await fetch('/api/contribute/submit/', {
                method: 'POST',
                headers: { 'X-CSRFToken': csrfToken },
                body: fd,
            });
            const data = await resp.json();
            if (data.success) {
                showStatus(data.message || 'Video submitted! Thank you.', 'success');
                resetAll();
            } else {
                showStatus(data.error || 'Submission failed.', 'error');
                btnSubmit.disabled = false;
                btnSubmit.textContent = 'Submit Video';
            }
        } catch (e) {
            showStatus('Upload failed. Please try again.', 'error');
            btnSubmit.disabled = false;
            btnSubmit.textContent = 'Submit Video';
        }
    });

    // ── Helpers ──
    function showPreview(url, info) {
        placeholder.style.display = 'none';
        cameraPreview.style.display = 'none';
        previewWrap.style.display = 'block';
        previewPlayer.src = url;
        fileInfo.textContent = info || '';
        videoArea.classList.add('has-video');
        updateSubmitState();
    }

    function resetVideo() {
        stopCamera();
        videoBlob = null;
        videoFile = null;
        fileInput.value = '';
        previewPlayer.src = '';
        previewWrap.style.display = 'none';
        cameraPreview.style.display = 'none';
        placeholder.style.display = '';
        videoArea.classList.remove('has-video');
        updateSubmitState();
    }

    function resetAll() {
        resetVideo();
        stateEl.value = '';
        countyEl.innerHTML = '<option value="">Select state first...</option>';
        countyEl.disabled = true;
        document.getElementById('contrib-name').value = '';
        document.getElementById('contrib-email').value = '';
        btnSubmit.disabled = true;
        btnSubmit.textContent = 'Submit Video';
    }

    function stopCamera() {
        if (cameraStream) {
            cameraStream.getTracks().forEach(function(t) { t.stop(); });
            cameraStream = null;
        }
        cameraPlayer.srcObject = null;
    }

    function updateSubmitState() {
        const hasVideo = !!(videoBlob || videoFile);
        const hasLocation = !!(stateEl.value && countyEl.value);
        btnSubmit.disabled = !(hasVideo && hasLocation);
    }

    function showStatus(msg, type) {
        statusEl.textContent = msg;
        statusEl.className = 'contrib-status ' + type;
        statusEl.style.display = 'block';
        if (type === 'success') {
            setTimeout(function() { statusEl.style.display = 'none'; }, 8000);
        }
    }

    function formatBytes(bytes) {
        if (bytes < 1024) return bytes + ' B';
        if (bytes < 1048576) return (bytes / 1024).toFixed(1) + ' KB';
        return (bytes / 1048576).toFixed(1) + ' MB';
    }
})();
