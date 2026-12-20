(() => {
  "use strict";

  document.documentElement.classList.add("atelier-js");

  const MODAL_ID = "atelier-loupe";
  let lastTrigger = null;
  let currentCode = "";
  let currentSpecimen = null;
  let copyTimer = null;

  function ensureModal() {
    let dialog = document.getElementById(MODAL_ID);
    if (dialog) return dialog;

    dialog = document.createElement("div");
    dialog.id = MODAL_ID;
    dialog.className = "atelier-loupe";
    dialog.setAttribute("role", "dialog");
    dialog.setAttribute("aria-modal", "true");
    dialog.setAttribute("aria-labelledby", "atelier-loupe-title");
    dialog.hidden = true;

    dialog.innerHTML = [
      '<div class="atelier-loupe__backdrop" data-loupe-close></div>',
      '<div class="atelier-loupe__sheet" role="document">',
      '  <div class="atelier-loupe__head">',
      '    <div>',
      '      <p class="atelier-loupe__eyebrow">Studio Specimen</p>',
      '      <h3 class="atelier-loupe__title" id="atelier-loupe-title"></h3>',
      '    </div>',
      '    <div class="atelier-loupe__head-actions">',
      '      <div class="atelier-loupe__nav" hidden>',
      '        <button type="button" class="atelier-loupe__nav-btn" data-loupe-nav="-1" aria-label="Previous specimen">&#8592;</button>',
      '        <span class="atelier-loupe__counter"></span>',
      '        <button type="button" class="atelier-loupe__nav-btn" data-loupe-nav="1" aria-label="Next specimen">&#8594;</button>',
      '      </div>',
      '      <button type="button" class="atelier-loupe__close" data-loupe-close aria-label="Close specimen preview">',
      '        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12"/></svg>',
      '      </button>',
      '    </div>',
      '  </div>',
      '  <div class="atelier-loupe__body">',
      '    <div class="atelier-loupe__stage">',
      '      <div class="atelier-loupe__mat">',
      '        <img class="atelier-loupe__img" alt="">',
      '      </div>',
      '      <p class="atelier-loupe__caption"></p>',
      '    </div>',
      '    <div class="atelier-loupe__code-panel highlight">',
      '      <div class="atelier-loupe__code-bar">',
      '        <span class="atelier-loupe__lang">python</span>',
      '        <button type="button" class="atelier-loupe__copy" data-loupe-copy>Copy recipe</button>',
      '      </div>',
      '      <pre class="atelier-loupe__pre"><code class="atelier-loupe__code"></code></pre>',
      '    </div>',
      '  </div>',
      '</div>',
    ].join("");

    document.body.appendChild(dialog);
    return dialog;
  }

  function findSpecimenTitle(container) {
    const insideHeading = container.querySelector("h3, h2, h4");
    if (insideHeading) {
      const clone = insideHeading.cloneNode(true);
      clone.querySelectorAll(".headerlink").forEach((n) => n.remove());
      return clone.textContent.trim();
    }
    let el = container.previousElementSibling;
    while (el) {
      if (/^H[2-4]$/.test(el.tagName)) {
        const clone = el.cloneNode(true);
        clone.querySelectorAll(".headerlink").forEach((n) => n.remove());
        return clone.textContent.trim();
      }
      el = el.previousElementSibling;
    }
    const img = getPrimaryImage(container);
    return (img && img.alt) || "QR Specimen";
  }

  function getPrimaryImage(container) {
    return container.querySelector("img:not(.atelier-exhibit__inset)");
  }

  function extractRecipeCode(container) {
    const codeEl = container.querySelector("pre code");
    if (!codeEl) return "";
    return codeEl.textContent.replace(/\n$/, "");
  }

  function extractHighlightedHtml(container) {
    const codeEl = container.querySelector("pre code");
    if (!codeEl) return "";
    const clone = codeEl.cloneNode(true);
    clone.querySelectorAll("a[id^='__codelineno']").forEach((a) => a.remove());
    return clone.innerHTML.replace(/\n$/, "");
  }

  function getVisibleExhibits() {
    return [...document.querySelectorAll(".atelier-exhibit")].filter((el) => {
      const group = el.closest(".atelier-exhibit-group");
      return !group || !group.hidden;
    });
  }

  function openLoupe(container, trigger) {
    const img = getPrimaryImage(container);
    if (!img) return;

    const dialog = ensureModal();
    const titleEl = dialog.querySelector(".atelier-loupe__title");
    const eyebrowEl = dialog.querySelector(".atelier-loupe__eyebrow");
    const imgEl = dialog.querySelector(".atelier-loupe__img");
    const captionEl = dialog.querySelector(".atelier-loupe__caption");
    const codePanel = dialog.querySelector(".atelier-loupe__code-panel");
    const codeEl = dialog.querySelector(".atelier-loupe__code");
    const copyBtn = dialog.querySelector(".atelier-loupe__copy");
    const navWrap = dialog.querySelector(".atelier-loupe__nav");
    const counterEl = dialog.querySelector(".atelier-loupe__counter");

    if (trigger) lastTrigger = trigger;
    currentSpecimen = container;
    currentCode = extractRecipeCode(container);

    const group = container.closest(".atelier-exhibit-group");
    const groupHeading = group ? group.querySelector("h2") : null;
    if (groupHeading) {
      const gh = groupHeading.cloneNode(true);
      gh.querySelectorAll(".headerlink").forEach((n) => n.remove());
      eyebrowEl.textContent = gh.textContent.trim();
    } else {
      eyebrowEl.textContent = "Studio Specimen";
    }

    titleEl.textContent = findSpecimenTitle(container);
    imgEl.src = img.currentSrc || img.src;
    imgEl.alt = img.alt || titleEl.textContent;
    captionEl.textContent = img.alt || "";
    captionEl.hidden = !img.alt;

    if (currentCode) {
      codePanel.hidden = false;
      const highlighted = extractHighlightedHtml(container);
      if (highlighted) {
        codeEl.innerHTML = highlighted;
      } else {
        codeEl.textContent = currentCode;
      }
      dialog.classList.remove("atelier-loupe--solo");
    } else {
      codePanel.hidden = true;
      codeEl.textContent = "";
      dialog.classList.add("atelier-loupe--solo");
    }

    // Exhibition prev/next navigation when viewing a gallery exhibit
    if (container.classList.contains("atelier-exhibit")) {
      const list = getVisibleExhibits();
      const idx = list.indexOf(container);
      if (list.length > 1 && idx !== -1) {
        navWrap.hidden = false;
        counterEl.textContent = `${idx + 1} / ${list.length}`;
      } else {
        navWrap.hidden = true;
      }
    } else {
      navWrap.hidden = true;
    }

    copyBtn.textContent = "Copy recipe";
    copyBtn.classList.remove("is-copied");

    const wasHidden = dialog.hidden;
    dialog.hidden = false;
    document.documentElement.classList.add("atelier-loupe-open");
    if (wasHidden) {
      requestAnimationFrame(() => {
        dialog.classList.add("is-open");
        const closeBtn = dialog.querySelector(".atelier-loupe__close");
        if (closeBtn) closeBtn.focus();
      });
    }
  }

  function stepLoupe(delta) {
    if (!currentSpecimen || !currentSpecimen.classList.contains("atelier-exhibit")) return;
    const list = getVisibleExhibits();
    const idx = list.indexOf(currentSpecimen);
    if (idx === -1 || list.length < 2) return;
    const next = list[(idx + delta + list.length) % list.length];
    openLoupe(next, null);
  }

  function closeLoupe() {
    const dialog = document.getElementById(MODAL_ID);
    if (!dialog || dialog.hidden) return;

    dialog.classList.remove("is-open");
    document.documentElement.classList.remove("atelier-loupe-open");

    const finish = () => {
      if (!dialog.classList.contains("is-open")) {
        dialog.hidden = true;
      }
    };
    window.setTimeout(finish, 200);

    if (lastTrigger && typeof lastTrigger.focus === "function") {
      lastTrigger.focus({ preventScroll: true });
    }
    lastTrigger = null;
    currentSpecimen = null;
  }

  async function writeClipboard(text) {
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      try {
        document.execCommand("copy");
      } finally {
        ta.remove();
      }
    }
  }

  async function copyRecipe(btn, text, idleLabel) {
    if (!text) return;
    await writeClipboard(text);
    const prev = idleLabel || btn.dataset.idleLabel || btn.textContent;
    btn.dataset.idleLabel = prev;
    btn.textContent = "Copied!";
    btn.classList.add("is-copied");
    window.clearTimeout(btn._copyTimer);
    btn._copyTimer = window.setTimeout(() => {
      btn.textContent = prev;
      btn.classList.remove("is-copied");
    }, 1700);
  }

  function setGalleryFilter(category) {
    const bar = document.querySelector(".atelier-filter");
    if (!bar) return;
    bar.querySelectorAll("[data-gallery-filter]").forEach((btn) => {
      const active = btn.dataset.galleryFilter === category;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
    });
    document.querySelectorAll(".atelier-exhibit-group").forEach((group) => {
      group.hidden = category !== "all" && group.dataset.category !== category;
    });
  }

  function ensureHashVisible() {
    if (!location.hash) return;
    const id = decodeURIComponent(location.hash.slice(1));
    const target = document.getElementById(id);
    if (!target) return;
    const group = target.closest(".atelier-exhibit-group");
    if (group && group.hidden) {
      setGalleryFilter("all");
    }
    const exhibit = target.closest(".atelier-exhibit");
    if (exhibit) {
      exhibit.classList.remove("is-targeted");
      void exhibit.offsetWidth;
      exhibit.classList.add("is-targeted");
    }
  }

  document.addEventListener("click", (event) => {
    const target = event.target;
    if (!(target instanceof Element)) return;

    if (target.closest("[data-loupe-close]")) {
      event.preventDefault();
      closeLoupe();
      return;
    }

    const navBtn = target.closest("[data-loupe-nav]");
    if (navBtn) {
      event.preventDefault();
      stepLoupe(Number(navBtn.dataset.loupeNav) || 0);
      return;
    }

    const copyBtn = target.closest("[data-loupe-copy]");
    if (copyBtn) {
      event.preventDefault();
      copyRecipe(copyBtn, currentCode, "Copy recipe");
      return;
    }

    const filterBtn = target.closest("[data-gallery-filter]");
    if (filterBtn) {
      event.preventDefault();
      setGalleryFilter(filterBtn.dataset.galleryFilter || "all");
      return;
    }

    const cardCopy = target.closest("[data-exhibit-copy]");
    if (cardCopy) {
      event.preventDefault();
      const exhibit = cardCopy.closest(".atelier-exhibit");
      if (exhibit) copyRecipe(cardCopy, extractRecipeCode(exhibit));
      return;
    }

    const cardInspect = target.closest("[data-exhibit-inspect]");
    if (cardInspect) {
      event.preventDefault();
      const exhibit = cardInspect.closest(".atelier-exhibit");
      if (exhibit) openLoupe(exhibit, cardInspect);
      return;
    }

    const exhibitStage = target.closest(".atelier-exhibit__stage");
    if (exhibitStage) {
      const exhibit = exhibitStage.closest(".atelier-exhibit");
      if (exhibit) {
        event.preventDefault();
        openLoupe(exhibit, exhibitStage);
        return;
      }
    }

    const recipeImg = target.closest(".qr-recipe img");
    if (recipeImg && !recipeImg.closest("a")) {
      const recipe = recipeImg.closest(".qr-recipe");
      if (recipe) {
        event.preventDefault();
        openLoupe(recipe, recipeImg);
      }
    }
  });

  document.addEventListener("keydown", (event) => {
    const dialog = document.getElementById(MODAL_ID);
    const modalOpen = dialog && !dialog.hidden;

    if (event.key === "Escape" && modalOpen) {
      event.preventDefault();
      closeLoupe();
      return;
    }

    if (modalOpen && (event.key === "ArrowLeft" || event.key === "ArrowRight")) {
      event.preventDefault();
      stepLoupe(event.key === "ArrowRight" ? 1 : -1);
      return;
    }

    if (
      (event.key === "Enter" || event.key === " ") &&
      event.target instanceof Element
    ) {
      const stage = event.target.closest(".atelier-exhibit__stage");
      if (stage) {
        const exhibit = stage.closest(".atelier-exhibit");
        if (exhibit) {
          event.preventDefault();
          openLoupe(exhibit, stage);
          return;
        }
      }
      const recipeImg = event.target.closest(".qr-recipe img");
      if (recipeImg && !recipeImg.closest("a")) {
        const recipe = recipeImg.closest(".qr-recipe");
        if (recipe) {
          event.preventDefault();
          openLoupe(recipe, recipeImg);
        }
      }
    }
  });

  window.addEventListener("hashchange", ensureHashVisible);

  function enhanceSpecimens() {
    document.querySelectorAll(".qr-recipe img").forEach((img) => {
      if (img.closest("a") || img.dataset.loupeBound) return;
      img.dataset.loupeBound = "1";
      img.setAttribute("role", "button");
      img.setAttribute("tabindex", "0");
      img.setAttribute("title", "Click to inspect specimen & recipe");
    });

    document.querySelectorAll(".atelier-exhibit__stage").forEach((stage) => {
      if (stage.dataset.loupeBound) return;
      stage.dataset.loupeBound = "1";
      stage.setAttribute("role", "button");
      stage.setAttribute("tabindex", "0");
      stage.setAttribute("title", "Click to inspect specimen & recipe");
    });

    ensureHashVisible();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", enhanceSpecimens);
  } else {
    enhanceSpecimens();
  }

  if (typeof MutationObserver !== "undefined") {
    const observer = new MutationObserver(() => enhanceSpecimens());
    observer.observe(document.documentElement, {
      childList: true,
      subtree: true,
    });
  }
})();
