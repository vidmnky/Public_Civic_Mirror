var _cfg = JSON.parse(document.getElementById('state-config').textContent);
var panelOfficialPk = null;
var _isStaff = _cfg.isStaff;
var _editorLevel = _cfg.editorLevel;
var _isAuthenticated = _cfg.isAuthenticated || false;
var _verdictView = _cfg.verdictView || 'editorial';
var _cachedEvidence = [];
var _myReps = _cfg.reps;
var _issueMode = false;
var _activeIssueId = null;
var _activeIssueParentId = null;
var _issueBills = [];
var _stateCode = _cfg.stateCode;
var _currentPanelTab = 'evidence';
var researchCurrentArticle = null;
var _lastArticles = [];
var _fetchPollTimer = null;
var lastSubmittedMediaPk = null;
var _cachedBills = null;
var cachedResearchSelection = '';
var _currentBillContext = null;
var _rulingsFilterCat = 'all';
var VERDICT_STYLE = {
    'bad':          { label: 'Bad',          color: '#e74c3c' },
    'questionable': { label: 'Questionable', color: '#f39c12' },
    'positive':     { label: 'Good',         color: '#4caf7d' },
    'neutral':      { label: 'Neutral',      color: '#7eb8f7' },
    'unrated':      { label: 'On Record',    color: '#888'    },
};
var CYCLE_ORDER = ['positive', 'bad', 'neutral', 'questionable'];
var factoidCycleState = {};

function updateBillSummaries() {
    if (_issueMode && _issueBills.length) renderIssueBills(_issueBills);
}

function ytEmbedUrl(url) {
    if (!url) return null;
    var m = url.match(/(?:youtube\.com\/watch\?v=|youtu\.be\/|youtube\.com\/shorts\/)([a-zA-Z0-9_-]{11})/);
    if (!m) return null;
    var vid = m[1];
    var t = url.match(/[?&]t=(\d+)/);
    return 'https://www.youtube-nocookie.com/embed/' + vid + (t ? '?start=' + t[1] : '');
}
function tiktokEmbedId(url) {
    if (!url) return null;
    var m = url.match(/tiktok\.com\/@[^/]+\/video\/(\d+)/);
    return m ? m[1] : null;
}
function fbVideoUrl(url) {
    if (!url) return null;
    if (!/facebook\.com\/(reel|watch|.*\/videos\/)/.test(url)) return null;
    return 'https://www.facebook.com/plugins/video.php?href=' + encodeURIComponent(url) + '&show_text=false';
}
function igEmbedUrl(url) {
    if (!url) return null;
    var m = url.match(/instagram\.com\/(reel|p|tv)\/([A-Za-z0-9_-]+)/);
    if (!m) return null;
    return 'https://www.instagram.com/' + m[1] + '/' + m[2] + '/embed/';
}
function videoEmbedHtml(url, width, height) {
    var ytSrc = ytEmbedUrl(url);
    if (ytSrc) {
        return '<div style="margin-top:6px;border-radius:4px;overflow:hidden;background:#000;"><iframe width="' + width + '" height="' + height + '" src="' + ytSrc + '" frameborder="0" allow="accelerometer;autoplay;clipboard-write;encrypted-media;gyroscope;picture-in-picture" allowfullscreen style="display:block;"></iframe></div>';
    }
    var ttId = tiktokEmbedId(url);
    if (ttId) {
        return '<div style="margin-top:6px;border-radius:4px;overflow:hidden;max-width:325px;"><iframe width="100%" height="580" src="https://www.tiktok.com/embed/' + ttId + '" frameborder="0" allowfullscreen style="display:block;border-radius:4px;"></iframe></div>';
    }
    var fbSrc = fbVideoUrl(url);
    if (fbSrc) {
        var isReel = /facebook\.com\/reel\//.test(url);
        var fbH = isReel ? 500 : height;
        return '<div style="margin-top:6px;border-radius:4px;overflow:hidden;background:#000;max-width:325px;"><iframe width="100%" height="' + fbH + '" src="' + fbSrc + '" frameborder="0" allow="autoplay;clipboard-write;encrypted-media;picture-in-picture;web-share" allowfullscreen style="display:block;border:none;"></iframe></div>';
    }
    var igSrc = igEmbedUrl(url);
    if (igSrc) {
        return '<div style="margin-top:6px;border-radius:4px;overflow:hidden;max-width:400px;"><iframe width="100%" height="500" src="' + igSrc + '" frameborder="0" allowfullscreen style="display:block;border-radius:4px;"></iframe></div>';
    }
    return '';
}
function ytEmbedHtml(url, width, height) {
    return videoEmbedHtml(url, width, height);
}

function renderEvidenceItems(items) {
    var html = '';
    items.forEach(function(item) {
        var borderColors = {positive:'#4caf7d',bad:'#e74c3c',questionable:'#f39c12',neutral:'#7eb8f7'};
        var displayV = (_verdictView === 'personal' && _isAuthenticated && item.my_verdict) ? item.my_verdict : item.verdict;
        var verdictBorder = borderColors[displayV] ? 'border-left:3px solid ' + borderColors[displayV] + ';' : '';
        var crossClass = item.is_crosspost ? ' crosspost-item' : '';
        var socialClass = item.type === 'social' ? ' social-item' : '';
        html += '<div class="evidence-item' + crossClass + socialClass + '" style="position:relative;' + verdictBorder + '">';
        if (_editorLevel >= 2 || _isStaff) {
            html += '<button class="js-del-evidence" data-evid="' + item.id + '" style="position:absolute;top:4px;right:4px;background:none;border:none;color:#555;cursor:pointer;font-size:0.85em;padding:2px 5px;" title="Delete evidence">&times;</button>';
        }
        if (item.is_crosspost && item.primary_official_name) {
            html += '<div class="crosspost-label">crosspost from ' + escHtml(item.primary_official_name) + '</div>';
        }
        if (item.pin_order > 0) {
            html += '<span class="pinned-badge">&#x1F4CC; pinned</span>';
        }
        html += '<span class="type-tag">' + escHtml(item.type_display) + '</span>';
        if (item.type === 'social') {
            html += '<span class="social-badge">Socials</span>';
        }
        if (_verdictView === 'personal' && _isAuthenticated) {
            var verdictColors = {positive:'#4caf7d',bad:'#e74c3c',questionable:'#f39c12',neutral:'#7eb8f7'};
            var verdictLabels = {positive:'Good',bad:'Bad',questionable:'Questionable',neutral:'Neutral'};
            if (item.my_verdict) {
                html += '<span class="ev-user-verdict" data-ev-id="' + item.id + '" data-verdict="' + item.my_verdict + '" style="font-size:0.68em;font-weight:600;padding:1px 7px;border-radius:10px;margin-left:4px;background:' + verdictColors[item.my_verdict] + ';color:#12121e;cursor:pointer;border:1px dashed #fff;" title="Your rating — click to change">' + verdictLabels[item.my_verdict] + '</span>';
            } else {
                html += '<span class="ev-user-verdict" data-ev-id="' + item.id + '" data-verdict="" style="font-size:0.68em;font-weight:600;padding:1px 7px;border-radius:10px;margin-left:4px;background:#333;color:#aaa;cursor:pointer;border:1px dashed #666;" title="Click to rate">Rate</span>';
            }
        } else if (item.verdict && item.verdict !== 'unrated') {
            var verdictColors = {positive:'#4caf7d',bad:'#e74c3c',questionable:'#f39c12',neutral:'#7eb8f7'};
            var verdictLabels = {positive:'Good',bad:'Bad',questionable:'Questionable',neutral:'Neutral'};
            if (_editorLevel >= 2 || _isStaff) {
                html += '<span class="ev-verdict-toggle" data-ev-id="' + item.id + '" data-verdict="' + item.verdict + '" style="font-size:0.68em;font-weight:600;padding:1px 7px;border-radius:10px;margin-left:4px;background:' + verdictColors[item.verdict] + ';color:#12121e;cursor:pointer;" title="Click to change verdict">' + verdictLabels[item.verdict] + '</span>';
            } else {
                html += '<span style="font-size:0.68em;font-weight:600;padding:1px 7px;border-radius:10px;margin-left:4px;background:' + verdictColors[item.verdict] + ';color:#12121e;">' + verdictLabels[item.verdict] + '</span>';
            }
        }
        if (item.type === 'budget') {
            html += '<div style="color:#7eb8f7;font-weight:600;font-size:0.85em;">&#128202; ' + escHtml(item.title) + '</div>';
            if (item.content_text) {
                html += '<div style="color:#b8b8b8;font-size:0.92em;margin-top:5px;line-height:1.6;white-space:pre-line;font-family:monospace;background:#151520;padding:10px;border-radius:4px;border-left:3px solid #7eb8f7;max-height:260px;overflow-y:auto;">' + escHtml(item.content_text) + '</div>';
            }
        } else if (item.external_url) {
            html += '<span class="ev-title"><a href="' + escHtml(item.external_url) + '" target="_blank">' + escHtml(item.title) + '</a></span>';
        } else {
            html += '<span class="ev-title">' + escHtml(item.title) + '</span>';
        }
        var vidUrl = item.external_url || item.source_url || '';
        var embedHtml = videoEmbedHtml(vidUrl, '100%', 220);
        if (embedHtml) {
            html += embedHtml;
        }
        if (item.file) {
            html += '<div style="margin:6px 0;"><img src="' + escHtml(item.file) + '" class="js-lightbox-img" style="max-width:100%;max-height:300px;border-radius:4px;cursor:pointer;" /></div>';
        }
        if (item.type !== 'budget' && item.content_text) {
            var fullText = item.content_text;
            if (fullText.length > 200) {
                var eid = 'ev-text-' + item.id;
                html += '<div class="ev-text" id="' + eid + '" data-full="' + escHtml(fullText).replace(/"/g, '&quot;') + '">' + escHtml(fullText.slice(0,200)) + '&hellip; <a href="#" class="js-ev-show-more" style="color:#7eb8f7;font-size:0.85em;">Show more</a></div>';
            } else {
                html += '<div class="ev-text">' + escHtml(fullText) + '</div>';
            }
        }
        // Source link — show channel/source link only if not already embedded as video
        var linkUrl = item.source_url || item.external_url || '';
        if (linkUrl && !videoEmbedHtml(linkUrl, 1, 1)) {
            html += '<div style="margin-top:4px;"><a href="' + escHtml(linkUrl) + '" target="_blank" rel="noopener" style="color:#7eb8f7;font-size:0.78em;">View source &rarr;</a></div>';
        }
        html += '<div class="ev-date">';
        if (item.source_name) html += escHtml(item.source_name) + ' &middot; ';
        html += new Date(item.created_at).toLocaleDateString();
        html += '</div></div>';
    });
    return html;
}

function toggleEvidenceVerdict(el) {
    var evId = el.dataset.evId;
    var current = el.dataset.verdict;
    var verdicts = ['positive', 'bad', 'questionable', 'neutral'];
    var colors = {positive:'#4caf7d',bad:'#e74c3c',questionable:'#f39c12',neutral:'#7eb8f7'};
    var labels = {positive:'Good',bad:'Bad',questionable:'Questionable',neutral:'Neutral'};

    // Build picker dropdown
    var existing = document.getElementById('ev-verdict-picker');
    if (existing) existing.remove();

    var picker = document.createElement('div');
    picker.id = 'ev-verdict-picker';
    picker.style.cssText = 'position:absolute;z-index:999;background:#1a1d27;border:1px solid #444;border-radius:6px;padding:4px;display:flex;gap:3px;box-shadow:0 4px 12px rgba(0,0,0,0.5);';

    verdicts.forEach(function(v) {
        var btn = document.createElement('span');
        btn.textContent = labels[v];
        btn.style.cssText = 'font-size:0.68em;font-weight:600;padding:2px 8px;border-radius:10px;cursor:pointer;background:' + colors[v] + ';color:#12121e;' + (v === current ? 'outline:2px solid #fff;' : '');
        btn.onclick = function(e) {
            e.stopPropagation();
            picker.remove();
            var fd = new FormData();
            fd.append('verdict', v);
            fetch('/api/evidence-verdict/' + evId + '/', {
                method: 'POST', body: fd,
                headers: {'X-CSRFToken': getCookie('csrftoken')}
            }).then(function(r) { return r.json(); }).then(function(d) {
                if (d.success) {
                    el.textContent = labels[v];
                    el.style.background = colors[v];
                    el.dataset.verdict = v;
                    // Update border color on the evidence item
                    var item = el.closest('.evidence-item');
                    if (item) item.style.borderLeft = '3px solid ' + colors[v];
                }
            });
        };
        picker.appendChild(btn);
    });

    el.style.position = 'relative';
    el.parentElement.style.position = 'relative';
    el.parentElement.appendChild(picker);
    picker.style.top = (el.offsetTop + el.offsetHeight + 4) + 'px';
    picker.style.left = el.offsetLeft + 'px';

    // Close on click outside
    setTimeout(function() {
        document.addEventListener('click', function closePicker(e) {
            if (!picker.contains(e.target) && e.target !== el) {
                picker.remove();
                document.removeEventListener('click', closePicker);
            }
        });
    }, 10);
}

function toggleUserVerdict(el) {
    var evId = el.dataset.evId;
    var current = el.dataset.verdict;
    var verdicts = ['positive', 'bad', 'questionable', 'neutral'];
    var colors = {positive:'#4caf7d',bad:'#e74c3c',questionable:'#f39c12',neutral:'#7eb8f7'};
    var labels = {positive:'Good',bad:'Bad',questionable:'Questionable',neutral:'Neutral'};
    var existing = document.getElementById('ev-verdict-picker');
    if (existing) existing.remove();
    var picker = document.createElement('div');
    picker.id = 'ev-verdict-picker';
    picker.style.cssText = 'position:absolute;z-index:999;background:#1a1d27;border:1px solid #444;border-radius:6px;padding:4px;display:flex;gap:3px;box-shadow:0 4px 12px rgba(0,0,0,0.5);';
    verdicts.forEach(function(v) {
        var btn = document.createElement('span');
        btn.textContent = labels[v];
        btn.style.cssText = 'font-size:0.68em;font-weight:600;padding:2px 8px;border-radius:10px;cursor:pointer;background:' + colors[v] + ';color:#12121e;' + (v === current ? 'outline:2px solid #fff;' : '');
        btn.addEventListener('click', function(e) {
            e.stopPropagation();
            picker.remove();
            var fd = new FormData();
            fd.append('verdict', v);
            fetch('/api/user-verdict/' + evId + '/', {
                method: 'POST', body: fd,
                headers: {'X-CSRFToken': getCookie('csrftoken')}
            }).then(function(r) { return r.json(); }).then(function(d) {
                if (d.success) {
                    el.textContent = labels[v];
                    el.style.background = colors[v];
                    el.style.border = '1px dashed #fff';
                    el.dataset.verdict = v;
                    el.title = 'Your rating — click to change';
                    var item = el.closest('.evidence-item');
                    if (item) item.style.borderLeft = '3px solid ' + colors[v];
                    // Update cache
                    for (var i = 0; i < _cachedEvidence.length; i++) {
                        if (_cachedEvidence[i].id == evId) { _cachedEvidence[i].my_verdict = v; break; }
                    }
                }
            });
        });
        picker.appendChild(btn);
    });
    // Clear button
    if (current) {
        var clearBtn = document.createElement('span');
        clearBtn.textContent = 'Clear';
        clearBtn.style.cssText = 'font-size:0.68em;font-weight:600;padding:2px 8px;border-radius:10px;cursor:pointer;background:#555;color:#ddd;';
        clearBtn.addEventListener('click', function(e) {
            e.stopPropagation();
            picker.remove();
            fetch('/api/user-verdict/' + evId + '/delete/', {
                method: 'POST',
                headers: {'X-CSRFToken': getCookie('csrftoken')}
            }).then(function(r) { return r.json(); }).then(function(d) {
                if (d.success) {
                    el.textContent = 'Rate';
                    el.style.background = '#333';
                    el.style.color = '#aaa';
                    el.style.border = '1px dashed #666';
                    el.dataset.verdict = '';
                    el.title = 'Click to rate';
                    var item = el.closest('.evidence-item');
                    if (item) item.style.borderLeft = '';
                    for (var i = 0; i < _cachedEvidence.length; i++) {
                        if (_cachedEvidence[i].id == evId) { _cachedEvidence[i].my_verdict = null; break; }
                    }
                }
            });
        });
        picker.appendChild(clearBtn);
    }
    el.style.position = 'relative';
    el.parentElement.style.position = 'relative';
    el.parentElement.appendChild(picker);
    picker.style.top = (el.offsetTop + el.offsetHeight + 4) + 'px';
    picker.style.left = el.offsetLeft + 'px';
    setTimeout(function() {
        document.addEventListener('click', function closePicker(e) {
            if (!picker.contains(e.target) && e.target !== el) {
                picker.remove();
                document.removeEventListener('click', closePicker);
            }
        });
    }, 10);
}

function switchVerdictView(view) {
    _verdictView = view;
    // Update toggle button styles
    document.querySelectorAll('.js-verdict-view-btn').forEach(function(btn) {
        if (btn.dataset.view === view) {
            btn.style.borderColor = '#7eb8f7';
            btn.style.color = '#7eb8f7';
        } else {
            btn.style.borderColor = '#444';
            btn.style.color = '#aaa';
        }
    });
    // Re-render from cache
    if (_cachedEvidence.length > 0) {
        document.getElementById('panel-items').innerHTML = renderEvidenceItems(_cachedEvidence);
        var showSoc = document.getElementById('show-socials');
        if (showSoc && !showSoc.checked) {
            document.querySelectorAll('.social-item').forEach(function(el) { el.style.display = 'none'; });
        }
        var showCross = document.getElementById('show-crossposts');
        if (showCross && !showCross.checked) {
            document.querySelectorAll('.crosspost-item').forEach(function(el) { el.style.display = 'none'; });
        }
    }
}

function openPanel(pk) {
    // Exit issue mode if active
    if (_issueMode) {
        _issueMode = false;
        _activeIssueId = null;
        _activeIssueParentId = null;
        document.getElementById('issue-mode').style.display = 'none';
        document.getElementById('panel-header').style.display = '';
    }
    var panelAlreadyOpen = panelOfficialPk !== null;
    panelOfficialPk = pk;
    _cachedBills = null;
    _lastArticles = [];
    researchCurrentArticle = null;
    if (_fetchPollTimer) { clearTimeout(_fetchPollTimer); _fetchPollTimer = null; }
    var surface = document.getElementById('state-surface');
    surface.classList.add('panel-open');

    // Highlight active row
    document.querySelectorAll('.county-row').forEach(function(r) { r.classList.remove('active-evidence'); });
    var row = document.querySelector('.county-row[data-official-pk="'+pk+'"]');
    if (row) row.classList.add('active-evidence');

    // Reset tabs
    var biBtn = document.getElementById('tab-bills-btn');
    if (biBtn) biBtn.style.display = 'none';
    var bl = document.getElementById('bills-list');
    if (bl) bl.dataset.loaded = '';
    var rl = document.getElementById('research-list');
    if (rl) rl.dataset.loaded = '';
    var rq = document.getElementById('research-query');
    if (rq) rq.value = '';
    document.getElementById('bills-viewer').innerHTML = '<div style="color:#444;">Select a bill to view details.</div>';
    switchPanelTab(panelAlreadyOpen ? _currentPanelTab : 'evidence');

    // Show loading
    document.getElementById('panel-items').innerHTML = '<div class="empty-panel-msg">Loading...</div>';
    document.getElementById('panel-name').textContent = 'Loading...';
    document.getElementById('panel-office').textContent = '';
    document.getElementById('panel-district').textContent = '';
    document.getElementById('panel-contact').innerHTML = '';
    document.getElementById('panel-photo-container').innerHTML = '';
    var ct = document.getElementById('crosspost-toggle');
    if (ct) ct.style.display = 'none';
    var st = document.getElementById('socials-toggle');
    if (st) st.style.display = 'none';

    // Fetch official profile
    fetch('/official/' + pk + '/json/')
        .then(function(r) { return r.json(); })
        .then(function(data) {
            if (panelOfficialPk !== pk) return;
            var fullName = data.first_name + (data.middle_name ? ' ' + data.middle_name : '') +
                ' ' + data.last_name + (data.suffix ? ' ' + data.suffix : '');
            document.getElementById('panel-name').innerHTML =
                '<a href="/official/' + pk + '/" style="color:inherit;text-decoration:none;" title="View profile">' + escHtml(fullName) + '</a>';
            document.getElementById('panel-office').textContent = data.office;
            document.getElementById('panel-district').textContent = data.district;

            var photoHtml;
            if (data.photo) {
                photoHtml = '<img src="' + data.photo + '" class="panel-photo">';
            } else {
                var initials = (data.first_name[0] || '') + (data.last_name[0] || '');
                photoHtml = '<div class="panel-photo-placeholder">' + initials + '</div>';
            }
            document.getElementById('panel-photo-container').innerHTML = photoHtml;

            var pills = [];
            if (data.phone) pills.push('<a href="tel:' + data.phone + '">' + data.phone + '</a>');
            if (data.email) pills.push('<a href="mailto:' + data.email + '">' + data.email + '</a>');
            if (data.website) pills.push('<a href="' + data.website + '" target="_blank">Website</a>');
            if (data.party_display && data.party_display !== 'Unknown') pills.push('<span>' + data.party_display + '</span>');
            // Store official data for right-click edit
            window._panelContactData = { pk: data.id, email: data.email, phone: data.phone, website: data.website };
            document.getElementById('panel-contact').innerHTML = pills.join('');
        });

    // Fetch evidence
    fetch('/evidence/' + pk + '/')
        .then(function(r) {
            if (!r.ok) throw new Error('HTTP ' + r.status);
            return r.json();
        })
        .then(function(data) {
            if (panelOfficialPk !== pk) return;
            var items = data.evidence || [];
            _cachedEvidence = items;
            // Show/hide verdict view toggle
            var vvt = document.getElementById('verdict-view-toggle');
            if (vvt) vvt.style.display = _isAuthenticated ? '' : 'none';
            if (items.length === 0) {
                document.getElementById('panel-items').innerHTML =
                    '<div class="empty-panel-msg">No evidence uploaded yet.</div>';
                return;
            }
            document.getElementById('panel-items').innerHTML = renderEvidenceItems(items);
            var hasCrossposts = items.some(function(i) { return i.is_crosspost; });
            var toggle = document.getElementById('crosspost-toggle');
            if (toggle) {
                toggle.style.display = hasCrossposts ? 'inline' : 'none';
                document.getElementById('show-crossposts').checked = true;
            }
            var hasSocials = items.some(function(i) { return i.type === 'social'; });
            var socToggle = document.getElementById('socials-toggle');
            if (socToggle) {
                socToggle.style.display = hasSocials ? 'inline' : 'none';
                document.getElementById('show-socials').checked = false;
            }
            document.querySelectorAll('.social-item').forEach(function(el) { el.style.display = 'none'; });
        })
        .catch(function(err) {
            console.error('Evidence fetch failed:', err);
            if (panelOfficialPk === pk) {
                document.getElementById('panel-items').innerHTML =
                    '<div class="empty-panel-msg">Failed to load evidence. Try again.</div>';
            }
        });

    // Pre-fetch bills in background — show/hide Bills tab
    fetch('/official/' + pk + '/bills/')
        .then(function(r) { return r.json(); })
        .then(function(data) {
            if (panelOfficialPk !== pk) return;
            _cachedBills = data.bills || [];
            var biBtn2 = document.getElementById('tab-bills-btn');
            if (biBtn2) biBtn2.style.display = _cachedBills.length ? '' : 'none';
        }).catch(function() {});

    // Pre-fetch rulings in background — show/hide Rulings tab
    window._cachedRulings = [];
    window._rulingsLoaded = false;
    var ruBtn2 = document.getElementById('tab-rulings-btn');
    if (ruBtn2) ruBtn2.style.display = 'none';
    fetch('/official/' + pk + '/rulings/')
        .then(function(r) { return r.json(); })
        .then(function(data) {
            if (panelOfficialPk !== pk) return;
            window._cachedRulings = data.items || [];
            if (ruBtn2) ruBtn2.style.display = window._cachedRulings.length ? '' : 'none';
        }).catch(function() {});
}

function closePanel() {
    panelOfficialPk = null;
    document.getElementById('state-surface').classList.remove('panel-open');
    document.querySelectorAll('.county-row').forEach(function(r) { r.classList.remove('active-evidence'); });
    document.body.style.overflow = '';
}

// Mobile overlay: lock scroll + pushState for back button
var _origOpenPanel = openPanel;
openPanel = function(pk) {
    _origOpenPanel(pk);
    if (window.innerWidth <= 768) {
        document.body.style.overflow = 'hidden';
        history.pushState({ panel: true }, '');
    }
};
window.addEventListener('popstate', function(e) {
    if (panelOfficialPk) { closePanel(); }
    if (_issueMode) { exitIssueMode(); }
});

// ============================================================
// PANEL TAB SWITCHING + RESEARCH/BILLS/RULINGS
// ============================================================

function switchPanelTab(tab) {
    _currentPanelTab = tab;
    var evMode = document.getElementById('evidence-mode');
    var reMode = document.getElementById('research-mode');
    var biMode = document.getElementById('bills-mode');
    var ruMode = document.getElementById('rulings-mode');
    var evBtn = document.getElementById('tab-evidence-btn');
    var reBtn = document.getElementById('tab-research-btn');
    var biBtn = document.getElementById('tab-bills-btn');
    var ruBtn = document.getElementById('tab-rulings-btn');

    evMode.style.display = 'none';
    if (reMode) reMode.style.display = 'none';
    if (biMode) biMode.style.display = 'none';
    if (ruMode) ruMode.style.display = 'none';
    [evBtn, reBtn, biBtn, ruBtn].forEach(function(b) { if (b) { b.style.color = '#aaa'; b.style.borderColor = '#444'; b.classList.remove('panel-tab-active'); } });

    if (tab === 'bills') {
        if (biMode) biMode.style.display = 'flex';
        if (biBtn) { biBtn.style.color = '#9b59b6'; biBtn.style.borderColor = '#9b59b6'; biBtn.classList.add('panel-tab-active'); }
        var bl = document.getElementById('bills-list');
        if (panelOfficialPk && bl && !bl.dataset.loaded) loadBillsList();
    } else if (tab === 'research') {
        if (reMode) reMode.style.display = 'flex';
        if (reBtn) { reBtn.style.color = '#7eb8f7'; reBtn.style.borderColor = '#7eb8f7'; reBtn.classList.add('panel-tab-active'); }
        var rl = document.getElementById('research-list');
        if (panelOfficialPk && rl && !rl.dataset.loaded) runResearchFeed();
    } else if (tab === 'rulings') {
        if (ruMode) ruMode.style.display = 'flex';
        if (ruBtn) { ruBtn.style.color = '#d4a843'; ruBtn.style.borderColor = '#d4a843'; ruBtn.classList.add('panel-tab-active'); }
        if (panelOfficialPk && !window._rulingsLoaded) loadRulings();
    } else {
        evMode.style.display = '';
        if (evBtn) { evBtn.style.color = '#7eb8f7'; evBtn.style.borderColor = '#7eb8f7'; evBtn.classList.add('panel-tab-active'); }
    }
}

// ---- Bills tab ----

function loadBillsList() {
    var listEl = document.getElementById('bills-list');
    var statusEl = document.getElementById('bills-status');
    listEl.dataset.loaded = '1';
    if (_cachedBills) {
        renderBillsList(_cachedBills);
        if (statusEl) statusEl.textContent = _cachedBills.length + ' bill' + (_cachedBills.length !== 1 ? 's' : '');
        return;
    }
    if (statusEl) statusEl.textContent = 'Loading bills...';
    listEl.innerHTML = '<div style="color:#555;font-size:0.82em;padding:10px 14px;">Loading...</div>';
    fetch('/official/' + panelOfficialPk + '/bills/')
        .then(function(r) { return r.json(); })
        .then(function(data) {
            _cachedBills = data.bills || [];
            if (statusEl) statusEl.textContent = _cachedBills.length + ' bill' + (_cachedBills.length !== 1 ? 's' : '');
            renderBillsList(_cachedBills);
        })
        .catch(function() { if (statusEl) statusEl.textContent = 'Failed to load bills.'; });
}

function renderBillsList(bills) {
    var listEl = document.getElementById('bills-list');
    // Deduplicate display by bill_id — prefer the summarized version
    var seen = {};
    var deduped = [];
    bills.forEach(function(b) {
        var key = b.bill_id || ('pk-' + b.id);
        if (seen[key]) {
            var existing = seen[key];
            if (!existing.is_summarized && b.is_summarized) {
                deduped[deduped.indexOf(existing)] = b;
                seen[key] = b;
            }
        } else {
            seen[key] = b;
            deduped.push(b);
        }
    });
    bills = deduped;
    if (!bills.length) {
        listEl.innerHTML = '<div style="color:#555;font-size:0.82em;padding:10px 14px;">No bills found for this official.</div>';
        return;
    }
    listEl.innerHTML = '';
    bills.forEach(function(b) {
        var item = document.createElement('div');
        item.className = 'bill-list-item';
        item.dataset.billId = b.id;
        var verdictBadge = '';
        if (b.verdict && b.verdict !== 'unrated') {
            var vc = {positive:'#4caf7d',bad:'#e74c3c',questionable:'#f39c12',neutral:'#7eb8f7'};
            var vl = {positive:'Good',bad:'Bad',questionable:'Questionable',neutral:'Neutral'};
            verdictBadge = '<span style="font-size:0.68em;font-weight:600;padding:1px 6px;border-radius:10px;background:'+vc[b.verdict]+';color:#12121e;margin-left:6px;">'+vl[b.verdict]+'</span>';
        }
        var billNum = b.bill_number || '';
        var previewHtml = '';
        if (b.is_summarized && b.summary) {
            var preview = b.summary.length > 80 ? b.summary.substring(0, 80) + '...' : b.summary;
            previewHtml = '<div style="font-size:0.72em;color:#888;margin-top:2px;line-height:1.3;">' + escHtml(preview) + '</div>';
        } else {
            previewHtml = '<div style="font-size:0.72em;color:#555;margin-top:2px;font-style:italic;">Awaiting summary...</div>';
        }
        item.innerHTML =
            '<div style="font-size:0.88em;color:#e0e0e0;line-height:1.4;margin-bottom:3px;">' +
            '<span style="color:#9b59b6;font-size:0.78em;font-weight:600;margin-right:5px;">BILL</span>' +
            (billNum ? '<span style="color:#9b59b6;font-size:0.82em;margin-right:5px;">' + escHtml(billNum) + '</span>' : '') +
            escHtml(b.title) + verdictBadge + '</div>' +
            '<div style="font-size:0.75em;color:#555;">' +
            (b.role ? escHtml(b.role.replace('_',' ')) : '') +
            (b.bill_stage ? ' &middot; ' + escHtml(b.bill_stage.replace('_',' ')) : '') +
            '</div>' + previewHtml;
        item.addEventListener('click', function() {
            listEl.querySelectorAll('.bill-list-item').forEach(function(el) { el.classList.remove('active'); });
            item.classList.add('active');
            openBillViewer(b);
        });
        listEl.appendChild(item);
    });
}

function openBillViewer(bill) {
    var viewer = document.getElementById('bills-viewer');
    var linkHtml = bill.external_url ? ' &middot; <a href="'+escHtml(bill.external_url)+'" target="_blank" style="color:#7eb8f7;">full text &nearr;</a>' : '';
    var displayBillId2 = (bill.bill_id && bill.bill_id.indexOf('ocd-') !== 0) ? bill.bill_id : '';

    // Impact line
    var impactHtml = '';
    if (bill.impact_line) {
        impactHtml = '<div style="padding:6px 10px;background:#1a1a2e;border-radius:4px;font-size:0.88em;color:#e0e0e0;font-weight:600;line-height:1.4;margin-bottom:10px;border-left:3px solid #9b59b6;">' + escHtml(bill.impact_line) + '</div>';
    }

    // Summary section
    var summaryHtml = '';
    if (bill.is_summarized && bill.summary) {
        summaryHtml = '<div style="padding:8px 12px;background:#1a1a2e;border-radius:4px;font-size:0.85em;color:#bbb;line-height:1.6;border-left:2px solid #9b59b6;margin-bottom:12px;">' +
            '<div style="font-size:0.72em;color:#666;margin-bottom:4px;font-weight:600;">SUMMARY</div>' +
            escHtml(bill.summary) + '</div>';
    } else {
        summaryHtml = '<div style="padding:8px 12px;font-size:0.82em;color:#555;font-style:italic;margin-bottom:12px;">Summary pending...</div>';
    }

    // Bill contents expander (official bill abstract)
    var contentsHtml = '';
    var billDesc = bill.description || '';
    if (billDesc) {
        contentsHtml = '<div style="margin-bottom:12px;">' +
            '<div class="js-bill-toggle" style="cursor:pointer;font-size:0.78em;color:#7eb8f7;font-weight:600;padding:4px 0;user-select:none;">' +
                '<span>\u25B8</span> Show bill contents</div>' +
            '<div style="display:none;padding:8px 12px;background:#12121e;border-radius:4px;font-size:0.82em;color:#999;line-height:1.6;border:1px solid #2a2a3e;margin-top:4px;">' +
                escHtml(billDesc) + '</div>' +
            '</div>';
    }

    viewer.innerHTML =
        '<div style="margin-bottom:10px;">' +
            '<div style="margin-bottom:6px;"><span style="display:inline-block;padding:2px 7px;font-size:0.72em;font-weight:600;color:#9b59b6;border:1px solid #9b59b6;border-radius:3px;margin-right:6px;">BILL</span>' +
            (displayBillId2 ? '<span style="font-size:0.82em;color:#aaa;">' + escHtml(displayBillId2) + '</span>' : '') + '</div>' +
            '<div style="font-size:0.92em;font-weight:600;color:#e0e0e0;margin-bottom:4px;">' + escHtml(bill.title) + '</div>' +
            '<div style="font-size:0.75em;color:#666;">' +
                (bill.role ? 'Role: ' + escHtml(bill.role.replace('_',' ')) : '') +
                (bill.bill_stage ? ' &middot; Stage: ' + escHtml(bill.bill_stage.replace('_',' ')) : '') +
                (bill.bill_committee ? ' &middot; ' + escHtml(bill.bill_committee) : '') +
                linkHtml +
            '</div>' +
        '</div>' +
        impactHtml +
        summaryHtml +
        contentsHtml +
        '<div id="bill-focus-section" style="margin-bottom:12px;"><div style="color:#555;font-size:0.82em;">Loading details...</div></div>' +
        (_editorLevel >= 1 ?
        '<div id="bill-verdict-bar" style="margin-top:14px;padding-top:12px;border-top:1px solid #2a2a3e;">' +
            '<div style="font-size:0.72em;color:#666;margin-bottom:6px;">Tag this bill as:</div>' +
            '<div style="display:flex;gap:5px;flex-wrap:wrap;margin-bottom:8px;">' +
                '<button class="js-bill-verdict" data-billid="'+bill.id+'" data-verdict="positive" style="padding:4px 12px;font-size:0.88em;background:#2a2a3e;color:#4caf7d;border:1px solid #4caf7d;border-radius:3px;cursor:pointer;font-weight:600;">Good</button>' +
                '<button class="js-bill-verdict" data-billid="'+bill.id+'" data-verdict="bad" style="padding:4px 12px;font-size:0.88em;background:#2a2a3e;color:#e74c3c;border:1px solid #e74c3c;border-radius:3px;cursor:pointer;font-weight:600;">Bad</button>' +
                '<button class="js-bill-verdict" data-billid="'+bill.id+'" data-verdict="questionable" style="padding:4px 12px;font-size:0.88em;background:#2a2a3e;color:#f39c12;border:1px solid #f39c12;border-radius:3px;cursor:pointer;font-weight:600;">Questionable</button>' +
                '<button class="js-bill-verdict" data-billid="'+bill.id+'" data-verdict="neutral" style="padding:4px 12px;font-size:0.88em;background:#2a2a3e;color:#7eb8f7;border:1px solid #7eb8f7;border-radius:3px;cursor:pointer;font-weight:600;">Neutral</button>' +
            '</div>' +
            '<span id="bill-verdict-status" style="font-size:0.75em;color:#aaa;"></span>' +
        '</div>' : '');

    fetch('/api/bill-focus/?pk=' + bill.id)
        .then(function(r) { return r.json(); })
        .then(function(data) {
            var section = document.getElementById('bill-focus-section');
            if (!section) return;
            if (data.error) { section.innerHTML = ''; return; }
            var html = '';
            var vs = data.vote_summary;
            if (vs) {
                var vsColor = vs.result === 'passed' ? '#4caf7d' : (vs.result === 'stuck_in_committee' ? '#f39c12' : '#e74c3c');
                var vsLabel = vs.result === 'passed' ? 'PASSED' : (vs.result === 'stuck_in_committee' ? 'STUCK IN COMMITTEE' : 'FAILED');
                var vsDetail = '';
                if (vs.yes || vs.no) vsDetail = ' \u2014 ' + vs.yes + ' yes, ' + vs.no + ' no';
                html += '<div style="padding:6px 10px;border-left:3px solid ' + vsColor + ';background:rgba(0,0,0,0.2);border-radius:3px;margin-bottom:10px;font-size:0.85em;">' +
                    '<span style="color:' + vsColor + ';font-weight:700;">' + vsLabel + '</span>' + escHtml(vsDetail) +
                    (vs.motion ? '<div style="color:#888;font-size:0.85em;margin-top:2px;">' + escHtml(vs.motion) + '</div>' : '') +
                    (vs.date ? '<div style="color:#555;font-size:0.8em;margin-top:2px;">' + escHtml(vs.date) + '</div>' : '') +
                    '</div>';
            }
            var supporting = data.supporting || [];
            var opposing = data.opposing || [];
            var notVoting = data.not_voting || [];
            _currentBillContext = {
                billNumber: data.bill ? (data.bill.number || '') : (bill.title || ''),
                billTitle: data.bill ? (data.bill.title || '') : (bill.title || ''),
                supporting: supporting, opposing: opposing, notVoting: notVoting
            };
            if (supporting.length || opposing.length || notVoting.length) {
                html += '<div style="font-size:0.72em;color:#666;font-weight:600;text-transform:uppercase;letter-spacing:0.05em;margin-bottom:6px;">Roll Call</div>';
                if (supporting.length) {
                    var yesEmails = supporting.filter(function(v) { return v.email; }).length;
                    html += '<div style="margin-bottom:8px;"><div style="font-size:0.75em;color:#4caf7d;font-weight:600;margin-bottom:4px;">YES (' + supporting.length + ')' +
                        (yesEmails ? ' <button class="js-ask-all" data-dir="yes" style="padding:1px 7px;font-size:0.85em;background:transparent;color:#4caf7d;border:1px solid #4caf7d;border-radius:2px;cursor:pointer;">Ask all (' + yesEmails + ')</button>' : '') + '</div>';
                    supporting.forEach(function(v) { html += _renderVoteRow(v, '#4caf7d', 'yes'); });
                    html += '</div>';
                }
                if (opposing.length) {
                    var noEmails = opposing.filter(function(v) { return v.email; }).length;
                    html += '<div style="margin-bottom:8px;"><div style="font-size:0.75em;color:#e74c3c;font-weight:600;margin-bottom:4px;">NO (' + opposing.length + ')' +
                        (noEmails ? ' <button class="js-ask-all" data-dir="no" style="padding:1px 7px;font-size:0.85em;background:transparent;color:#e74c3c;border:1px solid #e74c3c;border-radius:2px;cursor:pointer;">Ask all (' + noEmails + ')</button>' : '') + '</div>';
                    opposing.forEach(function(v) { html += _renderVoteRow(v, '#e74c3c', 'no'); });
                    html += '</div>';
                }
                if (notVoting.length) {
                    var nvEmails = notVoting.filter(function(v) { return v.email; }).length;
                    html += '<div style="margin-bottom:8px;"><div style="font-size:0.75em;color:#888;font-weight:600;margin-bottom:4px;">NOT VOTING (' + notVoting.length + ')' +
                        (nvEmails ? ' <button class="js-ask-all" data-dir="not_voting" style="padding:1px 7px;font-size:0.85em;background:transparent;color:#888;border:1px solid #888;border-radius:2px;cursor:pointer;">Ask all (' + nvEmails + ')</button>' : '') + '</div>';
                    notVoting.forEach(function(v) { html += _renderVoteRow(v, '#888', 'not voting'); });
                    html += '</div>';
                }
            }
            section.innerHTML = html;
        })
        .catch(function() {
            var section = document.getElementById('bill-focus-section');
            if (section) section.innerHTML = '';
        });
}

function _renderVoteRow(v, color, direction) {
    var partyColor = {republican:'#e74c3c', democrat:'#3498db', libertarian:'#f1c40f', independent:'#95a5a6'}[v.party] || '#888';
    var partyLetter = v.party ? '<span style="color:' + partyColor + ';font-size:0.78em;margin-right:4px;">(' + v.party.charAt(0).toUpperCase() + ')</span>' : '';
    var nameHtml = v.pk ? '<span class="js-open-panel" data-pk="' + v.pk + '" style="cursor:pointer;color:#e0e0e0;">' + escHtml(v.name) + '</span>' : '<span style="color:#e0e0e0;">' + escHtml(v.name) + '</span>';
    var whyBtn = '';
    if (v.pk) {
        if (v.email) {
            whyBtn = ' <button class="js-ask-why" data-name="' + escHtml(v.name).replace(/"/g, '&quot;') + '" data-email="' + escHtml(v.email).replace(/"/g, '&quot;') + '" data-dir="' + escHtml(direction).replace(/"/g, '&quot;') + '" data-office="' + escHtml(v.office || '').replace(/"/g, '&quot;') + '" data-pk="' + v.pk + '" ' +
                'style="padding:0 5px;font-size:0.72em;background:transparent;color:' + color + ';border:1px solid ' + color + ';border-radius:2px;cursor:pointer;margin-left:6px;line-height:1.4;">Why?</button>';
        } else {
            whyBtn = ' <button class="js-open-panel" data-pk="' + v.pk + '" ' +
                'style="padding:0 5px;font-size:0.72em;background:transparent;color:' + color + ';border:1px solid ' + color + ';border-radius:2px;cursor:pointer;margin-left:6px;line-height:1.4;">Contact</button>';
        }
    }
    return '<div style="padding:2px 0;font-size:0.82em;border-left:2px solid ' + color + ';padding-left:8px;margin-bottom:2px;display:flex;align-items:center;">' +
        partyLetter + nameHtml +
        (v.office ? '<span style="color:#555;font-size:0.82em;margin-left:6px;">' + escHtml(v.office) + '</span>' : '') +
        whyBtn + '</div>';
}

function _renderSponsorRow(off, color) {
    var partyColor = {republican:'#e74c3c', democrat:'#3498db', libertarian:'#f1c40f', independent:'#95a5a6'}[off.party] || '#888';
    var partyLetter = off.party ? '<span style="color:' + partyColor + ';font-size:0.78em;margin-right:4px;">(' + off.party.charAt(0).toUpperCase() + ')</span>' : '';
    var chairBadge = off.role === 'committee_chair' ? '<span style="color:#d4a843;font-size:0.7em;font-weight:600;margin-left:6px;">CHAIR</span>' : '';
    return '<div style="padding:2px 0;font-size:0.82em;border-left:2px solid ' + color + ';padding-left:8px;margin-bottom:2px;">' +
        partyLetter + '<span class="js-open-panel" data-pk="' + off.pk + '" style="cursor:pointer;color:#e0e0e0;">' + escHtml(off.name) + '</span>' + chairBadge +
        (off.office ? '<span style="color:#555;font-size:0.82em;margin-left:6px;">' + escHtml(off.office) + '</span>' : '') +
        (off.county ? '<span style="color:#555;font-size:0.75em;margin-left:4px;">(' + escHtml(off.county) + ' Co.)</span>' : '') + '</div>';
}

function submitBillVerdict(billPk, verdict) {
    var status = document.getElementById('bill-verdict-status');
    if (status) status.textContent = 'Saving...';
    var fd = new FormData();
    fd.append('verdict', verdict);
    fetch('/api/bill-verdict/' + billPk + '/', {
        method: 'POST', headers: {'X-CSRFToken': getCookie('csrftoken')}, body: fd
    })
    .then(function(r) { return r.json(); })
    .then(function(data) {
        if (data.success) {
            if (status) { status.textContent = 'Tagged as ' + verdict; status.style.color = '#4caf7d'; }
            var listItem = document.querySelector('.bill-list-item[data-bill-id="'+billPk+'"]');
            if (listItem && _cachedBills) {
                _cachedBills.forEach(function(b) { if (b.id === billPk) b.verdict = verdict; });
                renderBillsList(_cachedBills);
            }
        }
    });
}

// ---- Rulings tab ----

function loadRulings() {
    window._rulingsLoaded = true;
    renderRulingsList(window._cachedRulings || []);
}

function parseRulingMeta(r) {
    var meta = {caseNo:'', date:'', category:'', decision:'', county:'', court:'', author:''};
    if (r.content_text) {
        r.content_text.split('\n').forEach(function(l) {
            l = l.trim();
            if (l.startsWith('Case No.:')) meta.caseNo = l.replace('Case No.:', '').trim();
            else if (l.startsWith('Date:')) meta.date = l.replace('Date:', '').trim();
            else if (l.startsWith('Category:')) meta.category = l.replace('Category:', '').trim();
            else if (l.startsWith('Decision:')) meta.decision = l.replace('Decision:', '').trim();
            else if (l.startsWith('County of Origin:')) meta.county = l.replace('County of Origin:', '').trim();
            else if (l.startsWith('Court:')) meta.court = l.replace('Court:', '').trim();
            else if (l.startsWith('Author:')) meta.author = l.replace('Author:', '').trim();
        });
    }
    return meta;
}

function filterRulings(cat, btn) {
    _rulingsFilterCat = cat;
    document.querySelectorAll('.ruling-filter-btn').forEach(function(b) {
        b.classList.remove('selected');
        b.style.background = '#2a2a3e'; b.style.color = '#aaa'; b.style.borderColor = '#444';
    });
    if (btn) { btn.classList.add('selected'); btn.style.background = '#3a3a2e'; btn.style.color = '#d4a843'; btn.style.borderColor = '#d4a843'; }
    renderRulingsList(window._cachedRulings || []);
}

function renderRulingsList(rulings) {
    var listEl = document.getElementById('rulings-list');
    if (!rulings.length) {
        listEl.innerHTML = '<div style="color:#555;font-size:0.82em;padding:10px 14px;">No rulings found for this official.</div>';
        return;
    }
    var showAffirmedChk = document.getElementById('rulings-show-affirmed');
    var inclAffirmed = showAffirmedChk && showAffirmedChk.checked;
    var catCounts = {};
    var countSource = inclAffirmed ? rulings : rulings.filter(function(r) { var m = parseRulingMeta(r); return m.decision !== 'Affirmed'; });
    countSource.forEach(function(r) {
        var m = parseRulingMeta(r);
        var cat = m.category || 'Other';
        catCounts[cat] = (catCounts[cat] || 0) + 1;
    });
    document.querySelectorAll('.ruling-filter-btn').forEach(function(btn) {
        var cat = btn.dataset.cat;
        if (cat === 'all') { btn.textContent = 'All (' + countSource.length + ')'; }
        else if (catCounts[cat]) { btn.textContent = cat + ' (' + catCounts[cat] + ')'; btn.style.display = ''; }
        else { btn.style.display = 'none'; }
    });
    var filtered = rulings;
    if (_rulingsFilterCat !== 'all') {
        filtered = rulings.filter(function(r) { var m = parseRulingMeta(r); return m.category === _rulingsFilterCat; });
    }
    var showAll = inclAffirmed;
    var substantive = filtered;
    var hiddenCount = 0;
    if (!showAll) {
        substantive = filtered.filter(function(r) { var m = parseRulingMeta(r); return m.decision !== 'Affirmed'; });
        hiddenCount = filtered.length - substantive.length;
    }
    var statusEl = document.getElementById('rulings-status');
    if (statusEl) {
        var label = substantive.length + ' ruling' + (substantive.length !== 1 ? 's' : '');
        if (hiddenCount > 0) label += ' (' + hiddenCount + ' affirmed hidden)';
        statusEl.textContent = label;
    }
    listEl.innerHTML = '';
    if (!substantive.length) {
        listEl.innerHTML = '<div style="color:#555;font-size:0.82em;padding:10px 14px;">' +
            (hiddenCount > 0 ? 'All ' + filtered.length + ' rulings are routine affirmances. Check "Show affirmed" to see them.' : 'No ' + _rulingsFilterCat.toLowerCase() + ' rulings found.') + '</div>';
        return;
    }
    var html = '';
    substantive.forEach(function(r) {
        var meta = parseRulingMeta(r);
        html += '<div class="ruling-item" data-pk="' + r.pk + '" style="padding:8px 12px;border-bottom:1px solid #2a2d37;cursor:pointer;border-left:3px solid #d4a843;">';
        html += '<div style="font-size:0.85em;color:#e0e0e0;font-weight:500;">' + escHtml(r.title || 'Untitled') + '</div>';
        var metaParts = [];
        if (meta.date) metaParts.push(meta.date);
        if (meta.category) metaParts.push(meta.category);
        if (meta.decision) metaParts.push(meta.decision);
        if (metaParts.length) html += '<div style="font-size:0.72em;color:#888;margin-top:2px;">' + metaParts.join(' &middot; ') + '</div>';
        html += '</div>';
    });
    listEl.innerHTML = html;
}

function openRuling(pk) {
    var viewer = document.getElementById('rulings-viewer');
    var ruling = (window._cachedRulings || []).find(function(r) { return r.pk === pk; });
    if (!ruling) return;
    var caseNo = '', court = '', date = '', author = '', county = '', category = '', decision = '', concurrence = '';
    var summaryText = '';
    if (ruling.content_text) {
        ruling.content_text.split('\n').forEach(function(l) {
            var lt = l.trim();
            if (lt.startsWith('──')) return;
            if (lt.startsWith('Case No.:')) { caseNo = lt.replace('Case No.:', '').trim(); return; }
            if (lt.startsWith('Court:')) { court = lt.replace('Court:', '').trim(); return; }
            if (lt.startsWith('Date:')) { date = lt.replace('Date:', '').trim(); return; }
            if (lt.startsWith('Author:')) { author = lt.replace('Author:', '').trim(); return; }
            if (lt.startsWith('County of Origin:')) { county = lt.replace('County of Origin:', '').trim(); return; }
            if (lt.startsWith('Category:')) { category = lt.replace('Category:', '').trim(); return; }
            if (lt.startsWith('Decision:')) { decision = lt.replace('Decision:', '').trim(); return; }
            if (lt.match(/^(Judge|Justice)\s/) && (lt.indexOf('concur') >= 0 || lt.indexOf('dissent') >= 0)) { concurrence = lt; return; }
            if (lt) summaryText += (summaryText ? '\n' : '') + lt;
        });
    }
    var pdfLink = ruling.source_url ? '<a href="' + escHtml(ruling.source_url) + '" target="_blank" style="color:#d4a843;font-size:0.82em;">Read full opinion \u2192</a>' : '';
    viewer.innerHTML =
        '<div style="margin-bottom:10px;">' +
            '<div style="margin-bottom:6px;"><span style="display:inline-block;padding:2px 7px;font-size:0.72em;font-weight:600;color:#d4a843;border:1px solid #d4a843;border-radius:3px;margin-right:6px;">\u2696\ufe0f RULING</span>' +
            '<span style="font-size:0.82em;color:#aaa;">' + escHtml(caseNo) + '</span></div>' +
            '<div style="font-size:0.92em;font-weight:600;color:#e0e0e0;margin-bottom:4px;">' + escHtml(ruling.title) + '</div>' +
            '<div style="font-size:0.75em;color:#666;">' +
                (date ? escHtml(date) : '') + (court ? ' &middot; ' + escHtml(court) : '') +
                (county ? ' &middot; ' + escHtml(county) + ' Co.' : '') +
                (category ? ' &middot; <span style="color:#d4a843;">' + escHtml(category) + '</span>' : '') +
                (decision ? ' &middot; ' + escHtml(decision) : '') + '</div>' +
            (author ? '<div style="font-size:0.75em;color:#666;margin-top:2px;">Author: ' + escHtml(author) + '</div>' : '') +
            (concurrence ? '<div style="font-size:0.72em;color:#555;margin-top:2px;">' + escHtml(concurrence) + '</div>' : '') +
        '</div>' +
        (pdfLink ? '<div style="margin-bottom:10px;">' + pdfLink + '</div>' : '') +
        (summaryText ? '<div style="padding:8px 12px;background:#1a1a2e;border-radius:4px;font-size:0.88em;color:#bbb;line-height:1.6;border-left:2px solid #d4a843;margin-bottom:10px;user-select:text;">' +
            '<div style="font-size:0.72em;color:#666;margin-bottom:4px;font-weight:600;">SUMMARY</div>' +
            escHtml(summaryText) + '</div>' : '') +
        '<div id="ruling-full-text" style="margin-bottom:10px;"><div style="color:#555;font-size:0.82em;">Loading full opinion text...</div></div>';
    fetch('/api/opinion-text/' + pk + '/')
        .then(function(r) { return r.json(); })
        .then(function(data) {
            var ftDiv = document.getElementById('ruling-full-text');
            if (!ftDiv) return;
            if (data.text) {
                ftDiv.innerHTML = '<div style="font-size:0.72em;color:#666;margin-bottom:4px;font-weight:600;">FULL OPINION TEXT</div>' +
                    '<div id="ruling-text-content" style="white-space:pre-wrap;font-size:0.85em;color:#b8b8b8;line-height:1.6;font-family:\'Courier New\',monospace;background:#151520;padding:10px;border-radius:4px;border-left:3px solid #d4a843;max-height:500px;overflow-y:auto;user-select:text;cursor:text;">' +
                    escHtml(data.text) + '</div>';
            } else { ftDiv.innerHTML = '<div style="color:#555;font-size:0.78em;">Full text not available.</div>'; }
        })
        .catch(function() { var ftDiv = document.getElementById('ruling-full-text'); if (ftDiv) ftDiv.textContent = 'Could not load full text.'; });
}

// ---- Research tab ----

function isYouTubeUrl(url) {
    return /^https?:\/\/(www\.)?(youtube\.com\/(watch\?|shorts\/|live\/)|youtu\.be\/)/.test(url);
}

function getProcessedSet(pk) { try { return new Set(JSON.parse(localStorage.getItem('rp_'+pk) || '[]')); } catch(e) { return new Set(); } }
function markProcessed(pk, link) { var s = getProcessedSet(pk); s.add(link); localStorage.setItem('rp_'+pk, JSON.stringify([...s])); }
function getDroppedUrls(pk) { try { return JSON.parse(localStorage.getItem('dropped_'+pk) || '[]'); } catch(e) { return []; } }
function saveDroppedUrl(pk, article) {
    var urls = getDroppedUrls(pk);
    if (urls.some(function(a) { return a.link === article.link; })) return;
    urls.unshift({ title: article.title, link: article.link, source: article.source || '', ts: Date.now() });
    if (urls.length > 50) urls = urls.slice(0, 50);
    localStorage.setItem('dropped_'+pk, JSON.stringify(urls));
}
function removeDroppedUrl(pk, link) {
    var urls = getDroppedUrls(pk).filter(function(a) { return a.link !== link; });
    localStorage.setItem('dropped_'+pk, JSON.stringify(urls));
}
function toggleDismissed(which) {
    if (which === 'research') renderResearchArticles(_lastArticles);
    else if (which === 'bills') renderBillsList(window._cachedBills || []);
}

function runResearchFeed() {
    var qEl = document.getElementById('research-query');
    var q = encodeURIComponent(qEl ? qEl.value.trim() : '');
    var statusEl = document.getElementById('research-status');
    var listEl = document.getElementById('research-list');
    if (statusEl) statusEl.textContent = 'Searching...';
    listEl.innerHTML = '<div style="color:#555;font-size:0.82em;padding:10px 14px;">Loading...</div>';
    listEl.dataset.loaded = '1';
    fetch('/official/' + panelOfficialPk + '/research/?q=' + q)
        .then(function(r) { return r.json(); })
        .then(function(data) {
            if (statusEl) statusEl.textContent = 'Query: ' + data.query;
            if (qEl && !qEl.value.trim()) qEl.value = data.default_query || '';
            _lastArticles = data.articles || [];
            renderResearchArticles(_lastArticles);
            var researchBills = data.bills || [];
            var biBtn = document.getElementById('tab-bills-btn');
            if (biBtn && researchBills.length) biBtn.style.display = '';
        })
        .catch(function() {
            if (statusEl) statusEl.textContent = 'Search failed — check network.';
            _lastArticles = [];
            renderResearchArticles(_lastArticles);
        });
}

function renderResearchArticles(articles) {
    var listEl = document.getElementById('research-list');
    var done = getProcessedSet(panelOfficialPk);
    var showDismissed = document.getElementById('research-show-dismissed');
    var showAll = showDismissed && showDismissed.checked;
    listEl.innerHTML = '';
    var visibleCount = 0;
    var dropped = getDroppedUrls(panelOfficialPk);
    if (dropped.length) {
        dropped.forEach(function(a) {
            var processed = done.has(a.link);
            if (processed && !showAll) return;
            visibleCount++;
            var item = document.createElement('div');
            item.className = 'research-article-item dropped-url-item';
            item.dataset.key = a.link;
            item.style.cssText = 'padding:8px 14px;border-bottom:1px solid #222;cursor:pointer;position:relative;border-left:3px solid #7eb8f7;' + (processed ? 'opacity:0.45;' : '');
            var isYT = isYouTubeUrl(a.link);
            var typeTag = isYT ? '<span style="font-size:0.65em;color:#e74c3c;margin-right:4px;">\u25b6</span>' : '';
            try { var hostLabel = new URL(a.link).hostname.replace('www.', ''); } catch(e) { var hostLabel = 'link'; }
            var dateStr = a.ts ? new Date(a.ts).toLocaleDateString() : '';
            item.innerHTML =
                '<div style="font-size:0.92em;color:' + (processed ? '#555' : '#e0e0e0') + ';line-height:1.4;margin-bottom:3px;padding-right:20px;">' + typeTag + (processed ? '\u2713 ' : '') + escHtml(a.title) + '</div>' +
                '<div style="font-size:0.8em;color:#555;">' + escHtml(hostLabel) + (dateStr ? ' \u00b7 ' + dateStr : '') + ' \u00b7 <a href="' + escHtml(a.link) + '" target="_blank" style="color:#555;" class="js-stop-prop">open \u2197</a></div>' +
                '<button class="dismiss-btn" title="Remove" style="position:absolute;top:6px;right:6px;background:none;border:none;color:#444;font-size:0.8em;cursor:pointer;padding:2px 4px;line-height:1;">\u2715</button>';
            item.querySelector('.dismiss-btn').addEventListener('click', function() {
                markProcessed(panelOfficialPk, a.link);
                item.style.transition = 'opacity 0.2s'; item.style.opacity = '0';
                setTimeout(function() { item.remove(); }, 200);
            });
            item.addEventListener('click', function() {
                document.querySelectorAll('#research-list .research-article-item').forEach(function(el) { el.style.background = ''; });
                item.style.background = '#1a2a3a';
                openResearchArticle(a);
            });
            item.addEventListener('mouseenter', function() { if (item.style.background !== 'rgb(26, 42, 58)') item.style.background = '#16202c'; });
            item.addEventListener('mouseleave', function() { if (item.style.background !== 'rgb(26, 42, 58)') item.style.background = ''; });
            listEl.appendChild(item);
        });
        if (articles.length) {
            var sep = document.createElement('div');
            sep.style.cssText = 'padding:4px 14px;font-size:0.65em;color:#444;text-transform:uppercase;letter-spacing:0.08em;border-bottom:1px solid #222;background:#0d0d18;';
            sep.textContent = 'News results';
            listEl.appendChild(sep);
        }
    }
    articles.forEach(function(a) {
        var processed = done.has(a.link);
        if (processed && !showAll) return;
        visibleCount++;
        var item = document.createElement('div');
        item.className = 'research-article-item';
        item.dataset.key = a.link;
        item.style.cssText = 'padding:8px 14px;border-bottom:1px solid #222;cursor:pointer;position:relative;' + (processed ? 'opacity:0.45;' : '');
        item.innerHTML =
            '<div style="font-size:0.92em;color:' + (processed ? '#555' : '#e0e0e0') + ';line-height:1.4;margin-bottom:3px;padding-right:20px;">' + (processed ? '\u2713 ' : '') + escHtml(a.title) + '</div>' +
            '<div style="font-size:0.8em;color:#555;">' + escHtml(a.source || '') + (a.pub_date ? ' \u00b7 ' + escHtml(a.pub_date.slice(0, 16)) : '') + ' \u00b7 <a href="' + escHtml(a.link) + '" target="_blank" style="color:#555;" class="js-stop-prop">open \u2197</a></div>' +
            '<button class="dismiss-btn" title="Dismiss" style="position:absolute;top:6px;right:6px;background:none;border:none;color:#444;font-size:0.8em;cursor:pointer;padding:2px 4px;line-height:1;">\u2715</button>';
        item.querySelector('.dismiss-btn').addEventListener('click', function() {
            markProcessed(panelOfficialPk, a.link);
            item.style.transition = 'opacity 0.2s'; item.style.opacity = '0';
            setTimeout(function() { item.remove(); }, 200);
        });
        item.addEventListener('click', function() {
            document.querySelectorAll('#research-list .research-article-item').forEach(function(el) { el.style.background = ''; });
            item.style.background = '#1a2a3a';
            openResearchArticle(a);
        });
        item.addEventListener('mouseenter', function() { if (item.style.background !== 'rgb(26, 42, 58)') item.style.background = '#16202c'; });
        item.addEventListener('mouseleave', function() { if (item.style.background !== 'rgb(26, 42, 58)') item.style.background = ''; });
        listEl.appendChild(item);
    });
    if (!visibleCount) {
        listEl.innerHTML = '<div style="color:#555;font-size:0.82em;padding:10px 14px;">' + (dropped.length ? 'All items dismissed.' : 'No results found.') + ' Check "Show dismissed" to see them.</div>';
    }
}

function openResearchArticle(article) {
    if (_fetchPollTimer) { clearTimeout(_fetchPollTimer); _fetchPollTimer = null; }
    researchCurrentArticle = article;
    var viewer = document.getElementById('research-viewer');
    viewer.innerHTML =
        '<div style="margin-bottom:10px;">' +
            '<div style="font-size:0.92em;font-weight:600;color:#e0e0e0;margin-bottom:4px;">' + escHtml(article.title) + '</div>' +
            '<div style="font-size:0.75em;color:#666;">' + escHtml(article.source || '') + (article.pub_date ? ' \u00b7 ' + escHtml(article.pub_date.slice(0, 16)) : '') +
            ' \u00b7 <a href="' + escHtml(article.link) + '" target="_blank" style="color:#7eb8f7;">open in new tab \u2197</a></div>' +
        '</div>' +
        '<div id="research-article-body"><div style="color:#555;font-size:0.92em;">' + (isYouTubeUrl(article.link) ? 'Transcribing video (this may take a few minutes)...' : 'Loading article text...') + '</div></div>' +
        '<div id="manual-paste-section" style="margin-top:10px;padding:8px 10px;background:#1a1a2e;border:1px solid #333;border-radius:4px;">' +
            '<div style="font-size:0.78em;color:#aaa;margin-bottom:6px;">Have the article text? Paste it here:</div>' +
            '<textarea id="manual-paste-zone" placeholder="Paste full article text here..." style="width:100%;height:100px;background:#12121e;color:#e0e0e0;border:1px solid #444;border-radius:3px;padding:7px 9px;font-size:0.88em;resize:vertical;box-sizing:border-box;line-height:1.6;"></textarea>' +
            '<button class="js-apply-paste" style="margin-top:4px;padding:4px 12px;font-size:0.78em;background:#2a2a3e;color:#7eb8f7;border:1px solid #7eb8f7;border-radius:3px;cursor:pointer;">Use this text</button>' +
        '</div>' +
        '<div id="research-verdict-bar" data-quote="" style="margin-top:14px;padding-top:12px;border-top:1px solid #2a2a3e;">' +
            '<div style="font-size:0.72em;color:#666;margin-bottom:4px;">Tag this article as:</div>' +
            '<div style="font-size:0.72em;color:#555;margin-bottom:6px;">Using: <span id="research-selected-quote" style="color:#aaa;font-style:italic;"></span> <span style="color:#444;">(or right-click selected text to tag a specific quote)</span></div>' +
            '<div style="display:flex;gap:5px;flex-wrap:wrap;margin-bottom:8px;">' +
                '<button class="js-research-verdict" data-verdict="positive" style="padding:5px 14px;font-size:0.95em;background:#2a2a3e;color:#4caf7d;border:1px solid #4caf7d;border-radius:3px;cursor:pointer;font-weight:600;">Good</button>' +
                '<button class="js-research-verdict" data-verdict="bad" style="padding:5px 14px;font-size:0.95em;background:#2a2a3e;color:#e74c3c;border:1px solid #e74c3c;border-radius:3px;cursor:pointer;font-weight:600;">Bad</button>' +
                '<button class="js-research-verdict" data-verdict="questionable" style="padding:5px 14px;font-size:0.95em;background:#2a2a3e;color:#f39c12;border:1px solid #f39c12;border-radius:3px;cursor:pointer;font-weight:600;">Questionable</button>' +
                '<button class="js-research-verdict" data-verdict="neutral" style="padding:5px 14px;font-size:0.95em;background:#2a2a3e;color:#7eb8f7;border:1px solid #7eb8f7;border-radius:3px;cursor:pointer;font-weight:600;">Neutral</button>' +
            '</div>' +
            '<div style="display:flex;align-items:center;gap:8px;">' +
                (_editorLevel >= 1 ? '<label style="font-size:0.75em;color:#888;cursor:pointer;"><input type="checkbox" id="research-direct" checked style="margin-right:4px;"> Add directly</label>' : '') +
                '<span id="research-submit-status" style="font-size:0.75em;color:#aaa;"></span>' +
            '</div>' +
        '</div>';
    var bar = document.getElementById('research-verdict-bar');
    var qEl = document.getElementById('research-selected-quote');
    if (bar && qEl) {
        bar.dataset.quote = article.title;
        qEl.textContent = article.title.length > 60 ? article.title.slice(0, 60) + '\u2026' : article.title;
    }
    var fetchUrl = article.gnews_link || article.link;
    var fetchFd = new FormData();
    fetchFd.append('url', fetchUrl);
    fetchFd.append('csrfmiddlewaretoken', getCookie('csrftoken'));
    fetch('/fetch-article/start/', { method: 'POST', body: fetchFd, credentials: 'same-origin' })
        .then(function(r) { return r.json(); })
        .then(function(data) {
            if (data.status === 'done' && data.text) { showArticleText(data.text); }
            else if (data.status === 'failed' && data.error === 'captcha' && data.final_url) { showArticleCaptcha(article, data.final_url); }
            else if (data.status === 'failed') { showArticleFallback(article); }
            else if (data.fetch_id) { pollArticleFetch(data.fetch_id, article); }
            else { showArticleFallback(article); }
        })
        .catch(function() { showArticleFallback(article); });
}

function showArticleText(text) {
    var body = document.getElementById('research-article-body');
    if (!body) return;
    body.innerHTML =
        '<div style="display:flex;justify-content:flex-end;margin-bottom:6px;">' +
            '<button id="replace-text-btn" style="padding:3px 10px;font-size:0.72em;background:#2a2a3e;color:#888;border:1px solid #444;border-radius:3px;cursor:pointer;">Wrong article? Paste correct text</button>' +
        '</div>' +
        '<div id="research-text-content" style="white-space:pre-wrap;font-size:0.95em;color:#ccc;line-height:1.7;user-select:text;">' + escHtml(text) + '</div>';
    document.getElementById('research-text-content').addEventListener('mouseup', function() {
        var sel = window.getSelection().toString().trim();
        if (sel.length > 5) showResearchVerdictBar(sel);
    });
}

function showReplaceTextArea() {
    var body = document.getElementById('research-article-body');
    if (!body) return;
    body.innerHTML =
        '<div style="font-size:0.82em;color:#f39c12;margin-bottom:6px;">Paste the correct article text below. Highlight any quote, right-click, and tag it as evidence.</div>' +
        '<textarea id="research-paste-zone" placeholder="Paste article text here..." style="width:100%;height:200px;background:#1e1e2e;color:#e0e0e0;border:1px solid #444;border-radius:3px;padding:7px 9px;font-size:0.88em;resize:vertical;box-sizing:border-box;line-height:1.6;margin-bottom:6px;"></textarea>' +
        '<button class="js-apply-pasted" style="padding:4px 12px;font-size:0.78em;background:#2a2a3e;color:#7eb8f7;border:1px solid #7eb8f7;border-radius:3px;cursor:pointer;">Use this text</button>';
}

function applyPastedText() {
    var zone = document.getElementById('research-paste-zone');
    if (!zone || !zone.value.trim()) return;
    showArticleText(zone.value.trim());
}

function applyManualPaste() {
    var zone = document.getElementById('manual-paste-zone');
    if (!zone || !zone.value.trim()) return;
    var text = zone.value.trim();
    var urlInput = document.getElementById('manual-paste-url');
    var sourceUrl = (urlInput && urlInput.value.trim()) ? urlInput.value.trim() : '';
    if (!researchCurrentArticle || !document.getElementById('research-article-body')) {
        var title = text.slice(0, 80).replace(/\n/g, ' ');
        if (text.length > 80) title += '\u2026';
        var source = '';
        if (sourceUrl) { try { source = new URL(sourceUrl).hostname.replace(/^www\./, ''); } catch(e) { source = sourceUrl; } }
        researchCurrentArticle = { title: title, link: sourceUrl || '', source: source, pub_date: '' };
        var viewer = document.getElementById('research-viewer');
        viewer.innerHTML =
            '<div style="margin-bottom:10px;">' +
                '<div style="font-size:0.92em;font-weight:600;color:#e0e0e0;margin-bottom:4px;">' + escHtml(title) + '</div>' +
                (source ? '<div style="font-size:0.75em;color:#666;">' + escHtml(source) +
                    (sourceUrl ? ' \u00b7 <a href="' + escHtml(sourceUrl) + '" target="_blank" style="color:#7eb8f7;">open in new tab \u2197</a>' : '') + '</div>' : '') +
            '</div>' +
            '<div id="research-article-body"></div>' +
            '<div id="research-verdict-bar" data-quote="" style="margin-top:14px;padding-top:12px;border-top:1px solid #2a2a3e;">' +
                '<div style="font-size:0.72em;color:#666;margin-bottom:4px;">Tag this article as:</div>' +
                '<div style="font-size:0.72em;color:#555;margin-bottom:6px;">Using: <span id="research-selected-quote" style="color:#aaa;font-style:italic;"></span> <span style="color:#444;">(or highlight text to tag a specific quote)</span></div>' +
                '<div style="display:flex;gap:5px;flex-wrap:wrap;margin-bottom:8px;">' +
                    '<button class="js-research-verdict" data-verdict="positive" style="padding:5px 14px;font-size:0.95em;background:#2a2a3e;color:#4caf7d;border:1px solid #4caf7d;border-radius:3px;cursor:pointer;font-weight:600;">Good</button>' +
                    '<button class="js-research-verdict" data-verdict="bad" style="padding:5px 14px;font-size:0.95em;background:#2a2a3e;color:#e74c3c;border:1px solid #e74c3c;border-radius:3px;cursor:pointer;font-weight:600;">Bad</button>' +
                    '<button class="js-research-verdict" data-verdict="questionable" style="padding:5px 14px;font-size:0.95em;background:#2a2a3e;color:#f39c12;border:1px solid #f39c12;border-radius:3px;cursor:pointer;font-weight:600;">Questionable</button>' +
                    '<button class="js-research-verdict" data-verdict="neutral" style="padding:5px 14px;font-size:0.95em;background:#2a2a3e;color:#7eb8f7;border:1px solid #7eb8f7;border-radius:3px;cursor:pointer;font-weight:600;">Neutral</button>' +
                '</div>' +
                '<div style="display:flex;align-items:center;gap:8px;">' +
                    (_editorLevel >= 1 ? '<label style="font-size:0.75em;color:#888;cursor:pointer;"><input type="checkbox" id="research-direct" checked style="margin-right:4px;"> Add directly</label>' : '') +
                    '<span id="research-submit-status" style="font-size:0.75em;color:#aaa;"></span>' +
                '</div>' +
            '</div>';
        var bar = document.getElementById('research-verdict-bar');
        var qEl2 = document.getElementById('research-selected-quote');
        if (bar && qEl2) { bar.dataset.quote = title; qEl2.textContent = title.length > 60 ? title.slice(0, 60) + '\u2026' : title; }
    }
    showArticleText(text);
}

function pollArticleFetch(fetchId, article) {
    var body = document.getElementById('research-article-body');
    if (!body) return;
    var isYT = isYouTubeUrl(article.link);
    body.innerHTML =
        '<div style="color:#7eb8f7;font-size:0.95em;">' +
            '<div style="display:inline-block;width:14px;height:14px;border:2px solid #333;border-top:2px solid #7eb8f7;border-radius:50%;animation:fetchSpin 1s linear infinite;margin-right:8px;vertical-align:middle;"></div>' +
            (isYT ? 'Transcribing video with Whisper... this may take a few minutes.' : 'Fetching article with browser... this may take up to a minute.') +
            '<div style="margin-top:6px;color:#555;font-size:0.9em;">' + (isYT ?
                'Downloading audio, then transcribing locally. Timestamps will be included.' :
                'Navigating through redirects, rendering JavaScript, trying archive services if needed.') + '</div></div>';
    var attempts = 0;
    var maxAttempts = isYT ? 300 : 150;
    function doPoll() {
        attempts++;
        fetch('/fetch-article/status/?id=' + fetchId)
            .then(function(r) { return r.json(); })
            .then(function(data) {
                if (data.status === 'done' && data.text) { showArticleText(data.text); }
                else if (data.status === 'failed' && data.error === 'captcha' && data.final_url) { showArticleCaptcha(article, data.final_url); }
                else if (data.status === 'failed' || attempts >= maxAttempts) { showArticleFallback(article); }
                else { _fetchPollTimer = setTimeout(doPoll, 2000); }
            })
            .catch(function() { showArticleFallback(article); });
    }
    _fetchPollTimer = setTimeout(doPoll, 2000);
}

function showArticleCaptcha(article, finalUrl) {
    var body = document.getElementById('research-article-body');
    if (!body) return;
    body.innerHTML =
        '<div style="font-size:0.95em;color:#f39c12;margin-bottom:8px;">This site requires human verification. Solve it below, then copy the article text.</div>' +
        '<iframe id="research-captcha-frame" src="' + escHtml(finalUrl) + '" style="width:100%;height:400px;border:1px solid #444;border-radius:3px;background:#fff;margin-bottom:10px;" sandbox="allow-same-origin allow-scripts allow-forms allow-popups" referrerpolicy="no-referrer"></iframe>' +
        '<div style="font-size:0.78em;color:#666;margin-bottom:5px;">After solving the CAPTCHA and reading the article above, select and copy the text you want, then paste it below.</div>' +
        '<textarea id="research-paste-zone" placeholder="Paste article text here..." style="width:100%;height:120px;background:#1e1e2e;color:#e0e0e0;border:1px solid #444;border-radius:3px;padding:7px 9px;font-size:0.83em;resize:vertical;box-sizing:border-box;line-height:1.6;"></textarea>';
    var frame = document.getElementById('research-captcha-frame');
    frame.onerror = function() { frame.style.display = 'none'; body.querySelector('div').textContent = 'This site blocked inline display. Open in a new tab instead.'; };
    setTimeout(function() {
        try {
            var f = document.getElementById('research-captcha-frame');
            if (f && f.contentDocument && f.contentDocument.body && f.contentDocument.body.innerHTML === '') {
                f.style.display = 'none';
                f.insertAdjacentHTML('afterend', '<a href="' + escHtml(finalUrl) + '" target="_blank" style="font-size:0.88em;color:#7eb8f7;display:block;margin-bottom:10px;font-weight:600;">Site blocked iframe \u2014 open in new tab \u2197</a>');
            }
        } catch(e) {}
    }, 3000);
    document.getElementById('research-paste-zone').addEventListener('mouseup', function() {
        var sel = window.getSelection().toString().trim();
        if (sel.length > 5) showResearchVerdictBar(sel);
    });
}

function showArticleFallback(article) {
    var body = document.getElementById('research-article-body');
    if (!body) return;
    body.innerHTML =
        '<div style="font-size:0.95em;color:#aaa;margin-bottom:8px;">This site can\'t be previewed here.</div>' +
        '<a href="' + escHtml(article.link) + '" target="_blank" style="font-size:0.88em;color:#7eb8f7;display:block;margin-bottom:10px;font-weight:600;">Open article in new tab \u2197 \u2014 then paste the text below to quote and add to evidence</a>' +
        '<div style="font-size:0.78em;color:#666;margin-bottom:5px;">Paste the article text here. Highlight any quote, right-click, and send it directly to this official\'s evidence record. The source link attaches automatically.</div>' +
        '<textarea id="research-paste-zone" placeholder="Paste article text here..." style="width:100%;height:140px;background:#1e1e2e;color:#e0e0e0;border:1px solid #444;border-radius:3px;padding:7px 9px;font-size:0.83em;resize:vertical;box-sizing:border-box;line-height:1.6;"></textarea>';
    document.getElementById('research-paste-zone').addEventListener('mouseup', function() {
        var sel = window.getSelection().toString().trim();
        if (sel.length > 5) showResearchVerdictBar(sel);
    });
}

function showResearchVerdictBar(quote) {
    var bar = document.getElementById('research-verdict-bar');
    var qEl = document.getElementById('research-selected-quote');
    if (!bar || !qEl) return;
    qEl.textContent = quote.length > 80 ? quote.slice(0, 80) + '\u2026' : quote;
    bar.dataset.quote = quote;
    bar.style.display = 'block';
}

function loadResearchUrl() {
    var urlInput = document.getElementById('research-url-input');
    var url = urlInput.value.trim();
    if (!url || !url.match(/^https?:\/\//)) {
        var statusEl = document.getElementById('research-status');
        if (statusEl) { statusEl.textContent = 'Paste a valid URL first.'; statusEl.style.color = '#ffaaaa'; }
        return;
    }
    var statusEl = document.getElementById('research-status');
    var isYT = isYouTubeUrl(url);
    if (statusEl) { statusEl.textContent = isYT ? 'Transcribing video...' : 'Loading article...'; statusEl.style.color = '#aaa'; }
    try { var hostLabel = new URL(url).hostname.replace('www.', ''); } catch(e) { var hostLabel = 'link'; }
    fetch('/fetch-title/?url=' + encodeURIComponent(url))
        .then(function(resp) { return resp.json(); })
        .then(function(resp) {
            var pageTitle = resp.title || hostLabel;
            var article = { title: pageTitle, link: url, source: hostLabel, pub_date: '' };
            researchCurrentArticle = article;
            saveDroppedUrl(panelOfficialPk, article);
            renderResearchArticles(_lastArticles);
            if (statusEl) statusEl.textContent = '';
            openResearchArticle(article);
        })
        .catch(function() {
            var article = { title: url, link: url, source: hostLabel, pub_date: '' };
            researchCurrentArticle = article;
            saveDroppedUrl(panelOfficialPk, article);
            renderResearchArticles(_lastArticles);
            if (statusEl) statusEl.textContent = '';
            openResearchArticle(article);
        });
    urlInput.value = '';
}

// ---- Quote creation & submission ----

function parseTimestampSeconds(text) {
    var m = text.match(/\[(\d+):(\d{2})\]/);
    if (m) return parseInt(m[1]) * 60 + parseInt(m[2]);
    var contentEl = document.getElementById('research-text-content');
    if (!contentEl) return null;
    var fullText = contentEl.textContent || '';
    var cleanQuote = text.replace(/\s+/g, ' ').trim();
    var pos = fullText.indexOf(cleanQuote);
    if (pos < 0 && cleanQuote.length > 30) pos = fullText.indexOf(cleanQuote.slice(0, 30));
    if (pos < 0) return null;
    var before = fullText.slice(0, pos);
    var stamps = before.match(/\[(\d+):(\d{2})\]/g);
    if (!stamps || !stamps.length) return null;
    var last = stamps[stamps.length - 1];
    var m2 = last.match(/\[(\d+):(\d{2})\]/);
    if (m2) return parseInt(m2[1]) * 60 + parseInt(m2[2]);
    return null;
}

function appendYouTubeTimestamp(url, seconds) {
    if (!url || !seconds) return url;
    if (!isYouTubeUrl(url)) return url;
    var sep = url.indexOf('?') >= 0 ? '&' : '?';
    return url + sep + 't=' + seconds;
}

function submitQuoteVerdict(quote, verdict) {
    var itemTitle = researchCurrentArticle ? researchCurrentArticle.title : '';
    var direct = document.getElementById('research-direct') && document.getElementById('research-direct').checked ? '1' : '0';
    var fd = new FormData();
    fd.append('title', itemTitle || quote);
    var srcUrl = researchCurrentArticle ? researchCurrentArticle.link : '';
    var ts = parseTimestampSeconds(quote);
    if (ts !== null) srcUrl = appendYouTubeTimestamp(srcUrl, ts);
    fd.append('source_url', srcUrl);
    if (isYouTubeUrl(srcUrl)) fd.append('media_type', 'video');
    fd.append('verdict', verdict);
    fd.append('direct', direct);
    fd.append('content_text', quote);
    fd.append('csrfmiddlewaretoken', getCookie('csrftoken'));
    fetch('/official/' + panelOfficialPk + '/research/submit/', { method: 'POST', body: fd, credentials: 'same-origin' })
        .then(function(r) { return r.json(); })
        .then(function(resp) {
            if (resp.success) {
                lastSubmittedMediaPk = resp.pk;
                var statusEl = document.getElementById('research-submit-status');
                if (statusEl) { statusEl.textContent = resp.status === 'approved' ? '\u2713 Quote added' : '\u2713 Quote submitted for review'; statusEl.style.color = '#4caf7d'; }
                if (resp.status === 'approved') refreshEvidencePanel();
            }
        });
}

function submitResearchVerdict(verdict) {
    var bar = document.getElementById('research-verdict-bar');
    var itemTitle = researchCurrentArticle ? researchCurrentArticle.title : '';
    var quote = bar.dataset.quote || itemTitle;
    var direct = document.getElementById('research-direct').checked ? '1' : '0';
    var statusEl = document.getElementById('research-submit-status');
    if (!quote) { statusEl.textContent = 'Nothing selected.'; return; }
    statusEl.textContent = 'Saving...';
    var fd = new FormData();
    fd.append('title', itemTitle || quote);
    var srcUrl2 = researchCurrentArticle ? researchCurrentArticle.link : '';
    var ts2 = parseTimestampSeconds(quote);
    if (ts2 !== null) srcUrl2 = appendYouTubeTimestamp(srcUrl2, ts2);
    fd.append('source_url', srcUrl2);
    if (isYouTubeUrl(srcUrl2)) fd.append('media_type', 'video');
    fd.append('verdict', verdict);
    fd.append('direct', direct);
    if (quote && quote !== itemTitle) { fd.append('content_text', quote); }
    else {
        var textEl = document.getElementById('research-text-content');
        if (textEl) { var preview = (textEl.textContent || '').trim().slice(0, 300); if (preview) fd.append('content_text', preview); }
    }
    fd.append('csrfmiddlewaretoken', getCookie('csrftoken'));
    fetch('/official/' + panelOfficialPk + '/research/submit/', { method: 'POST', body: fd, credentials: 'same-origin' })
        .then(function(r) { return r.json(); })
        .then(function(resp) {
            if (resp.success) {
                lastSubmittedMediaPk = resp.pk;
                statusEl.textContent = resp.status === 'approved' ? '\u2713 Added to record' : '\u2713 Submitted for review';
                statusEl.style.color = '#4caf7d';
                if (resp.status === 'approved') refreshEvidencePanel();
                var processedKey = researchCurrentArticle ? researchCurrentArticle.link : null;
                if (processedKey) {
                    markProcessed(panelOfficialPk, processedKey);
                    document.querySelectorAll('.research-article-item').forEach(function(el) {
                        if (el.style.background === 'rgb(26, 42, 58)') {
                            el.style.opacity = '0.45';
                            var d = el.querySelector('div');
                            if (d && !d.textContent.startsWith('\u2713')) { d.textContent = '\u2713 ' + d.textContent; d.style.color = '#555'; }
                        }
                    });
                }
                bar.style.display = 'none';
            } else {
                statusEl.textContent = '\u2717 ' + (resp.error || 'Error');
                statusEl.style.color = '#e74c3c';
            }
        });
}

function refreshEvidencePanel() {
    if (!panelOfficialPk) return;
    fetch('/evidence/' + panelOfficialPk + '/')
        .then(function(r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
        .then(function(data) {
            var items = data.evidence || [];
            _cachedEvidence = items;
            if (items.length === 0) {
                document.getElementById('panel-items').innerHTML = '<div class="empty-panel-msg">No evidence uploaded yet.</div>';
            } else {
                document.getElementById('panel-items').innerHTML = renderEvidenceItems(items);
                var hasCrossposts = items.some(function(i) { return i.is_crosspost; });
                var toggle = document.getElementById('crosspost-toggle');
                if (toggle) { toggle.style.display = hasCrossposts ? 'inline' : 'none'; document.getElementById('show-crossposts').checked = true; }
                var hasSocials = items.some(function(i) { return i.type === 'social'; });
                var socToggle = document.getElementById('socials-toggle');
                if (socToggle) { socToggle.style.display = hasSocials ? 'inline' : 'none'; }
                var showSoc = document.getElementById('show-socials').checked;
                document.querySelectorAll('.social-item').forEach(function(el) { el.style.display = showSoc ? '' : 'none'; });
            }
            updateRowBadges(panelOfficialPk, items);
        })
        .catch(function(err) { console.error('Evidence refresh failed:', err); });
}

function updateRowBadges(pk, items) {
    var row = document.querySelector('.county-row[data-official-pk="' + pk + '"]');
    if (!row) return;
    var counts = { positive: 0, bad: 0, questionable: 0, neutral: 0, total: 0 };
    items.forEach(function(item) {
        if (item.type === 'social') return;
        counts.total++;
        if (item.verdict === 'positive') counts.positive++;
        else if (item.verdict === 'bad') counts.bad++;
        else if (item.verdict === 'questionable') counts.questionable++;
        else if (item.verdict === 'neutral') counts.neutral++;
    });
    row.dataset.good = counts.positive;
    row.dataset.bad = counts.bad;
    row.dataset.questionable = counts.questionable;
    row.dataset.neutral = counts.neutral;
    row.dataset.evTotal = counts.total;
    var pips = row.querySelector('.verdict-pips');
    if (!pips) return;
    var html = '';
    if (counts.positive) html += '<span class="tag-positive" title="' + counts.positive + ' positive">' + counts.positive + '</span>';
    if (counts.bad) html += '<span class="tag-bad" title="' + counts.bad + ' bad">' + counts.bad + '</span>';
    if (counts.questionable) html += '<span class="tag-questionable" title="' + counts.questionable + ' questionable">' + counts.questionable + '</span>';
    if (counts.neutral) html += '<span class="tag-neutral" title="' + counts.neutral + ' neutral">' + counts.neutral + '</span>';
    if (!counts.positive && !counts.bad && !counts.questionable && !counts.neutral && counts.total) {
        html += '<span class="ev-badge" title="' + counts.total + ' evidence">' + counts.total + '</span>';
    }
    pips.innerHTML = html;
}

function deleteEvidence(pk, btn) {
    if (!confirm('Delete this evidence item?')) return;
    fetch('/evidence/' + pk + '/delete/', { method: 'POST', headers: {'X-CSRFToken': getCookie('csrftoken')} })
    .then(function(r) { return r.json(); }).then(function(resp) {
        if (resp.success) { var el = btn.closest('.evidence-item'); if (el) el.remove(); refreshEvidencePanel(); }
        else { alert(resp.error || 'Delete failed.'); }
    });
}

// Global mouseup: cache selection from research/bills/rulings viewers
document.addEventListener('mouseup', function(e) {
    if (!e.target.closest('#research-viewer') && !e.target.closest('#bills-viewer') && !e.target.closest('#rulings-viewer')) return;
    var sel = window.getSelection().toString().trim();
    if (sel.length > 5) { cachedResearchSelection = sel; showResearchVerdictBar(sel); }
});

// Right-click context menu for quote creation
document.addEventListener('contextmenu', function(e) {
    if (!e.target.closest('#research-viewer') && !e.target.closest('#bills-viewer') && !e.target.closest('#rulings-viewer')) return;
    var sel = cachedResearchSelection || window.getSelection().toString().trim();
    var hasQuote = sel && sel.length >= 5;
    if (!hasQuote && !researchCurrentArticle) return;
    e.preventDefault();
    var existing = document.getElementById('quote-context-menu');
    if (existing) existing.remove();
    var menu = document.createElement('div');
    menu.id = 'quote-context-menu';
    menu.style.cssText = 'position:fixed;z-index:1400;background:#2a2a3e;border:1px solid #555;border-radius:4px;box-shadow:0 4px 16px rgba(0,0,0,0.8);padding:4px 0;';
    menu.style.left = e.clientX + 'px'; menu.style.top = e.clientY + 'px';
    if (hasQuote) {
        var opts = [
            {label:'Tag as Good', verdict:'positive', color:'#4caf7d'},
            {label:'Tag as Bad', verdict:'bad', color:'#e74c3c'},
            {label:'Tag as Questionable', verdict:'questionable', color:'#f39c12'},
            {label:'Tag as Neutral', verdict:'neutral', color:'#7eb8f7'}
        ];
        opts.forEach(function(o) {
            var item = document.createElement('div');
            item.textContent = o.label;
            item.style.cssText = 'padding:6px 14px;font-size:0.82em;color:' + o.color + ';cursor:pointer;';
            item.onmouseenter = function() { item.style.background = '#3a3a4e'; };
            item.onmouseleave = function() { item.style.background = 'none'; };
            item.onclick = function() { menu.remove(); submitQuoteVerdict(sel, o.verdict); cachedResearchSelection = ''; };
            menu.appendChild(item);
        });
    }
    // Tag another official option
    var crosspostLabel = hasQuote ? sel : (researchCurrentArticle ? researchCurrentArticle.title : '');
    var opt2 = document.createElement('div');
    opt2.textContent = '\uD83D\uDD17 Tag another official';
    opt2.style.cssText = 'padding:7px 16px;font-size:0.85em;color:#7eb8f7;cursor:pointer;white-space:nowrap;' + (hasQuote ? 'border-top:1px solid #444;' : '');
    opt2.onmouseenter = function(){ opt2.style.background='#3a3a5e'; };
    opt2.onmouseleave = function(){ opt2.style.background=''; };
    opt2.onclick = function(){
        menu.remove();
        sendToOfficialSearch(crosspostLabel, e.clientX, e.clientY);
    };
    menu.appendChild(opt2);
    document.body.appendChild(menu);
    setTimeout(function() { document.addEventListener('click', function handler() { menu.remove(); document.removeEventListener('click', handler); }); }, 50);
});

// ============================================================
// LAZY-LOAD GROUP ROWS VIA AJAX
// ============================================================
var _groupLoaded = {};   // level -> true once rows are in DOM
var _groupLoading = {};  // level -> true while fetch in progress
var _groupExpanded = {};  // level -> true/false visibility

function toggleGroup(level) {
    var icon = document.getElementById('icon-' + level);
    if (_groupLoaded[level]) {
        // Already loaded — just toggle visibility
        var rows = document.querySelectorAll('.group-rows-' + level);
        var nonCandRows = Array.from(rows).filter(function(r) { return !r.classList.contains('candidate-row'); });
        var hidden = nonCandRows.length > 0 && getComputedStyle(nonCandRows[0]).display === 'none';
        rows.forEach(function(r) {
            if (!hidden) { r.style.display = 'none'; }
            else if (r.classList.contains('candidate-row') && !window._candModeOn) { r.style.display = 'none'; }
            else { r.style.display = 'table-row'; }
        });
        if (icon) icon.innerHTML = hidden ? '&#9660;' : '&#9654;';
        _groupExpanded[level] = hidden;
        return;
    }
    if (_groupLoading[level]) return;  // already fetching
    _groupLoading[level] = true;
    if (icon) icon.innerHTML = '&#8987;';  // hourglass while loading

    fetch('/api/state-rows/' + _stateCode + '/' + level + '/')
        .then(function(r) {
            if (!r.ok) throw new Error('HTTP ' + r.status);
            return r.json();
        })
        .then(function(data) {
            var html = (data.html || '').trim();
            if (!html) { console.warn('Empty rows for', level); }
            // Find the header row for this level and insert rows after it
            var header = document.querySelector('.level-group-header[data-level="' + level + '"]');
            if (header && html) {
                header.insertAdjacentHTML('afterend', html);
                // Show the newly inserted rows (CSS hides them by default)
                document.querySelectorAll('.group-rows-' + level).forEach(function(r) {
                    if (!window._candModeOn && r.classList.contains('candidate-row')) {
                        r.style.display = 'none';
                    } else {
                        r.style.display = 'table-row';
                    }
                });
                // Bind tooltip listeners to newly inserted rows
                _bindTooltips(header);
                // Bind photo upload listeners
                _bindPhotoUploads(header);
            }
            _groupLoaded[level] = true;
            _groupExpanded[level] = true;
            _groupLoading[level] = false;
            if (icon) icon.innerHTML = '&#9660;';
            // Apply active verdict filter to new rows
            if (activeFilter !== 'all') applyVerdictFilter();
        })
        .catch(function(err) {
            console.error('toggleGroup failed for', level, err);
            _groupLoading[level] = false;
            if (icon) icon.innerHTML = '&#9888;';  // warning sign on error
        });
}

function _bindTooltips(headerRow) {
    // Bind office tooltip to newly inserted .tooltip-trigger cells
    var parent = headerRow.parentElement;
    var sibling = headerRow.nextElementSibling;
    while (sibling && sibling.classList.contains('loaded-rows')) {
        sibling.querySelectorAll('.tooltip-trigger').forEach(function(cell) {
            cell.addEventListener('mouseenter', _officeTooltipEnter);
            cell.addEventListener('mousemove', _officeTooltipMove);
            cell.addEventListener('mouseleave', _officeTooltipLeave);
        });
        sibling.querySelectorAll('.name-text[data-pk]').forEach(function(cell) {
            cell.addEventListener('mouseenter', _factoidTooltipEnter);
            cell.addEventListener('mouseleave', _factoidTooltipLeave);
        });
        sibling = sibling.nextElementSibling;
    }
}

function _bindPhotoUploads(headerRow) {
    var sibling = headerRow.nextElementSibling;
    while (sibling && sibling.classList.contains('loaded-rows')) {
        sibling.querySelectorAll('.photo-avatar').forEach(function(avatar) {
            _bindSingleAvatar(avatar);
        });
        sibling = sibling.nextElementSibling;
    }
}
function _bindSingleAvatar(avatar) {
    var pk = avatar.dataset.pk;
    var fileInput = avatar.parentElement.querySelector('.photo-file-input[data-pk="'+pk+'"]');
    if (!fileInput) return;
    if (_editorLevel < 1) {
        // No upload capability — still bind hover overlay below
        var img = avatar.querySelector('img');
        if (img) {
            avatar.addEventListener('mouseenter', function(e) {
                var overlay = document.getElementById('photo-overlay');
                document.getElementById('photo-overlay-img').src = img.src;
                overlay.style.display = 'block';
                overlay.style.left = (e.clientX+12)+'px'; overlay.style.top = (e.clientY+12)+'px';
            });
            avatar.addEventListener('mousemove', function(e) {
                document.getElementById('photo-overlay').style.left = (e.clientX+12)+'px';
                document.getElementById('photo-overlay').style.top = (e.clientY+12)+'px';
            });
            avatar.addEventListener('mouseleave', function() {
                document.getElementById('photo-overlay').style.display = 'none';
            });
        }
        return;
    }
    avatar.style.cursor = 'pointer';
    avatar.addEventListener('click', function(e) { e.stopPropagation(); fileInput.click(); });
    avatar.addEventListener('dragover', function(e) {
        e.preventDefault(); e.stopPropagation();
        avatar.style.outline = '2px dashed #7eb8f7'; avatar.style.opacity = '0.8';
    });
    avatar.addEventListener('dragleave', function(e) {
        e.stopPropagation(); avatar.style.outline = ''; avatar.style.opacity = '';
    });
    avatar.addEventListener('drop', function(e) {
        e.preventDefault(); e.stopPropagation();
        avatar.style.outline = ''; avatar.style.opacity = '';
        // 1. Actual file drop (from desktop/file manager)
        if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
            uploadPhotoFile(pk, e.dataTransfer.files[0], avatar); return;
        }
        // 2. Check text/html first — has the real img src when dragging from web pages
        var html = e.dataTransfer.getData('text/html');
        if (html) {
            var match = html.match(/src=["']([^"']+)["']/);
            if (match && match[1].startsWith('data:image/')) { uploadPhotoFile(pk, dataUriToFile(match[1]), avatar); return; }
            if (match && match[1].startsWith('http')) { uploadPhotoUrl(pk, match[1], avatar); return; }
        }
        // 3. URI-list / plain text — extract real URL from search engine wrappers
        var imgSrc = e.dataTransfer.getData('text/uri-list') || e.dataTransfer.getData('text/plain');
        if (imgSrc) {
            imgSrc = unwrapImageUrl(imgSrc);
            if (imgSrc.startsWith('data:image/')) { uploadPhotoFile(pk, dataUriToFile(imgSrc), avatar); return; }
            if (imgSrc.startsWith('http')) { uploadPhotoUrl(pk, imgSrc, avatar); return; }
        }
        avatar.style.outline = '2px solid #c0392b';
        setTimeout(function(){ avatar.style.outline = ''; }, 1500);
    });
    avatar.addEventListener('contextmenu', function(e) {
        e.preventDefault(); e.stopPropagation();
        var existing = document.getElementById('photo-context-menu');
        if (existing) existing.remove();
        var menu = document.createElement('div');
        menu.id = 'photo-context-menu';
        menu.style.cssText = 'position:fixed;z-index:800;background:#2a2a3e;border:1px solid #444;border-radius:4px;padding:4px 0;box-shadow:0 4px 12px rgba(0,0,0,0.6);';
        menu.style.left = e.clientX + 'px'; menu.style.top = e.clientY + 'px';
        var urlBtn = document.createElement('div');
        urlBtn.textContent = 'Set photo from URL';
        urlBtn.style.cssText = 'padding:6px 16px;font-size:0.85em;color:#e0e0e0;cursor:pointer;';
        urlBtn.onmouseenter = function(){ urlBtn.style.background='#3a3a5e'; };
        urlBtn.onmouseleave = function(){ urlBtn.style.background=''; };
        urlBtn.onclick = function(){ menu.remove(); var url=prompt('Paste image URL:'); if(url&&url.match(/^https?:\/\//)) uploadPhotoUrl(pk,url,avatar); };
        var replaceBtn = document.createElement('div');
        replaceBtn.textContent = 'Replace photo';
        replaceBtn.style.cssText = 'padding:6px 16px;font-size:0.85em;color:#e0e0e0;cursor:pointer;';
        replaceBtn.onmouseenter = function(){ replaceBtn.style.background='#3a3a5e'; };
        replaceBtn.onmouseleave = function(){ replaceBtn.style.background=''; };
        replaceBtn.onclick = function(){ menu.remove(); fileInput.click(); };
        var removeBtn = document.createElement('div');
        removeBtn.textContent = 'Remove photo';
        removeBtn.style.cssText = 'padding:6px 16px;font-size:0.85em;color:#c0392b;cursor:pointer;';
        removeBtn.onmouseenter = function(){ removeBtn.style.background='#3a3a5e'; };
        removeBtn.onmouseleave = function(){ removeBtn.style.background=''; };
        removeBtn.onclick = function(){
            menu.remove();
            fetch('/official/'+pk+'/photo/remove/',{method:'POST',headers:{'X-CSRFToken':getCookie('csrftoken')}})
            .then(function(r){return r.json();}).then(function(resp){
                if(resp.success){avatar.innerHTML='+';avatar.style.fontSize='0.7em';avatar.style.color='#555';}
            });
        };
        menu.appendChild(urlBtn); menu.appendChild(replaceBtn); menu.appendChild(removeBtn);
        document.body.appendChild(menu);
        setTimeout(function(){ document.addEventListener('click',function handler(){menu.remove();document.removeEventListener('click',handler);}); },50);
    });
    fileInput.addEventListener('change', function() {
        if (fileInput.files.length > 0) uploadPhotoFile(pk, fileInput.files[0], avatar);
    });
    var img = avatar.querySelector('img');
    if (img) {
        avatar.addEventListener('mouseenter', function(e) {
            var overlay = document.getElementById('photo-overlay');
            document.getElementById('photo-overlay-img').src = img.src;
            overlay.style.display = 'block';
            overlay.style.left = (e.clientX+12)+'px'; overlay.style.top = (e.clientY+12)+'px';
        });
        avatar.addEventListener('mousemove', function(e) {
            document.getElementById('photo-overlay').style.left = (e.clientX+12)+'px';
            document.getElementById('photo-overlay').style.top = (e.clientY+12)+'px';
        });
        avatar.addEventListener('mouseleave', function() {
            document.getElementById('photo-overlay').style.display = 'none';
        });
    }
}

function toggleLocality(headerRow) {
    var icon = headerRow.querySelector('.loc-icon');
    var next = headerRow.nextElementSibling;
    var hiding = !next || next.style.display !== 'none';
    while (next && next.classList.contains('locality-rows')) {
        next.style.display = hiding ? 'none' : 'table-row';
        next = next.nextElementSibling;
    }
    if (icon) icon.innerHTML = hiding ? '&#9654;' : '&#9660;';
}

var _allCollapsed = true;
function collapseAllGroups() {
    if (_allCollapsed) {
        // Expand all — load any unloaded groups
        document.querySelectorAll('.level-group-header').forEach(function(h) {
            var level = h.dataset.level;
            if (!_groupLoaded[level]) {
                toggleGroup(level);
            } else if (!_groupExpanded[level]) {
                toggleGroup(level);
            }
        });
        _allCollapsed = false;
    } else {
        // Collapse all loaded groups
        document.querySelectorAll('.level-group-header').forEach(function(h) {
            var level = h.dataset.level;
            if (_groupExpanded[level]) {
                toggleGroup(level);
            }
        });
        _allCollapsed = true;
    }
    var btn = document.getElementById('collapse-all-btn');
    if (btn) btn.innerHTML = _allCollapsed ? '&#9654;' : '&#9660;';
}

// ============================================================
// VERDICT FILTER
// ============================================================
var activeFilter = 'all';
document.querySelectorAll('#factoid-filter-bar .filter-btn').forEach(function(btn) {
    btn.addEventListener('click', function() {
        document.querySelectorAll('#factoid-filter-bar .filter-btn').forEach(function(b) { b.classList.remove('selected'); });
        btn.classList.add('selected');
        activeFilter = btn.dataset.filter;
        // Load all unloaded groups before filtering
        if (activeFilter !== 'all') {
            var pending = [];
            document.querySelectorAll('.level-group-header').forEach(function(h) {
                var lvl = h.dataset.level;
                if (!_groupLoaded[lvl] && !_groupLoading[lvl]) pending.push(lvl);
            });
            if (pending.length > 0) {
                var loaded = 0;
                pending.forEach(function(lvl) {
                    _groupLoading[lvl] = true;
                    var icon = document.getElementById('icon-' + lvl);
                    if (icon) icon.innerHTML = '&#8987;';
                    fetch('/api/state-rows/' + _stateCode + '/' + lvl + '/')
                        .then(function(r) { return r.json(); })
                        .then(function(data) {
                            var html = (data.html || '').trim();
                            var header = document.querySelector('.level-group-header[data-level="' + lvl + '"]');
                            if (header && html) {
                                header.insertAdjacentHTML('afterend', html);
                                _bindTooltips(header);
                                _bindPhotoUploads(header);
                            }
                            _groupLoaded[lvl] = true;
                            _groupExpanded[lvl] = true;
                            _groupLoading[lvl] = false;
                            if (icon) icon.innerHTML = '&#9660;';
                            loaded++;
                            if (loaded === pending.length) applyVerdictFilter();
                        })
                        .catch(function() {
                            _groupLoading[lvl] = false;
                            loaded++;
                            if (loaded === pending.length) applyVerdictFilter();
                        });
                });
                return;
            }
        }
        applyVerdictFilter();
    });
});

function applyVerdictFilter() {
    document.querySelectorAll('.county-row').forEach(function(row) {
        if (row.classList.contains('vacant-row')) return;
        if (activeFilter === 'all') {
            row.style.display = 'table-row';
            return;
        }
        var attrMap = {
            'positive': 'data-good',
            'bad': 'data-bad',
            'questionable': 'data-questionable',
            'neutral': 'data-neutral'
        };
        var attr = attrMap[activeFilter];
        var count = parseInt(row.getAttribute(attr) || '0', 10);
        row.style.display = count > 0 ? 'table-row' : 'none';
    });
    document.querySelectorAll('.level-group-header').forEach(function(header) {
        var level = header.dataset.level;
        var rows = document.querySelectorAll('.group-rows-' + level + ':not(.vacant-row)');
        var visible = 0;
        rows.forEach(function(r) { if (r.style.display !== 'none') visible++; });
        if (activeFilter !== 'all') {
            header.style.display = visible > 0 ? '' : 'none';
        } else {
            header.style.display = '';
        }
    });
}

// ============================================================
// TOOLTIP KILLSWITCH
// ============================================================
window._tooltipsEnabled = false;
function toggleTooltips() {
    window._tooltipsEnabled = !window._tooltipsEnabled;
    var btn = document.getElementById('tooltip-toggle-btn');
    if (btn) {
        if (window._tooltipsEnabled) {
            btn.style.color = '#555';
            btn.style.borderColor = '#444';
            btn.style.textDecoration = 'none';
            btn.title = 'Tooltips ON — click to disable';
        } else {
            btn.style.color = '#e74c3c';
            btn.style.borderColor = '#e74c3c';
            btn.style.textDecoration = 'line-through';
            btn.title = 'Tooltips OFF — click to enable';
        }
    }
    if (!window._tooltipsEnabled) {
        document.getElementById('factoid-tooltip').style.display = 'none';
        document.getElementById('office-tooltip').style.display = 'none';
    }
}

// ============================================================
// MEDIA TYPE FILTER
// ============================================================
window._mediaFilter = 'all';
function isVideoFactoid(f) {
    return (f.source_url && /youtube\.com|youtu\.be/i.test(f.source_url)) ||
           (f.source_url && /\.(mp4|webm|mkv)$/i.test(f.source_url));
}
function cycleMediaFilter() {
    var btn = document.getElementById('media-filter-btn');
    if (window._mediaFilter === 'all') {
        window._mediaFilter = 'video';
        if (btn) { btn.textContent = '\ud83d\udcfa'; btn.style.color = '#7eb8f7'; btn.title = 'Videos only'; }
    } else if (window._mediaFilter === 'video') {
        window._mediaFilter = 'text';
        if (btn) { btn.textContent = '\ud83d\udcc4'; btn.style.color = '#7eb8f7'; btn.title = 'Text/images only'; }
    } else {
        window._mediaFilter = 'all';
        if (btn) { btn.textContent = '\u2298'; btn.style.color = '#444'; btn.title = 'All media types'; }
    }
}

// ============================================================
// OFFICE DESCRIPTION TOOLTIP ON SEAT HOVER
// ============================================================
function _decodeEscJs(str) {
    if (!str) return '';
    return str.replace(/\\u([0-9a-fA-F]{4})/g, function(m, code) {
        return String.fromCharCode(parseInt(code, 16));
    }).replace(/\\n/g, '\n').replace(/\\'/g, "'").replace(/\\"/g, '"').replace(/\\\\/g, '\\');
}
function _officeTooltipEnter(e) {
    var cell = e.currentTarget;
    if (window._factoidHideTimer) { clearTimeout(window._factoidHideTimer); window._factoidHideTimer = null; }
    document.getElementById('factoid-tooltip').style.display = 'none';
    if (!window._tooltipsEnabled) return;
    var tip = document.getElementById('office-tooltip');
    var name = _decodeEscJs(cell.dataset.name);
    var office = _decodeEscJs(cell.dataset.office);
    var description = _decodeEscJs(cell.dataset.description);
    var photo = cell.dataset.photo;
    var photoDiv = document.getElementById('ot-photo');
    if (photo) {
        photoDiv.innerHTML = '<img src="' + photo + '" style="width:100%;height:100%;object-fit:cover;">';
    } else if (name) {
        photoDiv.innerHTML = '<span style="font-size:1em;color:#555;">?</span>';
    } else {
        photoDiv.innerHTML = '<span style="font-size:0.7em;color:#444;">vacant</span>';
    }
    document.getElementById('ot-name').textContent = name || 'Vacant';
    document.getElementById('ot-office').textContent = office;
    var desc = description;
    if (name && desc) {
        desc = desc.replace('The person in this seat', name).replace('the person in this seat', name);
    }
    document.getElementById('ot-description').textContent = desc;
    var hintDiv = document.getElementById('ot-hint');
    var vacancyHint = _decodeEscJs(cell.dataset.vacancyHint || '');
    if (cell.dataset.vacant === '1' && vacancyHint) {
        hintDiv.textContent = vacancyHint;
        hintDiv.style.display = 'block';
    } else {
        hintDiv.style.display = 'none';
    }
    var budgetDiv = document.getElementById('ot-budget');
    budgetDiv.style.display = 'none';
    var x = e.clientX + 16;
    var y = e.clientY + 16;
    if (x + 340 > window.innerWidth) x = e.clientX - 340;
    if (y + 200 > window.innerHeight) y = e.clientY - 200;
    tip.style.left = x + 'px';
    tip.style.top = y + 'px';
    tip.style.display = 'block';
}
function _officeTooltipMove(e) {
    var tip = document.getElementById('office-tooltip');
    var tipRect = tip.getBoundingClientRect();
    var tipW = tipRect.width || 320;
    var tipH = tipRect.height || 200;
    var x = e.clientX + 16;
    var y = e.clientY + 16;
    if (x + tipW > window.innerWidth - 4) x = e.clientX - tipW - 8;
    if (y + tipH > window.innerHeight - 4) y = window.innerHeight - tipH - 4;
    if (y < 4) y = 4;
    if (x < 4) x = 4;
    tip.style.left = x + 'px';
    tip.style.top = y + 'px';
}
function _officeTooltipLeave() {
    document.getElementById('office-tooltip').style.display = 'none';
}
function _factoidTooltipEnter(e) {
    var cell = e.currentTarget;
    if (window._factoidHideTimer) { clearTimeout(window._factoidHideTimer); window._factoidHideTimer = null; }
    if (!window._tooltipsEnabled) return;
    document.getElementById('office-tooltip').style.display = 'none';
    if (window._editModeOn) return;
    var pk = cell.dataset.pk;
    if (!pk) return;
    if (_factoidCache[pk]) {
        _showFactoidTooltip(cell, _factoidCache[pk].factoids, _factoidCache[pk].budget);
        return;
    }
    fetch('/api/factoids/' + pk + '/').then(function(r){ return r.json(); }).then(function(data) {
        _factoidCache[pk] = data;
        _showFactoidTooltip(cell, data.factoids || [], data.budget || '');
    }).catch(function(){});
}
function _factoidTooltipLeave() {
    window._factoidHideTimer = setTimeout(function() {
        document.getElementById('factoid-tooltip').style.display = 'none';
    }, 300);
}
// Keep tooltip alive when mouse enters it (so user can click videos/links)
(function() {
    var tip = document.getElementById('factoid-tooltip');
    tip.addEventListener('mouseenter', function() {
        if (window._factoidHideTimer) { clearTimeout(window._factoidHideTimer); window._factoidHideTimer = null; }
    });
    tip.addEventListener('mouseleave', function() {
        window._factoidHideTimer = setTimeout(function() {
            tip.style.display = 'none';
        }, 200);
    });
})();
// No initial binding needed — rows are loaded via AJAX, tooltips bound in _bindTooltips()

// ============================================================
// FACTOID TOOLTIP ON NAME HOVER (AJAX)
// ============================================================
var _factoidCache = {};
function _showFactoidTooltip(cell, factoids, budget) {
    var tip = document.getElementById('factoid-tooltip');
    var label = document.getElementById('factoid-label');
    var text = document.getElementById('factoid-text');
    if (window._mediaFilter === 'video') {
        factoids = factoids.filter(function(f){ return isVideoFactoid(f); });
    } else if (window._mediaFilter === 'text') {
        factoids = factoids.filter(function(f){ return !isVideoFactoid(f); });
    }
    if (factoids.length === 0 && !budget) { tip.style.display = 'none'; return; }
    if (factoids.length > 0) {
        var pk = cell.dataset.pk || cell.textContent;
        if (!factoidCycleState[pk]) {
            factoidCycleState[pk] = { cyclePos: 0, indexPerVerdict: {} };
        }
        var state = factoidCycleState[pk];
        var pick = null;
        var style = null;
        if (activeFilter !== 'all') {
            var filtered = factoids.filter(function(f){ return f.verdict === activeFilter; });
            if (filtered.length === 0) {
                if (!budget) { tip.style.display = 'none'; return; }
                label.textContent = ''; text.innerHTML = '';
            } else {
                var idx = (state.indexPerVerdict[activeFilter] || 0) % filtered.length;
                state.indexPerVerdict[activeFilter] = idx + 1;
                pick = filtered[idx];
                style = VERDICT_STYLE[pick.verdict] || VERDICT_STYLE['unrated'];
            }
        } else {
            var found = false;
            for (var attempt = 0; attempt < 4; attempt++) {
                var verdict = CYCLE_ORDER[(state.cyclePos + attempt) % 4];
                var pool = factoids.filter(function(f){ return f.verdict === verdict; });
                if (pool.length > 0) {
                    var idx2 = (state.indexPerVerdict[verdict] || 0) % pool.length;
                    state.indexPerVerdict[verdict] = idx2 + 1;
                    state.cyclePos = (state.cyclePos + attempt + 1) % 4;
                    pick = pool[idx2];
                    style = VERDICT_STYLE[verdict];
                    found = true;
                    break;
                }
            }
            if (!found) {
                pick = factoids[0];
                style = VERDICT_STYLE[pick.verdict] || VERDICT_STYLE['unrated'];
            }
        }
        if (pick && style) {
            label.textContent = style.label;
            label.style.color = style.color;
            var html = '';
            if (pick.title) html += '<div style="font-weight:600;margin-bottom:4px;">' + escHtml(pick.title) + '</div>';
            if (pick.source_url && ytEmbedUrl(pick.source_url)) {
                html += ytEmbedHtml(pick.source_url, 360, 203);
            }
            if (pick.content_text) {
                var ct2 = pick.content_text.length > 200 ? pick.content_text.slice(0,200) + '\u2026' : pick.content_text;
                html += '<div style="color:#999;font-style:italic;">\u201c' + escHtml(ct2) + '\u201d</div>';
            }
            text.innerHTML = html;
        }
    } else {
        label.textContent = '';
        text.innerHTML = '';
    }
    var budgetDiv = document.getElementById('tooltip-budget');
    if (budget) { budgetDiv.textContent = budget; budgetDiv.style.display = 'block'; }
    else { budgetDiv.style.display = 'none'; }
    var rect = cell.getBoundingClientRect();
    tip.style.display = 'block';
    var tipRect = tip.getBoundingClientRect();
    // Place tooltip to the right of the name, no gap so mouse can reach it
    var left = rect.right;
    // If no room on right, put it to the left
    if (left + tipRect.width > window.innerWidth - 8) left = rect.left - tipRect.width;
    if (left < 8) left = 8;
    var top = rect.top;
    if (top + tipRect.height > window.innerHeight - 8) top = window.innerHeight - tipRect.height - 8;
    if (top < 8) top = 8;
    tip.style.left = left + 'px';
    tip.style.top = top + 'px';
}
// Factoid tooltip binding handled by _bindTooltips() on AJAX row load

// ============================================================
// CROSSPOST TOGGLE
// ============================================================
document.getElementById('show-crossposts').addEventListener('change', function() {
    var items = document.querySelectorAll('.crosspost-item');
    var show = this.checked;
    items.forEach(function(item) {
        item.style.display = show ? '' : 'none';
    });
});

// Socials toggle
document.getElementById('show-socials').addEventListener('change', function() {
    var items = document.querySelectorAll('.social-item');
    var show = this.checked;
    items.forEach(function(item) {
        item.style.display = show ? '' : 'none';
    });
});

// ============================================================
// INLINE EDITING (staff only)
// ============================================================
window._editModeOn = false;
var activePk = null, activeField = null, _activeCell = null;

function toggleEditMode() {
    window._editModeOn = !window._editModeOn;
    var btn = document.getElementById('edit-mode-btn');
    if (btn) {
        btn.style.color = window._editModeOn ? '#f39c12' : '#555';
        btn.style.borderColor = window._editModeOn ? '#f39c12' : '#444';
        btn.title = window._editModeOn ? 'Edit mode ON — click names to edit' : 'Edit mode OFF';
    }
    if (!window._editModeOn) hideInline();
}

// Right-click context menu in edit mode
var _ctxPk = null, _ctxRow = null;
document.addEventListener('contextmenu', function(e) {
    if (!window._editModeOn) return;
    var cell = e.target.closest('.name-cell');
    if (!cell) return;
    var row = cell.closest('.county-row');
    if (!row) return;
    var pk = row.getAttribute('data-official-pk');
    if (!pk) return;
    e.preventDefault();
    _ctxPk = parseInt(pk);
    _ctxRow = row;
    var menu = document.getElementById('edit-context-menu');
    var top = e.clientY, left = e.clientX;
    if (left + 170 > window.innerWidth) left = window.innerWidth - 180;
    if (top + 80 > window.innerHeight) top = window.innerHeight - 90;
    menu.style.top = top + 'px';
    menu.style.left = left + 'px';
    menu.style.display = 'block';
});
document.addEventListener('click', function() {
    document.getElementById('edit-context-menu').style.display = 'none';
});
document.getElementById('ctx-mark-deceased').addEventListener('click', function() {
    if (!_ctxPk) return;
    _markOfficialStatus(_ctxPk, 'deceased', _ctxRow);
});
document.getElementById('ctx-mark-former').addEventListener('click', function() {
    if (!_ctxPk) return;
    _markOfficialStatus(_ctxPk, 'former', _ctxRow);
});
function _markOfficialStatus(pk, newStatus, row) {
    document.getElementById('edit-context-menu').style.display = 'none';
    postField(pk, 'status', newStatus).then(function(resp) {
        if (resp.success) {
            if (row) {
                row.style.opacity = '0.4';
                var cell = row.querySelector('.name-cell');
                if (cell) {
                    var badge = document.createElement('span');
                    badge.style.cssText = 'font-size:0.65em;font-weight:700;color:#e74c3c;margin-left:6px;text-transform:uppercase;letter-spacing:0.05em;';
                    badge.textContent = newStatus;
                    cell.appendChild(badge);
                }
            }
        }
    }).catch(function() {});
}

function handleNameClick(e, pk) {
    if (window._editModeOn) {
        var cell = e.target.closest('.name-cell') || e.currentTarget;
        _activeCell = cell;
        var rect = cell.getBoundingClientRect();
        if (e.target.classList && e.target.classList.contains('party-dot')) {
            showInline(pk, 'party', cell.dataset.party || 'unknown', rect);
        } else {
            var current = [cell.dataset.first, cell.dataset.middle, cell.dataset.last, cell.dataset.suffix].filter(Boolean).join(' ');
            showInline(pk, 'name', current, rect);
        }
    } else {
        openPanel(pk);
    }
}

function handleVacantClick(e, districtPk) {
    if (!window._editModeOn) return;
    var cell = e.target.closest('.name-cell') || e.currentTarget;
    _activeCell = cell;
    var rect = cell.getBoundingClientRect();
    activePk = null;
    activeField = 'vacant';
    window._vacantDistrictPk = districtPk;
    var wrap = document.getElementById('inline-wrap');
    var txt = document.getElementById('inline-text');
    var sel = document.getElementById('inline-party');
    document.getElementById('inline-status').textContent = '';
    wrap.style.left = rect.left + 'px';
    wrap.style.top = (rect.bottom + 3) + 'px';
    wrap.style.display = 'flex';
    sel.style.display = 'none'; txt.style.display = 'inline-block';
    txt.value = ''; txt.placeholder = 'First Last'; txt.focus();
}

function saveVacantName(nameStr) {
    var status = document.getElementById('inline-status');
    if (!nameStr || nameStr.trim().split(/\s+/).length < 2) {
        status.textContent = 'Need first and last name.'; status.style.color = '#ffaaaa'; return;
    }
    status.textContent = 'Creating...'; status.style.color = '#aaa';
    var fd = new FormData();
    fd.append('name', nameStr.trim());
    fetch('/district/' + window._vacantDistrictPk + '/fill-vacant/', {
        method: 'POST',
        headers: {'X-CSRFToken': getCookie('csrftoken')},
        body: fd
    }).then(function(r) { return r.json(); }).then(function(resp) {
        if (resp.success) {
            status.textContent = '\u2713 Created — set party:'; status.style.color = '#4caf7d';
            if (_activeCell) {
                _activeCell.textContent = nameStr.trim();
                _activeCell.classList.remove('vacant-label');
                _activeCell.removeAttribute('onclick');
                _activeCell.setAttribute('onclick', 'handleNameClick(event, ' + resp.pk + ')');
                _activeCell.dataset.first = resp.first_name;
                _activeCell.dataset.last = resp.last_name;
                _activeCell.dataset.middle = resp.middle_name || '';
                _activeCell.dataset.suffix = resp.suffix || '';
                _activeCell.dataset.party = 'unknown';
                var row = _activeCell.closest('tr');
                if (row) row.classList.remove('vacant-row');
            }
            // Switch to party selector so user can set party immediately
            activePk = resp.pk;
            activeField = 'party';
            var txt = document.getElementById('inline-text');
            var sel = document.getElementById('inline-party');
            txt.style.display = 'none';
            sel.style.display = 'inline-block';
            sel.value = 'unknown';
            sel.focus();
        } else {
            status.textContent = resp.error || 'Error'; status.style.color = '#ffaaaa';
        }
    }).catch(function() {
        status.textContent = 'Network error'; status.style.color = '#ffaaaa';
    });
}

function showInline(pk, field, value, rect) {
    activePk = pk; activeField = field;
    var wrap = document.getElementById('inline-wrap');
    var txt = document.getElementById('inline-text');
    var sel = document.getElementById('inline-party');
    document.getElementById('inline-status').textContent = '';
    wrap.style.left = rect.left + 'px';
    wrap.style.top = (rect.bottom + 3) + 'px';
    wrap.style.display = 'flex';
    if (field === 'party') {
        sel.style.display = 'inline-block'; txt.style.display = 'none';
        sel.value = value || 'unknown'; sel.focus();
    } else {
        txt.style.display = 'inline-block'; sel.style.display = 'none';
        txt.value = value || ''; txt.focus(); txt.select();
    }
}

function hideInline() {
    document.getElementById('inline-wrap').style.display = 'none';
    activePk = null; activeField = null; _activeCell = null;
}

function postField(pk, field, value) {
    var fd = new FormData();
    fd.append('field_name', field);
    fd.append('new_value', value);
    return fetch('/official/' + pk + '/inline-edit/', {
        method: 'POST',
        headers: {'X-CSRFToken': getCookie('csrftoken')},
        body: fd
    }).then(function(r) {
        if (!r.ok) throw new Error('Server error ' + r.status);
        return r.json();
    });
}

function parseName(str) {
    var parts = str.trim().split(/\s+/);
    var suffixes = ['jr', 'jr.', 'sr', 'sr.', 'ii', 'iii', 'iv', 'v'];
    var suffix = '';
    if (parts.length > 2 && suffixes.indexOf(parts[parts.length-1].toLowerCase()) >= 0) {
        suffix = parts.pop();
    }
    var first = parts[0] || '';
    var last = parts.length > 1 ? parts[parts.length-1] : '';
    var middle = parts.length > 2 ? parts.slice(1, -1).join(' ') : '';
    return {first: first, middle: middle, last: last, suffix: suffix};
}

document.getElementById('inline-text').addEventListener('keydown', function(e) {
    if (e.key === 'Enter') {
        e.preventDefault();
        if (activeField === 'vacant') saveVacantName(this.value);
        else if (activeField === 'name') saveName(this.value);
    } else if (e.key === 'Escape') {
        hideInline();
    }
});

function saveName(nameStr) {
    var status = document.getElementById('inline-status');
    var n = parseName(nameStr);
    if (!n.first || !n.last) { status.textContent = 'Need first and last name.'; status.style.color = '#ffaaaa'; return; }
    status.textContent = 'Saving...'; status.style.color = '#aaa';
    postField(activePk, 'first_name', n.first)
    .then(function(r) { if (!r.success) throw new Error(r.error || 'Failed'); return postField(activePk, 'last_name', n.last); })
    .then(function(r) { if (!r.success) throw new Error(r.error || 'Failed'); return postField(activePk, 'middle_name', n.middle); })
    .then(function(r) { if (!r.success) throw new Error(r.error || 'Failed'); return postField(activePk, 'suffix', n.suffix); })
    .then(function(resp) {
        if (!resp.success) throw new Error(resp.error || 'Failed');
        status.textContent = '\u2713 Saved'; status.style.color = '#4caf7d';
        if (_activeCell) {
            _activeCell.dataset.first = n.first;
            _activeCell.dataset.middle = n.middle;
            _activeCell.dataset.last = n.last;
            _activeCell.dataset.suffix = n.suffix;
            var nameSpan = _activeCell.querySelectorAll('span')[1];
            if (nameSpan) nameSpan.textContent = nameStr.trim();
        }
        setTimeout(function() { hideInline(); }, 400);
    })
    .catch(function(err) {
        status.textContent = err.message || 'Error saving'; status.style.color = '#e74c3c';
    });
}

document.getElementById('inline-party').addEventListener('change', function() {
    var status = document.getElementById('inline-status');
    var newParty = this.value;
    status.textContent = 'Saving...';
    var savedPk = activePk;
    postField(activePk, 'party', newParty).then(function(resp) {
        status.textContent = resp.success ? '\u2713 Saved' : '\u2717 Error';
        status.style.color = resp.success ? '#4caf7d' : '#ffaaaa';
        if (resp.success && _activeCell) {
            _activeCell.dataset.party = newParty;
            var dot = _activeCell.querySelector('.party-dot');
            if (dot) {
                var abbr = {republican:'R',democrat:'D',independent:'I',libertarian:'L',green:'G',nonpartisan:'NP',unknown:'?'};
                dot.textContent = '(' + (abbr[newParty] || newParty.charAt(0).toUpperCase()) + ')';
                dot.className = 'party-dot party-' + (newParty === 'republican' ? 'r' : newParty === 'democrat' ? 'd' : newParty === 'independent' ? 'i' : newParty === 'libertarian' ? 'l' : newParty === 'green' ? 'g' : 'u');
            }
        }
        setTimeout(function() {
            hideInline();
            if (savedPk) openPanel(savedPk);
        }, 400);
    });
});

document.addEventListener('click', function(e) {
    var wrap = document.getElementById('inline-wrap');
    if (wrap.style.display === 'flex' && !wrap.contains(e.target) && !e.target.closest('.name-cell')) {
        hideInline();
    }
});
document.addEventListener('click', function(e) {
    var box = document.getElementById('ama-box');
    if (box.style.display === 'block' && !box.contains(e.target) && !e.target.classList.contains('ama-row-btn')) {
        closeAmaBox();
    }
});

// Photo avatar binding handled by _bindPhotoUploads() on AJAX row load

function unwrapImageUrl(url) {
    // Extract real image URL from Google Images, Bing Images, etc wrapper URLs
    try {
        var u = new URL(url);
        if (u.hostname.includes('google') && u.pathname.includes('imgres')) {
            var real = u.searchParams.get('imgurl');
            if (real) return real;
        }
        if (u.hostname.includes('bing') && u.searchParams.get('mediaurl')) {
            return u.searchParams.get('mediaurl');
        }
        if (u.hostname.includes('google') && u.searchParams.get('url')) {
            return u.searchParams.get('url');
        }
    } catch(e) {}
    return url;
}

function dataUriToFile(dataUri) {
    var parts = dataUri.split(',');
    var mime = parts[0].match(/:(.*?);/)[1];
    var ext = mime.split('/')[1] || 'jpg';
    var binary = atob(parts[1]);
    var arr = new Uint8Array(binary.length);
    for (var i = 0; i < binary.length; i++) arr[i] = binary.charCodeAt(i);
    return new File([arr], 'dropped.' + ext, {type: mime});
}

// Right-click contact edit — captures on links too
var _ctxField = null;
document.getElementById('panel-contact').addEventListener('contextmenu', function(e) {
    if (_editorLevel < 1 || !panelOfficialPk) return;
    e.preventDefault();
    e.stopPropagation();
    var cd = window._panelContactData || {};
    var menu = document.getElementById('contact-ctx-menu');
    var html = '';
    html += '<div class="ctx-item" data-action="edit-contact" data-field="email">' + (cd.email ? 'Edit email' : 'Add email') + '</div>';
    html += '<div class="ctx-item" data-action="edit-contact" data-field="phone">' + (cd.phone ? 'Edit phone' : 'Add phone') + '</div>';
    html += '<div class="ctx-item" data-action="edit-contact" data-field="website">' + (cd.website ? 'Edit website' : 'Add website') + '</div>';
    if (cd.email || cd.phone || cd.website) {
        html += '<div style="border-top:1px solid #333;margin:2px 0;"></div>';
        if (cd.email) html += '<div class="ctx-item" data-action="clear-contact" data-field="email" style="color:#e74c3c;">Clear email</div>';
        if (cd.phone) html += '<div class="ctx-item" data-action="clear-contact" data-field="phone" style="color:#e74c3c;">Clear phone</div>';
        if (cd.website) html += '<div class="ctx-item" data-action="clear-contact" data-field="website" style="color:#e74c3c;">Clear website</div>';
    }
    menu.innerHTML = html;
    menu.style.left = e.clientX + 'px';
    menu.style.top = e.clientY + 'px';
    menu.style.display = 'block';
    document.getElementById('contact-ctx-edit').style.display = 'none';
}, true);

function openContactEdit(field) {
    _ctxField = field;
    _ctxJustOpened = true;
    var menu = document.getElementById('contact-ctx-menu');
    var editBox = document.getElementById('contact-ctx-edit');
    var input = document.getElementById('contact-ctx-input');
    var cd = window._panelContactData || {};
    input.value = cd[field] || '';
    input.placeholder = 'Paste ' + field + '...';
    editBox.style.left = menu.style.left;
    editBox.style.top = menu.style.top;
    menu.style.display = 'none';
    editBox.style.display = 'flex';
    input.focus();
    input.select();
}

document.getElementById('contact-ctx-input').addEventListener('keydown', function(e) {
    if (e.key === 'Enter') { e.preventDefault(); contactCtxSave(); }
    if (e.key === 'Escape') { document.getElementById('contact-ctx-edit').style.display = 'none'; }
});

function contactCtxSave() {
    var input = document.getElementById('contact-ctx-input');
    var val = input.value.trim();
    if (!val || !_ctxField || !panelOfficialPk) return;
    var fd = new FormData();
    fd.append('field_name', _ctxField);
    fd.append('new_value', val);
    fd.append('reason', 'Right-click contact edit');
    input.disabled = true;
    fetch('/official/' + panelOfficialPk + '/inline-edit/', {method:'POST', body:fd, headers:{'X-CSRFToken':getCookie('csrftoken')}})
    .then(function(r){return r.json();}).then(function(d){
        input.disabled = false;
        document.getElementById('contact-ctx-edit').style.display = 'none';
        if (d.success) {
            // Update stored data and refresh pills
            window._panelContactData[_ctxField] = val;
            var cd = window._panelContactData;
            var pills = [];
            if (cd.phone) pills.push('<a href="tel:' + escHtml(cd.phone) + '">' + escHtml(cd.phone) + '</a>');
            if (cd.email) pills.push('<a href="mailto:' + escHtml(cd.email) + '">' + escHtml(cd.email) + '</a>');
            if (cd.website) pills.push('<a href="' + escHtml(cd.website) + '" target="_blank">Website</a>');
            document.getElementById('panel-contact').innerHTML = pills.join('');
        }
    }).catch(function(){ input.disabled = false; });
}

function clearContactField(field) {
    document.getElementById('contact-ctx-menu').style.display = 'none';
    var fd = new FormData();
    fd.append('field_name', field);
    fd.append('new_value', '');
    fd.append('reason', 'Right-click contact clear');
    fetch('/official/' + panelOfficialPk + '/inline-edit/', {method:'POST', body:fd, headers:{'X-CSRFToken':getCookie('csrftoken')}})
    .then(function(r){return r.json();}).then(function(d){
        if (d.success) {
            window._panelContactData[field] = '';
            var cd = window._panelContactData;
            var pills = [];
            if (cd.phone) pills.push('<a href="tel:' + escHtml(cd.phone) + '">' + escHtml(cd.phone) + '</a>');
            if (cd.email) pills.push('<a href="mailto:' + escHtml(cd.email) + '">' + escHtml(cd.email) + '</a>');
            if (cd.website) pills.push('<a href="' + escHtml(cd.website) + '" target="_blank">Website</a>');
            document.getElementById('panel-contact').innerHTML = pills.join('') || '<span style="color:#444;font-size:0.78em;">Right-click to add contact info</span>';
        }
    });
}

// Close menus on click outside (with guard so menu item clicks don't kill the edit box)
var _ctxJustOpened = false;
document.addEventListener('click', function(e) {
    var menu = document.getElementById('contact-ctx-menu');
    var edit = document.getElementById('contact-ctx-edit');
    if (menu && !menu.contains(e.target) && !e.target.closest('.contact-ctx-menu')) menu.style.display = 'none';
    if (_ctxJustOpened) { _ctxJustOpened = false; return; }
    if (edit && !edit.contains(e.target)) edit.style.display = 'none';
});

function uploadPhotoFile(pk, file, avatar) {
    var fd = new FormData();
    fd.append('photo', file);
    fetch('/official/'+pk+'/photo/',{method:'POST',headers:{'X-CSRFToken':getCookie('csrftoken')},body:fd})
    .then(function(r){return r.json();}).then(function(resp){
        if(resp.success) avatar.innerHTML='<img src="'+resp.url+'?t='+Date.now()+'" style="width:100%;height:100%;object-fit:cover;">';
    });
}

function uploadPhotoUrl(pk, url, avatar) {
    var fd = new FormData();
    fd.append('image_url', url);
    fetch('/official/'+pk+'/photo/',{method:'POST',headers:{'X-CSRFToken':getCookie('csrftoken')},body:fd})
    .then(function(r){return r.json();}).then(function(resp){
        if(resp.success) avatar.innerHTML='<img src="'+resp.url+'?t='+Date.now()+'" style="width:100%;height:100%;object-fit:cover;">';
        else alert(resp.error);
    });
}

// ============================================================
// AMA MODE
// ============================================================
window._amaModeOn = false;
window._amaOfficialPk = null;

function _buildDefaultQuestion(office, location) {
    var o = office.toLowerCase();
    var greetings = ['Hi!', 'Hello!', 'Hey there!', 'Hello there!', 'Hi there!'];
    var g = greetings[Math.floor(Math.random() * greetings.length)];
    if (o.indexOf('u.s. senator') >= 0 || o.indexOf('u.s. representative') >= 0)
        return g + ' I\'m from ' + location + ' \u2014 what bills are you sponsoring or supporting right now, and how will they affect people here? I look forward to hearing from you!';
    if (o === 'governor' || o === 'lieutenant governor')
        return g + ' I live in ' + location + '. What\'s your biggest priority right now and how will it affect people here? I look forward to hearing from you!';
    if (o.indexOf('state senator') >= 0 || o.indexOf('state rep') >= 0 || o === 'delegate' || o === 'assemblymember')
        return g + ' I live in ' + location + '. What are you working on this session that directly affects families here? I look forward to hearing from you!';
    if (o.indexOf('judge') >= 0 || o.indexOf('justice') >= 0 || o.indexOf('magistrate') >= 0)
        return g + ' I\'m from ' + location + '. What should someone living here understand about how this court works? I look forward to hearing from you!';
    if (o.indexOf('sheriff') >= 0 || o.indexOf('marshal') >= 0)
        return g + ' I live in ' + location + '. What are the biggest public safety issues affecting people here right now? I look forward to hearing from you!';
    if (o.indexOf('school') >= 0)
        return g + ' I\'m from ' + location + '. What\'s changing in our schools right now that parents should know about? I look forward to hearing from you!';
    if (o.indexOf('mayor') >= 0 || o === 'village president' || o.indexOf('county executive') >= 0)
        return g + ' I live in ' + location + '. What\'s the single biggest issue on your desk right now? I look forward to hearing from you!';
    if (o.indexOf('commissioner') >= 0 || o.indexOf('council') >= 0 || o.indexOf('alderman') >= 0 || o.indexOf('selectboard') >= 0)
        return g + ' I live in ' + location + '. What\'s on the agenda right now that residents should be paying attention to? I look forward to hearing from you!';
    if (o.indexOf('township') >= 0)
        return g + ' I\'m from ' + location + '. What should residents know about what your office does? I look forward to hearing from you!';
    if (o.indexOf('clerk') >= 0 || o.indexOf('recorder') >= 0 || o.indexOf('treasurer') >= 0 || o.indexOf('auditor') >= 0 || o.indexOf('assessor') >= 0)
        return g + ' I\'m from ' + location + '. What should residents know about the services your office provides? I look forward to hearing from you!';
    return g + ' I\'m from ' + location + '. Your role as ' + office + ' directly affects the community I live in. What\'s the most important thing you\'re working on right now? I look forward to hearing from you!';
}

function toggleCandidates() {
    window._candModeOn = !window._candModeOn;
    var btn = document.getElementById('cand-toggle-btn');
    btn.style.color = window._candModeOn ? '#d4a843' : '#555';
    btn.style.borderColor = window._candModeOn ? '#d4a843' : '#444';
    btn.style.textDecoration = window._candModeOn ? 'none' : 'line-through';
    document.querySelectorAll('.candidate-row').forEach(function(r) {
        r.style.display = window._candModeOn ? '' : 'none';
    });
    // Add/remove Challenge buttons on incumbent rows
    if (window._candModeOn) {
        document.querySelectorAll('.county-row:not(.candidate-row):not(.vacant-row)').forEach(function(r) {
            if (r.querySelector('.challenge-btn')) return;
            var officeCell = r.querySelector('.office-cell');
            if (!officeCell) return;
            var pk = r.dataset.officialPk;
            if (!pk) return;
            var cbtn = document.createElement('span');
            cbtn.className = 'challenge-btn';
            cbtn.textContent = 'Challenge';
            cbtn.style.cssText = 'cursor:pointer;font-size:0.65em;font-weight:700;color:#1a1a10;background:#d4a843;border-radius:3px;padding:1px 5px;margin-left:6px;user-select:none;';
            cbtn.dataset.incumbentPk = pk;
            officeCell.appendChild(cbtn);
        });
    } else {
        document.querySelectorAll('.challenge-btn').forEach(function(b) { b.remove(); });
    }
}

function handleChallengeClick(incumbentPk) {
    if (!_isAuthenticated) {
        window.location.href = '/accounts/login/?next=' + encodeURIComponent(window.location.pathname);
        return;
    }
    var existing = document.getElementById('challenge-modal');
    if (existing) existing.remove();
    var modal = document.createElement('div');
    modal.id = 'challenge-modal';
    modal.style.cssText = 'position:fixed;top:0;left:0;right:0;bottom:0;background:rgba(0,0,0,0.7);z-index:9999;display:flex;align-items:center;justify-content:center;';
    modal.innerHTML = '<div style="background:#1a1d27;border:1px solid #d4a843;border-radius:8px;padding:20px;max-width:400px;width:90%;">'
        + '<h3 style="color:#d4a843;margin:0 0 12px 0;font-size:1rem;">Challenge This Seat</h3>'
        + '<div style="margin-bottom:8px;"><label style="color:#9ca3af;font-size:0.78rem;">First Name</label><input id="ch-first" style="width:100%;padding:6px;background:#2a2a3e;color:#e0e0e0;border:1px solid #444;border-radius:4px;font-size:0.85rem;box-sizing:border-box;" /></div>'
        + '<div style="margin-bottom:8px;"><label style="color:#9ca3af;font-size:0.78rem;">Last Name</label><input id="ch-last" style="width:100%;padding:6px;background:#2a2a3e;color:#e0e0e0;border:1px solid #444;border-radius:4px;font-size:0.85rem;box-sizing:border-box;" /></div>'
        + '<div style="margin-bottom:8px;"><label style="color:#9ca3af;font-size:0.78rem;">Party</label><select id="ch-party" style="width:100%;padding:6px;background:#2a2a3e;color:#e0e0e0;border:1px solid #444;border-radius:4px;font-size:0.85rem;">'
        + '<option value="democrat">Democrat</option><option value="republican">Republican</option><option value="independent">Independent</option><option value="libertarian">Libertarian</option><option value="green">Green</option><option value="nonpartisan">Nonpartisan</option><option value="other">Other</option></select></div>'
        + '<div style="margin-bottom:8px;"><label style="color:#9ca3af;font-size:0.78rem;">Email</label><input id="ch-email" type="email" style="width:100%;padding:6px;background:#2a2a3e;color:#e0e0e0;border:1px solid #444;border-radius:4px;font-size:0.85rem;box-sizing:border-box;" /></div>'
        + '<div style="margin-bottom:8px;"><label style="color:#9ca3af;font-size:0.78rem;">Phone</label><input id="ch-phone" style="width:100%;padding:6px;background:#2a2a3e;color:#e0e0e0;border:1px solid #444;border-radius:4px;font-size:0.85rem;box-sizing:border-box;" /></div>'
        + '<div style="margin-bottom:8px;"><label style="color:#9ca3af;font-size:0.78rem;">Photo</label><input id="ch-photo" type="file" accept="image/*" capture="environment" style="width:100%;padding:4px;background:#2a2a3e;color:#e0e0e0;border:1px solid #444;border-radius:4px;font-size:0.78rem;box-sizing:border-box;" /></div>'
        + '<div style="display:flex;gap:8px;margin-top:12px;">'
        + '<button id="ch-submit" style="flex:1;padding:8px;background:#d4a843;color:#0f1117;border:none;border-radius:4px;font-weight:700;cursor:pointer;font-size:0.85rem;">Submit</button>'
        + '<button id="ch-cancel" style="flex:1;padding:8px;background:#333;color:#ccc;border:none;border-radius:4px;cursor:pointer;font-size:0.85rem;">Cancel</button>'
        + '</div>'
        + '<div id="ch-status" style="margin-top:8px;font-size:0.8rem;color:#888;"></div>'
        + '</div>';
    document.body.appendChild(modal);
    document.getElementById('ch-cancel').addEventListener('click', function() { modal.remove(); });
    modal.addEventListener('click', function(e) { if (e.target === modal) modal.remove(); });
    document.getElementById('ch-submit').addEventListener('click', function() {
        var first = document.getElementById('ch-first').value.trim();
        var last = document.getElementById('ch-last').value.trim();
        var status = document.getElementById('ch-status');
        if (!first || !last) { status.textContent = 'Name required'; status.style.color = '#e74c3c'; return; }
        status.textContent = 'Submitting...'; status.style.color = '#888';
        var fd = new FormData();
        fd.append('incumbent_pk', incumbentPk);
        fd.append('first_name', first);
        fd.append('last_name', last);
        fd.append('party', document.getElementById('ch-party').value);
        fd.append('email', document.getElementById('ch-email').value.trim());
        fd.append('phone', document.getElementById('ch-phone').value.trim());
        var photoInput = document.getElementById('ch-photo');
        if (photoInput.files.length > 0) fd.append('photo', photoInput.files[0]);
        fetch('/api/register-challenger/', {
            method: 'POST',
            headers: {'X-CSRFToken': getCookie('csrftoken')},
            body: fd,
        }).then(function(r) { return r.json(); }).then(function(d) {
            if (d.success) {
                status.textContent = d.message || 'Registration pending approval';
                status.style.color = '#4caf7d';
                setTimeout(function() { modal.remove(); }, 2000);
            } else {
                status.textContent = d.error || 'Failed';
                status.style.color = '#e74c3c';
            }
        }).catch(function() { status.textContent = 'Network error'; status.style.color = '#e74c3c'; });
    });
}

function toggleAmaMode() {
    window._amaModeOn = !window._amaModeOn;
    var toggle = document.getElementById('ama-toggle-btn');
    toggle.style.color = window._amaModeOn ? '#4caf7d' : '#555';
    toggle.style.borderColor = window._amaModeOn ? '#4caf7d' : '#444';
    document.querySelectorAll('.ama-row-btn').forEach(function(b) {
        b.style.display = window._amaModeOn ? 'inline' : 'none';
    });
    if (!window._amaModeOn) closeAmaBox();
}

function openAmaBox(pk, btnEl) {
    window._amaOfficialPk = pk;
    var box = document.getElementById('ama-box');
    var qDiv = document.getElementById('ama-box-questions');
    var statusEl = document.getElementById('ama-send-status');
    var sendBtn = document.getElementById('ama-send-btn');
    sendBtn.textContent = 'Send Selected';
    sendBtn.disabled = false;
    statusEl.textContent = '';
    document.getElementById('ama-custom-wrap').style.display = 'none';
    document.getElementById('ama-custom-text').value = '';
    var name = btnEl.getAttribute('data-name');
    var office = btnEl.getAttribute('data-office');
    var email = btnEl.getAttribute('data-email') || '';
    document.getElementById('ama-box-title').textContent = office;
    qDiv.innerHTML = '<div style="color:#555;">Loading...</div>';
    sendBtn.style.display = email ? '' : 'none';
    var rect = btnEl.getBoundingClientRect();
    var top = rect.bottom + 6;
    var left = rect.left;
    if (left + 370 > window.innerWidth) left = window.innerWidth - 380;
    if (left < 10) left = 10;
    if (top + 400 > window.innerHeight) top = rect.top - 400;
    if (top < 10) top = 10;
    box.style.top = top + 'px';
    box.style.left = left + 'px';
    box.style.display = 'block';
    box.dataset.email = email;
    box.dataset.name = name;
    box.dataset.pk = pk;
    fetch('/api/questions/' + pk + '/')
        .then(function(r) { return r.json(); })
        .then(function(data) {
            var qs = data.questions || [];
            var officeName = data.office || office;
            var county = data.county || '';
            var location = county ? county + ' County' : 'our community';
            var defaultQ = _buildDefaultQuestion(officeName, location);
            var hasDefault = qs.some(function(q) { return q.text === defaultQ; });
            if (!hasDefault) {
                qs.unshift({id: 'default', text: defaultQ, response: null});
            }
            var html = '';
            qs.forEach(function(q) {
                html += '<div style="margin-bottom:10px;">';
                html += '<label style="display:flex;align-items:flex-start;gap:6px;cursor:pointer;">';
                html += '<input type="checkbox" class="ama-q-check" data-qid="' + q.id + '" checked style="margin-top:3px;flex-shrink:0;">';
                html += '<span style="line-height:1.4;">' + escHtml(q.text) + '</span>';
                html += '</label>';
                if (q.response) {
                    html += '<div style="margin:4px 0 0 22px;padding:6px 8px;background:#1a2e1a;border:1px solid #2a5a2a;border-radius:4px;">';
                    html += '<div style="font-size:0.65em;font-weight:700;color:#4caf7d;text-transform:uppercase;letter-spacing:0.08em;margin-bottom:3px;">FROM THE HORSE\'S MOUTH</div>';
                    html += '<div style="font-size:0.82em;color:#ccc;line-height:1.4;">' + escHtml(q.response.text) + '</div>';
                    html += '</div>';
                }
                html += '</div>';
            });
            html += '<div style="margin-top:6px;border-top:1px solid #333;padding-top:8px;">';
            html += '<label style="display:flex;align-items:center;gap:6px;cursor:pointer;font-size:0.88em;color:#aaa;">';
            html += '<input type="checkbox" id="ama-custom-check">';
            html += 'Write your own</label></div>';
            if (!box.dataset.email) {
                html += '<div style="margin-top:8px;border-top:1px solid #333;padding-top:8px;font-size:0.82em;color:#d4a843;">No email on file for ' + escHtml(box.dataset.name) + '</div>';
            }
            qDiv.innerHTML = html;
        })
        .catch(function() {
            qDiv.innerHTML = '<div style="color:#e74c3c;font-size:0.82em;">Failed to load questions.</div>';
        });
}

function closeAmaBox() {
    document.getElementById('ama-box').style.display = 'none';
    window._amaOfficialPk = null;
}

function sendAmaQuestions() {
    var box = document.getElementById('ama-box');
    var email = box.dataset.email;
    var name = box.dataset.name;
    var pk = box.dataset.pk;
    var statusEl = document.getElementById('ama-send-status');
    var sendBtn = document.getElementById('ama-send-btn');
    var lines = [];
    var checks = box.querySelectorAll('.ama-q-check:checked');
    var num = 1;
    checks.forEach(function(cb) {
        var label = cb.parentElement.querySelector('span');
        if (label) { lines.push(num + '. ' + label.textContent.trim()); num++; }
    });
    var customCheck = document.getElementById('ama-custom-check');
    var customText = document.getElementById('ama-custom-text').value.trim();
    if (customCheck && customCheck.checked && customText) {
        lines.push(num + '. ' + customText);
    }
    if (!lines.length) {
        statusEl.textContent = 'Select at least one question';
        statusEl.style.color = '#e74c3c';
        return;
    }
    if (!email) {
        statusEl.textContent = 'No email on file';
        statusEl.style.color = '#d4a843';
        return;
    }
    sendBtn.disabled = true;
    sendBtn.textContent = 'Sending...';
    statusEl.textContent = '';
    var subject = 'Questions from a constituent';
    var body = 'Dear ' + name + ',\n\nAs a constituent, I have the following questions:\n\n' + lines.join('\n') + '\n\nThank you for your time and service.';
    fetch('/api/send-email/', {
        method: 'POST',
        headers: {'Content-Type': 'application/json', 'X-CSRFToken': getCookie('csrftoken')},
        body: JSON.stringify({ to_email: email, subject: subject, body: body, official_pk: parseInt(pk) })
    })
    .then(function(r) { return r.json(); })
    .then(function(data) {
        if (data.success) {
            sendBtn.textContent = 'Sent';
            sendBtn.style.background = '#2a5a2a';
            sendBtn.style.color = '#4caf7d';
            statusEl.textContent = 'Email sent to ' + email;
            statusEl.style.color = '#4caf7d';
        } else {
            var mailto = 'mailto:' + encodeURIComponent(email) + '?subject=' + encodeURIComponent(subject) + '&body=' + encodeURIComponent(body);
            window.open(mailto, 'mailto_win', 'width=600,height=500');
            sendBtn.textContent = 'Opened';
            sendBtn.style.background = '#2a5a2a';
            sendBtn.style.color = '#4caf7d';
            statusEl.textContent = 'Opened in email client';
            statusEl.style.color = '#4caf7d';
        }
    })
    .catch(function() {
        var mailto = 'mailto:' + encodeURIComponent(email) + '?subject=' + encodeURIComponent(subject) + '&body=' + encodeURIComponent(body);
        window.open(mailto, 'mailto_win', 'width=600,height=500');
        sendBtn.textContent = 'Opened';
        statusEl.textContent = 'Opened in email client';
        statusEl.style.color = '#4caf7d';
    });
}

// ============================================================
// ISSUE MODE — search for an issue, see tagged bills
// ============================================================
function openSearchBills(billResults, query) {
    _issueMode = true;
    _activeIssueId = null;
    _activeIssueParentId = null;

    var surface = document.getElementById('state-surface');
    surface.classList.add('panel-open');
    surface.classList.add('issue-open');
    document.getElementById('panel-header').style.display = 'none';
    document.getElementById('evidence-mode').style.display = 'none';
    var bm = document.getElementById('bills-mode'); if (bm) bm.style.display = 'none';
    var rm = document.getElementById('rulings-mode'); if (rm) rm.style.display = 'none';
    var re = document.getElementById('research-mode'); if (re) re.style.display = 'none';
    document.getElementById('issue-mode').style.display = 'flex';
    document.getElementById('panel-placeholder').style.display = 'none';
    document.getElementById('evidence-panel').style.display = 'flex';

    document.getElementById('issue-mode-title').textContent = 'Search: ' + query;
    document.getElementById('issue-drill-pills').innerHTML = '';
    document.getElementById('issue-bill-viewer').innerHTML = '<div style="color:#444;">Select a bill to view details.</div>';
    document.getElementById('issue-select-all').checked = false;
    document.getElementById('issue-email-reps-btn').style.display = 'none';

    var pks = billResults.map(function(b) { return b.pk; });
    fetch('/api/issues/0/bills/?state=' + _stateCode + '&pks=' + pks.join(','))
        .then(function(r) { return r.json(); })
        .then(function(data) {
            _issueBills = data.bills || [];
            document.getElementById('issue-bill-count').textContent = _issueBills.length + ' bill' + (_issueBills.length !== 1 ? 's' : '');
            renderIssueBills(_issueBills);
        })
        .catch(function() {
            _issueBills = billResults.map(function(b) {
                return { id: b.pk, title: b.title, bill_id: b.bill_id || '', content_text: '', sponsors: b.sponsor_pk ? [{pk: b.sponsor_pk, name: b.sponsor_name || '', party: '', email: '', office: b.sponsor_office || ''}] : [], external_url: '' };
            });
            document.getElementById('issue-bill-count').textContent = _issueBills.length + ' bill' + (_issueBills.length !== 1 ? 's' : '');
            renderIssueBills(_issueBills);
        });
}

function openHotBills() {
    _issueMode = true;
    _activeIssueId = null;
    _activeIssueParentId = null;

    var surface = document.getElementById('state-surface');
    surface.classList.add('panel-open');
    surface.classList.add('issue-open');
    document.getElementById('panel-header').style.display = 'none';
    document.getElementById('evidence-mode').style.display = 'none';
    var bm2 = document.getElementById('bills-mode'); if (bm2) bm2.style.display = 'none';
    var rm2 = document.getElementById('rulings-mode'); if (rm2) rm2.style.display = 'none';
    var re2 = document.getElementById('research-mode'); if (re2) re2.style.display = 'none';
    document.getElementById('issue-mode').style.display = 'flex';
    document.getElementById('panel-placeholder').style.display = 'none';
    document.getElementById('evidence-panel').style.display = 'flex';

    document.getElementById('issue-mode-title').innerHTML = '&#128293; Hot State Bills';
    document.getElementById('issue-mode-title').style.color = '#e74c3c';
    document.getElementById('issue-drill-pills').innerHTML = '';
    document.getElementById('issue-bill-viewer').innerHTML = '<div style="color:#444;">Select a bill to view details.</div>';
    document.getElementById('issue-select-all').checked = false;
    document.getElementById('issue-email-reps-btn').style.display = 'none';
    document.getElementById('issue-bill-list').innerHTML = '<div style="color:#555;font-size:0.82em;padding:10px 14px;">Loading hot state bills...</div>';

    fetch('/api/hot-bills/?state=' + _stateCode + '&level=state')
        .then(function(r) { return r.json(); })
        .then(function(data) {
            _issueBills = data.bills || [];
            document.getElementById('issue-bill-count').textContent = _issueBills.length + ' bill' + (_issueBills.length !== 1 ? 's' : '');
            if (!_issueBills.length) {
                document.getElementById('issue-bill-list').innerHTML = '<div style="color:#555;font-size:0.82em;padding:10px 14px;">No hot state bills yet. The scorer needs to run on ' + _stateCode + ' bills.</div>';
            } else {
                renderIssueBills(_issueBills);
            }
        })
        .catch(function() {
            document.getElementById('issue-bill-list').innerHTML = '<div style="color:#e74c3c;font-size:0.82em;padding:10px 14px;">Failed to load hot bills.</div>';
        });
}

function openIssueMode(issueId, issueName) {
    if (_issueMode && _activeIssueId === issueId) { exitIssueMode(); return; }
    _issueMode = true;
    _activeIssueId = issueId;
    _activeIssueParentId = issueId;
    _issueBills = [];

    var surface = document.getElementById('state-surface');
    surface.classList.add('panel-open');
    surface.classList.add('issue-open');
    document.getElementById('panel-header').style.display = 'none';
    document.getElementById('evidence-mode').style.display = 'none';
    var bm3 = document.getElementById('bills-mode'); if (bm3) bm3.style.display = 'none';
    var rm3 = document.getElementById('rulings-mode'); if (rm3) rm3.style.display = 'none';
    var re3 = document.getElementById('research-mode'); if (re3) re3.style.display = 'none';
    document.getElementById('issue-mode').style.display = 'flex';
    document.getElementById('panel-placeholder').style.display = 'none';
    document.getElementById('evidence-panel').style.display = 'flex';

    document.getElementById('issue-mode-title').textContent = issueName || 'Issue';
    document.getElementById('issue-bill-list').innerHTML = '<div style="color:#555;font-size:0.82em;padding:10px 14px;">Loading...</div>';
    document.getElementById('issue-bill-viewer').innerHTML = '<div style="color:#444;">Select a bill to view details.</div>';
    document.getElementById('issue-select-all').checked = false;
    document.getElementById('issue-email-reps-btn').style.display = 'none';

    fetchIssueBills(issueId);
}

function fetchIssueBills(issueId) {
    fetch('/api/issues/' + issueId + '/bills/?state=' + _stateCode)
        .then(function(r) { return r.json(); })
        .then(function(data) {
            _issueBills = data.bills || [];
            document.getElementById('issue-mode-title').textContent = data.issue_name || 'Issue';
            document.getElementById('issue-bill-count').textContent = _issueBills.length + ' bill' + (_issueBills.length !== 1 ? 's' : '');

            var drillEl = document.getElementById('issue-drill-pills');
            drillEl.innerHTML = '';
            var children = data.children || [];
            if (children.length && issueId === _activeIssueParentId) {
                var allPill = document.createElement('span');
                allPill.style.cssText = 'padding:2px 8px;font-size:0.68em;font-weight:600;background:#3a3a2e;color:#f39c12;border:1px solid #f39c12;border-radius:12px;cursor:pointer;user-select:none;';
                allPill.textContent = 'All';
                allPill.addEventListener('click', function() { selectIssueChild(null); });
                drillEl.appendChild(allPill);
                children.forEach(function(ch) {
                    var p = document.createElement('span');
                    p.style.cssText = 'padding:2px 8px;font-size:0.68em;font-weight:600;background:#2a2a3e;color:#aaa;border:1px solid #444;border-radius:12px;cursor:pointer;user-select:none;';
                    p.textContent = ch.name.length > 30 ? ch.name.substring(0, 28) + '\u2026' : ch.name;
                    p.title = ch.name + ' (' + ch.bill_count + ')';
                    p.dataset.childId = ch.id;
                    p.addEventListener('click', function() { selectIssueChild(ch.id); });
                    drillEl.appendChild(p);
                });
            }
            renderIssueBills(_issueBills);
        })
        .catch(function() {
            document.getElementById('issue-bill-list').innerHTML = '<div style="color:#e74c3c;font-size:0.82em;padding:10px 14px;">Failed to load bills.</div>';
        });
}

function selectIssueChild(childId) {
    var pills = document.querySelectorAll('#issue-drill-pills span');
    pills.forEach(function(p) { p.style.background = '#2a2a3e'; p.style.color = '#aaa'; p.style.borderColor = '#444'; });
    if (!childId) {
        if (pills[0]) { pills[0].style.background = '#3a3a2e'; pills[0].style.color = '#f39c12'; pills[0].style.borderColor = '#f39c12'; }
        fetchIssueBills(_activeIssueParentId);
    } else {
        _activeIssueId = childId;
        pills.forEach(function(p) {
            if (p.dataset.childId == childId) { p.style.background = '#3a3a2e'; p.style.color = '#f39c12'; p.style.borderColor = '#f39c12'; }
        });
        fetch('/api/issues/' + childId + '/bills/?state=' + _stateCode)
            .then(function(r) { return r.json(); })
            .then(function(data) {
                _issueBills = data.bills || [];
                document.getElementById('issue-bill-count').textContent = _issueBills.length + ' bill' + (_issueBills.length !== 1 ? 's' : '');
                renderIssueBills(_issueBills);
            });
    }
}

function renderIssueBills(bills) {
    var listEl = document.getElementById('issue-bill-list');
    if (!bills.length) {
        listEl.innerHTML = '<div style="color:#555;font-size:0.82em;padding:10px 14px;">No bills found for this issue in this state.</div>';
        return;
    }
    listEl.innerHTML = '';
    bills.forEach(function(b, idx) {
        var item = document.createElement('div');
        item.style.cssText = 'padding:8px 14px;cursor:pointer;border-bottom:1px solid #1e1e2e;';
        item.dataset.billIdx = idx;

        var rawTitle = b.title || 'Untitled Bill';
        var titleText = rawTitle;
        var dp = rawTitle.indexOf('. ');
        if (dp > 0 && dp < 40) titleText = rawTitle.substring(dp + 2);
        var ep = titleText.indexOf('. ');
        if (ep > 0) titleText = titleText.substring(0, ep + 1);
        titleText = titleText.replace(/\s*\([^)]{1,40}\)/g, '');
        titleText = titleText.replace(/\ba town, city, or county\b/gi, 'local governments');
        titleText = titleText.replace(/\bthe department of environmental management\b/gi, 'the DEM');
        titleText = titleText.replace(/\bthe department of education\b/gi, 'the DOE');
        titleText = titleText.replace(/\bthe department of natural resources\b/gi, 'the DNR');
        titleText = titleText.replace(/\bthe department of child services\b/gi, 'DCS');
        titleText = titleText.replace(/\bthe department of homeland security\b/gi, 'DHS');
        titleText = titleText.replace(/\bthe department of transportation\b/gi, 'the DOT');
        titleText = titleText.replace(/\bthe department of\b/gi, 'the dept. of');
        titleText = titleText.replace(/\bthe Indiana Code chapter concerning\b/gi, 'laws on');
        titleText = titleText.replace(/\bthe Indiana Code\b/gi, 'state law');
        titleText = titleText.replace(/\bMakes the following changes to\b/gi, 'Changes');
        titleText = titleText.replace(/\bMakes certain changes concerning\b/gi, 'Changes');
        titleText = titleText.replace(/\bAmends, repeals, or adds certain terms\b/gi, 'Updates rules');
        titleText = titleText.replace(/\bconcerning the purpose, structure, and powers of\b/gi, 'for');
        titleText = titleText.replace(/\bconcerning the issuance of permits for\b/gi, 'on permits for');
        titleText = titleText.replace(/\bconcerning\b/gi, 'on');
        titleText = titleText.replace(/\bto establish or designate an agency to act as\b/gi, 'to create');
        titleText = titleText.replace(/\bRequires the commissioner of\b/gi, 'Requires');
        titleText = titleText.replace(/\bProhibits the\b/gi, 'Bans the');
        titleText = titleText.replace(/\bprovides that\b/gi, 'sets');
        titleText = titleText.replace(/\bwith respect to\b/gi, 'on');
        titleText = titleText.replace(/\bin accordance with\b/gi, 'per');
        titleText = titleText.replace(/\bfor the purpose of\b/gi, 'to');
        titleText = titleText.replace(/\bnotwithstanding any other law\b/gi, '');
        titleText = titleText.replace(/\bmaximum contaminant levels\b/gi, 'max contamination limits');
        titleText = titleText.replace(/\beffluent limitation standards\b/gi, 'discharge limits');
        titleText = titleText.replace(/\bnuclear powered generating facilities and nuclear fuel reprocessing plants\b/gi, 'nuclear plants');
        titleText = titleText.replace(/\bfederally funded research and development\b/gi, 'federal R&D');
        titleText = titleText.replace(/\benvironmental protection agency\b/gi, 'EPA');
        titleText = titleText.replace(/\s{2,}/g, ' ').trim();
        var billNumHtml = '';
        if (b.bill_number) {
            billNumHtml = '<span style="color:#9b59b6;font-size:0.82em;font-weight:700;margin-right:6px;">' + escHtml(b.bill_number) + '</span>';
        }
        var titleHtml = '<div style="font-size:0.95em;color:#e0e0e0;margin-bottom:4px;font-weight:600;">' + billNumHtml + escHtml(titleText);
        if (b.bill_stage) {
            var stageMap = {introduced:'Introduced', in_committee:'In Committee', passed_one:'Passed One Chamber', passed_both:'Passed Both', passed_first:'Passed One Chamber', passed_second:'Passed Both Chambers', signed:'Signed into Law', vetoed:'Vetoed', enrolled:'Reported from Committee'};
            var stageLabel = stageMap[b.bill_stage] || b.bill_stage;
            titleHtml += ' <span style="font-size:0.8em;color:#888;margin-left:4px;font-weight:400;">' + escHtml(stageLabel) + '</span>';
        }
        titleHtml += '</div>';

        var sponsorHtml = '';
        if (b.sponsors && b.sponsors.length) {
            var sp = b.sponsors[0];
            sponsorHtml = '<div style="font-size:0.88em;margin-bottom:4px;"><span class="js-issue-sponsor" data-pk="' + sp.pk + '" style="color:#aaa;cursor:pointer;">(' + escHtml(sp.party) + ') ' + escHtml(sp.name) + '</span>' +
                (sp.office ? '<span style="color:#555;margin-left:4px;">' + escHtml(sp.office) + '</span>' : '') + '</div>';
        }

        var companionHtml = '';
        if (b.companion && b.companion.bill_number) {
            companionHtml = '<div style="font-size:0.78em;color:#9b59b6;margin-bottom:4px;">Companion: ' + escHtml(b.companion.bill_number) + '</div>';
        }

        var summaryHtml = '';
        var lensSummary = getLensSummary(b);
        if (lensSummary) {
            var firstSentence = lensSummary.split(/(?<=[.!?])\s/)[0];
            summaryHtml = '<div style="font-size:0.88em;color:#999;margin-bottom:4px;line-height:1.4;">' + escHtml(firstSentence) + '</div>';
        }

        var emailBtns = '';
        if (b.sponsors && b.sponsors.length) {
            emailBtns = '<div style="display:flex;gap:6px;margin-top:6px;">' +
                '<button class="js-issue-support" data-idx="' + idx + '" style="padding:3px 12px;font-size:0.85em;background:transparent;color:#4caf7d;border:1px solid #4caf7d;border-radius:3px;cursor:pointer;">Support</button>' +
                '<button class="js-issue-oppose" data-idx="' + idx + '" style="padding:3px 12px;font-size:0.85em;background:transparent;color:#e74c3c;border:1px solid #e74c3c;border-radius:3px;cursor:pointer;">Oppose</button>' +
                '</div>';
        }

        item.innerHTML =
            '<div style="display:flex;align-items:flex-start;gap:8px;">' +
                '<input type="checkbox" class="issue-bill-check" data-bill-idx="' + idx + '" style="margin-top:5px;flex-shrink:0;">' +
                '<div style="flex:1;">' + titleHtml + sponsorHtml + companionHtml + summaryHtml + emailBtns + '</div>' +
            '</div>';

        item.addEventListener('click', function() {
            listEl.querySelectorAll('[data-bill-idx]').forEach(function(el) { el.style.background = ''; el.style.borderLeft = ''; });
            item.style.background = '#2a2a3e';
            item.style.borderLeft = '3px solid #f39c12';
            openIssueBillViewer(b);
        });
        item.addEventListener('mouseenter', function() { if (item.style.borderLeft === '') item.style.background = '#1e1e2e'; });
        item.addEventListener('mouseleave', function() { if (item.style.borderLeft === '') item.style.background = ''; });
        listEl.appendChild(item);
    });
}

function openIssueBillViewer(bill) {
    var viewer = document.getElementById('issue-bill-viewer');
    var linkHtml = bill.external_url ? ' &middot; <a href="'+escHtml(bill.external_url)+'" target="_blank" style="color:#7eb8f7;">full text &nearr;</a>' : '';

    var sponsorsHtml = '';
    if (bill.sponsors && bill.sponsors.length) {
        sponsorsHtml = '<div style="margin-top:8px;"><div style="font-size:0.72em;color:#666;font-weight:600;text-transform:uppercase;margin-bottom:4px;">Sponsors</div>';
        bill.sponsors.forEach(function(sp) {
            var pc = {R:'#e74c3c', D:'#3498db', L:'#f1c40f', I:'#95a5a6'}[sp.party] || '#888';
            sponsorsHtml += '<div style="padding:2px 0;font-size:0.82em;border-left:2px solid #f39c12;padding-left:8px;margin-bottom:2px;">' +
                '<span style="color:' + pc + ';font-size:0.78em;margin-right:4px;">(' + escHtml(sp.party) + ')</span>' +
                '<span class="js-issue-sponsor" data-pk="' + sp.pk + '" style="cursor:pointer;color:#e0e0e0;">' + escHtml(sp.name) + '</span>' +
                (sp.office ? '<span style="color:#555;font-size:0.82em;margin-left:6px;">' + escHtml(sp.office) + '</span>' : '') +
                '</div>';
        });
        sponsorsHtml += '</div>';
    }

    var lensSummary = getLensSummary(bill);
    var displayBillId = (bill.bill_id && bill.bill_id.indexOf('ocd-') !== 0) ? bill.bill_id : '';
    viewer.innerHTML =
        '<div style="margin-bottom:10px;">' +
            '<div style="margin-bottom:6px;"><span style="display:inline-block;padding:2px 7px;font-size:0.72em;font-weight:600;color:#9b59b6;border:1px solid #9b59b6;border-radius:3px;margin-right:6px;">BILL</span>' +
            (displayBillId ? '<span style="font-size:0.82em;color:#aaa;">' + escHtml(displayBillId) + '</span>' : '') + '</div>' +
            '<div style="font-size:0.92em;font-weight:600;color:#e0e0e0;margin-bottom:4px;">' + escHtml(bill.title) + '</div>' +
            '<div style="font-size:0.75em;color:#666;">' +
                (bill.bill_stage ? 'Stage: ' + escHtml(bill.bill_stage.replace(/_/g,' ')) : '') +
                linkHtml +
            '</div>' +
        '</div>' +
        (lensSummary ? '<div style="padding:8px 12px;background:#1a1a2e;border-radius:4px;font-size:0.85em;color:#bbb;line-height:1.6;border-left:2px solid #9b59b6;margin-bottom:12px;">' +
            '<div style="font-size:0.72em;color:#666;margin-bottom:4px;font-weight:600;">SUMMARY</div>' +
            '<span id="issue-summary-short">' + escHtml(lensSummary.length > 200 ? lensSummary.substring(0, 198) + '\u2026' : lensSummary) + '</span>' +
            (lensSummary.length > 200 ? ' <a href="#" class="js-issue-read-more" style="color:#7eb8f7;font-size:0.9em;">read more</a>' : '') +
            '<span id="issue-summary-full" style="display:none;"></span>' +
            '</div>' : '') +
        sponsorsHtml +
        '<div id="issue-bill-focus-section" style="margin-top:12px;"><div style="color:#555;font-size:0.82em;">Loading votes...</div></div>';

    // Fetch vote/sponsor details via bill-focus API
    fetch('/api/bill-focus/?pk=' + bill.id)
        .then(function(r) { return r.json(); })
        .then(function(data) {
            var fullEl = document.getElementById('issue-summary-full');
            if (fullEl && data.bill && data.bill.full_summary) {
                fullEl.textContent = data.bill.full_summary;
            }
            var section = document.getElementById('issue-bill-focus-section');
            if (!section || data.error) { if (section) section.innerHTML = ''; return; }
            var html = '';
            var vs = data.vote_summary;
            if (vs) {
                var vsColor = vs.result === 'passed' ? '#4caf7d' : (vs.result === 'stuck_in_committee' ? '#f39c12' : (vs.result === 'status_unknown' ? '#888' : '#e74c3c'));
                var vsLabel = vs.result === 'passed' ? 'PASSED' : (vs.result === 'stuck_in_committee' ? 'STUCK IN COMMITTEE' : (vs.result === 'status_unknown' ? 'STATUS PENDING' : 'FAILED'));
                var vsDetail = (vs.yes || vs.no) ? ' \u2014 ' + vs.yes + ' yes, ' + vs.no + ' no' : '';
                html += '<div style="padding:6px 10px;border-left:3px solid ' + vsColor + ';background:rgba(0,0,0,0.2);border-radius:3px;margin-bottom:10px;font-size:0.85em;">' +
                    '<span style="color:' + vsColor + ';font-weight:700;">' + vsLabel + '</span>' + escHtml(vsDetail) +
                    (vs.date ? '<div style="color:#555;font-size:0.8em;margin-top:2px;">' + escHtml(vs.date) + '</div>' : '') +
                    '</div>';
            }
            var supporting = data.supporting || [];
            var opposing = data.opposing || [];
            var notVoting = data.not_voting || [];

            _currentBillContext = {
                billNumber: data.bill ? (data.bill.number || '') : (bill.title || ''),
                billTitle: data.bill ? (data.bill.title || '') : (bill.title || ''),
                supporting: supporting,
                opposing: opposing,
                notVoting: notVoting
            };

            if (supporting.length || opposing.length || notVoting.length) {
                html += '<div style="font-size:0.72em;color:#666;font-weight:600;text-transform:uppercase;margin-bottom:6px;">Roll Call</div>';
                if (supporting.length) {
                    var yesEmails = supporting.filter(function(v) { return v.email; }).length;
                    html += '<div style="margin-bottom:8px;"><div style="font-size:0.75em;color:#4caf7d;font-weight:600;margin-bottom:4px;display:flex;align-items:center;gap:8px;">YES (' + supporting.length + ')' +
                        (yesEmails ? ' <button class="js-ask-all" data-dir="yes" style="padding:1px 7px;font-size:0.85em;background:transparent;color:#4caf7d;border:1px solid #4caf7d;border-radius:2px;cursor:pointer;">Ask all (' + yesEmails + ')</button>' : '') +
                        '</div>';
                    supporting.forEach(function(v) { html += _issueVoteRow(v, '#4caf7d', 'yes'); });
                    html += '</div>';
                }
                if (opposing.length) {
                    var noEmails = opposing.filter(function(v) { return v.email; }).length;
                    html += '<div style="margin-bottom:8px;"><div style="font-size:0.75em;color:#e74c3c;font-weight:600;margin-bottom:4px;display:flex;align-items:center;gap:8px;">NO (' + opposing.length + ')' +
                        (noEmails ? ' <button class="js-ask-all" data-dir="no" style="padding:1px 7px;font-size:0.85em;background:transparent;color:#e74c3c;border:1px solid #e74c3c;border-radius:2px;cursor:pointer;">Ask all (' + noEmails + ')</button>' : '') +
                        '</div>';
                    opposing.forEach(function(v) { html += _issueVoteRow(v, '#e74c3c', 'no'); });
                    html += '</div>';
                }
                if (notVoting.length) {
                    html += '<div style="margin-bottom:8px;"><div style="font-size:0.75em;color:#888;font-weight:600;margin-bottom:4px;">NOT VOTING (' + notVoting.length + ')</div>';
                    notVoting.forEach(function(v) { html += _issueVoteRow(v, '#888', 'not voting'); });
                    html += '</div>';
                }
            }
            var chain = data.chain || [];
            if (chain.length) {
                html += '<div style="font-size:0.72em;color:#666;font-weight:600;text-transform:uppercase;margin-bottom:6px;margin-top:10px;">Legislative Chain</div>';
                chain.forEach(function(group) {
                    var roleColors = {sponsor:'#4caf7d', cosponsor:'#f39c12', companion:'#9b59b6', committee:'#3498db', executive:'#c0392b'};
                    var color = roleColors[group.role] || '#888';
                    html += '<div style="margin-bottom:8px;"><div style="font-size:0.75em;color:' + color + ';font-weight:600;margin-bottom:4px;">' + escHtml(group.label) + '</div>';
                    group.officials.forEach(function(off) { html += _issueSponsorRow(off, color); });
                    html += '</div>';
                });
            }
            section.innerHTML = html;
        })
        .catch(function() {
            var s = document.getElementById('issue-bill-focus-section');
            if (s) s.innerHTML = '';
        });
}

function _issueVoteRow(v, color, direction) {
    var pc = {R:'#e74c3c', D:'#3498db', L:'#f1c40f', I:'#95a5a6'}[v.party] || '#888';
    var partyLetter = v.party ? v.party.charAt(0).toUpperCase() : '?';
    var nameHtml = v.pk ? '<span class="js-issue-sponsor" data-pk="' + v.pk + '" style="cursor:pointer;color:#e0e0e0;">' + escHtml(v.name) + '</span>' : '<span style="color:#e0e0e0;">' + escHtml(v.name) + '</span>';
    var whyBtn = '';
    if (v.pk) {
        if (v.email) {
            whyBtn = ' <button class="js-ask-why" data-name="' + escHtml(v.name).replace(/"/g, '&quot;') + '" data-email="' + escHtml(v.email).replace(/"/g, '&quot;') + '" data-dir="' + escHtml(direction).replace(/"/g, '&quot;') + '" data-office="' + escHtml(v.office || '').replace(/"/g, '&quot;') + '" data-pk="' + v.pk + '" ' +
                'style="padding:0 5px;font-size:0.72em;background:transparent;color:' + color + ';border:1px solid ' + color + ';border-radius:2px;cursor:pointer;margin-left:6px;line-height:1.4;">Why?</button>';
        } else {
            whyBtn = ' <button class="js-issue-sponsor" data-pk="' + v.pk + '" ' +
                'style="padding:0 5px;font-size:0.72em;background:transparent;color:' + color + ';border:1px solid ' + color + ';border-radius:2px;cursor:pointer;margin-left:6px;line-height:1.4;">Contact</button>';
        }
    }
    return '<div style="padding:2px 0;font-size:0.82em;border-left:2px solid ' + color + ';padding-left:8px;margin-bottom:2px;display:flex;align-items:center;">' +
        '<span style="color:' + pc + ';font-size:0.78em;margin-right:4px;">(' + partyLetter + ')</span>' + nameHtml +
        (v.office ? '<span style="color:#555;font-size:0.82em;margin-left:6px;">' + escHtml(v.office) + '</span>' : '') +
        whyBtn +
        '</div>';
}

function _issueSponsorRow(off, color) {
    var pc = {R:'#e74c3c', D:'#3498db', L:'#f1c40f', I:'#95a5a6'}[off.party] || '#888';
    var partyLetter = off.party ? off.party.charAt(0).toUpperCase() : '?';
    var chairBadge = off.role === 'committee_chair' ? '<span style="color:#d4a843;font-size:0.7em;font-weight:600;margin-left:6px;">CHAIR</span>' : '';
    return '<div style="padding:2px 0;font-size:0.82em;border-left:2px solid ' + color + ';padding-left:8px;margin-bottom:2px;">' +
        '<span style="color:' + pc + ';font-size:0.78em;margin-right:4px;">(' + partyLetter + ')</span>' +
        (off.pk ? '<span class="js-issue-sponsor" data-pk="' + off.pk + '" style="cursor:pointer;color:#e0e0e0;">' + escHtml(off.name) + '</span>' :
                  '<span style="color:#e0e0e0;">' + escHtml(off.name) + '</span>') + chairBadge +
        (off.office ? '<span style="color:#555;font-size:0.82em;margin-left:6px;">' + escHtml(off.office) + '</span>' : '') +
        (off.county ? '<span style="color:#555;font-size:0.75em;margin-left:4px;">(' + escHtml(off.county) + ' Co.)</span>' : '') +
        '</div>';
}

function _buildEmailContent(name, direction, office) {
    var ctx = _currentBillContext;
    if (!ctx) return {subject: '', body: ''};
    var billNum = ctx.billNumber || 'this bill';
    var billTitle = ctx.billTitle || '';
    var subject = 'Question about your vote on ' + billNum;
    var dirLabel = direction === 'not voting' ? 'did not vote' : 'voted ' + direction;
    var shortTitle = billTitle ? billTitle.split(/\.\s/)[0] : '';
    if (shortTitle.length > 120) shortTitle = shortTitle.slice(0, 120).replace(/\s+\S*$/, '') + '...';
    var body = 'Dear ' + name + ',\n\n' +
        'I am writing regarding ' + billNum + (shortTitle ? ' — ' + shortTitle : '') + '.\n\n' +
        'You ' + dirLabel + ' on this bill and I would like to understand your reasoning. ' +
        'Could you please explain why you voted this way?\n\n' +
        'Thank you for your time and service.';
    return {subject: subject, body: body};
}

function askWhyVoted(name, email, direction, office, officialPk, btn) {
    if (btn && btn.disabled) return;
    var content = _buildEmailContent(name, direction, office);
    if (btn) { btn.disabled = true; btn.textContent = 'Sending...'; }
    var payload = { to_email: email, subject: content.subject, body: content.body };
    if (officialPk) payload.official_pk = officialPk;
    fetch('/api/send-email/', {
        method: 'POST',
        headers: {'Content-Type': 'application/json', 'X-CSRFToken': getCookie('csrftoken')},
        body: JSON.stringify(payload)
    })
    .then(function(r) { return r.json(); })
    .then(function(data) {
        if (data.success) {
            if (btn) { btn.textContent = 'Sent'; btn.style.color = '#4caf7d'; btn.style.borderColor = '#4caf7d'; }
        } else {
            _showEmailFailToast(email, data.error || 'Daily sending limit reached');
            if (btn) { btn.textContent = 'Queued'; btn.style.color = '#f39c12'; btn.style.borderColor = '#f39c12'; }
        }
    })
    .catch(function() {
        _showEmailFailToast(email, 'Could not reach server');
        if (btn) { btn.textContent = 'Queued'; btn.style.color = '#f39c12'; btn.style.borderColor = '#f39c12'; }
    });
}

function askWhyVotedAll(direction, btn) {
    var ctx = _currentBillContext;
    if (!ctx || !btn) return;
    var voters;
    if (direction === 'yes') voters = ctx.supporting;
    else if (direction === 'no') voters = ctx.opposing;
    else voters = ctx.notVoting;
    var withEmail = voters.filter(function(v) { return v.email; });
    if (!withEmail.length) return;
    btn.disabled = true; btn.textContent = 'Sending...';
    var sent = 0;
    withEmail.forEach(function(v) {
        var content = _buildEmailContent(v.name, direction, v.office);
        var payload = { to_email: v.email, subject: content.subject, body: content.body };
        if (v.pk) payload.official_pk = v.pk;
        fetch('/api/send-email/', {
            method: 'POST',
            headers: {'Content-Type': 'application/json', 'X-CSRFToken': getCookie('csrftoken')},
            body: JSON.stringify(payload)
        }).then(function(r) { return r.json(); })
        .then(function(data) {
            sent++;
            if (data.method === 'none' || !data.success) {
                _showEmailFailToast(v.email, data.error || 'Daily sending limit reached');
            }
            if (sent === withEmail.length) {
                btn.textContent = 'Sent to ' + sent;
                btn.style.color = '#4caf7d'; btn.style.borderColor = '#4caf7d';
            }
        });
    });
}

function exitIssueMode() {
    _issueMode = false;
    _activeIssueId = null;
    _activeIssueParentId = null;
    _issueBills = [];
    document.getElementById('state-surface').classList.remove('issue-open');
    document.getElementById('issue-mode').style.display = 'none';
    document.getElementById('panel-header').style.display = '';
    document.getElementById('evidence-mode').style.display = '';
    if (!panelOfficialPk) {
        document.getElementById('state-surface').classList.remove('panel-open');
        document.getElementById('evidence-panel').style.display = '';
        document.getElementById('panel-placeholder').style.display = '';
    }
}

function issueOpenSponsor(pk) {
    exitIssueMode();
    openPanel(pk);
}

function issueCheckChanged() {
    var checked = document.querySelectorAll('#issue-bill-list .issue-bill-check:checked');
    document.getElementById('issue-email-reps-btn').style.display = checked.length > 0 ? 'inline-block' : 'none';
    var all = document.querySelectorAll('#issue-bill-list .issue-bill-check');
    document.getElementById('issue-select-all').checked = checked.length === all.length && all.length > 0;
}

function issueSelectAllChanged() {
    var on = document.getElementById('issue-select-all').checked;
    document.querySelectorAll('#issue-bill-list .issue-bill-check').forEach(function(cb) { cb.checked = on; });
    issueCheckChanged();
}

function _recordBillPreference(billPk, stance, btn) {
    fetch('/api/bill-preference/', {
        method: 'POST',
        headers: {'Content-Type': 'application/json', 'X-CSRFToken': getCookie('csrftoken')},
        body: JSON.stringify({ bill_pk: billPk, stance: stance })
    }).then(function(r) { return r.json(); })
    .then(function(data) {
        if (data.error === 'login_required') return;
        // Show encounter counter near button
        var counterEl = btn ? btn.parentElement.querySelector('.pref-counter') : null;
        if (!counterEl && btn) {
            counterEl = document.createElement('span');
            counterEl.className = 'pref-counter';
            counterEl.style.cssText = 'font-size:0.65em;color:#888;margin-left:6px;';
            btn.parentElement.appendChild(counterEl);
        }
        if (counterEl && data.encounter_count) {
            counterEl.textContent = data.encounter_count + '/' + data.threshold;
        }
        if (data.auto_email_just_fired) {
            _showAutoEmailNotification(data.emails_sent);
        }
    }).catch(function() {});
}

function _showAutoEmailNotification(emails) {
    var names = emails.map(function(e) { return e.name; }).join(', ');
    var toast = document.createElement('div');
    toast.style.cssText = 'position:fixed;top:20px;right:20px;z-index:10000;background:#1a3a2a;border:1px solid #4caf7d;color:#e0e0e0;padding:16px 20px;border-radius:8px;max-width:380px;font-size:0.88rem;box-shadow:0 4px 20px rgba(0,0,0,0.5);';
    toast.innerHTML = '<div style="font-weight:700;color:#4caf7d;margin-bottom:6px;">Auto-Email Sent</div>' +
        '<div>This bill matters to you. Emails sent to ' + emails.length + ' official' + (emails.length !== 1 ? 's' : '') + ':</div>' +
        '<div style="color:#aaa;margin-top:4px;font-size:0.82em;">' + names + '</div>' +
        '<div style="text-align:right;margin-top:8px;"><span class="js-dismiss" style="cursor:pointer;color:#666;font-size:0.8em;">Dismiss</span></div>';
    document.body.appendChild(toast);
    setTimeout(function() { if (toast.parentElement) toast.remove(); }, 8000);
}

function issueSupportBill(idx, btn) {
    var bill = _issueBills[idx];
    if (!bill || !bill.sponsors || !bill.sponsors.length) return;
    _recordBillPreference(bill.id, 'support', btn);
    var sp = bill.sponsors[0];
    if (!sp.email) {
        if (sp.website) { window.open(sp.website, '_blank'); }
        else { issueOpenSponsor(sp.pk); }
        return;
    }
    var subject = 'Support for ' + bill.title;
    var body = 'Dear ' + sp.name + ',\n\nI\'m writing to express my support for ' + bill.title + '. I believe this legislation is important for our community.\n\nPlease continue to champion this bill.\n\nThank you.';
    _sendIssueEmail(sp.email, subject, body, btn, sp.pk);
}

function issueOpposeBill(idx, btn) {
    var bill = _issueBills[idx];
    if (!bill || !bill.sponsors || !bill.sponsors.length) return;
    _recordBillPreference(bill.id, 'oppose', btn);
    var sp = bill.sponsors[0];
    if (!sp.email) {
        if (sp.website) { window.open(sp.website, '_blank'); }
        else { issueOpenSponsor(sp.pk); }
        return;
    }
    var subject = 'Concerns about ' + bill.title;
    var body = 'Dear ' + sp.name + ',\n\nI\'m writing to express my concerns about ' + bill.title + '. I urge you to reconsider this legislation.\n\nThank you for your time.';
    _sendIssueEmail(sp.email, subject, body, btn, sp.pk);
}

function _sendIssueEmail(email, subject, body, btn, officialPk) {
    var origText = btn ? btn.textContent : '';
    if (btn) { btn.textContent = 'Sending...'; btn.disabled = true; }
    var payload = { to_email: email, subject: subject, body: body };
    if (officialPk) payload.official_pk = officialPk;
    fetch('/api/send-email/', {
        method: 'POST',
        headers: {'Content-Type': 'application/json', 'X-CSRFToken': getCookie('csrftoken')},
        body: JSON.stringify(payload)
    }).then(function(r) { return r.json(); })
    .then(function(data) {
        if (data.method === 'none' || !data.success) {
            _showEmailFailToast(email, data.error || 'Daily sending limit reached');
            if (btn) { btn.textContent = origText; btn.disabled = false; }
        } else {
            if (btn) { btn.textContent = 'Sent'; btn.style.opacity = '0.6'; }
        }
    })
    .catch(function() {
        _showEmailFailToast(email, 'Could not reach server');
        if (btn) { btn.textContent = origText; btn.disabled = false; }
    });
}

function _showEmailFailToast(email, reason) {
    var toast = document.createElement('div');
    toast.style.cssText = 'position:fixed;top:20px;right:20px;z-index:10000;background:#3a2a1a;border:1px solid #f39c12;color:#e0e0e0;padding:16px 20px;border-radius:8px;max-width:400px;font-size:0.88rem;box-shadow:0 4px 20px rgba(0,0,0,0.5);';
    toast.innerHTML = '<div style="font-weight:700;color:#f39c12;margin-bottom:6px;">Email queued — server busy</div>' +
        '<div style="font-size:0.82em;color:#aaa;margin-bottom:6px;">' + escHtml(reason) + '</div>' +
        '<div>Your stance has been recorded. The email to <strong>' + escHtml(email) + '</strong> will send when the daily limit resets.</div>' +
        '<div style="text-align:right;margin-top:8px;"><span class="js-dismiss" style="cursor:pointer;color:#666;font-size:0.8em;">Dismiss</span></div>';
    document.body.appendChild(toast);
    setTimeout(function() { if (toast.parentElement) toast.remove(); }, 8000);
}

function issueEmailMyReps() {
    var checked = document.querySelectorAll('#issue-bill-list .issue-bill-check:checked');
    if (!checked.length || !_myReps.length) return;
    var issueTitle = document.getElementById('issue-mode-title').textContent;
    var billLines = [];
    checked.forEach(function(cb) {
        var idx = parseInt(cb.dataset.billIdx);
        var b = _issueBills[idx];
        if (b) billLines.push('  - ' + b.title);
    });
    var sent = 0, total = _myReps.length;
    var btn = document.getElementById('issue-email-reps-btn');
    btn.textContent = 'Sending...'; btn.disabled = true;
    _myReps.forEach(function(rep) {
        var subject = issueTitle + ' \u2014 legislation that matters';
        var body = 'Dear ' + rep.name + ',\n\nI\'m writing about ' + issueTitle + '. I support the following legislation and urge you to back similar measures:\n\n' +
            billLines.join('\n') + '\n\nPlease support legislation that addresses ' + issueTitle + ' for our community.\n\nThank you.';
        fetch('/api/send-email/', {
            method: 'POST',
            headers: {'Content-Type': 'application/json', 'X-CSRFToken': getCookie('csrftoken')},
            body: JSON.stringify({ to_email: rep.email, subject: subject, body: body, official_pk: rep.pk })
        }).then(function(r) { return r.json(); })
        .then(function(data) {
            sent++;
            if (data.method === 'none' || !data.success) {
                window.open('mailto:' + encodeURIComponent(rep.email) + '?subject=' + encodeURIComponent(subject) + '&body=' + encodeURIComponent(body), '_blank');
            }
            if (sent === total) {
                btn.textContent = 'Sent to ' + total + ' rep' + (total !== 1 ? 's' : '');
                btn.disabled = false;
                setTimeout(function() { btn.textContent = 'Email My Reps'; }, 3000);
            }
        });
    });
}

function openImageLightbox(src) {
    var overlay = document.createElement('div');
    overlay.style.cssText = 'position:fixed;top:0;left:0;width:100%;height:100%;background:rgba(0,0,0,0.85);z-index:99999;display:flex;align-items:center;justify-content:center;cursor:pointer;';
    var img = document.createElement('img');
    img.src = src;
    img.style.cssText = 'max-width:90vw;max-height:90vh;border-radius:6px;box-shadow:0 0 30px rgba(0,0,0,0.5);';
    overlay.appendChild(img);
    overlay.addEventListener('click', function() { overlay.remove(); });
    document.addEventListener('keydown', function handler(e) {
        if (e.key === 'Escape') { overlay.remove(); document.removeEventListener('keydown', handler); }
    });
    document.body.appendChild(overlay);
}

// Auto-open a bill if ?bill=<pk> is in the URL (linked from homepage hot bills)
(function() {
    var params = new URLSearchParams(window.location.search);
    var billPk = params.get('bill');
    if (!billPk) return;
    // Fetch the bill via issue_bills_api pks param, then open it
    fetch('/api/issues/0/bills/?pks=' + billPk)
        .then(function(r) { return r.json(); })
        .then(function(data) {
            var bills = data.bills || [];
            if (!bills.length) return;
            _issueBills = bills;
            _issueMode = true;
            var surface = document.getElementById('state-surface');
            surface.classList.add('panel-open');
            surface.classList.add('issue-open');
            document.getElementById('panel-header').style.display = 'none';
            document.getElementById('evidence-mode').style.display = 'none';
            var bm4 = document.getElementById('bills-mode'); if (bm4) bm4.style.display = 'none';
            var rm4 = document.getElementById('rulings-mode'); if (rm4) rm4.style.display = 'none';
            var re4 = document.getElementById('research-mode'); if (re4) re4.style.display = 'none';
            document.getElementById('issue-mode').style.display = 'flex';
            document.getElementById('panel-placeholder').style.display = 'none';
            document.getElementById('evidence-panel').style.display = 'flex';
            document.getElementById('issue-mode-title').textContent = bills[0].title || 'Bill';
            document.getElementById('issue-bill-count').textContent = '';
            document.getElementById('issue-drill-pills').innerHTML = '';
            document.getElementById('issue-select-all').checked = false;
            document.getElementById('issue-email-reps-btn').style.display = 'none';
            renderIssueBills(bills);
            openIssueBillViewer(bills[0]);
        });
})();

function showDonorDetail(name) {
    // Remove any existing popup
    var old = document.querySelector('.donor-overlay');
    if (old) old.remove();
    old = document.querySelector('.donor-detail-popup');
    if (old) old.remove();

    var overlay = document.createElement('div');
    overlay.className = 'donor-overlay';
    overlay.onclick = function() { overlay.remove(); popup.remove(); };
    document.body.appendChild(overlay);

    var popup = document.createElement('div');
    popup.className = 'donor-detail-popup';
    popup.innerHTML = '<div style="color:#888;font-size:0.82em;">Loading&hellip;</div>';
    document.body.appendChild(popup);

    var partyColors = {republican:'#e74c3c', democrat:'#3498db', democratic:'#3498db', libertarian:'#f1c40f', green:'#27ae60', independent:'#95a5a6'};

    fetch('/api/donor-detail/' + _stateCode.toUpperCase() + '/?name=' + encodeURIComponent(name))
        .then(function(r) { return r.json(); })
        .then(function(data) {
            var info = data.info || {};
            var totalStr = '$' + Math.round(data.total).toLocaleString();
            var html = '<h3>' + data.name + '</h3>';
            html += '<div class="donor-meta">';
            if (info.is_pac) html += '<strong>PAC</strong><br>';
            if (info.city && info.state) html += info.city + ', ' + info.state + '<br>';
            else if (info.state) html += info.state + '<br>';
            if (info.employer) html += info.employer;
            if (info.occupation) html += (info.employer ? ' — ' : '') + info.occupation;
            if (info.employer || info.occupation) html += '<br>';
            html += 'Total: <span style="color:#e8a838;font-weight:600;">' + totalStr + '</span>';
            html += '</div>';
            html += '<div style="font-size:0.75em;color:#666;text-transform:uppercase;letter-spacing:0.05em;margin-bottom:6px;">Gave to:</div>';
            data.recipients.forEach(function(r) {
                var pc = partyColors[(r.party||'').toLowerCase()] || '#555';
                var amt = '$' + Math.round(r.amount).toLocaleString();
                html += '<div class="donor-recipient">' +
                    '<div><span class="dr-party" style="background:' + pc + ';"></span>' +
                    '<span class="dr-name" data-pk="' + r.official_pk + '">' + r.official_name + '</span>' +
                    '<span class="dr-office"> — ' + r.office + '</span></div>' +
                    '<span class="dr-amt">' + amt + '</span>' +
                    '</div>';
            });
            popup.innerHTML = html;
        })
        .catch(function() {
            popup.innerHTML = '<div style="color:#c0392b;">Could not load donor info.</div>';
        });
}

// ---- Auto-open official from ?highlight=PK ----
(function() {
    var params = new URLSearchParams(window.location.search);
    var hpk = params.get('highlight');
    if (!hpk) return;
    var level = params.get('level') || '';

    function snapToRow() {
        var row = document.querySelector('.county-row[data-official-pk="' + hpk + '"]');
        if (!row) return;
        setTimeout(function() {
            row.scrollIntoView({ behavior: 'smooth', block: 'center' });
            row.style.outline = '2px solid #7eb8f7';
            openPanel(parseInt(hpk));
        }, 300);
    }

    // Row might already exist if group was pre-expanded
    var existing = document.querySelector('.county-row[data-official-pk="' + hpk + '"]');
    if (existing) { snapToRow(); return; }

    // Need to load the level group first via toggleGroup
    if (level) {
        var header = document.querySelector('.level-group-header[data-level="' + level + '"]');
        if (header) {
            toggleGroup(level);
            // Wait for AJAX to complete, then snap
            var attempts = 0;
            var check = setInterval(function() {
                attempts++;
                if (document.querySelector('.county-row[data-official-pk="' + hpk + '"]')) {
                    clearInterval(check);
                    snapToRow();
                } else if (attempts > 30) {
                    clearInterval(check);
                }
            }, 200);
        }
    }
})();

/* ── Delegated event listeners for _state_group_rows partial ── */
document.addEventListener('click', function(e) {
    var el = e.target.closest('[data-action]');
    if (!el) return;
    var action = el.getAttribute('data-action');
    if (action === 'toggle-locality') {
        toggleLocality(el);
    } else if (action === 'name-click') {
        handleNameClick(e, parseInt(el.dataset.pk));
    } else if (action === 'vacant-click') {
        handleVacantClick(e, parseInt(el.dataset.districtPk));
    } else if (action === 'open-ama') {
        e.stopPropagation();
        openAmaBox(parseInt(el.dataset.officialPk), el);
    } else if (action === 'toggle-group') {
        toggleGroup(el.dataset.level);
    }
    // Challenge button (dynamic, class-based)
    var chBtn = e.target.closest('.challenge-btn');
    if (chBtn) {
        e.stopPropagation();
        handleChallengeClick(chBtn.dataset.incumbentPk);
    }
});

/* ── Delegated listeners for state.html UI elements ── */
(function() {
    var ids = {
        'edit-mode-btn': function() { toggleEditMode(); },
        'collapse-all-btn': function() { collapseAllGroups(); },
        'cand-toggle-btn': function() { toggleCandidates(); },
        'tooltip-toggle-btn': function() { toggleTooltips(); },
        'media-filter-btn': function() { cycleMediaFilter(); },
        'ama-toggle-btn': function() { toggleAmaMode(); },
        'contact-ctx-save-btn': function() { contactCtxSave(); },
        'panel-close': function() { closePanel(); },
        'research-go-btn': function() { runResearchFeed(); },
        'research-load-btn': function() { loadResearchUrl(); },
        'manual-paste-btn': function() { applyManualPaste(); },
        'issue-email-reps-btn': function() { issueEmailMyReps(); },
        'exit-issue-btn': function() { exitIssueMode(); },
        'ama-close-btn': function() { closeAmaBox(); },
        'ama-send-btn': function() { sendAmaQuestions(); },
        'county-select-inline': null,
        'hot-bills-btn-inline': function() { if (typeof openHotBills === 'function') openHotBills(); }
    };
    Object.keys(ids).forEach(function(id) {
        var el = document.getElementById(id);
        if (el && ids[id]) el.addEventListener('click', ids[id]);
    });
    // County select (inline version on state page)
    var csi = document.getElementById('county-select-inline');
    if (csi) {
        csi.addEventListener('change', function() {
            if (this.value) window.location.href = '/state/' + this.dataset.state + '/county/' + encodeURIComponent(this.value) + '/';
        });
    }
    // Tab buttons
    document.querySelectorAll('.panel-tab-btn[data-tab]').forEach(function(btn) {
        btn.addEventListener('click', function() { switchPanelTab(this.dataset.tab); });
    });
    // Ruling filter buttons
    document.querySelectorAll('.ruling-filter-btn[data-cat]').forEach(function(btn) {
        btn.addEventListener('click', function() { filterRulings(this.dataset.cat, this); });
    });
    // Issue select-all checkbox
    var issueAll = document.getElementById('issue-select-all');
    if (issueAll) issueAll.addEventListener('change', function() { issueSelectAllChanged(); });
    // Rulings show-affirmed checkbox
    var rulingsAffirmed = document.getElementById('rulings-show-affirmed');
    if (rulingsAffirmed) rulingsAffirmed.addEventListener('change', function() { renderRulingsList(window._cachedRulings || []); });
    // Research show-dismissed checkbox
    var resDismissed = document.getElementById('research-show-dismissed');
    if (resDismissed) resDismissed.addEventListener('change', function() { toggleDismissed('research'); });
    // Research query Enter key
    var resQuery = document.getElementById('research-query');
    if (resQuery) resQuery.addEventListener('keydown', function(e) { if (e.key === 'Enter') { e.preventDefault(); runResearchFeed(); } });
    // Research URL Enter key
    var resUrl = document.getElementById('research-url-input');
    if (resUrl) resUrl.addEventListener('keydown', function(e) { if (e.key === 'Enter') { e.preventDefault(); loadResearchUrl(); } });
    // Context menu hover effects
    document.querySelectorAll('.ctx-menu-item').forEach(function(el) {
        el.addEventListener('mouseover', function() { this.style.background = '#3a3a4e'; });
        el.addEventListener('mouseout', function() { this.style.background = 'none'; });
    });

    /* ── Delegated click/change handlers (converted from inline) ── */

    // Evidence panel
    document.addEventListener('click', function(e) {
        var el;
        // Delete evidence
        if ((el = e.target.closest('.js-del-evidence'))) {
            deleteEvidence(parseInt(el.dataset.evid), el);
            return;
        }
        // Evidence verdict toggle (editorial)
        if ((el = e.target.closest('.ev-verdict-toggle'))) {
            toggleEvidenceVerdict(el);
            return;
        }
        // User verdict toggle (personal)
        if ((el = e.target.closest('.ev-user-verdict'))) {
            toggleUserVerdict(el);
            return;
        }
        // Verdict view switch
        if ((el = e.target.closest('.js-verdict-view-btn'))) {
            switchVerdictView(el.dataset.view);
            return;
        }
        // Image lightbox
        if ((el = e.target.closest('.js-lightbox-img'))) {
            openImageLightbox(el.src);
            return;
        }
        // Evidence "Show more"
        if ((el = e.target.closest('.js-ev-show-more'))) {
            e.preventDefault();
            var container = el.closest('.ev-text');
            if (container && container.dataset.full) {
                container.textContent = container.dataset.full;
            }
            return;
        }

        // Bill panel
        // Bill contents toggle
        if ((el = e.target.closest('.js-bill-toggle'))) {
            var content = el.nextElementSibling;
            var arrow = el.querySelector('span');
            if (content.style.display === 'none') {
                content.style.display = 'block';
                if (arrow) arrow.textContent = '\u25BE';
            } else {
                content.style.display = 'none';
                if (arrow) arrow.textContent = '\u25B8';
            }
            return;
        }
        // Bill verdict
        if ((el = e.target.closest('.js-bill-verdict'))) {
            submitBillVerdict(parseInt(el.dataset.billid), el.dataset.verdict);
            return;
        }
        // Ask all (bill + issue mode share this class)
        if ((el = e.target.closest('.js-ask-all'))) {
            askWhyVotedAll(el.dataset.dir, el);
            return;
        }
        // Open panel (bill vote rows + sponsor rows)
        if ((el = e.target.closest('.js-open-panel'))) {
            openPanel(parseInt(el.dataset.pk));
            return;
        }
        // Ask why voted (bill vote rows)
        if ((el = e.target.closest('.js-ask-why'))) {
            askWhyVoted(el.dataset.name, el.dataset.email, el.dataset.dir, el.dataset.office, parseInt(el.dataset.pk), el);
            return;
        }

        // Rulings
        if ((el = e.target.closest('.ruling-item[data-pk]'))) {
            openRuling(parseInt(el.dataset.pk));
            return;
        }

        // Research panel
        if ((el = e.target.closest('.js-research-verdict'))) {
            submitResearchVerdict(el.dataset.verdict);
            return;
        }
        if ((el = e.target.closest('.js-apply-paste'))) {
            applyManualPaste();
            return;
        }
        if ((el = e.target.closest('#replace-text-btn'))) {
            showReplaceTextArea();
            return;
        }
        if ((el = e.target.closest('.js-apply-pasted'))) {
            applyPastedText();
            return;
        }

        // News/research stop-propagation links
        if ((el = e.target.closest('.js-stop-prop'))) {
            e.stopPropagation();
            return;
        }
        // Dismiss buttons on news/research items
        if ((el = e.target.closest('.dismiss-btn'))) {
            e.stopPropagation();
            return;
        }

        // Contact edit context menu
        if ((el = e.target.closest('.ctx-item[data-action="edit-contact"]'))) {
            openContactEdit(el.dataset.field);
            return;
        }
        if ((el = e.target.closest('.ctx-item[data-action="clear-contact"]'))) {
            clearContactField(el.dataset.field);
            return;
        }

        // Issue mode
        if ((el = e.target.closest('.js-issue-sponsor'))) {
            e.stopPropagation();
            issueOpenSponsor(parseInt(el.dataset.pk));
            return;
        }
        if ((el = e.target.closest('.js-issue-support'))) {
            e.stopPropagation();
            issueSupportBill(parseInt(el.dataset.idx), el);
            return;
        }
        if ((el = e.target.closest('.js-issue-oppose'))) {
            e.stopPropagation();
            issueOpposeBill(parseInt(el.dataset.idx), el);
            return;
        }
        if ((el = e.target.closest('.js-issue-read-more'))) {
            e.preventDefault();
            var shortEl = document.getElementById('issue-summary-short');
            var fullEl = document.getElementById('issue-summary-full');
            if (shortEl) shortEl.style.display = 'none';
            el.style.display = 'none';
            if (fullEl) fullEl.style.display = 'inline';
            return;
        }

        // Toast dismiss spans
        if ((el = e.target.closest('.js-dismiss'))) {
            var toast = el.parentElement ? el.parentElement.parentElement : null;
            if (toast) toast.remove();
            return;
        }

        // Direct report name click → navigate to official page
        if ((el = e.target.closest('.dr-name[data-pk]'))) {
            window.location.href = '/official/' + el.dataset.pk + '/';
            return;
        }
    });

    // Delegated change events
    document.addEventListener('change', function(e) {
        var el = e.target;
        // AMA custom checkbox
        if (el.id === 'ama-custom-check') {
            var wrap = document.getElementById('ama-custom-wrap');
            if (wrap) wrap.style.display = el.checked ? 'block' : 'none';
            return;
        }
        // Issue bill checkbox
        if (el.classList.contains('issue-bill-check')) {
            e.stopPropagation();
            issueCheckChanged();
            return;
        }
    });
})();

/* ── State Calendar ──────────────────────────────────────────────── */
(function() {
    var btn = document.getElementById('state-cal-btn');
    if (!btn) return;

    var calEl = document.getElementById('state-calendar');
    var tableEl = document.getElementById('officials-table');
    var filterBar = document.getElementById('factoid-filter-bar');
    var calActive = false;
    var _events = [];
    var _loaded = false;
    var _calYear, _calMonth, _selectedDate = null;

    var MONTHS = ['January','February','March','April','May','June','July','August','September','October','November','December'];
    var DAYS = ['Su','Mo','Tu','We','Th','Fr','Sa'];

    btn.addEventListener('click', function() {
        calActive = !calActive;
        if (calActive) {
            tableEl.style.display = 'none';
            if (filterBar) filterBar.style.display = 'none';
            calEl.style.display = 'block';
            btn.style.background = '#7eb8ff';
            btn.style.color = '#12121e';
            if (!_loaded) loadStateCal();
        } else {
            tableEl.style.display = '';
            if (filterBar) filterBar.style.display = '';
            calEl.style.display = 'none';
            btn.style.background = 'transparent';
            btn.style.color = '#7eb8ff';
            // Restore info boxes if showing event detail
            if (typeof window._dismissStateEventDetail === 'function') {
                window._dismissStateEventDetail();
            }
        }
    });

    function loadStateCal() {
        _loaded = true;
        var now = new Date();
        _calYear = now.getFullYear();
        _calMonth = now.getMonth();
        document.getElementById('scal-list').innerHTML = '<div style="color:#888;font-size:0.82em;padding:12px;">Loading calendar...</div>';
        fetch('/api/state-calendar/' + _stateCode + '/')
            .then(function(r) { return r.json(); })
            .then(function(data) {
                _events = data.events || [];
                // Populate county filter
                var sel = document.getElementById('scal-county-filter');
                (data.counties || []).forEach(function(c) {
                    var opt = document.createElement('option');
                    opt.value = c;
                    opt.textContent = c + ' County';
                    sel.appendChild(opt);
                });
                renderStateCal();
            })
            .catch(function() {
                document.getElementById('scal-list').innerHTML = '<div style="color:#c0392b;font-size:0.82em;padding:12px;">Failed to load calendar.</div>';
            });
    }

    // Filters
    document.getElementById('scal-county-filter').addEventListener('change', function() { _selectedDate = null; renderStateCal(); });
    document.getElementById('scal-cat-filter').addEventListener('change', function() { _selectedDate = null; renderStateCal(); });
    var _searchTimer;
    document.getElementById('scal-search').addEventListener('input', function() {
        clearTimeout(_searchTimer);
        _searchTimer = setTimeout(function() { _selectedDate = null; renderStateCal(); }, 250);
    });
    document.getElementById('scal-prev').addEventListener('click', function() {
        _calMonth--;
        if (_calMonth < 0) { _calMonth = 11; _calYear--; }
        _selectedDate = null;
        renderStateCal();
    });
    document.getElementById('scal-next').addEventListener('click', function() {
        _calMonth++;
        if (_calMonth > 11) { _calMonth = 0; _calYear++; }
        _selectedDate = null;
        renderStateCal();
    });

    function getFiltered() {
        var county = document.getElementById('scal-county-filter').value;
        var cat = document.getElementById('scal-cat-filter').value;
        var q = document.getElementById('scal-search').value.toLowerCase().trim();
        return _events.filter(function(e) {
            if (county && e.county !== county) return false;
            if (cat && e.category !== cat) return false;
            if (q && (e.title || '').toLowerCase().indexOf(q) === -1 &&
                     (e.county || '').toLowerCase().indexOf(q) === -1 &&
                     (e.meeting_body || '').toLowerCase().indexOf(q) === -1 &&
                     (e.description || '').toLowerCase().indexOf(q) === -1) return false;
            return true;
        });
    }

    function renderStateCal() {
        var filtered = getFiltered();
        document.getElementById('scal-count').textContent = filtered.length + ' event' + (filtered.length !== 1 ? 's' : '');

        // Month label
        document.getElementById('scal-month-label').textContent = MONTHS[_calMonth] + ' ' + _calYear;

        // Build date→events map for this month
        var monthPrefix = _calYear + '-' + String(_calMonth + 1).padStart(2, '0');
        var dateMap = {};
        filtered.forEach(function(e) {
            if (e.start_date && e.start_date.substring(0, 7) === monthPrefix) {
                if (!dateMap[e.start_date]) dateMap[e.start_date] = [];
                dateMap[e.start_date].push(e);
            }
        });

        // Calendar grid
        var grid = document.getElementById('scal-grid');
        var html = '';
        DAYS.forEach(function(d) { html += '<div class="scal-hdr">' + d + '</div>'; });
        var firstDay = new Date(_calYear, _calMonth, 1).getDay();
        var daysInMonth = new Date(_calYear, _calMonth + 1, 0).getDate();
        var prevDays = new Date(_calYear, _calMonth, 0).getDate();
        var today = new Date();
        var todayStr = today.getFullYear() + '-' + String(today.getMonth() + 1).padStart(2, '0') + '-' + String(today.getDate()).padStart(2, '0');

        for (var i = firstDay - 1; i >= 0; i--) {
            html += '<div class="scal-day other">' + (prevDays - i) + '</div>';
        }
        for (var d = 1; d <= daysInMonth; d++) {
            var ds = _calYear + '-' + String(_calMonth + 1).padStart(2, '0') + '-' + String(d).padStart(2, '0');
            var evs = dateMap[ds] || [];
            var cls = 'scal-day';
            if (ds === todayStr) cls += ' today';
            if (evs.length) cls += ' has-events';
            if (ds === _selectedDate) cls += ' selected';
            var dots = '';
            if (evs.length) {
                var cats = {};
                evs.forEach(function(e) { cats[e.category] = true; });
                dots = '<div class="scal-dots">';
                if (cats.meeting) dots += '<div class="scal-dot dot-m"></div>';
                if (cats.election) dots += '<div class="scal-dot dot-e"></div>';
                if (cats.community) dots += '<div class="scal-dot dot-c"></div>';
                if (cats.info) dots += '<div class="scal-dot dot-i"></div>';
                if (cats.candidate) dots += '<div class="scal-dot dot-cand"></div>';
                dots += '</div>';
            }
            html += '<div class="' + cls + '" data-date="' + ds + '">' + d + dots + '</div>';
        }
        var total = firstDay + daysInMonth;
        var rem = total % 7;
        if (rem) for (var n = 1; n <= 7 - rem; n++) {
            html += '<div class="scal-day other">' + n + '</div>';
        }
        grid.innerHTML = html;

        // Click handler for days
        grid.querySelectorAll('.scal-day.has-events').forEach(function(el) {
            el.addEventListener('click', function() {
                _selectedDate = _selectedDate === el.dataset.date ? null : el.dataset.date;
                renderStateCal();
            });
        });

        // Event list
        renderStateCalList(filtered, monthPrefix);
    }

    function fmtTime(t) {
        if (!t) return '';
        var parts = t.split(':');
        var h = parseInt(parts[0]), m = parts[1];
        var ampm = h >= 12 ? 'PM' : 'AM';
        h = h % 12 || 12;
        return h + ':' + m + ' ' + ampm;
    }

    function renderStateCalList(filtered, monthPrefix) {
        // Close detail panel when list re-renders (date/filter change)
        closeScalDetail();
        var list = document.getElementById('scal-list');
        var today = new Date();
        var todayStr = today.getFullYear() + '-' + String(today.getMonth() + 1).padStart(2, '0') + '-' + String(today.getDate()).padStart(2, '0');

        // If a date is selected, show only that date; otherwise show month's upcoming
        var visible;
        if (_selectedDate) {
            visible = filtered.filter(function(e) { return e.start_date === _selectedDate; });
        } else {
            visible = filtered.filter(function(e) {
                return e.start_date && e.start_date.substring(0, 7) === monthPrefix && e.start_date >= todayStr;
            });
        }
        visible.sort(function(a, b) { return (a.start_date + (a.start_time || '')) < (b.start_date + (b.start_time || '')) ? -1 : 1; });

        if (!visible.length) {
            list.innerHTML = '<div style="color:#666;font-size:0.82em;padding:12px;">No events ' + (_selectedDate ? 'on this date' : 'this month') + '.</div>';
            return;
        }

        // Group by date
        var groups = {};
        var order = [];
        visible.forEach(function(e) {
            var d = e.start_date;
            if (!groups[d]) { groups[d] = []; order.push(d); }
            groups[d].push(e);
        });

        var html = '';
        order.forEach(function(d) {
            var dt = new Date(d + 'T12:00:00');
            var dayName = ['Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday'][dt.getDay()];
            var monthName = MONTHS[dt.getMonth()];
            html += '<div class="scal-day-header">' + dayName + ', ' + monthName + ' ' + dt.getDate() + '</div>';
            groups[d].forEach(function(e) {
                var time = fmtTime(e.start_time);
                if (e.end_time) time += ' – ' + fmtTime(e.end_time);
                var countyLink = e.county ? '/state/' + _stateCode + '/county/' + encodeURIComponent(e.county) + '/' : '';
                var candBadge = e.category === 'candidate' ? '<span class="scal-cand-badge">CAND</span>' : '';
                var candName = (e.category === 'candidate' && e.candidate_watchlist__candidate_name)
                    ? ' &middot; <span style="color:#d4a843;">' + escHtml(e.candidate_watchlist__candidate_name) + '</span>' : '';
                html += '<div class="scal-event" data-cat="' + (e.category || '') + '" data-county="' + escHtml(e.county || '') + '" data-evid="' + (e.id || '') + '">' +
                    '<div class="scal-ev-title">' + escHtml(e.title) + candBadge + '</div>' +
                    '<div class="scal-ev-meta">' +
                        (time ? time + ' &middot; ' : '') +
                        (e.location_name ? escHtml(e.location_name) + ' &middot; ' : '') +
                        (e.meeting_body ? escHtml(e.meeting_body) + ' &middot; ' : '') +
                        '<span class="scal-ev-county">' +
                        (countyLink ? '<a href="' + countyLink + '" style="color:#7eb8ff;">' + escHtml(e.county) + ' County</a>' : (e.county || '')) +
                        '</span>' +
                        candName +
                    '</div>' +
                '</div>';
            });
        });
        list.innerHTML = html;

        // Attach click handler for event detail
        list.querySelectorAll('.scal-event').forEach(function(el) {
            el.addEventListener('click', function(evt) {
                // Don't intercept county link clicks
                if (evt.target.tagName === 'A') return;
                var evId = el.getAttribute('data-evid');
                if (evId) openScalDetail(evId, el);
            });
        });
    }

    /* ── State Calendar Event Detail Panel ── */

    // Save original info-col content so we can restore on close
    var _origInfoCols = null;

    function openScalDetail(evId, clickedEl) {
        // Highlight selected event
        document.querySelectorAll('.scal-event').forEach(function(el) { el.classList.remove('scal-event-active'); });
        if (clickedEl) clickedEl.classList.add('scal-event-active');

        // Save original panel content on first open
        var cols = document.querySelectorAll('#state-info-strip .info-col');
        if (!_origInfoCols) {
            _origInfoCols = [];
            cols.forEach(function(c) { _origInfoCols.push(c.innerHTML); });
        }

        // Loading state in col 1
        if (cols[0]) cols[0].innerHTML = '<h3>Event Detail</h3><div style="color:#666;font-size:0.78em;">Loading...</div>';

        fetch('/api/calendar/event/' + evId + '/')
            .then(function(r) { return r.json(); })
            .then(function(data) { renderScalDetail(data); });
    }

    function renderScalDetail(ev) {
        var cols = document.querySelectorAll('#state-info-strip .info-col');
        if (cols.length < 3) return;

        // ── Col 1: Event Info ──
        var catColors = {meeting:'#3498db', election:'#e74c3c', community:'#27ae60', info:'#f39c12', candidate:'#d4a843'};
        var catColor = catColors[ev.category] || '#666';
        var catLabel = (ev.category || '').charAt(0).toUpperCase() + (ev.category || '').slice(1);
        var badge = '<span style="display:inline-block;background:' + catColor + ';color:#0f1117;font-size:0.6em;font-weight:700;border-radius:3px;padding:0 4px;margin-left:4px;vertical-align:middle;">' + escHtml(catLabel) + '</span>';

        var dateStr = '';
        if (ev.start_date) {
            var dt = new Date(ev.start_date + 'T12:00:00');
            var days = ['Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday'];
            var mons = ['January','February','March','April','May','June','July','August','September','October','November','December'];
            dateStr = days[dt.getDay()] + ', ' + mons[dt.getMonth()] + ' ' + dt.getDate() + ', ' + dt.getFullYear();
        }
        var timeStr = '';
        if (ev.start_time) {
            timeStr = fmtTime(ev.start_time);
            if (ev.end_time) timeStr += ' – ' + fmtTime(ev.end_time);
        } else if (ev.all_day) {
            timeStr = 'All Day';
        }

        var c1 = '<h3>' + escHtml(ev.title) + ' ' + badge + '</h3>';
        if (ev.candidate_name) c1 += '<div class="scal-field"><span class="scal-field-label">Candidate</span><br><span style="color:#d4a843;font-weight:600;">' + escHtml(ev.candidate_name) + '</span></div>';
        c1 += '<div class="scal-field"><span class="scal-field-label">Date</span><br>' + dateStr + '</div>';
        if (timeStr) c1 += '<div class="scal-field"><span class="scal-field-label">Time</span><br>' + timeStr + '</div>';
        if (ev.location_name || ev.location_address) {
            c1 += '<div class="scal-field"><span class="scal-field-label">Location</span><br>';
            if (ev.location_name) c1 += escHtml(ev.location_name);
            if (ev.location_address) c1 += '<br><span style="color:#888;font-size:0.9em;">' + escHtml(ev.location_address) + '</span>';
            c1 += '</div>';
        }
        if (ev.meeting_body) c1 += '<div class="scal-field"><span class="scal-field-label">Meeting Body</span><br>' + escHtml(ev.meeting_body) + '</div>';
        if (ev.description) c1 += '<div class="scal-field"><span class="scal-field-label">Description</span><div class="scal-desc">' + escHtml(ev.description) + '</div></div>';
        var links = '';
        if (ev.agenda_url) links += '<a href="' + escHtml(ev.agenda_url) + '" target="_blank" style="color:#7eb8ff;">Agenda</a> ';
        if (ev.minutes_url) links += '<a href="' + escHtml(ev.minutes_url) + '" target="_blank" style="color:#7eb8ff;">Minutes</a> ';
        if (ev.source_url) links += '<a href="' + escHtml(ev.source_url) + '" target="_blank" style="color:#7eb8ff;">Source</a>';
        if (links) c1 += '<div class="scal-field" style="margin-top:8px;">' + links + '</div>';
        cols[0].innerHTML = c1;

        // ── Col 2: Connect / Share ──
        var c2 = '<h3>Connect</h3>';
        c2 += '<button class="scal-share-btn" id="scal-share-btn">Copy Event Link</button>';
        c2 += '<div id="scal-share-msg" style="font-size:0.7em;color:#27ae60;display:none;margin-bottom:8px;">Copied!</div>';
        if (ev.source_name) c2 += '<div class="scal-field"><span class="scal-field-label">Organization</span><br>' + escHtml(ev.source_name) + '</div>';
        if (ev.county) {
            var countyUrl = '/state/' + ev.state.toLowerCase() + '/county/' + encodeURIComponent(ev.county) + '/';
            c2 += '<div class="scal-field"><span class="scal-field-label">County</span><br><a href="' + countyUrl + '" style="color:#7eb8ff;">' + escHtml(ev.county) + ' County</a></div>';
        }
        if (ev.recurring_note) c2 += '<div class="scal-field"><span class="scal-field-label">Recurrence</span><br>' + escHtml(ev.recurring_note) + '</div>';
        cols[1].innerHTML = c2;

        // Share button handler
        var shareBtn = document.getElementById('scal-share-btn');
        if (shareBtn) {
            shareBtn.addEventListener('click', function() {
                var url = window.location.origin + '/state/' + ev.state.toLowerCase() + '/?event=' + ev.id;
                navigator.clipboard.writeText(url).then(function() {
                    var msg = document.getElementById('scal-share-msg');
                    if (msg) { msg.style.display = ''; setTimeout(function() { msg.style.display = 'none'; }, 2000); }
                });
            });
        }

        // ── Col 3: Video / Livestream ──
        var c3 = '<h3>Video / Livestream</h3>';
        var hasVideo = false;

        // Render MediaUsage videos (priority-sorted from API)
        if (ev.videos && ev.videos.length) {
            ev.videos.forEach(function(v) {
                hasVideo = true;
                var embedUrl = scalYtEmbed(v.url);
                if (embedUrl) {
                    var src = embedUrl;
                    if (v.start_seconds) src += '&start=' + v.start_seconds;
                    c3 += '<div class="scal-video-wrap"><iframe src="' + src + '" allow="accelerometer;autoplay;clipboard-write;encrypted-media;gyroscope;picture-in-picture" allowfullscreen></iframe></div>';
                } else {
                    c3 += '<div class="scal-field"><a href="' + escHtml(v.url) + '" target="_blank" style="color:#7eb8ff;">' + escHtml(v.title || 'Watch Video') + '</a></div>';
                }
                if (v.reason) c3 += '<div style="font-size:0.7em;color:#888;margin:-4px 0 8px 0;">' + escHtml(v.reason) + '</div>';
            });
        }

        // Fallback to CalendarSource video_url if no MediaUsage videos
        if (!hasVideo && ev.video_url) {
            hasVideo = true;
            var embedUrl = scalYtEmbed(ev.video_url);
            if (embedUrl) {
                c3 += '<div class="scal-video-wrap"><iframe src="' + embedUrl + '" allow="accelerometer;autoplay;clipboard-write;encrypted-media;gyroscope;picture-in-picture" allowfullscreen></iframe></div>';
            } else {
                c3 += '<div class="scal-field"><a href="' + escHtml(ev.video_url) + '" target="_blank" style="color:#7eb8ff;">Watch Video</a></div>';
            }
        }

        if (!hasVideo) {
            c3 += '<div style="font-size:0.78em;color:#555;padding:20px;text-align:center;">No recording available';
            if (ev.source_url) c3 += '<br><a href="' + escHtml(ev.source_url) + '" target="_blank" style="color:#7eb8ff;">Visit organization website</a>';
            c3 += '</div>';
        }
        cols[2].innerHTML = c3;
    }

    function scalYtEmbed(url) {
        if (!url) return '';
        var chanMatch = url.match(/youtube\.com\/(?:channel\/|c\/|@)([^\/\?]+)/);
        if (chanMatch) {
            if (/youtube\.com\/channel\/([A-Za-z0-9_-]+)/.test(url)) {
                return 'https://www.youtube.com/embed/live_stream?channel=' + RegExp.$1 + '&autoplay=0';
            }
            return 'https://www.youtube.com/embed?listType=user_uploads&list=' + chanMatch[1] + '&autoplay=0';
        }
        var vidMatch = url.match(/(?:youtube\.com\/watch\?v=|youtu\.be\/|youtube\.com\/embed\/)([A-Za-z0-9_-]{11})/);
        if (vidMatch) return 'https://www.youtube.com/embed/' + vidMatch[1] + '?autoplay=0';
        var plMatch = url.match(/youtube\.com\/playlist\?list=([A-Za-z0-9_-]+)/);
        if (plMatch) return 'https://www.youtube.com/embed/videoseries?list=' + plMatch[1] + '&autoplay=0';
        return '';
    }

    function closeScalDetail() {
        // Restore original info-col content
        if (_origInfoCols) {
            var cols = document.querySelectorAll('#state-info-strip .info-col');
            _origInfoCols.forEach(function(html, i) { if (cols[i]) cols[i].innerHTML = html; });
        }
        document.querySelectorAll('.scal-event').forEach(function(el) { el.classList.remove('scal-event-active'); });
    }

    // ── State calendar event detail in info boxes ──
    var _infoStrip = document.getElementById('state-info-strip');
    var _originalInfoHtml = _infoStrip ? _infoStrip.innerHTML : '';
    var _infoShowingEvent = false;

    function _linkify(text) {
        if (!text) return '';
        var esc = escHtml(text);
        return esc.replace(/(https?:\/\/[^\s<]+)/gi, function(url) {
            return '<a href="' + url + '" target="_blank" style="color:#7eb8ff;">' + url + '</a>';
        });
    }

    function showStateEventDetail(ev) {
        if (!_infoStrip) return;
        if (!_infoShowingEvent) _originalInfoHtml = _infoStrip.innerHTML;
        _infoShowingEvent = true;

        // Highlight selected item
        document.querySelectorAll('.scal-event').forEach(function(el) { el.style.background = ''; });
        document.querySelectorAll('.scal-event[data-evid="' + ev.id + '"]').forEach(function(el) {
            el.style.background = '#1a2640';
        });

        // Highlight county on map
        if (ev.county && window.highlightCountyOnMap) {
            window.highlightCountyOnMap(ev.county);
        }

        // Date/time string
        var dtParts = [];
        if (ev.start_date) {
            var d = new Date(ev.start_date + 'T12:00:00');
            dtParts.push(d.toLocaleDateString('en-US', {weekday:'long', year:'numeric', month:'long', day:'numeric'}));
        }
        if (ev.start_time) dtParts.push(fmtTime(ev.start_time));
        if (ev.end_time) dtParts.push('– ' + fmtTime(ev.end_time));
        if (ev.all_day) dtParts.push('(All day)');

        // Category badge colors
        var badgeColors = {meeting:'#3498db', election:'#e74c3c', community:'#27ae60', info:'#f39c12', candidate:'#d4a843'};
        var badgeColor = badgeColors[ev.category] || '#666';

        // ── Box 1: Event Details ──
        var box1 = '<div style="display:flex;justify-content:space-between;align-items:flex-start;">' +
            '<h3 style="margin:0;">Event Details</h3>' +
            '<button id="scal-detail-dismiss" style="background:none;border:none;color:#888;font-size:1.2em;cursor:pointer;padding:0 2px;" title="Close">&times;</button>' +
            '</div>' +
            '<span style="display:inline-block;padding:2px 8px;border-radius:3px;font-size:0.65em;font-weight:700;text-transform:uppercase;background:' + badgeColor + ';color:#fff;margin:6px 0 4px;">' + escHtml(ev.category) + '</span>' +
            '<div style="font-size:0.92em;font-weight:700;color:#e0e0e0;margin:4px 0;">' + escHtml(ev.title) + '</div>' +
            '<div style="font-size:0.78em;color:#888;margin-bottom:6px;">' + dtParts.join(' ') + '</div>';
        if (ev.meeting_body) {
            box1 += '<div style="font-size:0.72em;color:#666;text-transform:uppercase;letter-spacing:0.04em;margin-top:6px;">Organizer</div>' +
                '<div style="font-size:0.82em;color:#ccc;">' + escHtml(ev.meeting_body) + '</div>';
        }
        if (ev.description) {
            box1 += '<div style="font-size:0.72em;color:#666;text-transform:uppercase;letter-spacing:0.04em;margin-top:8px;">Details</div>' +
                '<div style="font-size:0.78em;color:#bbb;white-space:pre-wrap;line-height:1.5;max-height:200px;overflow-y:auto;">' + _linkify(ev.description) + '</div>';
        }

        // ── Box 2: Location & Notes ──
        var box2 = '<h3>Location</h3>';
        if (ev.location_name) {
            box2 += '<div style="font-size:0.92em;font-weight:600;color:#e0e0e0;">' + escHtml(ev.location_name) + '</div>';
        }
        if (ev.location_address) {
            var mapUrl = 'https://maps.google.com/maps?q=' + encodeURIComponent(ev.location_address);
            box2 += '<div style="font-size:0.82em;margin-top:4px;"><a href="' + mapUrl + '" target="_blank" style="color:#7eb8ff;">' + escHtml(ev.location_address) + ' &#x1F4CD;</a></div>';
        }
        if (ev.county) {
            var countyUrl = '/state/' + _stateCode + '/county/' + encodeURIComponent(ev.county) + '/';
            box2 += '<div style="font-size:0.78em;margin-top:6px;"><a href="' + countyUrl + '" style="color:#7eb8ff;">' + escHtml(ev.county) + ' County</a></div>';
        }
        if (ev.notes) {
            box2 += '<div style="font-size:0.72em;color:#666;text-transform:uppercase;letter-spacing:0.04em;margin-top:10px;">Notes</div>' +
                '<div style="font-size:0.82em;color:#ccc;white-space:pre-wrap;">' + _linkify(ev.notes) + '</div>';
        }
        if (ev.recurring_note) {
            box2 += '<div style="font-size:0.72em;color:#666;text-transform:uppercase;letter-spacing:0.04em;margin-top:8px;">Recurrence</div>' +
                '<div style="font-size:0.82em;color:#ccc;">' + escHtml(ev.recurring_note) + '</div>';
        }
        // Links
        var links = [];
        if (ev.agenda_url) links.push('<a href="' + ev.agenda_url + '" target="_blank" style="display:inline-block;padding:4px 10px;background:#1a2640;color:#7eb8ff;border:1px solid #7eb8ff;border-radius:4px;font-size:0.78em;text-decoration:none;margin:2px;">Agenda</a>');
        if (ev.minutes_url) links.push('<a href="' + ev.minutes_url + '" target="_blank" style="display:inline-block;padding:4px 10px;background:#1a2640;color:#7eb8ff;border:1px solid #7eb8ff;border-radius:4px;font-size:0.78em;text-decoration:none;margin:2px;">Minutes</a>');
        if (ev.source_url) links.push('<a href="' + ev.source_url + '" target="_blank" style="display:inline-block;padding:4px 10px;background:#1a2640;color:#7eb8ff;border:1px solid #7eb8ff;border-radius:4px;font-size:0.78em;text-decoration:none;margin:2px;">Source</a>');
        if (typeof ev.id === 'number') links.push('<a href="/api/calendar/event/' + ev.id + '/ics/" style="display:inline-block;padding:4px 10px;background:#1a2640;color:#7eb8ff;border:1px solid #7eb8ff;border-radius:4px;font-size:0.78em;text-decoration:none;margin:2px;">Download .ics</a>');
        if (links.length) {
            box2 += '<div style="margin-top:10px;display:flex;flex-wrap:wrap;gap:4px;">' + links.join('') + '</div>';
        }

        // ── Box 3: Video / Image ──
        var box3 = '<h3>Media</h3>';
        if (ev.video_url) {
            // Try to embed YouTube/etc
            var vidHtml = '';
            var ytMatch = ev.video_url.match(/(?:youtube\.com\/watch\?v=|youtu\.be\/)([A-Za-z0-9_-]+)/);
            if (ytMatch) {
                vidHtml = '<div style="position:relative;width:100%;padding-bottom:56.25%;"><iframe style="position:absolute;top:0;left:0;width:100%;height:100%;border:none;border-radius:4px;" src="https://www.youtube.com/embed/' + ytMatch[1] + '" allowfullscreen></iframe></div>';
            } else {
                vidHtml = '<a href="' + ev.video_url + '" target="_blank" style="color:#7eb8ff;font-size:0.82em;">Watch Video</a>';
            }
            box3 += vidHtml;
        } else if (ev.cover_image_url) {
            box3 += '<img src="' + escHtml(ev.cover_image_url) + '" style="width:100%;border-radius:4px;margin-top:4px;" alt="Event image">';
        } else {
            box3 += '<div style="color:#555;font-size:0.78em;">No media attached to this event.</div>';
        }

        // Apply to info strip
        var cols = _infoStrip.querySelectorAll('.info-col');
        if (cols.length >= 3) {
            cols[0].innerHTML = box1;
            cols[1].innerHTML = box2;
            cols[2].innerHTML = box3;
        }
    }

    window._dismissStateEventDetail = function() {
        if (!_infoStrip || !_infoShowingEvent) return;
        _infoStrip.innerHTML = _originalInfoHtml;
        _infoShowingEvent = false;
        document.querySelectorAll('.scal-event').forEach(function(el) { el.style.background = ''; });
    };

    // Delegated dismiss button handler
    if (_infoStrip) {
        _infoStrip.addEventListener('click', function(e) {
            if (e.target.id === 'scal-detail-dismiss') {
                window._dismissStateEventDetail();
            }
        });
    }

    // Delegated click handler on scal-list — works for all events including after re-render
    document.getElementById('scal-list').addEventListener('click', function(ev) {
        if (ev.target.tagName === 'A') return;
        var el = ev.target.closest('.scal-event[data-evid]');
        if (!el) return;
        var evId = el.dataset.evid;

        // Find event in cached data
        var evData = null;
        for (var i = 0; i < _events.length; i++) {
            if (String(_events[i].id) === evId) { evData = _events[i]; break; }
        }

        if (evData) {
            // If the API already returned full data (description etc), use it directly
            if (evData.description !== undefined) {
                showStateEventDetail(evData);
            } else if (evData.id) {
                // Fetch full detail from API
                fetch('/api/calendar/event/' + evData.id + '/')
                    .then(function(r) { return r.json(); })
                    .then(function(data) { showStateEventDetail(data); });
            }
        }

        // Also highlight county on map
        if (el.dataset.county && window.highlightCountyOnMap) {
            window.highlightCountyOnMap(el.dataset.county);
        }
    });

})();
