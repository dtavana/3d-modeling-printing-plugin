# Verification & Print Handoff Reference

Read this reference before running Stage 4 verification, exporting final deliverables, or writing the Stage 5 handoff report.

---

## Five-Layer Verification Gate

Do not declare a CAD model complete until every applicable verification layer passes (or is explicitly logged as **Not Run** when the required tool is absent).

### Layer 1 — Rebuild & History Health
- Confirm rollback/timeline marker sits at the **end of history** (unless preserving an intentional state requested by the user).
- Run a full rebuild (`Compute All` / `Force Rebuild`) and verify **zero unresolved errors or warnings** on sketches, features, mates/joints, and equations.
- Confirm browser/feature tree cleanliness: meaningful part/component/feature names and **zero stray temporary construction bodies** left visible or exported.

### Layer 2 — Parametric Wiring & Perturbation Stress-Test
A parameter existing in the parameter table does **not** prove features actually use it.
1. Inspect sketch dimensions, extrusion extents, pattern counts, and fillet radii to confirm they evaluate from parameter expressions rather than hardcoded literals, and verify **zero unused/dead Tier 2 parameters** (every parameter listed in Key Tuning Parameters must drive a sketch or feature).
2. When editability/tunability is part of the deliverable:
   - **Save a baseline checkpoint first.**
   - Perturb **both** an envelope/wall parameter (for example, `+0.5 mm` on `wall_thickness` or `+2 mm` on `envelope_width`; plus pattern count if variable counts are required) **and** the primary post-print fit-tuning clearance parameter(s) across the expected coupon adjustment range (e.g., `+0.25–0.50 mm` per side) so tight helper sketch or fillet headroom is caught before printing the fit-test coupon.
   - Rebuild, verify zero broken features/fillets, and check that the measured bounding box, wall thickness, or mating gap actually changed by the expected delta.
   - **Restore the approved parameter values**, rebuild again, and confirm the restored parameter values and geometry match baseline before final save/export.

### Layer 3 — Numeric Geometric Verification
Numbers come from CAD geometry queries/measurements, never visual estimation:
- **Body & component counts:** Match expected part count (especially after patterns, mirrors, and boolean splits).
- **Bounding box (`X × Y × Z`):** Match brief envelope within tolerance and verify the oriented part fits inside the user's stated printer build volume (with margin for skirt/brim if tight).
- **Volume & mass sanity:** Non-zero positive solid volume; check shell/hollow cuts actually reduced volume as expected.
- **Minimum walls, webs & holes:** Verify thin standing walls, horizontal floors, and narrowest webs between patterned holes/slots meet `dfm-and-printability.md` minimums for the user's nozzle and layer height.
- **Assembly clearances & interference:** Check mating part gaps numerically and check zero unintended solid intersection; verify insertion, removal, fastener tool access, and cleaning access travel.

### Layer 4 — Visual Multi-Angle & Section Review
When viewport screenshots or render tools exist (pictures check arrangement and shape; geometry checks verify numbers):
- Inspect **Top**, **Bottom (bed-contact footprint)**, **Front/Side**, **Isometric**, and **Section Cut** views for enclosed interiors or blind pockets.
- Confirm:
  - Expected flat bed-contact footprint (no accidental bottom overhang fillets or floating tabs)
  - No missing cutouts, flipped countersinks/counterbores, or stray artifacts
  - Symmetric/patterned features and finishing fillets cover every intended edge cleanly

### Layer 5 — Export & Mesh/Slicer Readiness
- **Save native editable CAD first** (`.f3d`/`.f3z`, `.SLDPRT`/`.SLDASM`, etc.) after restoring approved parameter values.
- **Export print mesh:**
  - Prefer **`.3mf`** (preserves units and multi-body structure cleanly); export **`.stl`** when requested or needed by downstream tools.
  - Verify mesh units (`mm`) and sufficient tessellation refinement on curves so circular holes and fillets do not visibly facet.
  - Export optional **`.step`** if interchange or downstream engineering review is requested.
  - Use explicit **absolute output paths**, ensure parent directories exist, and confirm exported files exist with non-zero byte counts.
- **Mesh & slicer verification (if CLI/slicer tools exist):**
  - Check watertight/manifold status, consistent outward normals, single/expected connected shells, and scale.
  - Slice or inspect toolpaths for missing thin walls, excessive overhangs without supports, bed fit, and realistic print time/filament estimate.
  - If no mesh/slicer tool is available in the session, explicitly report slicer verification as **Not Run** and list the exact checks the user should verify after opening in their slicer.

### Bounded 2-Pass Verification Rule
If any Layer 1–5 check fails, fix the root geometry or sketch issue and re-run the **full** verification gate (up to **2 fix-and-recheck passes**). If a check still fails after pass 2, stop and report the exact blocker rather than piling on brittle workarounds.

---

## Evidence Status Taxonomy

Never collapse separate verification layers into a single vague claim:

| Status | Meaning | Reporting rule |
| --- | --- | --- |
| **Passed** | Observed directly from CAD geometry, rebuild audit, file check, or slicer CLI output | Cite exact measured numbers (`X × Y × Z`, body count, volume, file size) |
| **Warning** | Passed build, but thin margin, high overhang, or unverified edge coverage remains | Name the exact feature/risk and mitigation |
| **Failed** | Hard blocker (broken feature, zero volume, self-intersection, bed-volume overflow, non-manifold mesh) | Fix before handoff, or report concrete blocker without claiming completion |
| **Not Run** | Check skipped because required tool (e.g., slicer CLI or physical printer) is absent | State plainly as not run; never imply physical fit or slice success |

> **Physical-Fit Disclaimer:** Passing CAD geometry checks and even slicer checks does **not** prove physical fit on a real printer. Mark physical fit as provisional until a test coupon or full part is printed and measured.

---

## Stage 5 Handoff Output Template

Keep the user-facing handoff concise, structured, and immediately actionable:

1. **Deliverables & Saved State**
   - Native CAD file/version and location
   - Exported mesh/interchange files (`.3mf`, `.stl`, `.step`, coupon files) with verified paths
2. **Key Tuning Parameters**
   | Parameter | Approved Value | Controls | If Tight → Adjust | If Loose → Adjust |
   | --- | --- | --- | --- | --- |
   | *(example)* `radial_clearance` | `0.20 mm` (per side) | Lid-to-base slip fit | Increase (`0.25 mm`) | Decrease (`0.15 mm`) |
3. **Print Orientation & FDM Notes**
   - Intended bed-contact face (`+Z` direction), expected support/brim intent, critical features sized for stated nozzle/layer height (never prescribe universal temps/speeds).
   - Recommend printing a fast **fit-test coupon** first if mating tolerances are tight or print time is high.
   - If tolerances were already tuned from a fit-test coupon, record the coupon's critical slicer assumptions (`nozzle_d`, `layer_h`, wall printing order, and zero vs. non-zero X-Y hole/contour compensation) so downstream slicing (e.g., via `bambu-lab-printing`) preserves the validated fit without double-compensating.
4. **Verification Summary**
   - **Passed:** Rebuild/timeline health, perturbation test (parameter tested + restored), exact bounding box & body count, export file verification, any mesh/slicer checks run.
   - **Warnings / Provisional:** Any thin sections, overhang areas, or provisional physical fit.
   - **Not Run:** Slicer toolpath check (if not run here — give 2–3 specific checks for Bambu Studio / PrusaSlicer / OrcaSlicer) + physical print verification.
5. **Reversible Assumptions & Next Steps**
   - Concise list of any assumed defaults.
   - If the user is printing on a **Bambu Lab** printer, offer to hand off the exported `.3mf`/`.stl` directly to the **`bambu-lab-printing`** skill for slicing, AMS matching, and pre-print safety checks.
