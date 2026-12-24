/* Motion for the dashboard and edit profile pages (.pro). */
(function () {
    "use strict";
    var root = document.querySelector(".pro");
    if (!root) { return; }

    /* career overview cards: tap or Enter opens one, tapping elsewhere closes it */
    var tiles = Array.prototype.slice.call(root.querySelectorAll(".kpi"));
    function openOnly(tile) {
        tiles.forEach(function (t) {
            t.classList.toggle("open", t === tile);
            t.setAttribute("aria-expanded", String(t === tile));
        });
    }
    document.addEventListener("click", function (e) {
        var tile = e.target.closest(".kpi");
        if (tile && e.target.closest("a")) { return; }
        openOnly(tile && !tile.classList.contains("open") ? tile : null);
    });
    tiles.forEach(function (tile) {
        tile.addEventListener("keydown", function (e) {
            if (e.key === "Enter" && e.target === tile) { openOnly(tile.classList.contains("open") ? null : tile); }
            if (e.key === "Escape") { openOnly(null); tile.blur(); }
        });
    });

    /* soft light that follows the pointer over recommendation cards */
    root.querySelectorAll(".notice").forEach(function (card) {
        card.addEventListener("pointermove", function (e) {
            var box = card.getBoundingClientRect();
            card.style.setProperty("--mx", (e.clientX - box.left) + "px");
            card.style.setProperty("--my", (e.clientY - box.top) + "px");
        });
    });

    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches || !("IntersectionObserver" in window) || !root.animate) { return; }

    var ease = "cubic-bezier(.2,.8,.2,1)";

    function countUp(el) {
        var target = parseInt(el.textContent, 10), start = null;
        if (!target) { return; }
        requestAnimationFrame(function step(now) {
            start = start || now;
            var k = Math.min(1, (now - start) / 900);
            el.textContent = Math.round(target * (1 - Math.pow(1 - k, 3)));
            if (k < 1) { requestAnimationFrame(step); }
        });
    }

    function enter(block, delay) {
        block.classList.remove("m-wait");
        block.animate([{ opacity: 0, transform: "translateY(18px)" }, { opacity: 1, transform: "none" }],
            { duration: 500, delay: delay, easing: ease, fill: "backwards" });
        block.querySelectorAll("[data-countup]").forEach(countUp);
        block.querySelectorAll(".meter i").forEach(function (bar) {
            bar.animate([{ width: "0" }, { width: bar.style.width }], { duration: 900, delay: delay + 150, easing: ease, fill: "backwards" });
        });
        block.querySelectorAll(".bar-track i").forEach(function (bar, i) {
            bar.animate([{ height: "0" }, { height: bar.style.height }], { duration: 700, delay: delay + i * 60, easing: ease, fill: "backwards" });
        });
        block.querySelectorAll(".heat-col:not(.heat-days)").forEach(function (column, i) {
            column.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 300, delay: delay + i * 22, fill: "backwards" });
        });
    }

    function start() {
        var blocks = root.querySelectorAll(".welcome, .pro-head, .notice, .kpi, .card-pro:not(.kpi)");
        var order = 0;
        var watcher = new IntersectionObserver(function (entries) {
            order = 0;
            entries.forEach(function (entry) {
                if (!entry.isIntersecting) { return; }
                watcher.unobserve(entry.target);
                enter(entry.target, Math.min(order++ * 70, 420));
            });
        }, { threshold: 0.05 });
        blocks.forEach(function (block) { block.classList.add("m-wait"); watcher.observe(block); });
    }

    /* begin when the page loader starts to fade, so the entrance is seen (never wait over 6s) */
    var waited = 0;
    (function wait() {
        var loader = document.getElementById("cc-page-loader");
        if (loader && !loader.classList.contains("cc-loader-hidden") && waited < 6000) {
            waited += 100;
            setTimeout(wait, 100);
        } else {
            start();
        }
    })();
})();
