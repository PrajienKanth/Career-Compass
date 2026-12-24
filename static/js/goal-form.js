document.documentElement.classList.add('js');
document.addEventListener('DOMContentLoaded', function () {
    const select = document.querySelector('select.gf-select');
    const cards = Array.from(document.querySelectorAll('.gf-card'));
    if (!select || !cards.length) { return; }
    const $ = function (id) { return document.getElementById(id); };
    const dateInput = document.querySelector('input[type=date]');
    const desc = document.querySelector('textarea');
    let filter = 'all';

    function tags(box, items) {
        box.replaceChildren();
        items.slice(0, 8).forEach(function (t, i) { const s = document.createElement('span'); s.textContent = t; s.style.animationDelay = (i * 40) + 'ms'; box.appendChild(s); });
    }
    function monthsLeft() {
        if (!dateInput || !dateInput.value) { return null; }
        const days = (new Date(dateInput.value) - new Date(new Date().toDateString())) / 86400000;
        return days;
    }
    function dayText() {
        const days = monthsLeft(), out = $('gfDays');
        if (days === null) { out.textContent = ''; return days; }
        out.textContent = days < 0 ? 'That date has passed.' : (days === 0 ? 'Today' : days + ' days from today');
        return days;
    }
    function summary() {
        const card = cards.find(function (c) { return c.classList.contains('sel'); });
        const title = $('gfSumTitle'), custom = card && card.dataset.id === '0';
        const next = card ? card.dataset.title : 'Choose a path';
        if (title.textContent !== next) { title.textContent = next; title.classList.remove('swap'); void title.offsetWidth; title.classList.add('swap'); }
        $('gfMeter').hidden = !card || custom;
        $('gfCustomWrap').hidden = !custom && !!card;
        if (!card || custom) { $('gfHaveBlock').hidden = true; $('gfMissBlock').hidden = true; $('gfPace').textContent = ''; return; }
        const have = JSON.parse(card.dataset.have), miss = JSON.parse(card.dataset.missing);
        $('gfSumMatch').textContent = card.dataset.match + '%'; $('gfSumBar').style.width = card.dataset.match + '%';
        $('gfHaveBlock').hidden = !have.length; $('gfMissBlock').hidden = !miss.length; tags($('gfHave'), have); tags($('gfMiss'), miss);
        const days = dayText();
        $('gfPace').textContent = (miss.length && days !== null && days > 0)
            ? 'About ' + Math.max(1, Math.round(days / 30)) + ' month(s) to learn ' + miss.length + ' skill(s): roughly ' + (miss.length / Math.max(1, days / 30)).toFixed(1) + ' skill a month.'
            : (miss.length ? 'Add a target date to see your pace.' : 'You already have every key skill for this path.');
    }
    function choose(card) {
        cards.forEach(function (c) { c.classList.toggle('sel', c === card); c.setAttribute('aria-pressed', c === card); });
        select.value = card.dataset.id; select.dispatchEvent(new Event('change', { bubbles: true })); summary();
    }
    function applyFilter() {
        const term = ($('gfSearch').value || '').toLowerCase().trim(); let shown = 0;
        cards.forEach(function (c) {
            const custom = c.dataset.id === '0';
            const ok = custom || (c.dataset.search.includes(term) && (filter === 'all' || (filter === 'degree' && +c.dataset.fit > 0) || (filter === 'match' && +c.dataset.match >= 50)));
            c.hidden = !ok; if (ok && !custom) { shown++; }
        });
        document.querySelector('.gf-empty').hidden = shown > 0;
    }
    cards.forEach(function (c) { c.setAttribute('aria-pressed', 'false'); c.addEventListener('click', function () { choose(c); }); });
    $('gfSearch').addEventListener('input', applyFilter);
    document.querySelectorAll('[data-filter]').forEach(function (b) {
        b.addEventListener('click', function () { document.querySelectorAll('[data-filter]').forEach(function (x) { x.classList.toggle('on', x === b); }); filter = b.dataset.filter; applyFilter(); });
    });
    document.querySelectorAll('[data-months]').forEach(function (b) {
        b.addEventListener('click', function () {
            const d = new Date(); d.setMonth(d.getMonth() + parseInt(b.dataset.months, 10));
            dateInput.value = d.toISOString().slice(0, 10); dateInput.dispatchEvent(new Event('input', { bubbles: true })); summary();
        });
    });
    if (dateInput) { dateInput.min = new Date().toISOString().slice(0, 10); ['input', 'change'].forEach(function (e) { dateInput.addEventListener(e, summary); }); }
    if (desc) { const upd = function () { $('gfCount').textContent = desc.value.length + ' / 500'; }; desc.addEventListener('input', upd); upd(); }

    const start = cards.find(function (c) { return c.dataset.id === select.value; });
    if (start) { choose(start); start.scrollIntoView({ block: 'nearest' }); } else { summary(); }
    $('goalForm').addEventListener('submit', function () { const b = $('gfSubmit'); b.disabled = true; b.querySelector('span').textContent = 'Saving...'; });
});
