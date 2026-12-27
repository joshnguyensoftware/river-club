---
name: River Club
description: The game manual for a pixel-art poker table that runs in a terminal.
colors:
  navy: "#09121E"
  panel: "#132434"
  felt: "#0D6255"
  paper: "#FFFCF1"
  paper-edge: "#F3ECD9"
  ink: "#132743"
  ruby: "#BE1841"
  gold: "#FFD080"
  mint: "#60F2C1"
  mint-lip: "#1D9B7C"
  felt-mint: "#9FF8D9"
  text: "#EFF7FF"
  muted: "#9CB2C4"
  fold: "#33495F"
  coral: "#FF8990"
  seat-you: "#59F5BE"
  seat-nova: "#C2A0FF"
  seat-otis: "#FFC45D"
  seat-juno: "#FF8AC1"
  seat-ash: "#56E6FF"
  seat-pip: "#B8F76A"
typography:
  display:
    fontFamily: "Jersey 10, ui-monospace, monospace"
    fontSize: "clamp(3.5rem, 26cqi, 9.5rem)"
    fontWeight: 400
    lineHeight: 0.95
  headline:
    fontFamily: "Jersey 10, ui-monospace, monospace"
    fontSize: "clamp(3rem, 13cqi, 4.5rem)"
    fontWeight: 400
    lineHeight: 0.95
  title:
    fontFamily: "Jersey 10, ui-monospace, monospace"
    fontSize: "2.25rem"
    fontWeight: 400
    lineHeight: 1
  action:
    fontFamily: "Jersey 10, ui-monospace, monospace"
    fontSize: "2.1rem"
    fontWeight: 400
    lineHeight: 1
  label:
    fontFamily: "Jersey 10, ui-monospace, monospace"
    fontSize: "1.6rem"
    fontWeight: 400
    lineHeight: 1
  lead:
    fontFamily: "Atkinson Hyperlegible, system-ui, sans-serif"
    fontSize: "1.4rem"
    fontWeight: 400
    lineHeight: 1.45
  body:
    fontFamily: "Atkinson Hyperlegible, system-ui, sans-serif"
    fontSize: "1.125rem"
    fontWeight: 400
    lineHeight: 1.55
  small:
    fontFamily: "Atkinson Hyperlegible, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.55
  code:
    fontFamily: "ui-monospace, SFMono-Regular, Menlo, Consolas, DejaVu Sans Mono, Liberation Mono, monospace"
    fontSize: "1rem"
    fontWeight: 700
    lineHeight: 1.5
rounded:
  sm: "5px"
  md: "8px"
  lg: "10px"
  page: "12px"
  spread: "14px"
spacing:
  xs: "0.5rem"
  sm: "0.75rem"
  md: "1rem"
  lg: "1.25rem"
  xl: "1.75rem"
  page-top: "2.25rem"
  page-inline: "3.25rem"
components:
  button-copy:
    backgroundColor: "{colors.mint}"
    textColor: "{colors.navy}"
    typography: "{typography.action}"
    rounded: "{rounded.md}"
    padding: "0.25rem 1rem"
    height: "3.75rem"
    width: "100%"
  button-copy-done:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
  button-download:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.gold}"
    rounded: "{rounded.md}"
    padding: "0.7rem 1rem"
  button-download-hover:
    backgroundColor: "{colors.navy}"
  command-block:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
    typography: "{typography.code}"
    rounded: "{rounded.md}"
    padding: "0.85rem 1rem"
  command-block-on-dark:
    backgroundColor: "{colors.navy}"
  kbd-inline:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.gold}"
    rounded: "{rounded.sm}"
    padding: "0 0.4em"
  keycap:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.navy}"
    rounded: "{rounded.md}"
    size: "3.25rem"
  page-paper:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    padding: "2.25rem 3.25rem 3.25rem"
  page-felt:
    backgroundColor: "{colors.felt}"
    textColor: "{colors.text}"
  page-night:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.text}"
  note:
    textColor: "{colors.ink}"
    typography: "{typography.small}"
    rounded: "{rounded.lg}"
    padding: "0.7rem 1rem"
  thumb-tab:
    textColor: "{colors.navy}"
    typography: "{typography.label}"
    width: "2.25rem"
    height: "7rem"
  thumb-tab-current:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    width: "4rem"
---

# Design System: River Club

## Overview

**Creative North Star: "The Game Manual"**

The page is River Club's printed manual, lying open on the game's own navy. Installing is step one of playing, so instructions are laid out as numbered booklet pages with a fore edge of thumb tabs, and the game itself supplies the decoration: its pixel portraits, its cards, its screenshot and its six seat colors.

The material is paper, felt and night stock. Headings and names are set in pixel lettering; sentences are set in a highly legible sans so a friend can follow them while typing into a terminal. Color is saturated and flat, and depth only describes the booklet as an object.

It refuses the casino-felt hero with feature cards. Felt is one page stock among three, not a backdrop for marketing.

**Key Characteristics:**
- Two-page spreads with a shaded gutter and folio numbers
- Colored thumb tabs that mark the open section
- Gold pixel lettering on felt and night, ruby on paper
- Navy command blocks and a physical mint Copy key
- Pixel art from the game, rendered with hard edges

## Colors

A deep navy desk, three page stocks, and the game's own bright accents.

### Primary
- **Felt Green** (`felt`): the inside cover and the screenshot page.
- **Call Mint** (`mint`): the Copy key and the check/call keycap. `mint-lip` is the Copy key's bottom edge.

### Secondary
- **Pixel Gold** (`gold`): the wordmark, headings on felt and night, inline key text, text selection, the raise keycap and focus rings on dark.
- **Card Ruby** (`ruby`): headings on paper, step numerals, the copied mark and focus rings on paper.

### Tertiary
- **Seat Colors** (`seat-you`, `seat-nova`, `seat-otis`, `seat-juno`, `seat-ash`, `seat-pip`): each player's name on the cover. The same hues fill the thumb tabs.
- **All-in Coral** (`coral`): the all-in keycap and the last thumb tab.
- **Fold Slate** (`fold`): the fold keycap, outlined in `muted`.

### Neutral
- **Table Navy** (`navy`): page background, text on bright fills, command blocks on dark pages, the screenshot frame.
- **Night Stock** (`panel`): the dark reference page.
- **Card White** (`paper`): the default page stock, default keycaps and the current tab.
- **Card Edge** (`paper-edge`): the lower edge of the drawn playing cards.
- **Ink** (`ink`): text, rules and command blocks on paper.
- **Table Text** (`text`): body text on felt and night.
- **Felt Mint** (`felt-mint`): the emphasized secondary line on felt.
- **Muted Slate** (`muted`): footer text on navy.

### Named Rules

**The Three Stocks Rule.** A page is paper, felt or night, and it sits on navy. Paper takes ink text and ruby headings; felt and night take table text and gold headings.

**The Seats Are Signals Rule.** Seat colors identify a player or a section. On felt, set a name in its pure seat color at 24px or larger; below that, mix it 60% with white so it stays readable.

## Typography

**Display Font:** Jersey 10 (with ui-monospace, monospace), self-hosted, weight 400
**Body Font:** Atkinson Hyperlegible (with system-ui, sans-serif), self-hosted, weights 400 and 700
**Mono Font:** the system monospace stack, weight 700

**Character:** Jersey 10 carries the game's pixel voice. Atkinson Hyperlegible keeps the instructions plain and unmistakable.

### Hierarchy
- **Display** (400, `clamp(3.5rem, 26cqi, 9.5rem)`, 0.95): the wordmark, one line, sized to its page.
- **Headline** (400, `clamp(3rem, 13cqi, 4.5rem)`, 0.95): one per page.
- **Title** (400, 2.25rem, 1): subsections and player names.
- **Action** (400, 2.1rem, 1): the Copy key; the download button uses 2rem at 1.1.
- **Label** (400, 1.6rem, 1): thumb tabs and folios; tabs drop to 1.2rem in the top strip.
- **Lead** (400, 1.4rem, 1.45, max 32rem): the cover's one-sentence pitch.
- **Body** (400, 1.125rem, 1.55): instructions.
- **Small** (400, 1rem, 1.55): caveats, the requirements note, footer.
- **Code** (700, 1rem, 1.5): commands.

Step numerals are Jersey 10 at 3.25rem in ruby. Headings use `text-wrap: balance`; paragraphs use `text-wrap: pretty`.

### Named Rules

**The Pixel Speaks Short Rule.** Jersey 10 is for names, headings, numerals, key legends and control labels. Sentences are Atkinson Hyperlegible.

**The Typed Things Rule.** Monospace is for what the reader types or presses.

## Layout

A booklet and its fore edge: a two-column grid of `minmax(0, 1fr)` and a 3.25rem tab rail, capped at 86rem and centered, with 1.75rem above and 1.25rem at the sides. Each spread is two equal pages separated from the next by 1.75rem. The first spread fills the viewport (`min(52.75rem, 100vh - 3.5rem)`).

Pages pad 2.25rem top and 3.25rem elsewhere, and are size containers, so the wordmark and headlines scale to the page. A folio sits 1rem from the bottom on the outer corner. Vertical rhythm runs in 0.5, 0.75, 1 and 1.5rem steps.

- **Up to 62rem:** spreads become single rounded pages 0.5rem apart, the tab rail becomes a sticky horizontal strip on navy, and the cast moves to one row of six.
- **Container up to 30rem:** step commands and the Copy key outdent to the full page width.
- **Up to 26rem:** keys go to one column and command text shrinks to 0.9rem.
- **Up to 22.5rem:** tabs wrap to three per row.
- **Short desktop (under 52rem and 46rem tall):** the cover tightens its portraits and spacing.

### Named Rules

**The One Question Rule.** Each page answers one question under one headline.

**The Line Stands Alone Rule.** A command gets its own block, never a place inside a sentence when the reader is meant to paste it.

## Elevation & Depth

Flat color on a physical object. Shadows show the gutter, a tab pulled forward, and things laid on a page.

### Shadow Vocabulary
- **Left gutter** (`box-shadow: inset -34px 0 40px -30px rgba(0,0,0,.35)`): left paper page; felt uses `-24px` spread and `.6` alpha.
- **Right gutter** (`box-shadow: inset 34px 0 40px -30px rgba(0,0,0,.3)`): right page.
- **Lifted tab** (`box-shadow: 0 6px 16px rgba(0,0,0,.5)`): the current tab on desktop.
- **Laid photo** (`box-shadow: 0 18px 40px rgba(0,0,0,.45)`): the screenshot.
- **Laid cards** (`filter: drop-shadow(0 10px 12px rgba(0,0,0,.35))`): the two-card hand, fanned at 6 degrees each way.

Gutter and tab shadows are removed below 62rem, where pages are separate sheets.

### Named Rules

**The Object Rule.** A shadow has to describe the booklet or something resting on it. Text, notes and keycaps stay flat.

## Shapes

Gently rounded paper, hard-edged pixels. Switch choices use 3px; inline keys 5px; command blocks, buttons and keycaps 8px; tabs, the note box and the screenshot 10px; single-column pages 12px; desktop spreads 14px on the outer shell only. Rules and outlines are 3px solid; the screenshot frame is 4px navy. Portraits and cards are inline SVG with `shape-rendering="crispEdges"`, square and unclipped.

## Components

### Buttons
Chunky, pressable keys.
- **Copy:** full width, 3.75rem minimum, mint with a 3px mint border and a 7px `mint-lip` bottom edge. Hover brightens by 8%. Active shrinks the edge to 3px and drops 4px. Done turns paper with an ink border, shows a drawn check and stamps in from 1.06 scale, then resets after 2.5 seconds. It is hidden without JavaScript.
- **Windows download:** the same mint key as Copy; it is that view's primary action, and the PowerShell line's Copy key steps down to paper with an ink border, 3rem tall.
- **System switch:** two pixel-lettered choices inside a 3px ink frame with a 3px inset; the pressed one is ink with paper text. It preselects the visitor's system, shows one installer at a time, and is hidden without JavaScript, where both installers show under their own titles.
- **Download:** an ink block with gold pixel lettering, full width; hover darkens to navy and underlines.

### Chips
Keys. Inline `kbd` is ink with gold monospace (paper with navy on the night page). The key list uses 3.25rem pixel-lettered keycaps beside plain labels; action keys take their action color (mint, fold slate, gold, coral).

### Cards / Containers
Pages are the containers. The one boxed element inside a page is the note: a 3px ink outline, 10px corners, small text. A 3px ink rule sets off the closing aside on the first instructions page.

### Navigation
Thumb tabs. On desktop they are vertical lettering on a sticky fore-edge rail, rounded on the outer side, each filled with its own color. Hover pulls a tab out to 2.75rem. The current tab turns paper, widens to 4rem over the page edge and keeps its color as a 0.5rem border on three sides; both tabs of a side-by-side spread can be current. In the top strip they are horizontal, 2.75rem tall, and the current one has a 3px colored border.

### Command Block
Ink with bold paper monospace that wraps rather than scrolls; navy on felt and night pages.

### Numbered Steps
Large ruby pixel numerals hang in a 3rem margin. Copying a command replaces step one's numeral with a boxed ruby check that stays.

### The Cast
Six 8×8 portraits, each named in its seat color, three across on the cover and six across on narrow screens. On load each drops 1.5rem into its seat, 0.06s apart over 0.5s with `cubic-bezier(.16, 1, .3, 1)`.

### Focus and Motion
Focus is a 3px outline offset 3px, ruby on paper and gold on dark. `prefers-reduced-motion` removes animations, transitions and smooth scrolling.

## Do's and Don'ts

### Do:
- **Do** lay new content out as a manual page on one of the three stocks, with one headline.
- **Do** use the game's own portraits, card faces, screenshot and palette as imagery.
- **Do** tint secondary text on felt from the felt's own hue (`felt-mint`).
- **Do** self-host fonts; the page requests nothing from other sites.
- **Do** keep render edges crisp on pixel art.

### Don't:
- **Don't** build a casino-felt hero with feature cards.
- **Don't** set sentences in Jersey 10.
- **Don't** set gold or mint text directly on paper.
- **Don't** add hard offset box shadows; the Copy key's lip is a bottom border that collapses when pressed.
- **Don't** nest boxed panels inside a page.
