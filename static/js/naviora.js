/**
 * Naviora Travel — core UI interactions (mobile menu & scroll header).
 */
document.addEventListener("DOMContentLoaded", () => {
    const html = document.documentElement;
    const menuToggle = document.querySelector("[data-naviora-menu-toggle]");
    const header = document.querySelector("[data-naviora-header]");

    if (menuToggle) {
        menuToggle.addEventListener("click", () => {
            const isOpen = html.classList.toggle("menu-open");
            menuToggle.setAttribute("aria-expanded", String(isOpen));
        });
    }

    if (header) {
        const onScroll = () => {
            header.classList.toggle("--header-scroll", window.scrollY > 20);
        };
        window.addEventListener("scroll", onScroll, { passive: true });
        onScroll();
    }
});
