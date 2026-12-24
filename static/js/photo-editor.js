/* Choose, crop and rotate a profile photo. The result (512x512 JPEG) is put in the
   form's file input and uploaded when the profile is saved. */
(function () {
    "use strict";
    var $ = function (id) { return document.getElementById(id); };
    var modal = $("photoModal");
    if (!modal) { return; }

    var form = $("editProfileForm"), source = $("photoSource"), output = $("photoOutput"), preview = $("photoPreview");
    var canvas = $("photoCanvas"), zoom = $("photoZoom"), tilt = $("photoTilt"), errorBox = $("photoError");
    var SIZE = canvas.width, image = null, turns = 0, cx = 0, cy = 0, drag = null, edited = null;

    function fail(text) { errorBox.textContent = text; errorBox.hidden = !text; }
    function angle() { return (turns * 90 + Number(tilt.value)) * Math.PI / 180; }

    /* Pixels per image pixel, and how far the crop centre must stay from the edges
       so the square never shows empty corners, whatever the rotation. */
    function geometry() {
        var a = angle(), k = Math.abs(Math.cos(a)) + Math.abs(Math.sin(a));
        var scale = SIZE * k / Math.min(image.naturalWidth, image.naturalHeight) * Number(zoom.value);
        return { a: a, scale: scale, half: SIZE * k / (2 * scale) };
    }

    function clamp(value, half, length) { return Math.min(Math.max(value, half), length - half); }

    function draw(target, size) {
        var g = geometry(), ctx = target.getContext("2d");
        cx = clamp(cx, g.half, image.naturalWidth);
        cy = clamp(cy, g.half, image.naturalHeight);
        ctx.setTransform(1, 0, 0, 1, 0, 0);
        ctx.fillStyle = "#0f1424";
        ctx.fillRect(0, 0, size, size);
        ctx.translate(size / 2, size / 2);
        ctx.scale(size / SIZE, size / SIZE);
        ctx.rotate(g.a);
        ctx.scale(g.scale, g.scale);
        ctx.drawImage(image, -cx, -cy);
    }

    function render() { if (image) { draw(canvas, SIZE); } }

    function reset() {
        turns = 0; zoom.value = 1; tilt.value = 0;
        if (image) { cx = image.naturalWidth / 2; cy = image.naturalHeight / 2; render(); }
    }

    function showStep(cropping) {
        $("photoDrop").hidden = cropping;
        $("photoCrop").hidden = !cropping;
    }

    function load(url) {
        var next = new Image();
        next.onload = function () { image = next; showStep(true); reset(); fail(""); };
        next.onerror = function () { showStep(false); fail("That file could not be opened as an image."); };
        next.src = url;
    }

    function take(file) {
        if (!file) { return; }
        if (!/^image\/(jpeg|png|gif|webp)$/.test(file.type)) { fail("Choose a JPG, PNG, GIF or WEBP image."); return; }
        if (file.size > 15 * 1024 * 1024) { fail("That image is over 15 MB. Choose a smaller one."); return; }
        var reader = new FileReader();
        reader.onload = function () { load(reader.result); };
        reader.readAsDataURL(file);
    }

    function open() {
        fail("");
        if (!modal.open) { modal.showModal(); }
    }

    function markDirty() { form.dispatchEvent(new Event("change", { bubbles: true })); }

    /* "Choose or upload": straight to the file window, then crop. */
    $("photoChoose").addEventListener("click", function () { open(); showStep(Boolean(image)); source.click(); });

    /* Pencil on the photo: adjust the current picture, or pick one if there is none. */
    $("photoEdit").addEventListener("click", function () {
        open();
        var current = preview.querySelector("img");
        if (edited) { load(edited); } else if (current) { load(current.src); } else { image = null; showStep(false); }
    });

    modal.querySelectorAll("[data-pick]").forEach(function (b) { b.addEventListener("click", function () { source.click(); }); });
    modal.querySelectorAll("[data-close]").forEach(function (b) { b.addEventListener("click", function () { modal.close(); }); });
    source.addEventListener("change", function () { take(source.files[0]); source.value = ""; });

    var drop = $("photoDrop");
    ["dragover", "dragleave", "drop"].forEach(function (name) {
        drop.addEventListener(name, function (e) {
            e.preventDefault();
            drop.classList.toggle("over", name === "dragover");
            if (name === "drop") { take(e.dataTransfer.files[0]); }
        });
    });

    modal.querySelectorAll("[data-turn]").forEach(function (b) {
        b.addEventListener("click", function () { turns = (turns + Number(b.dataset.turn) + 4) % 4; render(); });
    });
    zoom.addEventListener("input", render);
    tilt.addEventListener("input", render);
    $("photoReset").addEventListener("click", reset);

    /* Move by screen pixels: undo the rotation to get image pixels. */
    function move(dx, dy) {
        var g = geometry(), k = SIZE / canvas.getBoundingClientRect().width;
        cx -= (dx * Math.cos(g.a) + dy * Math.sin(g.a)) * k / g.scale;
        cy -= (-dx * Math.sin(g.a) + dy * Math.cos(g.a)) * k / g.scale;
        render();
    }

    canvas.addEventListener("pointerdown", function (e) { drag = [e.clientX, e.clientY]; canvas.setPointerCapture(e.pointerId); });
    canvas.addEventListener("pointermove", function (e) {
        if (!drag || !image) { return; }
        move(e.clientX - drag[0], e.clientY - drag[1]);
        drag = [e.clientX, e.clientY];
    });
    ["pointerup", "pointercancel"].forEach(function (n) { canvas.addEventListener(n, function () { drag = null; }); });
    canvas.addEventListener("keydown", function (e) {
        var step = { ArrowLeft: [-10, 0], ArrowRight: [10, 0], ArrowUp: [0, -10], ArrowDown: [0, 10] }[e.key];
        if (step && image) { e.preventDefault(); move(step[0], step[1]); }
    });

    $("photoSet").addEventListener("click", function () {
        var out = document.createElement("canvas");
        out.width = out.height = 512;
        draw(out, 512);
        out.toBlob(function (blob) {
            if (!blob) { fail("Could not process that image."); return; }
            var files = new DataTransfer();
            files.items.add(new File([blob], "profile.jpg", { type: "image/jpeg" }));
            output.files = files.files;
            edited = out.toDataURL("image/jpeg", 0.92);
            var img = new Image();
            img.src = edited; img.alt = "Your new profile photo";
            preview.replaceChildren(img);
            $("photoRemoveFlag").value = "";
            $("photoRemove").hidden = false;
            $("photoNote").textContent = "Photo ready. Press Save changes to keep it.";
            markDirty();
            modal.close();
        }, "image/jpeg", 0.9);
    });

    $("photoRemove").addEventListener("click", function () {
        var letter = document.createElement("span");
        letter.textContent = preview.dataset.initial;
        preview.replaceChildren(letter);
        output.value = ""; image = null; edited = null;
        $("photoRemoveFlag").value = "1";
        this.hidden = true;
        $("photoNote").textContent = "Photo will be removed when you press Save changes.";
        markDirty();
        modal.close();
    });

    if (location.hash === "#photo") { $("photoEdit").click(); }
})();
