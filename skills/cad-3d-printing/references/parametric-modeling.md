# History-Based Parametric Modeling Reference

Read this reference when planning parameter structure, part/component hierarchy, sketches, patterns, or cross-CAD terminology.

## Cross-CAD Terminology Map

The modeling principles in this skill apply across history-based parametric CAD tools. Adapt UI/API terms to the active CAD package:

| Concept | Autodesk Fusion | SolidWorks | SolidCraft | Onshape | FreeCAD |
| --- | --- | --- | --- | --- | --- |
| Driving variables | User Parameters | Global Variables & Equations | Parameters | FeatureScript / Variable Studio | Spreadsheet / VarSet |
| Part isolation | Components | `.SLDPRT` files (or multi-body) | Named Bodies | Part Studio parts | Part / Body containers |
| Assembly linkage | Joints & As-Built Joints | Mates (first part Fixed) | Multi-body / Datum placement | Mate Connectors | Assembly Joints |
| Feature history | Timeline (+ marker) | FeatureManager Design Tree (+ rollback bar) | Feature Timeline | Feature List (+ rollback bar) | Model Tree |
| Native editable export | `.f3d` / `.f3z` | `.SLDPRT` / `.SLDASM` | `.sc` | `.step` + document version | `.FCStd` |

---

## Three-Tier Parameter Architecture

Define named parameters **before** drawing sketches. Keep three tiers strictly separated in parameter names and comments:

| Tier | Purpose | Examples | Rule |
| --- | --- | --- | --- |
| **1. Measured inputs** | Physical size of the real-world object being held, mounted, or cleared | `housing_inside_d`, `pcb_width`, `screw_pitch`, `available_height` | Record reference surface in comment; never mutate during post-print fit tuning |
| **2. Tunable allowances** | Manufacturing offsets, clearances, wall thicknesses, finishing radii | `radial_clearance`, `top_clearance`, `wall_thickness`, `nozzle_width`, `edge_radius` | Document whether clearance is **per side** or **total** |
| **3. Derived expressions** | Geometry dimensions computed algebraically from Tier 1 + Tier 2 | `outer_d = housing_inside_d - 2 * radial_clearance`<br>`cavity_w = pcb_width + 2 * side_clearance` | Express relationships mathematically; never duplicate literal numbers |

### Parameter Hygiene Rules

- **Per-side vs. total clarity:** A radial clearance changes a diameter twice (`+ 2 * radial_clearance` or `- 2 * radial_clearance`), whereas an axial clearance usually changes height once (`available_height - top_clearance`). State this explicitly in parameter comments.
- **Dimensionless counts:** Keep pattern counts, rib counts, and multipliers unitless (`slot_count = 12`, no `mm` suffix).
- **Avoid circular references:** Dependency flow must stay one-way (`Measured + Allowance → Derived → Feature`).
- **Keep calibration separate from geometry:** Track material shrinkage or horizontal hole compensation separately from nominal fit clearance so switching filaments does not corrupt assembly math.
- **No unnecessary parameters:** Do not create parameters for geometry better expressed by coincidence, midpoint, concentricity, or symmetry constraints.

---

## Part, Component & Assembly Ownership

- **Isolate separate physical parts before sketching:** Create, name, and activate the target component/part first. Turning loose bodies into separate components later often leaves original sketches and construction planes orphaned in the top-level root.
- **Multi-body vs. multi-part:** One physical print piece can use temporary construction bodies that are combined (`Join`/`Cut`) inside its own part/component; separate interlocking or multi-material printed pieces belong in distinct components/parts.
- **Ground the root and use explicit constraints:** Fix/ground the primary base component and relate mating parts with intentional Joints or Mates so parameter changes move mated features predictably without unintended drift.

---

## Sketch Hygiene

- **Anchor to stable datums:** Sketch on Origin planes (`XY`, `XZ`, `YZ`), Origin axes, or offset construction planes built from Origin datums rather than B-rep faces created by downstream fillets or cuts that may re-index or disappear on rebuild.
- **Constrain before dimensioning:** Apply geometric constraints (`Coincident`, `Concentric`, `Symmetric`, `Parallel`, `Perpendicular`, `Equal`, `Tangent`) first, then drive remaining degrees of freedom with named parameters.
- **Do not abuse `Fix`:** Locking lines in place with `Fix` hides missing geometric relationships and breaks parametric scaling.
- **Verify closed profiles:** Confirm the expected profile count before extruding or revolving. Self-intersections, microscopic overlaps, or unclosed gaps produce split or missing profiles silently.

---

## Feature Ordering & Timeline Discipline

Build in stability order and **name every sketch, plane, body, and feature** cleanly:

1. **Datum setup:** Origin references, offset planes, parameter table.
2. **Primary envelope:** Main base solid establishing overall dimensions and bed-contact face.
3. **Functional features:** Mounting bosses, internal cavities, cutouts, fastener clearances, alignment pins.
4. **Seeded patterns & mirrors:** Verified single seed feature multiplied cleanly.
5. **Finishing fillets & chamfers:** Aesthetic edge breaks, lead-ins, stress-relief radii.

### Feature Stability Rules

- **Check operation, direction, extent, and target body:** A valid-looking preview can still create an extra floating body (`New Body`) instead of merging (`Join`) or cut the wrong solid (`Cut`).
- **Prefer associative extents:** Use `To Object`, `Up To Surface`, or `Through All` for through-holes and cutouts rather than hardcoding blind cut depths that break when wall thickness increases.
- **Save checkpoints before fragile operations:** Shelling, complex lofts, sweeps, multi-edge fillets, and variable-count patterns are the likeliest operations to fail on parameter changes.

---

## Seed-Then-Pattern Discipline

Patterning an unverified feature multiplies defects:

1. **Verify the seed first:** Check slot width, remaining base thickness, draft/overhang angle, and boolean target on the single seed feature.
2. **Check chord vs. arc vs. straight width:** On circular patterns, arc spacing, chord distance, and straight slot width diverge rapidly at smaller radii. Verify the narrowest remaining web or tooth between patterned cutouts directly in 3D geometry.
3. **Check wraparound closure:** Verify both interior spacing and the gap between the last instance and the first instance.
4. **Choose appropriate compute type:** Identical/fast pattern modes may fail or produce invalid walls when instances cross varying adjacent faces; switch to full geometric/adjust compute when boundaries change across instances, and always verify resulting body/face counts.

---

## Fillets & Chamfers

- **Keep finishing fillets late:** Adding large cosmetic fillets early creates shifting tangent faces that break downstream sketches and projections.
- **Separate functional vs. cosmetic radii:** Name structural or clearance-critical radii explicitly (e.g., `snap_root_radius`, `corner_keepout_r`) separately from cosmetic `edge_radius`. Place structural radii early only when later features rely on them.
- **Respect bed-contact edges:** On the build-plate face, use a sharp footprint or a small 45° chamfer rather than a vertical fillet (see [`dfm-and-printability.md`](dfm-and-printability.md)).
- **Inspect coverage:** Verify every intended edge (especially across patterned slots or internal corners) actually received the fillet rather than trusting a single successful feature status.

---

## Post-Print Tuning Hygiene

When iterating after a test print:
- Never overwrite **Tier 1 Measured Inputs** unless you physically re-measured the mating object and found an error.
- Adjust only **Tier 2 Tunable Allowances** (e.g., `radial_clearance`, `hole_clearance`, `xy_shrink_comp`) so your design history stays an accurate record of object size vs. printer compensation.
