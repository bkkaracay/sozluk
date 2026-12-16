/* ============================================================================
   Çok Dilli Sözlük — Lightweight Vanilla JavaScript Module
   Features:
   1. Adwaita Light / Dark Theme persistence
   2. GNOME Popovers (Header Language/User + Search A -> B Language Picker)
   3. Web Speech API Pronunciation for IPA / Word Detail & Flashcards
   4. Async Favorite Toggle, Notebook Modal Checklist, and Add-to-Flashcards
   5. Interactive 3D Spaced-Repetition Flashcard Study Engine
   ============================================================================ */

(function () {
    "use strict";

    const csrfMeta = document.querySelector('meta[name="csrf-token"]');
    const CSRF_TOKEN = csrfMeta ? csrfMeta.getAttribute("content") : "";

    function escapeHtml(str) {
        const div = document.createElement("div");
        div.textContent = str == null ? "" : String(str);
        return div.innerHTML;
    }

    async function postJson(url, payload) {
        const res = await fetch(url, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-CSRF-Token": CSRF_TOKEN,
            },
            body: JSON.stringify(payload),
        });
        return res.json();
    }

    /* ------------------------------------------------------------------------
       1. Theme Switcher (Adwaita Light / Adwaita Dark)
       ------------------------------------------------------------------------ */
    const themeBtn = document.getElementById("theme-toggle-btn");
    if (themeBtn) {
        themeBtn.addEventListener("click", () => {
            const root = document.documentElement;
            const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
            root.setAttribute("data-theme", next);
            try {
                localStorage.setItem("adw_theme", next);
            } catch (_) {}
        });
    }

    /* ------------------------------------------------------------------------
       2. GNOME Popover Auto-Close & Search A -> B Language Popover Controls
       ------------------------------------------------------------------------ */
    document.addEventListener("click", (ev) => {
        document.querySelectorAll("details.adw-popover-wrap[open]").forEach((pop) => {
            if (!pop.contains(ev.target)) {
                pop.removeAttribute("open");
            }
        });
    });

    document.addEventListener("keydown", (ev) => {
        if (ev.key === "Escape") {
            document.querySelectorAll("details.adw-popover-wrap[open]").forEach((pop) => {
                pop.removeAttribute("open");
            });
        }
    });

    function syncPopoverSelection(role, newId, newLabel) {
        const hiddenInput = document.querySelector(`[data-lang-input="${role}"]`);
        const labelEl = document.querySelector(`[data-lang-label="${role}"]`);
        const popWrap = document.querySelector(`[data-lang-popover="${role}"]`);
        if (hiddenInput) hiddenInput.value = String(newId);
        if (labelEl && newLabel) labelEl.textContent = newLabel;
        if (popWrap) {
            popWrap.querySelectorAll("[data-lang-option]").forEach((btn) => {
                const isMatch = btn.getAttribute("data-lang-id") === String(newId);
                btn.classList.toggle("is-selected", isMatch);
                const check = btn.querySelector("[data-lang-check]");
                if (check) check.style.visibility = isMatch ? "visible" : "hidden";
            });
            popWrap.removeAttribute("open");
        }
    }

    function getLangLabel(role, id) {
        const btn = document.querySelector(
            `[data-lang-popover="${role}"] [data-lang-id="${id}"]`
        );
        return btn ? btn.getAttribute("data-lang-name") : "";
    }

    document.querySelectorAll("[data-lang-option]").forEach((optBtn) => {
        optBtn.addEventListener("click", () => {
            const role = optBtn.getAttribute("data-lang-role");
            const chosenId = optBtn.getAttribute("data-lang-id");
            const chosenName = optBtn.getAttribute("data-lang-name");
            const otherRole = role === "source" ? "target" : "source";

            const curSelfInput = document.querySelector(`[data-lang-input="${role}"]`);
            const curOtherInput = document.querySelector(`[data-lang-input="${otherRole}"]`);
            const prevSelfId = curSelfInput ? curSelfInput.value : "";

            syncPopoverSelection(role, chosenId, chosenName);

            // Prevent A -> A (e.g., Turkish -> Turkish): swap the other side if equal
            if (curOtherInput && curOtherInput.value === String(chosenId)) {
                const fallbackId = prevSelfId && prevSelfId !== String(chosenId) ? prevSelfId : (String(chosenId) === "1" ? "2" : "1");
                syncPopoverSelection(otherRole, fallbackId, getLangLabel(otherRole, fallbackId));
            }

            const form = optBtn.closest("form");
            if (form) {
                const qInput = form.querySelector("[data-search-input]");
                if (
                    window.location.pathname === "/ara" ||
                    window.location.pathname.startsWith("/kelime/") ||
                    (qInput && qInput.value.trim())
                ) {
                    if (window.location.pathname.startsWith("/kelime/") && role === "target") {
                        const url = new URL(window.location.href);
                        url.searchParams.set("hedef_dil_id", chosenId);
                        window.location.href = url.toString();
                    } else if (qInput && qInput.value.trim()) {
                        form.submit();
                    }
                }
            }
        });
    });

    document.querySelectorAll("[data-lang-swap]").forEach((swapBtn) => {
        swapBtn.addEventListener("click", () => {
            const form = swapBtn.closest("form");
            if (!form) return;
            const srcInput = form.querySelector('[data-lang-input="source"]');
            const tgtInput = form.querySelector('[data-lang-input="target"]');
            if (!srcInput || !tgtInput) return;

            const oldSrc = srcInput.value;
            const oldTgt = tgtInput.value;
            syncPopoverSelection("source", oldTgt, getLangLabel("source", oldTgt));
            syncPopoverSelection("target", oldSrc, getLangLabel("target", oldSrc));

            const qInput = form.querySelector("[data-search-input]");
            if (qInput && qInput.value.trim() && window.location.pathname === "/ara") {
                form.submit();
            }
        });
    });

    // Clear button on search input (no autocomplete popup on typing)
    document.querySelectorAll("[data-search-widget]").forEach((widget) => {
        const input = widget.querySelector("[data-search-input]");
        const clearBtn = widget.querySelector("[data-search-clear]");
        if (!input || !clearBtn) return;

        function toggleClear() {
            clearBtn.hidden = !input.value.trim();
        }
        toggleClear();

        input.addEventListener("input", toggleClear);
        clearBtn.addEventListener("click", () => {
            input.value = "";
            toggleClear();
            input.focus();
        });
    });

    /* ------------------------------------------------------------------------
       3. Web Speech API Pronunciation
       ------------------------------------------------------------------------ */
    const LANG_BCP47 = { tr: "tr-TR", en: "en-US", de: "de-DE", fr: "fr-FR", es: "es-ES" };

    document.addEventListener("click", (ev) => {
        const btn = ev.target.closest("[data-speak-word]");
        if (!btn) return;
        ev.preventDefault();
        ev.stopPropagation();
        if (!("speechSynthesis" in window)) return;
        const word = btn.getAttribute("data-speak-word");
        const langCode = (btn.getAttribute("data-speak-lang") || "en").toLowerCase();
        window.speechSynthesis.cancel();
        const utter = new SpeechSynthesisUtterance(word);
        utter.lang = LANG_BCP47[langCode] || langCode;
        utter.rate = 0.94;
        window.speechSynthesis.speak(utter);
    });

    /* ------------------------------------------------------------------------
       4. Word Detail Interactive Actions (Favorites, Notebooks Modal, Flashcards)
       ------------------------------------------------------------------------ */
    document.querySelectorAll("[data-fav-toggle]").forEach((btn) => {
        btn.addEventListener("click", async () => {
            const kelimeId = Number(btn.getAttribute("data-fav-toggle"));
            try {
                const data = await postJson("/api/favorites/toggle", { kelime_id: kelimeId });
                if (data.ok) {
                    btn.classList.toggle("is-favorited", data.is_favorite);
                    btn.setAttribute("aria-pressed", data.is_favorite ? "true" : "false");
                } else if (data.error) {
                    window.location.href = "/giris";
                }
            } catch (_) {}
        });
    });

    document.querySelectorAll("[data-flashcard-add]").forEach((btn) => {
        btn.addEventListener("click", async () => {
            const kelimeId = Number(btn.getAttribute("data-flashcard-add"));
            const addedLabel = btn.getAttribute("data-added-label") || "Çalışma Kartlarında";
            try {
                const data = await postJson("/api/flashcards/add", { kelime_id: kelimeId });
                if (data.ok) {
                    btn.classList.add("badge-green");
                    const span = btn.querySelector("[data-fc-btn-text]");
                    if (span) span.textContent = addedLabel;
                }
            } catch (_) {}
        });
    });

    // Generic Modal Open / Close
    document.querySelectorAll("[data-modal-open]").forEach((trigger) => {
        trigger.addEventListener("click", () => {
            const id = trigger.getAttribute("data-modal-open");
            const modal = document.getElementById(id);
            if (modal) modal.hidden = false;
        });
    });

    document.querySelectorAll("[data-modal-close]").forEach((closer) => {
        closer.addEventListener("click", () => {
            const modal = closer.closest(".modal-backdrop");
            if (modal) modal.hidden = true;
        });
    });

    document.querySelectorAll(".modal-backdrop").forEach((backdrop) => {
        backdrop.addEventListener("click", (ev) => {
            if (ev.target === backdrop) backdrop.hidden = true;
        });
    });

    document.querySelectorAll("[data-notebook-checkbox]").forEach((cb) => {
        cb.addEventListener("change", async () => {
            const defterId = Number(cb.getAttribute("data-defter-id"));
            const kelimeId = Number(cb.getAttribute("data-kelime-id"));
            try {
                const data = await postJson("/api/notebooks/toggle-word", {
                    defter_id: defterId,
                    kelime_id: kelimeId,
                });
                if (data.ok) {
                    cb.checked = data.in_notebook;
                }
            } catch (_) {}
        });
    });

    // Demo login quick-fill buttons on /giris
    document.querySelectorAll("[data-demo-user]").forEach((btn) => {
        btn.addEventListener("click", () => {
            const userField = document.getElementById("login-identifier");
            const passField = document.getElementById("login-password");
            if (userField && passField) {
                userField.value = btn.getAttribute("data-demo-user") || "";
                passField.value = btn.getAttribute("data-demo-pass") || "";
            }
        });
    });

    /* ------------------------------------------------------------------------
       5. Interactive 3D Spaced-Repetition Flashcard Session
       ------------------------------------------------------------------------ */
    const deckDataEl = document.getElementById("flashcard-deck-json");
    if (deckDataEl) {
        let deck = [];
        try {
            deck = JSON.parse(deckDataEl.textContent || "[]");
        } catch (_) {
            deck = [];
        }

        if (deck.length > 0) {
            let index = 0;
            let sessionCorrect = 0;
            let sessionWrong = 0;

            const card3d = document.getElementById("fc-card-3d");
            const scene = document.getElementById("fc-scene");
            const counterEl = document.getElementById("fc-counter");
            const progressFill = document.getElementById("fc-progress-fill");
            const wordEl = document.getElementById("fc-front-word");
            const langEl = document.getElementById("fc-front-lang");
            const ipaEl = document.getElementById("fc-front-ipa");
            const speakBtn = document.getElementById("fc-speak-btn");
            const streakEl = document.getElementById("fc-front-streak");
            const backTitleEl = document.getElementById("fc-back-title");
            const backBodyEl = document.getElementById("fc-back-meanings");
            const flipBtn = document.getElementById("fc-flip-btn");
            const answerRow = document.getElementById("fc-answer-btns");
            const wrongBtn = document.getElementById("fc-btn-wrong");
            const rightBtn = document.getElementById("fc-btn-right");
            const feedbackEl = document.getElementById("fc-srs-feedback");
            const stageEl = document.getElementById("fc-active-stage");
            const completeEl = document.getElementById("fc-complete-card");
            const summaryEl = document.getElementById("fc-complete-summary");

            function renderCard() {
                if (index >= deck.length) {
                    if (stageEl) stageEl.hidden = true;
                    if (completeEl) completeEl.hidden = false;
                    if (summaryEl) {
                        summaryEl.textContent = `Bu oturumda ${deck.length} kart çalıştınız: ${sessionCorrect} Doğru, ${sessionWrong} Tekrar.`;
                    }
                    if (progressFill) progressFill.style.width = "100%";
                    return;
                }

                const card = deck[index];
                card3d.classList.remove("is-flipped");
                if (answerRow) answerRow.hidden = true;
                if (flipBtn) flipBtn.hidden = false;

                counterEl.textContent = `${index + 1} / ${deck.length}`;
                progressFill.style.width = `${Math.round((index / deck.length) * 100)}%`;

                wordEl.textContent = card.kelime_metni;
                langEl.textContent = `${card.dil_adi} (${card.dil_kodu})`;
                ipaEl.textContent = card.okunus_ipa || "—";
                ipaEl.hidden = !card.okunus_ipa;
                speakBtn.setAttribute("data-speak-word", card.kelime_metni);
                speakBtn.setAttribute("data-speak-lang", card.dil_kodu);
                streakEl.textContent = `Seri: ${card.ust_uste_dogru} · Doğru: ${card.dogru_sayisi} / Yanlış: ${card.yanlis_sayisi}`;

                backTitleEl.innerHTML = `<a href="/kelime/${encodeURIComponent(card.kelime_id)}">${escapeHtml(card.kelime_metni)}</a>`;

                const senses = card.anlam_detaylari || [];
                if (senses.length === 0) {
                    backBodyEl.innerHTML = `<p class="sense-def-secondary">Bu kelime için henüz anlam tanımı eklenmemiş.</p>`;
                } else {
                    backBodyEl.innerHTML = senses
                        .map((s, idx) => {
                            const trPills = (s.ceviriler || [])
                                .map((t) => `<span class="badge badge-blue">${escapeHtml(t)}</span>`)
                                .join(" ");
                            const exHtml = s.ornek_cumle
                                ? `<div class="sense-usage-note" style="margin-top:0.35rem;"><em>“${escapeHtml(s.ornek_cumle)}”</em></div>`
                                : "";
                            return `
                                <div style="padding:0.55rem 0;border-bottom:1px solid var(--adw-border);">
                                    <div style="font-weight:700;font-size:0.9rem;margin-bottom:0.2rem;">
                                        ${idx + 1}. <span class="badge">${escapeHtml(s.tur_adi)}</span>
                                    </div>
                                    <div style="font-size:0.93rem;">${escapeHtml(s.tanim_metni)}</div>
                                    ${trPills ? `<div style="margin-top:0.35rem;display:flex;gap:0.3rem;flex-wrap:wrap;">${trPills}</div>` : ""}
                                    ${exHtml}
                                </div>
                            `;
                        })
                        .join("");
                }
            }

            function flipCard() {
                const flipped = card3d.classList.toggle("is-flipped");
                if (flipped) {
                    if (flipBtn) flipBtn.hidden = true;
                    if (answerRow) answerRow.hidden = false;
                } else {
                    if (flipBtn) flipBtn.hidden = false;
                    if (answerRow) answerRow.hidden = true;
                }
            }

            async function submitReview(isCorrect) {
                const card = deck[index];
                if (!card) return;
                wrongBtn.disabled = true;
                rightBtn.disabled = true;
                try {
                    const data = await postJson("/api/flashcards/review", {
                        kelime_id: card.kelime_id,
                        is_correct: isCorrect,
                    });
                    if (data.ok && feedbackEl) {
                        const r = data.review;
                        feedbackEl.hidden = false;
                        feedbackEl.className = "adw-alert " + (isCorrect ? "adw-alert-success" : "adw-alert-warning");
                        feedbackEl.textContent = isCorrect
                            ? `Doğru yanıt. Seri: ${r.ust_uste_dogru} · Sonraki tekrar: +${r.interval_days} gün (${r.sonraki_tekrar_tarihi})`
                            : `Tekrar listesine alındı (+1 gün · ${r.sonraki_tekrar_tarihi})`;
                    }
                } catch (_) {}

                if (isCorrect) sessionCorrect += 1;
                else sessionWrong += 1;

                wrongBtn.disabled = false;
                rightBtn.disabled = false;
                index += 1;
                renderCard();
            }

            if (scene) {
                scene.addEventListener("click", (ev) => {
                    if (ev.target.closest("a") || ev.target.closest("button")) return;
                    flipCard();
                });
            }
            if (flipBtn) flipBtn.addEventListener("click", flipCard);
            if (wrongBtn) wrongBtn.addEventListener("click", () => submitReview(false));
            if (rightBtn) rightBtn.addEventListener("click", () => submitReview(true));

            document.addEventListener("keydown", (ev) => {
                if (ev.target.tagName === "INPUT" || ev.target.tagName === "TEXTAREA") return;
                if (index >= deck.length) return;
                if (ev.code === "Space") {
                    ev.preventDefault();
                    flipCard();
                } else if (ev.key === "1" && !answerRow.hidden) {
                    submitReview(false);
                } else if (ev.key === "2" && !answerRow.hidden) {
                    submitReview(true);
                }
            });

            renderCard();
        }
    }
})();
