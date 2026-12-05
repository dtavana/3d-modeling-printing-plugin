# SolidWorks Modeling & Execution Reference

Read this file when designing, modifying, or preparing FDM 3D-printable models in **SolidWorks**.

---

## 1. SolidWorks Architecture & Parametric Setup

- **Parts (`.SLDPRT`) vs. Assemblies (`.SLDASM`):**
  - For a single print-ready piece (including temporary build bodies combined via `Combine > Add/Subtract`), model in a clean `.SLDPRT`.
  - For multi-part prints, either model separate `.SLDPRT` files assembled in a `.SLDASM` with explicit **Mates** (ground/Fix the primary base component first), or build a master **multi-body `.SLDPRT`** and export/save individual bodies into separate printable parts.
- **Three-tier parameter stack via Global Variables & Equations (`Tools > Equations`):**
  - Define **Measured Inputs**, **Tunable Allowances**, and **Derived Expressions** as Global Variables and link sketch dimensions directly (`= "housing_inside_d" - 2 * "radial_clearance"`).
  - Keep equations acyclic and document `per side` vs. `total` allowances in equation comments.
  - Use **Configurations** when you want both a full part and a small **fit-test coupon** (suppressing non-mating features) inside the same `.SLDPRT` without duplicating files.
- **FeatureManager Design Tree discipline:**
  - Keep sketches anchored to `Front`, `Top`, `Right` planes or explicit Reference Planes rather than transient fillet/chamfer faces.
  - Use geometric sketch relations before dimensions; verify fully defined sketches (black geometry) without over-constraining or resorting to `Fix` relations.
  - Check the **Rollback Bar** position before editing or exporting — features below the rollback bar are suppressed until rolled back down.
  - Prefer `Up To Surface` / `Up To Next` / `Through All` end conditions over brittle blind cuts where wall thickness may change.
  - Name important planes, sketches, features, and solid bodies cleanly for reliable rebuilds and downstream edits.

---

## 2. Print Mesh & Native Exports

- **Preserve native CAD:** Save `.SLDPRT` / `.SLDASM` after a **Force Rebuild (`Ctrl+Q`)** confirms zero feature, sketch, or mate errors.
- **3MF (preferred) or STL export:**
  - Prefer **`.3mf`** (`File > Save As > 3MF`) so units and multi-body organization transfer cleanly to the slicer.
  - When exporting **`.stl`**, always check **Options**:
    - **Unit:** `Millimeters`
    - **Resolution:** `Fine` or `Custom` (tight enough deviation/angle tolerance to avoid visible polygon facets on cylindrical holes and fillets)
    - **Coordinate alignment:** Keep `"Do not translate STL output data to positive space"` checked when exporting multi-body parts or assembly components that must stay registered relative to one another.
- **Optional interchange:** Export **`.STEP` (`AP214` / `AP203`)** when sharing vendor-neutral geometry.

---

## 3. Verification & Automation Notes (COM API / MCP / Computer Use)

- **Internal API units are meters (`m`) and radians:** Regardless of document display units (`IPS` or `MMGS`), SolidWorks COM API methods (`SketchManager`, `FeatureManager`, parameter setters) take **meters** (`30 mm = 0.03` m). Always convert explicitly at script boundaries.
- **Check return values and rebuild status explicitly:** Many SolidWorks API calls return `Nothing` / `null` or `False` silently when selection marks or face selections fail. Check every created feature object, run `ForceRebuild3(True)`, and audit `GetErrorCode2` / feature warnings before continuing.
- **Avoid brittle screen-space selections in scripts:** Prefer named planes/sketches/features (`SelectByID2`) or persistent entity references instead of fragile point coordinates that shift when parameters change.
- **Verify numerically with Mass Properties & Interference Detection:** Query bounding box, solid body count, positive volume (`MassProperties`), and assembly interference (`Tools > Evaluate > Interference Detection`) rather than judging geometry from viewport screenshots alone.
- **Bounded UI / automation recovery:** Never reuse stale screen coordinates or feature tree row indices; keep at most two failed attempts on a control before diagnosing the actual blocker (blocked dialog, active sketch edit mode, rollback bar position), and never kill the SolidWorks process with unsaved documents.
- **Manual guided mode:** When no SolidWorks automation bridge is present, provide the exact **Global Variables & Equations** list, ordered **FeatureManager** recipe (plane, sketch relations, end conditions, boolean scope), **Mass Properties** sanity checks, and **STL/3MF Export Options**.
