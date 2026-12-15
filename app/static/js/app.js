/* ============================================================================
   Çok Dilli Sözlük — Lightweight Vanilla JavaScript Module
   Features:
   1. Adwaita Light / Dark Theme persistence
   2. Live Smart Search Autocomplete (A -> B source/target language + alt spellings)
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
       2. Live Search Autocomplete, A <-> B Swap, & Clear Button
       ------------------------------------------------------------------------ */
    document.querySelectorAll("[data-lang-swap]").forEach((swapBtn) => {
        swapBtn.addEventListener("click", () => {
            const form = swapBtn.closest("form");
            if (!form) return;
            const src = form.querySelector("[data-source-lang]");
            const tgt = form.querySelector("[data-target-lang]");
            if (!src || !tgt) return;
            if (src.value) {
                const prevSrc = src.value;
                src.value = tgt.value;
                tgt.value = prevSrc;
                const qInput = form.querySelector("[data-search-input]");
                if (qInput && qInput.value.trim()) {
                    form.submit();
                }
            }
        });
    });

    document.querySelectorAll("[data-search-widget]").forEach((widget) => {
        const form = widget.closest("form");
        const input = widget.querySelector("[data-search-input]");
        const clearBtn = widget.querySelector("[data-search-clear]");
        const dropdown = widget.querySelector("[data-autocomplete-box]");
        const sourceSelect = form ? form.querySelector("[data-source-lang]") : null;
        const targetSelect = form ? form.querySelector("[data-target-lang]") : null;

        if (!input || !dropdown) return;

        let debounceTimer = null;

        function toggleClear() {
            if (clearBtn) {
                clearBtn.hidden = !input.value.trim();
            }
        }
        toggleClear();

        if (clearBtn) {
            clearBtn.addEventListener("click", () => {
                input.value = "";
                toggleClear();
                dropdown.hidden = true;
                input.focus();
            });
        }

        async function runAutocomplete() {
            const q = input.value.trim();
            if (!q) {
                dropdown.hidden = true;
                dropdown.innerHTML = "";
                return;
            }
            try {
                const srcVal = sourceSelect && sourceSelect.value ? `&dil_id=${encodeURIComponent(sourceSelect.value)}` : "";
                const tgtVal = targetSelect && targetSelect.value ? `&hedef_dil_id=${encodeURIComponent(targetSelect.value)}` : "";
                const resp = await fetch(`/api/search/autocomplete?q=${encodeURIComponent(q)}${srcVal}${tgtVal}`);
                const data = await resp.json();
                if (!data.ok || !data.items || data.items.length === 0) {
                    dropdown.hidden = true;
                    dropdown.innerHTML = "";
                    return;
                }
                const hedefQuery = data.hedef_dil_id ? `?hedef_dil_id=${encodeURIComponent(data.hedef_dil_id)}` : "";
                dropdown.innerHTML = data.items
                    .map((item) => {
                        const altTag = item.eslesen_yazim
                            ? `<span class="badge badge-amber">${escapeHtml(item.eslesen_yazim)}${item.eslesen_bolge ? " · " + escapeHtml(item.eslesen_bolge) : ""}</span>`
                            : "";
                        const posTag = item.ilk_tur_adi
                            ? `<span class="badge">${escapeHtml(item.ilk_tur_adi)}</span>`
                            : "";
                        const trTag = item.hedef_ceviriler && item.hedef_ceviriler.length
                            ? `<span class="badge badge-green">${escapeHtml(item.hedef_ceviriler.slice(0, 2).join(", "))}</span>`
                            : "";
                        return `
                            <a class="autocomplete-item" href="/kelime/${encodeURIComponent(item.kelime_id)}${hedefQuery}">
                                <div class="ac-word-line">
                                    <span class="ac-word">${escapeHtml(item.kelime_metni)}</span>
                                    ${item.okunus_ipa ? `<span class="badge badge-ipa">${escapeHtml(item.okunus_ipa)}</span>` : ""}
                                    <span class="badge badge-blue">${escapeHtml(item.dil_adi)} (${escapeHtml(item.dil_kodu)})</span>
                                    ${posTag}
                                    ${altTag}
                                    ${trTag}
                                </div>
                                <span class="ac-summary">${escapeHtml(item.ilk_anlam)}</span>
                            </a>
                        `;
                    })
                    .join("");
                dropdown.hidden = false;
            } catch (_) {
                dropdown.hidden = true;
            }
        }

        input.addEventListener("input", () => {
            toggleClear();
            clearTimeout(debounceTimer);
            debounceTimer = setTimeout(runAutocomplete, 160);
        });

        if (targetSelect) {
            targetSelect.addEventListener("change", () => {
                if (input.value.trim()) {
                    if (window.location.pathname === "/ara") {
                        form.submit();
                    } else {
                        runAutocomplete();
                    }
                }
            });
        }

        document.addEventListener("click", (ev) => {
            if (!widget.contains(ev.target)) {
                dropdown.hidden = true;
            }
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
