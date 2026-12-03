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

document.addEventListener("click", (event) => {
    const toggleBtn = event.target.closest("[data-toggle-password]");
    if (!toggleBtn) return;
    const inputId = toggleBtn.getAttribute("data-toggle-password");
    const input = document.getElementById(inputId);
    if (!input) return;
    input.type = input.type === "password" ? "text" : "password";
});
