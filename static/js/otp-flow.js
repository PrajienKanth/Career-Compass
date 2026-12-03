/* Password recovery UI: OTP boxes, countdown, resend timer,
   password strength meter and loading state.
   Everything is progressive enhancement: the plain form fields work
   without this script. */
(function () {
    "use strict";

    var LEN = 6;

    function pad(n) { return n < 10 ? "0" + n : "" + n; }
    function fmt(sec) { return Math.floor(sec / 60) + ":" + pad(sec % 60); }

    /* ---------- loading state on submit ---------- */
    document.querySelectorAll("[data-flow-form]").forEach(function (form) {
        form.addEventListener("submit", function (e) {
            var btn = form.querySelector(".flow-submit");
            // Later handlers may cancel the submit (e.g. incomplete code).
            if (btn) { setTimeout(function () { if (!e.defaultPrevented) { btn.classList.add("is-loading"); } }, 0); }
        });
    });

    /* ---------- OTP boxes ---------- */
    var otpForm = document.querySelector("[data-otp-form]");
    if (otpForm && otpForm.querySelector(".otp-real-input") && document.getElementById("otpBoxes")) {
        var real = otpForm.querySelector(".otp-real-input");
        var wrap = document.getElementById("otpBoxes");
        var field = otpForm.querySelector(".otp-field");
        var boxes = [];

        wrap.hidden = false;
        field.classList.add("js-ready");
        real.setAttribute("tabindex", "-1");

        for (var i = 0; i < LEN; i++) {
            var b = document.createElement("input");
            b.type = "text";
            b.inputMode = "numeric";
            b.maxLength = 1;
            b.className = "otp-box";
            b.autocomplete = i === 0 ? "one-time-code" : "off";
            b.setAttribute("aria-label", "Digit " + (i + 1) + " of " + LEN);
            wrap.appendChild(b);
            boxes.push(b);
        }

        var submitted = false;

        function sync() {
            var v = boxes.map(function (x) { return x.value; }).join("");
            real.value = v;
            boxes.forEach(function (x) { x.classList.toggle("is-filled", !!x.value); });
            return v;
        }

        function maybeSubmit() {
            if (sync().length === LEN && !submitted) {
                submitted = true;
                wrap.classList.add("is-success");
                setTimeout(function () {
                    if (otpForm.requestSubmit) { otpForm.requestSubmit(); } else { otpForm.submit(); }
                }, 350);
            }
        }

        function fill(text, start) {
            var digits = (text || "").replace(/\D/g, "").slice(0, LEN - start);
            for (var k = 0; k < digits.length; k++) { boxes[start + k].value = digits[k]; }
            var next = Math.min(start + digits.length, LEN - 1);
            boxes[next].focus();
            maybeSubmit();
        }

        boxes.forEach(function (box, idx) {
            box.addEventListener("input", function () {
                wrap.classList.remove("is-error");
                var d = box.value.replace(/\D/g, "");
                if (d.length > 1) { box.value = ""; fill(d, idx); return; }
                box.value = d;
                if (d && idx < LEN - 1) { boxes[idx + 1].focus(); }
                maybeSubmit();
            });
            box.addEventListener("keydown", function (e) {
                if (e.key === "Backspace" && !box.value && idx > 0) {
                    boxes[idx - 1].value = ""; boxes[idx - 1].focus(); sync(); e.preventDefault();
                } else if (e.key === "ArrowLeft" && idx > 0) { boxes[idx - 1].focus(); }
                else if (e.key === "ArrowRight" && idx < LEN - 1) { boxes[idx + 1].focus(); }
            });
            box.addEventListener("paste", function (e) {
                e.preventDefault();
                var t = (e.clipboardData || window.clipboardData).getData("text");
                fill(t, 0);
            });
            box.addEventListener("focus", function () { box.select(); });
        });

        otpForm.addEventListener("submit", function (e) {
            if (sync().length !== LEN) {
                e.preventDefault();
                wrap.classList.remove("is-error");
                void wrap.offsetWidth;
                wrap.classList.add("is-error");
                var firstEmpty = boxes.filter(function (x) { return !x.value; })[0];
                if (firstEmpty) { firstEmpty.focus(); }
            }
        });

        // Server rejected the code: shake and reset.
        if (otpForm.querySelector(".otp-error")) {
            wrap.classList.add("is-error");
            setTimeout(function () { wrap.classList.remove("is-error"); }, 600);
        }
        boxes[0].focus();

        /* ---------- expiry countdown ---------- */
        var ttl = parseInt(otpForm.getAttribute("data-ttl"), 10) || 600;
        var left = ttl;
        var cd = document.getElementById("otpCountdown");
        var bar = document.getElementById("otpBar");
        var timerBox = cd.closest(".otp-timer");

        var tick = setInterval(function () {
            left -= 1;
            if (left <= 0) {
                left = 0; clearInterval(tick);
                timerBox.classList.add("is-expired");
                cd.textContent = "expired";
            } else {
                cd.textContent = fmt(left);
                if (left <= 60) { timerBox.classList.add("is-low"); }
            }
            bar.style.transform = "scaleX(" + (left / ttl) + ")";
        }, 1000);
    }

    /* ---------- resend cooldown ---------- */
    var resend = document.getElementById("resendForm");
    if (resend) {
        var wait = parseInt(resend.getAttribute("data-wait"), 10) || 0;
        var btn = document.getElementById("resendBtn");
        var label = document.getElementById("resendWait");
        if (wait > 0) {
            var t = setInterval(function () {
                wait -= 1;
                if (wait <= 0) { clearInterval(t); btn.disabled = false; label.textContent = ""; }
                else { label.textContent = " in " + wait + "s"; }
            }, 1000);
        }
    }

    /* ---------- password: toggle + strength ---------- */
    document.querySelectorAll(".cc-auth-input-wrap").forEach(function (w) {
        var input = w.querySelector('input[type="password"]');
        if (!input || !w.closest("[data-strength-form]")) { return; }
        w.classList.add("has-toggle");
        var t = document.createElement("button");
        t.type = "button";
        t.className = "pw-toggle";
        t.setAttribute("aria-label", "Show password");
        t.innerHTML = '<i class="fa-regular fa-eye"></i>';
        t.addEventListener("click", function () {
            var show = input.type === "password";
            input.type = show ? "text" : "password";
            t.setAttribute("aria-label", show ? "Hide password" : "Show password");
            t.firstChild.className = show ? "fa-regular fa-eye-slash" : "fa-regular fa-eye";
        });
        w.appendChild(t);
    });

    var sform = document.querySelector("[data-strength-form]");
    if (sform && sform.querySelector('input[name="new_password"]')) {
        var pw = sform.querySelector('input[name="new_password"]');
        var meter = document.getElementById("pwMeter");
        var fill = document.getElementById("pwMeterFill");
        var lbl = document.getElementById("pwMeterLabel");
        var rules = document.getElementById("pwRules");
        meter.hidden = false; rules.hidden = false;

        var tests = {
            len: function (v) { return v.length >= 8; },
            lower: function (v) { return /[a-z]/.test(v); },
            upper: function (v) { return /[A-Z]/.test(v); },
            digit: function (v) { return /\d/.test(v); },
            special: function (v) { return /[^A-Za-z0-9]/.test(v); }
        };
        var names = ["Too weak", "Weak", "Fair", "Good", "Strong", "Excellent"];
        var colors = ["#ef4444", "#ef4444", "#f59e0b", "#eab308", "#22c55e", "#10b981"];

        pw.addEventListener("input", function () {
            var v = pw.value, score = 0;
            Object.keys(tests).forEach(function (k) {
                var ok = tests[k](v);
                if (ok) { score++; }
                rules.querySelector('[data-rule="' + k + '"]').classList.toggle("ok", ok);
            });
            if (!v) { score = 0; }
            fill.style.width = (score / 5 * 100) + "%";
            fill.style.background = colors[score];
            lbl.textContent = v ? names[score] : names[0];
        });
    }
})();
