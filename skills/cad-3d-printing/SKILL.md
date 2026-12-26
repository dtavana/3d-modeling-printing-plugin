---
name: cad-3d-printing
description: Designs, modifies, audits, and tunes parametric FDM 3D-printable parts and assemblies in history-based CAD (Autodesk Fusion, SolidWorks, and similar parametric CAD) from rough concept, existing model, or test-print measurements to verified native and 3MF/STL exports. Don't use for slicing profiles, live Bambu printer or AMS control, or print monitoring (use the `bambu-lab-printing` skill instead), CNC/CAM toolpaths, FEA simulation, or photorealistic rendering.
license: MIT
compatibility: Tool-agnostic parametric CAD and FDM DFM instruction skill. Adapts to Autodesk Fusion, SolidWorks, or other parametric CAD via available MCP tools, scripting APIs, Computer Use, optional mesh/slicer CLIs, or guided manual mode.
metadata:
  author: dtavana
  version: "1.0.0"
  repository: https://github.com/dtavana/3d-modeling-printing-plugin
---

# Parametric CAD for FDM 3D Printing

Guide parts from rough idea or existing CAD model to a parametric, FDM-printable, verified deliverable that stays effortless to tune after a test print.

## Core Principles

- **Ask rather than guess fit-critical constraints.** Missing clearances, mating measurements, fastener sizes, or printer nozzle/material constraints belong in focused intake questions — never silent guesses.
- **Parametric by default.** Separate **measured inputs**, **tunable allowances/clearances** (explicitly `per side` vs. `total`), and **derived expressions**. Wire sketch dimensions, extrusions, patterns, and fillets to named parameters.
- **Tool- and CAD-agnostic adaptation.** Discover and use whatever CAD MCP, scripting API, Computer Use, mesh/slicer CLI, or manual workflow is active in the environment. Never invent or require unavailable tools, and never hardcode printer brands or fixed filament presets.
- **Verify with numbers and rebuild health.** Confirm sketch profiles, feature/timeline health, body counts, bounding boxes, volumes, and clearances numerically — never rely on screenshots or generic `ok: true` flags alone.
- **Honest evidence boundaries.** Report CAD geometry checks, export integrity, mesh/slicer checks, and physical fit separately. CAD success proves neither slicer readiness nor physical fit.
- **Preserve native editable CAD.** Always keep an editable parametric source (`.f3d`/`.f3z`, `.SLDPRT`/`.SLDASM`, etc.) alongside `.3mf` or `.stl` print exports.
- **Map all 6 faces before enclosing hardware.** For any mount, bracket, clamshell, or enclosure holding an electronic device, confirm every port, power jack, button, LED, vent, and plug-body clearance across all 6 faces (top, bottom, front, back, left, right) via photos or explicit confirmation before modeling—never span solid walls, retention lips, or rails across an unverified face.

## Quick Routing

1. **Identify entry point:**
   - **New part or assembly** from a concept, sketch, photo, or measurements → Start at Stage 0, then full Stage 1 intake.
   - **Audit, modify, or print-prep existing CAD** (open document or imported `.step`/`.stl`) → Start at Stage 0 live inspection, then targeted Stage 1 deltas.
   - **Post-print fit or dimension tuning** (user brings caliper readings or fit feedback) → Jump to Stage 0 inspection, then Stage 5 tuning loop.
2. **Load CAD-specific adapter before building:**
   - **Autodesk Fusion** → Read [`references/fusion.md`](references/fusion.md).
   - **SolidWorks** → Read [`references/solidworks.md`](references/solidworks.md).
   - **SolidCraft** → Read [`references/solidcraft.md`](references/solidcraft.md).
   - **Other history-based CAD** (Onshape, FreeCAD, Inventor) → Follow [`references/parametric-modeling.md`](references/parametric-modeling.md).

---

## Stage 0 — Discover Environment & Inspect Starting State

1. **Detect available capabilities:** Check which tools exist in this session (CAD MCP server, Fusion Python / SolidWorks COM scripting, desktop Computer Use, mesh/slicer CLIs, or guidance-only manual mode). Preserve the user's explicit tool choice when stated.
2. **Inspect live CAD state before editing:** Never assume an open model matches memory or earlier messages.
   - Confirm document name, save status (e.g., whether an unsaved document requires an initial UI save), and modeling units.
   - Inspect active component/part, timeline or feature-tree rollback position, and any existing errors/warnings.
   - List existing bodies, components, User Parameters / Global Variables, and reference geometry so existing work is preserved rather than duplicated or overwritten.

---

## Stage 1 — Interactive Intake & Design Brief

Ask concise, batched questions **only** for missing inputs that materially change geometry, fit, or FDM printability. Keep the interaction natural language — never ask the user to fill out JSON or a template form. When a structured question tool is available, offer concrete common options alongside free-text entry.

### What to Confirm (Skip What Is Already Clear)

1. **Purpose, environment, and mating interfaces:** What does the part hold, protect, or mount to? What are the mechanical loads, temperature/UV/chemical conditions, and insertion/removal paths?
   - **6-face keep-out map (electronic hardware):** Before enclosing or strapping down any powered device, confirm the location of every port, power jack, toggle/power button, status LED, vent, and cable plug body across all 6 faces (top, bottom, front, back, left, right) from photos or explicit user confirmation so retention lips and rails leave every functional zone open.
2. **Must-fit dimensions & hardware:** Critical measured envelope and interface dimensions — explicitly distinguishing **inside vs. outside diameter**, **radius vs. diameter**, **depth**, and **clearance vs. nominal**. If the user corrects measurements across messages or notes, record the updated measurement and mark earlier numbers superseded. Confirm fasteners, nuts, heat-set inserts, magnets, or snap-fits.
3. **FDM process context:** Nozzle diameter, typical layer height, material family (e.g., PLA, PETG, TPU — or confirm specs if using another filament; geometry considerations only, no fixed brand presets), and build volume if the part approaches bed limits.
   > *Scope note:* This skill focuses on **FDM** printing. If the user explicitly requests SLA/resin, SLS, or MJF instead, pause to confirm process-specific constraints (drain/escape holes, minimum walls/pins, support marks) from their printer or service datasheet before modeling.
4. **Target CAD & deliverables:** Which CAD app (if not obvious from connected tools) and desired outputs (native editable file, `.3mf` preferred or `.stl`, `.step`, or a fast fit-test coupon).
5. **Collaboration cadence (new or multi-feature builds only):** Explicitly ask the user how they want to proceed:
   - **Step-by-step checkpoints:** Pause for review after the design brief / base envelope and after major functional features before finishing.
   - **Straight through to verified handoff:** Build end-to-end from the approved brief and present the verified final model and exports.
   *(Skip asking about cadence for minor edits or single-parameter post-print adjustments.)*

### Internal Design Brief

Synthesize answers into an internal working brief following [`assets/design-brief-template.md`](assets/design-brief-template.md). Label every non-critical fallback value (for example, default `mm` units or starting wall thickness) as a **reversible, parameterized assumption**.

---

## Stage 2 — Parametric Setup & Component Architecture

Load [`references/parametric-modeling.md`](references/parametric-modeling.md) plus the matching CAD reference (`references/fusion.md`, `references/solidworks.md`, or `references/solidcraft.md`).

1. **Set units & history mode:** Confirm length units (default `mm` if unspecified, noted as an assumption). Keep parametric feature history enabled on new models; inspect consequences before toggling history mode on existing files.
2. **Save an early checkpoint:** Save a named document as soon as minimal structure exists (if the CAD bridge cannot save an `Untitled` file, ask the user to save once in the UI first).
3. **Establish part/component ownership first:** Before sketching separate physical parts, create, name, and activate each dedicated component (Fusion) or part/sub-assembly structure (SolidWorks), and keep multi-body construction helpers cleanly organized.
4. **Create the three-tier parameter stack before sketching:**
   - **Measured inputs:** Real-world object dimensions (never silently altered during fit tuning).
   - **Tunable allowances & clearances:** Clearances, wall thicknesses, nozzle/layer multiples, finishing radii — comment whether each clearance is **per side** or **total**.
   - **Derived expressions:** Dependent dimensions driven algebraically from inputs and allowances (`outer_d = housing_inside_d - 2 * radial_clearance`).

---

## Stage 3 — Phased, FDM-Aware Modeling

Load [`references/dfm-and-printability.md`](references/dfm-and-printability.md) before creating geometry so orientation, walls, overhangs, and clearances are designed in rather than patched on at the end.

Follow the user's chosen cadence (pausing cleanly at checkpoints when requested):

1. **Phase 1 — Base Envelope & Print Orientation:**
   - Orient the primary bed-contact face flat on the base build plane (typically XY, `+Z` up) unless an assembly constraint dictates otherwise.
   - Anchor sketches to Origin planes/axes or explicit construction planes rather than transient B-rep faces that vanish on edits.
   - Fully constrain geometry logically before dimensioning with parameter names; verify closed sketch profile counts before extruding/revolving, then check resulting bounding box and body count.
2. **Phase 2 — Functional Features, Hardware & Seeded Patterns:**
   - Build main solids first, then functional cutouts, bosses, fastener traps, and mating features.
   - Verify boolean operation (`New Body`, `Join`, `Cut`, `Intersect`), direction, extent (`To Object` / `Through All` over fragile blind depth where wall thickness varies), and target body on every feature.
   - **Seed before pattern:** Create and verify one complete seed feature (and remaining web/wall thickness) before patterning or mirroring; check wraparound closure and actual entity count.
   - Save checkpoints before fragile features (Shell, Loft, Sweep, complex Patterns/Fillets).
3. **Phase 3 — Finishing & Bed-Contact Treatment:**
   - Apply cosmetic fillets late using dedicated named parameters (`edge_radius`, `root_radius`).
   - Prefer a preserved flat footprint or 45° chamfer on bed-contact bottom edges instead of steep underside fillets that create overhangs and elephant's-foot curl; add lead-in chamfers on mating edges.
   - Inspect all patterned instances, slot roots, thin webs, and insertion clearances after finishing.

---

## Stage 4 — Multi-Layer Verification Gate

Load [`references/verification-and-handoff.md`](references/verification-and-handoff.md) and run every supported check before declaring completion:

1. **Rebuild & Tree Health:** Rollback marker at end of history (unless preserving an intentional state), zero unresolved timeline/feature-tree errors or warnings, named parts/features, no stray temporary bodies.
2. **Parametric Wiring & Perturbation Check:** Confirm sketch/feature expressions reference parameter names (not copied literals). Save a baseline and modestly perturb a key driving parameter (e.g., wall thickness or envelope), rebuild, verify feature health and expected dimensional change, then restore the approved value and re-verify.
3. **Numeric Geometry Checks:** Measure exact X/Y/Z bounding box against the design brief and printer build volume; check volume sanity, minimum wall/web thicknesses against nozzle multiples, mating clearances/interference, and assembly/tool access.
4. **Visual Multi-Angle & Section Check:** When viewport or render tools are available, inspect top, bed-contact bottom, sides, isometric, and relevant section cuts for overhang traps or floating geometry.
5. **Export & Mesh/Slicer Readiness:** Save final native CAD (`f3d`/`f3z`, `SLDPRT`/`SLDASM`), export `.3mf` (preferred) or `.stl` with smooth curved tessellation (plus `.step` if requested) to verified absolute paths, and check non-zero file sizes. Run available mesh/slicer checks for manifoldness, scale, overhangs, and thin-wall toolpaths; otherwise mark slicer checks **Not Run** with concrete manual checks.

---

## Stage 5 — Print Handoff & Post-Print Tuning Loop

Present a concise, actionable handoff covering:
- Saved native file/version and exported mesh/STEP paths
- **Key Tuning Parameters** table (parameter name, current value, what it controls, direction to adjust if a fit is tight or loose)
- Print orientation, support/brim intent, and FDM notes (without prescribing universal printer temps/speeds)
- Verification report split explicitly into **Passed**, **Warnings / Provisional**, and **Not Run**
- Reversible assumptions and, when tolerances are tight or prints are long, a recommendation to print a localized **fit-test coupon** first
- When printing on a Bambu Lab printer, offer to hand off the exported `.3mf`/`.stl` to the **`bambu-lab-printing`** skill for slicing, AMS matching, and safe print launch

### Post-Print Tuning

When the user returns with caliper measurements or physical fit feedback:
1. Inspect the current model and original measured inputs.
2. Adjust **only** allowance, clearance, or material-compensation parameters (keep nominal measured object dimensions intact unless the physical object itself was re-measured).
3. Rebuild, run Stage 4 verification, re-export updated meshes alongside the saved native CAD, and report the delta.

---

## Reference Index

Load these files on demand when their trigger applies:

| File | Load when |
| --- | --- |
| [`assets/design-brief-template.md`](assets/design-brief-template.md) | Structuring an internal brief during Stage 1 intake |
| [`references/parametric-modeling.md`](references/parametric-modeling.md) | Planning parameters, components/parts, sketches, patterns, or cross-CAD equivalents |
| [`references/dfm-and-printability.md`](references/dfm-and-printability.md) | Designing or auditing FDM orientation, walls, overhangs, holes, fasteners, snap-fits, or coupons |
| [`references/verification-and-handoff.md`](references/verification-and-handoff.md) | Running Stage 4 verification, perturbation tests, exports, or formatting the Stage 5 handoff |
| [`references/fusion.md`](references/fusion.md) | Working in Autodesk Fusion (native UI, MCP bridge, Python API, or Computer Use recovery) |
| [`references/solidworks.md`](references/solidworks.md) | Working in SolidWorks (Global Variables/Equations, FeatureManager, Mates, or COM API) |
| [`references/solidcraft.md`](references/solidcraft.md) | Working in SolidCraft (MCP lofts, top-down cuts, `body_topology`, sketch solves, `print_face` `.3mf` export) |
