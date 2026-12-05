# Bambu Printer Control, MCP Adaptation & Safety Reference

Read this reference before executing live printer queries, mutating commands, or troubleshooting Bambu MCP / LAN connectivity.

---

## 1. Adapting Across Bambu MCP & Local Tooling

Different users run different Bambu MCP servers or slicer setups (local MQTT/FTPS bridges, fleet servers, slicer-wrapped MCPs, or Bambu Studio + Bambu Connect). Adapt cleanly without hardcoding specific tool names:

1. **Discover available tools at session start:** Group exposed tools by capability:
   - *Read-only telemetry:* printer list, status/temperatures/progress, AMS inventory, HMS diagnostics, chamber camera snapshot, SD/cache file list
   - *File transfer:* upload/download `.gcode.3mf` / `.3mf`
   - *Job control:* start print, pause, resume, stop/cancel, skip object
   - *Hardware/environment:* chamber light, fan speeds, nozzle/bed temp, AMS load/unload/drying, speed profile, raw G-code
2. **Handle connection modes accurately:**
   - Many local MQTT/FTPS MCP servers require the printer to be in **LAN Only Mode** (and **Developer Mode** on newer firmware) before local print-start or hardware commands are accepted.
   - If a printer is cloud-connected or uses Bambu Connect instead of local Developer Mode, local print commands may fail with authorization/mode errors. Report the mode requirement clearly to the user instead of retrying blindly.
3. **No fallback guessing:** If no printer MCP is connected, guide the user cleanly through Bambu Studio / Bambu Connect / SD card workflow and never claim live telemetry access.

---

## 2. Multi-Printer Fleet Discipline

- Always identify the **specific target printer** by name/alias/model before any decision.
- If multiple printers exist and the user didn't name one (e.g., *"start the print"*), ask which printer to use — **never** pick arbitrarily or broadcast start/motion commands across all printers.

---

## 3. Physical Safety Rules & Confirmation Matrix

| Action Category | Pre-Approval Required? | Safety Checks |
| --- | --- | --- |
| Status, temps, AMS list, HMS errors, camera frame, file list | **No** (read-only) | Never expose IP credentials, serials, or LAN access codes |
| Upload file to printer cache/SD | **Confirm target printer & overwrite** if replacing existing file | Verify `.3mf`/`.gcode.3mf` matches target printer & plate |
| Start print | **Yes — mandatory Stage 2 summary** | Verify camera plate clear, HMS ok, AMS tray, nozzle, plate type |
| Pause / Resume / Skip object | **Confirm target & object ID** (except urgent safety pause) | Inspect camera/object list first so wrong object isn't skipped |
| Cancel / Stop print | **Confirm**, unless user explicitly asked for an immediate stop | Wait for telemetry confirming stopped state before reporting |
| Heat nozzle/bed, home/move axes, AMS load/unload, start drying | **Yes — explicit values & printer** | Check bed clearance before homing/Z moves; confirm material before drying temp |
| Raw G-code | **Yes — avoid unless strictly necessary** | Explain exact command impact; never send blind rapid moves or unsafe temps |

### Telemetry Honesty Limits

- **Nozzle & build plate:** Unless the printer hardware explicitly senses and reports verified nozzle metadata, treat software-reported nozzle size/material and build-plate type as **configured values** that the user should visually confirm at the printer.
- **Non-RFID / user-configured AMS spools:** Treat assigned AMS filament profiles lacking RFID remaining-spool or sub-brand verification (e.g., null remaining percent or blank sub-brand) as **user-configured values** rather than hardware-verified filament, and confirm actual spool identity (especially for third-party spools with lower volumetric flow or temperature limits) with the user.
- **Camera confirmation:** A camera frame helps spot obvious leftover prints or spaghetti, but lighting, angle, and dark plates can hide thin purge scraps or warped edges — always remind the user to confirm a clean build plate.

### AMS Multi-Spool Drying Safety

- Before starting an AMS drying cycle for higher-temperature materials like **PETG**, inspect **every spool** loaded in that AMS unit: **PLA and TPU soften and deform at PETG drying temperatures** and must be removed first (or the drying temperature must remain capped below the lowest-softening filament present in the chamber).

---

## 4. Camera & HMS Diagnostics Workflow

- **Before starting:** Check the chamber camera snapshot for previous parts, brim scraps, or loose purge strips on the bed.
- **During printing:** Look for first-layer lift, corner warping, stringing blobs, or detached spaghetti; if a failure is visible, pause promptly and show/describe the finding so the user can cancel or skip the failed object.
- **HMS faults:** Read active Health Management System alerts before launching jobs. Translate codes or warning summaries into clear user actions (e.g., filament tangle/runout, cutter stuck, nozzle/heatbed fault, AMS slot issue) rather than ignoring minor warnings.

---

## 5. Credential & Privacy Hygiene

- Keep printer IP addresses, serial numbers, LAN access codes, and cloud tokens inside the user's local MCP config or environment variables.
- Never copy, echo, or commit secrets into chat output, README files, `.3mf` metadata notes, or repository files.
- If a credential/connection error occurs, tell the user which config parameter is missing or rejected without asking them to paste raw secrets into public logs.
