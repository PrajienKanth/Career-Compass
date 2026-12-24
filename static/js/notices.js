/* Dismiss recommendation cards. Remembered in this browser only. */
(function () {
    "use strict";
    var cards = Array.prototype.slice.call(document.querySelectorAll(".notice"));
    var restore = document.getElementById("noticeRestore"), count = document.getElementById("noticeCount");
    if (!cards.length) { return; }
    var name = "cc-dismissed", hidden = [];
    try { hidden = JSON.parse(localStorage.getItem(name)) || []; } catch (e) { hidden = []; }

    function update() {
        var shown = 0;
        cards.forEach(function (c) {
            c.hidden = hidden.indexOf(c.dataset.key) !== -1;
            if (!c.hidden) { shown++; }
        });
        restore.hidden = shown === cards.length;
        if (count) { count.textContent = shown; }
        try { localStorage.setItem(name, JSON.stringify(hidden.slice(-50))); } catch (e) { /* private window */ }
    }

    var still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    /* slide the card out, then glide the others into the gap */
    function dismiss(card) {
        function finish() {
            var before = cards.map(function (c) { return c.getBoundingClientRect(); });
            hidden.push(card.dataset.key);
            update();
            if (still) { return; }
            cards.forEach(function (c, i) {
                var now = c.getBoundingClientRect(), dx = before[i].left - now.left, dy = before[i].top - now.top;
                if (!c.hidden && (dx || dy)) {
                    c.animate([{ transform: "translate(" + dx + "px," + dy + "px)" }, { transform: "none" }], { duration: 320, easing: "cubic-bezier(.2,.8,.2,1)" });
                }
            });
        }
        if (still) { finish(); return; }
        var out = card.animate([{ opacity: 1, transform: "none" }, { opacity: 0, transform: "translateX(40px) scale(.94)" }], { duration: 220, easing: "ease-in" });
        out.onfinish = finish;
    }

    cards.forEach(function (c) {
        c.querySelector(".notice-close").addEventListener("click", function () { dismiss(c); });
    });
    restore.addEventListener("click", function () { hidden = []; update(); });
    update();
})();
