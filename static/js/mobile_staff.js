var currentImageB64 = '';
var currentMimeType = 'image/jpeg';
var currentFile = null;
var savedOfficialPk = null;

// ── Image handling ──
function handleImage(input) {
    if (!input.files || !input.files[0]) return;
    currentFile = input.files[0];
    currentMimeType = currentFile.type || 'image/jpeg';

    var reader = new FileReader();
    reader.onload = function(e) {
        var img = new Image();
        img.onload = function() {
            var canvas = document.createElement('canvas');
            var maxDim = 1600;
            var w = img.width, h = img.height;
            if (w > maxDim || h > maxDim) {
                if (w > h) { h = Math.round(h * maxDim / w); w = maxDim; }
                else { w = Math.round(w * maxDim / h); h = maxDim; }
            }
            canvas.width = w; canvas.height = h;
            canvas.getContext('2d').drawImage(img, 0, 0, w, h);
            var dataUrl = canvas.toDataURL('image/jpeg', 0.85);
            currentImageB64 = dataUrl.split(',')[1];
            currentMimeType = 'image/jpeg';

            var preview = document.getElementById('m-preview');
            preview.src = dataUrl;
            preview.style.display = 'block';

            extractFromImage();
        };
        img.src = e.target.result;
    };
    reader.readAsDataURL(currentFile);
}

function extractFromImage() {
    document.getElementById('m-spinner').style.display = 'block';
    document.getElementById('m-error').style.display = 'none';
    document.querySelectorAll('.m-form').forEach(function(el) { el.style.display = 'none'; });
    // Show manual entry button so user isn't stuck waiting
    var skipBtn = document.getElementById('m-skip-extract');
    if (skipBtn) skipBtn.style.display = 'block';

    fetch('/m/extract/', {
        method: 'POST',
        headers: {'Content-Type': 'application/json', 'X-CSRFToken': getCookie('csrftoken')},
        body: JSON.stringify({image: currentImageB64, mime_type: currentMimeType, type: currentMode === 'links' ? 'event' : currentMode})
    })
    .then(function(r) {
        if (!r.ok) {
            return r.text().then(function(t) {
                throw new Error('Server ' + r.status + ': ' + t.substring(0, 200));
            });
        }
        return r.json();
    })
    .then(function(resp) {
        document.getElementById('m-spinner').style.display = 'none';
        if (skipBtn) skipBtn.style.display = 'none';
        if (resp.error) {
            showError(resp.error, true);
            showForm(currentMode);
            return;
        }
        // Photos in links/calendar mode come back as event data
        var effectiveMode = currentMode;
        if (currentMode === 'links' && Array.isArray(resp.data)) {
            effectiveMode = 'event';
        }
        fillForm(effectiveMode, resp.data);
        showForm(effectiveMode);
    })
    .catch(function(err) {
        document.getElementById('m-spinner').style.display = 'none';
        if (skipBtn) skipBtn.style.display = 'none';
        showError(err.message || 'Network error', true);
        showForm(currentMode);
    });
}

function showForm(mode) {
    document.getElementById('m-form-' + mode).style.display = 'block';
    if (mode === 'person') {
        var fc = document.getElementById('f-county');
        if (!fc.value) fc.value = document.getElementById('m-county').value || '';
    }
}

function fillForm(mode, data) {
    if (mode === 'person') {
        setVal('f-first_name', data.first_name);
        setVal('f-last_name', data.last_name);
        setVal('f-party', data.party);
        setVal('f-office', data.office);
        setVal('f-county', data.county || document.getElementById('m-county').value);
        setVal('f-district', data.district);
        setVal('f-email', data.email);
        setVal('f-phone', data.phone);
        setVal('f-website', data.website);
    } else if (mode === 'event') {
        // Support both old array format and new {organizer, shared_description, events} format
        var organizer = '';
        var sharedDesc = '';
        var events;
        if (Array.isArray(data)) {
            events = data;
        } else if (data && Array.isArray(data.events)) {
            events = data.events;
            organizer = data.organizer || '';
            sharedDesc = data.shared_description || '';
        } else {
            events = [data];
        }
        document.getElementById('m-events-list').innerHTML = '';

        // Show pre-check preview before editable cards
        _showEventPrecheck(events, organizer, sharedDesc);

        // Merge shared description into each event
        events.forEach(function(ev) {
            if (organizer && !ev.meeting_body) ev.meeting_body = organizer;
            if (sharedDesc && !ev.description) ev.description = sharedDesc;
            else if (sharedDesc && ev.description) ev.description = sharedDesc + '\n\n' + ev.description;
        });

        // Auto-set state from first event if detected
        if (events.length && events[0].state) {
            var stSel = document.getElementById('m-state');
            for (var si = 0; si < stSel.options.length; si++) {
                if (stSel.options[si].value === events[0].state.toUpperCase()) {
                    stSel.value = events[0].state.toUpperCase();
                    updateContext();
                    break;
                }
            }
        }
        events.forEach(function(ev) { addEventCard(ev); });
        // Auto-detect county from city after county list loads
        if (events.length && events[0].city) {
            autoDetectCounty(events[0].city);
        }
    } else if (mode === 'links') {
        var list = document.getElementById('m-links-list');
        list.innerHTML = '';
        var links = data.links || [];
        if (!links.length) links = [{url: '', title: '', description: ''}];
        links.forEach(function(link) { addLinkRow(link.url, link.title, link.description); });
    }
}

function setVal(id, val) {
    var el = document.getElementById(id);
    if (el && val) el.value = val;
}

// ── Link rows ──
function addLinkRow(url, title, desc) {
    var list = document.getElementById('m-links-list');
    var div = document.createElement('div');
    div.className = 'm-link-item';
    div.innerHTML =
        '<span class="m-link-remove">remove</span>' +
        '<input type="text" placeholder="URL" class="link-url" value="' + escAttr(url||'') + '">' +
        '<input type="text" placeholder="Title" class="link-title" value="' + escAttr(title||'') + '">' +
        '<input type="text" placeholder="Description" class="link-desc" value="' + escAttr(desc||'') + '">';
    list.appendChild(div);
}

// ── Date normalizer ──
function normalizeDate(raw) {
    if (!raw) return '';
    raw = raw.trim();
    if (/^\d{4}-\d{2}-\d{2}$/.test(raw)) return raw;
    // Reject bare year strings like "2026" — they become Jan 1
    if (/^\d{4}$/.test(raw)) return '';
    var d = new Date(raw);
    if (!isNaN(d) && d.getFullYear() > 2000) {
        return d.toISOString().split('T')[0];
    }
    var months = {jan:0,feb:1,mar:2,apr:3,may:4,jun:5,jul:6,aug:7,sep:8,oct:9,nov:10,dec:11,
        january:0,february:1,march:2,april:3,june:5,july:6,august:7,september:8,october:9,november:10,december:11};
    var m = raw.toLowerCase().match(/([a-z]+)\s+(\d{1,2})/);
    if (!m) {
        m = raw.toLowerCase().match(/(\d{1,2})\s+([a-z]+)/);
        if (m) { var tmp = m[1]; m[1] = m[2]; m[2] = tmp; }
    }
    if (m && months[m[1]] !== undefined) {
        var month = months[m[1]];
        var day = parseInt(m[2]);
        var ym = raw.match(/\d{4}/);
        var year;
        if (ym) {
            year = parseInt(ym[0]);
        } else {
            var now = new Date();
            year = now.getFullYear();
            var candidate = new Date(year, month, day);
            if (candidate < now) year++;
        }
        var mm = String(month + 1).padStart(2, '0');
        var dd = String(day).padStart(2, '0');
        return year + '-' + mm + '-' + dd;
    }
    return raw;
}

// ── Event pre-check preview ──
function _showEventPrecheck(events, organizer, sharedDesc) {
    var container = document.getElementById('m-event-precheck');
    if (!container) return;
    if (!events || !events.length) { container.style.display = 'none'; return; }

    var html = '<div style="background:#0f1a0f;border:1px solid #4caf7d;border-radius:6px;padding:12px;margin-bottom:12px;">';
    html += '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">';
    html += '<h4 style="margin:0;color:#4caf7d;font-size:0.88rem;">Parsed ' + events.length + ' Event(s) — Review Before Saving</h4>';
    html += '<button type="button" id="precheck-dismiss" style="background:none;border:none;color:#888;cursor:pointer;font-size:1.1em;">&times;</button>';
    html += '</div>';

    if (organizer) {
        html += '<div style="font-size:0.78rem;color:#888;margin-bottom:4px;">ORGANIZER</div>';
        html += '<div style="font-size:0.85rem;color:#e0e0e0;margin-bottom:8px;font-weight:600;">' + escHtml(organizer) + '</div>';
    }

    // Events table
    html += '<div style="overflow-x:auto;">';
    html += '<table style="width:100%;border-collapse:collapse;font-size:0.78rem;">';
    html += '<tr style="color:#888;border-bottom:1px solid #2a3a2a;">' +
        '<th style="text-align:left;padding:4px 6px;">Date</th>' +
        '<th style="text-align:left;padding:4px 6px;">Time</th>' +
        '<th style="text-align:left;padding:4px 6px;">Location</th>' +
        '<th style="text-align:left;padding:4px 6px;">City</th>' +
        '<th style="text-align:left;padding:4px 6px;">County</th>' +
        '<th style="text-align:left;padding:4px 6px;">Notes</th></tr>';

    events.forEach(function(ev, i) {
        var time = ev.time || '';
        if (ev.end_time) time += ' – ' + ev.end_time;
        html += '<tr style="border-bottom:1px solid #1a2a1a;color:#ccc;">' +
            '<td style="padding:4px 6px;white-space:nowrap;">' + escHtml(ev.date || '') + '</td>' +
            '<td style="padding:4px 6px;white-space:nowrap;">' + escHtml(time) + '</td>' +
            '<td style="padding:4px 6px;">' + escHtml(ev.location_name || '') + '</td>' +
            '<td style="padding:4px 6px;">' + escHtml(ev.city || '') + '</td>' +
            '<td style="padding:4px 6px;" id="precheck-county-' + i + '"><span style="color:#f39c12;">detecting...</span></td>' +
            '<td style="padding:4px 6px;color:#888;">' + escHtml(ev.notes || '') + '</td></tr>';
    });
    html += '</table></div>';

    if (sharedDesc) {
        html += '<div style="font-size:0.78rem;color:#888;margin-top:10px;">SHARED DETAILS</div>';
        html += '<div style="font-size:0.78rem;color:#bbb;white-space:pre-wrap;line-height:1.5;max-height:150px;overflow-y:auto;background:#0a120a;padding:8px;border-radius:4px;margin-top:4px;">' + escHtml(sharedDesc) + '</div>';
    }

    html += '</div>';
    container.innerHTML = html;
    container.style.display = 'block';

    // Dismiss button
    document.getElementById('precheck-dismiss').addEventListener('click', function() {
        container.style.display = 'none';
    });

    // Show county for each event — prefer Gemini-provided county, fall back to API
    events.forEach(function(ev, i) {
        var cell = document.getElementById('precheck-county-' + i);
        if (!cell) return;
        // If Gemini already determined the county, show it directly
        if (ev.county) {
            cell.innerHTML = '<span style="color:#4caf7d;">' + escHtml(ev.county) + '</span> <span style="color:#666;font-size:0.7rem;">(AI)</span>';
            return;
        }
        // Fall back to city-county API
        var evState = (ev.state || document.getElementById('m-state').value || '').toUpperCase();
        var evCity = ev.city || '';
        if (evCity && evState) {
            fetch('/api/city-county/?state=' + encodeURIComponent(evState) + '&city=' + encodeURIComponent(evCity))
            .then(function(r) { return r.json(); })
            .then(function(d) {
                if (d.county) {
                    cell.innerHTML = '<span style="color:#4caf7d;">' + escHtml(d.county) + '</span>';
                } else {
                    cell.innerHTML = '<span style="color:#e74c3c;">enter manually</span>';
                }
            })
            .catch(function() {
                cell.innerHTML = '<span style="color:#e74c3c;">enter manually</span>';
            });
        } else {
            cell.innerHTML = '<span style="color:#e74c3c;">no city</span>';
        }
    });
}

// ── Event cards ──
var eventCardCount = 0;
function addEventCard(ev) {
    ev = ev || {};
    var idx = eventCardCount++;
    var list = document.getElementById('m-events-list');
    var div = document.createElement('div');
    div.className = 'm-event-card';
    div.dataset.idx = idx;
    var evState = (ev.state || document.getElementById('m-state').value || '').toUpperCase();
    var evCity = ev.city || '';
    div.innerHTML =
        '<span class="m-event-remove">remove</span>' +
        '<h4>Event ' + (list.children.length + 1) + '</h4>' +
        '<label>Title *</label>' +
        '<input type="text" class="ev-title" value="' + escAttr(ev.title) + '">' +
        '<div class="m-event-row">' +
        '<div><label>Date *</label><input type="date" class="ev-date" value="' + escAttr(normalizeDate(ev.date) || new Date().toISOString().split('T')[0]) + '"></div>' +
        '<div><label>Category</label><select class="ev-category">' +
        '<option value="meeting"' + (ev.category==='meeting'?' selected':'') + '>Meeting</option>' +
        '<option value="election"' + (ev.category==='election'?' selected':'') + '>Election</option>' +
        '<option value="community"' + (ev.category==='community'?' selected':'') + '>Community</option>' +
        '</select></div></div>' +
        '<div class="m-event-row">' +
        '<div><label>Start Time</label><input type="time" class="ev-time" value="' + escAttr(ev.time) + '"></div>' +
        '<div><label>End Time</label><input type="time" class="ev-end_time" value="' + escAttr(ev.end_time) + '"></div></div>' +
        '<div class="m-event-row">' +
        '<div><label>State *</label><input type="text" class="ev-state" value="' + escAttr(evState) + '" maxlength="2" style="text-transform:uppercase;width:50px;"></div>' +
        '<div><label>County *</label><input type="text" class="ev-county" value="' + escAttr(ev.county || '') + '" placeholder="' + (ev.county ? '' : 'Auto-detecting...') + '" data-city="' + escAttr(evCity) + '"></div></div>' +
        '<label>Location</label>' +
        '<input type="text" class="ev-location_name places-autocomplete" value="' + escAttr(ev.location_name) + '" placeholder="Name or place">' +
        '<input type="text" class="ev-location_address places-address" value="' + escAttr(ev.location_address) + '" placeholder="Address" style="margin-top:4px;">' +
        '<label>Organizer</label>' +
        '<input type="text" class="ev-meeting_body" value="' + escAttr(ev.meeting_body) + '" placeholder="e.g. City Council, Owen Valley FFA">' +
        '<label>Notes</label>' +
        '<input type="text" class="ev-notes" value="' + escAttr(ev.notes) + '" placeholder="e.g. Walk Up Clinic, Drive Thru">' +
        '<label>Description</label>' +
        '<textarea class="ev-description">' + escAttr(ev.description) + '</textarea>';
    list.appendChild(div);
    // Auto-detect county: prefer Gemini-provided county, fall back to API
    var countyInput = div.querySelector('.ev-county');
    if (ev.county && countyInput) {
        // Gemini already determined county — flash green to confirm
        countyInput.style.background = '#1a3a1a';
        countyInput.style.borderColor = '#4caf7d';
        setTimeout(function() { countyInput.style.background = ''; countyInput.style.borderColor = ''; }, 2000);
    } else if (evCity && evState) {
        fetch('/api/city-county/?state=' + encodeURIComponent(evState) + '&city=' + encodeURIComponent(evCity))
        .then(function(r) { return r.json(); })
        .then(function(d) {
            if (d.county && countyInput && !countyInput.value) {
                countyInput.value = d.county;
                countyInput.placeholder = '';
                countyInput.style.background = '#1a3a1a';
                countyInput.style.borderColor = '#4caf7d';
                setTimeout(function() { countyInput.style.background = ''; countyInput.style.borderColor = ''; }, 2000);
            } else if (countyInput && !countyInput.value) {
                countyInput.placeholder = 'Enter county';
            }
        })
        .catch(function() { if (countyInput && !countyInput.value) countyInput.placeholder = 'Enter county'; });
    } else if (countyInput && !countyInput.value) {
        countyInput.placeholder = 'Enter county';
    }
    if (typeof google !== 'undefined' && google.maps && google.maps.places) {
        var nameInput = div.querySelector('.places-autocomplete');
        if (nameInput) {
            var ac = new google.maps.places.Autocomplete(nameInput, {types: ['establishment', 'geocode']});
            ac.addListener('place_changed', function() {
                var place = ac.getPlace();
                if (place && place.formatted_address) {
                    var addrInput = div.querySelector('.places-address');
                    if (addrInput) addrInput.value = place.formatted_address;
                }
                if (place && place.name && !nameInput._userEdited) {
                    nameInput.value = place.name;
                }
            });
        }
    }
}

function saveAllEvents() {
    var cards = document.querySelectorAll('.m-event-card');
    if (!cards.length) { showError('No events to save'); return; }
    var total = cards.length, saved = 0, failed = 0, lastError = '';
    document.querySelectorAll('.m-save-btn').forEach(function(b) { b.disabled = true; });

    cards.forEach(function(card) {
        var fd = new FormData();
        fd.append('type', 'event');
        fd.append('title', card.querySelector('.ev-title').value);
        fd.append('date', card.querySelector('.ev-date').value);
        fd.append('time', card.querySelector('.ev-time').value);
        fd.append('end_time', card.querySelector('.ev-end_time').value);
        fd.append('category', card.querySelector('.ev-category').value);
        fd.append('location_name', card.querySelector('.ev-location_name').value);
        fd.append('location_address', card.querySelector('.ev-location_address').value);
        fd.append('meeting_body', card.querySelector('.ev-meeting_body').value);
        fd.append('notes', card.querySelector('.ev-notes').value);
        fd.append('description', card.querySelector('.ev-description').value);
        // Use per-card state/county if filled, fall back to shared dropdowns
        var cardState = card.querySelector('.ev-state');
        var cardCounty = card.querySelector('.ev-county');
        var stateVal = (cardState && cardState.value.trim()) ? cardState.value.trim().toUpperCase() : document.getElementById('m-state').value;
        var countyVal = (cardCounty && cardCounty.value.trim()) ? cardCounty.value.trim() : document.getElementById('m-county').value;
        fd.append('state', stateVal);
        fd.append('county', countyVal);

        fetch('/m/save/', {
            method: 'POST',
            headers: {'X-CSRFToken': getCookie('csrftoken')},
            body: fd
        })
        .then(function(r) {
            var ct = (r.headers.get('content-type') || '');
            if (ct.indexOf('application/json') === -1) {
                throw new Error('Session expired — reload page and log in');
            }
            return r.json();
        })
        .then(function(resp) {
            if (resp.error) { failed++; lastError = resp.error; } else saved++;
            if (saved + failed === total) {
                document.querySelectorAll('.m-save-btn').forEach(function(b) { b.disabled = false; });
                var msg = '<h2>' + saved + ' Event(s) Saved</h2>';
                if (failed) msg += '<p style="color:#e74c3c;">' + failed + ' failed: ' + escHtml(lastError) + '</p>';
                showSuccess(msg);
            }
        })
        .catch(function(err) {
            failed++; lastError = err.message || 'Network error';
            if (saved + failed === total) {
                document.querySelectorAll('.m-save-btn').forEach(function(b) { b.disabled = false; });
                showSuccess('<h2>' + saved + ' Event(s) Saved</h2><p style="color:#e74c3c;">' + failed + ' failed: ' + escHtml(lastError) + '</p>');
            }
        });
    });
}

// ── Edit Official: search → select → fill missing fields ──
var editPhotoFile = null;

(function() {
    var searchInput = document.getElementById('f-search');
    if (!searchInput) return;
    var resultsDiv = document.getElementById('f-search-results');
    var debounce = null;
    searchInput.addEventListener('input', function() {
        clearTimeout(debounce);
        var q = searchInput.value.trim();
        if (q.length < 2) { resultsDiv.style.display = 'none'; return; }
        debounce = setTimeout(function() {
            fetch('/search-officials/?q=' + encodeURIComponent(q))
                .then(function(r) { return r.json(); })
                .then(function(data) {
                    var items = data.results || [];
                    if (!items.length) {
                        resultsDiv.innerHTML = '<div style="padding:10px;color:#666;font-size:0.85em;">No officials found</div>';
                        resultsDiv.style.display = 'block';
                        return;
                    }
                    resultsDiv.innerHTML = items.slice(0, 15).map(function(o) {
                        return '<div class="js-official-result" data-pk="' + o.pk + '" style="padding:8px 10px;cursor:pointer;border-bottom:1px solid #333;color:#ccc;font-size:0.85em;">'
                            + escHtml(o.name) + ' <span style="color:#666;">— ' + escHtml(o.office || '') + '</span>'
                            + (o.district ? ' <span style="color:#555;">(' + escHtml(o.district) + ', ' + escHtml(o.state) + ')</span>' : '')
                            + '</div>';
                    }).join('');
                    resultsDiv.style.display = 'block';
                }).catch(function() {});
        }, 300);
    });
})();

function selectOfficialToEdit(pk) {
    document.getElementById('f-search-results').style.display = 'none';
    document.getElementById('f-search').value = '';
    // Fetch official details
    fetch('/official/' + pk + '/json/')
        .then(function(r) { return r.json(); })
        .then(function(o) {
            document.getElementById('f-edit-pk').value = pk;
            document.getElementById('f-edit-name').textContent = o.first_name + ' ' + o.last_name;
            document.getElementById('f-edit-office').textContent = (o.office || '') + (o.state ? ' — ' + o.state : '');
            // Show current values as hints
            document.getElementById('f-cur-email').textContent = o.email ? '(current: ' + o.email + ')' : '(empty)';
            document.getElementById('f-cur-phone').textContent = o.phone ? '(current: ' + o.phone + ')' : '(empty)';
            document.getElementById('f-cur-website').textContent = o.website ? '(current: ' + o.website + ')' : '(empty)';
            // Clear input fields
            document.getElementById('f-email').value = '';
            document.getElementById('f-phone').value = '';
            document.getElementById('f-website').value = '';
            document.getElementById('f-photo-preview').style.display = 'none';
            editPhotoFile = null;
            document.getElementById('f-edit-panel').style.display = 'block';
        })
        .catch(function() { showError('Could not load official details'); });
}

function handleEditPhoto(input) {
    if (!input.files || !input.files[0]) return;
    editPhotoFile = input.files[0];
    var reader = new FileReader();
    reader.onload = function(e) {
        var prev = document.getElementById('f-photo-preview');
        prev.src = e.target.result;
        prev.style.display = 'block';
    };
    reader.readAsDataURL(editPhotoFile);
}

function saveOfficialEdits() {
    var pk = document.getElementById('f-edit-pk').value;
    if (!pk) return;
    var fd = new FormData();
    fd.append('type', 'update');
    fd.append('pk', pk);
    var email = document.getElementById('f-email').value.trim();
    var phone = document.getElementById('f-phone').value.trim();
    var website = document.getElementById('f-website').value.trim();
    if (email) fd.append('email', email);
    if (phone) fd.append('phone', phone);
    if (website) fd.append('website', website);
    if (editPhotoFile) fd.append('photo', editPhotoFile);

    doSave(fd, function(resp) {
        savedOfficialPk = resp.pk;
        var html = '<h2>Official Updated</h2>'
            + '<p style="color:#ccc;margin-bottom:12px;">' + escHtml(resp.name) + '</p>'
            + '<a href="' + resp.profile_url + '" class="m-profile-link">View Profile</a>';
        showSuccess(html);
    });
}

function saveLinks() {
    var items = document.querySelectorAll('.m-link-item');
    var links = [];
    items.forEach(function(el) {
        var url = el.querySelector('.link-url').value.trim();
        if (url) {
            links.push({
                url: url,
                title: el.querySelector('.link-title').value.trim(),
                description: el.querySelector('.link-desc').value.trim()
            });
        }
    });

    var fd = new FormData();
    fd.append('type', 'links');
    fd.append('links', JSON.stringify(links));
    fd.append('state', document.getElementById('m-state').value);
    fd.append('county', document.getElementById('m-county').value);

    doSave(fd, function(resp) {
        showSuccess('<h2>' + resp.count + ' Link(s) Saved</h2>');
    });
}

function doSave(fd, onSuccess) {
    document.querySelectorAll('.m-save-btn').forEach(function(b) { b.disabled = true; });
    document.getElementById('m-error').style.display = 'none';

    fetch('/m/save/', {
        method: 'POST',
        headers: {'X-CSRFToken': getCookie('csrftoken')},
        body: fd
    })
    .then(function(r) { return r.json(); })
    .then(function(resp) {
        document.querySelectorAll('.m-save-btn').forEach(function(b) { b.disabled = false; });
        if (resp.error) { showError(resp.error); return; }
        onSuccess(resp);
    })
    .catch(function(err) {
        document.querySelectorAll('.m-save-btn').forEach(function(b) { b.disabled = false; });
        showError('Save failed. Check connection.');
    });
}

// ── Calendar source scraper ──
var scrapedEvents = [];
var _calPollTimer = null;
var _calPollMessages = [
    'Fetching page...',
    'Trying Jina Reader...',
    'Checking archives...',
    'Extracting events with AI...',
    'Almost done...',
];

function scrapeCalendarSource() {
    var url = document.getElementById('m-cal-source-url').value.trim();
    if (!url) { showError('Paste a URL first'); return; }
    var name = document.getElementById('m-cal-source-name').value.trim();
    var state = document.getElementById('m-state').value;
    var county = document.getElementById('m-county').value;
    if (!state || !county) { showError('Set state and county first'); return; }

    var pageText = (document.getElementById('m-cal-page-text') || {}).value || '';
    pageText = pageText.trim();

    var btn = document.getElementById('m-scrape-btn');
    var status = document.getElementById('m-scrape-status');
    var preview = document.getElementById('m-scrape-preview');
    btn.disabled = true;
    btn.textContent = 'Scraping...';
    preview.style.display = 'none';
    preview.innerHTML = '';
    if (pageText.length > 20) {
        status.innerHTML = '<span style="color:#7eb8ff;">Extracting events from pasted text...</span>';
    } else {
        status.innerHTML = '<span style="color:#7eb8ff;">Fetching page...</span>';
    }

    var postBody = {url: url, state: state, county: county, name: name, mode: 'preview'};
    if (pageText.length > 20) postBody.page_text = pageText;

    fetch('/m/scrape-calendar/', {
        method: 'POST',
        headers: {'Content-Type': 'application/json', 'X-CSRFToken': getCookie('csrftoken')},
        body: JSON.stringify(postBody)
    })
    .then(function(r) { return r.json(); })
    .then(function(resp) {
        if (resp.error) {
            btn.disabled = false;
            btn.textContent = 'Import URL';
            status.innerHTML = '<span style="color:#e74c3c;">' + escHtml(resp.error) + '</span>';
            return;
        }
        // Async path: got job_id, start polling
        if (resp.job_id) {
            _pollCalendarJob(resp.job_id, 0);
            return;
        }
        // Sync path (paste-text): got events immediately
        _handleCalendarResult(resp);
    })
    .catch(function() {
        btn.disabled = false;
        btn.textContent = 'Import URL';
        status.innerHTML = '<span style="color:#e74c3c;">Network error. Try again.</span>';
    });
}

function _pollCalendarJob(jobId, tick) {
    var status = document.getElementById('m-scrape-status');
    var msgIdx = Math.min(tick, _calPollMessages.length - 1);
    status.innerHTML = '<span style="color:#7eb8ff;">' + _calPollMessages[msgIdx] + '</span>';

    _calPollTimer = setTimeout(function() {
        fetch('/m/scrape-calendar/status/?id=' + jobId)
        .then(function(r) { return r.json(); })
        .then(function(resp) {
            if (resp.status === 'done') {
                _handleCalendarResult(resp);
                return;
            }
            if (resp.status === 'failed') {
                var btn = document.getElementById('m-scrape-btn');
                btn.disabled = false;
                btn.textContent = 'Import URL';
                status.innerHTML = '<span style="color:#e74c3c;">' + escHtml(resp.error || 'Scrape failed') + '</span>';
                return;
            }
            // Still pending/fetching — poll again
            _pollCalendarJob(jobId, tick + 1);
        })
        .catch(function() {
            // Network hiccup — retry once more
            _pollCalendarJob(jobId, tick);
        });
    }, 2000);
}

function _handleCalendarResult(resp) {
    var btn = document.getElementById('m-scrape-btn');
    var status = document.getElementById('m-scrape-status');
    btn.disabled = false;
    btn.textContent = 'Import URL';

    if (!resp.events || resp.events.length === 0) {
        var msg = resp.message || 'No events found on this page.';
        if (msg.indexOf('blocks automated') !== -1 || msg.indexOf('blocks our server') !== -1 || msg.indexOf('blocks auto') !== -1) {
            status.innerHTML = '<span style="color:#f39c12;">This site blocks automated access.</span>'
                + '<div style="color:#aaa;font-size:0.82rem;margin-top:6px;">Open the page in your browser, copy all the text, and paste it in the <strong>"Paste page text"</strong> section above. Or use <strong>Upload PDF</strong>.</div>';
            var pasteDetails = document.getElementById('m-paste-details');
            if (pasteDetails) pasteDetails.open = true;
        } else {
            status.innerHTML = '<span style="color:#f39c12;">' + escHtml(msg) + '</span>';
        }
        return;
    }
    scrapedEvents = resp.events;
    status.innerHTML = '<span style="color:#7eb8ff;">Found ' + resp.events.length + ' events. Check the ones you want to save:</span>';
    renderScrapePreview(resp.events);
}

function renderScrapePreview(events) {
    var preview = document.getElementById('m-scrape-preview');
    var defaultCounty = document.getElementById('m-county').value;
    var html = '<div style="margin-bottom:8px;display:flex;gap:8px;">'
        + '<button type="button" class="js-toggle-scraped" data-val="true" style="padding:6px 12px;background:#1a2640;color:#7eb8ff;border:1px solid #7eb8ff;border-radius:4px;font-size:0.78rem;cursor:pointer;">Select All</button>'
        + '<button type="button" class="js-toggle-scraped" data-val="false" style="padding:6px 12px;background:#1a2640;color:#888;border:1px solid #444;border-radius:4px;font-size:0.78rem;cursor:pointer;">Deselect All</button>'
        + '</div>';
    for (var i = 0; i < events.length; i++) {
        var ev = events[i];
        var isPast = ev._past;
        var isDupe = ev._dupe;
        var evCounty = (ev.county || '').trim();
        var noCounty = !evCounty;
        var checked = !isPast && !isDupe && !noCounty ? ' checked' : '';
        var dim = (isPast || isDupe) ? 'opacity:0.5;' : '';
        var badge = '';
        if (isPast) badge = '<span style="color:#e74c3c;font-size:0.72rem;margin-left:6px;">PAST</span>';
        if (isDupe) badge = '<span style="color:#f39c12;font-size:0.72rem;margin-left:6px;">DUPLICATE</span>';
        if (noCounty) badge += '<span style="color:#e74c3c;font-size:0.72rem;margin-left:6px;">NO COUNTY</span>';

        var countyInput = '<div style="margin-top:3px;display:flex;align-items:center;gap:4px;">'
            + '<span style="font-size:0.7rem;color:#888;">County:</span>'
            + '<input type="text" class="scrape-county" data-idx="' + i + '" value="' + escHtml(evCounty || defaultCounty) + '" '
            + 'style="font-size:0.75rem;padding:2px 5px;background:#222;color:' + (noCounty ? '#e74c3c' : '#7eb8ff') + ';border:1px solid ' + (noCounty ? '#e74c3c' : '#444') + ';border-radius:3px;width:120px;" '
            + 'onclick="event.stopPropagation();">'
            + '</div>';

        html += '<label style="display:flex;align-items:center;gap:10px;padding:10px;margin-bottom:4px;background:#1a1d27;border:1px solid ' + (noCounty ? '#e74c3c' : '#333') + ';border-radius:6px;cursor:pointer;' + dim + '">'
            + '<input type="checkbox" class="scrape-cb" data-idx="' + i + '"' + checked + ' style="width:20px;height:20px;flex-shrink:0;accent-color:#27ae60;">'
            + '<div style="flex:1;min-width:0;overflow:hidden;">'
            + '<div style="font-weight:600;font-size:0.88rem;color:#e0e0e0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">' + escHtml(ev.title || 'Untitled') + badge + '</div>'
            + '<div style="font-size:0.78rem;color:#7eb8ff;">' + escHtml(ev.date || '') + (ev.time ? ' at ' + escHtml(ev.time) : '')
            + (ev.category ? ' <span style="color:#888;font-size:0.7rem;background:#222;padding:1px 5px;border-radius:3px;margin-left:4px;">' + escHtml(ev.category) + '</span>' : '') + '</div>'
            + (ev.location_name ? '<div style="font-size:0.75rem;color:#888;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">' + escHtml(ev.location_name) + '</div>' : '')
            + countyInput
            + '</div></label>';
    }
    html += '<button type="button" style="width:100%;padding:12px;background:#27ae60;color:#fff;border:none;border-radius:6px;font-weight:700;font-size:0.95rem;cursor:pointer;margin-top:8px;min-height:48px;" id="m-save-scraped-btn">Save Selected Events</button>';
    preview.innerHTML = html;
    preview.style.display = 'block';
}

function toggleAllScraped(on) {
    document.querySelectorAll('.scrape-cb').forEach(function(cb) { cb.checked = on; });
}

function saveScrapedEvents() {
    var selected = [];
    document.querySelectorAll('.scrape-cb:checked').forEach(function(cb) {
        var idx = parseInt(cb.dataset.idx);
        if (scrapedEvents[idx]) {
            var ev = Object.assign({}, scrapedEvents[idx]);
            // Read edited county from input field
            var countyInput = document.querySelector('.scrape-county[data-idx="' + idx + '"]');
            if (countyInput) ev.county = countyInput.value.trim();
            selected.push(ev);
        }
    });
    if (selected.length === 0) { showError('No events selected'); return; }

    var btn = document.getElementById('m-save-scraped-btn');
    btn.disabled = true;
    btn.textContent = 'Saving ' + selected.length + ' events...';

    var url = document.getElementById('m-cal-source-url').value.trim();
    var name = document.getElementById('m-cal-source-name').value.trim();
    var state = document.getElementById('m-state').value;
    var county = document.getElementById('m-county').value;

    fetch('/m/scrape-calendar/', {
        method: 'POST',
        headers: {'Content-Type': 'application/json', 'X-CSRFToken': getCookie('csrftoken')},
        body: JSON.stringify({mode: 'save', events: selected, url: url, name: name, state: state, county: county})
    })
    .then(function(r) { return r.json(); })
    .then(function(resp) {
        btn.disabled = false;
        btn.textContent = 'Save Selected Events';
        if (resp.error) {
            showError(resp.error);
            return;
        }
        document.getElementById('m-scrape-preview').style.display = 'none';
        document.getElementById('m-scrape-status').innerHTML = '<span style="color:#27ae60;">' + escHtml(resp.message) + '</span>'
            + '<br><span style="color:#888;font-size:0.78rem;">Source saved for future re-scrapes.</span>';
    })
    .catch(function() {
        btn.disabled = false;
        btn.textContent = 'Save Selected Events';
        showError('Network error saving events');
    });
}

// ── Calendar PDF upload ──
function handleCalendarPdf(input) {
    var file = input.files && input.files[0];
    if (!file) return;
    if (file.type !== 'application/pdf' && !file.name.toLowerCase().endsWith('.pdf')) {
        showError('Please select a PDF file'); input.value = ''; return;
    }
    if (file.size > 10 * 1024 * 1024) {
        showError('PDF must be under 10MB'); input.value = ''; return;
    }
    var state = document.getElementById('m-state').value;
    var county = document.getElementById('m-county').value;
    if (!state || !county) { showError('Set state and county first'); input.value = ''; return; }

    var name = document.getElementById('m-cal-source-name').value.trim();
    var status = document.getElementById('m-scrape-status');
    var preview = document.getElementById('m-scrape-preview');
    preview.style.display = 'none';
    preview.innerHTML = '';
    status.innerHTML = '<span style="color:#7eb8ff;">Extracting events from PDF...</span>';

    var fd = new FormData();
    fd.append('pdf', file);
    fd.append('state', state);
    fd.append('county', county);
    fd.append('name', name);
    fd.append('mode', 'preview');

    fetch('/m/scrape-calendar-pdf/', {
        method: 'POST',
        headers: {'X-CSRFToken': getCookie('csrftoken')},
        body: fd
    })
    .then(function(r) { return r.json(); })
    .then(function(resp) {
        input.value = '';
        if (resp.error) {
            status.innerHTML = '<span style="color:#e74c3c;">' + escHtml(resp.error) + '</span>';
            return;
        }
        if (!resp.events || resp.events.length === 0) {
            status.innerHTML = '<span style="color:#f39c12;">' + escHtml(resp.message || 'No events found in PDF.') + '</span>';
            return;
        }
        scrapedEvents = resp.events;
        status.innerHTML = '<span style="color:#7eb8ff;">Found ' + resp.events.length + ' events from PDF. Check the ones you want to save:</span>';
        renderScrapePreview(resp.events);
    })
    .catch(function() {
        input.value = '';
        status.innerHTML = '<span style="color:#e74c3c;">Network error uploading PDF.</span>';
    });
}

// ── Invite modal ──
function openInvite() {
    if (!savedOfficialPk) return;
    document.getElementById('m-invite-name').textContent = 'Official #' + savedOfficialPk;
    document.getElementById('m-invite-email').value = document.getElementById('f-email') ? document.getElementById('f-email').value : '';
    document.getElementById('m-invite-error').style.display = 'none';
    document.getElementById('m-invite-modal').classList.add('show');
}

function closeInvite() {
    document.getElementById('m-invite-modal').classList.remove('show');
}

function sendInvite() {
    var email = document.getElementById('m-invite-email').value.trim();
    if (!email) {
        var errEl = document.getElementById('m-invite-error');
        errEl.textContent = 'Email is required';
        errEl.style.display = 'block';
        return;
    }

    fetch('/m/invite/', {
        method: 'POST',
        headers: {'Content-Type': 'application/json', 'X-CSRFToken': getCookie('csrftoken')},
        body: JSON.stringify({official_pk: savedOfficialPk, email: email})
    })
    .then(function(r) { return r.json(); })
    .then(function(resp) {
        if (resp.error) {
            var errEl = document.getElementById('m-invite-error');
            errEl.textContent = resp.error;
            errEl.style.display = 'block';
            return;
        }
        closeInvite();
        var el = document.getElementById('m-success');
        el.innerHTML += '<p style="color:#27ae60;margin-top:12px;font-size:0.85rem;">' + escHtml(resp.message) + '</p>';
        if (resp.welcome_url) {
            el.innerHTML += '<p style="font-size:0.78rem;color:#888;margin-top:4px;">Manual link: <a href="' + resp.welcome_url + '">' + resp.welcome_url + '</a></p>';
        }
    })
    .catch(function() {
        var errEl = document.getElementById('m-invite-error');
        errEl.textContent = 'Network error';
        errEl.style.display = 'block';
    });
}

/* ── Delegated listeners for mobile_staff.html elements ── */
(function() {
    var ids = {
        'm-skip-extract': { ev: 'click', fn: function() {
            document.getElementById('m-spinner').style.display = 'none';
            this.style.display = 'none';
            if (currentMode === 'links') {
                document.getElementById('m-events-list').innerHTML = '';
                addEventCard({});
                showForm('event');
            } else {
                showForm(currentMode);
            }
        }},
        'm-file-input': { ev: 'change', fn: function() { handleImage(this); } },
        'f-photo-input': { ev: 'change', fn: function() { handleEditPhoto(this); } },
        'save-official-edits-btn': { ev: 'click', fn: function() { saveOfficialEdits(); } },
        'add-event-btn': { ev: 'click', fn: function() { addEventCard({}); } },
        'save-events-btn': { ev: 'click', fn: function() { saveAllEvents(); } },
        'm-scrape-btn': { ev: 'click', fn: function() { scrapeCalendarSource(); } },
        'm-cal-pdf-btn': { ev: 'click', fn: function() { document.getElementById('m-cal-pdf').click(); } },
        'm-cal-pdf': { ev: 'change', fn: function() { handleCalendarPdf(this); } },
        'add-link-btn': { ev: 'click', fn: function() { addLinkRow(); } },
        'save-links-btn': { ev: 'click', fn: function() { saveLinks(); } },
        'close-invite-btn': { ev: 'click', fn: function() { closeInvite(); } },
        'send-invite-btn': { ev: 'click', fn: function() { sendInvite(); } }
    };
    Object.keys(ids).forEach(function(id) {
        var el = document.getElementById(id);
        if (el) el.addEventListener(ids[id].ev, ids[id].fn);
    });

    /* ── Delegated listeners for dynamically-generated elements ── */

    // .m-link-remove — remove parent link row
    document.addEventListener('click', function(e) {
        if (e.target.classList.contains('m-link-remove')) {
            e.target.parentElement.remove();
        }
    });

    // .m-event-remove — remove parent event card
    document.addEventListener('click', function(e) {
        if (e.target.classList.contains('m-event-remove')) {
            e.target.parentElement.remove();
        }
    });

    // .js-official-result — click to select, hover for highlight
    document.addEventListener('click', function(e) {
        var el = e.target.closest('.js-official-result');
        if (el) {
            selectOfficialToEdit(parseInt(el.dataset.pk));
        }
    });
    document.addEventListener('mouseover', function(e) {
        var el = e.target.closest('.js-official-result');
        if (el) el.style.background = '#2a2a3e';
    });
    document.addEventListener('mouseout', function(e) {
        var el = e.target.closest('.js-official-result');
        if (el) el.style.background = 'none';
    });

    // .js-toggle-scraped — select all / deselect all checkboxes
    document.addEventListener('click', function(e) {
        var el = e.target.closest('.js-toggle-scraped');
        if (el) {
            toggleAllScraped(el.dataset.val === 'true');
        }
    });

    // #m-save-scraped-btn — save selected scraped events
    document.addEventListener('click', function(e) {
        if (e.target.id === 'm-save-scraped-btn' || e.target.closest('#m-save-scraped-btn')) {
            saveScrapedEvents();
        }
    });

    // ── Challenger search + submit ──
    var chSearchInput = document.getElementById('ch-m-search');
    var chSearchTimer = null;
    if (chSearchInput) {
        chSearchInput.addEventListener('input', function() {
            clearTimeout(chSearchTimer);
            var q = chSearchInput.value.trim();
            if (q.length < 2) { document.getElementById('ch-m-results').style.display = 'none'; return; }
            chSearchTimer = setTimeout(function() {
                fetch('/search-officials/?q=' + encodeURIComponent(q) + '&limit=10')
                .then(function(r) { return r.json(); }).then(function(d) {
                    var box = document.getElementById('ch-m-results');
                    if (!d.results || !d.results.length) { box.style.display = 'none'; return; }
                    box.innerHTML = d.results.map(function(o) {
                        return '<div class="js-ch-result" data-pk="' + o.pk + '" style="padding:8px 10px;cursor:pointer;border-bottom:1px solid #333;font-size:0.85rem;color:#e0e0e0;">'
                            + escHtml(o.name) + ' <span style="color:#888;font-size:0.78em;">(' + escHtml(o.office || '') + ', ' + escHtml(o.state || '') + ')</span></div>';
                    }).join('');
                    box.style.display = 'block';
                });
            }, 300);
        });
    }
    document.addEventListener('click', function(e) {
        var el = e.target.closest('.js-ch-result');
        if (el) {
            document.getElementById('ch-m-incumbent-pk').value = el.dataset.pk;
            document.getElementById('ch-m-incumbent-info').textContent = 'Challenging: ' + el.textContent.trim();
            document.getElementById('ch-m-incumbent-info').style.display = 'block';
            document.getElementById('ch-m-results').style.display = 'none';
            chSearchInput.value = el.textContent.trim();
        }
    });
    var chSubmitBtn = document.getElementById('ch-m-submit-btn');
    if (chSubmitBtn) {
        chSubmitBtn.addEventListener('click', function() {
            var incumbentPk = document.getElementById('ch-m-incumbent-pk').value;
            var first = document.getElementById('ch-m-first').value.trim();
            var last = document.getElementById('ch-m-last').value.trim();
            var status = document.getElementById('ch-m-status');
            if (!incumbentPk) { status.textContent = 'Select an incumbent first'; status.style.color = '#e74c3c'; return; }
            if (!first || !last) { status.textContent = 'Name required'; status.style.color = '#e74c3c'; return; }
            status.textContent = 'Submitting...'; status.style.color = '#888';
            chSubmitBtn.disabled = true;
            var fd = new FormData();
            fd.append('incumbent_pk', incumbentPk);
            fd.append('first_name', first);
            fd.append('last_name', last);
            fd.append('party', document.getElementById('ch-m-party').value);
            fd.append('email', document.getElementById('ch-m-email').value.trim());
            fd.append('phone', document.getElementById('ch-m-phone').value.trim());
            var photoInput = document.getElementById('ch-m-photo');
            if (photoInput && photoInput.files.length > 0) fd.append('photo', photoInput.files[0]);
            fetch('/api/register-challenger/', {
                method: 'POST',
                headers: {'X-CSRFToken': getCookie('csrftoken')},
                body: fd,
            }).then(function(r) { return r.json(); }).then(function(d) {
                chSubmitBtn.disabled = false;
                if (d.success) {
                    status.textContent = d.message || 'Registration pending approval';
                    status.style.color = '#4caf7d';
                } else {
                    status.textContent = d.error || 'Failed';
                    status.style.color = '#e74c3c';
                }
            }).catch(function() { chSubmitBtn.disabled = false; status.textContent = 'Network error'; status.style.color = '#e74c3c'; });
        });
    }
})();
