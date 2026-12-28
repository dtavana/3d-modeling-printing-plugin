# Example: 2025 Kia Seltos S Center Console Tray (`SolidCraft` + Bambu Lab P2S)

Multi-CAD companion example using **`cad-3d-printing`** (`references/solidcraft.md`) + **`bambu-lab-printing`** to design a multi-part center armrest console tray in **SolidCraft** and iterate rapidly through physical fit-test coupons on a **Bambu Lab P2S** before committing to the full print.

- **CAD:** SolidCraft (editable `.sc` timelines + `.3mf`/`.step` exports)
- **Printer:** Bambu Lab P2S (`0.4 mm` nozzle, `Textured PEI Plate`)
- **Strategy:** Build a fast perimeter fit-test coupon first, validate against real vehicle fit videos, update only parametric inputs, then mirror verified clearances onto the full 2-zone tray

---

## 1. Multi-Part 2-Zone Concept (`cad-3d-printing`, Stage 1–2)

![2025 Kia Seltos S 2-Zone Multi-Part Console Tray](assets/seltos_2zone_hero.png)

Provisional 6-body architecture modeled in `seltos_2025_console_tray.sc` (`27` timeline features):

- **Main tub (`tray_body`):** Shallow `35.0 mm` total height (`30.6 mm` clear depth above `2.4 mm` floor + `2.0 mm` TPU mat) leaving deep-bin storage underneath, with a straight rear flange to clear armrest lid hinges and a front finger-lift slot (`28 × 8 mm`).
- **2-bay split:** Left main/wallet bay (`94.0 mm` main / `81.0 mm` stepped front nose × `164.4 mm` length) and right key-fob/utility bay (`45.0 mm` main / `32.0 mm` front nose × `164.4 mm` length).
- **Accent & grip inserts:** Flush rim inlay, 2 floor accent frames, and 2 removable ribbed TPU 95A grip mats.

### Parametric Perturbation Check (`cad-3d-printing`, Stage 4)

Before exporting, changing `tray_depth` `35 → 45 → 35 mm` confirmed downstream features move cleanly without breaking unrelated geometry:

- `tray_body` Z shifted `0..35 → 0..45` (`+10.0 mm`, volume `133,437 → 153,330 mm³`).
- `accent_rim_inlay` shifted `33.4..34.9 → 43.4..44.9` (`+10.0 mm`).
- `tpu_mat_left` remained anchored at `Z = 2.4..4.4`.
- Restoring `tray_depth` to `35 mm` returned the exact baseline total volume (`167,845.7 mm³`).

---

## 2. Iterative Fit-Test Coupon Loop (Real-World Tuning)

Because aftermarket tray dimensions carry several millimeters of uncertainty, a thin perimeter coupon (`seltos_2025_fit_coupon.sc`) was printed and test-fitted directly inside the armrest bin:

![Fit Coupon v1 vs. v2 Contour Comparison](assets/seltos_v1_vs_v2_comparison.png)

| Iteration | Observed Issue | Parametric Update |
| :--- | :--- | :--- |
| **v1 → v2** | Rear edge sat dead flush, but front-left/right skirt corners rode `~5–6 mm` high against the inward-sweeping console wall | `side_open_l`: `152.4 → 140.0 mm`; `front_open_w`: `149.5 → 146.5 mm`; `center_open_l`: `177.8 → 175.0 mm`; front corners `R12 → R18 mm` (max `8.5 mm` pullback); flange slimmed `6.0 × 2.2 → 5.5 × 1.8 mm` |
| **v2 → v3** | Front center and sides were still snug (requiring light inward squeeze), and 4 armrest-lid pegs met the resting lip at the corners | `rear_open_w`: `151.7 → 148.0 mm`; `front_open_w`: `146.5 → 143.5 mm`; `center_open_l`: `175.0 → 171.0 mm`; `side_open_l`: `142.0 mm`; `R_rear = 11 mm`, `R_front = 16 mm` (front arc `R = 100.3 mm`); added **4-corner peg-relief cutouts** |

![v3 Support-Free Fit-Test Coupon with 4-Corner Peg Reliefs](assets/seltos_fit_coupon.png)

On **v3**, removing the outer `5.5 mm` resting flange at all 4 corners clears the lid pegs while keeping the `2.8 mm` drop-in skirt continuous and resting on 4 wide flat ledges (rear center, front lip, and left/right middle sides).

---

## 3. Bambu Lab P2S Zero-Override Slice Check (`bambu-lab-printing`, Stage 1)

Verified round-trip slice of the v3 coupon project (`fit_test_coupon_P2S_PLA.3mf`, `203 KB`, `0` embedded `.gcode` files in the prepare-ready project):

- **Layer height / walls / infill:** `0.20 mm`, `3` walls, `15%` gyroid infill, `reduce_crossing_wall: 1`
- **Plate & supports:** `Textured PEI Plate`, supports **OFF**, brim **OFF**
- **Geometry & estimates:** `69` layers (`13.80 mm`), `40m 49s` model / `47m 51s` total, `31.44 g` PLA

---

## 4. Current Status (Evidence Boundary)

- **Verified:** SolidCraft rebuild + perturbation test (full 2-zone tray), v1/v2 physical test-fit diagnosis from real vehicle video, and v3 P2S slice check (zero supports/brim).
- **Pending:** Physical v3 coupon test-fit and armrest lid-latch check before mirroring the verified v3 footprint and 4-corner peg reliefs onto the full 2-zone tray (`seltos_2025_console_tray.sc`).
