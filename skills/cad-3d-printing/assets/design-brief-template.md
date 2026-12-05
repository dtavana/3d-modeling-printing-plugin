# Internal Design Brief Scaffold

> **Internal agent note-taking scaffold only.** Never paste this raw template to the user or ask them to fill it out as a form. Synthesize conversational answers here before modeling.

```text
CAD DESIGN BRIEF
================
- Model / Project Name:
- Task Entry Point:          [New design | Modify/audit existing | Post-print tune]
- Target CAD & Mode:         [Fusion | SolidWorks | Other] via [MCP | API | Computer Use | Guided]
- Available Check Tools:     [Geometry queries | Viewport/render | Mesh/slicer CLI | None]
- User Cadence Preference:   [Step-by-step checkpoints | Straight through to verified handoff]

1. Purpose, Loads & Environment
   - Function & mating parts:
   - Load direction (relative to print Z):
   - Thermal / UV / chemical / outdoor context:
   - Insertion, removal, & tool-cleaning path:

2. Confirmed Measurements (with reference surfaces)
   - [Measurement] = [Value + units] (ref: inside/outside face, center-to-center, etc.)
   - Superseded earlier values (if corrected):

3. Hardware & Mating Requirements
   - Fasteners / heat-set inserts / magnets / snap-fits:
   - Fit intent (press / snug / sliding / print-in-place):

4. FDM Print Context (user-provided; do not invent fixed brand presets)
   - Nozzle diameter & typical layer height:
   - Material family:
   - Printer build volume (if part nears limits):
   - Intended print orientation (bed-contact face, +Z axis):

5. Architecture & Three-Tier Parameter Plan
   - Components / Parts & Joints/Mates:
   - Measured Inputs:        (nominal object sizes — freeze during fit tuning)
   - Tunable Allowances:     (clearances [mark per-side vs total], wall/floor, fillets)
   - Derived Expressions:    (algebraic formulas linking inputs + allowances)

6. Reversible Assumptions
   - [Parameter / Choice] = [Assumed value] — [Why safe to adjust later]

7. Deliverables & Verification Targets
   - Native editable archive: [e.g., .f3d/.f3z or .SLDPRT/.SLDASM]
   - Print / interchange files: [.3mf / .stl / .step / fit coupon]
   - Key numeric checks:     [Expected X/Y/Z bounds, critical hole/clearance IDs, body count]
```
