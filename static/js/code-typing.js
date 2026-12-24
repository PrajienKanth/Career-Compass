/* Better typing in the code editor: Tab, auto-indent, auto-close brackets,
   comment toggle, line numbers and a live status bar. */
(function () {
    const PAIRS = { '(': ')', '[': ']', '{': '}', '"': '"', "'": "'" };
    const CLOSERS = new Set([')', ']', '}', '"', "'"]);
    const INDENT = '    ';
    let typingTimer;

    function commentMark() {
        const lang = document.getElementById('language');
        return lang && lang.value === 'python' ? '# ' : '// ';
    }

    function statusBar(host) {
        const bar = document.createElement('div');
        bar.className = 'cc-editor-status';
        bar.innerHTML = '<span data-pos>Ln 1, Col 1</span><span>Spaces: 4</span><span data-len>0 chars</span>' +
            '<span class="cc-typing" data-typing><i></i><i></i><i></i> typing</span>';
        host.insertAdjacentElement('afterend', bar);
        return bar;
    }

    function flashTyping(bar) {
        bar.classList.add('is-typing');
        clearTimeout(typingTimer);
        typingTimer = setTimeout(function () { bar.classList.remove('is-typing'); }, 700);
    }

    /* ---------- plain textarea (when CodeMirror is not available) ---------- */
    function enhanceTextarea(ta) {
        if (ta.dataset.ccTyping) { return; }
        ta.dataset.ccTyping = '1';
        ta.setAttribute('wrap', 'off');
        ta.spellcheck = false;
        ta.setAttribute('autocapitalize', 'off');

        const wrap = document.createElement('div');
        wrap.className = 'cc-ta-wrap';
        const gutter = document.createElement('div');
        gutter.className = 'cc-ta-gutter';
        gutter.setAttribute('aria-hidden', 'true');
        ta.parentNode.insertBefore(wrap, ta);
        wrap.appendChild(gutter);
        wrap.appendChild(ta);
        const bar = statusBar(wrap);

        // line numbers must use exactly the same box metrics as the text
        function matchMetrics() {
            const cs = getComputedStyle(ta);
            ['paddingTop', 'paddingBottom', 'lineHeight', 'fontSize', 'fontFamily'].forEach(function (k) { gutter.style[k] = cs[k]; });
        }
        matchMetrics();

        function refresh() {
            const lines = ta.value.split('\n').length;
            if (gutter.childElementCount !== lines) {
                gutter.innerHTML = Array.from({ length: lines }, function (_, i) { return '<span>' + (i + 1) + '</span>'; }).join('');
            }
            gutter.scrollTop = ta.scrollTop;
            const before = ta.value.slice(0, ta.selectionStart).split('\n');
            bar.querySelector('[data-pos]').textContent = 'Ln ' + before.length + ', Col ' + (before[before.length - 1].length + 1);
            bar.querySelector('[data-len]').textContent = ta.value.length + ' chars';
        }

        function insert(text) {
            ta.focus();
            if (!document.execCommand || !document.execCommand('insertText', false, text)) {
                ta.setRangeText(text, ta.selectionStart, ta.selectionEnd, 'end');
            }
        }

        function lineBounds() {
            const v = ta.value;
            const start = v.lastIndexOf('\n', ta.selectionStart - 1) + 1;
            let end = v.indexOf('\n', ta.selectionEnd);
            if (end === -1) { end = v.length; }
            return [start, end];
        }

        function rewriteLines(fn) {
            const [start, end] = lineBounds();
            const block = ta.value.slice(start, end).split('\n').map(fn).join('\n');
            ta.setSelectionRange(start, end);
            insert(block);
            ta.setSelectionRange(start, start + block.length);
        }

        ta.addEventListener('keydown', function (e) {
            const v = ta.value, s = ta.selectionStart, en = ta.selectionEnd, hasSel = s !== en;
            if (e.key === 'Tab') {
                e.preventDefault();
                if (e.shiftKey) {
                    rewriteLines(function (l) { return l.replace(/^( {1,4}|\t)/, ''); });
                } else if (hasSel && v.slice(s, en).includes('\n')) {
                    rewriteLines(function (l) { return INDENT + l; });
                } else {
                    const col = s - (v.lastIndexOf('\n', s - 1) + 1);
                    insert(' '.repeat(4 - (col % 4)));
                }
            } else if (e.key === 'Enter' && !e.ctrlKey && !e.metaKey) {
                e.preventDefault();
                const lineStart = v.lastIndexOf('\n', s - 1) + 1;
                const indent = (v.slice(lineStart, s).match(/^[ \t]*/) || [''])[0];
                const prev = v.slice(lineStart, s).trimEnd().slice(-1);
                const extra = [':', '{', '(', '['].includes(prev) ? INDENT : '';
                const next = v[en];
                if (extra && PAIRS[prev] && next === PAIRS[prev]) {
                    insert('\n' + indent + extra + '\n' + indent);
                    const pos = ta.selectionStart - indent.length - 1;
                    ta.setSelectionRange(pos, pos);
                } else {
                    insert('\n' + indent + extra);
                }
            } else if (PAIRS[e.key] && !e.ctrlKey && !e.metaKey && !e.altKey) {
                const prevChar = v[s - 1] || '';
                const isQuote = e.key === '"' || e.key === "'";
                if (hasSel) {
                    e.preventDefault();
                    const chosen = v.slice(s, en);
                    insert(e.key + chosen + PAIRS[e.key]);
                    ta.setSelectionRange(s + 1, s + 1 + chosen.length);
                } else if (isQuote && v[s] === e.key) {
                    e.preventDefault();
                    ta.setSelectionRange(s + 1, s + 1);
                } else if (!(isQuote && /\w/.test(prevChar))) {
                    e.preventDefault();
                    insert(e.key + PAIRS[e.key]);
                    ta.setSelectionRange(s + 1, s + 1);
                }
            } else if (CLOSERS.has(e.key) && !hasSel && v[s] === e.key) {
                e.preventDefault();
                ta.setSelectionRange(s + 1, s + 1);
            } else if (e.key === 'Backspace' && !hasSel && PAIRS[v[s - 1]] && PAIRS[v[s - 1]] === v[s]) {
                e.preventDefault();
                ta.setSelectionRange(s - 1, s + 1);
                insert('');
            } else if (e.key === '/' && (e.ctrlKey || e.metaKey)) {
                e.preventDefault();
                const mark = commentMark();
                const [a, b] = lineBounds();
                const all = ta.value.slice(a, b).split('\n').filter(function (l) { return l.trim(); });
                const commented = all.length && all.every(function (l) { return l.trim().startsWith(mark.trim()); });
                rewriteLines(function (l) {
                    if (!l.trim()) { return l; }
                    return commented ? l.replace(mark.trim() + ' ', '').replace(mark.trim(), '') : l.replace(/^(\s*)/, '$1' + mark);
                });
            }
        });
        ['input', 'keyup', 'click', 'select'].forEach(function (ev) { ta.addEventListener(ev, refresh); });
        ta.addEventListener('input', function () { flashTyping(bar); });
        ta.addEventListener('scroll', function () { gutter.scrollTop = ta.scrollTop; });
        refresh();
    }

    /* ---------- CodeMirror (when the CDN script loaded) ---------- */
    function enhanceCodeMirror(cm) {
        const keys = { 'Tab': function (c) { c.somethingSelected() ? c.indentSelection('add') : c.execCommand('insertSoftTab'); },
                       'Shift-Tab': 'indentLess', 'Ctrl-/': 'toggleComment' };
        Object.keys(PAIRS).forEach(function (open) {
            const close = PAIRS[open];
            keys["'" + open + "'"] = function (c) {
                if (c.somethingSelected()) { c.replaceSelection(open + c.getSelection() + close); return; }
                const cur = c.getCursor(), next = c.getRange(cur, { line: cur.line, ch: cur.ch + 1 });
                if (next === close && (open === close)) { c.setCursor({ line: cur.line, ch: cur.ch + 1 }); return; }
                const before = c.getRange({ line: cur.line, ch: Math.max(0, cur.ch - 1) }, cur);
                if (open === close && /\w/.test(before)) { c.replaceSelection(open); return; }
                c.replaceSelection(open + close); c.setCursor({ line: cur.line, ch: cur.ch + 1 });
            };
        });
        ['}', ']', ')'].forEach(function (close) {
            keys["'" + close + "'"] = function (c) {
                const cur = c.getCursor();
                if (c.getRange(cur, { line: cur.line, ch: cur.ch + 1 }) === close) { c.setCursor({ line: cur.line, ch: cur.ch + 1 }); } else { c.replaceSelection(close); }
            };
        });
        cm.setOption('indentUnit', 4); cm.setOption('tabSize', 4); cm.setOption('indentWithTabs', false);
        cm.setOption('smartIndent', true); cm.setOption('lineNumbers', true);
        cm.setOption('extraKeys', Object.assign({}, cm.getOption('extraKeys') || {}, keys));
        const bar = statusBar(cm.getWrapperElement());
        function refresh() {
            const c = cm.getCursor();
            bar.querySelector('[data-pos]').textContent = 'Ln ' + (c.line + 1) + ', Col ' + (c.ch + 1);
            bar.querySelector('[data-len]').textContent = cm.getValue().length + ' chars';
        }
        cm.on('cursorActivity', refresh);
        cm.on('change', function () { flashTyping(bar); refresh(); });
        refresh();
    }

    function start() {
        const ta = document.getElementById('code-editor');
        if (!ta) { return; }
        if (typeof CodeMirror === 'undefined') { enhanceTextarea(ta); return; }
        let tries = 0;
        (function wait() {
            const node = document.querySelector('.CodeMirror');
            if (node && node.CodeMirror) { enhanceCodeMirror(node.CodeMirror); }
            else if (++tries < 15) { setTimeout(wait, 200); }
            else { enhanceTextarea(ta); }
        })();
    }
    if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', start); } else { start(); }
})();
