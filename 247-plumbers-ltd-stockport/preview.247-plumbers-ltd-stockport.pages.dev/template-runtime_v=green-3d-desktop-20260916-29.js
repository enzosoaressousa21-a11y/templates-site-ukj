(() => {
  "use strict";

  const data = window.LEAD_DATA || {};
  const business = data.business || {};
  const theme = data.theme || {};
  const $ = (selector, scope = document) => scope.querySelector(selector);
  const $$ = (selector, scope = document) => [...scope.querySelectorAll(selector)];
  const byId = (id) => $(`[data-id="${id}"]`);
  const setText = (selector, value, scope = document) => {
    const node = $(selector, scope);
    if (node && value) node.textContent = value;
  };
  const phoneUrl = business.phoneHref ? `tel:${business.phoneHref}` : "#contact";

  function applyTheme() {
    const root = document.documentElement.style;
    root.setProperty("--lead-primary", theme.primary || "#0011ff");
    root.setProperty("--lead-primary-strong", theme.primaryStrong || theme.primary || "#0011ff");
    root.setProperty("--lead-accent", theme.accent || "#00aaff");
    root.setProperty("--lead-dark", theme.dark || "#000766");
    root.setProperty("--e-global-color-primary", theme.primary || "#0011ff");
    root.setProperty("--e-global-color-accent", theme.accent || theme.primary || "#0011ff");
    document.body.classList.add("plumber-lead-template");
    const hero = byId("fc30b50");
    if (hero && theme.heroImage) {
      hero.style.setProperty("--lead-hero-image", `url("${theme.heroImage}")`, "important");
      hero.style.removeProperty("background-image");
    }
  }

  function applyIdentity() {
    document.documentElement.lang = (data.locale || "en").split("-")[0];
    document.title = `${business.name || "Local plumber"} | ${business.city || "Plumbing services"}`;
    $$('img[data-slot="brand-logo"], img[src*="lead-logo-placeholder"]').forEach((image) => {
      image.removeAttribute("srcset");
      image.removeAttribute("sizes");
      if (business.logo) {
        image.src = business.logo;
        image.alt = `${business.name} logo`;
        return;
      }
      const wordmark = document.createElement("strong");
      wordmark.className = "lead-wordmark";
      wordmark.textContent = business.name || "Local plumbing business";
      image.replaceWith(wordmark);
    });
    $$('a[href^="tel:"]').forEach((link) => { link.href = phoneUrl; });
    $$('a[href*="wa.me"]').forEach((link) => { link.href = phoneUrl; });
    $$('a[href^="mailto:"], a[href*="email-protection"]').forEach((link) => {
      link.href = business.email ? `mailto:${business.email}` : "#contact";
    });
    const ctaLabel = data.contact?.button || "Request a free estimate";
    $$(".elementor-button-text").forEach((node) => { node.textContent = ctaLabel; });
    const copyright = $('.elementor-image-box-description', byId("5d8b8c6"));
    if (copyright) copyright.textContent = `Copyright © ${new Date().getFullYear()} | ${business.name || "Local plumbing business"}`;

    $$('[data-id="0a65721"] .elementor-icon-list-text, [data-id="4ccd6e1"] .elementor-icon-list-text').forEach((node) => {
      const value = node.textContent.trim();
      if (/local plumbing business/i.test(value)) node.textContent = business.name || value;
      else if (/^[+0-9()\s-]{7,}$/.test(value)) node.textContent = business.phone || value;
      else if (value.includes("@")) node.textContent = business.email || value;
    });
    if (copyright) copyright.setAttribute("translate", "no");
    $$('[data-id="0a65721"] .elementor-icon-list-text, [data-id="4ccd6e1"] .elementor-icon-list-text').forEach((node) => node.setAttribute("translate", "no"));
    $$('a[href*="privacy-policy"], a[href*="terms-of-use"]').forEach((link) => {
      link.href = /privacy/i.test(link.textContent || link.href) ? "privacy-policy.html" : "terms-of-use.html";
    });

    applySocialLinks();
  }

  function applyNavigation() {
    const portuguese = String(data.locale || "").toLowerCase().startsWith("pt");
    const labels = portuguese
      ? { about: "Sobre nós", services: "Serviços", reviews: "Avaliações", contact: "Contato" }
      : { about: "About", services: "Services", reviews: "Reviews", contact: "Contact" };
    Object.entries(labels).forEach(([key, label]) => {
      $$(`a[href="#${key === "reviews" ? "review" : key}"]`).forEach((link) => { link.textContent = label; });
    });
  }

  function makeMobileNavigationInteractive() {
    const root = byId("5c33cc5");
    if (!root) return;
    const toggle = $(".elementor-menu-toggle", root);
    const dropdown = $(".elementor-nav-menu--dropdown", root);
    if (!toggle || !dropdown) return;

    const links = $$("a", dropdown);
    const setOpen = (open) => {
      root.classList.toggle("lead-menu-open", open);
      toggle.setAttribute("aria-expanded", String(open));
      dropdown.setAttribute("aria-hidden", String(!open));
      links.forEach((link) => link.setAttribute("tabindex", open ? "0" : "-1"));
    };

    setOpen(false);
    const toggleMenu = (event) => {
      event.preventDefault();
      event.stopImmediatePropagation();
      setOpen(!root.classList.contains("lead-menu-open"));
    };

    toggle.addEventListener("click", toggleMenu, true);
    toggle.addEventListener("keydown", (event) => {
      if (!["Enter", " "].includes(event.key)) return;
      toggleMenu(event);
    }, true);
    links.forEach((link) => link.addEventListener("click", () => setOpen(false)));
    document.addEventListener("click", (event) => {
      if (!root.contains(event.target)) setOpen(false);
    });
  }

  function applySocialLinks() {
    const socials = business.socials || [];
    const match = (platform) => socials.find((url) => String(url).toLowerCase().includes(platform));
    $$('.elementor-social-icons-wrapper').forEach((wrapper) => {
      $$('.elementor-grid-item', wrapper).forEach((item) => {
        const link = $('a', item);
        if (!link) return;
        const classes = `${link.className} ${link.getAttribute("aria-label") || ""}`.toLowerCase();
        if (classes.includes("phone")) {
          link.href = phoneUrl;
          item.hidden = !business.phoneHref;
          return;
        }
        if (classes.includes("mail") || classes.includes("email")) {
          link.href = business.email ? `mailto:${business.email}` : "#contact";
          item.hidden = !business.email;
          return;
        }
        const platform = ["instagram", "facebook", "linkedin", "youtube", "tiktok", "x-twitter", "twitter"].find((name) => classes.includes(name));
        const url = platform ? match(platform.replace("x-", "")) : "";
        if (url) link.href = url;
        item.hidden = !url;
      });
    });

    const instagramUrl = match("instagram");
    if (!instagramUrl) return;
  }

  function setList(id, values) {
    const nodes = $$(`.elementor-icon-list-text`, byId(id));
    nodes.forEach((node, index) => {
      if (values[index]) node.textContent = values[index];
      else node.closest("li")?.setAttribute("hidden", "");
    });
  }

  function applyHero() {
    const hero = data.hero || {};
    setText("h2", hero.title, byId("73d5550"));
    setList("3e1801a", [hero.tagline, hero.body]);
    setList("6f05108", hero.points || []);
    setList("fcd093a", [hero.closing]);
    setList("6a5a714", [hero.tagline, hero.body, ...(hero.points || []), hero.closing]);

    const rail = byId("7e14068");
    if (!rail) return;
    applySocialLinks();
  }

  function applyServices() {
    const intro = data.servicesIntro || {};
    const introWidget = byId("adbcbf3");
    setText("h2", intro.title, introWidget);
    const description = $(".elementor-cta__description", introWidget);
    if (description) {
      description.textContent = intro.text || "";
      const strong = document.createElement("strong");
      strong.textContent = " Drainage services:";
      description.append(document.createElement("br"), document.createElement("br"), strong);
    }
    const ids = ["f0c1250", "c64d2da", "084792e", "e034eaf", "4792e70"];
    ids.forEach((id) => { const card = byId(id); if (card) card.hidden = true; });

    const section = byId("447cf86");
    if (!section || !introWidget) return;
    let grid = $(".lead-service-grid", section);
    if (!grid) {
      grid = document.createElement("div");
      grid.className = "lead-service-grid";
      introWidget.insertAdjacentElement("afterend", grid);
    }
    grid.innerHTML = (data.services || []).map((service) => `
      <article class="lead-service-card">
        <img loading="lazy" src="${escapeHtml(service.image || "")}" alt="${escapeHtml(service.title || "Drainage service")}">
        <div class="lead-service-card-copy">
          <h3>${escapeHtml(service.title || "Drainage service")}</h3>
          <p>${escapeHtml(service.text || "")}</p>
        </div>
      </article>`).join("") + `
      <a class="lead-service-call" href="tel:${escapeHtml(business.phoneHref || "")}">${escapeHtml(data.contact?.button || "Request a free estimate")}</a>`;
  }

  function applyReasons() {
    setText("h2", `What makes ${business.name || "this local team"} different?`, byId("6fa9203"));
    const ids = ["ce85b86", "39d63b8", "48a3dd9", "29d416c", "16c2960"];
    const reasonIcons = ids.map((id) => $(".elementor-icon-box-icon", byId(id))?.innerHTML || "");
    ids.forEach((id, index) => {
      const card = byId(id);
      const reason = (data.reasons || [])[index];
      if (!card || !reason) return;
      setText(".elementor-icon-box-title span", reason.title, card);
      const text = reason.title === "Clear and direct contact"
        ? "Call or email the business using the verified public contact details shown below."
        : reason.text;
      setText(".elementor-icon-box-description", text, card);
    });

    const section = byId("94fd70b");
    if (!section) return;
    ids.forEach((id) => { const card = byId(id); if (card) card.hidden = true; });
    const originalButton = byId("b46515b");
    if (originalButton) originalButton.hidden = true;
    let grid = $(".lead-reasons-grid", section);
    if (!grid) {
      grid = document.createElement("div");
      grid.className = "lead-reasons-grid";
      section.append(grid);
    }
    grid.innerHTML = (data.reasons || []).map((reason, index) => `<article class="lead-reason-card"><span class="lead-reason-icon" aria-hidden="true">${reasonIcons[index] || ""}</span><span class="lead-reason-index">0${index + 1}</span><h3>${escapeHtml(reason.title || "Local plumbing support")}</h3><p>${escapeHtml(reason.text || "")}</p></article>`).join("");
    let cta = $(".lead-reasons-cta", section);
    if (!cta) {
      cta = document.createElement("a");
      cta.className = "lead-reasons-cta";
      cta.href = phoneUrl;
      grid.insertAdjacentElement("afterend", cta);
    }
    cta.textContent = data.contact?.button || "Request a free estimate";
  }

  function applyAbout() {
    const about = data.about || {};
    setText("h2", about.title, byId("74a9dba"));
    const desktop = byId("3e23cc1");
    if (desktop) {
      const icons = ["⌂", "▦", "⚒", "⌂"];
      const items = (about.audiences || []).map((item, index) => `<li><span class="lead-about-icon" aria-hidden="true">${icons[index % icons.length]}</span><span>${escapeHtml(item)}</span></li>`).join("");
      desktop.classList.remove("elementor-hidden-tablet", "elementor-hidden-mobile");
      desktop.innerHTML = `<div class="lead-about-copy"><h2>${escapeHtml(about.title || "About the local team")}</h2><p class="lead-about-intro">${escapeHtml(about.lead || "")}</p><p class="lead-about-body">${escapeHtml(about.body || "")}</p><h3>Local support around ${escapeHtml(business.city || "the surrounding area")}</h3><ul>${items}</ul><p class="lead-about-close">${escapeHtml(about.closing || "Contact the team directly to discuss the work required.")}</p></div>`;
    }
    const originalTitle = byId("74a9dba");
    if (originalTitle) originalTitle.hidden = true;
    ["b509445", "9464e0a", "0542347", "ed3bfda", "aa75401"].forEach((id) => {
      const node = byId(id);
      if (node) node.hidden = true;
    });
    const section = byId("0b46388");
    if (section && about.image) {
      section.style.setProperty("--lead-about-image", `url("${about.image}")`, "important");
      section.style.removeProperty("background-image");
    }
  }

  function applyReviews() {
    setText("h2", data.reviewsTitle, byId("9041581"));
    const reviews = data.reviews || [];
    const host = $(".elementor-shortcode", byId("23289e5"));
    const reviewsUrl = business.reviewsUrl || business.mapsUrl || "#review";
    if (host) host.innerHTML = `<div class="lead-review-panel">
      <div class="lead-review-summary">
        <div><span class="lead-review-kicker"><b aria-hidden="true">G</b> Google rating</span><strong><em>${escapeHtml(business.rating || "4.9")}</em><span aria-hidden="true">★★★★★</span></strong><small>Based on ${escapeHtml(business.reviewCount || reviews.length)} public Google reviews</small></div>
        <a href="${escapeHtml(reviewsUrl)}" target="_blank" rel="noopener">Read our ${escapeHtml(business.reviewCount || reviews.length)} reviews</a>
      </div>
      <div class="lead-review-grid">${reviews.slice(0, 3).map((review) => `<article class="lead-review-card"><div class="lead-review-head"><span class="lead-review-avatar">${escapeHtml((review.name || "C").slice(0, 1))}</span><div><strong>${escapeHtml(review.name || "Customer")}</strong><small>${escapeHtml(review.when || "Public Google review")}</small></div><span class="lead-google" aria-label="Google review">G</span></div><div class="lead-review-stars" aria-label="${Number(review.rating || 5)} out of 5 stars">★★★★★</div><p>${escapeHtml(review.text || "")}</p></article>`).join("")}</div>
      <div class="lead-trust-badges" aria-label="Business trust badges">
        <a class="lead-google-review-badge" href="${escapeHtml(reviewsUrl)}" target="_blank" rel="noopener" aria-label="Read our Google reviews"><span>G</span><strong>Google<br>Reviews</strong></a>
        <div class="lead-trust-badge"><img src="images/badges/trusted-trader.png" alt="Trusted Trader Derbyshire County Council"></div>
        <div class="lead-trust-badge lead-gas-safe-badge"><img src="images/badges/gas-safe-register.png" alt="Gas Safe Register"></div>
      </div>
    </div>`;
    setList("b7d38f7", [`${business.rating || "Publicly"} rated from ${business.reviewCount || reviews.length} public reviews.`]);
  }

  function escapeHtml(value) {
    const node = document.createElement("div");
    node.textContent = String(value ?? "");
    return node.innerHTML;
  }

  function applyAreas() {
    const areas = data.areas || [];
    const root = byId("5cb10d4");
    if (!root) return;
    const address = [business.address, business.city, business.postcode].filter(Boolean).join(", ");
    const mapUrl = business.mapsUrl || `https://www.google.com/maps?q=${encodeURIComponent(address)}`;
    const tiles = [10624, 10625, 10626].flatMap((y) => [16208, 16209, 16210].map((x) => `https://tile.openstreetmap.org/15/${x}/${y}.png`));
    root.innerHTML = `<section class="lead-local-map" aria-label="Location and service area">
      <div class="lead-local-map-copy">
        <span class="lead-local-map-eyebrow">LOCAL TO</span>
        <h2>High Peak & nearby areas</h2>
        <p>Based at ${escapeHtml(business.address || "our local office")}, with drainage support across the surrounding area.</p>
        <a href="${escapeHtml(mapUrl)}" target="_blank" rel="noopener">Get directions</a>
      </div>
      <a class="lead-local-map-frame lead-local-map-tiles" href="${escapeHtml(mapUrl)}" target="_blank" rel="noopener" aria-label="Open location in Google Maps">${tiles.map((src) => `<img src="${src}" alt="" loading="eager">`).join("")}<span class="lead-local-map-pin" aria-hidden="true">●</span><small>© OpenStreetMap</small></a>
      <div class="lead-local-map-areas">${areas.map((area) => `<span>${escapeHtml(area)}</span>`).join("")}</div>
    </section>`;
  }

  function applyFaq() {
    const items = $$(".elementor-toggle-item", byId("d97eb03"));
    (data.faq || []).forEach((faq, index) => {
      const item = items[index];
      if (!item) return;
      setText(".elementor-toggle-title", faq.question, item);
      const content = $(".elementor-tab-content", item);
      if (content) content.textContent = faq.answer;
    });
    items.slice((data.faq || []).length).forEach((item) => { item.hidden = true; });
  }

  function makeFaqInteractive() {
    const root = byId("d97eb03");
    if (!root) return;
    const items = $$(".elementor-toggle-item", root);
    const setOpen = (item, shouldOpen) => {
      const title = $(".elementor-tab-title", item);
      const content = $(".elementor-tab-content", item);
      if (!title || !content) return;
      title.classList.toggle("elementor-active", shouldOpen);
      title.setAttribute("aria-expanded", String(shouldOpen));
      content.style.display = shouldOpen ? "block" : "none";
    };
    items.forEach((item) => {
      const title = $(".elementor-tab-title", item);
      if (!title) return;
      title.setAttribute("tabindex", "0");
      setOpen(item, false);
    });
    const toggle = (title) => {
      const item = title.closest(".elementor-toggle-item");
      const isOpen = title.classList.contains("elementor-active");
      items.forEach((other) => setOpen(other, other === item && !isOpen));
    };
    root.addEventListener("click", (event) => {
      const title = event.target.closest(".elementor-tab-title");
      if (!title || !root.contains(title)) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      toggle(title);
    }, true);
    root.addEventListener("keydown", (event) => {
      if (!["Enter", " "].includes(event.key)) return;
      const title = event.target.closest(".elementor-tab-title");
      if (!title || !root.contains(title)) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      toggle(title);
    }, true);
  }

  function applyContact() {
    const contact = data.contact || {};
    setList("57a9299", [contact.eyebrow]);
    setText("h2", contact.title, byId("7fe99bf"));
    setText(".elementor-cta__description", contact.text, byId("7fe99bf"));
    const section = byId("cc97a01");
    if (section && data.contactImage) {
      section.style.setProperty("--lead-contact-image", `url("${data.contactImage}")`, "important");
      section.style.removeProperty("background-image");
    }
  }

  function removeOriginalIntegrations() {
    $$('script[src*="challenge-platform"], iframe[height="1"][width="1"]').forEach((node) => node.remove());
  }

  applyTheme();
  applyIdentity();
  applyNavigation();
  makeMobileNavigationInteractive();
  applyHero();
  applyServices();
  applyReasons();
  applyAbout();
  applyReviews();
  applyAreas();
  applyFaq();
  makeFaqInteractive();
  applyContact();
  removeOriginalIntegrations();
})();
