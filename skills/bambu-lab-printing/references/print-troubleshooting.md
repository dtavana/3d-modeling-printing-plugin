# Bambu Print Troubleshooting & Closed-Loop CAD Tuning

Read this reference when diagnosing failed/imperfect prints or turning real-world caliper measurements into clean `cad-3d-printing` parameter updates.

---

## 1. Triage Matrix: Fix in Printer/Slicer vs. Fix in CAD

Determine **where** the root cause lives before changing CAD geometry unnecessarily:

| Symptom | Likely Printer / Slicer Fix | Likely CAD Fix (`cad-3d-printing`) |
| --- | --- | --- |
| Entire first layer won't stick | Clean plate (dish soap + warm water), verify plate preset matches physical plate, adjust first-layer temp/speed | Bottom face isn't truly coplanar/flat, or contact footprint is tiny (remove bottom fillet, add contact pads/tabs) |
| Corners lifting / warping | Add outer brim or mouse-ears, reduce/disable **Aux fan** (`0–40%`), keep chamber draft-free for PETG | Sharp 90° XY corners concentrating stress (add outer XY corner fillets), long rigid solid footprints |
| Extruder clicking / mid-print jam (PLA or TPU) | **Heat creep** (PLA): turn chamber heat off and open door / vent top glass; **TPU**: dry thoroughly, slow volumetric flow, check PTFE drag | Unrelated to CAD unless thin-gap nozzle retractions are excessive |
| Burnt blobs, zits, or nozzle scrapes (PETG) | Switch `Grid` infill to **`Gyroid` / `Cross Hatch`**, dry PETG spool, enable `Avoid crossing wall`, verify flow ratio | Narrow tight slots causing nozzle buildup or trapped travel |
| Stringing, wisps, popping | Dry hygroscopic filament (**PETG / TPU**), tune retraction/temp, enable `Avoid crossing wall` | Very narrow slots (`< 1.5× nozzle`) bridging stringing across gaps |
| Drooping overhangs / ugly undersides | Slow overhang speeds, increase part cooling (or lower `layer_h`), enable selective supports (or PLA↔PETG interface w/ high flush) | Unsupported overhang `< 45°`, wide unanchored bridge, or large horizontal circular hole (convert to 45° chamfer / teardrop) |
| Thin walls missing in slice preview | Enable **Arachne** wall generator or switch to smaller nozzle | Wall thinner than ~2× nozzle width (`wall_thickness` too small) |
| Snap-fit or bracket broke under load | Increase wall loops (`4–6`), use `<= 50%` nozzle `layer_h`, dry PETG, or check flush volume if multi-material | Sharp 90° internal notch (add fillet) or clip flexed across Z layers (reorient to XY plane with tapered beam + root fillet) |
| Uniformly tight/loose mating fit | Verify flow calibration or use slicer **X-Y Hole / Contour Compensation** (uniform machine offset) | Tune Tier 2 allowance parameter (`radial_clearance`, `hole_clearance`, `xy_shrink_comp`) |

---

## 2. Diagnostic Playbook for Physical Fit Issues

Before editing CAD clearances, measure the printed test coupon or part accurately with calipers so you separate **printer calibration artifacts** from **CAD clearances**:

1. **Check the bottom `0.5–1.0 mm` separately from mid-height:**
   - If *only* the bottom edge binds while the rest slides freely, the issue is **elephant's foot** (first-layer squish). Fix via slicer **Elephant's Foot Compensation** or add a small `45°` bottom chamfer (`0.4–0.8 mm`) in CAD — do **not** widen the entire hole/slot clearance.
2. **Compare actual vs. CAD nominal on outer & inner features:**
   - Outer width too large *and* inner bore too small by roughly the same amount (`±0.1–0.2 mm`) across the whole part → uniform **XY perimeter offset** or slight over-extrusion; calibrate flow or apply slicer **X-Y Hole / Contour Compensation** (remember slicer values are **radius-based**: `+0.1 mm` widens a hole diameter by `+0.2 mm`).
   - Uniform percentage shift across large spans → **material shrinkage** (`xy_shrink_comp` in CAD or filament shrinkage compensation in slicer, kept separate from fit clearance).
   - Vertical holes (`Z` axis) undersized while outer XY dimensions match → polygon faceting + perimeter squish; use `Outer/Inner` wall order (when overhangs permit) or adjust `hole_clearance` in CAD.
3. **Check orientation & support scars:**
   - Never tune clearances to compensate for uncleaned support burrs on a supported face — first fix orientation/chamfers, support Z-distance, or dissimilar PLA↔PETG support interfaces.

---

## 3. Handing Caliper Deltas Back to `cad-3d-printing`

When a dimensional change in CAD is warranted, output a crisp adjustment brief to pass into `cad-3d-printing`:

```text
POST-PRINT CAD TUNING DELTA
===========================
- Printed setup:    [Printer, nozzle diameter, layer height, material, orientation]
- Measurement note: [e.g., M4 bore measured 3.95 mm vs 4.30 mm CAD; lid slip fit 0.15 mm/side bound tightly]
- Parameter updates (Tier 2 allowances only — keep Tier 1 measured inputs unchanged):
  - [e.g.] radial_clearance: 0.15 mm -> 0.22 mm (per side)
  - [e.g.] hole_clearance:   0.30 mm -> 0.45 mm (diametral)
- Geometry / DFM notes:
  - [e.g.] Add 0.5 mm 45-deg bottom chamfer to eliminate first-layer elephant's foot bind
- Re-export targets: [.3mf / updated .f3d or .SLDPRT]
```

After `cad-3d-printing` rebuilds, verifies, and re-exports the updated `.3mf`, return to Stage 1–2 of `bambu-lab-printing` to re-slice and run the Pre-Print Safety Gate (ideally starting with a fast fit coupon if the full part is large).
