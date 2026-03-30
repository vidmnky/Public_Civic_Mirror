function initPlacesAutocomplete() {
    document.querySelectorAll('.places-autocomplete').forEach(function(input) {
        var ac = new google.maps.places.Autocomplete(input, {types: ['establishment', 'geocode']});
        ac.addListener('place_changed', function() {
            var place = ac.getPlace();
            if (!place.geometry) return;
            var addrInput = input.closest('.m-event-card, .m-form')?.querySelector('.places-address');
            if (addrInput && place.formatted_address) {
                addrInput.value = place.formatted_address;
            }
        });
    });
}

var currentMode = 'evidence';
var isStaff = document.body.dataset.staff === 'true';

function getCookie(name) {
    var v = document.cookie.match('(^|;) ?' + name + '=([^;]*)(;|$)');
    return v ? v[2] : null;
}

function escHtml(s) {
    if (!s) return '';
    return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}

function escAttr(s) { return (s||'').replace(/"/g, '&quot;').replace(/</g, '&lt;'); }

function showError(msg, showRetry) {
    var el = document.getElementById('m-error');
    if (showRetry && currentImageB64) {
        el.innerHTML = escHtml(msg) + ' <button class="js-try-again" style="margin-left:8px;padding:4px 14px;background:#2a3f5f;color:#7eb8ff;border:1px solid #7eb8ff;border-radius:4px;cursor:pointer;font-size:0.85rem;">Try Again</button>';
    } else {
        el.textContent = msg;
    }
    el.style.display = 'block';
}

function showSuccess(html) {
    document.querySelectorAll('.m-form').forEach(function(el) { el.style.display = 'none'; });
    var cam = document.getElementById('m-camera-area');
    if (cam) cam.style.display = 'none';
    var el = document.getElementById('m-success');
    el.innerHTML = html;
    el.style.display = 'block';
    document.getElementById('m-reset').style.display = 'block';
}

// ── Context persistence ──
function updateContext() {
    var s = document.getElementById('m-state').value;
    var c = document.getElementById('m-county').value;
    var params = new URLSearchParams(window.location.search);
    if (s) params.set('s', s); else params.delete('s');
    if (c) params.set('c', c); else params.delete('c');
    var newUrl = '/m/' + (params.toString() ? '?' + params.toString() : '');
    window.history.replaceState({}, '', newUrl);
    localStorage.setItem('m_state', s);
    localStorage.setItem('m_county', c);
    if (s) loadCounties(s, c);
}

function loadCounties(state, selectedCounty, callback) {
    var sel = document.getElementById('m-county');
    sel.innerHTML = '<option value="">County...</option>';
    if (!state) return;
    fetch('/search-officials/?state=' + state + '&q=_counties_')
        .catch(function() {});
    fetch('/state/' + state + '/')
        .then(function(r) { return r.text(); })
        .then(function(html) {
            var m = html.match(/id="county-select"[\s\S]*?<\/select>/);
            if (!m) return;
            var opts = m[0].match(/<option value="([^"]+)"/g) || [];
            opts.forEach(function(o) {
                var v = o.match(/value="([^"]+)"/);
                if (v && v[1]) {
                    var opt = document.createElement('option');
                    opt.value = v[1]; opt.textContent = v[1];
                    if (v[1] === selectedCounty) opt.selected = true;
                    sel.appendChild(opt);
                }
            });
            if (callback) callback();
        })
        .catch(function() {});
}

function autoDetectCounty(city) {
    if (!city) return;
    var state = document.getElementById('m-state').value;
    if (!state) return;
    // Wait for counties to load, then query server for city→county
    setTimeout(function() {
        fetch('/api/city-county/?state=' + encodeURIComponent(state) + '&city=' + encodeURIComponent(city))
        .then(function(r) { return r.json(); })
        .then(function(d) {
            if (d.county) {
                var sel = document.getElementById('m-county');
                for (var i = 0; i < sel.options.length; i++) {
                    if (sel.options[i].value.toLowerCase() === d.county.toLowerCase()) {
                        sel.value = sel.options[i].value;
                        updateContext();
                        break;
                    }
                }
            }
        })
        .catch(function() {});
    }, 1500);  // Give county list time to load
}

// Init context from URL/localStorage
(function() {
    var params = new URLSearchParams(window.location.search);
    var s = params.get('s') || localStorage.getItem('m_state') || '';
    var c = params.get('c') || localStorage.getItem('m_county') || '';
    if (s) {
        document.getElementById('m-state').value = s;
        loadCounties(s, c);
    }
})();

// ── Mode switching ──
var staffModes = ['person', 'links'];

function setMode(mode) {
    currentMode = mode;
    document.querySelectorAll('.m-mode').forEach(function(el) {
        el.classList.toggle('active', el.dataset.type === mode);
    });
    // Hide everything
    document.querySelectorAll('.m-form').forEach(function(el) { el.style.display = 'none'; });
    document.getElementById('m-success').style.display = 'none';
    document.getElementById('m-reset').style.display = 'none';
    document.getElementById('m-error').style.display = 'none';
    document.getElementById('m-staff-gate').style.display = 'none';
    var spinner = document.getElementById('m-spinner');
    if (spinner) spinner.style.display = 'none';
    var cam = document.getElementById('m-camera-area');
    if (cam) cam.style.display = 'none';

    // Clear photo state when switching modes
    if (typeof currentImageB64 !== 'undefined') currentImageB64 = null;
    if (typeof currentFile !== 'undefined') currentFile = null;
    var preview = document.getElementById('m-preview');
    if (preview) { preview.style.display = 'none'; preview.src = ''; }
    var fileInput = document.getElementById('m-file-input');
    if (fileInput) fileInput.value = '';

    // Show state/county context below mode buttons for Add Calendar
    var ctx = document.getElementById('m-context');
    ctx.style.display = (mode === 'links' || mode === 'event') ? 'flex' : 'none';

    // Staff gate for non-staff on staff modes
    if (staffModes.indexOf(mode) !== -1 && !isStaff) {
        document.getElementById('m-staff-gate').style.display = 'block';
        return;
    }

    if (mode === 'evidence') {
        document.getElementById('m-form-evidence').style.display = 'block';
        renderRecentEvidence();
    } else if (mode === 'socials') {
        document.getElementById('m-form-socials').style.display = 'block';
        renderRecentSocials();
    } else if (mode === 'links') {
        document.getElementById('m-form-links').style.display = 'block';
        // Event image parser lives under Add Calendar
        if (cam) cam.style.display = 'block';
        if (typeof currentImageB64 !== 'undefined' && currentImageB64) {
            extractFromImage();
        }
    } else if (mode === 'person') {
        document.getElementById('m-form-person').style.display = 'block';
        document.getElementById('f-edit-panel').style.display = 'none';
        document.getElementById('f-search').value = '';
    } else if (mode === 'challenger') {
        document.getElementById('m-form-challenger').style.display = 'block';
    }
}

// ── Reset ──
function resetUploader() {
    document.getElementById('m-success').style.display = 'none';
    document.getElementById('m-reset').style.display = 'none';
    document.getElementById('m-error').style.display = 'none';
    document.querySelectorAll('.m-form').forEach(function(el) { el.style.display = 'none'; });
    // Reset evidence form
    var evUrl = document.getElementById('ev-url');
    if (evUrl) evUrl.value = '';
    var evNote = document.getElementById('ev-note');
    if (evNote) evNote.value = '';
    var evFileInput = document.getElementById('ev-file-input');
    if (evFileInput) evFileInput.value = '';
    var evPreview = document.getElementById('ev-file-preview');
    if (evPreview) { evPreview.style.display = 'none'; evPreview.src = ''; }
    var evFileName = document.getElementById('ev-file-name');
    if (evFileName) { evFileName.style.display = 'none'; evFileName.textContent = ''; }
    document.getElementById('ev-file-zone').style.display = 'flex';
    untagOfficial();
    document.querySelectorAll('.ev-verdict-btn').forEach(function(b) { b.classList.remove('sel'); });
    evidenceVerdict = 'unrated';
    evidenceFile = null;
    var photoCheck = document.getElementById('ev-photo-check');
    if (photoCheck) photoCheck.style.display = 'none';
    var suggestCb = document.getElementById('ev-suggest-photo');
    if (suggestCb) suggestCb.checked = false;
    // Reset socials form
    var socFileInput = document.getElementById('soc-file-input');
    if (socFileInput) socFileInput.value = '';
    var socPreview = document.getElementById('soc-file-preview');
    if (socPreview) { socPreview.style.display = 'none'; socPreview.src = ''; }
    var socFileZone = document.getElementById('soc-file-zone');
    if (socFileZone) socFileZone.style.display = 'flex';
    var socCaption = document.getElementById('soc-caption');
    if (socCaption) socCaption.value = '';
    untagSocialOfficial();
    socialsFile = null;
    // Re-show current mode
    setMode(currentMode);
}

// ══════════════════════════════════════
// ── Evidence mode JS (all users) ──
// ══════════════════════════════════════
var evidenceVerdict = 'unrated';
var evidenceFile = null;
var evidenceOfficialPk = '';
var evidenceSearchTimer = null;

function setEvidenceVerdict(v) {
    evidenceVerdict = v;
    document.querySelectorAll('.ev-verdict-btn').forEach(function(b) {
        b.classList.toggle('sel', b.dataset.v === v);
    });
}

function handleEvidenceFile(input) {
    if (!input.files || !input.files[0]) return;
    evidenceFile = input.files[0];
    var fname = document.getElementById('ev-file-name');
    fname.textContent = evidenceFile.name;
    fname.style.display = 'block';

    // Show image preview if it's an image
    var preview = document.getElementById('ev-file-preview');
    if (evidenceFile.type.startsWith('image/')) {
        var reader = new FileReader();
        reader.onload = function(e) {
            preview.src = e.target.result;
            preview.style.display = 'block';
        };
        reader.readAsDataURL(evidenceFile);
    } else {
        preview.style.display = 'none';
    }

    // Show "suggest as photo" if file is image AND official is tagged
    updatePhotoCheckVisibility();
}

function updatePhotoCheckVisibility() {
    var show = evidenceFile && evidenceFile.type.startsWith('image/') && evidenceOfficialPk;
    document.getElementById('ev-photo-check').style.display = show ? 'block' : 'none';
}

// ── Official search with debounce ──
document.getElementById('ev-official-search').addEventListener('input', function() {
    var q = this.value.trim();
    var results = document.getElementById('ev-search-results');
    if (q.length < 2) { results.style.display = 'none'; return; }
    clearTimeout(evidenceSearchTimer);
    evidenceSearchTimer = setTimeout(function() {
        var url = '/search-officials/?q=' + encodeURIComponent(q);
        fetch(url)
            .then(function(r) { return r.json(); })
            .then(function(data) {
                var items = data.results || data;
                if (!items.length) { results.style.display = 'none'; return; }
                var html = '';
                items.slice(0, 15).forEach(function(o) {
                    var label = escHtml(o.name || (o.first_name + ' ' + o.last_name));
                    html += '<div class="ev-search-item" data-pk="' + o.pk + '" data-name="' + escAttr(label) + '">'
                        + label + ' <span style="color:#666;">— ' + escHtml(o.office || '') + '</span>'
                        + (o.district ? ' <span style="color:#555;">(' + escHtml(o.district) + ', ' + escHtml(o.state) + ')</span>' : '')
                        + '</div>';
                });
                results.innerHTML = html;
                results.style.display = 'block';
                // Bind clicks
                results.querySelectorAll('.ev-search-item').forEach(function(el) {
                    el.addEventListener('click', function() {
                        tagOfficial(el.dataset.pk, el.dataset.name);
                    });
                });
            })
            .catch(function() { results.style.display = 'none'; });
    }, 300);
});

// Close search results on outside click
document.addEventListener('click', function(e) {
    var wrap = document.querySelector('.ev-search-wrap');
    if (wrap && !wrap.contains(e.target)) {
        document.getElementById('ev-search-results').style.display = 'none';
    }
});

function tagOfficial(pk, name) {
    evidenceOfficialPk = pk;
    document.getElementById('ev-official-pk').value = pk;
    document.getElementById('ev-tagged-name').textContent = name;
    document.getElementById('ev-tagged-official').style.display = 'block';
    document.getElementById('ev-official-search').value = '';
    document.getElementById('ev-search-results').style.display = 'none';
    updatePhotoCheckVisibility();
}

function untagOfficial() {
    evidenceOfficialPk = '';
    document.getElementById('ev-official-pk').value = '';
    document.getElementById('ev-tagged-official').style.display = 'none';
    updatePhotoCheckVisibility();
}

function submitEvidence() {
    var url = document.getElementById('ev-url').value.trim();
    var note = document.getElementById('ev-note').value.trim();
    if (!url && !evidenceFile && !note) {
        showError('Provide a URL, file, or note');
        return;
    }

    var btn = document.querySelector('#m-form-evidence .m-save-btn');
    btn.disabled = true;
    btn.textContent = 'Submitting...';
    document.getElementById('m-error').style.display = 'none';

    var fd = new FormData();
    if (url) fd.append('external_url', url);
    if (note) fd.append('content_text', note);
    if (evidenceFile) fd.append('file', evidenceFile);
    fd.append('verdict', evidenceVerdict);
    if (evidenceOfficialPk) fd.append('official_pk', evidenceOfficialPk);
    fd.append('source_type', 'article');
    var suggestCb = document.getElementById('ev-suggest-photo');
    if (suggestCb && suggestCb.checked) fd.append('suggest_as_photo', 'true');

    fetch('/m/evidence/', {
        method: 'POST',
        headers: {'X-CSRFToken': getCookie('csrftoken')},
        body: fd
    })
    .then(function(r) { return r.json(); })
    .then(function(resp) {
        btn.disabled = false;
        btn.textContent = 'Submit Evidence';
        if (resp.error) { showError(resp.error); return; }
        // Save to localStorage
        saveRecentEvidence(resp);
        showSuccess(
            '<h2>Evidence Submitted</h2>'
            + '<p style="color:#ccc;margin-bottom:8px;">' + escHtml(resp.title) + '</p>'
            + '<p style="font-size:0.85rem;"><span class="ev-r-' + resp.status + '">' + resp.status.toUpperCase() + '</span></p>'
            + (resp.official_name ? '<p style="font-size:0.82rem;color:#888;">Tagged: ' + escHtml(resp.official_name) + '</p>' : '')
        );
    })
    .catch(function() {
        btn.disabled = false;
        btn.textContent = 'Submit Evidence';
        showError('Network error. Try again.');
    });
}

function saveRecentEvidence(resp) {
    try {
        var recent = JSON.parse(localStorage.getItem('m_evidence_recent') || '[]');
        recent.unshift({
            pk: resp.pk, title: (resp.title || '').substring(0, 80),
            status: resp.status, official: resp.official_name || '',
            time: new Date().toLocaleString()
        });
        if (recent.length > 10) recent = recent.slice(0, 10);
        localStorage.setItem('m_evidence_recent', JSON.stringify(recent));
    } catch(e) {}
}

function renderRecentEvidence() {
    var container = document.getElementById('ev-recent');
    if (!container) return;
    try {
        var recent = JSON.parse(localStorage.getItem('m_evidence_recent') || '[]');
        if (!recent.length) { container.innerHTML = ''; return; }
        var html = '<h4>Recent submissions</h4>';
        recent.forEach(function(r) {
            html += '<div class="ev-recent-item">'
                + '<span class="ev-r-status ev-r-' + escHtml(r.status) + '">' + escHtml(r.status).toUpperCase() + '</span> '
                + escHtml(r.title)
                + (r.official ? ' <span style="color:#7eb8ff;">(' + escHtml(r.official) + ')</span>' : '')
                + '<div style="font-size:0.72rem;color:#666;">' + escHtml(r.time) + '</div>'
                + '</div>';
        });
        container.innerHTML = html;
    } catch(e) { container.innerHTML = ''; }
}

// ══════════════════════════════════════
// ── Socials mode JS (all users) ──
// ══════════════════════════════════════
var socialsFile = null;
var socialsOfficialPk = '';
var socialsSearchTimer = null;

function handleSocialsFile(input) {
    if (!input.files || !input.files[0]) return;
    socialsFile = input.files[0];
    var preview = document.getElementById('soc-file-preview');
    var reader = new FileReader();
    reader.onload = function(e) {
        preview.src = e.target.result;
        preview.style.display = 'block';
    };
    reader.readAsDataURL(socialsFile);
    document.getElementById('soc-file-zone').style.display = 'none';
}

document.getElementById('soc-official-search').addEventListener('input', function() {
    var q = this.value.trim();
    var results = document.getElementById('soc-search-results');
    if (q.length < 2) { results.style.display = 'none'; return; }
    clearTimeout(socialsSearchTimer);
    socialsSearchTimer = setTimeout(function() {
        var url = '/search-officials/?q=' + encodeURIComponent(q);
        fetch(url)
            .then(function(r) { return r.json(); })
            .then(function(data) {
                var items = data.results || data;
                if (!items.length) { results.innerHTML = '<div style="padding:8px;color:#666;">No results</div>'; results.style.display = 'block'; return; }
                var html = '';
                items.slice(0, 15).forEach(function(o) {
                    html += '<div class="ev-search-item js-tag-social" data-pk="' + o.pk + '" data-name="' + escHtml(o.name).replace(/"/g, '&quot;') + '">'
                        + escHtml(o.name) + ' <span style="color:#666;">— ' + escHtml(o.office || '') + '</span>'
                        + (o.district ? ' <span style="color:#555;">(' + escHtml(o.district) + ', ' + escHtml(o.state) + ')</span>' : '')
                        + '</div>';
                });
                results.innerHTML = html;
                results.style.display = 'block';
            });
    }, 250);
});

document.addEventListener('click', function(e) {
    var wrap = document.getElementById('soc-search-results');
    if (wrap && !wrap.parentElement.contains(e.target)) {
        wrap.style.display = 'none';
    }
});

function tagSocialOfficial(pk, name) {
    socialsOfficialPk = pk;
    document.getElementById('soc-official-pk').value = pk;
    document.getElementById('soc-tagged-name').textContent = name;
    document.getElementById('soc-tagged-official').style.display = 'block';
    document.getElementById('soc-official-search').value = '';
    document.getElementById('soc-search-results').style.display = 'none';
}

function untagSocialOfficial() {
    socialsOfficialPk = '';
    document.getElementById('soc-official-pk').value = '';
    document.getElementById('soc-tagged-official').style.display = 'none';
}

function submitSocial() {
    if (!socialsFile) { showError('Upload a screenshot'); return; }
    if (!socialsOfficialPk) { showError('Tag an official'); return; }

    var btn = document.querySelector('#m-form-socials .m-save-btn');
    btn.disabled = true;
    btn.textContent = 'Submitting...';
    document.getElementById('m-error').style.display = 'none';

    var fd = new FormData();
    fd.append('file', socialsFile);
    fd.append('official_pk', socialsOfficialPk);
    fd.append('verdict', 'neutral');
    fd.append('source_type', 'social');
    var caption = document.getElementById('soc-caption').value.trim();
    if (caption) fd.append('content_text', caption);

    fetch('/m/evidence/', {
        method: 'POST',
        headers: {'X-CSRFToken': getCookie('csrftoken')},
        body: fd
    })
    .then(function(r) { return r.json(); })
    .then(function(resp) {
        btn.disabled = false;
        btn.textContent = 'Drop Screenshot';
        if (resp.error) { showError(resp.error); return; }
        saveRecentSocial(resp);
        showSuccess(
            '<h2>Screenshot Dropped</h2>'
            + '<p style="color:#ccc;margin-bottom:8px;">' + escHtml(resp.title) + '</p>'
            + '<p style="font-size:0.85rem;"><span class="ev-r-' + resp.status + '">' + resp.status.toUpperCase() + '</span></p>'
            + (resp.official_name ? '<p style="font-size:0.82rem;color:#888;">Tagged: ' + escHtml(resp.official_name) + '</p>' : '')
        );
    })
    .catch(function() {
        btn.disabled = false;
        btn.textContent = 'Drop Screenshot';
        showError('Network error. Try again.');
    });
}

function saveRecentSocial(resp) {
    try {
        var recent = JSON.parse(localStorage.getItem('m_socials_recent') || '[]');
        recent.unshift({
            pk: resp.pk, title: (resp.title || '').substring(0, 80),
            status: resp.status, official: resp.official_name || '',
            time: new Date().toLocaleString()
        });
        if (recent.length > 10) recent = recent.slice(0, 10);
        localStorage.setItem('m_socials_recent', JSON.stringify(recent));
    } catch(e) {}
}

function renderRecentSocials() {
    var container = document.getElementById('soc-recent');
    if (!container) return;
    try {
        var recent = JSON.parse(localStorage.getItem('m_socials_recent') || '[]');
        if (!recent.length) { container.innerHTML = ''; return; }
        var html = '<h4>Recent screenshots</h4>';
        recent.forEach(function(r) {
            html += '<div class="ev-recent-item">'
                + '<span class="ev-r-status ev-r-' + escHtml(r.status) + '">' + escHtml(r.status).toUpperCase() + '</span> '
                + escHtml(r.title)
                + (r.official ? ' <span style="color:#7eb8ff;">(' + escHtml(r.official) + ')</span>' : '')
                + '<div style="font-size:0.72rem;color:#666;">' + escHtml(r.time) + '</div>'
                + '</div>';
        });
        container.innerHTML = html;
    } catch(e) { container.innerHTML = ''; }
}

// Init: show evidence mode by default + bind event listeners
(function() {
    setMode('evidence');
    // Mode selector buttons
    document.querySelectorAll('.m-mode[data-type]').forEach(function(el) {
        el.addEventListener('click', function() { setMode(this.dataset.type); });
    });
    // State/county selects
    var mState = document.getElementById('m-state');
    if (mState) mState.addEventListener('change', function() { updateContext(); });
    var mCounty = document.getElementById('m-county');
    if (mCounty) mCounty.addEventListener('change', function() { updateContext(); });
    // Evidence file input
    var evFile = document.getElementById('ev-file-input');
    if (evFile) evFile.addEventListener('change', function() { handleEvidenceFile(this); });
    // Untag official
    var evUntag = document.getElementById('ev-untag-btn');
    if (evUntag) evUntag.addEventListener('click', function() { untagOfficial(); });
    // Verdict buttons
    document.querySelectorAll('.ev-verdict-btn[data-v]').forEach(function(btn) {
        btn.addEventListener('click', function() { setEvidenceVerdict(this.dataset.v); });
    });
    // Submit evidence
    var submitEvBtn = document.getElementById('submit-evidence-btn');
    if (submitEvBtn) submitEvBtn.addEventListener('click', function() { submitEvidence(); });
    // Socials file input
    var socFile = document.getElementById('soc-file-input');
    if (socFile) socFile.addEventListener('change', function() { handleSocialsFile(this); });
    // Untag social official
    var socUntag = document.getElementById('soc-untag-btn');
    if (socUntag) socUntag.addEventListener('click', function() { untagSocialOfficial(); });
    // Submit social
    var submitSocBtn = document.getElementById('submit-social-btn');
    if (submitSocBtn) submitSocBtn.addEventListener('click', function() { submitSocial(); });
    // Reset uploader
    var resetBtn = document.getElementById('reset-uploader-btn');
    if (resetBtn) resetBtn.addEventListener('click', function() { resetUploader(); });
})();

// ── Delegated event listeners (for innerHTML-generated elements) ──
(function() {
    document.addEventListener('click', function(e) {
        // Try Again button (generated in showError)
        if (e.target.closest('.js-try-again')) {
            extractFromImage();
            return;
        }
        // Tag social official (generated in socials search results)
        var tagEl = e.target.closest('.js-tag-social');
        if (tagEl) {
            tagSocialOfficial(parseInt(tagEl.dataset.pk), tagEl.dataset.name);
            return;
        }
    });
})();
