/* Account & Privacy page: reveal animation, password visibility, strength meter,
   resend countdown, submit spinner. No inline handlers (CSP-safe). */
(function () {
    "use strict";

    var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    /* staggered reveal */
    var items = [].slice.call(document.querySelectorAll("[data-reveal]"));
    if (items.length && "IntersectionObserver" in window && !reduce) {
        document.documentElement.classList.add("js-reveal");
        var io = new IntersectionObserver(function (entries) {
            entries.forEach(function (e) {
                if (e.isIntersecting) { e.target.classList.add("is-in"); io.unobserve(e.target); }
            });
        }, { threshold: 0.08 });
        items.forEach(function (el, i) { el.style.setProperty("--d", Math.min(i, 5) * 70 + "ms"); io.observe(el); });
    }

    /* show / hide password */
    document.addEventListener("click", function (ev) {
        var btn = ev.target.closest && ev.target.closest("[data-toggle-password]");
        if (!btn) { return; }
        var input = btn.parentNode.querySelector("input");
        if (!input) { return; }
        var show = input.type === "password";
        input.type = show ? "text" : "password";
        var icon = btn.querySelector("i");
        if (icon) { icon.className = show ? "fa-regular fa-eye-slash" : "fa-regular fa-eye"; }
    });

    /* password strength (same rules the server enforces) */
    function score(v) {
        var n = 0;
        if (v.length >= 8) { n++; }
        if (/[a-z]/.test(v) && /[A-Z]/.test(v)) { n++; }
        if (/\d/.test(v)) { n++; }
        if (/[^A-Za-z0-9]/.test(v)) { n++; }
        return n;
    }
    var labels = ["Use 8+ characters, upper & lower case, a number and a symbol.", "Weak", "Fair", "Good", "Strong"];
    [].forEach.call(document.querySelectorAll("[data-strength-source]"), function (input) {
        var meter = input.closest(".account-field").querySelector("[data-strength]");
        if (!meter) { return; }
        var text = meter.querySelector("em");
        input.addEventListener("input", function () {
            var s = input.value ? score(input.value) : 0;
            meter.setAttribute("data-level", String(s));
            text.textContent = labels[s];
        });
    });

    /* resend countdown */
    var box = document.querySelector("[data-resend]");
    if (box) {
        var left = parseInt(box.getAttribute("data-wait"), 10) || 0;
        var btn = box.querySelector("[data-resend-btn]");
        var label = box.querySelector("[data-resend-left]");
        if (left > 0 && btn) {
            var t = setInterval(function () {
                left -= 1;
                if (left <= 0) { clearInterval(t); btn.disabled = false; label.textContent = ""; }
                else { label.textContent = " in " + left + "s"; }
            }, 1000);
        }
    }


    /* popups: moved to <body> so no parent stacking context can put the sidebar above them */
    [].forEach.call(document.querySelectorAll(".acc-modal"), function (m) { document.body.appendChild(m); });
    var lastFocus = null;
    function openModal(m) {
        if (!m) { return; }
        lastFocus = document.activeElement;
        m.classList.remove("is-closing");
        m.hidden = false;
        document.body.classList.add("acc-modal-open");
        var first = m.querySelector(".account-field input");
        if (first) { setTimeout(function () { first.focus(); }, 60); }
    }
    function closeModal(m) {
        if (!m || m.hidden) { return; }
        var done = function () {
            m.hidden = true; m.classList.remove("is-closing");
            document.body.classList.remove("acc-modal-open");
            if (lastFocus && lastFocus.focus) { lastFocus.focus(); }
        };
        if (reduce) { done(); return; }
        m.classList.add("is-closing");
        setTimeout(done, 190);
    }
    document.addEventListener("click", function (ev) {
        var opener = ev.target.closest && ev.target.closest("[data-open-modal]");
        if (opener) { openModal(document.getElementById(opener.getAttribute("data-open-modal"))); return; }
        var closer = ev.target.closest && ev.target.closest("[data-close-modal]");
        if (closer) { closeModal(closer.closest(".acc-modal")); }
    });
    document.addEventListener("keydown", function (ev) {
        if (ev.key === "Escape") {
            [].forEach.call(document.querySelectorAll(".acc-modal:not([hidden])"), closeModal);
        }
    });
    /* a form that came back with errors re-opens its popup */
    [].forEach.call(document.querySelectorAll(".acc-modal[data-auto-open]"), openModal);

    /* spinner on submit (only if the submit really goes ahead) */
    document.addEventListener("submit", function (ev) {
        var form = ev.target;
        setTimeout(function () {
            if (ev.defaultPrevented) { return; }
            var b = form.querySelector(".account-btn:not(.account-btn-secondary)");
            if (b) { b.classList.add("is-loading"); }
        }, 0);
    });
})();
