---
name: AlgoStakes
description: A night-observation console for verifiable multi-agent market forecasts.
colors:
  canvas: "#070B12"
  panel: "#0E1622"
  raised: "#131E2C"
  line: "#1E2B3A"
  line-strong: "#2C3B4E"
  chalk: "#E9EFF5"
  muted: "#8FA1B5"
  accent: "#6E8CFF"
  accent-hover: "#9DB4FF"
  positive: "#2FD39B"
  negative: "#FF6B72"
  annotation: "#F2B65A"
typography:
  display:
    fontFamily: "IBM Plex Sans, ui-sans-serif, system-ui, sans-serif"
    fontSize: "22px"
    fontWeight: 600
    lineHeight: "33px"
    letterSpacing: "-0.025em"
  headline:
    fontFamily: "IBM Plex Sans, ui-sans-serif, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 600
    lineHeight: "20px"
  body:
    fontFamily: "IBM Plex Sans, ui-sans-serif, system-ui, sans-serif"
    fontSize: "16px"
    fontWeight: 400
    lineHeight: "24px"
  label:
    fontFamily: "IBM Plex Sans, ui-sans-serif, system-ui, sans-serif"
    fontSize: "11px"
    fontWeight: 600
    lineHeight: "16.5px"
    letterSpacing: "0.14em"
  mono:
    fontFamily: "IBM Plex Mono, ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
    fontSize: "11px"
    fontWeight: 400
    lineHeight: "16.5px"
    letterSpacing: "-0.025em"
rounded:
  sm: "6px"
  md: "8px"
  panel: "14px"
spacing:
  sm: "8px"
  md: "16px"
  lg: "24px"
  xl: "32px"
components:
  button-primary:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.canvas}"
    typography: "600 14px/20px IBM Plex Sans, sans-serif"
    rounded: "{rounded.md}"
    padding: "10px 16px"
  button-quiet:
    backgroundColor: "{colors.raised}"
    textColor: "{colors.chalk}"
    typography: "600 12px/18px IBM Plex Sans, sans-serif"
    rounded: "{rounded.md}"
    padding: "8px 14px"
  chip:
    backgroundColor: "{colors.canvas}"
    textColor: "{colors.muted}"
    typography: "600 11px/16.5px IBM Plex Sans, sans-serif"
    rounded: "{rounded.sm}"
    padding: "2px 8px"
  panel:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.chalk}"
    rounded: "{rounded.panel}"
  input:
    backgroundColor: "{colors.canvas}"
    textColor: "{colors.chalk}"
    typography: "400 12px/16px IBM Plex Mono, monospace"
    rounded: "{rounded.md}"
    padding: "8px 12px"
---

# Design System: AlgoStakes

## Overview

**Creative North Star: "Night ephemeris"**

AlgoStakes reads like an observation console rather than a consumer finance app. A deep navy field, hairline coordinate rules, tabular numerals, and plotted gridlines make the interface recognizable even with copy removed. The system is information-dense but never decorative: every tint, border, and numeral has a job in helping a trader decide whether a forecast can be trusted.

The palette is deliberately narrow. Indigo is the only action voice, emerald and red are reserved for signed movement, and amber is an annotation marker. Everything else is a navy-tinted neutral. Depth is quiet and ambient; hierarchy comes from spacing, weight, rule weight, and the size of numerals. Motion is present only where a state changes — progress, loading, focus, and disclosure — and never as a section-by-section entrance.

**Key Characteristics:**
- Deep navy ground with hairline borders and restrained ambient shadow.
- Tabular IBM Plex Mono numerals for every measurement and identifier.
- IBM Plex Sans for copy, with a compact 11px uppercase label voice.
- Dense but readable panels; no nested cards or equal-size icon tiles.
- Semantic colour is scarce and non-overlapping.
- Mobile uses a bottom navigation rail; desktop uses a fixed left rail.

## Colors

The palette is a single dark, navy-tinted family with one action accent and three strictly semantic signal colours.

### Primary
- **Signal Indigo** (#6E8CFF): Primary actions, active navigation, links, focus, and plotted series emphasis. Hover lifts to #9DB4FF.

### Neutral
- **Observation Canvas** (#070B12): The page ground and the darkest inset surfaces.
- **Instrument Panel** (#0E1622): Primary panel surface.
- **Raised Instrument** (#131E2C): Controls, quiet buttons, and inset treatments.
- **Coordinate Hairline** (#1E2B3A): Default borders and dividers.
- **Coordinate Hairline Strong** (#2C3B4E): Hover borders and stronger rules.
- **Chalk** (#E9EFF5): Primary text and high-emphasis numerals.
- **Muted Chalk** (#8FA1B5): Secondary text, labels, placeholders, and inactive navigation.

### Semantic
- **Positive Movement** (#2FD39B): Bullish direction and positive change only.
- **Negative Movement** (#FF6B72): Bearish direction and negative change only.
- **Annotation Amber** (#F2B65A): Selection and explanatory annotation only.

### Named Rules
**The One Voice Rule.** Indigo is the only action colour. Emerald and red never decorate; amber never signals an action.

**The Hairline Rule.** Structure is drawn with 1px borders. A thicker rule means emphasis, not decoration.

## Typography

**Display Font:** IBM Plex Sans (with IBM Plex Sans, ui-sans-serif, system-ui fallback)  
**Body Font:** IBM Plex Sans (with IBM Plex Sans, ui-sans-serif, system-ui fallback)  
**Label/Mono Font:** IBM Plex Mono (with ui-monospace, SFMono-Regular, Menlo fallback)

**Character:** Plex Sans is direct and lightly technical without becoming mechanical. Plex Mono gives prices, probabilities, hashes, and identifiers the steadiness of instrument readouts. The pairing favours legibility over personality.

### Hierarchy
- **Display** (600, 22px/33px, -0.025em): The single page title in the utility header.
- **Headline** (600, 14px/20px): Panel titles and active navigation items.
- **Title** (600, 13px/19.5px): Specialist names and compact list headings.
- **Body** (400, 16px/24px): Primary copy; dense supporting copy uses 12–13px with relaxed leading.
- **Label** (600, 11px/16.5px, 0.14em, uppercase): Data labels and structural section markers.
- **Mono** (400, 11px/16.5px, -0.025em): Measurements, identifiers, timestamps, and tabular data.

### Named Rules
**The Ledger Rule.** Every number that can be compared uses `font-variant-numeric: tabular-nums` and the mono face.

**The Eleven-Pixel Floor Rule.** Functional text never drops below 11px. Dense does not mean illegible.

## Layout

The desktop shell is a fixed 216px left rail plus a sticky utility header. The content column is capped at 1600px and uses 16px gutters on small screens, 24px at `sm`, and 32px at `lg`. The lead forecast area uses a roughly two-thirds / one-third split at desktop width and collapses to a single column below `lg`.

Spacing is rhythm-based: 8px inside tight control groups, 16px between related blocks, 24px between panel sections, and 32–36px between major sections. Panels use 20px horizontal padding and 16–20px vertical padding. Tables are allowed to scroll horizontally inside their panel rather than forcing the document to overflow.

At mobile widths the left rail is replaced by a fixed six-item bottom navigation bar, the header wraps into two rows, and all major grids stack. No content depends on hover to remain reachable.

## Elevation & Depth

The system is flat by default. Depth comes from surface tint (#070B12 → #0E1622 → #131E2C), 1px borders, and a single ambient panel shadow with a small hard offset and wide soft blur. Shadows never become coloured halos or sticker-like blocks.

### Shadow Vocabulary
- **Panel** (`0 1px 2px rgba(0,0,0,.35), 0 12px 32px -18px rgba(0,0,0,.8)`): Default elevation for top-level panels.
- **Lift** (`0 8px 28px -12px rgba(0,0,0,.75)`): Used for the verification dialog.

### Named Rules
**The Flat-By-Default Rule.** Raise a surface only when it is a top-level panel or a protected overlay. Inset content stays flat.

## Shapes

Corners are small and instrument-like: 6px for chips, 8px for buttons and inputs, and 14px for top-level panels. Borders are 1px hairlines. There are no half-capsules, no hard offset shadows, and no one-sided accent bars. Selection is shown with a full border tint or a background wash, never a decorative stripe.

## Components

### Buttons
- **Shape:** Moderately rounded (8px).
- **Primary:** Indigo background, canvas text, 10px × 16px padding, 14px/600 label.
- **Hover / Focus:** Background lifts to #9DB4FF; focus-visible adds a 2px indigo outline with 2px offset.
- **Secondary / Quiet:** Raised background, hairline border, chalk text, 12px/600 label; hover strengthens the border and lightens the surface.
- **Disabled:** 45% opacity and no hover shift.

### Chips
- **Style:** Canvas background, hairline border, muted text, 6px radius, 11px/600 label.
- **State:** Semantic chips tint border, background, and text together; no icon is added solely for decoration.

### Cards / Containers
- **Corner Style:** 14px top-level panels; no nested cards.
- **Background:** Instrument Panel (#0E1622); inset areas use canvas or raised tints without a second card border.
- **Shadow Strategy:** Ambient panel shadow only; inset rows are separated by hairlines.
- **Border:** 1px Coordinate Hairline (#1E2B3A).
- **Internal Padding:** 20px horizontal; 16–20px vertical.

### Inputs / Fields
- **Style:** Canvas background, hairline border, 8px radius, mono numerals, 12px text.
- **Focus:** Border shifts to indigo; global focus ring remains visible.
- **Error / Disabled:** Negative tint for errors; disabled controls reduce opacity and suppress hover.

### Navigation
- **Style:** Desktop left rail with 8px-radius items and Lucide line icons; mobile bottom bar with the same icons and 11px labels.
- **States:** Muted by default, chalk on hover, indigo background tint and indigo icon when active.
- **Focus:** Standard 2px indigo focus ring with 2px offset.

### Forecast Ledger
- **Style:** Specialist analyses and history read as divided rows rather than tiles. Hairline dividers, compact evidence rows, and tabular mono values make comparison the primary action.

## Do's and Don'ts

### Do:
- **Do** keep the accent below roughly 10% of any screen; its rarity is what makes the action obvious.
- **Do** use IBM Plex Mono and tabular numerals for every measurable value.
- **Do** separate dense groups with hairline rules and reserve larger gaps for semantic breaks.
- **Do** keep loading, empty, error, and wallet-disconnected states explicit and factual.

### Don't:
- **Don't** stack cards inside cards; use tint and hairline dividers for inset structure.
- **Don't** use emerald, red, or amber as general decoration.
- **Don't** add kickers above headings, one-sided colour bars, gradient text, or hard offset shadows.
- **Don't** invent portfolio, transaction, or performance data that the backend does not supply.
- **Don't** let functional text fall below 11px.
