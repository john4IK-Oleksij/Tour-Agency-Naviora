/**
 * Naviora Travel — Custom Tour Builder live server-side estimator.
 */
document.addEventListener("DOMContentLoaded", () => {
    const form = document.querySelector("[data-builder-form]");
    const metaEl = document.getElementById("builder-cities-meta");
    if (!form || !metaEl) return;

    const citiesMeta = JSON.parse(metaEl.textContent || "{}");
    const citySelect = form.querySelector("[data-builder-city]");
    const startInput = form.querySelector("[data-builder-start]");
    const endInput = form.querySelector("[data-builder-end]");
    const activitiesBox = form.querySelector("[data-builder-activities]");
    const amenitiesBox = form.querySelector("[data-builder-amenities]");
    const statusEl = form.querySelector("[data-est-status]");
    const csrfToken = form.querySelector('input[name="csrfmiddlewaretoken"]')?.value || "";

    // Default dates: tomorrow -> +4 days
    const today = new Date();
    const startDefault = new Date(today.getTime() + 86400000);
    const endDefault = new Date(today.getTime() + 5 * 86400000);
    const toISO = (d) => d.toISOString().split("T")[0];

    if (startInput && !startInput.value) {
        startInput.min = toISO(today);
        startInput.value = toISO(startDefault);
    }
    if (endInput && !endInput.value) {
        endInput.min = toISO(new Date(startDefault.getTime() + 86400000));
        endInput.value = toISO(endDefault);
    }

    const syncEndDateFromStart = () => {
        if (!startInput?.value || !endInput) return;
        const startDt = new Date(`${startInput.value}T00:00:00`);
        if (Number.isNaN(startDt.getTime())) return;
        const nextDayISO = toISO(new Date(startDt.getTime() + 86400000));
        endInput.min = nextDayISO;
        if (!endInput.value || endInput.value <= startInput.value) {
            endInput.value = nextDayISO;
        }
    };

    startInput?.addEventListener("change", () => {
        syncEndDateFromStart();
        refreshEstimate();
    });
    endInput?.addEventListener("change", () => {
        if (endInput.min && endInput.value && endInput.value < endInput.min) {
            endInput.value = endInput.min;
        }
        refreshEstimate();
    });

    const DEFAULT_ACTIVITIES = [
        "Sightseeing",
        "Beach",
        "Museum",
        "Photography",
        "Food Tour",
        "Hiking",
    ];
    const DEFAULT_AMENITIES = [
        { id: "wifi", label: "Free WiFi 24/7" },
        { id: "breakfast", label: "Breakfast Included" },
        { id: "transfer", label: "Airport Transfer" },
        { id: "guide", label: "Local Guide" },
        { id: "hospital", label: "Near Hospital" },
        { id: "atm", label: "ATM Nearby" },
    ];

    const renderCheckPills = (container, name, items) => {
        if (!container) return;
        container.replaceChildren();
        items.forEach((item) => {
            const isObj = typeof item === "object" && item !== null;
            const value = isObj ? String(item.id || item.label || "") : String(item);
            const text = isObj ? String(item.label || item.name || item.id || "") : String(item);
            if (!text) return;

            const label = document.createElement("label");
            label.className = "builder-section__check-pill";
            const input = document.createElement("input");
            input.type = "checkbox";
            input.name = name;
            input.value = value;
            input.addEventListener("change", refreshEstimate);
            const span = document.createElement("span");
            span.textContent = text;
            label.append(input, span);
            container.append(label);
        });
    };

    const guideSelect = form.querySelector('select[name="guide_slug"]');

    const filterGuidesByCountry = (guideSlugs) => {
        if (!guideSelect) return;
        const allowed = Array.isArray(guideSlugs) && guideSlugs.length ? new Set(guideSlugs) : null;
        [...guideSelect.options].forEach((opt) => {
            if (!opt.value) {
                opt.hidden = false;
                return;
            }
            const visible = !allowed || allowed.has(opt.value);
            opt.hidden = !visible;
            if (!visible && guideSelect.value === opt.value) {
                guideSelect.value = "";
            }
        });
    };

    const syncGuideAvailability = () => {
        if (!guideSelect || !amenitiesBox) return;
        const guideCheckbox = [...amenitiesBox.querySelectorAll('input[name="amenities"]')].find((cb) => {
            const val = (cb.value || "").toLowerCase();
            const txt = (cb.parentElement?.textContent || "").toLowerCase();
            return val.includes("guide") || txt.includes("guide");
        });
        if (guideCheckbox && !guideCheckbox.checked) {
            guideSelect.value = "";
            guideSelect.disabled = true;
        } else {
            guideSelect.disabled = false;
        }
    };

    const syncCityOptions = () => {
        const meta = citiesMeta[citySelect?.value];
        const activities = meta && meta.activities && meta.activities.length ? meta.activities : DEFAULT_ACTIVITIES;
        const rawAmenities = meta && meta.amenities && meta.amenities.length ? [...meta.amenities] : [...DEFAULT_AMENITIES];
        const hasGuide = rawAmenities.some((item) => {
            const txt = typeof item === "object" && item !== null ? `${item.id || ""} ${item.label || ""}` : String(item);
            return txt.toLowerCase().includes("guide");
        });
        if (!hasGuide) {
            rawAmenities.push({ id: "guide", label: "Local Guide" });
        }
        renderCheckPills(activitiesBox, "activities", activities);
        renderCheckPills(amenitiesBox, "amenities", rawAmenities);
        filterGuidesByCountry(meta?.guide_slugs || []);
        syncGuideAvailability();
    };

    const setEst = (attr, text) => {
        const el = form.querySelector(`[data-est-${attr}]`);
        if (el) el.textContent = text;
    };

    const refreshEstimate = async () => {
        syncGuideAvailability();
        if (!citySelect?.value || !startInput?.value || !endInput?.value) return;
        const formData = new FormData(form);
        const payload = {
            city_slug: citySelect.value,
            start_date: startInput.value,
            end_date: endInput.value,
            adults: Number(formData.get("adults") || 1),
            children: Number(formData.get("children") || 0),
            transport: String(formData.get("transport") || "plane"),
            activities: formData.getAll("activities").map(String),
            amenities: formData.getAll("amenities").map(String),
            guide_slug: String(formData.get("guide_slug") || "") || null,
        };

        try {
            const resp = await fetch("/api/v1/custom-tours/estimate/", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": csrfToken,
                },
                body: JSON.stringify(payload),
            });
            const data = await resp.json();
            if (!resp.ok) {
                if (statusEl) {
                    statusEl.textContent = data.detail || "Check dates and options.";
                    statusEl.hidden = false;
                }
                return;
            }
            if (statusEl) statusEl.hidden = true;
            setEst("nights", String(data.nights));
            setEst("accommodation", `$${data.accommodation}`);
            setEst("transport", `$${data.transport_cost}`);
            setEst("activities", `$${data.activities_cost}`);
            setEst("amenities", `$${data.amenities_cost}`);
            setEst("guide", `$${data.guide_cost}`);
            setEst("total", `$${data.total_price}`);
        } catch {
            if (statusEl) {
                statusEl.textContent = "Unable to calculate estimate right now.";
                statusEl.hidden = false;
            }
        }
    };

    citySelect?.addEventListener("change", () => {
        syncCityOptions();
        refreshEstimate();
    });
    startInput?.addEventListener("change", refreshEstimate);
    endInput?.addEventListener("change", refreshEstimate);
    form.querySelectorAll("[data-builder-input]").forEach((el) =>
        el.addEventListener("change", refreshEstimate)
    );

    syncCityOptions();
    refreshEstimate();
});
