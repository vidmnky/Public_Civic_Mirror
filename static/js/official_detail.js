/* official_detail.js — event listeners for official detail page */
(function() {
    var toggle = document.getElementById('detail-show-socials');
    if (toggle) {
        toggle.addEventListener('change', function() {
            document.getElementById('socials-section').style.display = this.checked ? 'block' : 'none';
        });
    }
    var answersToggle = document.getElementById('detail-show-answers');
    if (answersToggle) {
        answersToggle.addEventListener('change', function() {
            document.getElementById('answers-section').style.display = this.checked ? 'block' : 'none';
        });
    }
})();
