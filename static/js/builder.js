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
    const today = form.dataset.builderToday;
    const addDays = (date, days) => {
        const result = new Date(`${date}T00:00:00Z`);
        result.setUTCDate(result.getUTCDate() + days);
        return result.toISOString().slice(0, 10);
    };
    const startDefault = addDays(today, 1);
    const endDefault = addDays(today, 5);

    if (startInput) {
        startInput.min = today;
        if (!startInput.value) startInput.value = startDefault;
    }
    if (endInput) {
        if (!endInput.value) endInput.value = endDefault;
        if (startInput?.value) endInput.min = addDays(startInput.value, 1);
    }

    const syncEndDateFromStart = () => {
        if (!startInput?.value || !endInput) return;
        const nextDayISO = addDays(startInput.value, 1);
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
        const allowed = new Set(Array.isArray(guideSlugs) ? guideSlugs : []);
        [...guideSelect.options].forEach((opt) => {
            if (!opt.value) {
                opt.hidden = false;
                return;
            }
            const visible = allowed.has(opt.value);
            opt.hidden = !visible;
            if (!visible && guideSelect.value === opt.value) {
                guideSelect.value = "";
            }
        });
    };

    const syncCityOptions = () => {
        const meta = citiesMeta[citySelect?.value];
        const activities = Array.isArray(meta?.activities) ? meta.activities : [];
        const rawAmenities = Array.isArray(meta?.amenities) ? meta.amenities : [];
        renderCheckPills(activitiesBox, "activities", activities);
        renderCheckPills(amenitiesBox, "amenities", rawAmenities);
        filterGuidesByCountry(meta?.guide_slugs || []);
    };

    const setEst = (attr, text) => {
        const el = form.querySelector(`[data-est-${attr}]`);
        if (el) el.textContent = text;
    };

    let estimateRevision = 0;
    const refreshEstimate = async () => {
        const revision = ++estimateRevision;
        for (const attr of ["nights", "accommodation", "transport", "activities", "amenities", "guide", "total"]) {
            setEst(attr, "—");
        }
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
            if (revision !== estimateRevision) return;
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
            if (revision !== estimateRevision) return;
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
    form.querySelectorAll("[data-builder-input]").forEach((el) =>
        el.addEventListener("change", refreshEstimate)
    );

    syncCityOptions();
    for (const name of ["activities", "amenities"]) {
        const node = document.getElementById(`builder-selected-${name}`);
        const selected = node ? JSON.parse(node.textContent || "[]") : [];
        if (Array.isArray(selected)) {
            form.querySelectorAll(`input[name="${name}"]`).forEach((input) => {
                input.checked = selected.includes(input.value);
            });
        }
    }
    refreshEstimate();
});
