(function() {
    function getCookie(name) {
        var v = document.cookie.match('(^|;) ?' + name + '=([^;]*)(;|$)');
        return v ? v[2] : null;
    }
    var csrf = getCookie('csrftoken');

    // --- Load county data from JSON tag (CSP blocks inline scripts) ---
    var countyDataEl = document.getElementById('county-data');
    var COUNTY_JSON = countyDataEl ? JSON.parse(countyDataEl.textContent) : {};

    // --- Elements ---
    var stateSelect = document.getElementById('kq-state');
    var countySelect = document.getElementById('kq-county');
    var loadingEl = document.getElementById('kq-loading');
    var offSection = document.getElementById('kq-officials-section');
    var offGrid = document.getElementById('kq-officials-grid');
    var offCount = document.getElementById('kq-off-count');
    var qSection = document.getElementById('kq-questions-section');
    var qBlocks = document.getElementById('kq-question-blocks');
    var statusEl = document.getElementById('kq-submit-status');

    var allOfficials = []; // cached from last fetch
    var checkedIds = new Set();

    // --- Step 1: State → populate counties ---
    if (stateSelect) stateSelect.addEventListener('change', function() {
        var st = this.value;
        console.log('[KQ] state changed to', st, 'COUNTY_JSON keys:', Object.keys(COUNTY_JSON).length, 'has state:', !!COUNTY_JSON[st]);
        countySelect.innerHTML = '<option value="">-- County --</option>';
        countySelect.disabled = true;
        offSection.style.display = 'none';
        qSection.style.display = 'none';
        offGrid.innerHTML = '';
        allOfficials = [];
        checkedIds.clear();
        if (!st || !COUNTY_JSON[st]) { console.log('[KQ] no counties for', st); return; }
        var counties = COUNTY_JSON[st];
        console.log('[KQ]', counties.length, 'counties for', st);
        for (var i = 0; i < counties.length; i++) {
            var opt = document.createElement('option');
            opt.value = counties[i];
            opt.textContent = counties[i];
            countySelect.appendChild(opt);
        }
        countySelect.disabled = false;
        console.log('[KQ] county select enabled:', !countySelect.disabled);
    });

    // --- Step 1b: County → fetch officials ---
    if (countySelect) countySelect.addEventListener('change', function() {
        var st = stateSelect.value;
        var county = this.value;
        offGrid.innerHTML = '';
        allOfficials = [];
        checkedIds.clear();
        offSection.style.display = 'none';
        qSection.style.display = 'none';
        if (!st || !county) return;
        loadingEl.style.display = 'inline';
        fetch('/king/api/officials/?state=' + encodeURIComponent(st) + '&county=' + encodeURIComponent(county))
            .then(function(r) { return r.json(); })
            .then(function(d) {
                loadingEl.style.display = 'none';
                allOfficials = d.officials || [];
                renderOfficials();
            })
            .catch(function() { loadingEl.style.display = 'none'; });
    });

    // --- Step 2: Render official cards ---
    function renderOfficials() {
        offGrid.innerHTML = '';
        if (!allOfficials.length) {
            offSection.style.display = 'block';
            offCount.textContent = '(0 found)';
            offGrid.innerHTML = '<div style="color:#666;font-size:0.85rem;grid-column:1/-1;">No officials found for this location.</div>';
            return;
        }
        offCount.textContent = '(' + allOfficials.length + ' found)';
        offSection.style.display = 'block';
        for (var i = 0; i < allOfficials.length; i++) {
            var o = allOfficials[i];
            var card = document.createElement('label');
            card.className = 'kq-off-card';
            card.dataset.id = o.id;
            var cb = document.createElement('input');
            cb.type = 'checkbox';
            cb.value = o.id;
            cb.dataset.name = o.name;
            cb.dataset.office = o.office;
            if (checkedIds.has(o.id)) { cb.checked = true; card.classList.add('checked'); }
            var img = document.createElement('img');
            img.className = 'kq-off-photo';
            img.src = o.photo_url || '/static/img/default_avatar.png';
            img.alt = '';
            img.onerror = function() { this.src = '/static/img/default_avatar.png'; };
            var info = document.createElement('div');
            info.className = 'kq-off-info';
            info.innerHTML = '<div class="kq-off-name">' + escText(o.name) + '</div>'
                + '<div class="kq-off-office">' + escText(o.office) + '</div>'
                + '<div class="kq-off-party">' + escText(o.party) + '</div>';
            card.appendChild(cb);
            card.appendChild(img);
            card.appendChild(info);
            offGrid.appendChild(card);
        }
    }

    function escText(s) {
        var d = document.createElement('div');
        d.textContent = s || '';
        return d.innerHTML;
    }

    // --- Card checkbox changes ---
    if (offGrid) offGrid.addEventListener('change', function(e) {
        if (e.target.type !== 'checkbox') return;
        var card = e.target.closest('.kq-off-card');
        var id = parseInt(e.target.value);
        if (e.target.checked) {
            checkedIds.add(id);
            card.classList.add('checked');
        } else {
            checkedIds.delete(id);
            card.classList.remove('checked');
        }
        updateQuestionSection();
    });

    // --- Select All / Clear ---
    document.getElementById('kq-select-all').addEventListener('click', function() {
        checkedIds.clear();
        var cbs = offGrid.querySelectorAll('input[type=checkbox]');
        for (var i = 0; i < cbs.length; i++) {
            cbs[i].checked = true;
            cbs[i].closest('.kq-off-card').classList.add('checked');
            checkedIds.add(parseInt(cbs[i].value));
        }
        updateQuestionSection();
    });
    document.getElementById('kq-clear-all').addEventListener('click', function() {
        checkedIds.clear();
        var cbs = offGrid.querySelectorAll('input[type=checkbox]');
        for (var i = 0; i < cbs.length; i++) {
            cbs[i].checked = false;
            cbs[i].closest('.kq-off-card').classList.remove('checked');
        }
        updateQuestionSection();
    });

    // --- Step 3: Question blocks ---
    function getCheckedOfficials() {
        var result = [];
        var cbs = offGrid.querySelectorAll('input[type=checkbox]:checked');
        for (var i = 0; i < cbs.length; i++) {
            result.push({ id: parseInt(cbs[i].value), name: cbs[i].dataset.name, office: cbs[i].dataset.office });
        }
        return result;
    }

    function updateQuestionSection() {
        var checked = getCheckedOfficials();
        if (!checked.length) {
            qSection.style.display = 'none';
            return;
        }
        qSection.style.display = 'block';
        // If no question blocks yet, add one
        if (!qBlocks.children.length) addQuestionBlock();
        // Update response textareas in all blocks
        var blocks = qBlocks.querySelectorAll('.kq-qblock');
        for (var i = 0; i < blocks.length; i++) {
            rebuildResponses(blocks[i], checked);
        }
    }

    function addQuestionBlock() {
        var checked = getCheckedOfficials();
        var block = document.createElement('div');
        block.className = 'kq-qblock';
        var num = qBlocks.children.length + 1;
        var html = '<button class="kq-remove-q" title="Remove">&times;</button>';
        html += '<label>Question ' + num + '</label>';
        html += '<textarea class="kq-q-text" placeholder="What do you want to ask?" rows="2"></textarea>';
        html += '<label>Context (optional)</label>';
        html += '<textarea class="kq-q-context" placeholder="Why this question matters..." rows="1"></textarea>';
        html += '<div class="kq-responses"></div>';
        block.innerHTML = html;
        qBlocks.appendChild(block);
        rebuildResponses(block, checked);
    }

    function rebuildResponses(block, checked) {
        var container = block.querySelector('.kq-responses');
        // Preserve existing text values
        var existing = {};
        var tas = container.querySelectorAll('textarea[data-oid]');
        for (var i = 0; i < tas.length; i++) {
            existing[tas[i].dataset.oid] = tas[i].value;
        }
        container.innerHTML = '';
        for (var j = 0; j < checked.length; j++) {
            var o = checked[j];
            var lbl = document.createElement('label');
            lbl.className = 'kq-resp-label';
            lbl.textContent = o.name + ' — ' + o.office;
            var ta = document.createElement('textarea');
            ta.dataset.oid = o.id;
            ta.placeholder = 'Response from ' + o.name + '...';
            ta.rows = 2;
            if (existing[o.id]) ta.value = existing[o.id];
            container.appendChild(lbl);
            container.appendChild(ta);
        }
    }

    // Remove question block
    if (qBlocks) qBlocks.addEventListener('click', function(e) {
        if (e.target.classList.contains('kq-remove-q')) {
            e.target.closest('.kq-qblock').remove();
            renumberBlocks();
        }
    });

    function renumberBlocks() {
        var blocks = qBlocks.querySelectorAll('.kq-qblock');
        for (var i = 0; i < blocks.length; i++) {
            var lbl = blocks[i].querySelector('label');
            if (lbl) lbl.textContent = 'Question ' + (i + 1);
        }
    }

    // Add question button
    document.getElementById('kq-add-question').addEventListener('click', function() {
        addQuestionBlock();
    });

    // --- Gather question data from form ---
    function gatherQuestions() {
        var blocks = qBlocks.querySelectorAll('.kq-qblock');
        var questions = [];
        var checkedArr = getCheckedOfficials();
        for (var i = 0; i < blocks.length; i++) {
            var text = blocks[i].querySelector('.kq-q-text').value.trim();
            var context = blocks[i].querySelector('.kq-q-context').value.trim();
            if (!text) continue;
            // Collect any pre-filled responses
            var responses = {};
            var rtas = blocks[i].querySelectorAll('.kq-responses textarea[data-oid]');
            for (var j = 0; j < rtas.length; j++) {
                var val = rtas[j].value.trim();
                responses[rtas[j].dataset.oid] = val; // include empty strings
            }
            // Include all checked officials even if no response textarea
            for (var k = 0; k < checkedArr.length; k++) {
                if (!(String(checkedArr[k].id) in responses)) {
                    responses[String(checkedArr[k].id)] = '';
                }
            }
            questions.push({ text: text, context: context, responses: responses });
        }
        return questions;
    }

    // --- Submit all (create questions + pending responses) ---
    document.getElementById('kq-submit-all').addEventListener('click', function() {
        var questions = gatherQuestions();
        if (!questions.length) {
            statusEl.textContent = 'Write at least one question.';
            statusEl.style.color = '#e74c3c';
            return;
        }
        statusEl.textContent = 'Submitting...';
        statusEl.style.color = '#888';
        fetch('/king/questions/bulk-create/', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf },
            body: JSON.stringify({ questions: questions })
        })
        .then(function(r) { return r.json(); })
        .then(function(d) {
            if (d.success) {
                statusEl.style.color = '#4caf7d';
                var msg = 'Created ' + d.questions_created + ' question(s), '
                    + d.responses_created + ' response(s) (' + d.pending_count + ' pending).';
                statusEl.textContent = msg + ' Refreshing...';
                setTimeout(function() { location.reload(); }, 1200);
            } else {
                statusEl.style.color = '#e74c3c';
                statusEl.textContent = d.error || 'Error';
            }
        })
        .catch(function() {
            statusEl.style.color = '#e74c3c';
            statusEl.textContent = 'Network error';
        });
    });

    // --- Send/Email questions to officials ---
    var sendBtn = document.getElementById('kq-send-email');
    if (sendBtn) sendBtn.addEventListener('click', function() {
        var questions = gatherQuestions();
        if (!questions.length) {
            statusEl.textContent = 'Write at least one question to send.';
            statusEl.style.color = '#e74c3c';
            return;
        }
        statusEl.textContent = 'Sending emails...';
        statusEl.style.color = '#888';
        fetch('/king/questions/send-emails/', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf },
            body: JSON.stringify({ questions: questions })
        })
        .then(function(r) { return r.json(); })
        .then(function(d) {
            if (d.success) {
                var msg = d.emails_sent + ' email(s) sent';
                if (d.no_email_count) msg += ', ' + d.no_email_count + ' official(s) have no email on file';
                if (d.failed_count) msg += ', ' + d.failed_count + ' failed';
                if (d.smtp_error) msg += ' (SMTP error: ' + d.smtp_error + ')';
                statusEl.style.color = d.emails_sent ? '#4caf7d' : '#e74c3c';
                statusEl.textContent = msg + '.';
            } else {
                statusEl.style.color = '#e74c3c';
                statusEl.textContent = d.error || 'Error';
            }
        })
        .catch(function() {
            statusEl.style.color = '#e74c3c';
            statusEl.textContent = 'Network error';
        });
    });

    // --- Existing toggle handlers (unchanged) ---
    function toggleQuestion(pk) {
        fetch('/king/questions/' + pk + '/toggle/', { method: 'POST', headers: {'X-CSRFToken': csrf} })
            .then(function(r) { return r.json(); }).then(function(d) {
                if (d.success) location.reload();
            });
    }
    function toggleQuestionField(pk, field, btn) {
        var fd = new FormData();
        fd.append('field', field);
        fetch('/king/questions/' + pk + '/toggle-field/', { method: 'POST', body: fd, headers: {'X-CSRFToken': csrf} })
            .then(function(r) { return r.json(); }).then(function(d) {
                if (d.success) {
                    btn.textContent = d.value ? 'On' : 'Off';
                    btn.className = 'kq-btn ' + (d.value ? 'kq-btn-toggle-on' : 'kq-btn-toggle-off');
                }
            });
    }
    document.addEventListener('click', function(e) {
        var btn = e.target.closest('[data-action="toggle-question"]');
        if (btn) toggleQuestion(parseInt(btn.dataset.pk));
        var fBtn = e.target.closest('[data-action="toggle-field"]');
        if (fBtn) toggleQuestionField(parseInt(fBtn.dataset.pk), fBtn.dataset.field, fBtn);
    });
})();
