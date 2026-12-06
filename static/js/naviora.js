/**
 * Naviora Travel — core UI interactions:
 * mobile menu, scroll header, password toggle, custom selects,
 * heart favorite toggle, and Figma live tour search bar.
 */
document.addEventListener("DOMContentLoaded", () => {
    const html = document.documentElement;
    const menuToggle = document.querySelector("[data-naviora-menu-toggle]");
    const header = document.querySelector("[data-naviora-header]");

    if (menuToggle) {
        menuToggle.addEventListener("click", () => {
            const isOpen = html.classList.toggle("menu-open");
            html.toggleAttribute("data-fls-menu-open", isOpen);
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

    // Figma Live Tour Search Bar
    const searchForm = document.querySelector("[data-nv-search-form]");
    const resultsGrid = document.querySelector("[data-nv-results-grid]");
    const statusEl = document.querySelector("[data-nv-search-status]");
    const headingEl = document.querySelector("[data-nv-results-heading]");
    const resetBtn = document.querySelector("[data-nv-search-reset]");

    if (searchForm && resultsGrid) {
        const initialCardsHTML = resultsGrid.innerHTML;
        const citiesNode = document.getElementById("naviora-cities-data");
        const allCities = citiesNode ? JSON.parse(citiesNode.textContent || "[]") : [];

        const cityInput = searchForm.querySelector("[data-fs-city-input]");
        const cityDropdown = searchForm.querySelector("[data-fs-city-dropdown]");
        const transportInput = searchForm.querySelector("[data-fs-transport-input]");
        const transportTrigger = searchForm.querySelector("[data-fs-transport-trigger]");
        const transportDropdown = searchForm.querySelector("[data-fs-transport-dropdown]");
        const guestsInput = searchForm.querySelector("[data-fs-guests-input]");
        const guestsTrigger = searchForm.querySelector("[data-fs-guests-trigger]");
        const guestsDropdown = searchForm.querySelector("[data-fs-guests-dropdown]");
        const advancedToggle = searchForm.querySelector("[data-fs-advanced-toggle]");
        const advancedPanel = searchForm.querySelector("[data-fs-advanced]");
        const priceRange = searchForm.querySelector("[data-fs-price-range]");
        const priceBadge = searchForm.querySelector("[data-fs-price-badge]");
        const ratingChecks = Array.from(searchForm.querySelectorAll("[data-fs-rating-check]"));

        const dateInput = searchForm.querySelector("#fs-date");
        if (dateInput) {
            dateInput.min = new Date().toISOString().split("T")[0];
        }

        const guestCounts = { adults: 1, children: 0 };

        const closeAllDropdowns = (except = null) => {
            [cityDropdown, transportDropdown, guestsDropdown].forEach((dd) => {
                if (dd && dd !== except) dd.classList.remove("figma-search__dropdown--open");
            });
        };

        const renderCityOptions = () => {
            if (!cityInput || !cityDropdown) return;
            const query = cityInput.value.trim().toLowerCase();
            const selectedTransport = (transportInput?.value || "").toLowerCase();

            const filtered = allCities.filter((c) => {
                const matchesText =
                    !query || c.name.toLowerCase().startsWith(query);
                const matchesTransport =
                    !selectedTransport ||
                    !c.transport.length ||
                    c.transport.includes(selectedTransport);
                return matchesText && matchesTransport;
            });

            cityDropdown.replaceChildren();
            if (!filtered.length) {
                const empty = document.createElement("div");
                empty.className = "figma-search__option";
                empty.textContent = "No matching cities";
                cityDropdown.append(empty);
                return;
            }

            filtered.forEach((c) => {
                const btn = document.createElement("button");
                btn.type = "button";
                btn.className = "figma-search__option";
                btn.textContent = `${c.name}, ${c.country}`;
                btn.addEventListener("click", () => {
                    cityInput.value = c.name;
                    cityDropdown.classList.remove("figma-search__dropdown--open");
                });
                cityDropdown.append(btn);
            });
        };

        if (cityInput && cityDropdown) {
            cityInput.addEventListener("focus", () => {
                renderCityOptions();
                closeAllDropdowns(cityDropdown);
                cityDropdown.classList.add("figma-search__dropdown--open");
            });
            cityInput.addEventListener("input", () => {
                renderCityOptions();
                cityDropdown.classList.add("figma-search__dropdown--open");
            });
        }

        if (transportTrigger && transportDropdown && transportInput) {
            transportTrigger.addEventListener("click", (e) => {
                e.stopPropagation();
                const willOpen = !transportDropdown.classList.contains("figma-search__dropdown--open");
                closeAllDropdowns();
                transportDropdown.classList.toggle("figma-search__dropdown--open", willOpen);
            });

            transportDropdown.addEventListener("click", (e) => {
                const opt = e.target.closest(".figma-search__option");
                if (!opt) return;
                transportInput.value = opt.dataset.value ?? "";
                transportTrigger.textContent = opt.dataset.value ? opt.textContent.trim() : "Add Activity";
                transportDropdown.querySelectorAll(".figma-search__option--active").forEach((el) =>
                    el.classList.remove("figma-search__option--active")
                );
                opt.classList.add("figma-search__option--active");
                transportDropdown.classList.remove("figma-search__dropdown--open");
                renderCityOptions();
            });
        }

        const syncGuestsUI = () => {
            const total = guestCounts.adults + guestCounts.children;
            if (guestsInput) guestsInput.value = total > 0 ? String(total) : "";
            if (guestsTrigger) {
                guestsTrigger.textContent = total > 0 ? `${total} guest${total > 1 ? "s" : ""}` : "Add guests";
            }
            Object.entries(guestCounts).forEach(([k, v]) => {
                const el = searchForm.querySelector(`[data-guest-val="${k}"]`);
                if (el) el.textContent = String(v);
            });
        };

        if (guestsTrigger && guestsDropdown) {
            guestsTrigger.addEventListener("click", (e) => {
                e.stopPropagation();
                const willOpen = !guestsDropdown.classList.contains("figma-search__dropdown--open");
                closeAllDropdowns();
                guestsDropdown.classList.toggle("figma-search__dropdown--open", willOpen);
            });

            guestsDropdown.addEventListener("click", (e) => {
                const inc = e.target.closest("[data-guest-inc]");
                const dec = e.target.closest("[data-guest-dec]");
                if (inc) {
                    const key = inc.getAttribute("data-guest-inc");
                    guestCounts[key] = Math.min(20, guestCounts[key] + 1);
                    syncGuestsUI();
                } else if (dec) {
                    const key = dec.getAttribute("data-guest-dec");
                    const minVal = key === "adults" ? 1 : 0;
                    guestCounts[key] = Math.max(minVal, guestCounts[key] - 1);
                    syncGuestsUI();
                }
            });
        }

        document.addEventListener("click", (e) => {
            if (!e.target.closest(".figma-search__field")) {
                closeAllDropdowns();
            }
        });

        if (advancedToggle && advancedPanel) {
            advancedToggle.addEventListener("click", () => {
                const isHidden = advancedPanel.hidden;
                advancedPanel.hidden = !isHidden;
                advancedToggle.setAttribute("aria-expanded", String(isHidden));
                advancedToggle.classList.toggle("figma-search__filter-toggle--active", isHidden);
            });
        }

        const syncPriceBadge = () => {
            if (!priceRange || !priceBadge) return;
            const val = Number(priceRange.value);
            const min = Number(priceRange.min);
            const max = Number(priceRange.max);
            const pct = ((val - min) / (max - min)) * 100;
            priceBadge.textContent = `$${val}`;
            priceBadge.style.left = `${pct}%`;
            priceBadge.style.transform = `translateX(-${pct}%)`;
        };

        if (priceRange) {
            priceRange.addEventListener("input", syncPriceBadge);
            syncPriceBadge();
        }

        const buildTourCard = (tour) => {
            const card = document.createElement("article");
            card.className = "nv-tour-card";

            const media = document.createElement("div");
            media.className = "nv-tour-card__media";

            const mediaLink = document.createElement("a");
            mediaLink.className = "nv-tour-card__media-link";
            mediaLink.href = tour.url;

            const img = document.createElement("img");
            img.className = "nv-tour-card__img";
            img.src = tour.image_url;
            img.alt = tour.title;
            img.loading = "lazy";
            mediaLink.append(img);

            const badge = document.createElement("span");
            badge.className = "nv-tour-card__badge";
            badge.textContent = tour.tour_type_display;

            const favBtn = document.createElement("button");
            favBtn.type = "button";
            favBtn.className = "nv-tour-card__favorite";
            favBtn.setAttribute("aria-label", "Add to favorites");
            favBtn.setAttribute("aria-pressed", "false");
            favBtn.setAttribute("data-nv-favorite", "");
            favBtn.innerHTML =
                '<svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5C2 5.42 4.42 3 7.5 3C9.24 3 10.91 3.81 12 5.09C13.09 3.81 14.76 3 16.5 3C19.58 3 22 5.42 22 8.5C22 12.28 18.6 15.36 13.45 20.04L12 21.35Z"/></svg>';

            media.append(mediaLink, badge, favBtn);

            const body = document.createElement("div");
            body.className = "nv-tour-card__body";

            const meta = document.createElement("div");
            meta.className = "nv-tour-card__meta";
            const countrySpan = document.createElement("span");
            countrySpan.textContent = tour.country;
            const ratingSpan = document.createElement("span");
            ratingSpan.className = "nv-tour-card__rating";
            ratingSpan.textContent = `★ ${tour.rating}`;
            meta.append(countrySpan, ratingSpan);

            const title = document.createElement("h3");
            title.className = "nv-tour-card__title";
            const titleLink = document.createElement("a");
            titleLink.href = tour.url;
            titleLink.textContent = tour.title;
            title.append(titleLink);

            const footer = document.createElement("div");
            footer.className = "nv-tour-card__footer";
            const price = document.createElement("span");
            price.className = "nv-tour-card__price";
            price.textContent = `$${tour.price}`;
            const duration = document.createElement("span");
            duration.className = "nv-tour-card__duration";
            duration.textContent = `${tour.duration_days} days / ${tour.duration_nights} nights`;
            footer.append(price, duration);

            body.append(meta, title, footer);
            card.append(media, body);
            return card;
        };

        const setStatus = (msg, isError = false) => {
            if (!statusEl) return;
            statusEl.textContent = msg;
            statusEl.hidden = !msg;
            statusEl.classList.toggle("nv-search-bar__status--error", isError);
        };

        searchForm.addEventListener("submit", async (event) => {
            event.preventDefault();
            closeAllDropdowns();

            const params = new URLSearchParams();
            const cityVal = cityInput?.value.trim() || "";
            const transportVal = transportInput?.value.trim() || "";
            const guestsVal = guestsInput?.value.trim() || "";
            const maxPriceVal = priceRange?.value || "10000";

            if (cityVal) params.set("city", cityVal);
            if (transportVal) params.set("transport", transportVal);
            if (guestsVal) params.set("guests", guestsVal);
            if (Number(maxPriceVal) < 10000) params.set("max_price", maxPriceVal);

            const checkedRatings = ratingChecks
                .filter((cb) => cb.checked)
                .map((cb) => Number(cb.value));
            if (checkedRatings.length > 0 && checkedRatings.length < ratingChecks.length) {
                params.set("min_rating", String(Math.min(...checkedRatings)));
            }

            setStatus("Searching tours...");
            try {
                const resp = await fetch(`/api/v1/tours/?${params.toString()}`);
                if (!resp.ok) {
                    setStatus("Invalid search parameters. Please check your filters.", true);
                    return;
                }
                const tours = await resp.json();
                resultsGrid.replaceChildren();
                if (headingEl) headingEl.textContent = `Search Results (${tours.length})`;

                if (!tours.length) {
                    const empty = document.createElement("div");
                    empty.className = "catalog-section__empty";
                    empty.textContent = "No tours match your search criteria.";
                    resultsGrid.append(empty);
                    setStatus("");
                    return;
                }

                tours.forEach((tour) => resultsGrid.append(buildTourCard(tour)));
                setStatus("");
            } catch {
                setStatus("Unable to connect to the server. Please try again.", true);
            }
        });

        if (resetBtn) {
            resetBtn.addEventListener("click", () => {
                searchForm.reset();
                if (transportInput) transportInput.value = "";
                if (transportTrigger) transportTrigger.textContent = "Add Activity";
                guestCounts.adults = 1;
                guestCounts.children = 0;
                syncGuestsUI();
                if (priceRange) {
                    priceRange.value = "10000";
                    syncPriceBadge();
                }
                ratingChecks.forEach((cb) => {
                    cb.checked = true;
                });
                resultsGrid.innerHTML = initialCardsHTML;
                if (headingEl) headingEl.textContent = "Popular This Week";
                setStatus("");
            });
        }
    }
});

// Password visibility toggle
document.addEventListener("click", (event) => {
    const toggleBtn = event.target.closest("[data-toggle-password]");
    if (!toggleBtn) return;
    const inputId = toggleBtn.getAttribute("data-toggle-password");
    const input = document.getElementById(inputId);
    if (!input) return;
    input.type = input.type === "password" ? "text" : "password";
});

// Favorite heart toggle on tour cards (persists via POST /api/v1/wishlist/toggle/ when logged in)
const getCsrfToken = () =>
    document.querySelector('meta[name="csrf-token"]')?.getAttribute("content") || "";

document.addEventListener("click", async (event) => {
    const favBtn = event.target.closest("[data-nv-favorite]");
    if (!favBtn) return;
    const slug = favBtn.getAttribute("data-tour-slug");
    if (slug) {
        try {
            const resp = await fetch("/api/v1/wishlist/toggle/", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": getCsrfToken(),
                },
                body: JSON.stringify({ tour_slug: slug }),
            });
            if (resp.status === 401 || resp.status === 403) {
                window.location.href = "/accounts/login/";
                return;
            }
            if (resp.ok) {
                const data = await resp.json();
                document.querySelectorAll(`[data-nv-favorite][data-tour-slug="${slug}"]`).forEach((btn) => {
                    btn.classList.toggle("nv-tour-card__favorite--active", data.wishlisted);
                    btn.setAttribute("aria-pressed", String(data.wishlisted));
                });
                const countEl = document.querySelector("[data-nv-wishlist-count]");
                if (countEl) {
                    const current = parseInt(countEl.textContent || "0", 10) || 0;
                    const next = Math.max(0, current + (data.wishlisted ? 1 : -1));
                    countEl.textContent = String(next);
                    countEl.classList.toggle("is-empty", next === 0);
                }
                if (!data.wishlisted && window.location.pathname.includes("/wishlist")) {
                    const card = favBtn.closest("article");
                    const grid = card?.parentElement;
                    card?.remove();
                    if (grid && grid.children.length === 0) {
                        window.location.reload();
                    }
                }
                return;
            }
        } catch {
            // fallback to UI toggle
        }
    }
    const active = favBtn.classList.toggle("nv-tour-card__favorite--active");
    favBtn.setAttribute("aria-pressed", String(active));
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


// AJAX Newsletter Subscription ([data-nv-newsletter-form])
document.addEventListener("submit", async (event) => {
    const form = event.target.closest("[data-nv-newsletter-form]");
    if (!form) return;
    event.preventDefault();

    const input = form.querySelector('input[type="email"]');
    const statusEl =
        form.parentElement?.querySelector("[data-nv-newsletter-status]") ||
        form.querySelector("[data-nv-newsletter-status]");
    const email = input ? input.value.trim() : "";

    if (!email) {
        if (statusEl) {
            statusEl.textContent = "Please enter your email address.";
            statusEl.classList.add("subscribe__status--error");
        }
        return;
    }

    try {
        const csrfMeta = document.querySelector('meta[name="csrf-token"]');
        const csrfToken = csrfMeta ? csrfMeta.getAttribute("content") : "";
        const resp = await fetch("/api/v1/newsletter/subscribe/", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": csrfToken || "",
            },
            body: JSON.stringify({ email }),
        });
        const data = await resp.json();
        if (resp.ok) {
            if (statusEl) {
                statusEl.textContent = data.message || "Thank you for subscribing!";
                statusEl.classList.remove("subscribe__status--error");
            }
            if (input) input.value = "";
        } else if (statusEl) {
            statusEl.textContent = data.detail || "Please enter a valid email address.";
            statusEl.classList.add("subscribe__status--error");
        }
    } catch {
        if (statusEl) {
            statusEl.textContent = "Network error. Please try again.";
            statusEl.classList.add("subscribe__status--error");
        }
    }
});


// Notification Bell Dropdown ([data-nv-bell])
document.addEventListener("click", (event) => {
    const bell = document.querySelector("[data-nv-bell]");
    if (!bell) return;
    const toggle = event.target.closest("[data-nv-bell-toggle]");
    if (toggle) {
        const isOpen = bell.classList.toggle("header__bell--open");
        toggle.setAttribute("aria-expanded", String(isOpen));
        return;
    }
    if (!event.target.closest("[data-nv-bell]")) {
        bell.classList.remove("header__bell--open");
        bell.querySelector("[data-nv-bell-toggle]")?.setAttribute("aria-expanded", "false");
    }
});


// Tour Detail Sticky Aside (1-to-1 Figma: Check-in/Check-out, Guests, Nights, PromoCode, Total)
(function () {
    const asideForm = document.querySelector("[data-nv-aside-form]");
    if (!asideForm) return;

    const unitEl = document.querySelector("[data-aside-unit-price]");
    const checkinEl = asideForm.querySelector("[data-aside-checkin]");
    const checkoutEl = asideForm.querySelector("[data-aside-checkout]");
    const dateDisplay = asideForm.querySelector("[data-aside-date-display]");
    const guestsInput = asideForm.querySelector("[data-aside-guests-input]");
    const guestsDisplay = asideForm.querySelector("[data-aside-guests-display]");
    const nightsEl = asideForm.querySelector("[data-aside-nights]");
    const promoEl = asideForm.querySelector("[data-aside-promo]");
    const promoMsg = asideForm.querySelector("[data-aside-promo-msg]");
    const totalEl = asideForm.querySelector("[data-aside-total]");

    const unitPrice = parseFloat(unitEl?.getAttribute("data-aside-unit-price") || "0") || 0;
    const maxGuests = parseInt(guestsInput?.getAttribute("data-max-guests") || "20", 10) || 20;
    const baseNights = Math.max(1, parseInt(nightsEl?.value || "2", 10) || 2);
    let discountPercent = 0;

    const fmtDate = (d) =>
        d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });

    // Default Check-in = tomorrow
    const tomorrow = new Date(Date.now() + 86400000);
    if (checkinEl && !checkinEl.value) {
        checkinEl.min = new Date().toISOString().split("T")[0];
        checkinEl.value = tomorrow.toISOString().split("T")[0];
    }

    const update = () => {
        const guests = Math.max(1, Math.min(maxGuests, parseInt(guestsInput?.value || "2", 10) || 2));
        const nights = Math.max(1, Math.min(30, parseInt(nightsEl?.value || "2", 10) || 2));
        if (guestsInput) guestsInput.value = String(guests);
        if (guestsDisplay) guestsDisplay.textContent = String(guests);
        if (nightsEl) nightsEl.value = String(nights);

        if (checkinEl && checkinEl.value) {
            const start = new Date(`${checkinEl.value}T00:00:00`);
            if (!Number.isNaN(start.getTime())) {
                if (dateDisplay) dateDisplay.textContent = fmtDate(start);
                const end = new Date(start.getTime() + nights * 86400000);
                if (checkoutEl) checkoutEl.value = fmtDate(end);
            }
        }

        const subtotal = unitPrice * guests * nights;
        const finalTotal = Math.round(subtotal * (1 - discountPercent / 100) * 100) / 100;
        if (totalEl) {
            totalEl.textContent = `$${Number.isInteger(finalTotal) ? finalTotal : finalTotal.toFixed(1)}`;
        }
    };

    asideForm.querySelector("[data-aside-guest-dec]")?.addEventListener("click", () => {
        if (guestsInput) guestsInput.value = String(Math.max(1, (parseInt(guestsInput.value, 10) || 2) - 1));
        update();
    });
    asideForm.querySelector("[data-aside-guest-inc]")?.addEventListener("click", () => {
        if (guestsInput) guestsInput.value = String(Math.min(maxGuests, (parseInt(guestsInput.value, 10) || 2) + 1));
        update();
    });
    asideForm.querySelector("[data-aside-night-dec]")?.addEventListener("click", () => {
        if (nightsEl) nightsEl.value = String(Math.max(1, (parseInt(nightsEl.value, 10) || 2) - 1));
        update();
    });
    asideForm.querySelector("[data-aside-night-inc]")?.addEventListener("click", () => {
        if (nightsEl) nightsEl.value = String(Math.min(30, (parseInt(nightsEl.value, 10) || 2) + 1));
        update();
    });
    checkinEl?.addEventListener("change", update);

    let promoTimer;
    promoEl?.addEventListener("input", () => {
        clearTimeout(promoTimer);
        const code = promoEl.value.trim();
        if (!code) {
            discountPercent = 0;
            if (promoMsg) promoMsg.textContent = "";
            update();
            return;
        }
        promoTimer = setTimeout(async () => {
            try {
                const resp = await fetch(`/api/v1/promo/validate/?code=${encodeURIComponent(code)}`);
                const data = await resp.json();
                if (data.valid) {
                    discountPercent = data.discount_percent || 0;
                    if (promoMsg) {
                        promoMsg.textContent = `Promo ${data.code} applied (-${discountPercent}%)`;
                        promoMsg.classList.remove("aside-form__promo-msg--error");
                    }
                } else {
                    discountPercent = 0;
                    if (promoMsg) {
                        promoMsg.textContent = data.detail || "Invalid promo code";
                        promoMsg.classList.add("aside-form__promo-msg--error");
                    }
                }
                update();
            } catch {
                // ignore network error
            }
        }, 350);
    });

    update();
})();


// Guide Profile Tabs ([data-guide-tabs])
document.addEventListener("click", (event) => {
    const tabBtn = event.target.closest("[data-guide-tab]");
    if (!tabBtn) return;
    const container = tabBtn.closest("[data-guide-tabs]");
    if (!container) return;
    const target = tabBtn.getAttribute("data-guide-tab");
    container.querySelectorAll("[data-guide-tab]").forEach((btn) => {
        const active = btn === tabBtn;
        btn.classList.toggle("guide-figma__tab--active", active);
        btn.setAttribute("aria-selected", String(active));
    });
    container.querySelectorAll("[data-guide-panel]").forEach((panel) => {
        panel.hidden = panel.getAttribute("data-guide-panel") !== target;
    });
});


// Home Promo Video Box ([data-nv-video-box]) — click card to play at 50% volume, reset poster on end
(function () {
    const box = document.querySelector("[data-nv-video-box]");
    if (!box) return;
    const video = box.querySelector("[data-nv-video]");
    const playBtn = box.querySelector("[data-nv-video-play]");
    if (!video) return;

    const startVideo = () => {
        if (!video.paused) return;
        video.volume = 0.5;
        video.controls = true;
        if (playBtn) playBtn.hidden = true;
        box.classList.add("nv-video-box--playing");
        video.play().catch(() => {});
    };

    box.addEventListener("click", (e) => {
        if (box.classList.contains("nv-video-box--playing")) return;
        e.preventDefault();
        startVideo();
    });

    video.addEventListener("ended", () => {
        video.controls = false;
        box.classList.remove("nv-video-box--playing");
        if (playBtn) playBtn.hidden = false;
        video.load();
    });
})();


// True FAQ Accordion: opening one closes siblings; clicking outside closes all
document.addEventListener("click", (event) => {
    const summary = event.target.closest(".faq-item__q");
    if (summary) {
        const current = summary.closest(".faq-item");
        const list = current?.closest(".faq-section__list");
        if (list) {
            list.querySelectorAll(".faq-item[open]").forEach((item) => {
                if (item !== current) item.removeAttribute("open");
            });
        }
        return;
    }
    if (!event.target.closest(".faq-item")) {
        document.querySelectorAll(".faq-item[open]").forEach((item) => {
            item.removeAttribute("open");
        });
    }
});
