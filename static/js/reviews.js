/* Naviora Travel — Testimonials ("What our happy clients say")
 * Adaptive SVG dashed curve + arcs + planes + Swiper slider (down to 320px).
 */
(function () {
    "use strict";

    function initReviews() {
        const sliderEl = document.querySelector(".reviews__slider");
        if (!sliderEl) return;

        const slides = [...sliderEl.querySelectorAll(".reviews__slide")];
        const avatars = [...sliderEl.querySelectorAll(".reviews__image")];
        const reviewsText = document.querySelector(".reviews__text");
        if (!slides.length || !avatars.length) return;

        const positionPattern = ["top", "bottom", "top", "middle"];
        const SVG_NS = "http://www.w3.org/2000/svg";

        // Geometry of .reviews__arc
        const ARC_SIZE = 150;
        const IMAGE_SIZE = 110;
        const cx = ARC_SIZE / 2;
        const cy = ARC_SIZE / 2;
        const r = 72;
        const arcAngle = 160;
        const gapAngle = (180 - arcAngle) / 2; // 10 deg
        const arcOffset = (ARC_SIZE - IMAGE_SIZE) / 2; // 20px
        const toRad = (deg) => (deg * Math.PI) / 180;

        function buildAvatarLayout() {
            slides.forEach((slide, index) => {
                slide.classList.remove(
                    "reviews__slide--top",
                    "reviews__slide--middle",
                    "reviews__slide--bottom"
                );
                const position = positionPattern[index % positionPattern.length];
                slide.classList.add(`reviews__slide--${position}`);
            });
        }

        function getArcGeometry(position) {
            let startDeg;
            let endDeg;
            if (position === "top") {
                startDeg = 180 + gapAngle;
                endDeg = 360 - gapAngle;
            } else {
                startDeg = gapAngle;
                endDeg = 180 - gapAngle;
            }
            const start = {
                x: cx + r * Math.cos(toRad(startDeg)),
                y: cy + r * Math.sin(toRad(startDeg)),
            };
            const end = {
                x: cx + r * Math.cos(toRad(endDeg)),
                y: cy + r * Math.sin(toRad(endDeg)),
            };
            if (position === "top") {
                return { start, end, left: start, right: end };
            }
            return { start, end, left: end, right: start };
        }

        function drawArcs() {
            avatars.forEach((avatar, index) => {
                const slide = avatar.closest(".reviews__slide");
                const svg = avatar.querySelector(".reviews__arc");
                if (!slide || !svg) return;

                const position = positionPattern[index % positionPattern.length];
                slide.classList.remove(
                    "reviews__slide--top",
                    "reviews__slide--bottom",
                    "reviews__slide--middle"
                );
                slide.classList.add(`reviews__slide--${position}`);

                const { start, end, right } = getArcGeometry(position);

                const path = document.createElementNS(SVG_NS, "path");
                path.setAttribute(
                    "d",
                    `M ${start.x} ${start.y} A ${r} ${r} 0 0 1 ${end.x} ${end.y}`
                );
                path.setAttribute("fill", "none");
                path.setAttribute("stroke", "#39B54A");
                path.setAttribute("stroke-width", "2");
                path.setAttribute("stroke-dasharray", "8 8");
                path.setAttribute("stroke-linecap", "round");

                const dot = document.createElementNS(SVG_NS, "circle");
                dot.setAttribute("cx", right.x);
                dot.setAttribute("cy", right.y);
                dot.setAttribute("r", "5");
                dot.setAttribute("fill", "#39B54A");
                dot.classList.add("reviews__dot");

                svg.replaceChildren(path, dot);
            });
        }

        function drawConnectors() {
            avatars.forEach((avatar, index) => {
                const connector = avatar.querySelector(".reviews__connector");
                if (!connector) return;
                connector.replaceChildren();

                const nextAvatar = avatars[index + 1];
                if (!nextAvatar) {
                    connector.style.width = "0px";
                    connector.style.height = "0px";
                    return;
                }

                const currentPosition = positionPattern[index % positionPattern.length];
                const nextPosition = positionPattern[(index + 1) % positionPattern.length];
                const currentGeometry = getArcGeometry(currentPosition);
                const nextGeometry = getArcGeometry(nextPosition);

                const currentRect = avatar.getBoundingClientRect();
                const nextRect = nextAvatar.getBoundingClientRect();
                const deltaX = nextRect.left - currentRect.left;
                const deltaY = nextRect.top - currentRect.top;

                const from = {
                    x: currentGeometry.right.x - arcOffset,
                    y: currentGeometry.right.y - arcOffset,
                };
                const to = {
                    x: deltaX + nextGeometry.left.x - arcOffset,
                    y: deltaY + nextGeometry.left.y - arcOffset,
                };

                const padding = 50;
                const minX = Math.min(from.x, to.x) - padding;
                const minY = Math.min(from.y, to.y) - padding;
                const maxX = Math.max(from.x, to.x) + padding;
                const maxY = Math.max(from.y, to.y) + padding;
                const width = maxX - minX;
                const height = maxY - minY;

                connector.style.left = `${minX}px`;
                connector.style.top = `${minY}px`;
                connector.style.width = `${width}px`;
                connector.style.height = `${height}px`;
                connector.setAttribute("viewBox", `0 0 ${width} ${height}`);

                const localFrom = { x: from.x - minX, y: from.y - minY };
                const localTo = { x: to.x - minX, y: to.y - minY };
                const midX = (localFrom.x + localTo.x) / 2;
                const midY = (localFrom.y + localTo.y) / 2;
                const bend = 6;

                let bendX = 0;
                if (currentPosition === "top" && nextPosition !== "top") {
                    bendX = bend;
                } else if (currentPosition !== "top" && nextPosition === "top") {
                    bendX = -bend;
                }

                const path = document.createElementNS(SVG_NS, "path");
                path.setAttribute(
                    "d",
                    `M ${localFrom.x} ${localFrom.y} Q ${midX + bendX} ${midY} ${localTo.x} ${localTo.y}`
                );
                path.setAttribute("fill", "none");
                path.setAttribute("stroke", "#39B54A");
                path.setAttribute("stroke-width", "2");
                path.setAttribute("stroke-dasharray", "8 8");
                path.setAttribute("stroke-linecap", "round");
                path.setAttribute("stroke-linejoin", "round");
                connector.append(path);

                // Plane on every 5th connector
                if ((index + 1) % 5 === 0) {
                    const totalLength = path.getTotalLength();
                    const planeIndex = Math.floor((index + 1) / 4) - 1;
                    const planePosition = planeIndex % 2 === 0 ? 0.72 : 0.28;
                    const point = path.getPointAtLength(totalLength * planePosition);
                    const nextPoint = path.getPointAtLength(
                        Math.min(totalLength, totalLength * planePosition + 2)
                    );
                    const angle =
                        Math.atan2(nextPoint.y - point.y, nextPoint.x - point.x) *
                        (180 / Math.PI);

                    const plane = document.createElementNS(SVG_NS, "g");
                    plane.classList.add("reviews__plane");
                    const planeDirection = planeIndex % 2 === 0 ? angle - 90 : angle + 90;
                    plane.setAttribute(
                        "transform",
                        `translate(${point.x} ${point.y}) rotate(${planeDirection}) translate(-12 -12)`
                    );

                    const planePath = document.createElementNS(SVG_NS, "path");
                    planePath.setAttribute(
                        "d",
                        "M14 8.947L22 14v2l-8-2.526v5.36l3 1.666V22l-4.5-1L8 22v-1.5l3-1.667v-5.36L3 16v-2l8-5.053V3.5a1.5 1.5 0 0 1 3 0z"
                    );
                    planePath.setAttribute(
                        "fill",
                        planeIndex % 2 === 0 ? "#fbc501" : "#fd7fe9"
                    );
                    plane.append(planePath);
                    connector.append(plane);
                }
            });
        }

        function drawReviewsLines() {
            drawArcs();
            requestAnimationFrame(() => {
                drawConnectors();
            });
        }

        buildAvatarLayout();

        // Initialize Swiper
        if (typeof window.Swiper === "function") {
            new window.Swiper(".reviews__slider", {
                observer: true,
                observeParents: true,
                slidesPerView: 7,
                spaceBetween: 0,
                speed: 800,
                keyboard: {
                    enabled: true,
                    onlyInViewport: true,
                },
                touchRatio: 1,
                simulateTouch: true,
                loop: false,
                grabCursor: true,
                navigation: {
                    prevEl: ".reviews__btn-prev",
                    nextEl: ".reviews__btn-next",
                },
                breakpoints: {
                    0: { slidesPerView: 2 },
                    490: { slidesPerView: 3 },
                    600: { slidesPerView: 5 },
                    768: { slidesPerView: 7 },
                },
                on: {
                    init() {
                        requestAnimationFrame(() => drawReviewsLines());
                    },
                    resize() {
                        requestAnimationFrame(() => drawReviewsLines());
                    },
                    breakpoint() {
                        requestAnimationFrame(() => drawReviewsLines());
                    },
                },
            });
        }

        // Active review selection
        const reviewBgColors = [
            "var(--primaryLight)",
            "var(--warningLight)",
            "var(--pinkLight)",
            "var(--blueLight)",
        ];

        function setActiveReview(index) {
            const activeSlide = slides[index];
            if (!activeSlide) return;

            slides.forEach((slide, i) => {
                const avatar = slide.querySelector(".reviews__avatar");
                if (!avatar) return;
                avatar.classList.toggle("reviews__avatar--active", i === index);
            });

            if (reviewsText) {
                reviewsText.textContent = activeSlide.dataset.review || "";
                const color = reviewBgColors[index % reviewBgColors.length];
                reviewsText.style.backgroundColor = color;
            }
        }

        slides.forEach((slide, index) => {
            const avatar = slide.querySelector(".reviews__avatar");
            if (!avatar) return;
            avatar.addEventListener("click", () => {
                setActiveReview(index);
            });
        });

        setActiveReview(0);

        window.addEventListener("load", () => {
            requestAnimationFrame(() => {
                requestAnimationFrame(() => {
                    drawReviewsLines();
                });
            });
        });

        let resizeTimer;
        window.addEventListener("resize", () => {
            clearTimeout(resizeTimer);
            resizeTimer = setTimeout(() => {
                drawReviewsLines();
            }, 100);
        });
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", initReviews);
    } else {
        initReviews();
    }
})();
