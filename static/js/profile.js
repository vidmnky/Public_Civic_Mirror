(function() {
    var form = document.getElementById('request-access-form');
    if (!form) return;
    var url = form.dataset.url;
    form.addEventListener('submit', function(e) {
        e.preventDefault();
        var fd = new FormData(this);
        fd.append('level', '1');
        var status = document.getElementById('request-access-status');
        fetch(url, {method:'POST', body:fd, headers:{'X-CSRFToken':fd.get('csrfmiddlewaretoken')}})
        .then(function(r){return r.json();}).then(function(d){
            if (d.success) { status.textContent='Request submitted!'; status.style.color='#4caf7d'; e.target.style.display='none'; }
            else { status.textContent=d.error||'Failed'; status.style.color='#e74c3c'; }
        }).catch(function(){ status.textContent='Network error'; status.style.color='#e74c3c'; });
    });
})();
