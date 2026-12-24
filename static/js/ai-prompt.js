/* AI prompt box: live counter, send-button state, ripple, shortcuts and a typing placeholder. */
document.addEventListener('DOMContentLoaded', function () {
    const input = document.getElementById('chatInput');
    const send = document.getElementById('sendMessage');
    if (!input || !send) { return; }
    const wrap = input.closest('.chat-input-wrap');
    const footer = document.querySelector('.input-footer') || wrap.parentNode;
    const limit = parseInt(input.getAttribute('maxlength'), 10) || 2000;

    const count = document.createElement('span');
    count.className = 'cc-count';
    footer.appendChild(count);
    function update() {
        const n = input.value.length;
        count.textContent = n + ' / ' + limit;
        count.classList.toggle('warn', n > limit * 0.85);
        count.classList.toggle('max', n >= limit);
        wrap.classList.toggle('has-text', input.value.trim().length > 0);
    }
    input.addEventListener('input', update);
    new MutationObserver(update).observe(input, { attributes: true, attributeFilter: ['value'] });
    setInterval(update, 400);  // catches the box being cleared after sending
    update();

    send.addEventListener('click', function (e) {
        const r = send.getBoundingClientRect();
        const dot = document.createElement('span');
        dot.className = 'cc-ripple';
        dot.style.cssText = 'width:20px;height:20px;left:' + (e.clientX - r.left - 10) + 'px;top:' + (e.clientY - r.top - 10) + 'px';
        send.style.position = send.style.position || 'relative'; send.style.overflow = 'hidden';
        send.appendChild(dot);
        setTimeout(function () { dot.remove(); }, 650);
    });

    // "/" or Ctrl+K jumps to the prompt box
    document.addEventListener('keydown', function (e) {
        const typing = /input|textarea|select/i.test((document.activeElement || {}).tagName || '');
        if ((e.key === '/' && !typing) || (e.key.toLowerCase() === 'k' && (e.ctrlKey || e.metaKey))) { e.preventDefault(); input.focus(); }
    });

    // typing placeholder
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) { return; }
    const original = input.getAttribute('placeholder') || '';
    const ideas = ['Which career fits my skills?', 'What should I learn next?', 'Make me a 4-week study plan', 'How do I prepare for interviews?'];
    let i = 0, j = 0, erasing = false, timer;
    function tick() {
        if (document.activeElement === input || input.value) { input.setAttribute('placeholder', original); timer = setTimeout(tick, 1200); return; }
        const text = ideas[i];
        j += erasing ? -1 : 1;
        input.setAttribute('placeholder', text.slice(0, j) + '|');
        if (!erasing && j === text.length) { erasing = true; timer = setTimeout(tick, 1500); return; }
        if (erasing && j === 0) { erasing = false; i = (i + 1) % ideas.length; }
        timer = setTimeout(tick, erasing ? 25 : 55);
    }
    timer = setTimeout(tick, 1500);
});
