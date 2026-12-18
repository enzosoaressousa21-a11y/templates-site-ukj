#!/usr/bin/env python3
"""
487 Digital — gerador das previas de exterior cleaning (UK0002-UK0030).

Codigo proprio, escrito do zero. Nao reutiliza nenhum arquivo/codigo do
template antigo: apenas a ordem de secoes descrita no inventario inspirou
a composicao. Sem WordPress/Elementor, sem scripts externos.

Uso:
    python3 generate.py                # gera as 29 empresas
    python3 generate.py --only UK0002  # piloto de uma empresa

Fontes (relativas a ~/workspace/487-digital/):
    dados/leads_completos.json
    assets-drive/logos/UKxxxx.png
    assets-drive/heros/UKxxxx-desktop.webp / UKxxxx-mobile.webp

Saida: build/exterior-cleaning/<slug>/index.html + config.json,
       build/exterior-cleaning/_shared/site.css|site.js,
       privacy.html, terms.html, index.html (listagem interna),
       build/robots.txt e build/RELATORIO-BUILD.md.

IMPORTANTE (GitHub texto-only): logo e heros vao EMBUTIDOS como data URI
WebP otimizados dentro de cada index.html, porque o conector GitHub so
aceita texto UTF-8. Ver README em build/exterior-cleaning/.
"""
import argparse, base64, hashlib, html, io, json, re, sys, time
import urllib.parse, urllib.request
from datetime import date
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]          # ~/workspace/487-digital
BUILD = ROOT / "build"
OUT = BUILD / "exterior-cleaning"
DATA = ROOT / "dados" / "leads_completos.json"
LOGOS = ROOT / "assets-drive" / "logos"
HEROS = ROOT / "assets-drive" / "heros"
GEO_CACHE = Path(__file__).resolve().parent / "geocode-cache.json"

# Enderecos que NAO devem ser exibidos (suspeito ou divergente da cidade).
HIDE_ADDRESS = {"UK0030"}                    # "0 Car Bank St" — numero 0, suspeito
CITY_ONLY = {"UK0009", "UK0018", "UK0029"}   # cidade da ficha x endereco divergem

SLUG_OVERRIDES = {
    "UK0002": "freshstart-jetwashing", "UK0003": "365-pressure-washing",
    "UK0004": "handy-chick-cleaning", "UK0005": "starfish-exterior-cleaning",
    "UK0006": "edinburgh-power-clean", "UK0007": "pressure-plus",
    "UK0008": "dr-notts-pressure-washing", "UK0009": "skoosh",
    "UK0010": "splash-bros-pressure-washing", "UK0011": "coastal-clean-ne",
    "UK0012": "djh-pressure-washing", "UK0013": "cleanrite-high-pressure-cleaning",
    "UK0014": "clarkeys-cleaning", "UK0015": "pressure-washing-goole",
    "UK0016": "mdl-pressure-washing", "UK0017": "keswick-pressure-washing",
    "UK0018": "stoke-roofing-driveway-cleans", "UK0019": "bl-pressure-washing",
    "UK0020": "ultrawash-aberdeen", "UK0021": "denzel-washington-power-washing",
    "UK0022": "ldh-external-cleaning", "UK0023": "smith-and-son-gardening",
    "UK0024": "gph-exterior-cleaning", "UK0025": "south-east-pressure-washing",
    "UK0026": "flawless-cleaning-solutions", "UK0027": "washopia-external-cleaning",
    "UK0028": "dowlings-jet-washing", "UK0029": "mjays-cleaning-services",
    "UK0030": "jh-gardening-pressure-washing",
}

# Paletas derivadas das cores dominantes da logo (apendice do
# INVENTARIO-DRIVE.md), refinadas: primary vibrante + dark.
# O gerador escurece o primary ate contraste >= 4.5:1 com texto branco.
PALETTES = {  # code: (primary, accent, dark)
    "UK0002": ("#0e9f83", "#17c3a5", "#0b2e2a"), "UK0003": ("#e64a08", "#1d8fe0", "#101a3a"),
    "UK0004": ("#d6336c", "#f06595", "#14142e"), "UK0005": ("#e64a08", "#f58220", "#262626"),
    "UK0006": ("#0284c7", "#38bdf8", "#0c1a33"), "UK0007": ("#0891b2", "#22d3ee", "#0b2b33"),
    "UK0008": ("#b45309", "#d97706", "#1c1917"), "UK0009": ("#059669", "#10d090", "#0b2b33"),
    "UK0010": ("#65a30d", "#a3e635", "#101a33"), "UK0011": ("#0284c7", "#38bdf8", "#101a4d"),
    "UK0012": ("#dc2626", "#f87171", "#1e1033"), "UK0013": ("#b91c1c", "#ef4444", "#171717"),
    "UK0014": ("#2f9e44", "#51cf66", "#0f2e1a"), "UK0015": ("#0284c7", "#38bdf8", "#1f2937"),
    "UK0016": ("#2563eb", "#60a5fa", "#101a33"), "UK0017": ("#2f9e44", "#51cf66", "#12291a"),
    "UK0018": ("#c2410c", "#f97316", "#102a43"), "UK0019": ("#2563eb", "#60a5fa", "#101a4d"),
    "UK0020": ("#ea580c", "#fb923c", "#101a4d"), "UK0021": ("#b58900", "#f0d010", "#171717"),
    "UK0022": ("#1d4ed8", "#3b82f6", "#0f2a5c"), "UK0023": ("#4d7c0f", "#84cc16", "#1a2e12"),
    "UK0024": ("#c2410c", "#f97316", "#1c1917"), "UK0025": ("#c2410c", "#fb923c", "#102a43"),
    "UK0026": ("#0891b2", "#22d3ee", "#101a33"), "UK0027": ("#2563eb", "#60a5fa", "#102a43"),
    "UK0028": ("#65a30d", "#a3e635", "#262b12"), "UK0029": ("#0d9488", "#2dd4bf", "#101a4d"),
    "UK0030": ("#3f9e2c", "#65c74d", "#12291a"),
}

SERVICE_COPY = {
    "pressure washing": "High-pressure cleaning for hard outdoor surfaces, lifting built-up dirt, algae and grime.",
    "jet washing": "Jet washing for driveways, paths and paved areas that need a thorough clean.",
    "driveway cleaning": "Driveways cleaned to refresh kerb appeal and shift everyday staining and growth.",
    "patio cleaning": "Patios and paved areas washed down to bring back a clean, even finish.",
    "decking": "Decking cleaned to remove slippery build-up and revive the surface underfoot.",
    "gutter cleaning": "Gutters cleared and cleaned so rainwater can flow away as it should.",
    "exterior cleaning": "Exterior cleaning for the outside areas around your home or premises.",
    "window cleaning": "Window cleaning for a clearer, brighter finish.",
    "roof cleaning": "Roof cleaning to remove moss and build-up from roof surfaces.",
    "block paving": "Block paving cleaned to lift weeds, moss and ingrained dirt from the joints.",
    "sealing": "Sealing to help protect cleaned surfaces and keep them looking better for longer.",
    "graffiti removal": "Graffiti removal to restore walls and hard surfaces.",
    "soft wash": "A gentler soft-wash clean for more delicate exterior surfaces.",
}

# Icones SVG proprios (stroke, 24x24), um por tipo de servico.
ICONS = {
    "pressure washing": '<path d="M4 20l6-6"/><path d="M13 4l7 7-3 3-7-7z"/><path d="M17 3l4 4M20 10l1.5 1.5M14 2l1 2"/>',
    "jet washing": '<path d="M4 20l6-6"/><path d="M13 4l7 7-3 3-7-7z"/><path d="M18 2v3M21 6h-3M15 2l1.5 2.5"/>',
    "driveway cleaning": '<path d="M6 21L10 3M18 21L14 3"/><path d="M12 18v-2M12 13v-2M12 8V6"/>',
    "patio cleaning": '<rect x="3" y="4" width="18" height="16" rx="1"/><path d="M3 12h18M12 4v8M7.5 12v8M16.5 12v8"/>',
    "decking": '<path d="M3 7h18M3 12h18M3 17h18"/><path d="M7 7v10M17 7v10"/>',
    "gutter cleaning": '<path d="M3 10l9-6 9 6"/><path d="M5 10v9h14v-9"/><path d="M19 10v6a2 2 0 0 1-2 2"/>',
    "exterior cleaning": '<path d="M3 11l9-7 9 7"/><path d="M5 10v10h14V10"/><path d="M10 20v-5h4v5"/>',
    "window cleaning": '<rect x="4" y="3" width="16" height="18" rx="1"/><path d="M12 3v18M4 12h16"/>',
    "roof cleaning": '<path d="M2 13L12 4l10 9"/><path d="M5 11v8h14v-8"/><path d="M8 8l2 2M14 6l2 2"/>',
    "block paving": '<rect x="3" y="5" width="18" height="14" rx="1"/><path d="M3 12h18M9 5v7M15 12v7"/>',
    "sealing": '<path d="M12 3l7 3v5c0 5-3.5 8.5-7 10-3.5-1.5-7-5-7-10V6z"/><path d="M9 12l2 2 4-4"/>',
    "graffiti removal": '<rect x="8" y="8" width="8" height="13" rx="1"/><path d="M10 8V5h4v3M12 5V3"/><path d="M18 4l1-1M19 7h2M18 10l1 1"/>',
    "soft wash": '<path d="M12 3c3 4 6 7.5 6 11a6 6 0 1 1-12 0c0-3.5 3-7 6-11z"/><path d="M9.5 14a2.5 2.5 0 0 0 2.5 2.5"/>',
    "_default": '<circle cx="12" cy="12" r="9"/><path d="M8.5 12.5l2.5 2.5 4.5-5"/>',
}
CHECK = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 12.5l5 5L20 6.5"/></svg>'
PHONE_ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 4h4l2 5-2.5 1.5a12 12 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2z"/></svg>'
STAR = '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 2.5l2.9 6 6.6.9-4.8 4.6 1.2 6.5L12 17.4l-5.9 3.1 1.2-6.5L2.5 9.4l6.6-.9z"/></svg>'

SITE_CSS = r"""
:root{--primary:#0e7a63;--accent:#17c3a5;--dark:#0b2e2a;--tint:#eef6f4;
--ink:#17201e;--muted:#52615d;--line:#e2eae7;--radius:20px;
--shadow:0 18px 45px rgba(10,30,28,.14);--shadow-sm:0 6px 22px rgba(10,30,28,.08)}
*{box-sizing:border-box;margin:0;padding:0}
html{scroll-behavior:smooth}
body{font-family:"Avenir Next","Segoe UI",system-ui,-apple-system,Roboto,"Helvetica Neue",Arial,sans-serif;
color:var(--ink);background:#fff;line-height:1.6;-webkit-font-smoothing:antialiased}
img{max-width:100%;display:block}
a{color:var(--primary)}
.wrap{max-width:1180px;margin:0 auto;padding:0 22px}
.skip{position:absolute;left:-9999px;top:0;background:var(--dark);color:#fff;padding:10px 16px;z-index:99}
.skip:focus{left:10px;top:10px}
:focus-visible{outline:3px solid var(--accent);outline-offset:2px;border-radius:6px}
/* Header */
.topbar{background:var(--dark);color:#fff;font-size:.86rem}
.topbar .wrap{display:flex;justify-content:space-between;gap:16px;padding-top:7px;padding-bottom:7px}
.topbar a{color:#fff;text-decoration:none;font-weight:600}
header.site{position:sticky;top:0;z-index:50;background:rgba(255,255,255,.96);backdrop-filter:blur(8px);
border-bottom:1px solid var(--line);transition:box-shadow .25s}
header.site.scrolled{box-shadow:var(--shadow-sm)}
.header-in{display:flex;align-items:center;gap:28px;padding-top:12px;padding-bottom:12px}
.logo img{height:58px;width:auto;max-width:250px;object-fit:contain;object-position:left center}
nav.main{margin-left:auto}
nav.main ul{display:flex;gap:30px;list-style:none}
nav.main a{color:var(--ink);text-decoration:none;font-weight:600;font-size:.98rem}
nav.main a:hover{color:var(--primary)}
.btn{display:inline-flex;align-items:center;gap:9px;background:var(--primary);color:#fff!important;
text-decoration:none;font-weight:700;padding:13px 24px;border-radius:999px;border:2px solid var(--primary);
transition:transform .15s,box-shadow .15s,background .15s;white-space:nowrap}
.btn:hover{transform:translateY(-1px);box-shadow:0 10px 24px rgba(10,30,28,.22)}
.btn svg{width:18px;height:18px;flex:none}
.btn.ghost{background:rgba(255,255,255,.08);border-color:rgba(255,255,255,.85);color:#fff!important}
.btn.ghost:hover{background:rgba(255,255,255,.2)}
.btn.light{background:#fff;border-color:#fff;color:var(--dark)!important}
.burger{display:none;margin-left:auto;background:none;border:2px solid var(--line);border-radius:12px;
width:46px;height:46px;cursor:pointer;flex-direction:column;align-items:center;justify-content:center;gap:5px}
.burger span{display:block;width:20px;height:2.5px;background:var(--ink);border-radius:2px}
/* Hero */
.hero{padding:26px 0 8px}
.hero-panel{position:relative;border-radius:28px;overflow:hidden;background:var(--dark);box-shadow:var(--shadow)}
.hero-media{position:absolute;inset:0}
.hero-media img{width:100%;height:100%;object-fit:cover;object-position:74% center}
.hero-shade{position:absolute;inset:0;background:linear-gradient(90deg,rgba(6,22,20,.88) 0%,rgba(6,22,20,.72) 42%,rgba(6,22,20,.18) 72%,rgba(6,22,20,0) 100%)}
.hero-content{position:relative;z-index:2;max-width:640px;padding:64px 56px 58px;color:#fff}
.eyebrow{display:inline-flex;align-items:center;gap:8px;text-transform:uppercase;letter-spacing:.14em;
font-size:.78rem;font-weight:800;color:var(--accent);margin-bottom:16px}
.eyebrow::before{content:"";width:26px;height:3px;background:var(--accent);border-radius:2px}
h1{font-size:clamp(2.1rem,4.6vw,3.4rem);line-height:1.08;letter-spacing:-.02em;font-weight:800}
.hero-sub{margin:18px 0 22px;font-size:1.12rem;color:rgba(255,255,255,.92);max-width:520px}
.checks{list-style:none;display:grid;gap:10px;margin-bottom:30px}
.checks li{display:flex;gap:11px;align-items:flex-start;font-weight:600}
.checks svg{width:21px;height:21px;flex:none;color:var(--accent);margin-top:2px}
.hero-ctas{display:flex;flex-wrap:wrap;gap:14px}
/* Sections */
section.block{padding:74px 0}
section.tint{background:var(--tint)}
.kicker{text-transform:uppercase;letter-spacing:.14em;font-size:.78rem;font-weight:800;color:var(--primary);margin-bottom:12px}
h2{font-size:clamp(1.7rem,3.2vw,2.4rem);line-height:1.15;letter-spacing:-.015em;font-weight:800;max-width:760px}
.lead{color:var(--muted);font-size:1.08rem;max-width:700px;margin-top:14px}
.grid{display:grid;gap:20px;margin-top:40px}
.grid.services{grid-template-columns:repeat(auto-fit,minmax(245px,1fr))}
.card{background:#fff;border:1px solid var(--line);border-radius:var(--radius);padding:28px;
box-shadow:var(--shadow-sm);transition:transform .18s,box-shadow .18s}
.card:hover{transform:translateY(-3px);box-shadow:var(--shadow)}
.icon-badge{width:56px;height:56px;border-radius:16px;background:var(--tint);color:var(--primary);
display:flex;align-items:center;justify-content:center;margin-bottom:18px}
.icon-badge svg{width:29px;height:29px}
.card h3{font-size:1.14rem;margin-bottom:8px}
.card p{color:var(--muted);font-size:.98rem}
.grid.reasons{grid-template-columns:repeat(auto-fit,minmax(200px,1fr))}
.reason{position:relative;overflow:hidden}
.reason .num{font-size:3rem;font-weight:800;line-height:1;color:var(--accent);opacity:.9;margin-bottom:14px}
/* About */
.about-grid{display:grid;grid-template-columns:1.5fr 1fr;gap:44px;align-items:start}
.about-grid p{color:var(--muted);margin-top:16px;font-size:1.05rem}
.chips{display:flex;flex-wrap:wrap;gap:9px;margin-top:24px;list-style:none}
.chips li{background:#fff;border:1px solid var(--line);border-radius:999px;padding:7px 15px;font-weight:600;font-size:.9rem}
.contact-card{background:var(--dark);color:#fff;border-radius:var(--radius);padding:30px;box-shadow:var(--shadow)}
.contact-card h3{font-size:1.2rem;margin-bottom:16px}
.contact-card p{color:rgba(255,255,255,.88);margin:0 0 12px;font-size:1rem}
.contact-card .btn{margin-top:10px}
.socials{display:flex;gap:12px;margin-top:18px;flex-wrap:wrap}
.socials a{color:#fff;font-weight:700;text-decoration:none;border:1.5px solid rgba(255,255,255,.5);
border-radius:999px;padding:8px 16px;font-size:.92rem}
.socials a:hover{border-color:#fff}
/* Reviews */
.review-panel{background:#fff;border:1px solid var(--line);border-radius:28px;box-shadow:var(--shadow-sm);
padding:44px;display:flex;gap:40px;align-items:center;flex-wrap:wrap}
.review-score{text-align:center;min-width:170px}
.review-score .big{font-size:3.6rem;font-weight:800;line-height:1;color:var(--dark)}
.stars{display:flex;gap:3px;justify-content:center;color:#f5a623;margin:12px 0 8px}
.stars svg{width:24px;height:24px}
.review-panel .lead{margin-top:8px}
/* CTA */
.cta-panel{background:linear-gradient(120deg,var(--dark),var(--primary));color:#fff;border-radius:28px;
padding:54px;box-shadow:var(--shadow);display:flex;justify-content:space-between;align-items:center;gap:32px;flex-wrap:wrap}
.cta-panel h2{color:#fff}
.cta-panel p{color:rgba(255,255,255,.9);margin-top:10px;max-width:560px}
/* Local / map */
.local-grid{display:grid;grid-template-columns:1fr 1.3fr;gap:40px;align-items:start}
.map-frame{border:0;width:100%;height:360px;border-radius:var(--radius);box-shadow:var(--shadow-sm)}
.map-note{font-size:.85rem;color:var(--muted);margin-top:10px}
address{font-style:normal;color:var(--muted);margin-top:14px;font-size:1.05rem}
/* FAQ */
.faq{max-width:840px;margin-top:38px;display:grid;gap:12px}
.faq-item{background:#fff;border:1px solid var(--line);border-radius:16px;overflow:hidden}
.faq-item button{width:100%;text-align:left;background:none;border:0;cursor:pointer;padding:20px 24px;
font:inherit;font-weight:700;font-size:1.02rem;color:var(--ink);display:flex;justify-content:space-between;gap:16px;align-items:center}
.faq-item .chev{flex:none;width:26px;height:26px;border-radius:50%;background:var(--tint);color:var(--primary);
display:flex;align-items:center;justify-content:center;transition:transform .2s;font-weight:800}
.faq-item.open .chev{transform:rotate(45deg)}
.faq-panel{display:none;padding:0 24px 22px;color:var(--muted)}
.faq-item.open .faq-panel{display:block}
/* Footer */
footer.site{background:var(--dark);color:rgba(255,255,255,.88);padding:56px 0 34px;margin-top:0}
.footer-grid{display:flex;justify-content:space-between;gap:36px;flex-wrap:wrap;align-items:flex-start}
.footer-logo{background:#fff;border-radius:16px;padding:14px 20px;display:inline-block}
.footer-logo img{height:54px;width:auto;max-width:240px;object-fit:contain}
footer.site a{color:#fff}
.footer-links{list-style:none;display:grid;gap:9px}
.footer-links a{text-decoration:none;font-weight:600}
.footer-links a:hover{text-decoration:underline}
.copyright{border-top:1px solid rgba(255,255,255,.18);margin-top:38px;padding-top:22px;font-size:.9rem;color:rgba(255,255,255,.75)}
/* Legal / listing */
.legal{max-width:820px;padding:60px 22px 80px}
.legal h1{font-size:2.2rem;margin-bottom:18px}
.legal h2{font-size:1.3rem;margin:30px 0 8px}
.legal p{color:var(--muted);margin-bottom:12px}
.listing{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:18px;margin-top:36px}
.listing a{text-decoration:none;color:var(--ink)}
/* Mobile */
@media (max-width:900px){
  nav.main{display:none;position:absolute;top:100%;left:0;right:0;background:#fff;
  border-bottom:1px solid var(--line);box-shadow:var(--shadow-sm);padding:10px 22px 20px}
  nav.main.open{display:block}
  nav.main ul{flex-direction:column;gap:4px}
  nav.main a{display:block;padding:12px 4px;font-size:1.05rem}
  .burger{display:flex}
  .header-cta{display:none}
  .about-grid,.local-grid{grid-template-columns:1fr}
}
@media (max-width:760px){
  .topbar .place{display:none}
  .logo img{height:48px;max-width:200px}
  .hero{padding-top:14px}
  .hero-panel{display:flex;flex-direction:column}
  .hero-content{order:1;padding:38px 26px 30px;background:linear-gradient(160deg,var(--dark),#0a1f1d)}
  .hero-shade{display:none}
  .hero-media{order:2;position:relative;height:330px;flex:none}
  .hero-media img{object-position:center 22%}
  .hero-ctas .btn{flex:1;justify-content:center}
  section.block{padding:52px 0}
  .cta-panel,.review-panel{padding:34px 26px}
  .map-frame{height:300px}
}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}*{transition:none!important}}
"""

SITE_JS = r"""
// 487 Digital preview sites — small shared script (no external dependencies).
(function () {
  "use strict";
  var header = document.querySelector("header.site");
  if (header) {
    var onScroll = function () {
      header.classList.toggle("scrolled", window.scrollY > 8);
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
  }
  var burger = document.querySelector(".burger");
  var nav = document.querySelector("nav.main");
  if (burger && nav) {
    burger.addEventListener("click", function () {
      var open = nav.classList.toggle("open");
      burger.setAttribute("aria-expanded", open ? "true" : "false");
    });
    nav.addEventListener("click", function (e) {
      if (e.target.closest("a")) {
        nav.classList.remove("open");
        burger.setAttribute("aria-expanded", "false");
      }
    });
  }
  document.querySelectorAll(".faq-item > button").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var item = btn.parentElement;
      var open = item.classList.toggle("open");
      btn.setAttribute("aria-expanded", open ? "true" : "false");
    });
  });
  document.querySelectorAll("[data-year]").forEach(function (el) {
    el.textContent = new Date().getFullYear();
  });
})();
"""


# ---------------------------------------------------------------- helpers
def esc(s):
    return html.escape(str(s), quote=True)

def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))

def luminance(h):
    def f(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (f(c) for c in hex_rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b

def contrast_white(h):
    return 1.05 / (luminance(h) + 0.05)

def darken(h, factor=0.88):
    r, g, b = (int(c * 255 * factor) for c in hex_rgb(h))
    return "#%02x%02x%02x" % (r, g, b)

def aa_primary(h):
    """Escurece ate contraste >= 4.5:1 com texto branco (WCAG AA)."""
    while contrast_white(h) < 4.5:
        h = darken(h)
    return h

def tint_of(h, amount=0.92):
    r, g, b = hex_rgb(h)
    mix = lambda c: int((c + (1 - c) * amount) * 255)
    return "#%02x%02x%02x" % (mix(r), mix(g), mix(b))

def phone_href(phone):
    digits = re.sub(r"\D", "", phone)
    if digits.startswith("0"):
        digits = "44" + digits[1:]
    return "tel:+" + digits

def title_service(s):
    return s.strip().capitalize()

def join_en(items):
    items = list(items)
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + " and " + items[-1]

def data_uri_webp(img, quality):
    buf = io.BytesIO()
    img.save(buf, "WEBP", quality=quality, method=4)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode()

def logo_uri(path):
    """Logo: apara margem transparente, max 560px de largura, WebP com alpha."""
    img = Image.open(path).convert("RGBA")
    bbox = img.getchannel("A").getbbox()
    if bbox:
        pad = 12
        bbox = (max(0, bbox[0] - pad), max(0, bbox[1] - pad),
                min(img.width, bbox[2] + pad), min(img.height, bbox[3] + pad))
        img = img.crop(bbox)
    if img.width > 560:
        img = img.resize((560, round(img.height * 560 / img.width)), Image.LANCZOS)
    return data_uri_webp(img, 88), img.size

def hero_uri(path, max_w):
    img = Image.open(path).convert("RGB")
    if img.width > max_w:
        img = img.resize((max_w, round(img.height * max_w / img.width)), Image.LANCZOS)
    return data_uri_webp(img, 72), img.size

# ---------------------------------------------------------------- geocode
def geocode(address, cache):
    """Nominatim, 1 req/s, com cache em arquivo. Falha -> None (sem mapa)."""
    if cache.get(address):
        return cache[address]
    queries = [address + ", United Kingdom"]
    postcode = re.search(r"\b[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}\b", address.upper())
    if postcode:  # fallback: postcode sozinho costuma resolver no OSM
        queries.append(postcode.group(0) + ", United Kingdom")
    result = None
    for query in queries:
        try:
            q = urllib.parse.urlencode({"q": query, "format": "json", "limit": 1})
            req = urllib.request.Request(
                "https://nominatim.openstreetmap.org/search?" + q,
                headers={"User-Agent": "487DigitalPreviewBuilder/1.0 (static preview generator)"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                found = json.loads(resp.read().decode("utf-8"))
            if found:
                result = {"lat": float(found[0]["lat"]), "lon": float(found[0]["lon"])}
        except Exception as exc:  # rede indisponivel etc.: segue sem mapa
            print("  geocode falhou (%s): %s" % (query, exc), file=sys.stderr)
        time.sleep(1.05)  # respeita 1 req/s do Nominatim
        if result:
            break
    cache[address] = result
    GEO_CACHE.write_text(json.dumps(cache, indent=1), encoding="utf-8")
    return result

def osm_embed(lat, lon):
    d = 0.012
    bbox = "%f,%f,%f,%f" % (lon - d, lat - d / 1.6, lon + d, lat + d / 1.6)
    return ("https://www.openstreetmap.org/export/embed.html?bbox=" + bbox +
            "&layer=mapnik&marker=%f,%f" % (lat, lon))

# ---------------------------------------------------------------- content
def reasons_for(c):
    name, city, phone = c["company_name"], c["city"], c["phone"]
    services = join_en([s for s in c["services"][:3]])
    items = [
        ("Direct contact", "Call %s on %s and speak to the business directly — no call centres, no being passed around." % (name, phone)),
        ("Services, clearly listed", "The services on offer are set out on this page: %s%s." % (services, " and more" if len(c["services"]) > 3 else "")),
        ("Local focus", "Based in the %s area, so enquiries are handled by a business that knows the local area." % city),
        ("Free quote by phone", "Describe the job over the phone and ask for a free, no-obligation quote before deciding anything."),
    ]
    if c.get("facebook_url") or c.get("instagram_url"):
        nets = join_en([n for n, u in (("Facebook", c.get("facebook_url")),
                                        ("Instagram", c.get("instagram_url"))) if u])
        items.append(("Find us online", "You can also find %s on %s — follow the links in the footer of this page." % (name, nets)))
    else:
        items.append(("Straightforward to book", "One phone call is all it takes to discuss the work, ask questions and arrange a time that suits you."))
    return items

def faq_for(c):
    name, city, phone = c["company_name"], c["city"], c["phone"]
    services = join_en(c["services"])
    first = c["services"][0] if c["services"] else "exterior cleaning"
    return [
        ("What services does %s offer?" % name,
         "%s offers %s in the %s area." % (name, services, city)),
        ("Which areas do you cover?",
         "%s is based in the %s area. Call %s to check whether your address is covered." % (name, city, phone)),
        ("How do I get a quote?",
         "Call %s, describe the surface and roughly how large the area is, and ask for a free, no-obligation quote." % phone),
        ("What should I tell you when I call?",
         "It helps to mention the type of surface (for example driveway, patio or decking), its approximate size, and anything you have noticed, such as heavy moss or staining."),
        ("Do you clean %s?" % ("driveways" if "driveway cleaning" in c["services"] else first),
         ("Yes — driveway cleaning is one of the services listed by %s. Call %s to discuss your driveway." % (name, phone))
         if "driveway cleaning" in c["services"] else
         ("Yes — %s is one of the services listed by %s. Call %s to discuss the job." % (first, name, phone))),
        ("How do I contact %s?" % name,
         "The quickest way is to call %s. If there is no answer, please try again a little later." % phone),
    ]

def hero_title(c):
    s = c["services"]
    city = c["city"]
    if "pressure washing" in s and len(s) > 1:
        return "Pressure washing &amp; exterior cleaning in %s" % esc(city)
    if "pressure washing" in s:
        return "Pressure washing in %s" % esc(city)
    if "jet washing" in s:
        return "Jet washing &amp; exterior cleaning in %s" % esc(city)
    return "Exterior cleaning in %s" % esc(city)

# ---------------------------------------------------------------- page
def render_company(c, assets, geo):
    name, city, phone = c["company_name"], c["city"], c["phone"]
    href = phone_href(phone)
    services = c["services"]
    has_reviews = bool(c.get("rating")) and (c.get("review_count") or 0) > 0
    pal = c["palette"]
    style_vars = ("--primary:%s;--accent:%s;--dark:%s;--tint:%s"
                  % (pal["primary"], pal["accent"], pal["dark"], pal["tint"]))

    nav = [("#about", "About"), ("#services", "Services")]
    if has_reviews:
        nav.append(("#reviews", "Reviews"))
    nav.append(("#contact", "Contact"))
    nav_html = "".join('<li><a href="%s">%s</a></li>' % (h, t) for h, t in nav)

    svc_names = [s for s in services]
    check_items = [
        "Services include %s" % esc(join_en(svc_names[:3])),
        "Based in the %s area — local and direct" % esc(city),
        "Call %s for a free quote" % esc(phone),
    ]
    checks = "".join("<li>%s<span>%s</span></li>" % (CHECK, t) for t in check_items)

    cards = []
    for s in services:
        icon = ICONS.get(s, ICONS["_default"])
        cards.append(
            '<article class="card"><div class="icon-badge"><svg viewBox="0 0 24 24" fill="none" '
            'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" '
            'aria-hidden="true">%s</svg></div><h3>%s</h3><p>%s</p></article>'
            % (icon, esc(title_service(s)), esc(SERVICE_COPY.get(s, "Ask us about %s in the %s area." % (s, city)))))
    service_cards = "\n          ".join(cards)

    reason_cards = "\n          ".join(
        '<article class="card reason"><div class="num">%d</div><h3>%s</h3><p>%s</p></article>'
        % (i + 1, esc(t), esc(b)) for i, (t, b) in enumerate(reasons_for(c)))

    chips = "".join("<li>%s</li>" % esc(title_service(s)) for s in services)
    socials = ""
    soc = [("Facebook", c.get("facebook_url")), ("Instagram", c.get("instagram_url"))]
    if any(u for _, u in soc):
        socials = '<div class="socials">%s</div>' % "".join(
            '<a href="%s" target="_blank" rel="noopener noreferrer">%s</a>' % (esc(u), n)
            for n, u in soc if u)
    address = c.get("address_display")
    addr_html = "<p>%s</p>" % esc(address) if address else "<p>%s area</p>" % esc(city)

    reviews_html = ""
    if has_reviews:
        rating = float(c["rating"])
        rating_txt = ("%.1f" % rating).rstrip("0").rstrip(".") if rating % 1 else "%.1f" % rating
        n = int(c["review_count"])
        reviews_html = """
    <section class="block" id="reviews">
      <div class="wrap">
        <p class="kicker">Reviews</p>
        <h2>What customers say</h2>
        <div class="review-panel" style="margin-top:36px">
          <div class="review-score">
            <div class="big">%s</div>
            <div class="stars" aria-hidden="true">%s</div>
            <p><strong>Customer rating</strong></p>
          </div>
          <div>
            <h3 style="font-size:1.35rem">Rated %s from %d %s</h3>
            <p class="lead">%s holds a customer rating of %s, based on %d %s. To discuss your own job, call <a href="%s">%s</a>.</p>
          </div>
        </div>
      </div>
    </section>""" % (rating_txt, STAR * 5, rating_txt, n,
                     "review" if n == 1 else "reviews", esc(name), rating_txt, n,
                     "review" if n == 1 else "reviews", href, esc(phone))

    # Bloco local + mapa (embed OSM somente com endereco exibivel geocodificado)
    maps_query = urllib.parse.quote_plus(address or ("%s, %s" % (name, city)))
    maps_link = "https://www.google.com/maps/search/?api=1&query=" + maps_query
    if address and geo:
        map_html = ('<div><iframe class="map-frame" title="Map showing the %s area" loading="lazy" '
                    'src="%s"></iframe><p class="map-note">Map © OpenStreetMap contributors. '
                    '<a href="%s" target="_blank" rel="noopener noreferrer">View on Google Maps</a></p></div>'
                    % (esc(city), esc(osm_embed(geo["lat"], geo["lon"])), maps_link))
    else:
        map_html = ('<div class="card"><h3>Finding us</h3><p>%s covers the %s area. '
                    'Call <a href="%s">%s</a> to check coverage for your address.</p>'
                    '<p style="margin-top:14px"><a class="btn" href="%s" target="_blank" '
                    'rel="noopener noreferrer">View on Google Maps</a></p></div>'
                    % (esc(name), esc(city), href, esc(phone), maps_link))

    faq_html = "\n          ".join(
        '<div class="faq-item"><button type="button" aria-expanded="false">%s'
        '<span class="chev" aria-hidden="true">+</span></button>'
        '<div class="faq-panel"><p>%s</p></div></div>' % (esc(q), esc(a))
        for q, a in faq_for(c))

    year = date.today().year
    return """<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<link rel="icon" href="data:,">
<title>%(name)s — Exterior Cleaning in %(city)s</title>
<meta name="description" content="%(desc)s">
<link rel="stylesheet" href="../_shared/site.css">
<style>:root{%(vars)s}</style>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<div class="topbar"><div class="wrap">
  <span class="place">Exterior cleaning in %(city)s</span>
  <span>Call us: <a href="%(href)s">%(phone)s</a></span>
</div></div>
<header class="site">
  <div class="wrap header-in">
    <a class="logo" href="#top" aria-label="%(name)s — home"><img src="%(logo)s" alt="%(name)s logo"></a>
    <button class="burger" type="button" aria-expanded="false" aria-label="Open menu"><span></span><span></span><span></span></button>
    <nav class="main" aria-label="Main menu"><ul>%(nav)s</ul></nav>
    <a class="btn header-cta" href="%(href)s">%(phone_icon)sRequest a free quote</a>
  </div>
</header>
<main id="main">
  <div class="wrap hero" id="top">
    <div class="hero-panel">
      <div class="hero-media">
        <picture>
          <source media="(max-width: 760px)" srcset="%(hero_m)s">
          <img src="%(hero_d)s" alt="Exterior cleaning work by %(name)s in %(city)s" fetchpriority="high">
        </picture>
      </div>
      <div class="hero-shade" aria-hidden="true"></div>
      <div class="hero-content">
        <p class="eyebrow">%(city)s · Exterior cleaning</p>
        <h1>%(h1)s</h1>
        <p class="hero-sub">%(name)s offers %(services_join)s across the %(city)s area. Call for a free, no-obligation quote.</p>
        <ul class="checks">%(checks)s</ul>
        <div class="hero-ctas">
          <a class="btn" href="%(href)s">%(phone_icon)sCall %(phone)s</a>
          <a class="btn ghost" href="#services">View services</a>
        </div>
      </div>
    </div>
  </div>

  <section class="block" id="services">
    <div class="wrap">
      <p class="kicker">Our services</p>
      <h2>Exterior cleaning services in %(city)s</h2>
      <p class="lead">%(name)s offers the following services in the %(city)s area. Call <a href="%(href)s">%(phone)s</a> to discuss what you need.</p>
      <div class="grid services">
          %(service_cards)s
      </div>
    </div>
  </section>

  <section class="block tint">
    <div class="wrap">
      <p class="kicker">Why choose us</p>
      <h2>What makes %(name)s different?</h2>
      <div class="grid reasons">
          %(reason_cards)s
      </div>
    </div>
  </section>

  <section class="block" id="about">
    <div class="wrap about-grid">
      <div>
        <p class="kicker">About us</p>
        <h2>About %(name)s</h2>
        <p>%(desc)s</p>
        <p>Based in the %(city)s area, %(name)s focuses on the services listed on this page. If you would like to talk through a job — a driveway, patio, decking or another exterior surface — call <a href="%(href)s">%(phone)s</a> and ask for a free quote.</p>
        <ul class="chips">%(chips)s</ul>
      </div>
      <aside class="contact-card">
        <h3>Contact %(name)s</h3>
        %(addr)s
        <p>Phone: <a href="%(href)s" style="color:#fff;font-weight:700">%(phone)s</a></p>
        <a class="btn light" href="%(href)s">%(phone_icon)sRequest a free quote</a>
        %(socials)s
      </aside>
    </div>
  </section>
%(reviews)s
  <section class="block" id="contact" style="padding-top:0">
    <div class="wrap">
      <div class="cta-panel">
        <div>
          <h2>Ready for a cleaner exterior?</h2>
          <p>Call %(name)s on %(phone)s for a free, no-obligation quote for work in the %(city)s area.</p>
        </div>
        <a class="btn light" href="%(href)s">%(phone_icon)sCall %(phone)s</a>
      </div>
    </div>
  </section>

  <section class="block tint">
    <div class="wrap local-grid">
      <div>
        <p class="kicker">Where we work</p>
        <h2>%(city)s &amp; nearby areas</h2>
        <p class="lead">%(name)s is based in the %(city)s area and takes on exterior cleaning work locally. Call <a href="%(href)s">%(phone)s</a> to check whether your address is covered.</p>
        %(address_block)s
      </div>
      %(map)s
    </div>
  </section>

  <section class="block">
    <div class="wrap">
      <p class="kicker">Questions</p>
      <h2>Frequently asked questions</h2>
      <div class="faq">
          %(faq)s
      </div>
    </div>
  </section>
</main>
<footer class="site">
  <div class="wrap">
    <div class="footer-grid">
      <div>
        <span class="footer-logo"><img src="%(logo)s" alt="%(name)s logo"></span>
        <p style="margin-top:18px;max-width:340px">%(name)s — exterior cleaning in the %(city)s area.</p>
      </div>
      <ul class="footer-links">
        <li><a href="#about">About</a></li>
        <li><a href="#services">Services</a></li>
        %(reviews_link)s
        <li><a href="#contact">Contact</a></li>
      </ul>
      <ul class="footer-links">
        <li><a href="%(href)s">%(phone)s</a></li>
        %(social_links)s
        <li><a href="../privacy.html">Privacy Policy</a></li>
        <li><a href="../terms.html">Terms of Use</a></li>
      </ul>
    </div>
    <p class="copyright">© <span data-year>%(year)d</span> %(name)s, %(city)s. All rights reserved.</p>
  </div>
</footer>
<script src="../_shared/site.js" defer></script>
</body>
</html>
""" % {
        "name": esc(name), "city": esc(city), "phone": esc(phone), "href": href,
        "desc": esc(c["description_en_gb"]), "vars": style_vars,
        "logo": assets["logo"], "hero_d": assets["hero_d"], "hero_m": assets["hero_m"],
        "nav": nav_html, "h1": hero_title(c),
        "services_join": esc(join_en(services)), "checks": checks,
        "service_cards": service_cards, "reason_cards": reason_cards,
        "chips": chips, "addr": addr_html, "socials": socials,
        "reviews": reviews_html, "map": map_html, "faq": faq_html,
        "phone_icon": PHONE_ICON, "year": year,
        "address_block": ("<address>%s</address>" % esc(address)) if address else "",
        "reviews_link": '<li><a href="#reviews">Reviews</a></li>' if has_reviews else "",
        "social_links": "".join(
            '<li><a href="%s" target="_blank" rel="noopener noreferrer">%s</a></li>' % (esc(u), n)
            for n, u in soc if u),
    }

def legal_page(title, body):
    return """<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<link rel="icon" href="data:,">
<title>%s — 487 Digital preview</title>
<link rel="stylesheet" href="_shared/site.css">
</head>
<body>
<main class="wrap legal">
<p class="kicker">487 Digital preview</p>
<h1>%s</h1>
%s
<p style="margin-top:34px"><a href="index.html">Back to previews</a></p>
</main>
<script src="_shared/site.js" defer></script>
</body>
</html>
""" % (esc(title), esc(title), body)

PRIVACY_BODY = """
<p>This is a private website preview prepared by 487 Digital. It is not the
official website of the business named on the preview pages, and it is not
intended to be indexed by search engines.</p>
<h2>Information collected</h2>
<p>This preview does not include contact forms, accounts, analytics or
advertising trackers. If you telephone a business using a number shown on a
preview page, that conversation is between you and the business.</p>
<h2>Maps</h2>
<p>Some preview pages embed a map from OpenStreetMap. When a map loads, your
browser contacts OpenStreetMap servers, which may log standard technical
information such as your IP address under their own policies.</p>
<h2>External links</h2>
<p>Links to social media and mapping services lead to third-party websites
with their own privacy policies.</p>
<h2>Contact</h2>
<p>Questions about a preview should be directed to 487 Digital through the
channel that shared the preview link with you.</p>
"""

TERMS_BODY = """
<p>This is a private website preview prepared by 487 Digital for demonstration
purposes. It is not the official website of the business named on the preview
pages.</p>
<h2>Preview content</h2>
<p>Business details, services and ratings shown in a preview are drawn from
public listings and are provided for illustration. They should be confirmed
directly with the business before relying on them. Nothing on a preview page
is a quotation, an offer, or a guarantee of availability.</p>
<h2>Use of the preview</h2>
<p>Preview links are shared privately. Please do not republish preview pages
or present them as an official website without the agreement of the business
concerned and 487 Digital.</p>
<h2>Liability</h2>
<p>487 Digital accepts no liability for decisions taken solely on the basis
of preview content. Any work agreed with a business is a matter between you
and that business.</p>
"""


README = """# Exterior cleaning previews — 487 Digital

Static preview sites for UK exterior-cleaning businesses (UK0002–UK0030),
built from scratch with plain HTML/CSS/JS. Every page carries
`noindex, nofollow`; `robots.txt` disallows all crawlers.

## Structure

```
exterior-cleaning/
  _shared/site.css        shared styles for every preview
  _shared/site.js         mobile menu, FAQ accordion, footer year
  privacy.html            shared generic preview privacy page (noindex)
  terms.html              shared generic preview terms page (noindex)
  index.html              internal listing of all previews (noindex)
  <slug>/index.html       one business preview
  <slug>/config.json      that business's editable data + source hashes
```

Deploy the whole `exterior-cleaning/` folder as the site root (e.g. a
Cloudflare Pages project). Company pages reference `../_shared/site.css`
and `../_shared/site.js`, and link to `../privacy.html` / `../terms.html`.

## Why images are embedded as data URIs

The GitHub connector used to publish this project only accepts UTF-8 text
files, so binary images cannot be committed through it. To keep every site
self-contained and publishable as text, the logo and hero images are
**embedded directly in each `index.html` as optimised WebP data URIs**
(logo trimmed and resized to max 560px wide with transparency; hero
desktop max 1600px wide, quality ~72; hero mobile max 780px wide,
quality ~72). The only shared files are the CSS/JS in `_shared/`.

## How to change things

Everything is regenerated by `../tools/generate.py` (Python + Pillow):

```
python3 ../tools/generate.py               # all 29 businesses
python3 ../tools/generate.py --only UK0002 # one business (pilot)
```

- **Business data** (name, city, phone, services, rating, socials,
  palette): edit the company's `config.json`, then re-run the generator.
  The generator reads an existing `config.json` and uses its editable
  fields, so your edits survive regeneration. Delete `config.json` to
  reset that company back to the source data file
  (`dados/leads_completos.json`).
- **Colours**: edit `palette` in `config.json` (`primary`, `accent`,
  `dark`, `tint`). `primary` is used for buttons with white text, so keep
  it dark enough for WCAG AA contrast (4.5:1) — the generator darkens the
  suggested colour automatically on first generation.
- **Logo / hero images**: replace `assets-drive/logos/UKxxxx.png` or
  `assets-drive/heros/UKxxxx-desktop.webp` / `-mobile.webp` (paths are
  relative to the `487-digital/` workspace folder), then re-run the
  generator. Images are re-optimised and re-embedded automatically; the
  SHA-256 of each source file is recorded in `config.json` under
  `source_hashes` so you can verify the right image went to the right
  business.
- **Shared design**: edit `_shared/site.css` / `_shared/site.js` — but
  note the generator rewrites them from templates inside `generate.py`,
  so make lasting design changes there.

## Content rules baked into the generator

- Reviews section only when the source data has a rating and review
  count; wording is "customer rating" (the source does not state Google),
  with no invented testimonials.
- No prices, no WhatsApp, no invented email addresses, guarantees or
  certifications.
- Addresses are hidden where the source looks wrong (UK0030) or conflicts
  with the listed city (UK0009, UK0018, UK0029 — city only).
- OpenStreetMap embed only when a displayable address geocodes via
  Nominatim (cached in `../tools/geocode-cache.json`, 1 request/second);
  otherwise a "View on Google Maps" search link is shown instead.
"""

def load_companies(only=None):
    records = json.loads(DATA.read_text(encoding="utf-8"))
    out = []
    for r in records:
        code = r["id"]
        if code == "UK0001":
            continue
        if only and code != only:
            continue
        slug = SLUG_OVERRIDES.get(code) or re.sub(r"[^a-z0-9]+", "-", r["company_name"].lower()).strip("-")
        address = r.get("address")
        if code in HIDE_ADDRESS or code in CITY_ONLY:
            address = None
        primary, accent, dark = PALETTES[code]
        primary = aa_primary(primary)
        c = {
            "code": code, "slug": slug,
            "company_name": r["company_name"], "city": r["city"],
            "phone": r["phone"], "address_display": address,
            "services": r["services"], "description_en_gb": r["description_en_gb"],
            "rating": r.get("rating"), "review_count": r.get("review_count") or 0,
            "facebook_url": r.get("facebook_url"), "instagram_url": r.get("instagram_url"),
            "palette": {"primary": primary, "accent": accent, "dark": dark,
                        "tint": tint_of(primary)},
        }
        # config.json existente = dados editaveis (sobrevivem a regeneracao)
        cfg_path = OUT / slug / "config.json"
        if cfg_path.exists():
            try:
                old = json.loads(cfg_path.read_text(encoding="utf-8"))
                for key in ("company_name", "city", "phone", "address_display",
                            "services", "description_en_gb", "rating",
                            "review_count", "facebook_url", "instagram_url", "palette"):
                    if key in old:
                        c[key] = old[key]
            except Exception as exc:
                print("  config ilegivel %s: %s" % (cfg_path, exc), file=sys.stderr)
        out.append(c)
    return out

def build(only=None):
    companies = load_companies(only)
    if not companies:
        print("Nenhuma empresa encontrada.", file=sys.stderr)
        return 1
    (OUT / "_shared").mkdir(parents=True, exist_ok=True)
    (OUT / "_shared" / "site.css").write_text(SITE_CSS.strip() + "\n", encoding="utf-8")
    (OUT / "_shared" / "site.js").write_text(SITE_JS.strip() + "\n", encoding="utf-8")
    (OUT / "privacy.html").write_text(legal_page("Privacy Policy", PRIVACY_BODY), encoding="utf-8")
    (OUT / "terms.html").write_text(legal_page("Terms of Use", TERMS_BODY), encoding="utf-8")
    (OUT / "README.md").write_text(README, encoding="utf-8")
    robots = "User-agent: *\nDisallow: /\n"
    (BUILD / "robots.txt").write_text(robots, encoding="utf-8")
    (OUT / "robots.txt").write_text(robots, encoding="utf-8")

    cache = {}
    if GEO_CACHE.exists():
        try:
            cache = json.loads(GEO_CACHE.read_text(encoding="utf-8"))
        except Exception:
            cache = {}

    rows = []
    for c in companies:
        code, slug = c["code"], c["slug"]
        logo_src = LOGOS / ("%s.png" % code)
        hero_d_src = HEROS / ("%s-desktop.webp" % code)
        hero_m_src = HEROS / ("%s-mobile.webp" % code)
        logo, logo_size = logo_uri(logo_src)
        hero_d, hero_d_size = hero_uri(hero_d_src, 1600)
        hero_m, hero_m_size = hero_uri(hero_m_src, 780)
        geo = geocode(c["address_display"], cache) if c["address_display"] else None
        page = render_company(c, {"logo": logo, "hero_d": hero_d, "hero_m": hero_m}, geo)
        folder = OUT / slug
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "index.html").write_text(page, encoding="utf-8")
        config = dict(c)
        config["phone_href"] = phone_href(c["phone"])
        config["map_embedded"] = bool(geo and c["address_display"])
        config["geocode"] = geo
        config["embedded_images"] = {
            "logo_px": list(logo_size), "hero_desktop_px": list(hero_d_size),
            "hero_mobile_px": list(hero_m_size),
            "note": "Logo/heros embedded as WebP data URIs (GitHub connector is text-only).",
        }
        config["source_hashes"] = {
            "logo": sha256(logo_src), "hero_desktop": sha256(hero_d_src),
            "hero_mobile": sha256(hero_m_src),
        }
        (folder / "config.json").write_text(
            json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        size_kb = (folder / "index.html").stat().st_size / 1024
        rows.append({**c, "size_kb": size_kb, "map": config["map_embedded"],
                     "reviews": bool(c.get("rating")) and (c.get("review_count") or 0) > 0})
        print("%s %-34s %6.0f KB  reviews=%s mapa=%s" %
              (code, slug, size_kb, rows[-1]["reviews"], rows[-1]["map"]))

    if not only:
        write_listing(rows)
        write_report(rows)
    return validate(rows, full=not only)

def write_listing(rows):
    cards = "\n".join(
        '<a class="card" href="%s/"><p class="kicker">%s · %s</p><h3>%s</h3>'
        '<p>%s</p></a>' % (r["slug"], r["code"], esc(r["city"]),
                           esc(r["company_name"]), esc(r["phone"]))
        for r in rows)
    page = """<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<link rel="icon" href="data:,">
<title>Exterior cleaning previews — 487 Digital</title>
<link rel="stylesheet" href="_shared/site.css">
</head>
<body>
<main class="wrap" style="padding:56px 22px 80px">
<p class="kicker">487 Digital</p>
<h1 style="font-size:2.2rem">Exterior cleaning previews</h1>
<p class="lead">%d private previews (UK0002–UK0030). Not for indexing or public sharing.</p>
<div class="listing">
%s
</div>
</main>
<script src="_shared/site.js" defer></script>
</body>
</html>
""" % (len(rows), cards)
    (OUT / "index.html").write_text(page, encoding="utf-8")

def write_report(rows):
    lines = [
        "# Relatório de build — 29 prévias UK0002–UK0030 (487 Digital)",
        "",
        "Gerado em %s por `build/tools/generate.py` (código próprio, sem reutilizar o template)." % date.today().isoformat(),
        "Logo e heros embutidos como data URI WebP otimizados em cada `index.html`",
        "(conector GitHub só aceita texto UTF-8). CSS/JS compartilhados em",
        "`exterior-cleaning/_shared/`. Tudo com `noindex, nofollow` + `robots.txt`.",
        "",
        "| Código | Empresa | Slug | index.html | Reviews? | Mapa OSM? |",
        "|---|---|---|---:|---|---|",
    ]
    for r in rows:
        lines.append("| %s | %s (%s) | `%s` | %.0f KB | %s | %s |" % (
            r["code"], r["company_name"], r["city"], r["slug"], r["size_kb"],
            "sim (%s★, %d)" % (r["rating"], r["review_count"]) if r["reviews"] else "não (sem avaliação na ficha)",
            "sim" if r["map"] else "não (link Google Maps)"))
    total = sum(r["size_kb"] for r in rows)
    lines += [
        "",
        "Total dos 29 `index.html`: %.1f MB (média %.0f KB por site, imagens embutidas inclusas)."
        % (total / 1024, total / len(rows)),
        "",
        "## Lacunas e decisões",
        "",
        "- **Sem avaliação na ficha (17):** seção Reviews e link do menu omitidos; nenhuma nota/depoimento inventado. Onde há avaliação, o texto é “customer rating” (a ficha não diz que é Google).",
        "- **Sem endereço na ficha (8: UK0004, UK0007, UK0010, UK0012, UK0015, UK0017, UK0019, UK0020):** bloco local só com cidade + link “View on Google Maps”, sem mapa incorporado.",
        "- **Endereço omitido por divergência/suspeita:** UK0030 (“0 Car Bank St”) e UK0009/UK0018/UK0029 (cidade da ficha × endereço) — exibida só a cidade, sem mapa incorporado.",
        "- **Mapa OSM** só com endereço exibível geocodificado via Nominatim (cache em `build/tools/geocode-cache.json`, 1 req/s). Falha de geocodificação = só link Google Maps.",
        "- **Sem WhatsApp/e-mail/preços** em nenhum site (ficha não traz). Telefone `tel:+44…` conferido contra a ficha.",
        "- **Paletas** derivadas das cores dominantes da logo (apêndice do inventário), com primary escurecido até contraste AA ≥ 4.5:1 com texto branco.",
        "- **Privacy/Terms:** páginas compartilhadas genéricas de preview 487 Digital (`exterior-cleaning/privacy.html`, `terms.html`), com noindex.",
        "- Logos são propostas revitalizadas/não oficiais e o uso é só demonstração privada, conforme a ficha — confirmar com cada empresa antes de uso oficial.",
        "",
        "## Validações automáticas",
        "",
        "O gerador valida ao final: existência dos `index.html`, parse do HTML,",
        "ausência de placeholders proibidos (Your Town, Stockport, Real Washes,",
        "WordPress/Elementor/nonce), `tel:` igual ao da ficha, hashes das imagens",
        "fonte registrados no `config.json` de cada empresa, `noindex` presente e",
        "referências a `_shared/` corretas. Resultado impresso no terminal da geração.",
        "",
    ]
    (BUILD / "RELATORIO-BUILD.md").write_text("\n".join(lines), encoding="utf-8")

# ---------------------------------------------------------------- validate
from html.parser import HTMLParser

class _Parser(HTMLParser):
    def error(self, message):  # pragma: no cover
        raise ValueError(message)

FORBIDDEN = ["your town", "stockport", "real washes", "realwashes", "elementor",
             "wordpress", "wp-content", "nonce", "lorem", "placeholder",
             "01234 567890", "wa.me", "whatsapp"]

def validate(rows, full=True):
    problems = []
    records = {r["id"]: r for r in json.loads(DATA.read_text(encoding="utf-8"))}
    for r in rows:
        path = OUT / r["slug"] / "index.html"
        if not path.exists():
            problems.append("%s: index.html ausente" % r["code"])
            continue
        text = path.read_text(encoding="utf-8")
        try:
            _Parser().feed(text)
        except Exception as exc:
            problems.append("%s: HTML nao parseou: %s" % (r["code"], exc))
        # remove data URIs: base64 pode conter qualquer substring por acaso
        low = re.sub(r"data:image/[^\"']+", "", text).lower()
        for bad in FORBIDDEN:
            if bad in low:
                problems.append("%s: contem proibido %r" % (r["code"], bad))
        expected_tel = phone_href(records[r["code"]]["phone"])
        if expected_tel not in text:
            problems.append("%s: tel esperado %s nao encontrado" % (r["code"], expected_tel))
        if "noindex" not in low:
            problems.append("%s: sem noindex" % r["code"])
        if "../_shared/site.css" not in text or "../_shared/site.js" not in text:
            problems.append("%s: referencia _shared incorreta" % r["code"])
        if text.count("data:image/webp;base64,") < 3:
            problems.append("%s: imagens embutidas insuficientes" % r["code"])
        cfg = json.loads((OUT / r["slug"] / "config.json").read_text(encoding="utf-8"))
        for key, src in (("logo", LOGOS / ("%s.png" % r["code"])),
                         ("hero_desktop", HEROS / ("%s-desktop.webp" % r["code"])),
                         ("hero_mobile", HEROS / ("%s-mobile.webp" % r["code"]))):
            if cfg["source_hashes"][key] != sha256(src):
                problems.append("%s: hash %s nao confere com a fonte" % (r["code"], key))
        has_reviews = bool(records[r["code"]].get("rating")) and (records[r["code"]].get("review_count") or 0) > 0
        if has_reviews != ('id="reviews"' in text):
            problems.append("%s: secao reviews inconsistente com a ficha" % r["code"])
        if r["code"] in HIDE_ADDRESS and "Car Bank" in text:
            problems.append("%s: endereco suspeito exibido" % r["code"])
    if full and len(rows) != 29:
        problems.append("esperados 29 sites, gerados %d" % len(rows))
    if problems:
        print("\nVALIDACAO FALHOU:")
        for p in problems:
            print(" -", p)
        return 1
    print("\nValidacao OK: %d site(s), sem placeholders proibidos, tel: confere, hashes conferem." % len(rows))
    return 0

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--only", help="gerar apenas um codigo, ex. UK0002 (piloto)")
    args = ap.parse_args()
    sys.exit(build(only=args.only))
