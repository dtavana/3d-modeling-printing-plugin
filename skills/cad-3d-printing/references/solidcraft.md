# SolidCraft Modeling & Execution Reference

Read this file when designing, modifying, or preparing FDM 3D-printable models in **SolidCraft** via its MCP tools.

---

## 1. Feature & Sketch Workflow Rules

- **Chain 2-section linear lofts (`[A, B]`):** Across sharp width transitions, build consecutive **2-section linear lofts** (`[A, B]`, then `[B, C]`) instead of a single multi-section loft. Multi-section lofts can trigger SMLib spline overshoot and self-intersecting walls.
- **Order stepped pockets top-down from an open face:** Cut cavities from the outermost open face inward rather than cutting a deep/internal pocket first. Intermediate cuts that leave temporary closed internal cavities trigger timeline warnings.
- **Query `body_topology` before face or edge picks:** Always fetch live face and edge topology immediately before face-anchored sketches (`{ body, index }` with `project_edges: true`) or edge finishing (`solid.fillet` / `solid.chamfer` edge midpoints). Re-query after any upstream feature changes topology.
- **Prefer symmetric `distance` bed-contact chamfers on drafted walls:** Use symmetric `distance` chamfers for bottom/bed-contact edges adjacent to drafted faces — `angle` chamfers can fail when drafted corners leave tiny maximum chamfer distances.
- **Verify fully constrained sketches:** After creating or editing a sketch, call `sketch.solve({})` and confirm `status === "solved"` and `dof === 0` before extruding, lofting, or sweeping.

---

## 2. Viewport Hygiene & Export

- **Clear temporary viewport state:** Run `inspect.analysis { off: true }` and `inspect.section { clear: true }` before capturing verification screenshots or saving `.sc`, so stale analysis overlays or section planes are not left active.
- **Mark print orientation right before `.3mf` export:** Call `body.print_face` immediately before exporting and pass `lay_on_print_faces: true` on `.3mf` export. Note that `file.save` reports `print_faces_left_out` because `.sc` does not persist manual print-face overrides in the timeline — re-apply `body.print_face` whenever re-exporting.

---

## 3. Verification Notes

- Pair SolidCraft feature/timeline checks with Stage 4 checks in [`verification-and-handoff.md`](verification-and-handoff.md): verify zero timeline warnings, exact body counts, bounding box (`mm`), volume sanity, and both envelope and fit-clearance perturbations before restoring approved parameter values and saving `.sc`.
- Treat SolidCraft `.3mf` exports as raw CAD geometry; when slicing for Bambu Lab, hand off to the `bambu-lab-printing` skill and keep the raw CAD `.3mf` separate from Prepare-ready project `.3mf` deliverables.
