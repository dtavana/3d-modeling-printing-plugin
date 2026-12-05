# Autodesk Fusion Modeling & Execution Reference

Read this file when working in **Autodesk Fusion** — covering Fusion-specific modeling rules plus execution playbooks for typed Fusion MCP bridges, the Fusion Python API, desktop Computer Use, and manual guidance.

---

## 1. Fusion Modeling & Architecture Specifics

- **Component creation & activation order:** For assemblies or multi-part prints, create, name, and **activate** each component *before* creating its sketches, planes, or bodies. Confirm ownership in the Browser tree after the first feature. Converting bodies into components after modeling can leave original sketches and history stranded in Root. A single physical part may use temporary construction bodies inside one component; do not turn every temporary body into a separate component.
- **Ordinary User Parameters suffice:** Use Fusion's standard **User Parameters** (`Modify > Change Parameters`) with clean names, units, expressions, and comments. A paid Configuration Table is not required for parametric printability or fit tuning.
- **Preserve parametric history:** Keep **Capture Design History** enabled on new editable parts. Before toggling modeling mode on an existing document, inspect whether timeline history would be discarded.
- **Timeline rollback marker awareness:** A grayed-out or apparently inactive feature may simply sit **after the timeline marker**. Always inspect marker position before double-clicking repeatedly or recreating an existing feature. Move the marker to the end for final verification; preserve deliberate rollback only when intentionally editing an earlier stage.
- **Fillet selection & coverage traps:**
  - **Rule Fillet (`All Edges`)** applies only to the selected faces/features — it does not prove every edge of the part was filleted.
  - **Tangent Chain** follows tangent continuity only, not adjacent non-tangent corners.
  - For patterned cuts/slots, verify both the original seed and neighboring/last patterned instances. An enabled OK button proves only that the operation can commit; a disabled OK button is not proof that all intended edges are rounded.
- **Native export formats:**
  - **`.f3d`**: Self-contained single archive preserving full timeline and User Parameters (default native handoff).
  - **`.f3z`**: Native archive for designs with external linked components.
  - **`.3mf` / `.stl` / `.step`**: Export `.3mf` (preferred for print) or `.stl` with smooth curve tessellation alongside `.f3d`; never treat a mesh export as a substitute for the native `.f3d` source.

---

## 2. Adapting to Available Execution Modes

Use whichever interface is present in the session. Preserve the user's explicit tool choice (e.g., if they asked for Computer Use or a specific bridge). Never invent tool names.

### Mode A — Typed Fusion MCP / Tool Bridges

- **Never trust `ok: true` alone:** Many Fusion bridges return `{ok: true}` even when an underlying state failed (`active_design: false`, `moved: false`, `applied: false`, `bytes_written: 0`). Always inspect the structured `result` payload.
- **Inspect live document state first:** Confirm active design, units, active component, body count, and existing parameters before issuing edits.
- **Do not cache sub-entity handles across geometry edits:** Face, edge, and vertex handles/tokens go stale after any feature edit, fillet, or rebuild. Re-query entity handles after topology changes.
- **Watch root-component and world-Z tool quirks:** Many typed MCP wrappers resolve sketches, extrudes, or patterns in the **root component** or lock hole features to `+Z` faces while ignoring custom Z coordinates. Verify resulting position and component ownership numerically after the call.
- **Check feature health after parameter edits:** Run whatever feature-health/audit check is exposed (or inspect timeline compute errors) after modifying sketches or User Parameters — Fusion can silently break downstream references while earlier calls appeared successful.

### Mode B — Fusion Python API / Raw Script Execution

- **Internal API units are centimeters (`cm`):**
  - `userParameters.itemByName(name).value` returns **cm**, and `adsk.core.Point3D.create(x, y, z)` expects **cm** (a `30 mm` parameter has `.value == 3.0`).
  - Pass `adsk.core.ValueInput.createByString('30 mm')` or parameter expressions so Fusion converts units cleanly. Only multiply by `10` when printing numeric dimensions for human review.
- **Verify non-XY sketch plane coordinate orientation:** `XZ` and `YZ` sketch plane local X/Y axes can invert relative to world axes (`XZ` sketch Y maps to `-Z` in several Fusion contexts). Test a known point's world coordinates (`sketchToModelSpace`) before committing complex profiles on non-XY planes.
- **Assert profiles & verify numerically:**
  - Check `sketch.profiles.count` immediately after drawing closed sketch geometry; unexpected counts expose self-intersections or unclosed gaps immediately.
  - Print `body.name`, body count, bounding box in `mm`, and `volume` after every body-adding or cutting feature.
- **Do not swallow exceptions:** Let unhandled Python exceptions propagate cleanly so the full traceback surfaces. Remember that an unhandled exception or an undo typically rolls back the entire script execution atomically.
- **Know ExportManager signatures and path rules:**
  - Export methods follow `create*ExportOptions` (note capital `C` in `createC3MFExportOptions`, plus `createSTLExportOptions`, `createSTEPExportOptions`, `createFusionArchiveExportOptions`) — inspect `dir(design.exportManager)` if unsure.
  - Always use **absolute paths**, call `os.makedirs(parent, exist_ok=True)` beforehand, and beware silent overwrites on existing files.
  - Watch flipped argument order: STL/3MF options take `(geometry, filename)`, whereas `createFusionArchiveExportOptions` takes `(filename, component)`.
  - `Untitled` (never-saved) documents normally refuse programmatic cloud/document save calls until the user performs an initial Save As in the Fusion UI; export local `.f3d` backups or prompt the user cleanly.
- **Programmatic viewport screenshots:** Explicitly fit and orient the camera (`vp.fit()`, set view orientation/fit, `vp.refresh()`, `adsk.doEvents()`) before saving an image. Write high-resolution images to disk and inspect them rather than returning massive inline base64 strings that bloat context.
- **Verify API support before calling:** Check whether a feature API is read-only or preview-only in the installed Fusion build (for example, `RibFeatures` has historically been read-only via API — model ribs as thin `Join` extrudes instead).

### Mode C — Desktop Computer Use / UI Automation

- **Save early & before fragile actions:** Establish a named document once basic geometry exists and save before complex fillets, shells, or patterns.
- **Never reuse stale UI coordinates or row indices:** Always inspect fresh window focus, modal dialogs, timeline position, and accessibility state before clicking or typing.
- **Expression entry discipline:**
  1. Focus the input box and select its full existing value before typing a parameter name or expression.
  2. Watch for parameter autocomplete popups — accepting an autocomplete item and committing the dialog (`OK`) are often separate actions.
  3. Confirm the parameter actually linked by inspecting the committed feature or filtering the User Parameters table afterward.
- **Check selection state before committing:** Build multi-edge selections before typing values if preview mode obscures selections; do not invent unsupported modifier holds if the UI tool lacks them.
- **Bounded recovery (stop blind retries):**
  - If an action leaves the UI unchanged, refresh UI state once and inspect focus, active command/HUD, selection, and timeline marker.
  - Try at most **one** materially different supported route. After **two** unsuccessful attempts on the same control, stop and diagnose the real blocker.
  - Never treat force-restarting Fusion as routine recovery (risks losing unsaved work), never guess crash causes without evidence, and once deliverables are verified, stop without reopening fragile dialogs.

### Mode D — Manual Guided / Review Mode

When no live CAD automation is connected:
- Deliver a complete, ordered Fusion build plan: **User Parameters table** (Tier 1 / Tier 2 / Tier 3 with exact expressions & comments), **Component tree**, **Sketch plane & constraint specs**, **Ordered Timeline feature list** (with operation, direction, and extent), and exact **Export** steps (`.f3d`, `.3mf`/`.stl`, optional `.step`).
- When reviewing user-supplied screenshots or exports, enforce all `dfm-and-printability.md` and `verification-and-handoff.md` evidence boundaries explicitly.
