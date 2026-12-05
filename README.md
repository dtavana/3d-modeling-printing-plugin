# 3D Modeling & Printing — Agent Skills Plugin

A reusable, generic, skills-only Agent Plugin for taking physical parts from rough idea or existing CAD model through **parametric FDM modeling**, **verification**, and **safe Bambu Lab slicing, printing, and post-print tuning**.

It is **skills-only** (no bundled `mcp_config.json`), so it adapts to whatever CAD bridge, slicer CLI, or Bambu MCP server you already use without tool conflicts or hardcoded printer presets.

---

## Included Skills

| Skill | Purpose | Core References |
| --- | --- | --- |
| **[`cad-3d-printing`](skills/cad-3d-printing/SKILL.md)** | Interactive intake, three-tier parametric design, FDM DFM rules, numeric/perturbation verification, native + `.3mf`/`.stl` export, and post-print allowance tuning across history-based CAD | [`parametric-modeling.md`](skills/cad-3d-printing/references/parametric-modeling.md), [`dfm-and-printability.md`](skills/cad-3d-printing/references/dfm-and-printability.md), [`verification-and-handoff.md`](skills/cad-3d-printing/references/verification-and-handoff.md), [`fusion.md`](skills/cad-3d-printing/references/fusion.md), [`solidworks.md`](skills/cad-3d-printing/references/solidworks.md) |
| **[`bambu-lab-printing`](skills/bambu-lab-printing/SKILL.md)** | Live printer/AMS/HMS/camera inspection, `.3mf` & plate/nozzle/filament matching, mandatory pre-print confirmation gate, monitoring, and defect/fit triage back to CAD | [`slicing-and-ams.md`](skills/bambu-lab-printing/references/slicing-and-ams.md), [`printer-control-and-safety.md`](skills/bambu-lab-printing/references/printer-control-and-safety.md), [`print-troubleshooting.md`](skills/bambu-lab-printing/references/print-troubleshooting.md) |

---

## Installation

### Antigravity Plugin CLI (`agy`)

Install the full multi-skill plugin directly from GitHub:

```bash
agy plugin install https://github.com/dtavana/3d-modeling-printing-plugin
```

### Universal Skills CLI (`npx skills`)

Install both skills across supported agents (Claude Code, Codex, Cursor, Antigravity, Gemini CLI, OpenCode, and more):

```bash
npx skills add dtavana/3d-modeling-printing-plugin
```

Or install a single skill:

```bash
npx skills add dtavana/3d-modeling-printing-plugin --skill cad-3d-printing
npx skills add dtavana/3d-modeling-printing-plugin --skill bambu-lab-printing
```

### Manual Copy

Copy `skills/cad-3d-printing/` and/or `skills/bambu-lab-printing/` into your agent's skills directory (for example `.agents/skills/`, `.claude/skills/`, `.codex/skills/`, `.cursor/skills/`, or `~/.gemini/config/skills/`).

---

## Compatible MCP Servers & Tools (Optional)

This plugin does **not** bundle an `mcp_config.json`. Both skills discover whatever tools are already connected in your environment and fall back cleanly when automated tools are unavailable:

- **CAD execution modes (`cad-3d-printing`):**
  - Autodesk Fusion MCP servers or the Fusion Python API
  - SolidWorks COM / API bridges or MCP servers
  - Desktop Computer Use / UI automation (with bounded recovery)
  - Guided manual mode (delivers exact User Parameters / Global Variables, feature order, and export steps)
- **Printing execution modes (`bambu-lab-printing`):**
  - Any Bambu Lab MCP server (status, AMS, camera, HMS, FTPS, print control)
  - Local Bambu Studio or OrcaSlicer CLI
  - Guided manual Bambu Studio / Bambu Connect steps

---

## How the Workflow Connects

```text
  Concept / Existing CAD
           │
           ▼
  [cad-3d-printing]
    ├─ Stage 0–1: Live CAD inspection, focused intake & cadence choice (checkpoints vs. straight-through)
    ├─ Stage 2–3: 3-tier User Parameters / Global Variables + FDM-aware phased modeling
    └─ Stage 4–5: Rebuild health, perturbation test, numeric bounds/clearances, native + .3mf/.stl export
           │
           ▼
  [bambu-lab-printing]
    ├─ Stage 0–1: Live printer/AMS/HMS check, plate/nozzle/filament matching, slicer metadata check
    ├─ Stage 2–3: Camera plate check + mandatory user confirmation before print launch & monitoring
    └─ Stage 4:   Defect triage & caliper delta loop ──► feeds back into Tier 2 CAD clearances
```

---

## Example Prompts

- **Concept to parametric FDM part (Fusion):**
  > Use `cad-3d-printing` to design a wall-mounted bracket in Autodesk Fusion for my router. Ask me for missing dimensions and whether I want step-by-step checkpoints, keep clearances parametric, and export `.f3d` and `.3mf`.
- **Audit & export from SolidWorks:**
  > Audit my open SolidWorks assembly for FDM printability (0.4 mm nozzle, PETG), check interferences and bed-contact overhangs, and prepare `.3mf` and `.SLDPRT` deliverables.
- **Safe Bambu Lab check & print:**
  > Check my Bambu printer's AMS slots, HMS status, and chamber camera, verify `bracket.3mf` matches the loaded filament and nozzle, and walk me through confirmation before starting.
- **Post-print fit tuning:**
  > I printed the test coupon and the M4 holes measured 3.9 mm while the slip fit is slightly tight on one side. Update the allowance parameters in Fusion and re-export `.3mf`.

---

## Repository Structure

```text
.
├── plugin.json
├── README.md
├── LICENSE
├── assets/
│   └── logo.svg
└── skills/
    ├── cad-3d-printing/
    │   ├── SKILL.md
    │   ├── assets/
    │   │   └── design-brief-template.md
    │   └── references/
    │       ├── parametric-modeling.md
    │       ├── dfm-and-printability.md
    │       ├── verification-and-handoff.md
    │       ├── fusion.md
    │       └── solidworks.md
    └── bambu-lab-printing/
        ├── SKILL.md
        └── references/
            ├── slicing-and-ams.md
            ├── printer-control-and-safety.md
            └── print-troubleshooting.md
```

---

## License & Disclaimer

[MIT License](LICENSE). Independent community project; not affiliated with Autodesk, Dassault Systèmes (SolidWorks), or Bambu Lab.
