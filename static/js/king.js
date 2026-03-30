function getCookie(name) {
    var v = document.cookie.match('(^|;) ?' + name + '=([^;]*)(;|$)');
    return v ? v[2] : null;
}
function kingAction(url, rowId, showYtPk) {
    fetch(url, {
        method: 'POST',
        headers: {'X-CSRFToken': getCookie('csrftoken')},
    }).then(function(r) { return r.json(); }).then(function(d) {
        if (d.success) {
            if (showYtPk) {
                // Approval — show YT button, hide approve/reject
                var row = document.getElementById(rowId);
                if (row) {
                    row.querySelectorAll('.king-btn-approve,.king-btn-reject').forEach(function(b) { b.style.display = 'none'; });
                    var ytBtn = document.getElementById('yt-btn-' + showYtPk);
                    if (ytBtn) ytBtn.style.display = '';
                    row.style.background = '#1a2a1a';
                }
            } else {
                var row = document.getElementById(rowId);
                if (row) row.style.display = 'none';
            }
        } else {
            alert(d.error || 'Action failed');
        }
    }).catch(function() { alert('Network error'); });
}
function ytUpload(pk, btn) {
    btn.disabled = true;
    btn.textContent = '...';
    fetch('/king/youtube-upload/' + pk + '/', {
        method: 'POST',
        headers: {'X-CSRFToken': getCookie('csrftoken')},
    }).then(function(r) { return r.json(); }).then(function(d) {
        if (d.youtube_id) {
            btn.textContent = 'Done';
            btn.style.background = '#2a5a2a';
        } else {
            btn.textContent = 'Failed';
            btn.disabled = false;
        }
    }).catch(function() { btn.textContent = 'Error'; btn.disabled = false; });
}
function setEditorLevel(profilePk, level, el) {
    var fd = new FormData();
    fd.append('level', level);
    fetch('/king/set-editor-level/' + profilePk + '/', {method:'POST', body:fd, headers:{'X-CSRFToken':getCookie('csrftoken')}})
    .then(function(r){return r.json();}).then(function(d){
        if (d.success) { el.style.borderColor='#4caf7d'; setTimeout(function(){el.style.borderColor='#444';},1500); }
        else { alert(d.error||'Failed'); }
    }).catch(function(){alert('Network error');});
}
var evOffset = 50;
function loadMoreEvidence() {
    var btn = document.getElementById('load-more-evidence');
    btn.textContent = 'Loading...';
    fetch('/king/pending-evidence/?offset=' + evOffset + '&limit=50')
    .then(function(r){return r.json();}).then(function(d) {
        var table = document.querySelector('.king-section:nth-child(4) .king-table');
        if (!table) { btn.textContent = 'Error: table not found'; return; }
        d.items.forEach(function(item) {
            var tr = document.createElement('tr');
            tr.id = 'ev-row-' + item.pk;
            tr.innerHTML = '<td>' + (item.title||'').replace(/</g,'&lt;') + '</td>'
                + '<td>' + (item.media_type||'').replace(/</g,'&lt;') + '</td>'
                + '<td>' + item.created_at + '</td>'
                + '<td style="white-space:nowrap;">'
                + '<button class="king-btn king-btn-approve" data-action="king-action" data-url="/king/approve-evidence/' + item.pk + '/" data-row="ev-row-' + item.pk + '">Approve</button> '
                + '<button class="king-btn king-btn-reject" data-action="king-action" data-url="/king/reject-evidence/' + item.pk + '/" data-row="ev-row-' + item.pk + '">Reject</button>'
                + '</td>';
            table.appendChild(tr);
        });
        evOffset += d.items.length;
        if (d.has_more) {
            var remaining = d.total - evOffset;
            btn.textContent = 'Show more (' + remaining + ' remaining)';
        } else {
            btn.style.display = 'none';
        }
    }).catch(function(){ btn.textContent = 'Error loading'; });
}
function saveStateVideo() {
    var state = document.getElementById('sv-state').value.trim().toUpperCase();
    var pos = document.getElementById('sv-pos').value;
    var title = document.getElementById('sv-title').value.trim();
    var url = document.getElementById('sv-url').value.trim();
    var status = document.getElementById('sv-status');
    if (!state || !url) { status.textContent='Need state + URL'; status.style.color='#e74c3c'; return; }
    var fd = new FormData();
    fd.append('state', state); fd.append('position', pos); fd.append('title', title); fd.append('video_url', url);
    fetch('/king/set-state-video/', {method:'POST', body:fd, headers:{'X-CSRFToken':getCookie('csrftoken')}})
    .then(function(r){return r.json();}).then(function(d){
        if (d.success) { status.textContent='Saved'; status.style.color='#4caf7d'; location.reload(); }
        else { status.textContent=d.error||'Failed'; status.style.color='#e74c3c'; }
        setTimeout(function(){status.textContent='';},3000);
    }).catch(function(){status.textContent='Network error';status.style.color='#e74c3c';});
}
function bulkStateVideo() {
    var url = document.getElementById('sv-url').value.trim();
    var title = document.getElementById('sv-title').value.trim();
    var pos = document.getElementById('sv-pos').value;
    var status = document.getElementById('sv-status');
    if (!url) { status.textContent='Need URL'; status.style.color='#e74c3c'; return; }
    var slotName = pos=='1'?'Top':pos=='2'?'Mid':'Bot';
    if (!confirm('Set this video in the '+slotName+' slot for ALL 50 states + DC?')) return;
    fetch('/king/bulk-state-videos/', {method:'POST', body:JSON.stringify({video_url:url, title:title, position:parseInt(pos)}), headers:{'X-CSRFToken':getCookie('csrftoken'),'Content-Type':'application/json'}})
    .then(function(r){return r.json();}).then(function(d){
        if (d.success) { status.textContent=d.count+' states set ('+slotName+')'; status.style.color='#4caf7d'; setTimeout(function(){location.reload();},1000); }
        else { status.textContent=d.error||'Failed'; status.style.color='#e74c3c'; }
    }).catch(function(){status.textContent='Network error';status.style.color='#e74c3c';});
}
function deleteStateVideo(pk, rowId) {
    fetch('/king/delete-state-video/' + pk + '/', {method:'POST', headers:{'X-CSRFToken':getCookie('csrftoken')}})
    .then(function(r){return r.json();}).then(function(d){
        if (d.success) { var row = document.getElementById(rowId); if (row) row.style.display='none'; }
        else { alert(d.error||'Failed'); }
    }).catch(function(){alert('Network error');});
}
function saveFeaturedVideo() {
    var url = document.getElementById('featured-video-url').value;
    var status = document.getElementById('video-save-status');
    var fd = new FormData();
    fd.append('video_url', url);
    fetch('/king/set-featured-video/', {method:'POST', body:fd, headers:{'X-CSRFToken':getCookie('csrftoken')}})
    .then(function(r){return r.json();}).then(function(d){
        if (d.success) { status.textContent='Saved'; status.style.color='#4caf7d'; }
        else { status.textContent=d.error||'Failed'; status.style.color='#e74c3c'; }
        setTimeout(function(){status.textContent='';},3000);
    }).catch(function(){status.textContent='Network error';status.style.color='#e74c3c';});
}
function saveCreator() {
    var status = document.getElementById('cr-status');
    var name = document.getElementById('cr-name').value.trim();
    var state = document.getElementById('cr-state').value.trim().toUpperCase();
    if (!name || !state) { status.textContent='Name + State required'; status.style.color='#e74c3c'; return; }
    var fd = new FormData();
    var pk = document.getElementById('cr-pk').value;
    if (pk) fd.append('pk', pk);
    fd.append('name', name);
    fd.append('state', state);
    fd.append('primary_platform', document.getElementById('cr-platform').value);
    fd.append('tiktok_handle', document.getElementById('cr-tiktok').value.trim());
    fd.append('youtube_handle', document.getElementById('cr-youtube').value.trim());
    fd.append('instagram_handle', document.getElementById('cr-instagram').value.trim());
    fd.append('follower_count', document.getElementById('cr-followers').value.trim());
    fd.append('email', document.getElementById('cr-email').value.trim());
    fd.append('official_pk', document.getElementById('cr-official').value.trim());
    fd.append('description', document.getElementById('cr-desc').value.trim());
    fetch('/king/save-creator/', {method:'POST', body:fd, headers:{'X-CSRFToken':getCookie('csrftoken')}})
    .then(function(r){return r.json();}).then(function(d){
        if (d.success) { status.textContent='Saved'; status.style.color='#4caf7d'; setTimeout(function(){location.reload();},800); }
        else { status.textContent=d.error||'Failed'; status.style.color='#e74c3c'; }
    }).catch(function(){status.textContent='Network error';status.style.color='#e74c3c';});
}
function editCreator(pk, name, state, platform, tiktok, youtube, instagram, followers, email, official_pk, desc) {
    document.getElementById('cr-pk').value = pk;
    document.getElementById('cr-name').value = name;
    document.getElementById('cr-state').value = state;
    document.getElementById('cr-platform').value = platform;
    document.getElementById('cr-tiktok').value = tiktok;
    document.getElementById('cr-youtube').value = youtube;
    document.getElementById('cr-instagram').value = instagram;
    document.getElementById('cr-followers').value = followers;
    document.getElementById('cr-email').value = email;
    document.getElementById('cr-official').value = official_pk;
    document.getElementById('cr-desc').value = desc;
    document.getElementById('cr-name').focus();
}
function clearCreatorForm() {
    ['cr-pk','cr-name','cr-state','cr-tiktok','cr-youtube','cr-instagram','cr-followers','cr-email','cr-official','cr-desc'].forEach(function(id){document.getElementById(id).value='';});
    document.getElementById('cr-platform').value='tiktok';
    document.getElementById('cr-status').textContent='';
}
function deleteCreator(pk, rowId) {
    if (!confirm('Delete this creator?')) return;
    fetch('/king/delete-creator/' + pk + '/', {method:'POST', headers:{'X-CSRFToken':getCookie('csrftoken')}})
    .then(function(r){return r.json();}).then(function(d){
        if (d.success) { var row = document.getElementById(rowId); if (row) row.style.display='none'; }
        else { alert(d.error||'Failed'); }
    }).catch(function(){alert('Network error');});
}
function leverageReview(pk, verdict, rowId) {
    fetch('/api/leverage-point/' + pk + '/review/', {
        method: 'POST',
        body: JSON.stringify({action: verdict}),
        headers: {'X-CSRFToken': getCookie('csrftoken'), 'Content-Type': 'application/json'},
    }).then(function(r) { return r.json(); }).then(function(d) {
        if (d.success) {
            var row = document.getElementById(rowId);
            if (row) row.style.display = 'none';
        } else {
            alert(d.error || 'Action failed');
        }
    }).catch(function() { alert('Network error'); });
}
function filterCreators() {
    var st = document.getElementById('cr-filter-state').value;
    var rows = document.querySelectorAll('#creators-table tr[data-state]');
    rows.forEach(function(row) {
        row.style.display = (!st || row.dataset.state === st) ? '' : 'none';
    });
}
function createUser(e) {
    e.preventDefault();
    var form = e.target;
    var fd = new FormData(form);
    var status = document.getElementById('create-user-status');
    fetch('/king/create-user/', { method: 'POST', body: fd, headers: {'X-CSRFToken': getCookie('csrftoken')} })
        .then(function(r) { return r.json(); }).then(function(d) {
            if (d.success) {
                status.textContent = 'Created ' + d.username;
                status.style.color = '#4caf7d';
                form.reset();
            } else {
                status.textContent = d.error;
                status.style.color = '#e74c3c';
            }
        }).catch(function() { status.textContent = 'Network error'; status.style.color = '#e74c3c'; });
    return false;
}

/* ── Leverage Issue CRUD ── */
function saveLeverageIssue() {
    var status = document.getElementById('li-status');
    var name = document.getElementById('li-name').value.trim();
    if (!name) { status.textContent = 'Name required'; status.style.color = '#e74c3c'; return; }
    var fd = new FormData();
    var pk = document.getElementById('li-pk').value;
    if (pk) fd.append('pk', pk);
    fd.append('name', name);
    fd.append('bubble_label', document.getElementById('li-label').value.trim());
    fd.append('bubble_color', document.getElementById('li-color').value);
    fd.append('tagline', document.getElementById('li-tagline').value.trim());
    fd.append('sort_order', document.getElementById('li-sort').value || '0');
    fetch('/king/leverage-issue/save/', { method: 'POST', body: fd, headers: {'X-CSRFToken': getCookie('csrftoken')} })
    .then(function(r) { return r.json(); }).then(function(d) {
        if (d.success) { status.textContent = 'Saved'; status.style.color = '#4caf7d'; setTimeout(function() { location.reload(); }, 600); }
        else { status.textContent = d.error || 'Failed'; status.style.color = '#e74c3c'; }
    }).catch(function() { status.textContent = 'Network error'; status.style.color = '#e74c3c'; });
}
function clearLeverageIssueForm() {
    ['li-pk', 'li-name', 'li-label', 'li-tagline'].forEach(function(id) { document.getElementById(id).value = ''; });
    document.getElementById('li-color').value = '#e74c3c';
    document.getElementById('li-sort').value = '0';
    document.getElementById('li-status').textContent = '';
}
function editLeverageIssue(btn) {
    document.getElementById('li-pk').value = btn.dataset.pk;
    document.getElementById('li-name').value = btn.dataset.name;
    document.getElementById('li-label').value = btn.dataset.label;
    document.getElementById('li-color').value = btn.dataset.color;
    document.getElementById('li-tagline').value = btn.dataset.tagline;
    document.getElementById('li-sort').value = btn.dataset.sort;
}
function deleteLeverageIssue(pk, rowId) {
    if (!confirm('Remove this issue from leverage bubbles?')) return;
    fetch('/king/leverage-issue/' + pk + '/delete/', { method: 'POST', headers: {'X-CSRFToken': getCookie('csrftoken')} })
    .then(function(r) { return r.json(); }).then(function(d) {
        if (d.success) { var row = document.getElementById(rowId); if (row) row.style.display = 'none'; }
        else { alert(d.error || 'Failed'); }
    }).catch(function() { alert('Network error'); });
}

/* ── Leverage Point CRUD ── */
var _selectedIssueId = null;

function selectLeverageIssue(issueId, issueName) {
    _selectedIssueId = issueId;
    document.getElementById('lp-issue-id').value = issueId;
    document.getElementById('lp-issue-label').textContent = '— ' + issueName;
    document.getElementById('lp-select-prompt').style.display = 'none';
    document.getElementById('lp-list-area').style.display = '';
    // Highlight selected row
    document.querySelectorAll('#leverage-issues-table tr').forEach(function(r) { r.style.background = ''; });
    var row = document.getElementById('li-row-' + issueId);
    if (row) row.style.background = '#1e2230';
    loadLeveragePoints(issueId);
}
function loadLeveragePoints(issueId) {
    var area = document.getElementById('lp-list-area');
    area.innerHTML = '<div style="color:#888;font-size:0.78rem;">Loading...</div>';
    fetch('/king/leverage-points/' + issueId + '/', { headers: {'X-CSRFToken': getCookie('csrftoken')} })
    .then(function(r) { return r.json(); }).then(function(d) {
        if (!d.points || !d.points.length) {
            area.innerHTML = '<div style="color:#555;font-size:0.78rem;">No points yet. Create one above.</div>';
            return;
        }
        var html = '<table class="king-table"><tr><th>Order</th><th>Title</th><th>Type</th><th>Status</th><th>Actions</th><th>Entities</th><th></th></tr>';
        d.points.forEach(function(pt) {
            html += '<tr id="lp-row-' + pt.id + '">' +
                '<td>' + pt.sort_order + '</td>' +
                '<td style="max-width:200px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">' +
                    (pt.is_protected ? '&#128274; ' : '') + esc(pt.title) + '</td>' +
                '<td style="font-size:0.72em;">' + esc(pt.type_label) + '</td>' +
                '<td style="font-size:0.72em;color:' + (pt.status === 'approved' ? '#4caf7d' : pt.status === 'rejected' ? '#e74c3c' : '#d4a843') + ';">' + pt.status + '</td>' +
                '<td style="font-size:0.72em;color:#888;">' + pt.actions.length + '</td>' +
                '<td style="font-size:0.72em;color:#888;">' + pt.entities.length + '</td>' +
                '<td style="white-space:nowrap;">' +
                    '<button class="king-btn" style="background:#2a2d37;color:#7eb8f7;font-size:0.65rem;" data-action="edit-leverage-point"' +
                    ' data-pk="' + pt.id + '"' +
                    ' data-title="' + esc(pt.title) + '"' +
                    ' data-desc="' + esc(pt.description) + '"' +
                    ' data-type="' + pt.point_type + '"' +
                    ' data-status="' + pt.status + '"' +
                    ' data-sort="' + pt.sort_order + '"' +
                    ' data-protected="' + pt.is_protected + '"' +
                    ' data-source="' + esc(pt.source_url) + '"' +
                    ' data-actions="' + esc(JSON.stringify(pt.actions)) + '"' +
                    ' data-entities="' + esc(JSON.stringify(pt.entities)) + '"' +
                    '>Edit</button> ' +
                    '<button class="king-btn king-btn-reject" data-action="delete-leverage-point" data-pk="' + pt.id + '">&#10005;</button>' +
                '</td></tr>';
        });
        html += '</table>';
        area.innerHTML = html;
    }).catch(function() { area.innerHTML = '<div style="color:#e74c3c;font-size:0.78rem;">Error loading points.</div>'; });
}
function esc(s) {
    if (!s) return '';
    return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}
function saveLeveragePoint() {
    var status = document.getElementById('lp-status-msg');
    var issueId = document.getElementById('lp-issue-id').value;
    var title = document.getElementById('lp-title').value.trim();
    if (!issueId) { status.textContent = 'Select an issue first'; status.style.color = '#e74c3c'; return; }
    if (!title) { status.textContent = 'Title required'; status.style.color = '#e74c3c'; return; }
    var fd = new FormData();
    var pk = document.getElementById('lp-pk').value;
    if (pk) fd.append('pk', pk);
    fd.append('issue_id', issueId);
    fd.append('title', title);
    fd.append('description', document.getElementById('lp-desc').value.trim());
    fd.append('point_type', document.getElementById('lp-type').value);
    fd.append('status', document.getElementById('lp-status').value);
    fd.append('sort_order', document.getElementById('lp-sort').value || '0');
    fd.append('is_protected', document.getElementById('lp-protected').checked ? 'true' : 'false');
    fd.append('source_url', document.getElementById('lp-source').value.trim());
    fetch('/king/leverage-point/save/', { method: 'POST', body: fd, headers: {'X-CSRFToken': getCookie('csrftoken')} })
    .then(function(r) { return r.json(); }).then(function(d) {
        if (d.success) {
            status.textContent = 'Saved'; status.style.color = '#4caf7d';
            clearLeveragePointForm();
            loadLeveragePoints(issueId);
        } else { status.textContent = d.error || 'Failed'; status.style.color = '#e74c3c'; }
    }).catch(function() { status.textContent = 'Network error'; status.style.color = '#e74c3c'; });
}
function clearLeveragePointForm() {
    ['lp-pk', 'lp-title', 'lp-desc', 'lp-source'].forEach(function(id) { document.getElementById(id).value = ''; });
    document.getElementById('lp-type').value = 'legal';
    document.getElementById('lp-status').value = 'approved';
    document.getElementById('lp-sort').value = '0';
    document.getElementById('lp-protected').checked = false;
    document.getElementById('lp-status-msg').textContent = '';
    document.getElementById('lp-sub-forms').style.display = 'none';
}
function editLeveragePoint(btn) {
    document.getElementById('lp-pk').value = btn.dataset.pk;
    document.getElementById('lp-title').value = btn.dataset.title;
    document.getElementById('lp-desc').value = btn.dataset.desc;
    document.getElementById('lp-type').value = btn.dataset.type;
    document.getElementById('lp-status').value = btn.dataset.status;
    document.getElementById('lp-sort').value = btn.dataset.sort;
    document.getElementById('lp-protected').checked = btn.dataset.protected === 'true';
    document.getElementById('lp-source').value = btn.dataset.source;
    // Show action/entity sub-forms
    var subForms = document.getElementById('lp-sub-forms');
    subForms.style.display = '';
    document.getElementById('la-lp-id').value = btn.dataset.pk;
    document.getElementById('le-lp-id').value = btn.dataset.pk;
    document.getElementById('lp-sub-point-label').textContent = '— ' + btn.dataset.title.substring(0, 40);
    // Render existing actions + entities
    renderSubList('la-list', JSON.parse(btn.dataset.actions || '[]'), 'action');
    renderSubList('le-list', JSON.parse(btn.dataset.entities || '[]'), 'entity');
}
function renderSubList(containerId, items, type) {
    var el = document.getElementById(containerId);
    if (!items.length) { el.innerHTML = '<div style="color:#555;font-size:0.72rem;">None</div>'; return; }
    var html = '';
    items.forEach(function(item) {
        var label = type === 'action'
            ? '<span style="color:#888;font-size:0.68rem;text-transform:uppercase;margin-right:4px;">' + esc(item.type) + '</span>' + esc(item.text)
            : esc(item.name) + (item.role ? ' <span style="color:#888;">— ' + esc(item.role) + '</span>' : '');
        var deleteAction = type === 'action' ? 'delete-leverage-action' : 'delete-leverage-entity';
        html += '<div id="sub-' + type + '-' + item.id + '" style="display:flex;align-items:center;gap:4px;padding:2px 0;font-size:0.75rem;color:#ccc;">' +
            '<span style="flex:1;">' + label + '</span>' +
            '<button class="king-btn king-btn-reject" style="padding:1px 4px;font-size:0.6rem;" data-action="' + deleteAction + '" data-pk="' + item.id + '" data-row="sub-' + type + '-' + item.id + '">&#10005;</button>' +
        '</div>';
    });
    el.innerHTML = html;
}
function deleteLeveragePoint(pk) {
    if (!confirm('Delete this leverage point?')) return;
    fetch('/king/leverage-point/' + pk + '/delete/', { method: 'POST', headers: {'X-CSRFToken': getCookie('csrftoken')} })
    .then(function(r) { return r.json(); }).then(function(d) {
        if (d.success && _selectedIssueId) loadLeveragePoints(_selectedIssueId);
        else if (!d.success) alert(d.error || 'Failed');
    }).catch(function() { alert('Network error'); });
}
function deleteLeverageChild(url, rowId) {
    fetch(url, { method: 'POST', headers: {'X-CSRFToken': getCookie('csrftoken')} })
    .then(function(r) { return r.json(); }).then(function(d) {
        if (d.success) { var row = document.getElementById(rowId); if (row) row.remove(); }
        else { alert(d.error || 'Failed'); }
    }).catch(function() { alert('Network error'); });
}

/* ── Leverage Action/Entity save ── */
function saveLeverageAction() {
    var lpId = document.getElementById('la-lp-id').value;
    var text = document.getElementById('la-text').value.trim();
    if (!lpId || !text) return;
    var fd = new FormData();
    var pk = document.getElementById('la-pk').value;
    if (pk) fd.append('pk', pk);
    fd.append('leverage_point_id', lpId);
    fd.append('action_text', text);
    fd.append('action_type', document.getElementById('la-type').value);
    fd.append('target_url', document.getElementById('la-url').value.trim());
    fd.append('sort_order', document.getElementById('la-sort').value || '0');
    fetch('/king/leverage-action/save/', { method: 'POST', body: fd, headers: {'X-CSRFToken': getCookie('csrftoken')} })
    .then(function(r) { return r.json(); }).then(function(d) {
        if (d.success) {
            document.getElementById('la-text').value = '';
            document.getElementById('la-url').value = '';
            document.getElementById('la-pk').value = '';
            // Refresh the points list to get updated data
            if (_selectedIssueId) loadLeveragePoints(_selectedIssueId);
        } else { alert(d.error || 'Failed'); }
    }).catch(function() { alert('Network error'); });
}
function saveLeverageEntity() {
    var lpId = document.getElementById('le-lp-id').value;
    var name = document.getElementById('le-name').value.trim();
    if (!lpId || !name) return;
    var fd = new FormData();
    var pk = document.getElementById('le-pk').value;
    if (pk) fd.append('pk', pk);
    fd.append('leverage_point_id', lpId);
    fd.append('name', name);
    fd.append('role', document.getElementById('le-role').value.trim());
    fd.append('entity_type', document.getElementById('le-type').value);
    fd.append('url', document.getElementById('le-url').value.trim());
    fetch('/king/leverage-entity/save/', { method: 'POST', body: fd, headers: {'X-CSRFToken': getCookie('csrftoken')} })
    .then(function(r) { return r.json(); }).then(function(d) {
        if (d.success) {
            document.getElementById('le-name').value = '';
            document.getElementById('le-role').value = '';
            document.getElementById('le-url').value = '';
            document.getElementById('le-pk').value = '';
            if (_selectedIssueId) loadLeveragePoints(_selectedIssueId);
        } else { alert(d.error || 'Failed'); }
    }).catch(function() { alert('Network error'); });
}

/* ── State Link Dropper ── */
var _sldItems = [];
var _sldSourceUrl = '';
var _sldState = '';

function sldPreview() {
    var url = document.getElementById('sld-url').value.trim();
    var state = document.getElementById('sld-state').value;
    var status = document.getElementById('sld-status');
    if (!url || !state) { status.textContent = 'Need state + URL'; status.style.color = '#e74c3c'; return; }
    status.textContent = 'Fetching...'; status.style.color = '#d4a843';
    document.getElementById('sld-preview').style.display = 'none';
    fetch('/king/state-link-preview/', {
        method: 'POST',
        body: JSON.stringify({url: url, state: state}),
        headers: {'X-CSRFToken': getCookie('csrftoken'), 'Content-Type': 'application/json'},
    }).then(function(r) { return r.json(); }).then(function(d) {
        if (!d.success) { status.textContent = d.error || 'Failed'; status.style.color = '#e74c3c'; return; }
        _sldItems = d.items;
        _sldSourceUrl = d.source_url;
        _sldState = d.state;
        status.textContent = d.items.length + ' items found'; status.style.color = '#4caf7d';
        var container = document.getElementById('sld-items');
        container.innerHTML = '';
        d.items.forEach(function(item, i) {
            var div = document.createElement('div');
            div.style.cssText = 'padding:4px 0;border-bottom:1px solid #333;font-size:0.78rem;display:flex;gap:6px;align-items:flex-start;';
            var catLabel = item.category === 'election' ? '<span style="color:#e74c3c;font-size:0.65rem;text-transform:uppercase;">election</span>' :
                           '<span style="color:#9b59b6;font-size:0.65rem;text-transform:uppercase;">info</span>';
            div.innerHTML = '<label style="display:flex;gap:4px;cursor:pointer;flex:1;color:#ccc;">' +
                '<input type="checkbox" checked data-sld-idx="' + i + '" style="margin-top:2px;">' +
                '<span>' + catLabel + ' <strong>' + esc(item.title) + '</strong>' +
                (item.date ? ' <span style="color:#888;">(' + item.date + ')</span>' : '') +
                '<br><span style="color:#9ca3af;font-size:0.72rem;">' + esc(item.description) + '</span></span></label>';
            container.appendChild(div);
        });
        document.getElementById('sld-preview').style.display = '';
    }).catch(function() { status.textContent = 'Network error'; status.style.color = '#e74c3c'; });
}

function sldPost() {
    var status = document.getElementById('sld-post-status');
    var categoryOverride = document.getElementById('sld-category').value;
    var selectedItems = [];
    document.querySelectorAll('[data-sld-idx]').forEach(function(cb) {
        if (cb.checked) selectedItems.push(_sldItems[parseInt(cb.dataset.sldIdx)]);
    });
    if (!selectedItems.length) { status.textContent = 'No items selected'; status.style.color = '#e74c3c'; return; }
    if (!confirm('Post ' + selectedItems.length + ' items to ALL counties in ' + _sldState + '?')) return;
    status.textContent = 'Posting...'; status.style.color = '#d4a843';
    fetch('/king/state-link-post/', {
        method: 'POST',
        body: JSON.stringify({state: _sldState, items: selectedItems, source_url: _sldSourceUrl, category: categoryOverride}),
        headers: {'X-CSRFToken': getCookie('csrftoken'), 'Content-Type': 'application/json'},
    }).then(function(r) { return r.json(); }).then(function(d) {
        if (d.success) { status.textContent = d.message; status.style.color = '#4caf7d'; }
        else { status.textContent = d.error || 'Failed'; status.style.color = '#e74c3c'; }
    }).catch(function() { status.textContent = 'Network error'; status.style.color = '#e74c3c'; });
}

/* ── Candidate Watchlist ── */
function saveWatchlist() {
    var status = document.getElementById('cw-status');
    var name = document.getElementById('cw-name').value.trim();
    var state = document.getElementById('cw-state').value.trim().toUpperCase();
    if (!name || !state) { status.textContent='Name + State required'; status.style.color='#e74c3c'; return; }
    var pk = document.getElementById('cw-pk').value;
    var payload = {
        candidate_name: name, state: state,
        county: document.getElementById('cw-county').value.trim(),
        office_sought: document.getElementById('cw-office').value.trim(),
        facebook: document.getElementById('cw-facebook').value.trim(),
        instagram: document.getElementById('cw-instagram').value.trim(),
        twitter: document.getElementById('cw-twitter').value.trim(),
        tiktok: document.getElementById('cw-tiktok').value.trim(),
        youtube: document.getElementById('cw-youtube').value.trim(),
        notes: document.getElementById('cw-notes').value.trim(),
    };
    if (pk) payload.id = parseInt(pk);
    var url = pk ? '/king/watchlist/save/' : '/king/watchlist/';
    fetch(url, {
        method: 'POST',
        body: JSON.stringify(payload),
        headers: {'X-CSRFToken': getCookie('csrftoken'), 'Content-Type': 'application/json'},
    }).then(function(r){return r.json();}).then(function(d){
        if (d.success) { status.textContent='Saved'; status.style.color='#4caf7d'; setTimeout(function(){location.reload();},800); }
        else { status.textContent=d.error||'Failed'; status.style.color='#e74c3c'; }
    }).catch(function(){status.textContent='Network error';status.style.color='#e74c3c';});
}
function editWatchlist(btn) {
    document.getElementById('cw-pk').value = btn.dataset.pk;
    document.getElementById('cw-name').value = btn.dataset.name;
    document.getElementById('cw-state').value = btn.dataset.state;
    document.getElementById('cw-county').value = btn.dataset.county;
    document.getElementById('cw-office').value = btn.dataset.office;
    document.getElementById('cw-facebook').value = btn.dataset.facebook;
    document.getElementById('cw-instagram').value = btn.dataset.instagram;
    document.getElementById('cw-twitter').value = btn.dataset.twitter;
    document.getElementById('cw-tiktok').value = btn.dataset.tiktok;
    document.getElementById('cw-youtube').value = btn.dataset.youtube;
    document.getElementById('cw-notes').value = btn.dataset.notes;
    document.getElementById('cw-name').focus();
}
function clearWatchlistForm() {
    ['cw-pk','cw-name','cw-state','cw-county','cw-office','cw-facebook','cw-instagram','cw-twitter','cw-tiktok','cw-youtube','cw-notes'].forEach(function(id){document.getElementById(id).value='';});
    document.getElementById('cw-status').textContent='';
}
function watchlistSetStatus(pk, newStatus, rowId) {
    fetch('/king/watchlist/save/', {
        method: 'POST',
        body: JSON.stringify({id: pk, status: newStatus}),
        headers: {'X-CSRFToken': getCookie('csrftoken'), 'Content-Type': 'application/json'},
    }).then(function(r){return r.json();}).then(function(d){
        if (d.success) location.reload();
        else alert(d.error||'Failed');
    }).catch(function(){alert('Network error');});
}
function deleteWatchlist(pk, rowId) {
    if (!confirm('Remove this candidate from the watchlist?')) return;
    fetch('/king/watchlist/' + pk + '/delete/', {method:'POST', headers:{'X-CSRFToken':getCookie('csrftoken')}})
    .then(function(r){return r.json();}).then(function(d){
        if (d.success) { var row = document.getElementById(rowId); if (row) row.style.display='none'; }
        else alert(d.error||'Failed');
    }).catch(function(){alert('Network error');});
}

/* ── Tab switching ── */
function switchKingTab(name) {
    document.querySelectorAll('.king-tab-content').forEach(function(el) {
        el.style.display = el.dataset.tab === name ? '' : 'none';
    });
    document.querySelectorAll('.king-tab-btn').forEach(function(btn) {
        btn.classList.toggle('active', btn.dataset.tab === name);
    });
    localStorage.setItem('kingTab', name);
}

/* ── Delegated listeners for king.html ── */
(function() {
    var ids = {
        'save-featured-video-btn': function() { saveFeaturedVideo(); },
        'save-state-video-btn': function() { saveStateVideo(); },
        'bulk-state-video-btn': function() { bulkStateVideo(); },
        'save-creator-btn': function() { saveCreator(); },
        'clear-creator-btn': function() { clearCreatorForm(); },
        'load-more-evidence': function() { loadMoreEvidence(); },
        'save-leverage-issue-btn': function() { saveLeverageIssue(); },
        'clear-leverage-issue-btn': function() { clearLeverageIssueForm(); },
        'save-leverage-point-btn': function() { saveLeveragePoint(); },
        'clear-leverage-point-btn': function() { clearLeveragePointForm(); },
        'save-leverage-action-btn': function() { saveLeverageAction(); },
        'save-leverage-entity-btn': function() { saveLeverageEntity(); },
        'sld-preview-btn': function() { sldPreview(); },
        'sld-post-btn': function() { sldPost(); },
        'sld-check-all': function() { document.querySelectorAll('[data-sld-idx]').forEach(function(cb) { cb.checked = true; }); },
        'sld-uncheck-all': function() { document.querySelectorAll('[data-sld-idx]').forEach(function(cb) { cb.checked = false; }); },
        'save-watchlist-btn': function() { saveWatchlist(); },
        'clear-watchlist-btn': function() { clearWatchlistForm(); },
    };
    Object.keys(ids).forEach(function(id) {
        var el = document.getElementById(id);
        if (el) el.addEventListener('click', ids[id]);
    });
    // Creator filter
    var crFilter = document.getElementById('cr-filter-state');
    if (crFilter) crFilter.addEventListener('change', function() { filterCreators(); });
    // Create user form
    var cuForm = document.getElementById('create-user-form');
    if (cuForm) cuForm.addEventListener('submit', function(e) { createUser(e); });
    // Delegated clicks for dynamic rows
    document.addEventListener('click', function(e) {
        var btn = e.target.closest('[data-action]');
        if (!btn) return;
        var action = btn.dataset.action;
        if (action === 'king-action') {
            kingAction(btn.dataset.url, btn.dataset.row, btn.dataset.showYt);
        } else if (action === 'delete-sv') {
            deleteStateVideo(parseInt(btn.dataset.pk), btn.dataset.row);
        } else if (action === 'edit-creator') {
            editCreator(parseInt(btn.dataset.pk), btn.dataset.name, btn.dataset.state,
                btn.dataset.platform, btn.dataset.tiktok, btn.dataset.youtube,
                btn.dataset.instagram, btn.dataset.followers, btn.dataset.email,
                btn.dataset.official, btn.dataset.desc);
        } else if (action === 'delete-creator') {
            deleteCreator(parseInt(btn.dataset.pk), btn.dataset.row);
        } else if (action === 'leverage-review') {
            leverageReview(parseInt(btn.dataset.pk), btn.dataset.verdict, btn.dataset.row);
        } else if (action === 'edit-leverage-issue') {
            editLeverageIssue(btn);
        } else if (action === 'select-leverage-issue') {
            selectLeverageIssue(parseInt(btn.dataset.pk), btn.dataset.name);
            editLeverageIssue(btn);
        } else if (action === 'delete-leverage-issue') {
            deleteLeverageIssue(parseInt(btn.dataset.pk), btn.dataset.row);
        } else if (action === 'edit-leverage-point') {
            editLeveragePoint(btn);
        } else if (action === 'delete-leverage-point') {
            deleteLeveragePoint(parseInt(btn.dataset.pk));
        } else if (action === 'delete-leverage-action') {
            deleteLeverageChild('/king/leverage-action/' + btn.dataset.pk + '/delete/', btn.dataset.row);
        } else if (action === 'delete-leverage-entity') {
            deleteLeverageChild('/king/leverage-entity/' + btn.dataset.pk + '/delete/', btn.dataset.row);
        } else if (action === 'edit-watchlist') {
            editWatchlist(btn);
        } else if (action === 'pause-watchlist') {
            watchlistSetStatus(parseInt(btn.dataset.pk), 'paused', btn.dataset.row);
        } else if (action === 'resume-watchlist') {
            watchlistSetStatus(parseInt(btn.dataset.pk), 'active', btn.dataset.row);
        } else if (action === 'delete-watchlist') {
            deleteWatchlist(parseInt(btn.dataset.pk), btn.dataset.row);
        } else if (action === 'delete-cal-batch') {
            var count = btn.closest('tr').querySelector('td:nth-child(4)').textContent.trim();
            if (!confirm('Delete ' + count + ' calendar events from this import batch?')) return;
            var fd = new FormData();
            fd.append('source_url', btn.dataset.sourceUrl);
            fd.append('import_date', btn.dataset.importDate);
            fetch('/king/delete-calendar-batch/', {method:'POST', body:fd, headers:{'X-CSRFToken':getCookie('csrftoken')}})
            .then(function(r){return r.json();}).then(function(d){
                if (d.success) {
                    var row = document.getElementById(btn.dataset.row);
                    if (row) row.style.display = 'none';
                    btn.textContent = 'Deleted ' + d.deleted;
                } else { alert(d.error || 'Delete failed'); }
            }).catch(function(){alert('Network error');});
        }
    });
    // Editor level selects
    document.addEventListener('change', function(e) {
        var sel = e.target.closest('[data-action="set-editor-level"]');
        if (sel) setEditorLevel(parseInt(sel.dataset.profilePk), sel.value, sel);
    });
    // Tab switching
    document.addEventListener('click', function(e) {
        var btn = e.target.closest('.king-tab-btn');
        if (btn) switchKingTab(btn.dataset.tab);
    });
    // Restore last tab from localStorage
    var savedTab = localStorage.getItem('kingTab');
    if (savedTab && document.querySelector('.king-tab-content[data-tab="' + savedTab + '"]')) {
        switchKingTab(savedTab);
    }
})();
