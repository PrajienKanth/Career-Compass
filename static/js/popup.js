/* Top-centre toast alerts. Every Flask flash message appears at the top
   centre of the screen, stays for 2 seconds (with a loading bar that
   empties) and slides away. Up to 3 can be stacked. Hovering pauses the
   timer; a click, the x button or Esc closes it early. Also available as
   window.ccPopup(message, type). */
(function () {
    "use strict";

    var DURATION_MS = 2000;
    var MAX_VISIBLE = 3;
    var stack = null;

    var TITLES = { success: "Success", danger: "Error", warning: "Heads up", info: "Info" };

    var MARKS = {
        success: '<path class="mark" d="M11 18.5 L16 23.5 L25 13"/>',
        danger:  '<path class="mark" d="M12.5 12.5 L23.5 23.5 M23.5 12.5 L12.5 23.5"/>',
        warning: '<path class="mark" d="M18 11 L18 20"/><circle class="dot" cx="18" cy="25" r="1.8"/>',
        info:    '<path class="mark" d="M18 17 L18 25"/><circle class="dot" cx="18" cy="11.5" r="1.8"/>'
    };

    function normalize(type) {
        type = (type || "info").toLowerCase();
        if (type === "error") { type = "danger"; }
        return TITLES[type] ? type : "info";
    }

    function ensureStack() {
        if (!stack) {
            stack = document.createElement("div");
            stack.className = "cc-toast-stack";
            stack.setAttribute("aria-live", "polite");
            document.body.appendChild(stack);
        }
        return stack;
    }

    function toast(message, type) {
        if (!message) { return; }
        type = normalize(type);

        var host = ensureStack();

        // keep at most MAX_VISIBLE: drop the oldest
        while (host.children.length >= MAX_VISIBLE) { host.removeChild(host.firstChild); }

        var el = document.createElement("div");
        el.className = "cc-toast cc-toast-" + type;
        el.setAttribute("role", type === "danger" ? "alert" : "status");
        el.style.setProperty("--cc-toast-ms", DURATION_MS + "ms");
        el.innerHTML =
            '<svg class="cc-toast-icon" viewBox="0 0 36 36" aria-hidden="true">' +
            '<circle class="bg" cx="18" cy="18" r="16"/>' +
            '<circle class="ring" cx="18" cy="18" r="15.5" pathLength="100"/>' + MARKS[type] + '</svg>' +
            '<div><span class="cc-toast-title"></span><span class="cc-toast-message"></span></div>' +
            '<button type="button" class="cc-toast-close" aria-label="Dismiss">&times;</button>' +
            '<div class="cc-toast-bar"><span></span></div>';
        // textContent: messages are never interpreted as HTML
        el.querySelector(".cc-toast-title").textContent = TITLES[type];
        el.querySelector(".cc-toast-message").textContent = String(message);

        host.appendChild(el);
        el.classList.add("is-in");

        var closed = false;
        var remaining = DURATION_MS;
        var startedAt = Date.now();
        var timer = setTimeout(close, remaining);

        function close() {
            if (closed) { return; }
            closed = true;
            clearTimeout(timer);
            document.removeEventListener("keydown", onKey);
            el.classList.remove("is-in");
            el.classList.add("is-out");
            setTimeout(function () { if (el.parentNode) { el.parentNode.removeChild(el); } }, 340);
        }

        function onKey(e) { if (e.key === "Escape") { close(); } }

        el.addEventListener("mouseenter", function () {
            if (closed) { return; }
            clearTimeout(timer);
            remaining -= Date.now() - startedAt;
            el.classList.add("is-paused");
        });
        el.addEventListener("mouseleave", function () {
            if (closed) { return; }
            startedAt = Date.now();
            timer = setTimeout(close, Math.max(remaining, 250));
            el.classList.remove("is-paused");
        });
        el.addEventListener("click", close);
        document.addEventListener("keydown", onKey);
    }

    window.ccPopup = toast;

    function init() {
        var data = document.getElementById("cc-flash-data");
        if (!data) { return; }
        var items = data.querySelectorAll("[data-category]");
        if (!items.length) { return; }
        data.hidden = true;
        items.forEach(function (node, i) {
            // tiny stagger so several messages cascade in
            setTimeout(function () {
                toast(node.textContent.trim(), node.getAttribute("data-category"));
            }, i * 160);
        });
    }

    if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", init); }
    else { init(); }
})();
