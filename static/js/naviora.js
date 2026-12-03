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

// Custom brand-colored dropdowns (.nv-select)
document.addEventListener("click", (event) => {
    const selectBox = event.target.closest("[data-nv-select]");
    document.querySelectorAll("[data-nv-select].nv-select--open").forEach((el) => {
        if (el !== selectBox) {
            el.classList.remove("nv-select--open");
            el.querySelector(".nv-select__trigger")?.setAttribute("aria-expanded", "false");
        }
    });

    if (!selectBox) return;

    const trigger = event.target.closest(".nv-select__trigger");
    if (trigger) {
        const isOpen = selectBox.classList.toggle("nv-select--open");
        trigger.setAttribute("aria-expanded", String(isOpen));
        return;
    }

    const option = event.target.closest(".nv-select__option");
    if (option) {
        const input = selectBox.querySelector('input[type="hidden"]');
        const label = selectBox.querySelector("[data-nv-select-label]");
        if (input) input.value = option.dataset.value ?? "";
        if (label) label.textContent = option.textContent.trim();
        selectBox.querySelectorAll(".nv-select__option--selected").forEach((o) =>
            o.classList.remove("nv-select__option--selected")
        );
        option.classList.add("nv-select__option--selected");
        selectBox.classList.remove("nv-select--open");
        selectBox.querySelector(".nv-select__trigger")?.setAttribute("aria-expanded", "false");
    }
});
