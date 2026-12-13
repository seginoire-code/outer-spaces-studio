"""Describes the editing dashboard (Decap CMS) at /admin.

Each content/*.json file gets a form with friendly labels. build.py writes the result to
dist/admin/config.yml (JSON is valid YAML, so no extra library is needed).
"""

TEXT_HINT = ("Leave a blank line between paragraphs. Use *italics*, **bold** or [link text](https://example.com). "
             "{name}, {first} and {price_range} fill in automatically from Settings.")
FOCUS_HINT = ("Optional. Which part of the photo to keep when it's cropped: left/right then top/bottom, "
              "e.g. '50% 30%' keeps the upper middle. Leave blank to center.")

def s(name, label, hint=None, required=True):
    f = {"name": name, "label": label, "widget": "string", "required": required}
    if hint: f["hint"] = hint
    return f

def t(name, label, hint=TEXT_HINT, required=True):
    return {"name": name, "label": label, "widget": "text", "required": required, "hint": hint}

def photo(name, label, hint=None):
    return {"name": name, "label": label, "widget": "object", "collapsed": True,
            "summary": "{{fields.image}}", "required": False,
            "hint": hint or "Leave the image empty to show a placeholder.",
            "fields": [
                {"name": "image", "label": "Photo", "widget": "image", "required": False, "choose_url": False,
                 "hint": "Upload any size. The site resizes it automatically."},
                s("alt", "Description for search engines and screen readers",
                  "Describe what's in the photo and where, e.g. 'Couple kissing beside a sandstone tower near Moab, Utah'.", False),
                s("focus", "Crop focus", FOCUS_HINT, False)]}

def photo_list(name, label, hint=None):
    f = photo(name, label, hint)
    return {"name": name, "label": label, "widget": "list", "summary": "{{fields.image}}",
            "hint": hint or "Drag to reorder. Add or remove photos with the buttons.", "fields": f["fields"]}

def items(name, label, hint=None):
    f = {"name": name, "label": label, "widget": "list", "summary": "{{fields.title}}",
         "fields": [s("title", "Title"), t("text", "Text")]}
    if hint: f["hint"] = hint
    return f

def faqs(name="faqs", label="Questions and answers"):
    return {"name": name, "label": label, "widget": "list", "summary": "{{fields.question}}",
            "fields": [s("question", "Question"), t("answer", "Answer")]}

def strings(name, label, hint=None):
    f = {"name": name, "label": label, "widget": "list", "field": s("item", "Item")}
    if hint: f["hint"] = hint
    return f

def seo():
    return [s("seo_title", "Search result title", "Shown in Google results and the browser tab. Keep it under about 60 characters."),
            t("seo_description", "Search result description", "One or two sentences shown under the title in Google. Aim for 150 characters or fewer.")]

def cta_fields(default_note="Leave blank to use the default from Settings."):
    return [s("cta_title", "Closing section heading", default_note, False),
            t("cta_text", "Closing section text", default_note, False)]

def section(label, fields):
    # Decap has no visual section dividers, so labels carry a prefix to group fields.
    for f in fields: f["label"] = f"{label} · {f['label']}"
    return fields

PREFIX = "content/"

def page(name, label, fields):
    return {"name": name, "label": label, "file": f"{PREFIX}{name}.json", "format": "json", "fields": fields}

def packages():
    return {"name": "packages", "label": "Packages", "widget": "list", "summary": "{{fields.name}}",
            "fields": [s("name", "Package name"), strings("items", "What's included")]}

def cms_config(cms, prefix="content/"):
    global PREFIX
    PREFIX = prefix
    pages = [
        page("home", "Homepage", seo()
             + section("Banner", [photo("banner_image", "Banner photo"), s("banner_subtitle", "Line under the business name")])
             + section("Intro", [s("intro_label", "Small label"), s("intro_heading", "Heading"), t("intro_text", "Text"),
                                 items("offers", "Three highlights"), s("intro_button", "Button text"),
                                 photo_list("collage", "Photo row (4 photos)", "The first four photos are shown.")])
             + section("Behind the lens", [photo("about_image", "Main photo (portrait)"), photo("about_image_small", "Small overlapping photo"),
                                           s("about_label", "Small label"), s("about_heading", "Heading"), t("about_text", "Text")])
             + section("Services", [s("services_label", "Small label"), s("services_heading", "Heading"),
                                    photo("elopements_card_image", "Elopements photo"), t("elopements_card_text", "Elopements text"),
                                    photo("weddings_card_image", "Weddings photo"), t("weddings_card_text", "Weddings text"),
                                    photo("families_card_image", "Families photo"), t("families_card_text", "Families text"),
                                    s("price_note", "Pricing note", "{price_range} fills in from Settings.")])
             + section("Highlights", [s("highlights_heading", "Heading"), photo_list("highlights", "Highlight photos"),
                                      s("highlights_button", "Button text")])
             + section("Photo tours", [photo("tours_image", "Main photo"), photo("tours_image_small", "Small overlapping photo"),
                                       s("tours_label", "Small label"), s("tours_heading", "Heading"), t("tours_text", "Text"),
                                       s("tours_button", "Button text")])
             + section("Wide photo band", [photo("band_image", "Wide photo"), s("band_label", "Small label"), s("band_heading", "Heading"),
                                           t("band_text", "Text"), s("band_button", "Button text")])
             + section("Favorite places", [s("places_label", "Small label"), s("places_heading", "Heading"), t("places_text", "Text"),
                                           {"name": "places", "label": "Places", "widget": "list", "summary": "{{fields.name}}",
                                            "fields": [s("name", "Name"), s("detail", "Small detail line", "e.g. '10,910 ft · 1 hr from Durango'"),
                                                       t("text", "Short description")]},
                                           s("places_button", "Button text")])
             + section("FAQ", [s("faq_label", "Small label"), s("faq_heading", "Heading"), faqs()])
             + cta_fields()),
        page("elopements", "Elopements page", seo()
             + section("Banner", [photo("banner_image", "Banner photo"), s("banner_label", "Small label"), s("banner_heading", "Heading"), t("banner_text", "Text")])
             + section("Intro", [s("intro_heading", "Heading"), t("intro_text", "Text"), photo("side_image", "Photo"), s("side_caption", "Photo caption", required=False)])
             + section("What's included", [s("included_label", "Small label"), s("included_heading", "Heading"), items("included", "Included items")])
             + section("How it works", [s("steps_label", "Small label"), s("steps_heading", "Heading"), items("steps", "Steps", "Shown in order, numbered automatically.")])
             + section("Packages", [s("packages_label", "Small label"), s("packages_heading", "Heading"), s("price_note", "Pricing note"), packages()])
             + section("FAQ", [s("faq_label", "Small label"), s("faq_heading", "Heading"), faqs(), t("after_faq", "Line after the questions", required=False)])
             + cta_fields()),
        page("weddings", "Weddings page", seo()
             + section("Banner", [photo("banner_image", "Banner photo"), s("banner_label", "Small label"), s("banner_heading", "Heading"), t("banner_text", "Text")])
             + section("Intro", [s("intro_heading", "Heading"), t("intro_text", "Text"), photo("side_image", "Photo"), s("side_caption", "Photo caption", required=False)])
             + section("Packages", [s("packages_label", "Small label"), s("packages_heading", "Heading"), s("price_note", "Pricing note"), packages()])
             + section("FAQ", [s("faq_label", "Small label"), s("faq_heading", "Heading"), faqs()])
             + cta_fields()),
        page("families", "Families page", seo()
             + section("Banner", [photo("banner_image", "Banner photo"), s("banner_label", "Small label"), s("banner_heading", "Heading"), t("banner_text", "Text")])
             + section("Intro", [s("intro_heading", "Heading"), t("intro_text", "Text"), s("intro_button", "Button text"),
                                 photo("side_image", "Photo"), s("side_caption", "Photo caption", required=False)])
             + section("FAQ", [s("faq_label", "Small label"), s("faq_heading", "Heading"), faqs()])
             + cta_fields()),
        page("locations", "Locations page", seo()
             + section("Top", [s("label", "Small label"), s("heading", "Heading"), t("intro", "Intro")])
             + [{"name": "places", "label": "Locations", "widget": "list", "summary": "{{fields.name}}",
                 "hint": "Each location gets a photo and notes. Drag to reorder.",
                 "fields": [s("name", "Name"),
                            {"name": "image", "label": "Photo", "widget": "image", "required": False, "choose_url": False},
                            s("alt", "Photo description", required=False), s("focus", "Crop focus", FOCUS_HINT, False),
                            strings("facts", "Quick facts", "Short tags like '10,910 ft' or 'Easy access'."),
                            t("text", "Description"), s("best", "Best time", "e.g. 'Best: Sep for aspens'", False)]}]
             + section("FAQ", [s("faq_label", "Small label"), s("faq_heading", "Heading"), faqs()])
             + cta_fields()),
        page("about", "About page", seo()
             + [photo("portrait", "Portrait"), s("portrait_caption", "Portrait caption", required=False),
                s("label", "Small label"), s("heading", "Heading"), t("lede", "Opening line (larger text)"), t("text", "Bio"),
                s("button", "Contact button text"), s("portfolio_button", "Portfolio button text", "Links to the portfolio site set in Settings.")]
             + cta_fields()),
        page("tours", "Photo Tours page", seo()
             + section("Top", [s("label", "Small label"), s("heading", "Heading"), t("intro", "Intro")])
             + section("Story", [photo("image", "Main photo"), photo("image_small", "Small overlapping photo"),
                                 s("story_heading", "Heading"), t("story_text", "Text")])
             + section("Tour types", [s("types_label", "Small label"), s("types_heading", "Heading"), items("types", "Tour types")])
             + section("Included", [s("includes_label", "Small label"), s("includes_heading", "Heading"), s("price_note", "Pricing note"),
                                    items("includes", "Included items", "Shown in order, numbered automatically.")])
             + section("FAQ", [s("faq_label", "Small label"), s("faq_heading", "Heading"), faqs()])
             + cta_fields()),
        page("contact", "Contact page", seo()
             + [s("label", "Small label"), s("heading", "Heading"), t("intro", "Intro"),
                s("based_in", "'Based in' line"), t("thank_you", "Message after someone sends the form")]),
    ]
    settings = {"name": "settings", "label": "Settings", "file": f"{PREFIX}settings.json", "format": "json", "fields": [
        s("name", "Business name", "Used across the whole site. Keep it identical to the Google Business Profile."),
        s("photographer", "Photographer's full name"), s("first", "Photographer's first name"),
        s("phone", "Phone"), s("email", "Email"),
        s("instagram", "Instagram link", "Full address, e.g. https://www.instagram.com/yourhandle", False),
        s("portfolio", "Portfolio site link", required=False),
        s("price_range", "Price range", "Fills in wherever {price_range} appears, e.g. '$500–$1,000 per day'."),
        s("booking_line", "Booking line", "Small text above every closing section, e.g. 'Now booking 2027 & 2028'."),
        s("cta_title", "Default closing heading"), t("cta_text", "Default closing text"),
        t("footer_text", "Footer description"),
        strings("areas", "Areas served", "Shown in the footer and read by Google."),
        s("city", "City"), s("region", "State"), s("zip", "ZIP code"),
        s("domain", "Website address", "Only change this if the domain changes. No trailing slash."),
    ]}
    return {
        "backend": {"name": "github", "repo": cms["repo"], "branch": cms.get("branch", "main"),
                    "commit_messages": {"update": "Update {{collection}} “{{slug}}”", "uploadMedia": "Upload “{{path}}”", "deleteMedia": "Delete “{{path}}”"}},
        "local_backend": True,
        "publish_mode": "simple",
        "site_url": cms.get("site_url", ""),
        "display_url": cms.get("site_url", ""),
        "media_folder": "photos",
        "public_folder": "photos",
        "slug": {"encoding": "ascii", "clean_accents": True, "sanitize_replacement": "-"},
        "collections": [
            {"name": "pages", "label": "Pages", "editor": {"preview": False}, "delete": False, "files": pages},
            {"name": "site", "label": "Settings", "editor": {"preview": False}, "delete": False, "files": [settings]},
        ],
    }
