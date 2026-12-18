# CHATGPT-01 — 2D art: signage, posters, logo, menu art, Steam capsule drafts

**Agent:** ChatGPT (Codex CLI bundled with the ChatGPT desktop app, image generation enabled). **Branch:** `chatgpt/art`. Read `AGENTS.md`, `docs/GDD.md` (§14 look) first. Work **only** in `assets/art/` (+ append to `docs/LOG.md`). Do not touch `assets/` outside `assets/art/` (that is Antigravity's), `scripts/`, `scenes/`, `data/`.

## Goal
Generate the 2D artwork that makes the store feel real and branded. Style: warm, clean, friendly modern grocery branding; brand colours green `#2A6B54`, cream `#F6F2E8`, gold `#E6A93A`, ink `#1F2421`. Store name **Fresh Aisle**. **No real brands, logos, trademarks or real people.** No text other than the exact words given below (spell-check every image; regenerate if letters are wrong).

## Deliverables (PNG, sRGB; exact paths and sizes)
1. `assets/art/logo/fresh_aisle_logo.png` 2048×1024 transparent background: wordmark "FRESH AISLE" with a simple leaf/aisle motif. Also `fresh_aisle_icon.png` 1024×1024 (app icon, no text).
2. **Aisle category signs** (hang above aisles), 1536×512 each, flat graphic with icon + word: `assets/art/signs/sign_dry.png` "PANTRY", `sign_snacks.png` "SNACKS", `sign_drinks.png` "DRINKS", `sign_dairy.png` "DAIRY", `sign_frozen.png` "FROZEN", `sign_produce.png` "FRESH PRODUCE", `sign_bakery.png` "BAKERY", `sign_household.png` "HOUSEHOLD", `sign_checkout.png` "CHECKOUT", `sign_staff_only.png` "STAFF ONLY".
3. **In-store posters**, 1024×1536 portrait: `assets/art/posters/poster_fresh.png` ("FRESH EVERY DAY"), `poster_summer.png` ("SUMMER COOLERS"), `poster_autumn.png` ("HARVEST FAIR"), `poster_winter.png` ("WINTER LIGHTS"), `poster_spring.png` ("SPRING GREENS"), `poster_lowprices.png` ("LOW PRICES, BIG SMILES"), `poster_hiring.png` ("WE'RE HIRING").
4. **Menu / loading backgrounds**, 2560×1440: `assets/art/menu/menu_bg.png` (cosy corner supermarket at golden hour seen from the street, no detailed faces), `loading_1.png` (night store with neon sign), `loading_2.png` (rainy day, warm windows).
5. **Steam capsule drafts** (for review only; the final capsule should be human-made): `assets/art/steam/header_920x430.png`, `capsule_main_1232x706.png`, `capsule_vertical_748x896.png`, `library_hero_3840x1240.png` (no text), `library_capsule_600x900.png`. Generate at the closest supported size, then resize/crop exactly with Python Pillow.
6. `assets/art/MANIFEST.md`: one row per file: path, size, prompt used, generator ("ChatGPT image generation"), date. Required for Steam's AI-generated content disclosure.

## Rules
- Exact pixel sizes (resize/crop with Pillow after generation; keep aspect, no stretching).
- View every image before committing: correct spelling, no artefacts, consistent style across the set.
- Small Conventional Commits on `chatgpt/art`, no co-author trailers. Do not merge. Append a summary to `docs/LOG.md`.
