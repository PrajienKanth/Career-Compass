(function () {
    const dataEl = document.getElementById('courseData');
    const dlg = document.getElementById('courseModal');
    if (!dataEl || !dlg) { return; }
    const courses = {};
    JSON.parse(dataEl.textContent).forEach(function (c) { courses[c.id] = c; });
    const $ = function (id) { return document.getElementById(id); };
    let lastFocus = null;

    function el(tag, cls, text) { const n = document.createElement(tag); if (cls) { n.className = cls; } if (text != null) { n.textContent = text; } return n; }
    function icon(name) { const i = document.createElement('i'); i.className = 'fa-solid ' + name; return i; }
    function title(s) { return String(s).replace(/_/g, ' ').replace(/\b\w/g, function (m) { return m.toUpperCase(); }); }

    function setOpen(mod, open) { mod.classList.toggle('open', open); mod.querySelector('.cm-mod-head').setAttribute('aria-expanded', open); syncToggle(); }
    function syncToggle() {
        const mods = $('cmModules').querySelectorAll('.cm-mod');
        const all = mods.length && Array.from(mods).every(function (m) { return m.classList.contains('open'); });
        $('cmToggleAll').textContent = all ? 'Collapse all' : 'Expand all';
    }

    /* ---------- the 13 sections of a module ---------- */
    const SECTIONS = [
        ['Overview', 'Module Overview'], ['Objectives', 'Learning Objectives'], ['Prerequisites', 'Prerequisites'],
        ['Topics', 'Topics & Subtopics'], ['Notes', 'Notes & Explanation'], ['Examples', 'Examples'],
        ['Practice', 'Practical Exercises'], ['Assignment', 'Assignments'], ['Quiz', 'Quiz'],
        ['Mini project', 'Mini Project'], ['Resources', 'Learning Resources'], ['Assessment', 'Assessment'], ['Summary', 'Module Summary']
    ];
    function list(items, cls, iconName) {
        const ul = el('ul', cls || 'cm-list');
        items.forEach(function (t, k) { const li = el('li'); li.style.setProperty('--t', k); if (iconName) { li.appendChild(icon(iconName)); } li.appendChild(el('span', null, t)); ul.appendChild(li); });
        return ul;
    }
    function callout(label, text, iconName) {
        const box = el('div', 'cm-callout'); const h = el('strong'); h.appendChild(icon(iconName)); h.appendChild(document.createTextNode(label));
        box.appendChild(h); box.appendChild(el('p', null, text)); return box;
    }
    function render(idx, m, c, mi, goNext) {
        const f = document.createDocumentFragment();
        switch (idx) {
            case 0: {
                f.appendChild(el('p', 'cm-lead', m.overview));
                const row = el('div', 'cm-facts');
                [[m.weeks, 'fa-calendar-days'], ['About ' + m.hours + ' hours', 'fa-clock'], [m.topics.length + ' topics', 'fa-list'], [m.quiz.length + ' quiz questions', 'fa-circle-question']].forEach(function (x) {
                    const chip = el('span', 'cm-fact'); chip.appendChild(icon(x[1])); chip.appendChild(document.createTextNode(' ' + x[0])); row.appendChild(chip);
                });
                f.appendChild(row); break;
            }
            case 1: f.appendChild(el('p', 'cm-lead', 'By the end of this module you will be able to:')); f.appendChild(list(m.objectives, 'cm-list', 'fa-bullseye')); break;
            case 2: f.appendChild(callout(mi === 0 ? 'Before you start' : 'Complete first', m.prerequisites, 'fa-key')); break;
            case 3: {
                const wrap = el('div', 'cm-topic-list');
                m.topics.forEach(function (t, k) { const b = el('div', 'cm-topic'); b.style.setProperty('--t', k); b.appendChild(el('strong', null, (k + 1) + '. ' + t.name)); b.appendChild(list(t.subtopics, 'cm-sub', 'fa-angle-right')); wrap.appendChild(b); });
                f.appendChild(wrap); break;
            }
            case 4: f.appendChild(callout('Key idea', m.notes, 'fa-lightbulb')); break;
            case 5: m.examples.forEach(function (x) { const pre = el('pre', 'cm-code'); pre.appendChild(el('code', null, x)); f.appendChild(pre); }); break;
            case 6: {
                f.appendChild(el('p', 'cm-lead', 'Try these yourself. Tick each one when you finish.'));
                const ul = el('ul', 'cm-checks');
                m.exercises.forEach(function (x, k) { const li = el('li'); const id = 'ex-' + c.id + '-' + mi + '-' + k; const inp = el('input'); inp.type = 'checkbox'; inp.id = id; const lb = el('label', null, x); lb.htmlFor = id; li.appendChild(inp); li.appendChild(lb); ul.appendChild(li); });
                f.appendChild(ul); break;
            }
            case 7: m.assignments.forEach(function (x) { f.appendChild(callout('Assignment', x, 'fa-file-pen')); }); break;
            case 8: f.appendChild(buildQuiz(m.quiz)); break;
            case 9: f.appendChild(callout('Mini project', m.mini_project, 'fa-flag-checkered')); break;
            case 10: {
                f.appendChild(el('p', 'cm-lead', 'Good places to study this module. Each link opens a web search.'));
                const ul = el('ul', 'cm-res');
                m.resources.forEach(function (r) {
                    const li = el('li'), a = el('a', null, r.name); a.href = 'https://www.google.com/search?q=' + encodeURIComponent(r.name); a.target = '_blank'; a.rel = 'noopener noreferrer';
                    li.appendChild(icon('fa-book-open-reader')); li.appendChild(a); const ext = icon('fa-arrow-up-right-from-square'); ext.className += ' cm-ext'; li.appendChild(ext); ul.appendChild(li);
                });
                f.appendChild(ul); break;
            }
            case 11: {
                const a = m.assessment; f.appendChild(el('p', 'cm-lead', 'Pass mark: ' + a.pass_mark + '%. Your score is made up of:'));
                const bars = el('div', 'cm-bars');
                a.parts.forEach(function (p) {
                    const row = el('div', 'cm-bar-row'); row.appendChild(el('span', null, p[0])); const track = el('div', 'cm-bar'); const fill = el('i'); fill.style.setProperty('--w', p[1] + '%'); track.appendChild(fill);
                    row.appendChild(track); row.appendChild(el('b', null, p[1] + '%')); bars.appendChild(row);
                });
                f.appendChild(bars); f.appendChild(el('p', 'cm-lead', 'You are ready for the next module when you can:')); f.appendChild(list(a.ready_when, 'cm-list', 'fa-circle-check')); break;
            }
            default: {
                f.appendChild(el('p', 'cm-lead', 'Key takeaways')); f.appendChild(list(m.summary.takeaways, 'cm-list', 'fa-star'));
                if (m.summary.next) {
                    const nb = el('button', 'cm-btn cm-next', 'Next module: ' + m.summary.next); nb.type = 'button'; nb.appendChild(document.createTextNode(' ')); nb.appendChild(icon('fa-arrow-right')); nb.addEventListener('click', goNext); f.appendChild(nb);
                } else { f.appendChild(callout('Next', 'Finish the capstone project to complete the course.', 'fa-flag-checkered')); }
            }
        }
        return f;
    }
    function buildQuiz(questions) {
        const box = el('div', 'cm-quiz'), score = el('p', 'cm-score', 'Choose an answer for each question.'); let right = 0, done = 0;
        questions.forEach(function (q, qi) {
            const card = el('div', 'cm-q'); card.appendChild(el('strong', null, (qi + 1) + '. ' + q.q));
            const opts = el('div', 'cm-opts');
            q.options.forEach(function (o, oi) {
                const b = el('button', 'cm-opt', o); b.type = 'button';
                b.addEventListener('click', function () {
                    if (card.dataset.done) { return; } card.dataset.done = '1'; done++;
                    opts.querySelectorAll('.cm-opt').forEach(function (x, k) { x.disabled = true; if (k === q.answer) { x.classList.add('right'); } });
                    if (oi === q.answer) { right++; } else { b.classList.add('wrong'); }
                    if (done === questions.length) { score.textContent = 'You scored ' + right + ' out of ' + questions.length + (right === questions.length ? '. Great work!' : '. Review the notes and try again later.'); score.classList.add('shown'); }
                });
                opts.appendChild(b);
            });
            card.appendChild(opts); box.appendChild(card);
        });
        box.appendChild(score); return box;
    }
    function buildTabs(m, c, mi, sec) {
        const root = el('div', 'cm-tabs-wrap'), bar = el('div', 'cm-tabs'), view = el('div', 'cm-tabpanel'), tabs = [];
        bar.setAttribute('role', 'tablist'); bar.setAttribute('aria-label', m.title + ' sections');
        function show(idx, focus) {
            tabs.forEach(function (t, k) { const on = k === idx; t.classList.toggle('on', on); t.setAttribute('aria-selected', on); t.tabIndex = on ? 0 : -1; });
            const h = el('h4', 'cm-sec-title', SECTIONS[idx][1]);
            view.replaceChildren(h, render(idx, m, c, mi, function () {
                const next = sec.nextElementSibling; if (next) { setOpen(next, true); next.scrollIntoView({ behavior: 'smooth', block: 'nearest' }); }
            }));
            view.classList.remove('swap'); void view.offsetWidth; view.classList.add('swap');
            view.setAttribute('role', 'tabpanel'); tabs[idx].scrollIntoView({ block: 'nearest', inline: 'center', behavior: 'smooth' });
            if (focus) { tabs[idx].focus(); }
        }
        SECTIONS.forEach(function (sx, k) {
            const t = el('button', 'cm-tab', sx[0]); t.type = 'button'; t.setAttribute('role', 'tab');
            t.addEventListener('click', function () { show(k); });
            t.addEventListener('keydown', function (e) {
                if (e.key === 'ArrowRight') { e.preventDefault(); show((k + 1) % SECTIONS.length, true); }
                else if (e.key === 'ArrowLeft') { e.preventDefault(); show((k + SECTIONS.length - 1) % SECTIONS.length, true); }
                else if (e.key === 'Home') { e.preventDefault(); show(0, true); } else if (e.key === 'End') { e.preventDefault(); show(SECTIONS.length - 1, true); }
            });
            tabs.push(t); bar.appendChild(t);
        });
        root.appendChild(bar); root.appendChild(view); show(0); return root;
    }

    function fill(c) {
        $('cmLevel').textContent = (c.level || 'Course') + ' course';
        $('cmTitle').textContent = c.title;
        $('cmDesc').textContent = c.description || '';
        const meta = $('cmMeta'); meta.replaceChildren();
        [c.duration, (c.modules || []).length + ' modules', '13 sections each', c.institution].filter(Boolean).forEach(function (t) { meta.appendChild(el('span', 'cm-chip', t)); });
        (c.skills || []).forEach(function (s) { meta.appendChild(el('span', 'cm-chip skill', title(s))); });

        const wrap = $('cmModules'); wrap.replaceChildren();
        (c.modules || []).forEach(function (m, i) {
            const sec = el('section', 'cm-mod'); sec.style.setProperty('--i', i);
            const head = el('button', 'cm-mod-head'); head.type = 'button'; head.setAttribute('aria-expanded', 'false');
            const t = el('span', 'cm-mod-title'); t.appendChild(el('strong', null, m.title)); t.appendChild(el('small', null, m.weeks + ' · about ' + m.hours + ' hours'));
            head.appendChild(el('span', 'cm-num', i + 1)); head.appendChild(t); const chev = icon('fa-chevron-down'); chev.className += ' cm-chev'; head.appendChild(chev);
            const panel = el('div', 'cm-mod-panel'), inner = el('div', 'cm-mod-inner');
            inner.appendChild(buildTabs(m, c, i, sec));
            panel.appendChild(inner); sec.appendChild(head); sec.appendChild(panel); wrap.appendChild(sec);
            head.addEventListener('click', function () { setOpen(sec, !sec.classList.contains('open')); });
        });
        const first = wrap.querySelector('.cm-mod'); if (first) { setOpen(first, true); }
        const proj = $('cmProject'); proj.replaceChildren();
        if (c.project) { const s = el('strong'); s.appendChild(icon('fa-flag-checkered')); s.appendChild(document.createTextNode('Capstone project')); proj.appendChild(s); proj.appendChild(el('p', null, c.project)); }
        proj.hidden = !c.project;

        const foot = $('cmFoot'); foot.replaceChildren();
        const status = el('span', 'cm-status', c.status ? 'Your status: ' + c.status : 'Not enrolled yet');
        const form = el('form'); form.method = 'POST'; form.action = window.CC_ENROLL_URL.replace('/0/', '/' + c.id + '/');
        const token = document.querySelector('meta[name="csrf-token"]');
        if (token) { const h = el('input'); h.type = 'hidden'; h.name = 'csrf_token'; h.value = token.content; form.appendChild(h); }
        function btn(text, cls, action) { const b = el('button', 'cm-btn ' + (cls || ''), text); b.type = 'submit'; if (action) { b.name = 'action'; b.value = action; } return b; }
        if (!c.status) { form.appendChild(btn('Enroll in this course')); }
        else { if (c.status !== 'Completed') { form.appendChild(btn('Mark completed')); form.lastChild.name = 'action'; form.lastChild.value = 'complete'; } form.appendChild(btn('Drop', 'ghost', 'drop')); }
        foot.appendChild(status); foot.appendChild(form);
        syncToggle();
        $('cmModules').parentNode.scrollTop = 0;
    }

    function open(id, opener) {
        const c = courses[id]; if (!c) { return; }
        lastFocus = opener || document.activeElement; fill(c);
        document.documentElement.classList.add('cm-open');
        if (typeof dlg.showModal === 'function') { dlg.showModal(); } else { dlg.setAttribute('open', ''); }
        dlg.querySelector('.cm-close').focus();
    }
    function close() {
        if (!dlg.open) { return; }
        const done = function () { dlg.classList.remove('closing'); dlg.close(); };
        if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) { done(); } else { dlg.classList.add('closing'); setTimeout(done, 190); }
    }
    dlg.addEventListener('close', function () { document.documentElement.classList.remove('cm-open'); if (lastFocus && lastFocus.focus) { lastFocus.focus(); } });
    dlg.addEventListener('cancel', function (e) { e.preventDefault(); close(); });
    dlg.addEventListener('click', function (e) { if (e.target === dlg) { close(); } });
    dlg.querySelector('.cm-close').addEventListener('click', close);
    $('cmToggleAll').addEventListener('click', function () {
        const mods = Array.from($('cmModules').querySelectorAll('.cm-mod')), all = mods.every(function (m) { return m.classList.contains('open'); });
        mods.forEach(function (m) { setOpen(m, !all); });
    });

    document.addEventListener('click', function (e) {
        const btn = e.target.closest('.course-details-btn');
        if (btn) { open(btn.dataset.courseId, btn); return; }
        const card = e.target.closest('.course-card');
        if (card && !e.target.closest('a, button, form, input, select, label')) { const b = card.querySelector('.course-details-btn'); if (b) { open(b.dataset.courseId, b); } }
    });
})();
