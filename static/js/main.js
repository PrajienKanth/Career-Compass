/*CAREER COMPASS - GLOBAL */

"use strict";


/*DOM READY */

document.addEventListener("DOMContentLoaded", () => {

    // The page loader is a self-contained IIFE below; there is no
    // initPageLoader() function (calling it threw a ReferenceError that
    // stopped every init after it).

    initSmoothScrolling();

    initScrollAnimations();


    initButtonRipples();

    initAnimatedCounters();

    initProgressBars();

    initKeyboardAccessibility();

    initActiveNavigation();

    initMobileMenuButton();

});


/*CAREER COMPASS — GLOBAL PAGE LOADER */

(function () {

    "use strict";


    const loader =
        document.getElementById("cc-page-loader");


    if (!loader) {
        return;
    }


    const progressBar =
        document.getElementById(
            "cc-loader-progress-bar"
        );


    const progressValue =
        document.getElementById(
            "cc-loader-progress-value"
        );


    const statusText =
        document.getElementById(
            "cc-loader-status-text"
        );


    const statusMessages = [

        {
            progress: 15,
            text: "INITIALIZING"
        },

        {
            progress: 35,
            text: "LOADING YOUR WORKSPACE"
        },

        {
            progress: 55,
            text: "PREPARING EXPERIENCE"
        },

        {
            progress: 75,
            text: "SYNCING CAREER TOOLS"
        },

        {
            progress: 90,
            text: "FINALIZING"
        },

        {
            progress: 100,
            text: "READY"
        }

    ];


    let currentProgress = 0;

    let targetProgress = 0;

    let progressAnimation = null;

    let loaderFinished = false;


    /* UPDATE PROGRESS */

    function updateProgress(value) {

        targetProgress =
            Math.min(
                100,
                Math.max(0, value)
            );


        if (progressAnimation) {

            cancelAnimationFrame(
                progressAnimation
            );

        }


        function animate() {

            const difference =
                targetProgress - currentProgress;


            if (Math.abs(difference) < 0.4) {

                currentProgress =
                    targetProgress;

            } else {

                currentProgress +=
                    difference * 0.08;

            }


            const rounded =
                Math.round(currentProgress);


            if (progressBar) {

                progressBar.style.width =
                    rounded + "%";

            }


            if (progressValue) {

                progressValue.textContent =
                    rounded + "%";

            }


            progressAnimation =
                requestAnimationFrame(
                    animate
                );


            if (
                rounded >= targetProgress &&
                currentProgress === targetProgress
            ) {

                cancelAnimationFrame(
                    progressAnimation
                );

            }

        }


        animate();

    }


    function updateStatus(progress) {

        let selected =
            statusMessages[0];


        statusMessages.forEach(
            function (item) {

                if (
                    progress >= item.progress
                ) {

                    selected = item;

                }

            }
        );


        if (statusText) {

            statusText.style.opacity = "0";


            window.setTimeout(
                function () {

                    statusText.textContent =
                        selected.text;

                    statusText.style.opacity =
                        "1";

                },
                120
            );

        }

    }


    /* POGRESS */

    updateProgress(8);

    updateStatus(8);


    /* QUENCE */

    const progressSequence = [

        {
            value: 18,
            delay: 180
        },

        {
            value: 35,
            delay: 420
        },

        {
            value: 55,
            delay: 700
        },

        {
            value: 72,
            delay: 950
        },

        {
            value: 88,
            delay: 1200
        }

    ];


    progressSequence.forEach(
        function (item) {

            window.setTimeout(
                function () {

                    updateProgress(
                        item.value
                    );

                    updateStatus(
                        item.value
                    );

                },
                item.delay
            );

        }
    );


    /* COMPLETE */

    function finishLoader() {

        if (loaderFinished) {
            return;
        }


        loaderFinished = true;


        updateProgress(100);

        updateStatus(100);


        window.setTimeout(
            function () {

                loader.classList.add(
                    "cc-loader-hidden"
                );


                document.body.classList.add(
                    "cc-page-ready"
                );


                window.setTimeout(
                    function () {

                        loader.remove();

                    },
                    800
                );

            },
            350
        );

    }


    /* W LOAD */

    if (
        document.readyState ===
        "complete"
    ) {

        window.setTimeout(
            finishLoader,
            350
        );

    } else {

        window.addEventListener(
            "load",
            function () {

                window.setTimeout(
                    finishLoader,
                    350
                );

            },
            {
                once: true
            }
        );

    }


    /* IMEOUT */

    window.setTimeout(
        function () {

            finishLoader();

        },
        5000
    );


    /* UPPORT */

    window.addEventListener(
        "pageshow",
        function (event) {

            if (event.persisted) {

                const existingLoader =
                    document.getElementById(
                        "cc-page-loader"
                    );


                if (existingLoader) {

                    existingLoader.classList.add(
                        "cc-loader-hidden"
                    );

                    window.setTimeout(
                        function () {

                            existingLoader.remove();

                        },
                        300
                    );

                }

            }

        }
    );


})();


/*SMOOTH SCROLLING */

function initSmoothScrolling() {

    const links =
        document.querySelectorAll('a[href^="#"]');

    if (!links.length) {
        return;
    }


    links.forEach(link => {

        link.addEventListener(
            "click",
            event => {

                const targetId =
                    link.getAttribute("href");


                if (
                    !targetId ||
                    targetId === "#"
                ) {
                    return;
                }


                let target;

                try {

                    target =
                        document.querySelector(
                            targetId
                        );

                } catch (error) {

                    return;

                }


                if (!target) {
                    return;
                }


                event.preventDefault();


                const mobileHeader =
                    document.querySelector(
                        ".mobile-topbar"
                    );


                const offset =
                    mobileHeader
                        ? mobileHeader.offsetHeight
                        : 20;


                const targetPosition =
                    target.getBoundingClientRect().top +
                    window.scrollY -
                    offset -
                    10;


                window.scrollTo({

                    top: Math.max(
                        targetPosition,
                        0
                    ),

                    behavior:
                        prefersReducedMotion()
                            ? "auto"
                            : "smooth"

                });

            }
        );

    });

}


/*SCROLL REVEAL ANIMATIONS */

function initScrollAnimations() {

    const elements =
        document.querySelectorAll(
            ".animate-on-scroll, .reveal"
        );


    if (!elements.length) {
        return;
    }


    /*
     * Reduced motion.
     */

    if (prefersReducedMotion()) {

        elements.forEach(element => {

            element.classList.add(
                "visible",
                "revealed",
                "active"
            );

        });

        return;
    }


    /*
     * Browser fallback.
     */

    if (
        !("IntersectionObserver" in window)
    ) {

        elements.forEach(element => {

            element.classList.add(
                "visible",
                "revealed",
                "active"
            );

        });

        return;
    }


    const observer =
        new IntersectionObserver(
            entries => {

                entries.forEach(entry => {

                    if (
                        entry.isIntersecting
                    ) {

                        entry.target.classList.add(
                            "visible",
                            "revealed",
                            "active"
                        );


                        observer.unobserve(
                            entry.target
                        );

                    }

                });

            },
            {
                threshold: 0.08,

                rootMargin:
                    "0px 0px -45px 0px"
            }
        );


    elements.forEach(element => {

        observer.observe(element);

    });

}


/*BUTTON RIPPLE EFFECT */

function initButtonRipples() {

    if (prefersReducedMotion()) {
        return;
    }


    const buttons =
        document.querySelectorAll(
            ".btn, .quick-action, .cc-editor-btn, .cc-problem-open"
        );


    buttons.forEach(button => {

        /*
         * Prevent duplicate initialization.
         */

        if (
            button.dataset.rippleInitialized === "true"
        ) {
            return;
        }


        button.dataset.rippleInitialized =
            "true";


        button.addEventListener(
            "click",
            event => {

                if (
                    button.disabled ||
                    button.getAttribute(
                        "aria-disabled"
                    ) === "true"
                ) {
                    return;
                }


                const rect =
                    button.getBoundingClientRect();


                const ripple =
                    document.createElement("span");


                ripple.className =
                    "cc-ripple";


                const size =
                    Math.max(
                        rect.width,
                        rect.height
                    );


                ripple.style.width =
                    `${size}px`;


                ripple.style.height =
                    `${size}px`;


                ripple.style.left =
                    `${event.clientX -
                    rect.left -
                    size / 2}px`;


                ripple.style.top =
                    `${event.clientY -
                    rect.top -
                    size / 2}px`;


                button.appendChild(ripple);


                window.setTimeout(
                    () => {

                        if (ripple.parentNode) {
                            ripple.remove();
                        }

                    },
                    650
                );

            }
        );

    });

}


/*ANIMATED COUNTERS */

function initAnimatedCounters() {

    const counters =
        document.querySelectorAll(
            "[data-count]"
        );


    if (!counters.length) {
        return;
    }


    if (prefersReducedMotion()) {

        counters.forEach(counter => {

            const value =
                parseFloat(
                    counter.dataset.count
                ) || 0;


            counter.textContent =
                formatCounterValue(
                    value,
                    counter
                );

        });

        return;
    }


    if (
        !("IntersectionObserver" in window)
    ) {

        counters.forEach(
            counter => {
                animateCounter(counter);
            }
        );

        return;
    }


    const observer =
        new IntersectionObserver(
            entries => {

                entries.forEach(entry => {

                    if (
                        entry.isIntersecting
                    ) {

                        animateCounter(
                            entry.target
                        );


                        observer.unobserve(
                            entry.target
                        );

                    }

                });

            },
            {
                threshold: 0.5
            }
        );


    counters.forEach(counter => {

        observer.observe(counter);

    });

}


/*COUNTER ANIMATION */

function animateCounter(element) {

    if (
        element.dataset.counterAnimated ===
        "true"
    ) {
        return;
    }


    element.dataset.counterAnimated =
        "true";


    const target =
        parseFloat(
            element.dataset.count
        ) || 0;


    const duration =
        parseInt(
            element.dataset.duration,
            10
        ) || 1000;


    const decimals =
        target % 1 !== 0
            ? 1
            : 0;


    const startTime =
        performance.now();


    const update = currentTime => {

        const elapsed =
            currentTime -
            startTime;


        const progress =
            Math.min(
                elapsed / duration,
                1
            );


        /*
         * Ease-out cubic.
         */

        const eased =
            1 -
            Math.pow(
                1 - progress,
                3
            );


        const current =
            target * eased;


        element.textContent =
            current.toFixed(
                decimals
            );


        if (progress < 1) {

            requestAnimationFrame(
                update
            );

        } else {

            element.textContent =
                formatCounterValue(
                    target,
                    element
                );

        }

    };


    requestAnimationFrame(
        update
    );

}


/*COUNTER FORMAT */

function formatCounterValue(
    value,
    element
) {

    const decimals =
        parseInt(
            element.dataset.decimals,
            10
        );


    if (!Number.isNaN(decimals)) {

        return value.toFixed(
            decimals
        );

    }


    if (
        Number.isInteger(value)
    ) {

        return value.toLocaleString();

    }


    return value.toFixed(1);

}


/*PROGRESS BARS */

function initProgressBars() {

    const bars =
        document.querySelectorAll(
            "[data-progress]"
        );


    if (!bars.length) {
        return;
    }


    bars.forEach(bar => {

        const value =
            Math.min(
                100,
                Math.max(
                    0,
                    parseFloat(
                        bar.dataset.progress
                    ) || 0
                )
            );


        if (
            !prefersReducedMotion()
        ) {

            bar.style.width =
                "0%";


            requestAnimationFrame(() => {

                window.setTimeout(() => {

                    bar.style.width =
                        `${value}%`;

                }, 100);

            });

        } else {

            bar.style.width =
                `${value}%`;

        }

    });

}


/*ACTIVE NAVIGATION */

function initActiveNavigation() {

    const links =
        document.querySelectorAll(
            ".app-sidebar a"
        );


    if (!links.length) {
        return;
    }


    const currentPath =
        window.location.pathname;


    links.forEach(link => {

        const href =
            link.getAttribute("href");


        if (
            !href ||
            href.startsWith("#") ||
            href.startsWith("javascript:")
        ) {
            return;
        }


        let linkPath;


        try {

            linkPath =
                new URL(
                    href,
                    window.location.origin
                ).pathname;

        } catch (error) {

            return;

        }


        /*
         * Do not override server-side
         * active navigation.
         */

        if (
            link.classList.contains("active")
        ) {
            return;
        }


        if (
            linkPath === currentPath
        ) {

            link.classList.add(
                "active"
            );

        }

    });

}


/*KEYBOARD ACCESSIBILITY */

function initKeyboardAccessibility() {

    document.addEventListener(
        "keydown",
        event => {

            /*
             * Escape closes custom modals.
             */

            if (
                event.key === "Escape"
            ) {


            }


            /*
             * Enter / Space activates
             * custom role buttons.
             */

            if (
                event.key !== "Enter" &&
                event.key !== " "
            ) {
                return;
            }


            const element =
                event.target;


            if (
                element &&
                element.matches(
                    '[role="button"]'
                )
            ) {

                event.preventDefault();

                element.click();

            }

        }
    );

}


/*REDUCED MOTION */

function prefersReducedMotion() {

    return (
        window.matchMedia &&
        window.matchMedia(
            "(prefers-reduced-motion: reduce)"
        ).matches
    );

}


/* MOBILE MENU BUTTON */

function initMobileMenuButton() {

    const menuButton =
        document.getElementById("mobile-menu-toggle");

    if (!menuButton) {
        return;
    }

    if (
        menuButton.dataset.menuInitialized === "true"
    ) {
        return;
    }

    menuButton.dataset.menuInitialized = "true";


    /* Keep accessible label in sync */

    const updateMenuState = () => {

        const isOpen =
            menuButton.getAttribute("aria-expanded") === "true";


        menuButton.setAttribute(
            "aria-label",
            isOpen
                ? "Close navigation menu"
                : "Open navigation menu"
        );

    };


    /* Watch aria-expanded changes */

    const observer =
        new MutationObserver(() => {

            updateMenuState();

        });


    observer.observe(
        menuButton,
        {
            attributes: true,
            attributeFilter: ["aria-expanded"]
        }
    );


    /* Touch feedback */

    menuButton.addEventListener(
        "pointerdown",
        () => {

            if (prefersReducedMotion()) {
                return;
            }

            menuButton.classList.add(
                "menu-press"
            );

        }
    );


    menuButton.addEventListener(
        "pointerup",
        () => {

            menuButton.classList.remove(
                "menu-press"
            );

        }
    );


    menuButton.addEventListener(
        "pointercancel",
        () => {

            menuButton.classList.remove(
                "menu-press"
            );

        }
    );


    menuButton.addEventListener(
        "pointerleave",
        () => {

            menuButton.classList.remove(
                "menu-press"
            );

        }
    );


    /* Initial state */

    updateMenuState();

}
