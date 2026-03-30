function getCookie(name) {
    var v = document.cookie.match('(^|;) ?' + name + '=([^;]*)(;|$)');
    return v ? v[2] : null;
}
function escHtml(s) {
    if (!s) return '';
    return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

// ---- Site-wide search ----
(function() {
    var input = document.getElementById('global-search');
    var dropdown = document.getElementById('search-dropdown');
    if (!input) return;

    var debounceTimer = null;
    var selectedIdx = -1;
    var _submitSearch = false;

    function showDropdown(html) {
        dropdown.innerHTML = html;
        dropdown.style.display = html ? 'block' : 'none';
        selectedIdx = -1;
    }

    function hideDropdown() {
        dropdown.style.display = 'none';
        selectedIdx = -1;
    }

    function getItems() { return dropdown.querySelectorAll('.search-item'); }

    function highlightItem(idx) {
        var items = getItems();
        items.forEach(function(el, i) { el.style.background = i === idx ? '#2c4a7c' : ''; });
        selectedIdx = idx;
    }

    function doSearch() {
        var q = input.value.trim();
        if (q.length < 2) { hideDropdown(); return; }
        var params = new URLSearchParams();
        params.set('q', q);
        var wasSubmit = _submitSearch;
        _submitSearch = false;
        fetch('/search-officials/?' + params.toString())
            .then(function(r) { return r.json(); })
            .then(function(data) {
                if (wasSubmit) {
                    submitResults(data, q);
                } else {
                    renderResults(data);
                }
            })
            .catch(function(e) { console.error('Search failed:', e); });
    }

    function submitResults(data, q) {
        var issues = data.issues || [];
        var bills = data.bills || [];
        if (issues.length && typeof openIssueMode === 'function') {
            hideDropdown();
            input.value = '';
            openIssueMode(issues[0].id, issues[0].name);
            return;
        }
        if (bills.length && typeof openSearchBills === 'function') {
            hideDropdown();
            input.value = '';
            openSearchBills(bills, q);
            return;
        }
        renderResults(data);
    }

    function renderResults(data) {
        var results = data.results || [];
        var counties = data.counties || [];
        var bills = data.bills || [];
        var issues = data.issues || [];
        if (!results.length && !counties.length && !bills.length && !issues.length) {
            showDropdown('<div style="padding:10px 14px;color:#666;font-size:0.85em;">No results found</div>');
            return;
        }
        var html = '';
        // Bills
        window._searchBills = bills;
        bills.forEach(function(b, idx) {
            var numStr = b.number || (b.bill_id && b.bill_id.indexOf('ocd-') !== 0 ? b.bill_id : '') || '';
            var stLabel = b.sponsor_state ? ' <span style="color:#444;font-size:0.72em;">' + escHtml(b.sponsor_state) + '</span>' : '';
            html += '<div class="search-item" data-bill-idx="' + idx + '">'
                + '<span style="color:#9b59b6;font-size:0.78em;font-weight:600;margin-right:6px;">BILL</span>'
                + '<span style="color:#9b59b6;margin-right:4px;">' + escHtml(numStr) + '</span>'
                + escHtml(b.title)
                + (b.sponsor_name ? ' <span style="color:#555;font-size:0.78em;"> — ' + escHtml(b.sponsor_name) + '</span>' : '')
                + stLabel
                + '</div>';
        });
        // Issues
        issues.forEach(function(iss) {
            html += '<div class="search-item" data-issue-id="' + iss.id + '" data-issue-name="' + escHtml(iss.name) + '">'
                + '<span style="color:#f39c12;font-size:0.78em;font-weight:600;margin-right:6px;">ISSUE</span>'
                + escHtml(iss.name)
                + '</div>';
        });
        // Counties — each result has .state so we can build correct URLs
        counties.forEach(function(c) {
            var st = c.state || '';
            var label = escHtml(c.name) + ' County' + (st ? ', ' + escHtml(st) : '');
            var cityHint = c.city ? ' <span style="color:#555;font-size:0.75em;">(' + escHtml(c.city) + ')</span>' : '';
            html += '<a class="search-item" href="/state/' + encodeURIComponent(st) + '/county/' + encodeURIComponent(c.name) + '/">'
                + '<span style="color:#888;font-size:0.78em;margin-right:6px;">COUNTY</span> '
                + label + cityHint + '</a>';
        });
        // Officials — cap at 8 when bills or issues also shown
        var officialLimit = (bills.length || issues.length) ? 8 : results.length;
        results.slice(0, officialLimit).forEach(function(r) {
            var st = r.state || '';
            var county = (r.district || '').split(',')[0].trim();
            var href;
            if (st && county) {
                href = '/state/' + encodeURIComponent(st) + '/county/' + encodeURIComponent(county) + '/?highlight=' + r.pk;
            } else if (st) {
                href = '/state/' + encodeURIComponent(st) + '/?highlight=' + r.pk + (r.level ? '&level=' + r.level : '');
            } else {
                href = '/official/' + r.pk + '/';
            }
            var locParts = [];
            if (r.district) locParts.push(escHtml(r.district) + ' Co.');
            if (st) locParts.push(escHtml(st));
            var locationLabel = locParts.length
                ? ' <span style="color:#555;font-size:0.78em;">(' + locParts.join(', ') + ')</span>'
                : '';
            html += '<a class="search-item" href="' + href + '">'
                + escHtml(r.name)
                + (r.office ? ' <span style="color:#666;font-size:0.8em;">— ' + escHtml(r.office) + '</span>' : '')
                + locationLabel
                + '</a>';
        });
        showDropdown(html);
    }

    input.addEventListener('input', function() {
        clearTimeout(debounceTimer);
        debounceTimer = setTimeout(doSearch, 300);
    });

    input.addEventListener('keydown', function(e) {
        if (e.key === 'Enter') {
            e.preventDefault();
            var items = getItems();
            if (selectedIdx >= 0 && items[selectedIdx]) { items[selectedIdx].click(); }
            else { _submitSearch = true; doSearch(); }
            return;
        }
        if (e.key === 'Escape') { hideDropdown(); return; }
        var items = getItems();
        if (!items.length) return;
        if (e.key === 'ArrowDown') { e.preventDefault(); highlightItem(Math.min(selectedIdx + 1, items.length - 1)); }
        else if (e.key === 'ArrowUp') { e.preventDefault(); highlightItem(Math.max(selectedIdx - 1, 0)); }
    });

    document.addEventListener('click', function(e) {
        if (!e.target.closest('.nav-search') && !e.target.closest('#search-dropdown')) hideDropdown();
    });

    dropdown.addEventListener('mouseover', function(e) {
        var item = e.target.closest('.search-item');
        if (item) {
            var items = getItems();
            for (var i = 0; i < items.length; i++) {
                if (items[i] === item) { highlightItem(i); break; }
            }
        }
    });

    // Bill click handler
    dropdown.addEventListener('click', function(e) {
        var item = e.target.closest('.search-item[data-bill-idx]');
        if (!item) return;
        e.preventDefault();
        var idx = parseInt(item.dataset.billIdx);
        var b = (window._searchBills || [])[idx];
        if (!b) return;
        hideDropdown();
        input.value = '';
        if (typeof openPanel === 'function' && b.sponsor_pk) {
            window._pendingBillSelect = b.number || b.title;
            openPanel(b.sponsor_pk);
            setTimeout(function() { switchPanelTab('bills'); }, 400);
        } else if (b.sponsor_pk) {
            var st = b.sponsor_state || '';
            var sponsorCounty = (b.sponsor_county || '').split(',')[0].trim();
            if (st && sponsorCounty) {
                window.location.href = '/state/' + encodeURIComponent(st) + '/county/' + encodeURIComponent(sponsorCounty) + '/';
            } else {
                window.location.href = '/official/' + b.sponsor_pk + '/';
            }
        }
    });

    // Issue click handler
    dropdown.addEventListener('click', function(e) {
        var item = e.target.closest('.search-item[data-issue-id]');
        if (!item) return;
        e.preventDefault();
        var issueId = item.dataset.issueId;
        var issueName = item.dataset.issueName;
        hideDropdown();
        input.value = '';
        if (typeof openIssueMode === 'function') {
            openIssueMode(parseInt(issueId), issueName);
        } else {
            // Navigate to home with issue context (future: dedicated issue page)
            window.location.href = '/?issue=' + encodeURIComponent(issueName);
        }
    });
})();

// ---- Ballot address bar ----
function toggleBallotBar() {
    var bar = document.getElementById('ballot-address-bar');
    if (!bar) return;
    var showing = bar.style.display === 'none' || !bar.style.display;
    bar.style.display = showing ? 'flex' : 'none';
    if (showing) {
        var inp = document.getElementById('ballot-address-input');
        if (inp) {
            // Auto-fill from profile if logged in and input is empty
            if (!inp.value && !inp.dataset.profileChecked) {
                inp.dataset.profileChecked = '1';
                fetch('/api/profile/').then(function(r) {
                    if (r.ok) return r.json(); throw '';
                }).then(function(p) {
                    if (p.address && !inp.value) inp.value = p.address;
                }).catch(function() {});
            }
            inp.focus();
        }
    }
}
function submitBallotAddress() {
    var inp = document.getElementById('ballot-address-input');
    var status = document.getElementById('ballot-address-status');
    if (!inp || !inp.value.trim()) return;
    var q = inp.value.trim();
    status.textContent = 'Looking up address...';
    status.style.color = '#7eb8f7';
    fetch('/api/address-lookup/?q=' + encodeURIComponent(q))
        .then(function(r) { return r.json().then(function(d) { return {ok: r.ok, data: d}; }); })
        .then(function(resp) {
            if (!resp.ok || resp.data.error) {
                status.textContent = resp.data.error || 'Address not found.';
                status.style.color = '#e74c3c';
                return;
            }
            var d = resp.data;
            var state = (d.state || '').toUpperCase();
            var county = d.county || '';
            if (!state || !county) {
                status.textContent = 'Could not determine location.';
                status.style.color = '#e74c3c';
                return;
            }
            // If we're already on this county page and enterBallotMode exists, use it
            if (typeof enterBallotMode === 'function') {
                enterBallotMode(q);
                document.getElementById('ballot-address-bar').style.display = 'none';
                return;
            }
            // Navigate to county page with ballot param
            window.location.href = '/state/' + encodeURIComponent(state) + '/county/' + encodeURIComponent(county) + '/?ballot=' + encodeURIComponent(q);
        })
        .catch(function() {
            status.textContent = 'Network error. Try again.';
            status.style.color = '#e74c3c';
        });
}
// Allow Enter key in address input
document.addEventListener('DOMContentLoaded', function() {
    var inp = document.getElementById('ballot-address-input');
    if (inp) inp.addEventListener('keydown', function(e) {
        if (e.key === 'Enter') { e.preventDefault(); submitBallotAddress(); }
    });
});

// ---- Lens cycling ----
var LENS_ORDER = ['balanced', 'liberal', 'conservative'];
var LENS_LABELS = { balanced: 'Just the Facts', liberal: 'Progressive Lens', conservative: 'Conservative Lens' };
var currentLens = 'balanced';

function cycleLens(el) {
    var idx = LENS_ORDER.indexOf(currentLens);
    currentLens = LENS_ORDER[(idx + 1) % 3];
    el.textContent = LENS_LABELS[currentLens];
    if (typeof updateBillSummaries === 'function') updateBillSummaries();
}

function getLensSummary(bill) {
    if (currentLens === 'liberal') return bill.summary_liberal || bill.summary || bill.content_text || '';
    if (currentLens === 'conservative') return bill.summary_conservative || bill.summary || bill.content_text || '';
    return bill.summary || bill.content_text || '';
}

// ---- Crosspost: Tag another official (site-wide) ----

var _crosspostTaggedNames = [];

function sendToOfficialSearch(quote, x, y) {
    var old = document.getElementById('send-to-panel');
    if (old) old.remove();
    _crosspostTaggedNames = [];
    var panel = document.createElement('div');
    panel.id = 'send-to-panel';
    panel.style.cssText = 'position:fixed;z-index:2100;background:#1e1e2e;border:1px solid #555;border-radius:4px;padding:8px;box-shadow:0 4px 16px rgba(0,0,0,0.8);width:300px;';
    panel.style.left = Math.min(x, window.innerWidth - 320) + 'px';
    panel.style.top = Math.min(y, window.innerHeight - 240) + 'px';
    var sourceUrl = (typeof researchCurrentArticle !== 'undefined' && researchCurrentArticle) ? researchCurrentArticle.link : '';
    var truncQuote = quote.length > 60 ? quote.slice(0,60) + '\u2026' : quote;
    panel.innerHTML =
        '<div style="font-size:0.72em;color:#888;margin-bottom:3px;">Cross-post to another official:</div>' +
        '<div style="font-size:0.78em;color:#aaa;font-style:italic;margin-bottom:6px;line-height:1.3;max-height:40px;overflow:hidden;">\u201c' + escHtml(truncQuote) + '\u201d</div>' +
        '<input type="text" id="send-to-query" placeholder="Type a name..." autofocus ' +
            'style="width:100%;background:#12121e;color:#e0e0e0;border:1px solid #444;border-radius:3px;padding:6px 8px;font-size:0.88em;box-sizing:border-box;">' +
        '<div id="send-to-results" style="margin-top:4px;max-height:200px;overflow-y:auto;"></div>' +
        '<div id="send-to-tagged" style="margin-top:4px;"></div>' +
        '<div id="send-to-status" style="font-size:0.75em;color:#aaa;margin-top:4px;"></div>' +
        '<div style="text-align:right;margin-top:6px;"><button id="send-to-done" style="background:#3a3a5e;color:#e0e0e0;border:1px solid #555;border-radius:3px;padding:4px 14px;font-size:0.82em;cursor:pointer;display:none;">Done</button></div>';
    document.body.appendChild(panel);
    var stInput = document.getElementById('send-to-query');
    var _stDebounce = null;
    stInput.focus();
    stInput.addEventListener('input', function() {
        clearTimeout(_stDebounce);
        var sq = stInput.value.trim();
        if (sq.length < 2) { document.getElementById('send-to-results').innerHTML = ''; return; }
        _stDebounce = setTimeout(function() {
            fetch('/search-officials/?q=' + encodeURIComponent(sq))
                .then(function(r){ return r.json(); })
                .then(function(data) {
                    var container = document.getElementById('send-to-results');
                    if (!container) return;
                    if (!data.results || !data.results.length) {
                        container.innerHTML = '<div style="color:#555;font-size:0.82em;padding:4px;">No matches</div>';
                        return;
                    }
                    container.innerHTML = '';
                    data.results.forEach(function(r) {
                        var row = document.createElement('div');
                        row.style.cssText = 'padding:6px 8px;cursor:pointer;font-size:0.85em;color:#e0e0e0;border-bottom:1px solid #2a2a3e;';
                        row.innerHTML = '<div>'+escHtml(r.name)+'</div><div style="font-size:0.75em;color:#666;">'+escHtml(r.office)+(r.district ? ' \u00b7 '+escHtml(r.district) : '')+(r.state ? ' \u00b7 '+escHtml(r.state) : '')+'</div>';
                        row.onmouseenter = function(){ row.style.background = '#3a3a5e'; };
                        row.onmouseleave = function(){ row.style.background = ''; };
                        row.onclick = function(){ sendQuoteToOfficial(r.pk, r.name, quote, sourceUrl); };
                        container.appendChild(row);
                    });
                });
        }, 300);
    });
    stInput.addEventListener('keydown', function(ev) { if (ev.key === 'Escape') panel.remove(); });
    document.getElementById('send-to-done').addEventListener('click', function() { panel.remove(); });
    setTimeout(function(){
        document.addEventListener('click', function rem(ev) {
            if (!panel.contains(ev.target)) { panel.remove(); document.removeEventListener('click', rem); }
        });
    }, 100);
}

function sendQuoteToOfficial(officialPk, name, quote, sourceUrl) {
    var statusEl = document.getElementById('send-to-status');
    if (statusEl) { statusEl.textContent = 'Sending...'; statusEl.style.color = '#aaa'; }
    var mediaPk = (typeof lastSubmittedMediaPk !== 'undefined') ? lastSubmittedMediaPk : null;
    if (mediaPk) {
        // Cross-post: link existing media item to this official
        var fd = new FormData();
        fd.append('official_id', officialPk);
        fd.append('csrfmiddlewaretoken', getCookie('csrftoken'));
        fetch('/media/' + mediaPk + '/tag-official/', {method:'POST', body:fd, credentials:'same-origin'})
            .then(function(r){ return r.json(); })
            .then(function(resp) {
                if (resp.success) {
                    _crosspostTaggedNames.push(name);
                    _renderTaggedNames();
                    if (statusEl) { statusEl.textContent = '\u2713 Cross-posted to ' + name; statusEl.style.color = '#4caf7d'; }
                    _clearSearchForNextTag();
                } else {
                    if (statusEl) { statusEl.textContent = resp.error || 'Error'; statusEl.style.color = '#e74c3c'; }
                }
            })
            .catch(function() { if (statusEl) { statusEl.textContent = 'Network error'; statusEl.style.color = '#e74c3c'; } });
    } else {
        // No item submitted yet — create new evidence for that official
        var articleTitle = (typeof researchCurrentArticle !== 'undefined' && researchCurrentArticle) ? researchCurrentArticle.title : '';
        var fd = new FormData();
        fd.append('title', articleTitle || (quote && quote.length > 80 ? quote.slice(0,80) + '...' : (quote || '')));
        fd.append('source_url', sourceUrl || '');
        fd.append('content_text', quote || '');
        fd.append('verdict', 'neutral');
        fd.append('direct', '1');
        fd.append('csrfmiddlewaretoken', getCookie('csrftoken'));
        fetch('/official/' + officialPk + '/research/submit/', {method:'POST', body:fd, credentials:'same-origin'})
            .then(function(r){ return r.json(); })
            .then(function(resp) {
                if (resp.success) {
                    if (typeof lastSubmittedMediaPk !== 'undefined') lastSubmittedMediaPk = resp.pk;
                    _crosspostTaggedNames.push(name);
                    _renderTaggedNames();
                    if (statusEl) { statusEl.textContent = '\u2713 Sent to ' + name; statusEl.style.color = '#4caf7d'; }
                    _clearSearchForNextTag();
                } else {
                    if (statusEl) { statusEl.textContent = resp.error || 'Error'; statusEl.style.color = '#e74c3c'; }
                }
            })
            .catch(function() { if (statusEl) { statusEl.textContent = 'Network error'; statusEl.style.color = '#e74c3c'; } });
    }
}

function _renderTaggedNames() {
    var el = document.getElementById('send-to-tagged');
    if (!el) return;
    el.innerHTML = _crosspostTaggedNames.map(function(n) {
        return '<span style="display:inline-block;background:#2a4a3e;color:#4caf7d;font-size:0.75em;padding:2px 8px;border-radius:10px;margin:2px 3px 2px 0;">\u2713 ' + escHtml(n) + '</span>';
    }).join('');
    var doneBtn = document.getElementById('send-to-done');
    if (doneBtn) doneBtn.style.display = 'inline-block';
}

function _clearSearchForNextTag() {
    var input = document.getElementById('send-to-query');
    if (input) { input.value = ''; input.focus(); }
    var results = document.getElementById('send-to-results');
    if (results) results.innerHTML = '';
}

/* ── Delegated listeners for base.html nav elements ── */
(function() {
    var ballotTrigger = document.getElementById('ballot-nav-trigger');
    if (ballotTrigger) {
        ballotTrigger.addEventListener('click', function() { toggleBallotBar(); });
        ballotTrigger.addEventListener('mouseenter', function() { this.textContent = 'not 11,780, just 1'; });
        ballotTrigger.addEventListener('mouseleave', function() { this.textContent = 'Find My Ballot'; });
    }
    var lensToggle = document.getElementById('lens-toggle');
    if (lensToggle) {
        lensToggle.addEventListener('click', function() { cycleLens(this); });
    }
    var ballotGoBtn = document.getElementById('ballot-go-btn');
    if (ballotGoBtn) {
        ballotGoBtn.addEventListener('click', function() { submitBallotAddress(); });
    }
    var ballotCloseBtn = document.getElementById('ballot-close-btn');
    if (ballotCloseBtn) {
        ballotCloseBtn.addEventListener('click', function() { toggleBallotBar(); });
    }
    var countySelect = document.getElementById('county-select');
    if (countySelect) {
        countySelect.addEventListener('change', function() {
            if (this.value) {
                window.location.href = '/state/' + this.dataset.state + '/county/' + encodeURIComponent(this.value) + '/';
            }
        });
    }
    var hotBillsBtn = document.getElementById('hot-bills-btn');
    if (hotBillsBtn) {
        hotBillsBtn.addEventListener('click', function() {
            if (typeof openHotBills === 'function') openHotBills();
        });
    }
})();

/* ── Leverage & Consequence Timeline (shared overlay) ── */
window.CivicLeverage = (function() {
    var TYPE_COLORS = {
        legal: '#3498db',
        financial: '#f39c12',
        media: '#9b59b6',
        direct_action: '#e74c3c',
        organizational: '#2ecc71',
        electoral: '#1abc9c',
    };

    function escHandler(e) {
        if (e.key === 'Escape') closeOverlay();
    }

    function closeOverlay() {
        var overlay = document.getElementById('leverage-overlay');
        if (overlay) overlay.remove();
        document.body.style.overflow = '';
        document.removeEventListener('keydown', escHandler);
    }

    function openOverlay(issueId, opts) {
        opts = opts || {};
        var existing = document.getElementById('leverage-overlay');
        if (existing) existing.remove();

        var overlay = document.createElement('div');
        overlay.className = 'leverage-overlay';
        overlay.id = 'leverage-overlay';
        overlay.innerHTML = '<div class="leverage-overlay-inner">' +
            '<div class="leverage-video-embed">' +
                '<iframe src="https://www.youtube.com/embed/r2yLk9QPx5g" ' +
                    'frameborder="0" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" ' +
                    'allowfullscreen></iframe>' +
            '</div>' +
            '<div class="leverage-header">' +
                '<div><h2>Loading...</h2></div>' +
                '<button class="leverage-close" id="leverage-close-btn">&times;</button>' +
            '</div>' +
            '<div id="leverage-spine-area"></div>' +
            '<div id="leverage-detail-area"></div>' +
        '</div>';

        document.body.appendChild(overlay);
        document.body.style.overflow = 'hidden';

        document.getElementById('leverage-close-btn').addEventListener('click', closeOverlay);
        overlay.addEventListener('click', function(e) {
            if (e.target === overlay) closeOverlay();
        });
        document.addEventListener('keydown', escHandler);

        var url = '/api/leverage/' + issueId + '/';
        if (opts.county && opts.state) {
            url += '?county=' + encodeURIComponent(opts.county) + '&state=' + encodeURIComponent(opts.state);
        }

        fetch(url)
            .then(function(r) { return r.json(); })
            .then(function(data) { renderOverlay(data, opts); })
            .catch(function(e) {
                console.error('leverage detail error:', e);
                closeOverlay();
            });
    }

    function renderOverlay(data, opts) {
        var header = document.querySelector('#leverage-overlay .leverage-header div');
        if (header) {
            var titleText = escHtml(data.name);
            if (opts && opts.county) titleText += ' <span style="color:#888;font-size:0.7em;">in ' + escHtml(opts.county) + ' County</span>';
            header.innerHTML = '<h2>' + titleText + '</h2>' +
                (data.tagline ? '<div class="tagline">' + escHtml(data.tagline) + '</div>' : '');
        }

        var spineArea = document.getElementById('leverage-spine-area');
        if (!data.points || !data.points.length) {
            var msg = (opts && opts.county)
                ? 'No leverage points linked to officials in this county yet.'
                : 'No leverage points yet.';
            spineArea.innerHTML = '<div style="color:#555;text-align:center;padding:20px;">' + msg + '</div>';
            return;
        }

        var spineHtml = '<div class="leverage-spine-wrap">' +
            '<div class="leverage-spine-line"></div>' +
            '<div class="leverage-knots">';

        data.points.forEach(function(pt) {
            var color = TYPE_COLORS[pt.point_type] || '#888';
            var titleShort = pt.title.length > 40 ? pt.title.substring(0, 37) + '...' : pt.title;
            spineHtml += '<div class="leverage-knot" data-point-id="' + pt.id + '" style="color:' + color + ';">' +
                (pt.is_protected ? '<span class="knot-protected">&#128274;</span>' : '') +
                '<div class="knot-dot" style="background:' + color + ';"></div>' +
                '<span class="knot-label">' + escHtml(titleShort) + '</span>' +
                '<span class="knot-type" style="color:' + color + ';">' + escHtml(pt.type_label) + '</span>' +
            '</div>';
        });

        spineHtml += '</div></div>';
        spineArea.innerHTML = spineHtml;

        var knots = spineArea.querySelectorAll('.leverage-knot');
        knots.forEach(function(knot) {
            knot.addEventListener('click', function() {
                var ptId = parseInt(knot.dataset.pointId);
                var pt = null;
                for (var i = 0; i < data.points.length; i++) {
                    if (data.points[i].id === ptId) { pt = data.points[i]; break; }
                }
                if (!pt) return;
                knots.forEach(function(k) { k.classList.remove('active'); });
                knot.classList.add('active');
                renderKnotDetail(pt, data.name);
            });
        });

        if (knots.length) knots[0].click();
    }

    /* ── Helper: group items by a key function ── */
    function groupBy(arr, keyFn) {
        var groups = {};
        var order = [];
        arr.forEach(function(item) {
            var key = keyFn(item);
            if (!groups[key]) { groups[key] = []; order.push(key); }
            groups[key].push(item);
        });
        return { groups: groups, order: order };
    }

    /* ── Helper: build mailto BCC link from email list ── */
    function buildBatchMailto(emails, subject) {
        var clean = emails.map(function(e) {
            return e.replace(/^mailto:/, '').trim();
        }).filter(function(e) { return e.indexOf('@') > 0; });
        if (!clean.length) return '';
        return 'mailto:?bcc=' + encodeURIComponent(clean.join(',')) +
               '&subject=' + encodeURIComponent(subject || '');
    }

    /* ── Helper: render a single entity line ── */
    function entityLine(e) {
        var h = '<li>';
        if (e.url) {
            h += '<a href="' + escHtml(e.url) + '" target="_blank">' + escHtml(e.name) + '</a>';
        } else if (e.official_id) {
            h += '<a href="/official/' + e.official_id + '/">' + escHtml(e.name) + '</a>';
        } else {
            h += escHtml(e.name);
        }
        if (e.role) h += ' <span style="color:#888;font-size:0.78rem;">&mdash; ' + escHtml(e.role) + '</span>';
        if (e.email) h += ' <a href="mailto:' + escHtml(e.email) + '" style="color:#7eb8f7;font-size:0.72rem;margin-left:4px;">' + escHtml(e.email) + '</a>';
        h += '</li>';
        return h;
    }

    /* ── Helper: collapsible group with header + count ── */
    function collapsibleGroup(title, count, innerHtml, startOpen) {
        var id = 'lg-' + Math.random().toString(36).substr(2, 6);
        var open = startOpen ? ' open' : '';
        return '<details class="leverage-group"' + open + '>' +
            '<summary class="leverage-group-header">' + escHtml(title) +
            ' <span class="leverage-group-count">' + count + '</span></summary>' +
            '<div class="leverage-group-body">' + innerHtml + '</div></details>';
    }

    function renderKnotDetail(pt, issueName) {
        var area = document.getElementById('leverage-detail-area');
        var html = '<div class="leverage-detail">';
        html += '<h3>' + escHtml(pt.title) + '</h3>';
        html += '<div class="desc">' + escHtml(pt.description) + '</div>';

        if (pt.source_url) {
            html += '<a href="' + escHtml(pt.source_url) + '" target="_blank" class="source-link">' + escHtml(pt.source_url) + '</a>';
        }

        /* ── ACTIONS — grouped by type, with batch email buttons ── */
        if (pt.actions && pt.actions.length) {
            html += '<div class="leverage-sub-section"><h4>Take Action</h4>';

            var byType = groupBy(pt.actions, function(a) { return a.type; });
            byType.order.forEach(function(type) {
                var items = byType.groups[type];
                var label = items[0].type_label;

                // Collect emails for batch BCC
                var emails = [];
                items.forEach(function(a) {
                    if (a.url && a.url.indexOf('@') > 0) emails.push(a.url);
                });

                var inner = '';

                // Batch email button if 2+ emails
                if (type === 'email' && emails.length >= 2) {
                    var mailto = buildBatchMailto(emails, issueName + ' — Demand Action');
                    inner += '<div style="margin-bottom:8px;">' +
                        '<a href="' + mailto + '" class="leverage-batch-email-btn">' +
                        'Email All ' + emails.length + ' Contacts</a></div>';
                }

                items.forEach(function(a) {
                    inner += '<div class="leverage-action-item">';
                    if (a.county) {
                        inner += '<span class="action-county-tag">' + escHtml(a.state + '/' + a.county) + '</span>';
                    }
                    inner += '<span style="color:#e0e0e0;font-size:0.85rem;">' + escHtml(a.text) + '</span>';
                    if (a.url) {
                        inner += ' <a href="' + escHtml(a.url) + '" target="_blank" style="color:#7eb8f7;font-size:0.78rem;margin-left:6px;">Link &rarr;</a>';
                    }
                    inner += '<button class="action-share-btn" data-share-text="' +
                        escHtml('I contributed towards ' + issueName + ' today by ' + a.text.toLowerCase()) +
                        '">Share</button>';
                    inner += '</div>';
                });

                if (items.length > 3) {
                    html += collapsibleGroup(label, items.length, inner, items.length <= 8);
                } else {
                    // Few items — just show inline with a type header
                    html += '<div class="leverage-action-type-label">' + escHtml(label) + '</div>' + inner;
                }
            });
            html += '</div>';
        }

        /* ── ENTITIES — grouped by type ── */
        if (pt.entities && pt.entities.length) {
            html += '<div class="leverage-sub-section"><h4>Key Players</h4>';

            var byType = groupBy(pt.entities, function(e) { return e.type; });
            byType.order.forEach(function(type) {
                var items = byType.groups[type];
                var label = items[0].type_label + 's';

                // Collect emails for batch BCC
                var emails = [];
                items.forEach(function(e) {
                    if (e.email) emails.push(e.email);
                });

                var inner = '';
                if (emails.length >= 2) {
                    var mailto = buildBatchMailto(emails, issueName + ' — Demand Accountability');
                    inner += '<div style="margin-bottom:6px;">' +
                        '<a href="' + mailto + '" class="leverage-batch-email-btn">' +
                        'Email All ' + emails.length + ' ' + escHtml(label) + '</a></div>';
                }
                inner += '<ul>';
                items.forEach(function(e) { inner += entityLine(e); });
                inner += '</ul>';

                if (items.length > 5) {
                    html += collapsibleGroup(label, items.length, inner, false);
                } else {
                    html += '<div class="leverage-entity-type-label">' + escHtml(label) + '</div>' + inner;
                }
            });
            html += '</div>';
        }

        /* ── OFFICIALS — grouped by state/county ── */
        if (pt.officials && pt.officials.length) {
            html += '<div class="leverage-sub-section"><h4>Officials Involved</h4>';

            var byCounty = groupBy(pt.officials, function(o) {
                return o.county ? o.state + '/' + o.county : (o.state || 'Other');
            });
            byCounty.order.forEach(function(key) {
                var items = byCounty.groups[key];
                var inner = '<ul>';
                items.forEach(function(o) {
                    var partyColor = o.party === 'republican' ? '#f87171' : o.party === 'democrat' ? '#60a5fa' : '#9ca3af';
                    inner += '<li><a href="/official/' + o.id + '/">' + escHtml(o.name) + '</a>' +
                        ' <span style="color:' + partyColor + ';font-size:0.78rem;">' + escHtml(o.party) + '</span>' +
                        (o.office ? ' <span style="color:#888;font-size:0.72rem;">' + escHtml(o.office) + '</span>' : '') +
                        '</li>';
                });
                inner += '</ul>';

                if (byCounty.order.length > 1 || items.length > 6) {
                    html += collapsibleGroup(key, items.length, inner, items.length <= 10);
                } else {
                    html += inner;
                }
            });
            html += '</div>';
        }

        /* ── BILLS ── */
        if (pt.bills && pt.bills.length) {
            html += '<div class="leverage-sub-section"><h4>Related Bills</h4><ul>';
            pt.bills.forEach(function(b) {
                var href = b.state ? '/state/' + b.state + '/?bill=' + b.id : '#';
                html += '<li><a href="' + href + '">' +
                    (b.bill_number ? '<strong style="color:#9b59b6;">' + escHtml(b.bill_number) + '</strong> ' : '') +
                    escHtml(b.title) + '</a></li>';
            });
            html += '</ul></div>';
        }

        /* ── ORGANIZATIONS ── */
        if (pt.organizations && pt.organizations.length) {
            html += '<div class="leverage-sub-section"><h4>Organizations</h4><ul>';
            pt.organizations.forEach(function(org) {
                html += '<li>';
                if (org.website) {
                    html += '<a href="' + escHtml(org.website) + '" target="_blank">' + escHtml(org.name) + '</a>';
                } else {
                    html += escHtml(org.name);
                }
                html += '</li>';
            });
            html += '</ul></div>';
        }

        html += '</div>';
        area.innerHTML = html;

        /* ── Share button handlers ── */
        area.querySelectorAll('.action-share-btn').forEach(function(btn) {
            btn.addEventListener('click', function(ev) {
                ev.stopPropagation();
                var text = btn.dataset.shareText;
                if (navigator.clipboard) {
                    navigator.clipboard.writeText(text).then(function() {
                        btn.textContent = 'Copied!';
                        setTimeout(function() { btn.textContent = 'Share'; }, 2000);
                    });
                } else {
                    prompt('Copy this text:', text);
                }
            });
        });
    }

    return {
        openOverlay: openOverlay,
        closeOverlay: closeOverlay,
        TYPE_COLORS: TYPE_COLORS,
    };
})();


/* ── Congress Contact Compose Overlay ────────────────────────────── */
/* CWC Agreement §7(a): Every message must be authorized by the sender.
   This means the user must see, edit, and explicitly confirm the message. */
(function() {
    document.addEventListener('click', function(e) {
        var btn = e.target.closest('#congress-contact-btn');
        if (!btn) return;
        e.preventDefault();
        var pk = btn.getAttribute('data-pk');
        if (!pk) return;
        openCongressCompose(pk);
    });

    function openCongressCompose(officialPk) {
        // Pre-flight check
        fetch('/api/congress/check/' + officialPk + '/')
            .then(function(r) { return r.json(); })
            .then(function(data) {
                if (data.error) {
                    alert(data.error);
                    return;
                }
                renderComposeOverlay(officialPk, data);
            })
            .catch(function(err) {
                if (err.message && err.message.indexOf('403') !== -1) {
                    alert('You must be signed in to contact Congress.');
                } else {
                    alert('Unable to check eligibility. Please try again.');
                }
            });
    }

    function renderComposeOverlay(officialPk, checkData) {
        // Remove existing overlay
        var old = document.getElementById('congress-compose-overlay');
        if (old) old.remove();

        var overlay = document.createElement('div');
        overlay.id = 'congress-compose-overlay';
        overlay.style.cssText = 'position:fixed;inset:0;z-index:1000;display:flex;align-items:center;justify-content:center;background:rgba(0,0,0,0.85);backdrop-filter:blur(4px);';

        var inner = document.createElement('div');
        inner.style.cssText = 'max-width:600px;width:100%;margin:0 auto;padding:0 20px;';

        var box = document.createElement('div');
        box.style.cssText = 'background:#1a1d27;border:1px solid #2a2d37;border-radius:8px;padding:24px;';

        // Check if user can send
        if (!checkData.can_send) {
            var failReasons = [];
            var checks = checkData.checks || {};
            for (var key in checks) {
                if (!checks[key].ok) failReasons.push(checks[key].reason);
            }
            box.innerHTML = '<h3 style="color:#e0e0e0;margin:0 0 12px;">Cannot Contact ' + escHtml(checkData.official_name || '') + '</h3>' +
                '<div style="color:#e74c3c;font-size:0.88rem;line-height:1.6;">' +
                failReasons.map(function(r) { return '<p style="margin:6px 0;">' + escHtml(r) + '</p>'; }).join('') +
                '</div>' +
                '<button id="congress-compose-close" style="margin-top:16px;padding:8px 20px;background:#2a2d37;border:1px solid #444;color:#e0e0e0;border-radius:4px;cursor:pointer;font-size:0.85rem;">Close</button>';
            inner.appendChild(box);
            overlay.appendChild(inner);
            document.body.appendChild(overlay);
            overlay.querySelector('#congress-compose-close').addEventListener('click', function() { overlay.remove(); });
            overlay.addEventListener('click', function(ev) { if (ev.target === overlay) overlay.remove(); });
            return;
        }

        // Build compose form
        var chamberLabel = checkData.chamber === 'senate' ? 'Senator' : 'Representative';
        box.innerHTML =
            '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:16px;">' +
                '<h3 style="color:#e0e0e0;margin:0;">Contact ' + chamberLabel + ' ' + escHtml(checkData.official_name || '') + '</h3>' +
                '<button id="congress-compose-close" style="background:none;border:1px solid #444;color:#e0e0e0;width:32px;height:32px;border-radius:50%;cursor:pointer;font-size:1rem;display:flex;align-items:center;justify-content:center;">&times;</button>' +
            '</div>' +
            '<div style="font-size:0.78rem;color:#9ca3af;margin-bottom:16px;">Via ' + (checkData.chamber === 'senate' ? 'Senate SOAPBox (SCWC)' : 'House CWC') + ' &mdash; official congressional correspondence system</div>' +
            '<div style="margin-bottom:12px;">' +
                '<label style="display:block;color:#9ca3af;font-size:0.82rem;margin-bottom:4px;">Topic</label>' +
                '<select id="congress-topic" style="width:100%;padding:8px 12px;font-size:0.88rem;border:1px solid #444;border-radius:4px;background:#2a2a3e;color:#e0e0e0;">' +
                    '<option value="">-- Select --</option>' +
                    '<option value="Immigration">Immigration</option>' +
                    '<option value="Healthcare">Healthcare</option>' +
                    '<option value="Education">Education</option>' +
                    '<option value="Economy">Economy / Jobs</option>' +
                    '<option value="Environment">Environment / Climate</option>' +
                    '<option value="Defense">Defense / Military</option>' +
                    '<option value="Civil Rights">Civil Rights</option>' +
                    '<option value="Budget">Budget / Spending</option>' +
                    '<option value="Gun Policy">Gun Policy</option>' +
                    '<option value="Housing">Housing</option>' +
                    '<option value="Other">Other</option>' +
                '</select>' +
            '</div>' +
            '<div style="margin-bottom:12px;">' +
                '<label style="display:block;color:#9ca3af;font-size:0.82rem;margin-bottom:4px;">Subject</label>' +
                '<input type="text" id="congress-subject" placeholder="Subject of your message" style="width:100%;padding:8px 12px;font-size:0.88rem;border:1px solid #444;border-radius:4px;background:#2a2a3e;color:#e0e0e0;box-sizing:border-box;">' +
            '</div>' +
            '<div style="margin-bottom:12px;">' +
                '<label style="display:block;color:#9ca3af;font-size:0.82rem;margin-bottom:4px;">Your Message</label>' +
                '<textarea id="congress-body" rows="8" placeholder="Write your message here. Be specific about what action you want taken." style="width:100%;padding:8px 12px;font-size:0.88rem;border:1px solid #444;border-radius:4px;background:#2a2a3e;color:#e0e0e0;resize:vertical;box-sizing:border-box;line-height:1.5;"></textarea>' +
            '</div>' +
            '<div style="font-size:0.72rem;color:#666;margin-bottom:16px;">By clicking Send, you authorize Civic Mirror to deliver this message on your behalf through the official congressional correspondence system. Your name, email, and address will be included as required for constituent verification.</div>' +
            '<div style="display:flex;gap:10px;justify-content:flex-end;">' +
                '<button id="congress-compose-cancel" style="padding:8px 20px;background:#2a2d37;border:1px solid #444;color:#e0e0e0;border-radius:4px;cursor:pointer;font-size:0.85rem;">Cancel</button>' +
                '<button id="congress-compose-send" style="padding:8px 24px;background:#4caf7d;border:none;color:#0f1117;border-radius:4px;cursor:pointer;font-size:0.85rem;font-weight:700;">Send Message</button>' +
            '</div>' +
            '<div id="congress-compose-status" style="margin-top:12px;font-size:0.82rem;display:none;"></div>';

        inner.appendChild(box);
        overlay.appendChild(inner);
        document.body.appendChild(overlay);

        // Event handlers
        overlay.querySelector('#congress-compose-close').addEventListener('click', function() { overlay.remove(); });
        overlay.querySelector('#congress-compose-cancel').addEventListener('click', function() { overlay.remove(); });
        overlay.addEventListener('click', function(ev) { if (ev.target === overlay) overlay.remove(); });

        overlay.querySelector('#congress-compose-send').addEventListener('click', function() {
            var subject = document.getElementById('congress-subject').value.trim();
            var body = document.getElementById('congress-body').value.trim();
            var topic = document.getElementById('congress-topic').value;
            var statusEl = document.getElementById('congress-compose-status');
            var sendBtn = this;

            if (!subject) { statusEl.style.display = 'block'; statusEl.style.color = '#e74c3c'; statusEl.textContent = 'Subject is required.'; return; }
            if (!body || body.length < 20) { statusEl.style.display = 'block'; statusEl.style.color = '#e74c3c'; statusEl.textContent = 'Please write a substantive message (at least 20 characters).'; return; }

            sendBtn.disabled = true;
            sendBtn.textContent = 'Sending...';
            statusEl.style.display = 'block';
            statusEl.style.color = '#9ca3af';
            statusEl.textContent = 'Validating and submitting...';

            fetch('/api/congress/send/', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json', 'X-CSRFToken': getCookie('csrftoken') },
                body: JSON.stringify({
                    official_pk: parseInt(officialPk),
                    subject: subject,
                    body: body,
                    topic: topic,
                }),
            })
            .then(function(r) { return r.json().then(function(d) { return { status: r.status, data: d }; }); })
            .then(function(result) {
                if (result.data.success) {
                    statusEl.style.color = '#4caf7d';
                    statusEl.textContent = 'Message submitted successfully.';
                    sendBtn.textContent = 'Sent';
                    setTimeout(function() { overlay.remove(); }, 2000);
                } else {
                    statusEl.style.color = '#e74c3c';
                    var reasons = result.data.reasons || [];
                    statusEl.textContent = reasons.length ? reasons.join(' ') : (result.data.error || 'Failed to send.');
                    sendBtn.disabled = false;
                    sendBtn.textContent = 'Send Message';
                }
            })
            .catch(function(err) {
                statusEl.style.color = '#e74c3c';
                statusEl.textContent = 'Network error. Please try again.';
                sendBtn.disabled = false;
                sendBtn.textContent = 'Send Message';
            });
        });

        // Focus subject field
        document.getElementById('congress-subject').focus();
    }
})();
