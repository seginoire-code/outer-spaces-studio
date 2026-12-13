# Outer Spaces Studio website

## Editing the site (for Stephen)

1. Go to **https://outerspacesstudio.com/admin** and click **Login with GitHub**.
2. Open **Pages** to edit any page, or **Settings** for the business name, phone, email, price range and areas served.
3. Make your changes and click **Publish → Publish now**.
4. The live site updates by itself in about 1–2 minutes.

**Photos:** click any photo field and upload from your computer. Any size works; the site resizes photos automatically. JPGs exported at around 2500–3000 px wide (under 20 MB) upload fastest. Always fill in the description: say what's in the photo and where (for example, "Couple kissing beside a sandstone tower near Moab, Utah"). Google reads it.

**Crop focus:** if a photo crops badly, enter where to keep it, left/right then top/bottom. "50% 30%" keeps the upper middle; "30% 60%" keeps the lower left. Leave it blank to center.

**Text:** leave a blank line between paragraphs. `*italics*`, `**bold**` and `[link text](https://example.com)` work. `{name}`, `{first}` and `{price_range}` fill in automatically from Settings.

**Placeholders:** any photo field left empty shows an "ADD A PHOTO" placeholder on the site.

## One-time setup

1. **GitHub:** create a repository named `outer-spaces-studio` and upload everything in this folder.
2. **cms.json:** replace `YOUR-GITHUB-USERNAME` with the account that owns the repository.
3. **Netlify:** Add new site → Import an existing project → GitHub → pick the repository. The settings come from `netlify.toml` (build command `python3 build.py`, publish folder `dist`).
4. **GitHub sign-in for the dashboard:**
   - In GitHub, go to Settings → Developer settings → OAuth Apps → New OAuth App.
   - Use Homepage URL `https://outerspacesstudio.com` and Authorization callback URL `https://api.netlify.com/auth/done`.
   - Copy the Client ID and generate a Client Secret.
   - In Netlify, open the site, find the OAuth section under Access & security, choose Install provider → GitHub, and paste both values.
5. **Editors:** anyone who should edit the site needs a GitHub account with write access to the repository (repository Settings → Collaborators).

## Files

- `content/*.json`: all text and photo choices (the dashboard edits these)
- `photos/`: uploaded photos (originals)
- `src/style.css`: design
- `build.py`, `cms_schema.py`: build the site and the dashboard. You normally never edit these.
- Run `python3 build.py` locally to build into `dist/` (needs Python 3 and `pip install Pillow`).
