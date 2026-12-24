document.documentElement.classList.add('js');
document.addEventListener('DOMContentLoaded', function () {
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const nav = document.getElementById('lpNav');
    window.addEventListener('scroll', function () { nav.classList.toggle('scrolled', window.scrollY > 24); }, { passive: true });

    // typing headline
    const typed = document.getElementById('lpType');
    if (typed && !reduce) {
        const words = JSON.parse(typed.dataset.words);
        let w = 0, c = words[0].length, erasing = true;
        (function step() {
            c += erasing ? -1 : 1;
            typed.textContent = words[w].slice(0, c);
            if (erasing && c === 0) { erasing = false; w = (w + 1) % words.length; }
            else if (!erasing && c === words[w].length) { erasing = true; return setTimeout(step, 1800); }
            setTimeout(step, erasing ? 35 : 75);
        })();
    }

    // count-up numbers and ring fill
    function countUp(el) {
        const target = parseInt(el.dataset.count, 10) || 0, suffix = el.dataset.suffix || '';
        if (reduce) { el.textContent = target + suffix; return; }
        const t0 = performance.now(), dur = 1600;
        (function frame(t) {
            const k = Math.min(1, (t - t0) / dur), eased = 1 - Math.pow(1 - k, 3);
            el.textContent = Math.round(target * eased) + suffix;
            if (k < 1) { requestAnimationFrame(frame); }
        })(t0);
    }
    document.querySelectorAll('.lp-ring .fg').forEach(function (r) { setTimeout(function () { r.style.strokeDashoffset = 113 - 113 * (r.dataset.pct / 100); }, 400); });
    const heroCount = document.querySelector('.lp-ring b'); if (heroCount) { setTimeout(function () { countUp(heroCount); }, 400); }

    // reveal on scroll
    const io = new IntersectionObserver(function (entries) {
        entries.forEach(function (e) {
            if (!e.isIntersecting) { return; }
            e.target.classList.add('in');
            e.target.querySelectorAll('[data-count]').forEach(countUp);
            if (e.target.dataset.count && !e.target.closest('.lp-ring')) { countUp(e.target); }
            io.unobserve(e.target);
        });
    }, { threshold: 0.15 });
    document.querySelectorAll('[data-reveal]').forEach(function (el) { io.observe(el); });

    // feature spotlight follows the mouse
    document.querySelectorAll('.lp-feature').forEach(function (card) {
        card.addEventListener('pointermove', function (e) {
            const r = card.getBoundingClientRect();
            card.style.setProperty('--mx', (e.clientX - r.left) + 'px'); card.style.setProperty('--my', (e.clientY - r.top) + 'px');
        });
    });

    // hero cards drift with the mouse
    const art = document.getElementById('lpArt');
    if (art && !reduce && window.matchMedia('(pointer: fine)').matches) {
        document.addEventListener('pointermove', function (e) {
            const x = (e.clientX / window.innerWidth - 0.5), y = (e.clientY / window.innerHeight - 0.5);
            art.querySelectorAll('.lp-card').forEach(function (card) {
                const d = parseFloat(card.dataset.depth) || 10;
                card.style.transform = 'translate(' + (x * d * 2).toFixed(1) + 'px,' + (y * d * 2).toFixed(1) + 'px)';
            });
        });
    }

    // steps line draws as you scroll
    const steps = document.getElementById('lpSteps');
    if (steps) {
        function draw() {
            const r = steps.getBoundingClientRect(), h = window.innerHeight;
            steps.style.setProperty('--p', Math.max(0, Math.min(1, (h * 0.85 - r.top) / (h * 0.5))).toFixed(3));
        }
        window.addEventListener('scroll', draw, { passive: true }); draw();
    }

    // highlight the nav link of the section on screen
    const links = Array.from(document.querySelectorAll('.lp-nav-links a'));
    const spy = new IntersectionObserver(function (entries) {
        entries.forEach(function (e) { if (e.isIntersecting) { links.forEach(function (a) { a.classList.toggle('active', a.getAttribute('href') === '#' + e.target.id); }); } });
    }, { rootMargin: '-45% 0px -50% 0px' });
    links.forEach(function (a) { const t = document.querySelector(a.getAttribute('href')); if (t) { spy.observe(t); } });

    // smooth scroll for the nav links
    document.querySelectorAll('.lp-nav-links a, .lp-cta a[href^="#"]').forEach(function (a) {
        a.addEventListener('click', function (e) {
            const t = document.querySelector(a.getAttribute('href'));
            if (t) { e.preventDefault(); t.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth' }); }
        });
    });
});
