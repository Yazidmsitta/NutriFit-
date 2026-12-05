---
name: Smart NutriFit Design System
colors:
  surface: '#faf8ff'
  surface-dim: '#d2d9f4'
  surface-bright: '#faf8ff'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#f2f3ff'
  surface-container: '#eaedff'
  surface-container-high: '#e2e7ff'
  surface-container-highest: '#dae2fd'
  on-surface: '#131b2e'
  on-surface-variant: '#434654'
  inverse-surface: '#283044'
  inverse-on-surface: '#eef0ff'
  outline: '#737686'
  outline-variant: '#c3c6d6'
  surface-tint: '#1255d2'
  primary: '#0043b1'
  on-primary: '#ffffff'
  primary-container: '#1e5bd8'
  on-primary-container: '#d9e0ff'
  inverse-primary: '#b3c5ff'
  secondary: '#006d36'
  on-secondary: '#ffffff'
  secondary-container: '#82fba4'
  on-secondary-container: '#00743a'
  tertiary: '#5824c1'
  on-tertiary: '#ffffff'
  tertiary-container: '#7144da'
  on-tertiary-container: '#e8dcff'
  error: '#ba1a1a'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#dbe1ff'
  primary-fixed-dim: '#b3c5ff'
  on-primary-fixed: '#00184a'
  on-primary-fixed-variant: '#003ea6'
  secondary-fixed: '#82fba4'
  secondary-fixed-dim: '#65de8b'
  on-secondary-fixed: '#00210c'
  on-secondary-fixed-variant: '#005227'
  tertiary-fixed: '#e9ddff'
  tertiary-fixed-dim: '#cfbcff'
  on-tertiary-fixed: '#22005d'
  on-tertiary-fixed-variant: '#531bbc'
  background: '#faf8ff'
  on-background: '#131b2e'
  surface-variant: '#dae2fd'
typography:
  display:
    fontFamily: Inter
    fontSize: 28px
    fontWeight: '700'
    lineHeight: 34px
  headline-lg:
    fontFamily: Inter
    fontSize: 22px
    fontWeight: '700'
    lineHeight: 28px
  headline-md:
    fontFamily: Inter
    fontSize: 18px
    fontWeight: '600'
    lineHeight: 24px
  body-lg:
    fontFamily: Inter
    fontSize: 16px
    fontWeight: '400'
    lineHeight: 24px
  body-md:
    fontFamily: Inter
    fontSize: 15px
    fontWeight: '400'
    lineHeight: 22px
  label-md:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: '600'
    lineHeight: 20px
  label-sm:
    fontFamily: Inter
    fontSize: 12px
    fontWeight: '500'
    lineHeight: 16px
  caption:
    fontFamily: Inter
    fontSize: 11px
    fontWeight: '600'
    lineHeight: 14px
    letterSpacing: 0.02em
rounded:
  sm: 0.25rem
  DEFAULT: 0.5rem
  md: 0.75rem
  lg: 1rem
  xl: 1.5rem
  full: 9999px
spacing:
  gutter: 1rem
  margin: 1rem
  space-xs: 0.25rem
  space-sm: 0.5rem
  space-md: 1rem
  space-lg: 1.25rem
  space-xl: 1.5rem
---

## Brand & Style

This design system expresses a vibrant, modern health-tech ethos engineered specifically for mobile-first lifestyle, nutrition, and fitness workflows. It bridges structured clinical precision with approachable, motivating warmth.

### Visual Personality
- **Motivating & Dynamic**: Punchy accents signify health milestones, macro tracking, and posture corrections without visual fatigue.
- **Approachable & Reassuring**: Generous touch zones, pillowy elevations, and soft geometric contours foster trust during complex interactions like AI photo scans and sensor-assisted workout coaching.
- **Clear & Functional**: High-legibility typography, clear spatial boundaries, and explicit French terminology guide users seamlessly across gym navigation, meal analysis, and posture feedback.
- **Design Philosophy**: Modern Soft-Tech. Clean planar white cards emerge effortlessly from an ultra-soft cool gray backdrop, framed by gentle hairline boundaries and weightless, ambient diffusion.

## Colors

The system uses dedicated chromatic domains to distinguish the platform's core functional pillars:
- **Royal Blue (`#1E5BD8`)**: Governs structural navigation, global controls, and gym locator experiences.
  - Hover/Pressed: `#184BB3`
  - Soft Tint / Surface: `#EEF4FD`
- **Emerald Green (`#22A559`)**: Anchors nutrition intelligence, caloric validation, successful states, and dietary milestones.
  - Active/Dark: `#1A8246`
  - Soft Tint / Surface: `#E8F8F0`
- **Royal Purple (`#6D3FD6`)**: Dictates AI posture diagnostics, real-time coaching interfaces, and athletic performance analysis.
  - Active/Dark: `#5731B0`
  - Soft Tint / Surface: `#F2EEFC`
- **Amber Orange (`#F59E0B`)**: Signals caloric thresholds, energy metrics, and non-blocking warnings.
  - Soft Tint / Surface: `#FEF3C7`
- **Crimson Red (`#E5484D`)**: Directs heart-rate anomalies, posture failure alerts, and destructive actions.
  - Soft Tint / Surface: `#FEECEE`
- **Surfaces & Typography**:
  - Global Canvas / Body: `#F6F8FB`
  - Card & Container Surface: `#FFFFFF`
  - Hairline Borders: `#E2E8F0`
  - Text Primary: `#0F172A`
  - Text Secondary: `#64748B`
  - Text Tertiary / Placeholder: `#94A3B8`

## Typography

The typographic hierarchy prioritizes rapid readability during physical activity or on-the-go logging:
- **Display (28px/34px Bold)**: Reserved for primary greeting titles, hero macro numbers, and milestone modals.
- **Headline Large / H1 (22px/28px Bold)**: Standard mobile screen header (e.g., *Analyse du repas*, *Salles à proximité*).
- **Headline Medium / H2 (18px/24px Semibold)**: Card groups, section dividers, and workout step headers.
- **Body Medium (15px/22px Regular)**: Standard paragraph and descriptor size, optimized for French compound terminology and accents.
- **Label Small / Badges (12px/16px Medium)**: Chips, tabular macro values (Glucides, Lipides, Protéines), and bottom navigation labels.

## Layout & Spacing

A strictly mobile-first rhythm tailored to thumb zones and fast scanning:
- **Canvas Margins**: Fixed `16px` (`margin`) outer horizontal page padding on mobile screen boundaries, moving to `24px` on tablet viewports.
- **Grid Structure**: Single-column vertical flow on mobile viewports with flexible 2-column breakdowns for macro stat cards and dual metric chips.
- **Component Padding**:
  - `space-sm` (8px): Icon-to-text spacing, micro-badge padding.
  - `space-md` (16px): Standard card interior padding (`p-4`), compact touch controls.
  - `space-lg` (20px): Relaxed card interior padding (`p-5`) for rich content and media previews.
  - `space-xl` (24px): Structural section spacing between card clusters.
- **Touch Ergonomics**: All interactive elements maintain a minimum target of `48px` x `48px` to ensure effortless interaction while running or preparing meals.

## Elevation & Depth

Visual hierarchy uses subtle atmospheric lift rather than hard, dark shadows:
- **Canvas (`#F6F8FB`)**: Neutral, non-glare foundation.
- **Resting Card**: Pure white (`#FFFFFF`) surface combined with a hairline outline (`1px solid #E2E8F0`) and an ambient, low-density shadow: `box-shadow: 0 1px 3px 0 rgba(15, 23, 42, 0.04), 0 4px 12px 0 rgba(15, 23, 42, 0.02)`.
- **Raised Interactive Element / Active Modal**: Elevated shadow for bottom sheets and active tooltips: `box-shadow: 0 8px 24px -4px rgba(15, 23, 42, 0.08), 0 2px 6px -1px rgba(15, 23, 42, 0.04)`.
- **Bottom Navigation Surface**: Backdrop blurred translucency (`backdrop-filter: blur(16px); background: rgba(255, 255, 255, 0.88); border-top: 1px solid rgba(226, 232, 240, 0.8)`).
- **Interactive Feedback**: Pressed elements compress softly with scale transformation (`scale(0.985)`) rather than jarring color shifts.

## Shapes

The interface balances soft organic contours with organized content containers:
- **Standard Cards & Containers**: Fixed radius of `16px` (`rounded-2xl` / `1rem`), providing a friendly, modern tech silhouette.
- **Buttons & Input Fields**: `12px` (`rounded-xl` / `0.75rem`) for compact structural integrity while retaining soft edges.
- **Pill Badges & Avatar Containers**: Fully rounded (`rounded-full` / `9999px`) to emphasize fluidity in dynamic metrics, macronutrient chips, and posture status tags.

## Components

### Buttons
- **Primary Action**: Height 48px, background `#1E5BD8`, text white, `rounded-xl`, font weight 600, horizontal padding `space-lg`. Active state shifts to `#184BB3`.
- **Contextual Variants**: Nutrition actions use `#22A559`; Posture/Coach features use `#6D3FD6`.
- **Ghost / Tertiary**: Transparent background, text `#1E5BD8`, active background `#EEF4FD`.

### Data Cards & Containers
- Built on `#FFFFFF`, radius `16px`, hairline border `1px solid #E2E8F0`, padding `16px` or `20px`.
- **Macro Nutrient Cards**: Split rows displaying a color bar or mini-ring indicator:
  - Glucides (Amber `#F59E0B`)
  - Protéines (Purple `#6D3FD6` or Blue `#1E5BD8`)
  - Lipides (Green `#22A559`)

### Badges & Status Chips
- Pill silhouette (`rounded-full`), height `24px`, padding `0.25rem 0.625rem`.
- Font size 12px semibold.
- Paired color styles:
  - *Correct Posture*: Tint background `#E8F8F0`, label text `#1A8246`.
  - *Alignement requis*: Tint background `#FEF3C7`, label text `#B45309`.
  - *Erreur critique*: Tint background `#FEECEE`, label text `#E5484D`.

### Form Fields & Image Upload Triggers
- Input height 48px, background `#FFFFFF`, border `1px solid #E2E8F0`, radius `12px`, padding 0 16px. Focused state displays a `2px solid #1E5BD8` outer halo with zero vertical jitter.
- **Photo Analysis Zone**: Dashed container (`2px dashed #94A3B8`), surface `#F6F8FB`, rounded `16px`, interactive state shifting border to `#22A559` upon file drag or camera engagement.

### Bottom Navigation Bar
- Fixed to viewport floor, safe-area padded, height 64px + safe-area inset.
- 4 to 5 icons (Explorer/Salles, Nutrition, Coach IA, Profil).
- Active item uses tinted pill backdrop or bold `#1E5BD8` icon with 11px medium text label.

### Posture Visualizer Component
- Live camera viewport overlay with purple `#6D3FD6` tracking nodes, connected by 2px high-visibility vectors. Transition vectors turn to Crimson `#E5484D` or Emerald `#22A559` dynamically with live telemetry.