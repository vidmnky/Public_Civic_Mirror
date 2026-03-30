// Ensure getLensSummary exists before the fetch can resolve
if (typeof getLensSummary === 'undefined') {
    var LENS_ORDER = ['balanced', 'liberal', 'conservative'];
    var LENS_LABELS = { balanced: 'Just the Facts', liberal: 'Progressive Lens', conservative: 'Conservative Lens' };
    var currentLens = 'balanced';
    function getLensSummary(bill) {
        if (currentLens === 'liberal') return bill.summary_liberal || bill.summary || bill.content_text || '';
        if (currentLens === 'conservative') return bill.summary_conservative || bill.summary || bill.content_text || '';
        return bill.summary || bill.content_text || '';
    }
}
(function() {
    var stageMap = {
        introduced: 'Introduced', in_committee: 'In Committee',
        passed_one: 'Passed One Chamber', passed_both: 'Passed Both',
        passed_first: 'Passed One Chamber', passed_second: 'Passed Both Chambers',
        signed: 'Signed into Law', vetoed: 'Vetoed', enrolled: 'Reported from Committee'
    };
    var _hotBills = [];

    function esc(s) {
        if (!s) return '';
        return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
    }

    var scrollEl = document.getElementById('hot-bills-scroll');
    var paused = false;

    window.updateBillSummaries = function() {
        scrollEl.innerHTML = '';
        _hotBills.forEach(function(b) {
            var card = document.createElement('a');
            card.className = 'hot-bill-card';
            // Link to sponsor's state page; skip if no state available
            var linkState = b.state || '';
            card.href = linkState ? '/state/' + linkState + '/?bill=' + b.id : '#';

            // Bill title — the name people recognize
            var title = b.title || '';
            var dot = title.indexOf('. ');
            if (dot > 0 && dot < 80) title = title.substring(0, dot);
            if (title.length > 80) title = title.substring(0, 77) + '...';

            // Impact line — plain-English one-liner
            var impact = b.impact_line || '';
            if (impact.length > 120) impact = impact.substring(0, 117) + '...';

            // Summary from lens
            var summary = getLensSummary(b);
            if (summary.length > 140) summary = summary.substring(0, 137) + '...';

            var partyClass = '';
            var partyLetter = '';
            if (b.sponsors && b.sponsors.length) {
                partyLetter = b.sponsors[0].party || '';
                if (partyLetter === 'R') partyClass = 'party-r';
                else if (partyLetter === 'D') partyClass = 'party-d';
            }

            var sponsorText = '';
            if (b.sponsors && b.sponsors.length) {
                sponsorText = '<span class="party ' + partyClass + '">(' + esc(partyLetter) + ')</span> ' + esc(b.sponsors[0].name);
            }

            var stageHtml = '';
            if (b.bill_stage) {
                stageHtml = '<span class="stage-pill">' + esc(stageMap[b.bill_stage] || b.bill_stage) + '</span>';
            }

            var stateBadge = b.bill_level === 'federal' ? 'US' : (b.state || '');
            var billNumHtml = b.bill_number ? '<span style="font-size:0.8em;color:#9b59b6;font-weight:700;margin-right:4px;">' + esc(b.bill_number) + '</span>' : '';

            card.innerHTML =
                '<div class="card-top">' +
                    '<span class="state-badge">' + esc(stateBadge) + '</span>' +
                    '<span class="score-badge">' + b.hot_score + ' mentions</span>' +
                '</div>' +
                '<div class="bill-title">' + billNumHtml + esc(title) + '</div>' +
                (impact ? '<div style="font-size:0.75em;color:#e0e0e0;font-style:italic;margin-bottom:4px;line-height:1.3;">' + esc(impact) + '</div>' : '') +
                (summary ? '<div class="bill-summary">' + esc(summary) + '</div>' : '') +
                '<div class="sponsor-line">' + sponsorText + (stageHtml ? ' ' + stageHtml : '') + '</div>' +
                (b.companion ? '<div style="font-size:0.7em;color:#9b59b6;margin-top:4px;">Companion: ' + esc(b.companion.bill_number) + '</div>' : '');

            scrollEl.appendChild(card);
        });
    };

    fetch('/api/hot-bills/?level=federal&limit=20')
        .then(function(r) { return r.json(); })
        .then(function(data) {
            _hotBills = data.bills || [];
            if (!_hotBills.length) return;

            var container = document.getElementById('hot-bills-container');
            container.style.display = '';

            try { updateBillSummaries(); } catch(e) { console.error('updateBillSummaries error:', e); }

            // Start auto-scroll AFTER cards are in the DOM
            startAutoScroll();
        })
        .catch(function(e) { console.error('hot bills fetch error:', e); });

    function startAutoScroll() {
        scrollEl.addEventListener('mouseenter', function() { paused = true; });
        scrollEl.addEventListener('mouseleave', function() { paused = false; });
        scrollEl.addEventListener('touchstart', function() { paused = true; });
        scrollEl.addEventListener('touchend', function() { setTimeout(function() { paused = false; }, 3000); });

        setInterval(function() {
            if (!paused && scrollEl.scrollWidth > scrollEl.clientWidth) {
                scrollEl.scrollLeft += 1;
                if (scrollEl.scrollLeft >= scrollEl.scrollWidth - scrollEl.clientWidth - 1) {
                    scrollEl.scrollLeft = 0;
                }
            }
        }, 30);
    }
})();

/* ── Leverage & Consequence Timeline — floating bubbles (home only) ── */
(function() {
    fetch('/api/leverage-issues/')
        .then(function(r) { return r.json(); })
        .then(function(data) {
            var issues = data.issues || [];
            if (!issues.length) return;

            var containerStyle = 'position:fixed;top:50%;transform:translateY(-50%);display:flex;flex-direction:column;gap:18px;z-index:40;';
            var leftCol = document.createElement('div');
            leftCol.id = 'leverage-bubbles-left';
            leftCol.setAttribute('style', containerStyle + 'left:18px;');
            var rightCol = document.createElement('div');
            rightCol.id = 'leverage-bubbles-right';
            rightCol.setAttribute('style', containerStyle + 'right:18px;');
            document.body.appendChild(leftCol);
            document.body.appendChild(rightCol);

            issues.forEach(function(issue, idx) {
                var bubble = document.createElement('div');
                bubble.className = 'leverage-bubble';
                bubble.style.background = issue.color;
                bubble.innerHTML = escHtml(issue.label) +
                    (issue.point_count ? '<span class="bubble-count">' + issue.point_count + '</span>' : '');
                bubble.addEventListener('click', function() { window.CivicLeverage.openOverlay(issue.id); });
                var target = (idx % 2 === 0) ? leftCol : rightCol;
                target.appendChild(bubble);
            });

            function checkWidth() {
                var hide = window.innerWidth < 1100;
                leftCol.style.display = hide ? 'none' : '';
                rightCol.style.display = hide ? 'none' : '';
            }
            checkWidth();
            window.addEventListener('resize', checkWidth);
        })
        .catch(function(e) { console.error('leverage issues fetch error:', e); });
})();
