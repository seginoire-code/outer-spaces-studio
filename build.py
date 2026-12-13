"""Builds the Outer Spaces Studio website from the files in content/ and photos/.

    python3 build.py            -> dist/     (the live site; Netlify runs this automatically)
    python3 build.py --preview  -> preview/  (Claude artifact preview build)

You normally never edit this file. Text and photos are changed in the dashboard at /admin,
which saves to content/*.json and photos/.
"""
import json, random, re, shutil, sys, html, hashlib
from pathlib import Path
from PIL import Image, ImageOps
from cms_schema import cms_config

PREVIEW = "--preview" in sys.argv
ROOT = Path(__file__).parent
OUT = ROOT / ("preview" if PREVIEW else "dist")
FONTS = "https://fonts.googleapis.com/css2?family=Lora:ital@0;1&family=Montserrat:wght@300;400;500&display=swap"
MAX_PX = 2000          # longest edge for published photos (uploads are resized automatically)

# Files may live in folders (content/, photos/, src/) or all at the top level of the repository
# (GitHub's web upload flattens folders). Both layouts work.
CONTENT = ROOT / "content" if (ROOT / "content").is_dir() else ROOT
CONTENT_PREFIX = "content/" if CONTENT != ROOT else ""
STYLE = ROOT / "src" / "style.css" if (ROOT / "src" / "style.css").exists() else ROOT / "style.css"

def find_file(src):
    """Find an uploaded photo whether it sits in photos/ or at the top level."""
    rel = src.lstrip("/")
    for cand in (ROOT / rel, ROOT / Path(rel).name, ROOT / "photos" / Path(rel).name):
        if cand.is_file(): return cand
    return None

def load(name):
    return json.loads((CONTENT / f"{name}.json").read_text())

S = load("settings")
D = S["domain"].rstrip("/")
S["phone_e164"] = "+1" + re.sub(r"\D", "", S["phone"])[-10:]
TOKENS = {k: S[k] for k in ("name", "photographer", "first", "city", "price_range")}

# ---------------------------------------------------------------- text helpers
def tok(s):
    """Replace {name}, {first}, {price_range} ... with values from settings."""
    s = s or ""
    for k, v in TOKENS.items(): s = s.replace("{" + k + "}", v)
    return s

def inline(s):
    """Plain text -> safe HTML with *italic*, **bold** and [link](url)."""
    s = html.escape(tok(s), quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\*(.+?)\*", r"<i>\1</i>", s)
    def link(m):
        url = m.group(2); ext = url.startswith("http")
        return f'<a href="{html.escape(url)}"{" rel=" + chr(34) + "noopener" + chr(34) if ext else ""}>{m.group(1)}</a>'
    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, s)

def paras(s, cls=""):
    c = f' class="{cls}"' if cls else ""
    return "\n".join(f"<p{c}>{inline(p.strip())}</p>" for p in re.split(r"\n\s*\n", tok(s)) if p.strip())

def attr(s): return html.escape(tok(s), quote=True)

# ---------------------------------------------------------------- images
SCENES = {
    "alpine": dict(sky=("#B9B8B1", "#E6DED3"), ridges=["#A3A39A", "#87887E", "#6A6B62", "#4C4C45"], sun="#F1E7D8"),
    "desert": dict(sky=("#D9C6B0", "#EDE2D4"), ridges=["#C9AE8F", "#B39274", "#94765C", "#6E5643"], sun="#F4E6CF", mesa=True),
    "forest": dict(sky=("#C3C3B5", "#E9E3D8"), ridges=["#A3A891", "#868D76", "#6A725D", "#4E5445"], sun="#F2EADB"),
}
def ridge(rng, w, h, base, amp, steps, mesa=False):
    pts, x, y = [], 0, base
    while x <= w:
        if mesa and rng.random() < 0.18:
            top = base - amp * rng.uniform(0.6, 1.0); run = rng.uniform(w * 0.06, w * 0.16)
            pts += [(x, y), (x + run * 0.12, top), (x + run * 0.88, top)]
            x += run; y = base - amp * rng.uniform(0, 0.25)
        else:
            y = min(h, max(base - amp, y + rng.uniform(-amp, amp) * 0.55)); pts.append((x, y)); x += w / steps
    pts.append((w, y))
    return "M0,%d " % h + " ".join("L%.0f,%.0f" % p for p in pts) + " L%d,%d Z" % (w, h)

def placeholder_svg(seed, w, h, label):
    rng = random.Random(seed); s = SCENES[rng.choice(list(SCENES))]
    paths = "".join(f'<path d="{ridge(rng, w, h, h*(0.42+i*0.14), h*(0.16-i*0.025), 9+i*4, s.get("mesa") and i < 3)}" fill="{c}"/>'
                    for i, c in enumerate(s["ridges"]))
    fs = max(16, int(min(w, h) / 42))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" preserveAspectRatio="xMidYMid slice">
<defs><linearGradient id="s" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{s['sky'][0]}"/><stop offset="1" stop-color="{s['sky'][1]}"/></linearGradient></defs>
<rect width="{w}" height="{h}" fill="url(#s)"/><circle cx="{w*0.72:.0f}" cy="{h*0.3:.0f}" r="{min(w,h)*0.07:.0f}" fill="{s['sun']}" opacity=".9"/>{paths}
<text x="{w/2:.0f}" y="{h*0.86:.0f}" text-anchor="middle" font-family="sans-serif" font-size="{fs}" letter-spacing="2" fill="#fff" opacity=".85">ADD A PHOTO</text>
<text x="{w/2:.0f}" y="{h*0.86+fs*1.5:.0f}" text-anchor="middle" font-family="sans-serif" font-size="{fs*0.8:.0f}" fill="#fff" opacity=".85">{html.escape(label)}</text></svg>'''

_done = {}
def publish_photo(src):
    """Resize an uploaded photo, write JPG + WebP into the site, return (name, w, h)."""
    path = find_file(src)
    if not path:
        print("  ! missing photo:", src); return None
    if src in _done: return _done[src]
    stem = re.sub(r"[^a-z0-9-]+", "-", path.stem.lower()).strip("-") or "photo"
    stem += "-" + hashlib.md5(path.read_bytes()).hexdigest()[:6]   # new file content -> new name (no stale cache)
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    im.thumbnail((MAX_PX, MAX_PX), Image.LANCZOS)
    im.save(OUT / "images" / f"{stem}.jpg", quality=82, optimize=True, progressive=True)
    im.save(OUT / "images" / f"{stem}.webp", quality=78)
    _done[src] = (stem, im.width, im.height)
    return _done[src]

def img(p, label="", eager=False, ph_size=(1200, 1500)):
    """p = {"image": "photos/x.jpg", "alt": "...", "focus": "50% 30%"}"""
    p = p or {}
    alt = attr(p.get("alt", ""))
    load = 'fetchpriority="high"' if eager else 'loading="lazy" decoding="async"'
    info = publish_photo(p["image"]) if p.get("image") else None
    if not info:
        seed = label or alt or "photo"
        name = "ph-" + hashlib.md5(seed.encode()).hexdigest()[:8]
        (OUT / "images" / f"{name}.svg").write_text(placeholder_svg(seed, *ph_size, label or "Placeholder"))
        return f'<img src="images/{name}.svg" alt="{alt}" width="{ph_size[0]}" height="{ph_size[1]}" {load}>'
    stem, w, h = info
    focus = (p.get("focus") or "").strip()
    style = f' style="object-position:{html.escape(focus)}"' if re.fullmatch(r"[\w%. -]{1,40}", focus or "-") and focus else ""
    return (f'<picture><source srcset="images/{stem}.webp" type="image/webp">'
            f'<img src="images/{stem}.jpg" alt="{alt}" width="{w}" height="{h}" {load}{style}></picture>')

def img_url(p):
    info = publish_photo(p["image"]) if p and p.get("image") else None
    return f"{D}/images/{info[0]}.jpg" if info else ""

# ---------------------------------------------------------------- shared chrome
NAV = [("index.html", "Home"), ("elopements.html", "Elopements"), ("weddings.html", "Weddings"),
       ("family-photos.html", "Families"), ("locations.html", "Locations"), ("photo-tours.html", "Photo Tours"),
       ("about.html", "About"), ("contact.html", "Contact")]

def header(current, overlay=False):
    links = "".join(f'<a href="{h}"{" aria-current=" + chr(34) + "page" + chr(34) if h == current else ""}>{l}</a>'
                    for h, l in NAV if h != "index.html")
    return f'''<a class="skip" href="#main">Skip to content</a>
<header class="site-header{" overlay" if overlay else ""}"><div class="wrap">
  <button class="menu-toggle" id="menu-toggle" aria-expanded="false" aria-controls="site-nav">Menu</button>
  <nav class="nav" id="site-nav" aria-label="Main">{links}</nav>
</div></header>'''

def footer():
    links = "".join(f'<a href="{h}">{l}</a>' for h, l in NAV)
    ig = f' &nbsp;·&nbsp; <a href="{attr(S["instagram"])}" rel="me">Instagram</a>' if S.get("instagram") else ""
    return f'''<footer class="site-footer"><div class="wrap">
  <a class="brand-text" href="index.html">{inline(S["name"])}</a>
  <nav class="foot-nav" aria-label="Footer">{links}</nav>
  <p>{inline(S["phone"])} &nbsp;·&nbsp; {inline(S["email"])}{ig}</p>
  <p class="foot-areas">{inline(S["footer_text"])} Serving {inline(", ".join(S["areas"]))} and the greater Four Corners region.</p>
  <p class="foot-small">&copy; <span id="yr">2026</span> {inline(S["name"])}</p>
</div></footer>
<script>
(function(){{var t=document.getElementById('menu-toggle'),n=document.getElementById('site-nav');
if(t&&n)t.addEventListener('click',function(){{var o=n.classList.toggle('open');t.setAttribute('aria-expanded',o)}});
var y=document.getElementById('yr');if(y)y.textContent=new Date().getFullYear();
var hero=document.querySelector('.hero-home'),hi=hero&&hero.querySelector('.hero-media img');
if(hi&&!(window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches)){{var tick=false;
function move(){{var h=hero.offsetHeight,s=Math.min(window.scrollY,h);hi.style.transform='translate3d(0,'+(s*0.12).toFixed(1)+'px,0)';tick=false;}}
window.addEventListener('scroll',function(){{if(!tick){{tick=true;requestAnimationFrame(move);}}}},{{passive:true}});move();}}
}})();
</script>'''

# ---------------------------------------------------------------- schema.org
BUSINESS_ID = D + "/#business"
def business_schema():
    home = load("home")
    return {
        "@context": "https://schema.org", "@type": ["ProfessionalService", "LocalBusiness"], "@id": BUSINESS_ID,
        "name": S["name"], "url": D + "/", "image": img_url(home.get("banner_image")),
        "telephone": S["phone_e164"], "email": S["email"], "priceRange": S["price_range"],
        "description": tok(S["footer_text"]) + " Serving the San Juan Mountains and the Four Corners region.",
        "address": {"@type": "PostalAddress", "addressLocality": S["city"], "addressRegion": S["region"], "postalCode": S["zip"], "addressCountry": "US"},
        "geo": {"@type": "GeoCoordinates", "latitude": 37.2753, "longitude": -107.8801},
        "areaServed": [{"@type": "Place", "name": a} for a in S["areas"]] + [{"@type": "Place", "name": "Four Corners region"}],
        "founder": {"@type": "Person", "name": S["photographer"], "jobTitle": "Photographer", "url": S.get("portfolio") or None},
        "sameAs": [u for u in (S.get("instagram"), S.get("portfolio")) if u],
        "knowsAbout": ["Photography tours", "Elopement photography", "Wedding photography", "Family photography", "Adventure elopements", "San Juan Mountains"],
    }

def service_schema(name, desc, path):
    return {"@context": "https://schema.org", "@type": "Service", "name": name, "serviceType": name, "description": desc,
            "provider": {"@id": BUSINESS_ID}, "url": D + "/" + path,
            "areaServed": [{"@type": "Place", "name": a} for a in S["areas"][:8]] + [{"@type": "Place", "name": "Four Corners region"}],
            "offers": {"@type": "Offer", "priceCurrency": "USD", "description": f"Pricing varies by service, typically {S['price_range']}"}}

def faq_schema(faqs):
    return {"@context": "https://schema.org", "@type": "FAQPage",
            "mainEntity": [{"@type": "Question", "name": tok(f["question"]), "acceptedAnswer": {"@type": "Answer", "text": tok(f["answer"])}} for f in faqs]}

def crumbs_schema(name, path):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Home", "item": D + "/"},
        {"@type": "ListItem", "position": 2, "name": name, "item": D + "/" + path}]}

# ---------------------------------------------------------------- building blocks
def faq_html(faqs):
    return '<div class="faq">' + "".join(f"<details><summary>{inline(f['question'])}</summary>{paras(f['answer'])}</details>" for f in faqs) + "</div>"

def crumbs(name): return f'<p class="crumbs"><a href="index.html">Home</a> / {name}</p>'

def head2(label, heading, center=False):
    if center:
        return f'<div class="center prose">{f"<span class={chr(34)}tag{chr(34)}>{inline(label)}</span>" if label else ""}<h2>{inline(heading)}</h2></div>'
    return (f'<span class="tag">{inline(label)}</span>\n  ' if label else "") + f"<h2>{inline(heading)}</h2>"

def cta(c):
    title = c.get("cta_title") or S["cta_title"]; text = c.get("cta_text") or S["cta_text"]
    return f'''<section class="cta"><div class="wrap"><span class="tag">{inline(S["booking_line"])}</span><h2>{inline(title)}</h2>{paras(text)}<a class="btn" href="contact.html">Inquire</a></div></section>'''

def tiles(items, cls="included"):
    return f'<div class="{cls}">' + "".join(f"<div><h3>{inline(i['title'])}</h3>{paras(i['text'])}</div>" for i in items) + "</div>"

def steps(items):
    return '<ol class="steps">' + "".join(f"<li><h3>{inline(i['title'])}</h3>{paras(i['text'])}</li>" for i in items) + "</ol>"

def packages(items):
    return '<div class="pricing">' + "".join(
        f'<div class="plan"><h3>{inline(p["name"])}</h3><ul>{"".join(f"<li>{inline(x)}</li>" for x in p.get("items", []))}</ul></div>' for p in items) + "</div>"

def banner(c, eager=True, short=True, label="Page banner photo"):
    return f'''<section class="hero{" hero-short" if short else ""}">
  <div class="hero-media">{img(c["banner_image"], label, eager, (2400, 1350))}</div>
  <div class="hero-copy"><div class="wrap">
    <span class="tag">{inline(c["banner_label"])}</span>
    <h1>{inline(c["banner_heading"])}</h1>
    {paras(c["banner_text"])}
  </div></div>
</section>'''

# ---------------------------------------------------------------- page shell
def page(path, c, body, schemas, og=None, overlay=None):
    title, desc = tok(c["seo_title"]), tok(c["seo_description"])
    if overlay is None: overlay = body.lstrip().startswith('<section class="hero')
    canon = D + "/" + ("" if path == "index.html" else path)
    ogimg = img_url(og) or img_url(load("home").get("banner_image"))
    ld = "\n".join(f'<script type="application/ld+json">{json.dumps(s, ensure_ascii=False)}</script>' for s in schemas)
    head = f'''<title>{html.escape(title)}</title>
<meta name="claude:viewport-fit-sides" content="cover">
<meta name="description" content="{html.escape(desc)}">
<link rel="canonical" href="{canon}">
<meta property="og:type" content="website"><meta property="og:site_name" content="{attr(S["name"])}">
<meta property="og:title" content="{html.escape(title)}"><meta property="og:description" content="{html.escape(desc)}">
<meta property="og:url" content="{canon}">{f'<meta property="og:image" content="{ogimg}">' if ogimg else ""}
<meta name="twitter:card" content="summary_large_image">
<meta name="geo.region" content="US-CO"><meta name="geo.placename" content="{attr(S["city"])}">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS}">
<link rel="stylesheet" href="style.css">
{ld}'''
    content = f'{header(path, overlay)}\n<main id="main">\n{body}\n</main>\n{footer()}'
    if PREVIEW and path == "index.html":
        return head + "\n" + content
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
{head}
</head>
<body>
{content}
</body>
</html>'''

# ---------------------------------------------------------------- pages
def build_pages():
    pages = {}

    # HOME
    c = load("home")
    pages["index.html"] = page("index.html", c, f'''
<section class="hero hero-home">
  <div class="hero-media">{img(c["banner_image"], "Homepage banner", True, (2400, 1350))}</div>
  <div class="hero-copy"><div class="wrap">
    <h1>{inline(S["name"])}<span class="tag" style="display:block;margin-top:1rem">{inline(c["banner_subtitle"])}</span></h1>
  </div></div>
</section>

<section class="intro"><div class="wrap">
  <div class="prose center">
    <span class="tag">{inline(c["intro_label"])}</span>
    <h2>{inline(c["intro_heading"])}</h2>
    <hr class="rule">
    {paras(c["intro_text"])}
  </div>
  {tiles(c["offers"], "offer")}
  <p style="text-align:center;margin-top:2.5rem"><a class="btn" href="elopements.html">{inline(c["intro_button"])}</a></p>
  <div class="collage">
    {"".join(f'<figure class="c{i+1}">{img(p, f"Collage photo {i+1}")}</figure>' for i, p in enumerate(c["collage"][:4]))}
  </div>
</div></section>

<section style="padding-top:0"><div class="wrap split">
  <div class="overlap"><figure class="o1">{img(c["about_image"], "Portrait of Stephen")}</figure><figure class="o2">{img(c["about_image_small"], "Small photo")}</figure></div>
  <div class="stack">
    <span class="tag">{inline(c["about_label"])}</span>
    <h2>{inline(c["about_heading"])}</h2>
    {paras(c["about_text"])}
    <p><a class="btn" href="about.html">About me</a></p>
  </div>
</div></section>

<section style="padding-top:0"><div class="wrap">
  {head2(c["services_label"], c["services_heading"], True)}
  <div class="services">
    <a class="service" href="elopements.html"><div class="imgbox">{img(c["elopements_card_image"], "Elopements card")}</div><h3>Elopements</h3>{paras(c["elopements_card_text"])}</a>
    <a class="service" href="weddings.html"><div class="imgbox">{img(c["weddings_card_image"], "Weddings card")}</div><h3>Weddings</h3>{paras(c["weddings_card_text"])}</a>
    <a class="service" href="family-photos.html"><div class="imgbox">{img(c["families_card_image"], "Families card")}</div><h3>Families</h3>{paras(c["families_card_text"])}</a>
  </div>
  <p class="price-note" style="margin-top:2.5rem">{inline(c["price_note"])}</p>
</div></section>

<section style="padding-top:0"><div class="wrap">
  <div class="center prose"><h2>{inline(c["highlights_heading"])}</h2></div>
  <div class="gallery">
    {"".join(f"<figure>{img(p, 'Highlight photo')}</figure>" for p in c["highlights"])}
  </div>
  <p style="text-align:center;margin-top:3rem"><a class="btn" href="elopements.html">{inline(c["highlights_button"])}</a></p>
</div></section>

<section class="band"><div class="wrap split">
  <div class="overlap"><figure class="o1">{img(c["tours_image"], "Photo tour photo")}</figure><figure class="o2">{img(c["tours_image_small"], "Photo tour photo")}</figure></div>
  <div class="stack">
    <span class="tag">{inline(c["tours_label"])}</span>
    <h2>{inline(c["tours_heading"])}</h2>
    {paras(c["tours_text"])}
    <p><a class="btn" href="photo-tours.html">{inline(c["tours_button"])}</a></p>
  </div>
</div></section>

<section class="photo-band">
  {img(c["band_image"], "Wide landscape photo", False, (2400, 1300))}<div class="shade"></div>
  <div class="wrap"><span class="tag">{inline(c["band_label"])}</span><h2>{inline(c["band_heading"])}</h2>
  {paras(c["band_text"])}
  <a class="btn light" href="locations.html">{inline(c["band_button"])}</a></div>
</section>

<section><div class="wrap">
  <div class="center prose"><span class="tag">{inline(c["places_label"])}</span><h2>{inline(c["places_heading"])}</h2>
  {paras(c["places_text"])}</div>
  <div class="loc-list">
    {"".join(f'<div class="loc"><span class="elev">{inline(p["detail"])}</span><h3>{inline(p["name"])}</h3>{paras(p["text"])}</div>' for p in c["places"])}
  </div>
  <p style="text-align:center;margin-top:3rem"><a class="btn ghost" href="locations.html">{inline(c["places_button"])}</a></p>
</div></section>

<section><div class="wrap">
  {head2(c["faq_label"], c["faq_heading"], True)}
  {faq_html(c["faqs"])}
</div></section>
{cta(c)}''', [business_schema(), faq_schema(c["faqs"])], og=c["banner_image"])

    # ELOPEMENTS
    c = load("elopements")
    pages["elopements.html"] = page("elopements.html", c, f'''
{banner(c, label="Elopements banner")}

<section><div class="wrap split">
  <div class="prose">
    {crumbs("Elopements")}
    <h2>{inline(c["intro_heading"])}</h2>
    {paras(c["intro_text"])}
  </div>
  <figure>{img(c["side_image"], "Elopement photo")}<figcaption>{inline(c["side_caption"])}</figcaption></figure>
</div></section>

<section style="padding-top:0"><div class="wrap">
  {head2(c["included_label"], c["included_heading"])}
  {tiles(c["included"])}
</div></section>

<section class="band"><div class="wrap">
  {head2(c["steps_label"], c["steps_heading"])}
  {steps(c["steps"])}
</div></section>

<section><div class="wrap">
  {head2(c["packages_label"], c["packages_heading"])}
  <p class="price-note">{inline(c["price_note"])}</p>
  {packages(c["packages"])}
</div></section>

<section style="padding-top:0"><div class="wrap">
  {head2(c["faq_label"], c["faq_heading"])}
  {faq_html(c["faqs"])}
  {paras(c.get("after_faq", ""), "after-faq")}
</div></section>
{cta(c)}''', [service_schema("Elopement photography", "Adventure elopement photography in Durango, the San Juan Mountains and the Four Corners region.", "elopements.html"),
              faq_schema(c["faqs"]), crumbs_schema("Elopements", "elopements.html")], og=c["banner_image"])

    # WEDDINGS
    c = load("weddings")
    pages["weddings.html"] = page("weddings.html", c, f'''
{banner(c, label="Weddings banner")}

<section><div class="wrap split reverse">
  <div class="prose">
    {crumbs("Weddings")}
    <h2>{inline(c["intro_heading"])}</h2>
    {paras(c["intro_text"])}
  </div>
  <figure>{img(c["side_image"], "Wedding photo")}<figcaption>{inline(c["side_caption"])}</figcaption></figure>
</div></section>

<section style="padding-top:0"><div class="wrap">
  {head2(c["packages_label"], c["packages_heading"])}
  <p class="price-note">{inline(c["price_note"])}</p>
  {packages(c["packages"])}
</div></section>

<section style="padding-top:0"><div class="wrap">
  {head2(c["faq_label"], c["faq_heading"])}
  {faq_html(c["faqs"])}
</div></section>
{cta(c)}''', [service_schema("Wedding photography", "Wedding photography in Durango and Southwest Colorado.", "weddings.html"),
              faq_schema(c["faqs"]), crumbs_schema("Weddings", "weddings.html")], og=c["banner_image"])

    # FAMILIES
    c = load("families")
    pages["family-photos.html"] = page("family-photos.html", c, f'''
{banner(c, label="Families banner")}

<section><div class="wrap split">
  <div class="prose">
    {crumbs("Family photos")}
    <h2>{inline(c["intro_heading"])}</h2>
    {paras(c["intro_text"])}
    <p><a class="btn" href="contact.html">{inline(c["intro_button"])}</a></p>
  </div>
  <figure>{img(c["side_image"], "Family photo")}<figcaption>{inline(c["side_caption"])}</figcaption></figure>
</div></section>

<section style="padding-top:0"><div class="wrap">
  {head2(c["faq_label"], c["faq_heading"])}
  {faq_html(c["faqs"])}
</div></section>
{cta(c)}''', [service_schema("Family photography", "Outdoor family photo sessions in Durango, Colorado.", "family-photos.html"),
              faq_schema(c["faqs"]), crumbs_schema("Family photos", "family-photos.html")], og=c["banner_image"])

    # LOCATIONS
    c = load("locations")
    locs = "".join(f'''<article><figure>{img(p, p["name"], ph_size=(1500, 1000))}</figure><div class="stack"><h3>{inline(p["name"])}</h3><div class="facts">{"".join(f"<span>{inline(f)}</span>" for f in p.get("facts", []))}</div>{paras(p["text"])}<p class="tag">{inline(p.get("best", ""))}</p></div></article>''' for p in c["places"])
    pages["locations.html"] = page("locations.html", c, f'''
<section class="page-head"><div class="wrap">
  {crumbs("Locations")}
  <span class="tag">{inline(c["label"])}</span>
  <h1>{inline(c["heading"])}</h1>
  {paras(c["intro"], "lede")}
</div></section>
<section style="padding-top:1rem"><div class="wrap"><div class="guide">{locs}</div></div></section>
<section style="padding-top:0"><div class="wrap">
  {head2(c["faq_label"], c["faq_heading"])}{faq_html(c["faqs"])}
</div></section>
{cta(c)}''', [faq_schema(c["faqs"]), crumbs_schema("Locations", "locations.html")])

    # ABOUT
    c = load("about")
    port = f'<a class="btn ghost" href="{attr(S["portfolio"])}" rel="me">{inline(c["portfolio_button"])}</a>' if S.get("portfolio") else ""
    pages["about.html"] = page("about.html", c, f'''
<section class="page-head"><div class="wrap">{crumbs("About")}</div></section>
<section style="padding-top:1rem"><div class="wrap split">
  <figure>{img(c["portrait"], "Portrait of Stephen")}<figcaption>{inline(c["portrait_caption"])}</figcaption></figure>
  <div class="prose">
    <span class="tag">{inline(c["label"])}</span>
    <h1 style="font-size:clamp(2.2rem,5vw,3.6rem)">{inline(c["heading"])}</h1>
    {paras(c["lede"], "lede")}
    {paras(c["text"])}
    <div style="display:flex;gap:.8rem;flex-wrap:wrap"><a class="btn" href="contact.html">{inline(c["button"])}</a>{port}</div>
  </div>
</div></section>
{cta(c)}''', [business_schema(), crumbs_schema("About", "about.html")], og=c["portrait"])

    # PHOTO TOURS
    c = load("tours")
    pages["photo-tours.html"] = page("photo-tours.html", c, f'''
<section class="page-head"><div class="wrap">
  {crumbs("Photo tours")}
  <span class="tag">{inline(c["label"])}</span>
  <h1>{inline(c["heading"])}</h1>
  {paras(c["intro"], "lede")}
</div></section>

<section style="padding-top:1rem"><div class="wrap split">
  <div class="overlap"><figure class="o1">{img(c["image"], "Photo tour photo")}</figure><figure class="o2">{img(c["image_small"], "Photo tour photo")}</figure></div>
  <div class="prose">
    <h2>{inline(c["story_heading"])}</h2>
    {paras(c["story_text"])}
  </div>
</div></section>

<section class="band"><div class="wrap">
  {head2(c["types_label"], c["types_heading"])}
  {tiles(c["types"])}
</div></section>

<section><div class="wrap">
  {head2(c["includes_label"], c["includes_heading"])}
  <p class="price-note">{inline(c["price_note"])}</p>
  {steps(c["includes"])}
</div></section>

<section style="padding-top:0"><div class="wrap">
  {head2(c["faq_label"], c["faq_heading"])}
  {faq_html(c["faqs"])}
</div></section>
{cta(c)}''', [service_schema("Photography tours", "Private and small-group photography tours to remote places in Southwest Colorado and the Four Corners region.", "photo-tours.html"),
              faq_schema(c["faqs"]), crumbs_schema("Photo tours", "photo-tours.html")], og=c["image"])

    # CONTACT
    c = load("contact")
    form_attrs = 'id="inquiry" novalidate' if PREVIEW else 'id="inquiry" name="inquiry" method="POST" action="thank-you.html" data-netlify="true" netlify-honeypot="company"'
    form_js = '''<script>
document.getElementById('inquiry').addEventListener('submit',function(e){e.preventDefault();
document.getElementById('form-status').textContent='Preview only: on the live site this form sends the inquiry to your inbox.';});
</script>''' if PREVIEW else ""
    pages["contact.html"] = page("contact.html", c, f'''
<section class="page-head"><div class="wrap">{crumbs("Contact")}</div></section>
<section style="padding-top:1rem"><div class="wrap contact-grid">
  <div class="stack">
    <span class="tag">{inline(c["label"])}</span>
    <h1 style="font-size:clamp(2.2rem,5vw,3.6rem)">{inline(c["heading"])}</h1>
    {paras(c["intro"], "lede")}
    <div class="contact-facts">
      <div><span class="tag">Email</span><span>{inline(S["email"])}</span></div>
      <div><span class="tag">Phone / text</span><span>{inline(S["phone"])}</span></div>
      <div><span class="tag">Based in</span><span>{inline(c["based_in"])}</span></div>
    </div>
  </div>
  <form class="inquiry" {form_attrs}>
    <input type="hidden" name="form-name" value="inquiry">
    <p hidden><label>Leave blank <input name="company" id="company"></label></p>
    <label>Your names<input id="names" name="names" autocomplete="name" required></label>
    <label>Email<input id="email" name="email" type="email" autocomplete="email" required></label>
    <label>Phone<input id="phone" name="phone" type="tel" autocomplete="tel"></label>
    <label>Date or season<input id="date" name="date" placeholder="e.g. Sept 2027"></label>
    <label>I’m looking for
      <select id="service" name="service"><option>Elopement</option><option>Wedding</option><option>Family session</option><option>Photography tour</option><option>Something else</option></select></label>
    <label>Guest count<input id="guests" name="guests" inputmode="numeric" placeholder="Just us / 12 / 120"></label>
    <label class="full">Location ideas<input id="location" name="location" placeholder="Molas Pass, Ouray, the desert, not sure yet"></label>
    <label class="full">Tell me about your plans<textarea id="message" name="message"></textarea></label>
    <label class="full">How did you find me?<input id="source" name="source" placeholder="Google, Instagram, a friend, a venue"></label>
    <div class="full"><button class="btn" type="submit">Send inquiry</button></div>
    <p class="form-status" id="form-status" role="status"></p>
  </form>
</div></section>
{form_js}''', [business_schema(), crumbs_schema("Contact", "contact.html")])

    if not PREVIEW:
        ty = {"seo_title": "Thank you | {name}", "seo_description": "Your inquiry was sent."}
        pages["thank-you.html"] = page("thank-you.html", ty,
            f'''<section class="page-head"><div class="wrap"><span class="tag">Inquiry sent</span><h1>Thank you!</h1>{paras(c["thank_you"], "lede")}</div></section>''', [])
    return pages

# ---------------------------------------------------------------- admin dashboard
ADMIN_HTML = '''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>Outer Spaces Studio · Edit site</title>
</head>
<body>
<script src="https://unpkg.com/decap-cms@^3.0.0/dist/decap-cms.js"></script>
</body>
</html>
'''

# ---------------------------------------------------------------- write
def main():
    if OUT.exists(): shutil.rmtree(OUT)
    (OUT / "images").mkdir(parents=True)
    shutil.copy(STYLE, OUT / "style.css")
    pages = build_pages()
    for name, content in pages.items():
        if PREVIEW: content = content.replace(f'href="{D}/"', 'href="index.html"')
        (OUT / name).write_text(content)
    if not PREVIEW:
        (OUT / "admin").mkdir()
        (OUT / "admin" / "index.html").write_text(ADMIN_HTML)
        cms = json.loads((ROOT / "cms.json").read_text())
        (OUT / "admin" / "config.yml").write_text(json.dumps(cms_config(cms, CONTENT_PREFIX), ensure_ascii=False, indent=2))
        urls = [p for p in pages if p != "thank-you.html"]
        (OUT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
            "".join(f"  <url><loc>{D}/{'' if p == 'index.html' else p}</loc></url>\n" for p in urls) + "</urlset>\n")
        (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nDisallow: /thank-you.html\nDisallow: /admin/\n\nSitemap: {D}/sitemap.xml\n")
        (OUT / "_headers").write_text("/images/*\n  Cache-Control: public, max-age=31536000, immutable\n/*.css\n  Cache-Control: public, max-age=3600\n")
    print("built", OUT, len(pages), "pages,", len(_done), "photos")

if __name__ == "__main__":
    main()
