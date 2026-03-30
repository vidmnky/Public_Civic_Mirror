/* ── County Map ── */
(function() {
    var mapEl = document.getElementById('county-map');
    if (!mapEl) return;

    var stateCode = (document.body.dataset.state || '').toLowerCase();
    var map = L.map('county-map', {
        zoomControl: true,
        attributionControl: false,
        scrollWheelZoom: true
    });

    // Dark tiles
    L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
        maxZoom: 19
    }).addTo(map);

    var countyLayer = null;
    var selectedLayer = null;

    function style(feature) {
        return {
            fillColor: '#2a3a5c',
            weight: 1,
            opacity: 0.7,
            color: '#4a5a7c',
            fillOpacity: 0.5
        };
    }

    function highlightFeature(e) {
        var layer = e.target;
        if (layer === selectedLayer) return;
        layer.setStyle({ fillColor: '#3a5a8c', fillOpacity: 0.7, weight: 2, color: '#7eb8ff' });
    }

    function resetHighlight(e) {
        var layer = e.target;
        if (layer === selectedLayer) return;
        countyLayer.resetStyle(layer);
    }

    // Store original video column HTML for restore
    var videoCol = document.getElementById('video-col');
    var originalVideoHtml = videoCol ? videoCol.innerHTML : '';
    var _videoClickId = 0;

    function _escText(s) { var d = document.createElement('div'); d.textContent = s || ''; return d.innerHTML; }

    function onCountyClick(e) {
        var layer = e.target;
        var props = layer.feature.properties || {};
        var countyName = props.NAME || props.name || 'Unknown';

        // Deselect if clicking same county
        if (selectedLayer === layer) {
            countyLayer.resetStyle(selectedLayer);
            selectedLayer = null;
            ++_videoClickId;
            if (videoCol) videoCol.innerHTML = originalVideoHtml;
            return;
        }

        // Reset previous selection
        if (selectedLayer) countyLayer.resetStyle(selectedLayer);
        selectedLayer = layer;
        layer.setStyle({ fillColor: '#7eb8ff', fillOpacity: 0.8, weight: 2, color: '#fff' });

        // Fetch county videos
        if (!videoCol) return;
        var clickId = ++_videoClickId;
        fetch('/api/county-videos/' + stateCode.toUpperCase() + '/' + encodeURIComponent(countyName) + '/')
            .then(function(r) { return r.json(); })
            .then(function(data) {
                if (clickId !== _videoClickId) return; // stale response
                if (!data.videos || data.videos.length === 0) {
                    videoCol.innerHTML = originalVideoHtml;
                    return;
                }
                videoCol.innerHTML = '';
                data.videos.forEach(function(v, i) {
                    var wrap = document.createElement('div');
                    var h3 = document.createElement('h3');
                    if (i > 0) h3.style.marginTop = '0';
                    h3.textContent = countyName + ' — ' + (v.name || 'Anonymous');
                    wrap.appendChild(h3);
                    if (v.youtube_id) {
                        var iframe = document.createElement('iframe');
                        iframe.src = 'https://www.youtube.com/embed/' + v.youtube_id;
                        iframe.style.cssText = 'width:100%;aspect-ratio:16/9;border:none;border-radius:6px;';
                        iframe.allow = 'accelerometer;autoplay;clipboard-write;encrypted-media;gyroscope;picture-in-picture';
                        iframe.allowFullscreen = true;
                        wrap.appendChild(iframe);
                    } else {
                        var vid = document.createElement('video');
                        vid.controls = true;
                        vid.playsInline = true;
                        vid.preload = 'metadata';
                        vid.style.cssText = 'width:100%;border-radius:6px;';
                        vid.src = v.url;
                        wrap.appendChild(vid);
                    }
                    videoCol.appendChild(wrap);
                });
            })
            .catch(function() {
                videoCol.innerHTML = originalVideoHtml;
            });
    }

    function onEachFeature(feature, layer) {
        var props = feature.properties || {};
        var name = props.NAME || props.name || '';
        if (name) layer.bindTooltip(name, { sticky: true, className: 'county-tooltip' });
        layer.on({ mouseover: highlightFeature, mouseout: resetHighlight, click: onCountyClick });
    }

    // Expose county highlight for calendar event clicks
    window.highlightCountyOnMap = function(countyName) {
        if (!countyLayer || !countyName) return;
        var target = null;
        countyLayer.eachLayer(function(layer) {
            var props = layer.feature.properties || {};
            var name = (props.NAME || props.name || '').toLowerCase();
            if (name === countyName.toLowerCase()) target = layer;
        });
        if (!target) return;
        // Reset previous selection
        if (selectedLayer) countyLayer.resetStyle(selectedLayer);
        selectedLayer = target;
        target.setStyle({ fillColor: '#7eb8ff', fillOpacity: 0.8, weight: 2, color: '#fff' });
    };

    // Load state GeoJSON
    fetch('/static/geo/' + stateCode + '_counties.json')
        .then(function(r) { return r.json(); })
        .then(function(data) {
            countyLayer = L.geoJSON(data, { style: style, onEachFeature: onEachFeature }).addTo(map);
            map.fitBounds(countyLayer.getBounds(), { padding: [10, 10] });
        })
        .catch(function(err) {
            mapEl.innerHTML = '<div style="display:flex;align-items:center;justify-content:center;height:100%;color:#555;">Map unavailable</div>';
        });

    // Load worst rankings
    fetch('/api/state-worst/' + stateCode.toUpperCase() + '/')
        .then(function(r) { return r.json(); })
        .then(function(data) {
            var container = document.getElementById('worst-stats-list');
            if (!data.rankings || data.rankings.length === 0) {
                container.innerHTML = '<div style="color:#555;font-size:0.82em;">No ranking data available yet.</div>';
                return;
            }
            var html = '';
            data.rankings.forEach(function(r) {
                var suffix = r.rank === 50 ? ' (worst)' : r.rank >= 48 ? ' (bottom 3)' : '';
                var valStr = r.unit === '$' ? '$' + r.value.toLocaleString() : r.value + (r.unit ? ' ' + r.unit : '');
                html += '<div class="worst-stat">' +
                    '<div><span class="worst-stat-label">' + r.metric + '</span>' +
                    '<span class="worst-stat-value">' + valStr + '</span></div>' +
                    '<span class="worst-stat-rank">#' + r.rank + '/50' + suffix + '</span>' +
                    '</div>';
            });
            container.innerHTML = html;
        })
        .catch(function() {
            document.getElementById('worst-stats-list').innerHTML =
                '<div style="color:#555;font-size:0.82em;">Could not load rankings.</div>';
        });

    // Load top donors
    fetch('/api/top-donors/' + stateCode.toUpperCase() + '/')
        .then(function(r) { return r.json(); })
        .then(function(data) {
            var container = document.getElementById('top-donors-list');
            if (!data.donors || data.donors.length === 0) {
                container.innerHTML = '<div style="color:#555;font-size:0.82em;">No donor data available yet.</div>';
                return;
            }
            var html = '';
            data.donors.forEach(function(d) {
                var amt = '$' + Math.round(d.total).toLocaleString();
                html += '<div class="worst-stat donor-row" data-donor="' + d.name.replace(/"/g, '&quot;') + '">' +
                    '<div><span class="worst-stat-label">' + d.name + '</span></div>' +
                    '<span class="worst-stat-rank" style="color:#e8a838;">' + amt + '</span>' +
                    '</div>';
            });
            container.innerHTML = html;
        })
        .catch(function() {
            document.getElementById('top-donors-list').innerHTML =
                '<div style="color:#555;font-size:0.82em;">Could not load donors.</div>';
        });

    // Load recently passed legislation
    function _esc(s) { var d = document.createElement('div'); d.textContent = s || ''; return d.innerHTML; }
    var _passedBills = [];
    fetch('/api/recently-passed/' + stateCode.toUpperCase() + '/')
        .then(function(r) { return r.json(); })
        .then(function(data) {
            var container = document.getElementById('recently-passed-list');
            if (!data.bills || data.bills.length === 0) {
                container.innerHTML = '<div style="color:#555;font-size:0.78em;">No passed legislation tracked yet.</div>';
                return;
            }
            _passedBills = data.bills;
            var html = '';
            data.bills.forEach(function(b, i) {
                var stageClass = b.stage || '';
                html += '<div class="passed-bill" data-idx="' + i + '">' +
                    '<div class="passed-bill-title">' +
                    (b.bill_number ? '<span style="color:#7eb8ff;font-weight:600;">' + _esc(b.bill_number) + '</span> ' : '') +
                    _esc(b.title) + '</div>' +
                    '<div class="passed-bill-meta">' +
                    '<span class="passed-bill-stage ' + stageClass + '">' + _esc(b.stage) + '</span>' +
                    (b.updated_at ? ' &middot; ' + b.updated_at : '') +
                    '</div></div>';
            });
            container.innerHTML = html;
        })
        .catch(function() {
            document.getElementById('recently-passed-list').innerHTML =
                '<div style="color:#555;font-size:0.78em;">Could not load.</div>';
        });

    window._showPassedBill = function(idx) {
        var b = _passedBills[idx];
        if (!b) return;
        var viewer = document.getElementById('passed-viewer');
        var prev = document.querySelector('.passed-bill.active');
        if (prev) prev.classList.remove('active');
        if (viewer.style.display === 'block' && viewer.dataset.idx == idx) {
            viewer.style.display = 'none';
            viewer.dataset.idx = '';
            return;
        }
        var el = document.querySelector('.passed-bill[data-idx="' + idx + '"]');
        if (el) el.classList.add('active');
        viewer.dataset.idx = idx;
        var lensImpact = b.impact_line;
        if (typeof currentLens !== 'undefined') {
            if (currentLens === 'liberal') lensImpact = b.impact_line_liberal || b.impact_line;
            else if (currentLens === 'conservative') lensImpact = b.impact_line_conservative || b.impact_line;
        }
        var lensSummary = (typeof getLensSummary === 'function') ? getLensSummary(b) : (b.summary || b.content_text || '');
        var html = '<span class="pv-close">&times;</span>';
        if (lensImpact) html += '<div class="pv-impact">' + _esc(lensImpact) + '</div>';
        if (lensSummary) html += '<div class="pv-summary">' + _esc(lensSummary) + '</div>';
        if (!lensImpact && !lensSummary) html += '<div class="pv-summary" style="color:#555;">No summary available yet.</div>';
        if (b.source_url) html += '<a class="pv-link" href="' + _esc(b.source_url) + '" target="_blank" rel="noopener">Full text &rarr;</a>';
        viewer.innerHTML = html;
        viewer.style.display = 'block';
    };
    // Delegated event listeners (replacing inline onclick handlers)
    document.addEventListener('click', function(e) {
        // .donor-row click → showDonorDetail
        var donorRow = e.target.closest('.donor-row');
        if (donorRow && donorRow.dataset.donor) {
            showDonorDetail(donorRow.dataset.donor);
            return;
        }

        // .passed-bill click → _showPassedBill
        var passedBill = e.target.closest('.passed-bill');
        if (passedBill && passedBill.dataset.idx !== undefined) {
            window._showPassedBill(parseInt(passedBill.dataset.idx, 10));
            return;
        }

        // .pv-close click → hide passed-viewer and remove active class
        var pvClose = e.target.closest('.pv-close');
        if (pvClose) {
            var viewer = document.getElementById('passed-viewer');
            if (viewer) viewer.style.display = 'none';
            var active = document.querySelector('.passed-bill.active');
            if (active) active.classList.remove('active');
            return;
        }
    });
})();
