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

from PIL import Image, ImageEnhance, ImageFilter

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

# Fotos de servico da internet (Pexels, licenca livre de uso; CDN estavel).
# Variantes rotacionam por empresa para as previas nao ficarem identicas.
# IDs de fotos do Pexels (licenca livre). Os arquivos baixados ficam em
# tools/service-images/<id>.jpg e sao embutidos como data URI WebP no
# _shared/site.css (classes .svc-<servico>-<variante>), para carregar
# sempre, sem depender de hotlink. Fonte: https://www.pexels.com/photo/<id>/
def _pexels(photo_id):
    return photo_id
SERVICE_IMAGES = {
    "pressure washing": [_pexels(3775124)],
    "jet washing": [_pexels(3775124)],
    "driveway cleaning": [_pexels(8134820), _pexels(8092378)],
    "patio cleaning": [_pexels(5696159)],
    "decking": [_pexels(12234118)],
    "gutter cleaning": [_pexels(35153375)],
    "exterior cleaning": [_pexels(7710011), _pexels(186077)],
    "window cleaning": [_pexels(4767875), _pexels(17041923)],
    "roof cleaning": [_pexels(34439915), _pexels(37542973)],
    "block paving": [_pexels(8092378), _pexels(8134846)],
    "sealing": [_pexels(8134845)],
    "graffiti removal": [_pexels(10133570)],
    "soft wash": [_pexels(259588), _pexels(7710011)],
    "_default": [_pexels(8134820)],
}

# Ponto focal (x,y em fracao) para o crop dos cards nao cortar o assunto.
SERVICE_FOCAL = {
    10133570: (0.52, 0.34),   # operador lavando parede com grafite (retrato)
    12234118: (0.50, 0.42),   # deck com mesa (retrato)
    35153375: (0.42, 0.40),   # bico do jato + calha (retrato)
    3775124: (0.58, 0.50),    # operadora com jato
    5696159: (0.55, 0.55),    # patio/deck com espreguicadeiras
    8134820: (0.50, 0.62),    # driveway pavimentado
    8092378: (0.50, 0.66),
    8134846: (0.50, 0.62),
    8134845: (0.50, 0.62),
    34439915: (0.50, 0.50),
    37542973: (0.50, 0.55),
}

# Banner largo logo abaixo da secao Local Team/About (pedido do usuario
# v6): fotos da internet (Pexels, licenca livre) de casas/driveways limpos,
# em rotacao por empresa. Fonte: https://www.pexels.com/photo/<id>/
BANNER_IMAGES = [_pexels(8134847), _pexels(8134848), _pexels(8134849), _pexels(8134850)]
BANNER_FOCAL = {
    8134847: (0.50, 0.52),   # casa moderna + driveway pavimentado
    8134848: (0.50, 0.52),   # casa moderna + driveway
    8134849: (0.50, 0.48),   # casa + gramado/piscina
    8134850: (0.50, 0.52),   # frente da casa + driveway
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
:root{--primary:#f05000;--accent:#ffe0cc;--dark:#1a1a1a;--tint:#fff5ed;--ink:#1e1a17;--muted:#5a5550}
*{box-sizing:border-box;margin:0;padding:0}
html{scroll-behavior:smooth}
body{font-family:"Sora","Avenir Next","Segoe UI",system-ui,-apple-system,Roboto,Arial,sans-serif;color:var(--ink);background:#f7f5f2;line-height:1.55;-webkit-font-smoothing:antialiased}
img{max-width:100%;display:block}
a{color:var(--primary)}
.wrap{width:min(1180px,calc(100% - 40px));margin:0 auto}
.skip{position:absolute;left:-9999px;top:0;background:var(--dark);color:#fff;padding:10px 16px;z-index:99}
.skip:focus{left:10px;top:10px}
:focus-visible{outline:3px solid var(--accent);outline-offset:2px;border-radius:6px}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:10px;min-height:51px;padding:12px 28px;border-radius:999px;background:linear-gradient(100deg,var(--accent),var(--primary));color:#1a1a1a!important;text-decoration:none;font-size:13px;font-weight:800;letter-spacing:.025em;text-transform:uppercase;text-align:center;box-shadow:0 9px 0 color-mix(in srgb,var(--primary) 65%,#000),0 17px 28px rgba(20,20,20,.17);transition:transform .15s,box-shadow .15s}
.btn:hover{transform:translateY(-2px)}
.btn svg{width:20px;height:20px;flex:none}
/* Header — white bar, logo left, menu centre, gradient CTA right */
header.site{position:sticky;top:0;z-index:60;background:#fff}
.header-in{width:min(1280px,100%);margin:0 auto;padding:20px;display:flex;align-items:center;gap:24px}
.logo{flex:none}.logo img{height:64px;width:auto;max-width:270px;object-fit:contain;object-position:left center}
nav.main{margin:0 auto}
nav.main ul{display:flex;gap:34px;list-style:none}
nav.main a{color:#00010f;text-decoration:none;font-size:18px;font-weight:600}
nav.main a:hover{color:var(--primary)}
.header-cta{width:min(290px,90%);flex:none}
.burger{display:none;margin-left:auto;width:40px;height:40px;align-items:center;justify-content:center;border:0;border-radius:3px;background:var(--primary);color:#fff;cursor:pointer;flex-direction:column;gap:5px}
.burger span{display:block;width:20px;height:2.5px;background:#fff;border-radius:2px}
/* Hero — dark framed panel, artwork right, copy left, social rail */
.hero{padding:0}
.hero-panel{position:relative;isolation:isolate;overflow:hidden;min-height:760px;margin:0 48px;border:0;border-radius:64px;background:var(--dark);display:flex;align-items:center}
.hero-media{position:absolute;inset:0;z-index:0;background-image:var(--hero-d);background-size:cover;background-position:center}
.hero-media img{display:none;width:100%;height:100%;object-fit:cover;object-position:center}
.hero-shade{position:absolute;inset:0;z-index:1;background:linear-gradient(90deg,rgba(10,10,10,.88) 0%,rgba(10,10,10,.66) 38%,rgba(10,10,10,.12) 62%,transparent 78%)}
.hero-content{position:relative;z-index:2;width:50%;max-width:640px;padding:70px 20px 70px 64px;color:#f0f1ff}
.hero-content h1{font-size:40px;font-weight:600;line-height:1.14;letter-spacing:-.01em}
.hero-content h1 b{font-size:1.5em;font-weight:700;color:var(--accent)}
.hero-tagline{margin-top:18px;font-size:19px;font-weight:700;color:#fff}
.hero-sub{margin-top:10px;font-size:16px;color:rgba(240,241,255,.88);max-width:520px}
.checks{list-style:none;display:grid;gap:12px;margin:26px 0 8px}
.checks li{display:flex;gap:11px;align-items:flex-start;font-weight:600;font-size:16px}
.checks svg{width:21px;height:21px;flex:none;color:var(--accent);margin-top:2px}
.hero-note{margin-top:14px;font-size:13px;color:rgba(240,241,255,.72);max-width:500px}
.hero-ctas{margin-top:26px}
.hero-ctas .btn{width:min(290px,90%)}
.social-rail{position:absolute;z-index:3;right:34px;top:50%;transform:translateY(-50%);display:flex;flex-direction:column;gap:14px}
.social-rail a{display:grid;width:56px;height:56px;place-items:center;border:1px solid rgba(255,255,255,.8);border-radius:50%;color:#fff;text-decoration:none;background:transparent}
.social-rail svg{width:25px;height:25px;fill:none;stroke:#fff;stroke-width:1.8}
/* Sections */
section.block{padding:80px 0}
.kicker{text-align:center;text-transform:uppercase;letter-spacing:.14em;font-size:12px;font-weight:900;color:var(--primary);margin-bottom:12px}
h2.section-title{max-width:21ch;margin:0 auto;color:#1a1a1a;font-size:clamp(32px,4.1vw,52px);font-weight:780;letter-spacing:-.055em;line-height:1.04;text-align:center}
.lead{color:var(--muted);font-size:16px;max-width:720px;margin:18px auto 0;text-align:center}
/* Services — framed photo cards, 3 across */
.service-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:22px;margin-top:44px}
.service-card{overflow:hidden;padding:8px 8px 0;border:1px solid color-mix(in srgb,var(--primary) 64%,transparent);border-radius:22px;background:linear-gradient(145deg,var(--accent) 0%,var(--primary) 37%,var(--dark) 100%);box-shadow:0 11px 0 color-mix(in srgb,var(--primary) 72%,#000),0 24px 42px rgba(20,20,20,.18);transform:perspective(900px) rotateX(.8deg) translateY(-2px);transition:transform .2s,box-shadow .2s}
.service-card:hover{transform:perspective(900px) rotateX(0) translateY(-6px)}
.service-photo{aspect-ratio:1.45/1;border:1px solid rgba(255,255,255,.84);border-radius:15px 15px 0 0;background-size:cover;background-position:center;background-repeat:no-repeat}
.service-copy{min-height:162px;padding:22px 20px 24px;border-radius:0 0 14px 14px;background:linear-gradient(145deg,#fff 0%,var(--tint) 100%)}
.service-copy h3{margin:0 0 10px;color:#1e1a17;font-size:22px;font-weight:750;letter-spacing:-.55px;line-height:1.18}
.service-copy p{margin:0;color:#5a5550;font-size:14px;line-height:1.56}
.service-call{display:flex;width:fit-content;min-width:260px;margin:38px auto 0}
/* Reasons — tint panel, 3+2 dimensional cards, overlapping icons */
section.reasons{background:radial-gradient(circle at 50% 0%,color-mix(in srgb,var(--accent) 55%,transparent),transparent 36%),linear-gradient(180deg,var(--tint) 0%,color-mix(in srgb,var(--accent) 55%,#fff) 100%);padding:76px 32px 70px}
.reasons-grid{display:grid;width:min(1120px,100%);margin:62px auto 24px;grid-template-columns:repeat(6,minmax(0,1fr));gap:26px}
.reason-card{position:relative;min-height:230px;grid-column:span 2;padding:56px 28px 30px;border:1px solid color-mix(in srgb,var(--primary) 40%,transparent);border-radius:22px;background:linear-gradient(145deg,#fff 0%,var(--tint) 100%);box-shadow:0 10px 0 color-mix(in srgb,var(--accent) 80%,var(--primary)),0 22px 38px rgba(20,20,20,.13)}
.reason-card:nth-child(4){grid-column:2/span 2}
.reason-card:nth-child(5){grid-column:4/span 2}
.reason-icon{position:absolute;top:-33px;left:50%;display:grid;width:64px;height:64px;place-items:center;border:1px solid rgba(255,255,255,.88);border-radius:19px;background:linear-gradient(145deg,color-mix(in srgb,var(--accent) 70%,var(--primary)),var(--primary));box-shadow:inset 0 2px 1px rgba(255,255,255,.55),0 7px 0 color-mix(in srgb,var(--primary) 65%,#000),0 14px 24px rgba(20,20,20,.22);transform:translateX(-50%) rotate(-4deg);color:#fff}
.reason-icon svg{width:32px;height:32px}
.reason-index{position:absolute;top:17px;right:20px;color:var(--primary);font-size:12px;font-weight:800;letter-spacing:.14em}
.reason-card h3{margin:0 0 12px;color:#1e1a17;font-size:22px;font-weight:780;letter-spacing:-.035em;line-height:1.15;text-align:center}
.reason-card p{margin:0;color:#5a5550;font-size:15px;line-height:1.5;text-align:center}
.reasons-cta{display:flex;width:fit-content;margin:36px auto 0}
/* About — one photo-and-copy card */
.about-panel{position:relative;overflow:hidden;width:min(1180px,calc(100% - 80px));min-height:548px;margin:76px auto 28px;border:1px solid color-mix(in srgb,var(--primary) 42%,transparent);border-radius:26px;background:var(--dark);box-shadow:0 18px 46px rgba(20,20,20,.18);display:flex}
.about-photo{flex:0 0 50%;background-image:var(--hero-d);background-size:cover;background-position:72% center;background-repeat:no-repeat}
.about-copy{flex:0 0 50%;display:flex;align-items:center;padding:50px 58px;color:#fff}
.about-copy-inner{max-width:475px;font-size:16px;line-height:1.52}
.about-eyebrow{display:inline-flex;margin:0 0 16px;padding:7px 11px;border:1px solid color-mix(in srgb,var(--accent) 60%,transparent);border-radius:999px;color:var(--accent);font-size:11px;font-weight:750;letter-spacing:.12em;line-height:1;text-transform:uppercase}
.about-copy h2{max-width:11ch;margin:0 0 18px;font-size:clamp(37px,3.3vw,50px);letter-spacing:-.055em;line-height:1.02}
.about-intro{color:#fff;font-size:19px;font-weight:700;line-height:1.4;margin:0 0 12px}
.about-copy p{margin:0 0 12px;color:rgba(255,255,255,.92)}
.about-copy h3{color:var(--accent);font-size:21px;margin:20px 0 10px}
.about-copy ul{display:flex;flex-direction:column;gap:7px;margin:0 0 16px;padding:0;list-style:none}
.about-copy li{display:flex;align-items:flex-start;gap:10px}
.about-copy li::before{content:"✓";flex:0 0 20px;color:var(--accent);font-size:21px;font-weight:700;line-height:1.1;text-align:center}
.about-close{font-weight:700}
/* Banner photo below Local Team — wide framed internet photo */
.about-banner{width:min(1180px,calc(100% - 80px));margin:0 auto 76px;padding:8px;border:1px solid color-mix(in srgb,var(--primary) 64%,transparent);border-radius:26px;background:linear-gradient(145deg,var(--accent) 0%,var(--primary) 37%,var(--dark) 100%);box-shadow:0 11px 0 color-mix(in srgb,var(--primary) 72%,#000),0 24px 42px rgba(20,20,20,.18)}
.about-banner-photo{height:clamp(300px,34vw,460px);border:1px solid rgba(255,255,255,.84);border-radius:19px;background-size:cover;background-position:center;background-repeat:no-repeat}
/* Reviews — dark summary bar */
.review-panel{max-width:1180px;margin:44px auto 0}
.review-summary{display:flex;align-items:center;justify-content:space-between;gap:24px;padding:32px 38px;border:1px solid color-mix(in srgb,var(--primary) 55%,transparent);border-radius:23px;background:linear-gradient(120deg,var(--dark) 0%,color-mix(in srgb,var(--dark) 82%,var(--primary)) 63%,var(--primary) 130%);box-shadow:0 18px 38px rgba(20,20,20,.18);color:#fff}
.review-kicker{color:rgba(255,255,255,.8);font-size:14px;font-weight:700;letter-spacing:.035em}
.review-summary strong{display:flex;align-items:center;gap:16px;margin-top:8px}
.review-summary strong em{font-size:50px;font-style:normal;font-weight:780;letter-spacing:-.075em;line-height:.95}
.review-stars{color:#ffca42;font-size:24px;letter-spacing:3px}
.review-summary small{display:block;margin-top:8px;color:rgba(255,255,255,.76);font-size:14px}
.review-summary .btn{background:#fff;box-shadow:0 8px 0 rgba(20,20,20,.22);text-transform:none;font-size:14px}
/* Contact CTA — photo right, copy left, support badge */
.contact-panel{position:relative;isolation:isolate;overflow:hidden;width:min(1180px,calc(100% - 80px));min-height:430px;margin:78px auto;border:1px solid color-mix(in srgb,var(--primary) 45%,transparent);border-radius:26px;background:linear-gradient(104deg,var(--dark) 0%,color-mix(in srgb,var(--dark) 85%,var(--primary)) 58%,color-mix(in srgb,var(--primary) 70%,#000) 100%);box-shadow:0 21px 48px rgba(20,20,20,.16)}
.contact-photo{position:absolute;z-index:0;inset:0 0 0 auto;width:51%;background-image:var(--hero-d);background-size:cover;background-position:78% center;background-repeat:no-repeat}
.contact-photo::before{content:"";position:absolute;inset:0;background:linear-gradient(90deg,var(--dark) 0%,transparent 34%)}
.contact-copy{position:relative;z-index:1;width:min(590px,62%);padding:70px 64px;color:#fff}
.contact-eyebrow{color:var(--accent);font-size:13px;font-weight:800;letter-spacing:.12em;text-transform:uppercase;margin-bottom:14px}
.contact-copy h2{max-width:12ch;font-size:clamp(36px,3.3vw,49px);font-weight:760;letter-spacing:-.055em;line-height:1.04}
.contact-copy p{max-width:53ch;margin-top:17px;color:rgba(255,255,255,.84);font-size:16px;line-height:1.52}
.contact-copy .btn{margin-top:28px;min-width:254px}
.support-badge{position:absolute;z-index:2;right:44px;bottom:42px;width:238px;padding:18px 17px;border-radius:16px;background:linear-gradient(110deg,var(--accent),var(--primary));color:#1a1a1a;font-size:15px;font-weight:750;line-height:1.25;text-align:center;text-decoration:none;box-shadow:0 12px 28px rgba(0,0,0,.2)}
/* Local map */
.local-map{display:grid;grid-template-columns:minmax(240px,.85fr) minmax(360px,1.15fr);overflow:hidden;border:1px solid color-mix(in srgb,var(--primary) 36%,transparent);border-radius:20px;background:#fff;box-shadow:0 15px 34px rgba(20,20,20,.1);margin-top:44px}
.local-copy{display:flex;flex-direction:column;align-items:flex-start;justify-content:center;padding:42px;background:linear-gradient(145deg,var(--dark),color-mix(in srgb,var(--dark) 80%,var(--primary)));color:#fff}
.local-eyebrow{margin-bottom:10px;color:var(--accent);font-size:12px;font-weight:900;letter-spacing:.14em;text-transform:uppercase}
.local-copy h2{margin:0 0 14px;font-size:34px;line-height:1.05}
.local-copy p{margin:0 0 23px;color:rgba(255,255,255,.84);font-size:15px;line-height:1.5}
.local-copy .btn{text-transform:none;font-size:13px;min-height:44px;padding:11px 17px;box-shadow:none}
.map-frame{width:100%;height:100%;min-height:330px;border:0;display:block}
.local-areas{grid-column:1/-1;display:flex;flex-wrap:wrap;gap:9px;padding:20px 26px 24px;border-top:1px solid rgba(20,20,20,.1)}
.local-areas span{padding:7px 11px;border-radius:999px;background:var(--tint);color:var(--ink);font-size:13px;font-weight:700}
/* FAQ — gradient underline toggles, active gradient */
.faq-head{display:flex;align-items:baseline;gap:26px;flex-wrap:wrap}
.faq-head .faq-word{font-size:clamp(38px,4.5vw,58px);font-weight:800;letter-spacing:-.04em;color:var(--primary)}
.faq-head h2{font-size:clamp(26px,3vw,38px);font-weight:750;letter-spacing:-.03em}
.faq{margin-top:34px}
.faq-item{margin-top:10px;border-bottom:1px solid color-mix(in srgb,var(--primary) 65%,#fff);border-radius:8px 8px 0 0}
.faq-item button{width:100%;display:flex;justify-content:space-between;gap:16px;align-items:center;text-align:left;background:none;border:0;cursor:pointer;padding:24px;font:inherit;font-size:18px;color:#00010f;border-radius:8px 8px 0 0}
.faq-item .chev{flex:none;color:var(--primary);font-size:22px;font-weight:700;transition:transform .2s}
.faq-item.open button{background:linear-gradient(115deg,color-mix(in srgb,var(--primary) 65%,#000),var(--primary));color:#fff;font-weight:600;box-shadow:0 16px 36px color-mix(in srgb,var(--primary) 28%,transparent)}
.faq-item.open .chev{color:#fff;transform:rotate(45deg)}
.faq-panel{display:none;padding:30px 50px;color:rgba(9,1,8,.8);font-size:16px;background:linear-gradient(180deg,color-mix(in srgb,var(--primary) 6%,#fff),#f5f5ff)}
.faq-item.open .faq-panel{display:block}
/* Footer — centred logo, contact row, social pill, legal */
footer.site{background:#fff;padding:64px 20px 40px;text-align:center;border-top:1px solid rgba(20,20,20,.08)}
.footer-logo img{height:78px;width:auto;max-width:300px;object-fit:contain;margin:0 auto}
.footer-copy{margin-top:20px;font-size:15px;color:var(--ink)}
.footer-contacts{margin-top:16px;display:flex;justify-content:center;align-items:center;gap:14px;flex-wrap:wrap;font-size:15px}
.footer-contacts a{color:var(--ink);text-decoration:none;font-weight:600}
.footer-contacts a:hover{color:var(--primary)}
.footer-contacts .sep{color:color-mix(in srgb,var(--primary) 55%,#fff)}
.footer-social{display:inline-flex;min-width:234px;margin:28px auto 6px;padding:13px 17px;align-items:center;justify-content:center;gap:10px;border:1px solid color-mix(in srgb,var(--primary) 65%,transparent);border-radius:14px;background:#fff;color:#1e1a17!important;font-size:13px;font-weight:700;text-decoration:none;box-shadow:0 10px 24px rgba(20,20,20,.1)}
.footer-social svg{width:22px;height:22px;fill:none;stroke:var(--primary);stroke-width:1.9}
.footer-legal{margin-top:22px;display:flex;justify-content:center;gap:28px;flex-wrap:wrap}
.footer-legal a{color:var(--ink);font-size:14px}
.footer-bar{height:6px;margin:36px -20px -40px;background:linear-gradient(90deg,var(--accent),var(--primary))}
/* Legal / listing */
.legal{max-width:820px;padding:60px 22px 80px}
.legal h1{font-size:2.2rem;margin-bottom:18px}
.legal h2{font-size:1.3rem;margin:30px 0 8px}
.legal p{color:var(--muted);margin-bottom:12px}
.listing{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:18px;margin-top:36px}
.listing a{text-decoration:none;color:var(--ink)}
.card{background:#fff;border:1px solid rgba(20,20,20,.1);border-radius:18px;padding:24px;box-shadow:0 11px 27px rgba(20,20,20,.07)}
@media (max-width:1100px){.header-cta{display:none}nav.main{margin-left:auto}}
@media (max-width:900px){
 .service-grid{grid-template-columns:repeat(2,minmax(0,1fr))}
 .reasons-grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:23px}
 .reason-card,.reason-card:nth-child(4),.reason-card:nth-child(5){grid-column:auto}
 .local-map{grid-template-columns:1fr}
 .hero-panel{margin:0 20px;border-radius:40px}
 .hero-content{width:62%;padding-left:40px}
 .social-rail{display:none}
}
@media (max-width:767px){
 .header-in{padding:14px 16px}
 .logo img{height:48px;max-width:200px}
 nav.main{display:none;position:absolute;top:calc(100% + 8px);right:16px;width:min(320px,calc(100vw - 32px));padding:6px;border:1px solid rgba(20,20,20,.14);border-radius:8px;background:#fff;box-shadow:0 18px 40px rgba(20,20,20,.18);z-index:200}
 nav.main.open{display:block}
 nav.main ul{flex-direction:column;gap:0}
 nav.main a{display:block;padding:12px 14px;font-size:15px;border-radius:5px}
 .burger{display:flex}
 .hero-panel{width:calc(100% - 24px);min-height:0;margin:0 auto 28px;border-radius:14px;display:flex;flex-direction:column;justify-content:center;background:var(--dark)}
 .hero-media{display:none}
 .hero-shade{display:none}
 .hero-content{order:1;width:100%;max-width:none;margin:auto;padding:42px 24px;text-align:center}
 .hero-content h1{max-width:13ch;margin:0 auto;font-size:clamp(26px,7.2vw,30px);font-weight:650;line-height:1.08;letter-spacing:-.6px;text-wrap:balance}
 .hero-tagline{font-size:15px}
 .hero-sub{font-size:13px;margin-left:auto;margin-right:auto}
 .checks{gap:9px;margin:18px auto 4px;justify-items:center}
 .checks li{justify-content:center;align-items:center;text-align:center;font-size:12px;line-height:1.38;max-width:32ch}
 .checks svg{margin-top:0}
 .hero-note{margin-left:auto;margin-right:auto;font-size:11px}
 .hero-ctas .btn{width:min(230px,80%);min-height:48px;font-size:12px}
 section.block{padding:52px 0}
 .service-grid{grid-template-columns:1fr;gap:16px;margin-top:30px}
 .service-card{padding:6px 6px 0;border-radius:18px;transform:none}
 .service-photo{aspect-ratio:1.55/1;border-radius:13px 13px 0 0}
 .service-copy{min-height:0;padding:20px 18px 22px}
 .about-panel{width:calc(100% - 24px);min-height:0;margin:36px auto 0;border-radius:14px;flex-direction:column}
 .about-photo{flex:none;height:300px;background-image:var(--hero-m);background-position:center 5%}
 .about-copy{flex:none;padding:28px 22px 30px;text-align:center}
 .about-copy-inner{margin:0 auto}
 .about-copy h2{max-width:12ch;margin:0 auto 12px;font-size:27px}
 .about-intro,.about-copy p{max-width:30ch;margin-left:auto;margin-right:auto;font-size:13px}
 .about-copy h3{font-size:18px}
 .about-copy ul{width:min(100%,290px);margin:0 auto 18px;text-align:left}
 .about-copy li{font-size:13px}
 .about-banner{width:calc(100% - 24px);margin:18px auto 0;padding:6px;border-radius:18px}
 .about-banner-photo{height:clamp(210px,62vw,300px);border-radius:13px}
 section.reasons{padding:60px 14px 56px}
 .reasons-grid{grid-template-columns:1fr;margin-top:52px;gap:22px}
 .reason-card{min-height:0;padding:51px 23px 26px}
 .review-summary{flex-direction:column;align-items:flex-start;padding:27px 23px}
 .review-summary .btn{width:100%}
 .contact-panel{width:calc(100% - 24px);min-height:0;margin:40px auto 0;border-radius:14px}
 .contact-photo{position:relative;width:100%;height:300px;background-image:var(--hero-m);background-position:center 5%}
 .contact-copy{width:100%;padding:42px 22px 28px;text-align:center}
 .contact-copy h2{max-width:15ch;margin:0 auto;font-size:27px}
 .contact-copy p{max-width:31ch;margin-left:auto;margin-right:auto;font-size:14px}
 .support-badge{position:relative;right:auto;bottom:auto;display:block;width:calc(100% - 36px);margin:0 auto 24px}
 .local-copy{padding:30px 24px}
 .local-copy h2{font-size:29px}
 .map-frame{min-height:270px}
 .faq-item button{padding:20px;font-size:16px}
 .faq-panel{padding:20px;font-size:14px}
 .footer-legal a{display:inline-flex;min-height:44px;padding:10px 18px;align-items:center;border:1px solid color-mix(in srgb,var(--primary) 62%,transparent);border-radius:12px;text-decoration:none}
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



SERVICE_IMG_DIR = Path(__file__).resolve().parent / "service-images"

def service_photo_css():
    """Regras .svcimg-<id> unicas, fotos Pexels 1400px embutidas 800x547 q68."""
    rules = []
    seen = []
    for ids in SERVICE_IMAGES.values():
        for photo_id in ids:
            if photo_id not in seen:
                seen.append(photo_id)
    for photo_id in seen:
        src = SERVICE_IMG_DIR / ("%d.jpg" % photo_id)
        img = Image.open(src).convert("RGB")
        target = 800 / 547
        w, h = img.size
        fx, fy = SERVICE_FOCAL.get(photo_id, (0.5, 0.5))
        if w / h > target:
            nw = int(h * target)
            x = min(max(int(w * fx - nw / 2), 0), w - nw)
            img = img.crop((x, 0, x + nw, h))
        else:
            nh = int(w / target)
            y = min(max(int(h * fy - nh / 2), 0), h - nh)
            img = img.crop((0, y, w, y + nh))
        img = img.resize((800, 547), Image.LANCZOS)
        img = ImageEnhance.Color(img).enhance(1.04)
        img = ImageEnhance.Sharpness(img).enhance(1.18)
        rules.append(".svcimg-%d{background-image:url(%s)}"
                     % (photo_id, data_uri_webp(img, 68)))
    return "\n".join(rules)

def banner_photo_css():
    """Regras .bannerimg-<id>, fotos Pexels embutidas 1280x640 q64."""
    rules = []
    for photo_id in BANNER_IMAGES:
        src = SERVICE_IMG_DIR / ("%d.jpg" % photo_id)
        img = Image.open(src).convert("RGB")
        target = 1280 / 640
        w, h = img.size
        fx, fy = BANNER_FOCAL.get(photo_id, (0.5, 0.5))
        if w / h > target:
            nw = int(h * target)
            x = min(max(int(w * fx - nw / 2), 0), w - nw)
            img = img.crop((x, 0, x + nw, h))
        else:
            nh = int(w / target)
            y = min(max(int(h * fy - nh / 2), 0), h - nh)
            img = img.crop((0, y, w, y + nh))
        img = img.resize((1280, 640), Image.LANCZOS)
        img = ImageEnhance.Color(img).enhance(1.04)
        img = ImageEnhance.Sharpness(img).enhance(1.15)
        rules.append(".bannerimg-%d{background-image:url(%s)}"
                     % (photo_id, data_uri_webp(img, 64)))
    return "\n".join(rules)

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

# Centro horizontal real do profissional em cada foto mobile (fracao da
# largura), conferido visualmente na folha de contato das 29 fotos: todos
# ficam um pouco a esquerda do centro, com sobra maior a direita.
MOBILE_SUBJECT_X = {
    "UK0002": 0.44, "UK0003": 0.45, "UK0004": 0.48, "UK0005": 0.43,
    "UK0006": 0.44, "UK0007": 0.44, "UK0008": 0.44, "UK0009": 0.45,
    "UK0010": 0.46, "UK0011": 0.44, "UK0012": 0.45, "UK0013": 0.46,
    "UK0014": 0.46, "UK0015": 0.43, "UK0016": 0.46, "UK0017": 0.43,
    "UK0018": 0.43, "UK0019": 0.47, "UK0020": 0.44, "UK0021": 0.45,
    "UK0022": 0.44, "UK0023": 0.44, "UK0024": 0.44, "UK0025": 0.45,
    "UK0026": 0.47, "UK0027": 0.44, "UK0028": 0.45, "UK0029": 0.48,
    "UK0030": 0.45,
}

def hero_mobile_uri(path, code):
    """Foto mobile (About/CTA): recorte mais fechado, centrado no profissional.

    Mantem 84% da largura em volta do centro real do profissional de cada
    empresa, removendo principalmente a sobra da direita; espacos laterais
    ficam equilibrados e minimos. Altura integral para o cover nao cortar
    cabeca/maos. Leve nitidez para compensar o zoom.
    """
    img = Image.open(path).convert("RGB")
    w, h = img.size
    crop_w = round(w * 0.84)
    cx = MOBILE_SUBJECT_X.get(code, 0.45) * w
    left = min(max(round(cx - crop_w / 2), 0), w - crop_w)
    img = img.crop((left, 0, left + crop_w, h))
    img = ImageEnhance.Sharpness(img).enhance(1.12)
    return data_uri_webp(img, 80), img.size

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
    city = esc(c["city"])
    if "pressure washing" in s:
        return "<b>Pressure washing</b> that makes your property shine in %s." % city
    if "jet washing" in s:
        return "<b>Jet washing</b> that makes your property shine in %s." % city
    return "<b>Exterior cleaning</b> that makes your property shine in %s." % city

# ---------------------------------------------------------------- page
def render_company(c, assets, geo):
    name, city, phone = c["company_name"], c["city"], c["phone"]
    href = phone_href(phone)
    services = c["services"]
    has_reviews = bool(c.get("rating")) and (c.get("review_count") or 0) > 0
    pal = c["palette"]
    # accent for gradients/badges: light tint of primary (template accent is pale)
    accent_light = tint_of(pal["primary"], 0.78)
    style_vars = ("--primary:%s;--accent:%s;--dark:%s;--tint:%s;--hero-d:url(%s);--hero-m:url(%s)"
                  % (pal["primary"], accent_light, pal["dark"], pal["tint"], assets["hero_d"], assets["hero_m"]))

    nav = [("#about", "About"), ("#services", "Services")]
    if has_reviews:
        nav.append(("#reviews", "Reviews"))
    nav.append(("#contact", "Contact"))
    nav_html = "".join('<li><a href="%s">%s</a></li>' % (h, t) for h, t in nav)

    svc_join = join_en(services[:3])
    check_items = [
        "Services include %s" % esc(svc_join),
        "Based in the %s area — local and direct" % esc(city),
        "Call %s for a free quote" % esc(phone),
    ]
    checks = "".join("<li>%s<span>%s</span></li>" % (CHECK, t) for t in check_items)

    cards = []
    variant_seed = int(c["code"][2:]) if c["code"][2:].isdigit() else 0
    for i, s in enumerate(services):
        options = SERVICE_IMAGES.get(s, SERVICE_IMAGES["_default"])
        variant = (variant_seed + i) % len(options)
        svc_class = "svcimg-%d" % options[variant]
        cards.append(
            '<article class="service-card"><div class="service-photo %s" role="img" '
            'aria-label="%s"></div>'
            '<div class="service-copy"><h3>%s</h3><p>%s</p></div></article>'
            % (svc_class, esc(title_service(s)),
               esc(title_service(s)),
               esc(SERVICE_COPY.get(s, "Ask us about %s in the %s area." % (s, city)))))
    service_cards = "\n          ".join(cards)
    banner_class = "bannerimg-%d" % BANNER_IMAGES[variant_seed % len(BANNER_IMAGES)]

    reason_icons = [
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M5 4h4l2 5-2.5 1.5a12 12 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2z"/></svg>',
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h10"/></svg>',
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M12 21s-7-5.5-7-11a7 7 0 1 1 14 0c0 5.5-7 11-7 11z"/><circle cx="12" cy="10" r="2.6"/></svg>',
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M12 3l7 3v5c0 5-3.5 8.5-7 10-3.5-1.5-7-5-7-10V6z"/><path d="M9 12l2 2 4-4"/></svg>',
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M8.5 12.5l2.5 2.5 4.5-5"/></svg>',
    ]
    reason_cards = "\n          ".join(
        '<article class="reason-card"><div class="reason-icon">%s</div>'
        '<span class="reason-index">0%d</span><h3>%s</h3><p>%s</p></article>'
        % (reason_icons[i % len(reason_icons)], i + 1, esc(t), esc(b))
        for i, (t, b) in enumerate(reasons_for(c)))

    audiences = "".join("<li>%s</li>" % esc(title_service(s)) for s in services[:4])
    address = c.get("address_display")
    soc = [("Facebook", c.get("facebook_url")), ("Instagram", c.get("instagram_url"))]
    social_rail = ""
    rail = []
    if c.get("instagram_url"):
        rail.append('<a href="%s" target="_blank" rel="noopener noreferrer" aria-label="%s on Instagram">'
                    '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5"/>'
                    '<circle cx="12" cy="12" r="4"/><circle cx="17.2" cy="6.8" r="1" fill="#fff" stroke="none"/></svg></a>'
                    % (esc(c["instagram_url"]), esc(name)))
    if c.get("facebook_url"):
        rail.append('<a href="%s" target="_blank" rel="noopener noreferrer" aria-label="%s on Facebook">'
                    '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 4h3v4h-3c-.6 0-1 .4-1 1v3h4l-.6 4H14v6h-4v-6H7v-4h3V9c0-2.8 2.2-5 5-5z" fill="#fff" stroke="none"/></svg></a>'
                    % (esc(c["facebook_url"]), esc(name)))
    rail.append('<a href="%s" aria-label="Call %s">'
                '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 4h4l2 5-2.5 1.5a12 12 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2z"/></svg></a>'
                % (href, esc(name)))
    social_rail = '<div class="social-rail">%s</div>' % "".join(rail)

    reviews_html = ""
    if has_reviews:
        rating = float(c["rating"])
        rating_txt = "%.1f" % rating
        n = int(c["review_count"])
        reviews_html = """
  <section class="block" id="reviews" style="padding-bottom:20px">
    <div class="wrap">
      <p class="kicker">Reviews</p>
      <h2 class="section-title">Trusted by customers across %(city)s</h2>
      <div class="review-panel">
        <div class="review-summary">
          <div>
            <span class="review-kicker">Customer rating</span>
            <strong><em>%(rating)s</em><span aria-hidden="true">★★★★★</span></strong>
            <small>Based on %(n)d %(word)s</small>
          </div>
          <a class="btn" href="%(href)s">Call %(phone)s</a>
        </div>
      </div>
    </div>
  </section>""" % {"city": esc(city), "rating": rating_txt, "n": n,
                     "word": "review" if n == 1 else "reviews",
                     "href": href, "phone": esc(phone)}

    maps_query = urllib.parse.quote_plus(address or ("%s, %s" % (name, city)))
    maps_link = "https://www.google.com/maps/search/?api=1&query=" + maps_query
    if address and geo:
        map_html = ('<iframe class="map-frame" title="Map showing the %s area" loading="lazy" '
                    'src="%s"></iframe>' % (esc(city), esc(osm_embed(geo["lat"], geo["lon"]))))
    else:
        map_html = ('<div class="map-frame" style="display:grid;place-items:center;background:var(--tint);'
                    'padding:32px;text-align:center"><p>%s covers the %s area.<br>'
                    'Call <a href="%s">%s</a> to check coverage for your address.</p></div>'
                    % (esc(name), esc(city), href, esc(phone)))
    areas_chips = '<div class="local-areas"><span>%s</span><span>Nearby areas</span></div>' % esc(city)

    faq_html = "\n          ".join(
        '<div class="faq-item"><button type="button" aria-expanded="false">%s'
        '<span class="chev" aria-hidden="true">+</span></button>'
        '<div class="faq-panel"><p>%s</p></div></div>' % (esc(q), esc(a))
        for q, a in faq_for(c))

    footer_social = ""
    if c.get("instagram_url"):
        handle = "@" + c["instagram_url"].rstrip("/").split("/")[-1]
        footer_social = ('<a class="footer-social" href="%s" target="_blank" rel="noopener noreferrer">'
                         '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5"/>'
                         '<circle cx="12" cy="12" r="4"/><circle cx="17.2" cy="6.8" r="1"/></svg>'
                         'Instagram <strong>%s</strong></a>' % (esc(c["instagram_url"]), esc(handle)))
    elif c.get("facebook_url"):
        footer_social = ('<a class="footer-social" href="%s" target="_blank" rel="noopener noreferrer">'
                         'Facebook <strong>%s</strong></a>' % (esc(c["facebook_url"]), esc(name)))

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
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Sora:wght@400;600;700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="../_shared/site.css">
<style>:root{%(vars)s}</style>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="site">
  <div class="header-in">
    <a class="logo" href="#top" aria-label="%(name)s — home"><img src="%(logo)s" alt="%(name)s logo"></a>
    <nav class="main" aria-label="Main menu"><ul>%(nav)s</ul></nav>
    <a class="btn header-cta" href="%(href)s">Request a free estimate</a>
    <button class="burger" type="button" aria-expanded="false" aria-label="Open menu"><span></span><span></span><span></span></button>
  </div>
</header>
<main id="main">
  <div class="hero" id="top">
    <div class="hero-panel">
      <div class="hero-media" aria-hidden="true"></div>
      <div class="hero-shade" aria-hidden="true"></div>
      <div class="hero-content">
        <h1>%(h1)s</h1>
        <p class="hero-tagline">%(tagline)s</p>
        <p class="hero-sub">%(name)s provides professional exterior cleaning for homes and businesses across %(city)s.</p>
        <ul class="checks">%(checks)s</ul>
        <p class="hero-note">Call for a free, no-obligation quote — a quick conversation is often enough to clarify the job and the right next step.</p>
        <div class="hero-ctas"><a class="btn" href="%(href)s">%(phone_icon)sRequest a free estimate</a></div>
      </div>
      %(social_rail)s
    </div>
  </div>

  <section class="block" id="services">
    <div class="wrap">
      <p class="kicker">Our services</p>
      <h2 class="section-title">We clean it all. Thoroughly and properly</h2>
      <p class="lead">From a tired driveway to mossy paths, %(name)s can assess the surface and recommend the right treatment. Exterior cleaning services: %(services_join)s.</p>
      <div class="service-grid">
          %(service_cards)s
      </div>
      <a class="btn service-call" href="%(href)s">Request a free estimate</a>
    </div>
  </section>

  <section class="reasons">
    <p class="kicker">Why choose us</p>
    <h2 class="section-title">What makes %(name)s different?</h2>
    <div class="reasons-grid">
          %(reason_cards)s
    </div>
    <a class="btn reasons-cta" href="%(href)s">Request a free estimate</a>
  </section>

  <section id="about">
    <div class="about-panel">
      <div class="about-photo" role="img" aria-label="Exterior cleaning work by %(name)s"></div>
      <div class="about-copy"><div class="about-copy-inner">
        <span class="about-eyebrow">Local team · %(city)s</span>
        <h2>A local team who cares</h2>
        <p class="about-intro">%(name)s provides professional exterior cleaning across %(city)s.</p>
        <p>Share the surface you want cleaned and your address with the team so they can confirm the appropriate next step and current availability.</p>
        <h3>What we clean</h3>
        <ul>%(audiences)s</ul>
        <p class="about-close">Call <a href="%(href)s" style="color:#fff">%(phone)s</a> to talk through your job.</p>
      </div></div>
    </div>
    <div class="about-banner"><div class="about-banner-photo %(banner_class)s" role="img" aria-label="Clean exterior and driveway"></div></div>
  </section>
%(reviews)s
  <section id="contact">
    <div class="contact-panel">
      <div class="contact-photo" aria-hidden="true"></div>
      <div class="contact-copy">
        <p class="contact-eyebrow">Need exterior cleaning help?</p>
        <h2>Don’t wait for things to get worse!</h2>
        <p>Call us with your address and a short description of the surface. A quick conversation is often enough to clarify the issue and the right next step.</p>
        <a class="btn" href="%(href)s">Request a free estimate</a>
      </div>
      <a class="support-badge" href="%(href)s">Need help with your exterior cleaning?<br>Call %(phone)s</a>
    </div>
  </section>

  <section class="block" style="padding-top:20px">
    <div class="wrap">
      <p class="kicker">Covered areas</p>
      <h2 class="section-title">%(city)s &amp; nearby areas</h2>
      <div class="local-map">
        <div class="local-copy">
          <span class="local-eyebrow">Local to</span>
          <h2>%(city)s &amp; nearby areas</h2>
          <p>%(name)s is based in the %(city)s area and takes on exterior cleaning work locally. Call %(phone)s to check whether your address is covered.</p>
          %(address_block)s
          <a class="btn" href="%(maps)s" target="_blank" rel="noopener noreferrer">Get directions</a>
        </div>
        %(map)s
        %(areas)s
      </div>
    </div>
  </section>

  <section class="block" style="padding-top:20px">
    <div class="wrap">
      <div class="faq-head"><span class="faq-word">Faq</span><h2>Frequently Asked Questions</h2></div>
      <div class="faq">
          %(faq)s
      </div>
    </div>
  </section>
</main>
<footer class="site">
  <span class="footer-logo"><img src="%(logo)s" alt="%(name)s logo"></span>
  <p class="footer-copy">Copyright © <span data-year>%(year)d</span> | %(name)s, %(city)s</p>
  <div class="footer-contacts">
    <span>%(city)s</span><span class="sep">|</span>
    <a href="%(href)s">%(phone)s</a><span class="sep">|</span>
    <a href="%(href)s">Contact the team</a>
    %(social_contact)s
  </div>
  %(footer_social)s
  <div class="footer-legal">
    <a href="../privacy.html">Privacy Policy</a>
    <a href="../terms.html">Terms of Use</a>
  </div>
  <div class="footer-bar"></div>
</footer>
<script src="../_shared/site.js" defer></script>
</body>
</html>
""" % {
        "name": esc(name), "city": esc(city), "phone": esc(phone), "href": href,
        "desc": esc(c["description_en_gb"]), "vars": style_vars,
        "logo": assets["logo"], "hero_d": assets["hero_d"], "hero_m": assets["hero_m"],
        "nav": nav_html, "h1": hero_title(c),
        "tagline": esc("%s — cleaned properly by a local team." % title_service(services[0]) if services else "Cleaned properly by a local team."),
        "services_join": esc(join_en(services)), "checks": checks,
        "service_cards": service_cards, "reason_cards": reason_cards,
        "banner_class": banner_class,
        "audiences": audiences, "social_rail": social_rail,
        "reviews": reviews_html, "map": map_html, "maps": maps_link,
        "areas": areas_chips, "faq": faq_html,
        "phone_icon": PHONE_ICON, "year": year,
        "address_block": ("<p>%s</p>" % esc(address)) if address else "",
        "footer_social": footer_social,
        "social_contact": "".join(
            '<span class="sep">|</span><a href="%s" target="_blank" rel="noopener noreferrer">%s</a>' % (esc(u), n)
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
rebuilt faithful to the Real Washes (UK0001) design: same composition,
section order and spacing, personalised per business. Plain HTML/CSS/JS,
no WordPress/Elementor code, nonces or private endpoints. Every page carries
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
    (OUT / "_shared" / "site.css").write_text(SITE_CSS.strip() + "\n" + service_photo_css() + "\n" + banner_photo_css() + "\n", encoding="utf-8")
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
        hero_m, hero_m_size = hero_mobile_uri(hero_m_src, code)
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
        "Gerado em %s por `build/tools/generate.py` — design refeito fiel ao Real Washes (UK0001): mesma composição/ordem de seções, código limpo e estático, sem WordPress/Elementor/nonces." % date.today().isoformat(),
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
        if "service-photo svcimg-" not in text:
            problems.append("%s: cards de servico sem foto da internet" % r["code"])
        if "../_shared/site.css" not in text or "../_shared/site.js" not in text:
            problems.append("%s: referencia _shared incorreta" % r["code"])
        if text.count("data:image/webp;base64,") < 2:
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
