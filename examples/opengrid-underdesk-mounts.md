# Example: Under-Desk Kasa HS300 & Power Brick `openGrid` Mounts

End-to-end walkthrough of using **`cad-3d-printing`** + **`bambu-lab-printing`** to design and prepare zero-support PETG mounts for a Kasa HS300 power strip and a laptop power brick hanging from `openGrid` Lite tiles (`28 mm` spacing) via `multiConnect_Screw_Lite` snaps.

- **CAD:** Autodesk Fusion
- **Material & Printer:** Black PETG on a Bambu Lab P2S
- **Supports:** None (printed upright on outer `4.0 mm` end-stop wall, `Z = 0`)

---

## 1. Intake & Keep-Out Decisions (`cad-3d-printing`, Stage 1)

Instead of jumping straight to a box, the workflow forces clearance, orientation, and cord/port-exit checks up front:

![HS300 Option 1: Outlets Facing Down](assets/preview_hs300_option1_down.png)
![HS300 Option 2: Outlets Facing Sideways](assets/preview_hs300_option2_sideways.png)

| Option | **HS300 — Option 1 (Outlets Down)** | **HS300 — Option 2 (Outlets Sideways)** |
| :--- | :--- | :--- |
| **Bare drop below desk** *(incl. `4 mm` Lite tile)* | `2.1"` (`53.3 mm`) | `3.1"` (`79.3 mm`) |
| **Total drop *with plugs inserted*** | `~4.5" – 5.5"` (plugs & cords hang straight down) | `~3.1"` (plugs exit horizontally straight toward the Underware cable trunk) |
| **Cable concealment** | Moderate — plugs hang visibly lower below the strip | Best — plugs stay tucked behind the `3.1"` height |
| **Access & visibility** | Easiest (outlets, power buttons, status LEDs face down) | Good (`50.5 mm` open front/back window) |
| **`openGrid` footprint & snaps** | `3u × 14u` (`4` snaps at `12u × 1u` = `336 × 28 mm`) | `3u × 14u` (`4` snaps at `12u × 1u` = `336 × 28 mm`) |
| **Printed bracket size (each)** | `72.5 × 49.3 × 46.0 mm` | `62.0 × 75.3 × 46.0 mm` (widened flange + `45°` gussets to resist sideways plug torque) |

For the **power brick (Option A — open both ends)**:

![Power Brick Mount Option A: Open Both Ends](assets/preview_power_brick.png)

- **Drop below desk** *(incl. `4 mm` Lite tile)*: `1.5"` (`41.9 mm`)
- **`openGrid` footprint & snaps:** `3u × 6u` (`4` snaps at `5u × 2u` = `140 × 56 mm`)
- **Cooling & cord routing:** Both short ends leave a `57.5 × 21.0 mm` cord-exit cutout; `91 mm` of the center body and a `53.5 mm` bottom vent slot stay open for airflow.
- **Printed bracket size (each):** `84.5 × 37.9 × 42.0 mm`

> **Real-world lesson from the same build:** On the companion USB-C dock clamshell, missing a port-face check caused an end-cap redesign later to add a `Laptop Host` cable cutout. That is why `cad-3d-printing` enforces an explicit **6-face keep-out map** before modeling enclosures.

---

## 2. Three-Tier Parameter Stack (`cad-3d-printing`, Stage 2)

Nominal real-world dimensions stay separate from tunable FDM allowances so post-print tuning never mutates measured inputs:

| Tier | Feature | Parameter / Value | Notes |
| :--- | :--- | :--- | :--- |
| **1. Measured input** | `multiConnect_Screw_Lite` snap | `Ø20.0 mm` head, `45°` cone, `Ø15.0 mm` neck | Measured directly off the printed snap mesh |
| **1. Measured input** | Kasa HS300 (published) | `360.0 × 63.3 × 37.5 mm` | Nominal strip envelope |
| **1. Measured input** | Power brick (measured) | `165.1 × 76.5 × 27.0 mm` | Measured brick envelope |
| **2. Tunable allowance** | Multiconnect slot clearance | `+0.30 mm/side` | Sliding fit onto mushroom heads |
| **2. Tunable allowance** | HS300 width / height / axial | `+0.5–0.6 mm/side` / `+1.0–1.2 mm` / `+2.0 mm` | Total axial span margin for easy slide-in |
| **2. Tunable allowance** | Brick width / height / axial | `+0.5 mm/side` / `+0.6 mm` / `+2.0 mm` | Total axial span margin |
| **3. Derived output** | Multiconnect slot geometry | `20.6 mm` head slot, `15.6 mm` neck slot, `4.3 mm` depth | Inside `6.8 mm` backplate |
| **3. Derived output** | HS300 inner span | `362.0 mm` | `360.0 + 2.0 mm` axial allowance |
| **3. Derived output** | Brick pocket width / height / span | `77.5 mm` / `27.6 mm` / `167.1 mm` | Driven directly from Tier 1 + Tier 2 |

---

## 3. Zero-Support FDM DFM (`cad-3d-printing`, Stage 3)

![Multiconnect Dovetail Slot Detail](assets/preview_bracket_detail.png)

- **Upright print orientation:** Brackets stand on their outer `4.0 mm` end-stop wall (`Z = 0`) so layer lines wrap continuously around the load-bearing pocket.
- **Self-supporting Multiconnect slots:** On the **Left** bracket, slots stop at `Z = 6.7 mm` and exit open at the top (`46 mm`). On the **Right** bracket, slots enter from the bottom (`Z = 0`) and close with a **45° tapered ceiling** anchored straight to the `6.8 mm` backplate — zero bridges, zero supports.
- **One-motion install:** Slip both brackets onto the ends of the device, line up over the `4` `multiConnect_Screw_Lite` mushrooms, and slide the assembly horizontally until all `4` slots seat together.

---

## 4. Bambu Lab P2S Pre-Print Safety Gate (`bambu-lab-printing`, Stage 2)

Before any print starts, `bambu-lab-printing` stops with a confirmation summary populated from live telemetry (example template — never filled from guesses):

```text
Target printer:  Bambu Lab P2S
Job & plate:     <exported_plate>.gcode.3mf (Plate 1)
Filament:        Black PETG -> <verified AMS slot or external spool>
Hardware:        <telemetry-reported nozzle size/type> | Plate: <user-verified plate + release layer if Smooth PEI>
HMS status:      <live check: no critical faults>
Estimates:       <sliced time> | <sliced filament mass>
Plate camera:    <live snapshot observation: plate clear / debris check>

Proceed to start print? (Waiting for explicit confirmation)
```

---

## 5. Post-Print Caliper Tuning Loop (`bambu-lab-printing` → `cad-3d-printing`)

If a real test print binds or rattles:

1. Measure with calipers (separating first-layer elephant's foot from uniform XY fit error).
2. Update **only Tier 2 allowance parameters** (for example, bump the `+0.30 mm/side` Multiconnect sliding clearance slightly if tight, leaving the `Ø20.0 mm` / `Ø15.0 mm` Tier 1 measured inputs untouched).
3. Rebuild, re-verify bounds and feature health, and re-export `.3mf`.
