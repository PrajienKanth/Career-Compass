/* Drop-down skill picker; chosen skills show as removable tags. */
(function () {
    "use strict";
    var picker = document.getElementById("skillPicker");
    if (!picker) { return; }
    var options = JSON.parse(picker.dataset.options), MAX = 30;
    var input = document.getElementById("skillSearch"), list = document.getElementById("skillList");
    var tags = document.getElementById("skillTags"), value = document.getElementById("skillValue");
    var chosen = Array.prototype.map.call(tags.children, function (t) { return t.dataset.skill; });
    var items = [], active = -1;

    function has(name) { return chosen.some(function (c) { return c.toLowerCase() === name.toLowerCase(); }); }

    function save() {
        value.value = chosen.join(", ");
        value.dispatchEvent(new Event("change", { bubbles: true }));
    }

    function drawTags() {
        tags.replaceChildren.apply(tags, chosen.map(function (name) {
            var tag = document.createElement("span"), x = document.createElement("button");
            tag.className = "cc-tag"; tag.textContent = name;
            x.type = "button"; x.innerHTML = "&times;"; x.setAttribute("aria-label", "Remove " + name);
            x.addEventListener("click", function () {
                chosen = chosen.filter(function (c) { return c !== name; });
                drawTags(); save(); input.focus(); close();
            });
            tag.appendChild(x);
            return tag;
        }));
    }

    function close() { list.hidden = true; active = -1; input.setAttribute("aria-expanded", "false"); input.removeAttribute("aria-activedescendant"); }

    function show() {
        var q = input.value.trim().replace(/,/g, "");
        items = options.filter(function (o) { return !has(o) && o.toLowerCase().indexOf(q.toLowerCase()) !== -1; })
            .sort(function (a, b) { return a.toLowerCase().indexOf(q.toLowerCase()) - b.toLowerCase().indexOf(q.toLowerCase()); })
            .map(function (o) { return { name: o, text: o }; });
        var exact = options.some(function (o) { return o.toLowerCase() === q.toLowerCase(); });
        if (q && !exact && !has(q)) { items.push({ name: q, text: 'Add "' + q + '"' }); }
        if (chosen.length >= MAX) { items = [{ name: "", text: "Limit of " + MAX + " skills reached" }]; }
        list.replaceChildren.apply(list, items.map(function (item, i) {
            var li = document.createElement("li");
            li.id = "skill-option-" + i; li.role = "option"; li.textContent = item.text;
            li.addEventListener("pointerdown", function (e) { e.preventDefault(); });
            li.addEventListener("click", function () { add(item.name); });
            return li;
        }));
        list.hidden = !items.length;
        input.setAttribute("aria-expanded", String(Boolean(items.length)));
        highlight(q && items.length ? 0 : -1);
    }

    function highlight(index) {
        active = index;
        Array.prototype.forEach.call(list.children, function (li, i) { li.setAttribute("aria-selected", String(i === active)); });
        if (active < 0) { input.removeAttribute("aria-activedescendant"); return; }
        input.setAttribute("aria-activedescendant", list.children[active].id);
        list.children[active].scrollIntoView({ block: "nearest" });
    }

    function add(name) {
        if (!name || has(name) || chosen.length >= MAX) { return; }
        chosen.push(name);
        input.value = "";
        drawTags(); save(); show();
    }

    input.addEventListener("focus", show);
    input.addEventListener("click", show);
    input.addEventListener("input", function (e) { e.stopPropagation(); show(); });
    input.addEventListener("blur", close);
    input.addEventListener("keydown", function (e) {
        if (e.key === "ArrowDown" || e.key === "ArrowUp") {
            e.preventDefault();
            if (list.hidden) { show(); return; }
            highlight((active + (e.key === "ArrowDown" ? 1 : items.length - 1) + items.length) % items.length);
        } else if (e.key === "Enter" || e.key === ",") {
            e.preventDefault();
            if (!list.hidden && active >= 0) { add(items[active].name); }
        } else if (e.key === "Escape") {
            close();
        }
    });

    drawTags();

    /* warn before leaving with unsaved changes */
    var form = document.getElementById("editProfileForm"), dirty = false;
    form.addEventListener("input", function () { dirty = true; });
    form.addEventListener("change", function () { dirty = true; });
    form.addEventListener("submit", function () { dirty = false; });
    window.addEventListener("beforeunload", function (e) { if (dirty) { e.preventDefault(); e.returnValue = ""; } });
})();
