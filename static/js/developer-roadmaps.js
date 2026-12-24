document.addEventListener('DOMContentLoaded', function () {
    const cards = Array.from(document.querySelectorAll('.rm-card'));
    const search = document.getElementById('rm-search');
    const chips = document.querySelectorAll('.rm-chip');
    const empty = document.querySelector('.rm-empty');
    let domain = '';

    // fade the cards in as they scroll into view
    if ('IntersectionObserver' in window) {
        const io = new IntersectionObserver(function (entries) {
            entries.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } });
        }, { threshold: 0.12 });
        cards.forEach(function (c) { io.observe(c); });
    } else {
        cards.forEach(function (c) { c.classList.add('in'); });
    }

    // open and close a roadmap
    cards.forEach(function (card) {
        const btn = card.querySelector('.rm-toggle');
        const panel = card.querySelector('.rm-panel');
        btn.addEventListener('click', function () {
            const open = panel.classList.toggle('open');
            btn.setAttribute('aria-expanded', open);
            btn.querySelector('span').textContent = open ? 'Hide roadmap' : 'View roadmap';
        });
    });

    // search and domain filter
    function apply() {
        const term = (search.value || '').toLowerCase().trim();
        let shown = 0;
        cards.forEach(function (card) {
            const ok = card.dataset.title.includes(term) && (!domain || card.dataset.domain === domain);
            card.hidden = !ok;
            if (ok) { shown++; card.classList.add('in'); }
        });
        empty.hidden = shown > 0;
    }
    search.addEventListener('input', apply);
    chips.forEach(function (chip) {
        chip.addEventListener('click', function () {
            chips.forEach(function (c) { c.classList.remove('active'); });
            chip.classList.add('active');
            domain = chip.dataset.domain;
            apply();
        });
    });

    // open the roadmap named in the link, e.g. /developer-roadmaps#rm-3
    const target = location.hash && document.querySelector(location.hash);
    if (target && target.classList.contains('rm-panel')) {
        const card = target.closest('.rm-card');
        card.classList.add('in');
        card.querySelector('.rm-toggle').click();
        setTimeout(function () { card.scrollIntoView({ behavior: 'smooth', block: 'center' }); }, 150);
    }
});
