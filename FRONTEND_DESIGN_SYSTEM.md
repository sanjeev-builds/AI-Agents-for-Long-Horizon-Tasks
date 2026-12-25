# AAFLHT — Agent World 2.0: Design System Specification

## 1. Color Tokens (Dark-First with Accessible Light Theme)

All tokens are defined via CSS custom properties in `frontend/src/index.css` under `:root` (default dark) and `:root[data-theme="light"]`:

| Token | Dark Theme (`default`) | Light Theme (`data-theme="light"`) | Usage |
|---|---|---|---|
| `--bg-canvas` | `#0B1019` | `#F8FAFC` | Application canvas background |
| `--bg-surface` | `#111827` | `#FFFFFF` | Primary cards, sidebar, header |
| `--bg-panel` | `#131E2B` | `#F1F5F9` | Recessed panels, headers, code blocks |
| `--bg-elevated` | `#182436` | `#E2E8F0` | Active controls, hover surfaces |
| `--border-subtle` | `#263244` | `#CBD5E1` | Standard 1px panel/table dividers |
| `--border-strong` | `#364760` | `#94A3B8` | Focused / emphasized containers |
| `--text-primary` | `#F1F5F9` | `#0F172A` | Primary headings, values, body |
| `--text-secondary` | `#94A3B8` | `#475569` | Captions, metadata, secondary labels |
| `--text-muted` | `#64748B` | `#64748B` | De-emphasized table hints, timestamps |

### Semantic Stage Accents (Consistent Across All Views & Phaser Lab)
- **Planning (`--accent-plan`):** Blue `#3B82F6` / `#60A5FA`
- **Execution (`--accent-exec`):** Violet `#8B5CF6` / `#A78BFA`
- **Verification (`--accent-verify`):** Emerald `#10B981` / `#34D399`
- **Memory (`--accent-memory`):** Teal `#14B8A6` / `#2DD4BF`
- **Recovery / Replan (`--accent-recovery`):** Amber `#F59E0B` / `#FBBF24`
- **Failure / Blocked (`--accent-danger`):** Red `#EF4444` / `#F87171`
- **Inactive (`--accent-idle`):** Slate `#64748B`

## 2. Typography Scale

- **UI Sans:** `Inter, 'Segoe UI', system-ui, -apple-system, sans-serif`
- **Technical Mono:** `'JetBrains Mono', 'Cascadia Code', Consolas, monospace` (strictly for Run IDs, SHA-256 hashes, JSON/CSV payloads, tool arguments, event logs, and exact numerical evidence)
- **Scale:** Page Title `18px / 600` (`text-lg`), Section Title `14px / 600` (`text-sm`), Body `13px / 400`, Table/Control `12px`, Micro-badge/Hash `10–11px mono`.

## 3. Layout, Spacing & Accessibility Standards

- **Spacing Grid:** 4px base (`gap-3` / `gap-4`, `p-4` / `p-5` panel rhythm, `rounded-xl` primary containers, `rounded-lg` nested surfaces).
- **Zero-Decoration Policy:** No full-card neon glows, no placeholder metrics, no nonfunctional buttons. Every metric derives from live backend responses or displays an honest empty/unavailable state.
- **Accessibility:** Visible 2px `:focus-visible` outlines, `aria-label` on icon buttons, `role="dialog"` + `Escape` dismissal on confirmation modals, `role="status"` toast live region, `prefers-reduced-motion` honored in CSS and Phaser.
