/* Replacements for the inline onclick/onerror/onsubmit attributes that a
   strict Content-Security-Policy forbids.

   data-confirm="Text"                 on a <form>: ask before submitting
   data-img-fallback="hide"            on an <img>: hide it if it fails to load
   data-img-fallback="next:grid|flex"  hide it and show the next sibling
   data-img-fallback="parent-class:X"  hide it and add class X to the parent */
(function () {
    "use strict";

    document.addEventListener("submit", function (e) {
        var msg = e.target && e.target.getAttribute && e.target.getAttribute("data-confirm");
        if (msg && !window.confirm(msg)) { e.preventDefault(); }
    }, true);

    function fallback(img) {
        var mode = img.getAttribute("data-img-fallback");
        if (!mode || img.dataset.fallbackDone) { return; }
        img.dataset.fallbackDone = "1";
        img.style.display = "none";
        if (mode.indexOf("next:") === 0 && img.nextElementSibling) {
            img.nextElementSibling.style.display = mode.slice(5);
        } else if (mode.indexOf("parent-class:") === 0 && img.parentElement) {
            img.parentElement.classList.add(mode.slice(13));
        }
    }

    // error events do not bubble, so listen in the capture phase
    document.addEventListener("error", function (e) {
        if (e.target && e.target.tagName === "IMG") { fallback(e.target); }
    }, true);

    // images that already failed before this script ran
    function sweep() {
        document.querySelectorAll("img[data-img-fallback]").forEach(function (img) {
            if (img.complete && img.naturalWidth === 0) { fallback(img); }
        });
    }
    if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", sweep); }
    else { sweep(); }
    window.addEventListener("load", sweep);
})();
