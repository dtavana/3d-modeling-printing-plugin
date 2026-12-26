#!/usr/bin/env python3
"""Verify Prepare-ready Bambu Studio / OrcaSlicer project .3mf files.

Pure Python standard library implementation with zero external dependencies.
Checks archive hygiene, preset & diff manifest integrity, workspace root
hygiene, material Aux-fan safety, and (unless --no-slice is given) runs a
zero-override round-trip slice to verify settings survival, mesh_stat
health, executable G-code temperatures/material type, brim absence, and
modal extrusion feedrates grouped by `; FEATURE:`.
"""

from __future__ import annotations

import argparse
import glob
import json
import pathlib
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from typing import Any

REQUIRED_SURVIVAL_KEYS = (
    "print_settings_id",
    "curr_bed_type",
    "elefant_foot_compensation",
    "brim_type",
    "wall_loops",
    "sparse_infill_pattern",
    "sparse_infill_density",
    "wall_generator",
    "wall_sequence",
    "additional_cooling_fan_speed",
)

MACOS_SLICER_CANDIDATES = (
    "/Applications/BambuStudio.app/Contents/MacOS/BambuStudio",
    "/Applications/OrcaSlicer.app/Contents/MacOS/OrcaSlicer",
)

PATH_SLICER_CANDIDATES = (
    "BambuStudio",
    "bambu-studio",
    "OrcaSlicer",
    "orca-slicer",
)

FORBIDDEN_ARCHIVE_PATTERNS = (
    ("embedded plate gcode", re.compile(r"^Metadata/plate_[^/]*\.gcode$", re.IGNORECASE)),
    ("embedded md5 checksum", re.compile(r"^Metadata/.*\.md5$", re.IGNORECASE)),
    ("embedded plate json", re.compile(r"^Metadata/plate_[^/]*\.json$", re.IGNORECASE)),
    (
        "embedded model_settings rels",
        re.compile(r"^Metadata/_rels/model_settings\.config\.rels$", re.IGNORECASE),
    ),
)

GCODE_FILE_METADATA_RE = re.compile(
    r"""<metadata\b[^>]*\bkey\s*=\s*["']gcode_file["']""",
    re.IGNORECASE,
)

CUSTOM_PRESET_MARKERS_RE = re.compile(
    r"(?:-\s*copy\b|\(\s*copy\s*\)|\b(?:custom|temp|tmp|unregistered|user)\b)",
    re.IGNORECASE,
)

BED_TYPE_TO_KEYS = {
    "textured pei plate": ("textured_plate_temp_initial_layer", "textured_plate_temp"),
    "textured_pei_plate": ("textured_plate_temp_initial_layer", "textured_plate_temp"),
    "high temp plate": ("hot_plate_temp_initial_layer", "hot_plate_temp"),
    "smooth pei plate / high temp plate": ("hot_plate_temp_initial_layer", "hot_plate_temp"),
    "hot_plate": ("hot_plate_temp_initial_layer", "hot_plate_temp"),
    "smooth pei plate": ("hot_plate_temp_initial_layer", "hot_plate_temp"),
    "cool plate": ("cool_plate_temp_initial_layer", "cool_plate_temp"),
    "cool_plate": ("cool_plate_temp_initial_layer", "cool_plate_temp"),
    "textured cool plate": ("textured_cool_plate_temp_initial_layer", "textured_cool_plate_temp"),
    "supertack plate": ("supertack_plate_temp_initial_layer", "supertack_plate_temp"),
    "engineering plate": ("eng_plate_temp_initial_layer", "eng_plate_temp"),
    "eng_plate": ("eng_plate_temp_initial_layer", "eng_plate_temp"),
}

MATERIAL_NOZZLE_BOUNDS = {
    "PLA": (180.0, 250.0),
    "PETG": (215.0, 285.0),
    "TPU": (195.0, 260.0),
    "ABS": (230.0, 300.0),
    "ASA": (230.0, 300.0),
    "PA": (240.0, 320.0),
    "PC": (250.0, 320.0),
}

ZERO_AUX_MATERIALS = {"PETG", "TPU"}
KNOWN_MATERIAL_FAMILIES = ("PETG", "TPU", "PLA", "ABS", "ASA", "PVA", "HIPS", "PC", "PA")
NON_PRINTING_PART_SUBTYPES = {"negative_part", "support_blocker", "support_enforcer"}
PLATE_GCODE_ID_RE = re.compile(r"^Metadata/plate_(\d+)\.gcode$", re.IGNORECASE)

TOKEN_RE = re.compile(r"([A-Za-z])([-+]?(?:\d+(?:\.\d*)?|\.\d+))")
SET_FILAMENT_TYPE_RE = re.compile(r"\bM1002\s+set_filament_type\s*:\s*([A-Za-z0-9_+\- ]+)", re.IGNORECASE)
FEATURE_RE = re.compile(r"^;\s*FEATURE:\s*(.+?)\s*$")
START_END_COMMENT_RE = re.compile(r"^;\s*(?:LAYER_CHANGE|CHANGE_LAYER|FEATURE:)", re.IGNORECASE)

TIME_COMMENT_PATTERNS = (
    re.compile(r";\s*total estimated time\s*:\s*([^;]+?)\s*(?:;|$)", re.IGNORECASE),
    re.compile(r";\s*estimated printing time(?:\s*\([^)]*\))?\s*=\s*([^;]+?)\s*(?:;|$)", re.IGNORECASE),
    re.compile(r";\s*model printing time\s*:\s*([^;]+?)\s*(?:;|$)", re.IGNORECASE),
)

GRAMS_COMMENT_PATTERNS = (
    re.compile(r";\s*total filament weight\s*\[g\]\s*:\s*([0-9.,\s]+)", re.IGNORECASE),
    re.compile(r";\s*filament used\s*\[g\]\s*=\s*([0-9.,\s]+)", re.IGNORECASE),
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Verify Prepare-ready Bambu Studio / OrcaSlicer .3mf project files "
            "via archive hygiene, preset/diff checks, material Aux-fan rules, "
            "and a zero-override round-trip CLI slice."
        )
    )
    parser.add_argument(
        "files",
        nargs="+",
        help="One or more Prepare-ready .3mf file paths or glob patterns.",
    )
    parser.add_argument(
        "--slicer",
        help=(
            "Path to Bambu Studio / OrcaSlicer CLI binary "
            "(auto-detects macOS app bundles or PATH if omitted)."
        ),
    )
    parser.add_argument(
        "--workspace-root",
        help="Optional project directory to check for stray result.json files.",
    )
    parser.add_argument(
        "--expect-material",
        help=(
            "Optional expected filament material family (e.g., PLA, PETG, TPU, "
            "or comma-separated per-slot expectations like PLA,PETG,TPU)."
        ),
    )
    parser.add_argument(
        "--expect-aux-max",
        type=int,
        help="Optional maximum allowed additional_cooling_fan_speed percentage.",
    )
    parser.add_argument(
        "--allow-aux",
        action="store_true",
        help="Allow non-zero additional_cooling_fan_speed on PETG/TPU.",
    )
    parser.add_argument(
        "--allow-custom-preset",
        action="store_true",
        help="Allow custom or unregistered print_settings_id values.",
    )
    parser.add_argument(
        "--allow-multiplate",
        action="store_true",
        help="Allow .3mf files with plate_count != 1.",
    )
    parser.add_argument(
        "--expect-plates",
        type=int,
        default=None,
        help="Assert an exact plate count across input, sliced_plates, round-trip model_settings, and plate G-codes.",
    )
    parser.add_argument(
        "--no-slice",
        action="store_true",
        help="Skip the slicer round-trip (run metadata/hygiene checks only).",
    )
    args = parser.parse_args(argv)
    if args.expect_plates is not None and args.expect_plates < 1:
        parser.error("--expect-plates must be >= 1")
    return args


def expand_input_files(patterns: list[str]) -> tuple[list[pathlib.Path], list[str]]:
    resolved: list[pathlib.Path] = []
    seen: set[str] = set()
    missing: list[str] = []
    for raw in patterns:
        has_glob = any(ch in raw for ch in ("*", "?", "["))
        if has_glob:
            matches = sorted(glob.glob(raw, recursive=True))
            if not matches:
                missing.append(raw)
                continue
            for m in matches:
                key = str(pathlib.Path(m).resolve())
                if key not in seen:
                    seen.add(key)
                    resolved.append(pathlib.Path(m))
        else:
            p = pathlib.Path(raw)
            if not p.exists():
                missing.append(raw)
                continue
            key = str(p.resolve())
            if key not in seen:
                seen.add(key)
                resolved.append(p)
    return resolved, missing


def detect_slicer(explicit: str | None) -> pathlib.Path | None:
    if explicit:
        p = pathlib.Path(explicit)
        if p.is_file():
            return p
        found = shutil.which(explicit)
        return pathlib.Path(found) if found else None
    for candidate in MACOS_SLICER_CANDIDATES:
        p = pathlib.Path(candidate)
        if p.is_file():
            return p
    for name in PATH_SLICER_CANDIDATES:
        found = shutil.which(name)
        if found:
            return pathlib.Path(found)
    return None


def as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def parse_number(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().rstrip("%").strip()
    if not text or text.lower() in ("nil", "none", "null", "n/a"):
        return None
    try:
        return float(text)
    except ValueError:
        return None


def normalize_material_family(raw: str | None) -> str:
    if not raw:
        return ""
    token = raw.strip().upper()
    if not token:
        return ""
    base = token.split("@", 1)[0].strip() or token
    for prefix in KNOWN_MATERIAL_FAMILIES:
        if base == prefix or re.match(rf"^{prefix}(?:[^A-Z]|$)", base):
            return prefix
    for family in KNOWN_MATERIAL_FAMILIES:
        if re.search(rf"(?<![A-Z]){family}(?![A-Z])", base):
            return family
    parts = re.split(r"[\s\-_/]+", base)
    return parts[0] if parts else base


def resolve_slot_materials(cfg: dict[str, Any]) -> list[tuple[str, str]]:
    fil_types_raw = as_list(cfg.get("filament_type"))
    fil_ids_raw = as_list(cfg.get("filament_settings_id"))
    count = max(len(fil_types_raw), len(fil_ids_raw))
    resolved: list[tuple[str, str]] = []
    for idx in range(count):
        ft = (
            str(fil_types_raw[idx]).strip()
            if idx < len(fil_types_raw) and fil_types_raw[idx] is not None
            else ""
        )
        fid = (
            str(fil_ids_raw[idx]).strip()
            if idx < len(fil_ids_raw) and fil_ids_raw[idx] is not None
            else ""
        )
        raw_label = ft if ft else fid
        fam = normalize_material_family(ft) if ft else ""
        if (not fam or fam not in KNOWN_MATERIAL_FAMILIES) and fid:
            fid_fam = normalize_material_family(fid)
            if fid_fam in KNOWN_MATERIAL_FAMILIES or not fam:
                fam = fid_fam
                if not ft:
                    raw_label = fid
        resolved.append((raw_label, fam))
    return resolved


def parse_positive_int(val: Any) -> int | None:
    if val is None:
        return None
    text = str(val).strip()
    if not text:
        return None
    try:
        parsed = int(text)
    except ValueError:
        return None
    return parsed if parsed >= 1 else None


def evaluate_plate_count(
    count: int,
    *,
    allow_multiplate: bool,
    expect_plates: int | None,
) -> tuple[bool, str]:
    if expect_plates is not None:
        ok = count == expect_plates
        return ok, ("" if ok else f" (expected {expect_plates})")
    if allow_multiplate:
        ok = count >= 1
        return ok, ("" if ok else " (expected >= 1)")
    ok = count == 1
    return ok, ("" if ok else " (expected 1)")


def extract_plate_id_from_gcode_path(path: str) -> int | None:
    m = PLATE_GCODE_ID_RE.match(path)
    return int(m.group(1)) if m else None


def format_plate_label(plate_id: int, plater_name: str) -> str:
    clean_name = plater_name.strip()
    if clean_name:
        if clean_name.lower().startswith(f"plate {plate_id}"):
            return clean_name
        return f"Plate {plate_id} - {clean_name}"
    return f"Plate {plate_id}"


def format_slot_aux(cfg: dict[str, Any], slot_indices: list[int]) -> str:
    aux_list = as_list(cfg.get("additional_cooling_fan_speed"))
    if not aux_list:
        return "missing"
    parts: list[str] = []
    for idx in slot_indices:
        if 0 <= idx < len(aux_list) and aux_list[idx] is not None:
            parts.append(f"{str(aux_list[idx]).strip().rstrip('%')}%")
        else:
            parts.append("missing")
    return "/".join(parts) if parts else "missing"


def parse_duration_seconds(text: str | None) -> int | None:
    if not text:
        return None
    s = text.strip().lower()
    if not s or s == "n/a":
        return None
    colon_m = re.fullmatch(r"(\d+):(\d{1,2})(?::(\d{1,2}))?", s)
    if colon_m:
        if colon_m.group(3) is not None:
            return (
                int(colon_m.group(1)) * 3600
                + int(colon_m.group(2)) * 60
                + int(colon_m.group(3))
            )
        return int(colon_m.group(1)) * 60 + int(colon_m.group(2))
    total = 0
    matched = False
    for num_str, unit in re.findall(r"(\d+(?:\.\d+)?)\s*([dhms])", s):
        matched = True
        val = float(num_str)
        if unit == "d":
            total += int(round(val * 86400))
        elif unit == "h":
            total += int(round(val * 3600))
        elif unit == "m":
            total += int(round(val * 60))
        elif unit == "s":
            total += int(round(val))
    return total if matched else None


def format_duration_seconds(total: int) -> str:
    hrs, rem = divmod(max(0, int(round(total))), 3600)
    mins, secs = divmod(rem, 60)
    if hrs:
        return f"{hrs}h {mins}m {secs}s"
    if mins:
        return f"{mins}m {secs}s"
    return f"{secs}s"


def parse_grams_value(text: str | None) -> float | None:
    if not text:
        return None
    cleaned = text.strip()
    if cleaned.lower().endswith("g"):
        cleaned = cleaned[:-1].strip()
    return parse_number(cleaned)


def material_matches(actual_raw: str | None, expected_family: str) -> bool:
    exp = normalize_material_family(expected_family)
    if not exp or not actual_raw:
        return False
    actual_up = actual_raw.strip().upper()
    if actual_up == exp:
        return True
    if re.match(rf"^{re.escape(exp)}(?:[\s\-_+]|$)", actual_up):
        return True
    return normalize_material_family(actual_up) == exp


def is_system_preset_name(preset: Any) -> tuple[bool, str]:
    if not isinstance(preset, str) or not preset.strip():
        return False, "print_settings_id is missing or empty"
    name = preset.strip()
    if "/" in name or "\\" in name:
        return False, f"contains path separator: {name!r}"
    if name.lower().endswith(".json"):
        return False, f"looks like a JSON filename: {name!r}"
    if "@" not in name:
        return False, f"missing '@' system preset qualifier: {name!r}"
    left, right = name.split("@", 1)
    if not left.strip() or not right.strip():
        return False, f"incomplete '@' preset identifier: {name!r}"
    if CUSTOM_PRESET_MARKERS_RE.search(name):
        return False, f"contains custom/temporary preset marker: {name!r}"
    return True, name


def parse_diff_slot_keys(slot: str) -> set[str]:
    return {item.strip() for item in slot.split(";") if item.strip()}


def format_diff_summary(diffs: Any) -> str:
    if not isinstance(diffs, list):
        return "invalid"
    counts = [str(len(parse_diff_slot_keys(str(item)))) for item in diffs]
    return "[" + ",".join(counts) + "]"


def strip_tag_ns(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def direct_metadata_map(elem: ET.Element) -> dict[str, str]:
    meta: dict[str, str] = {}
    for child in elem:
        if strip_tag_ns(child.tag) == "metadata":
            key = child.attrib.get("key")
            if key is not None:
                meta[key] = child.attrib.get("value", "")
    return meta


def parse_model_settings(root: ET.Element) -> dict[str, Any]:
    objects: dict[str, dict[str, Any]] = {}
    for elem in root.iter():
        if strip_tag_ns(elem.tag) != "object":
            continue
        obj_id = elem.attrib.get("id", "").strip()
        if not obj_id:
            continue
        obj_meta = direct_metadata_map(elem)
        obj_extruder = parse_positive_int(obj_meta.get("extruder"))
        obj_slot = (obj_extruder - 1) if obj_extruder is not None else 0
        obj_brim = obj_meta.get("brim_type", "").strip().lower() or None
        obj_name = obj_meta.get("name", "").strip()

        part_slots: list[int] = []
        has_printable_part = False
        for child in elem:
            if strip_tag_ns(child.tag) != "part":
                continue
            subtype = child.attrib.get("subtype", "normal_part").strip().lower()
            if subtype in NON_PRINTING_PART_SUBTYPES:
                continue
            has_printable_part = True
            part_meta = direct_metadata_map(child)
            part_ext = parse_positive_int(part_meta.get("extruder"))
            slot = (part_ext - 1) if part_ext is not None else obj_slot
            if slot not in part_slots:
                part_slots.append(slot)

        obj_slots = part_slots if has_printable_part else [obj_slot]
        objects[obj_id] = {
            "id": obj_id,
            "name": obj_name,
            "extruder_slot": obj_slot,
            "slots": obj_slots,
            "brim_type": obj_brim,
        }

    plates: list[dict[str, Any]] = []
    plates_by_id: dict[int, dict[str, Any]] = {}
    seq_idx = 0
    for elem in root.iter():
        if strip_tag_ns(elem.tag) != "plate":
            continue
        seq_idx += 1
        plate_meta = direct_metadata_map(elem)
        plate_id = parse_positive_int(plate_meta.get("plater_id")) or seq_idx
        plater_name = plate_meta.get("plater_name", "").strip()

        object_ids: list[str] = []
        for child in elem:
            if strip_tag_ns(child.tag) != "model_instance":
                continue
            mi_meta = direct_metadata_map(child)
            oid = mi_meta.get("object_id", "").strip() or child.attrib.get("object_id", "").strip()
            if oid and oid not in object_ids:
                object_ids.append(oid)

        plate_slots: list[int] = []
        plate_brim_overrides: list[str | None] = []
        for oid in object_ids:
            obj_info = objects.get(oid)
            if obj_info is None:
                continue
            for slot in obj_info["slots"]:
                if slot not in plate_slots:
                    plate_slots.append(slot)
            plate_brim_overrides.append(obj_info["brim_type"])

        if not plate_slots:
            plate_slots = [0]

        plate_info = {
            "plate_id": plate_id,
            "plater_name": plater_name,
            "object_ids": object_ids,
            "slots": plate_slots,
            "brim_overrides": plate_brim_overrides,
        }
        plates.append(plate_info)
        plates_by_id[plate_id] = plate_info

    return {"objects": objects, "plates": plates, "plates_by_id": plates_by_id}


def check_model_settings_xml(
    xml_text: str,
    *,
    forbid_gcode_file: bool,
    allow_multiplate: bool,
    expect_plates: int | None = None,
    label: str,
    add_check,
) -> dict[str, Any] | None:
    if forbid_gcode_file and GCODE_FILE_METADATA_RE.search(xml_text):
        add_check(f"{label}:gcode_file_metadata", False, "found forbidden <metadata key=\"gcode_file\" .../>")
    elif forbid_gcode_file:
        add_check(f"{label}:gcode_file_metadata", True, "no gcode_file metadata entries")

    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        add_check(f"{label}:xml_parse", False, f"invalid XML: {exc}")
        return None

    if forbid_gcode_file:
        bad_meta = [
            elem
            for elem in root.iter()
            if strip_tag_ns(elem.tag) == "metadata" and elem.attrib.get("key") == "gcode_file"
        ]
        if bad_meta:
            add_check(f"{label}:gcode_file_xml", False, f"found {len(bad_meta)} gcode_file metadata element(s)")

    model_info = parse_model_settings(root)
    plates = model_info["plates"]
    if plates or expect_plates is not None:
        ok, suffix = evaluate_plate_count(
            len(plates),
            allow_multiplate=allow_multiplate,
            expect_plates=expect_plates,
        )
        add_check(
            f"{label}:plate_count",
            ok,
            f"found {len(plates)} plate(s){suffix}",
        )

    mesh_stats = [elem for elem in root.iter() if strip_tag_ns(elem.tag) == "mesh_stat"]
    bad_stats: list[str] = []
    for idx, stat in enumerate(mesh_stats):
        deg = parse_number(stat.attrib.get("degenerate_facets", "0"))
        bwd = parse_number(stat.attrib.get("backwards_edges", "0"))
        if deg is None or bwd is None:
            bad_stats.append(
                f"mesh_stat[{idx}] non-numeric degenerate_facets={stat.attrib.get('degenerate_facets')!r} "
                f"backwards_edges={stat.attrib.get('backwards_edges')!r}"
            )
        elif deg != 0 or bwd != 0:
            bad_stats.append(
                f"mesh_stat[{idx}] degenerate_facets={int(deg)} backwards_edges={int(bwd)}"
            )
    if bad_stats:
        add_check(f"{label}:mesh_stat", False, "; ".join(bad_stats))
    else:
        add_check(
            f"{label}:mesh_stat",
            True,
            f"{len(mesh_stats)} mesh_stat entries clean (degenerate_facets=0, backwards_edges=0)",
        )
    return model_info


def check_material_and_aux(
    cfg: dict[str, Any],
    *,
    expect_material: str | None,
    expect_aux_max: int | None,
    allow_aux: bool,
    label: str,
    add_check,
) -> tuple[str, str, dict[int, bool]]:
    slot_materials = resolve_slot_materials(cfg)
    primary_raw, primary_family = slot_materials[0] if slot_materials else ("", "")

    if expect_material:
        if "," in expect_material:
            expected_slots = [p.strip() for p in expect_material.split(",") if p.strip()]
            if len(slot_materials) != len(expected_slots):
                add_check(
                    f"{label}:expected_material",
                    False,
                    f"got {len(slot_materials)} slot(s) {[r for r, _ in slot_materials]} "
                    f"vs expected {len(expected_slots)} {expected_slots}",
                )
            else:
                mismatches = [
                    f"slot {i}={slot_materials[i][0]!r} vs {expected_slots[i]!r}"
                    for i in range(len(expected_slots))
                    if not material_matches(slot_materials[i][0], expected_slots[i])
                ]
                add_check(
                    f"{label}:expected_material",
                    not mismatches,
                    f"slots={[r for r, _ in slot_materials]} match {expected_slots}"
                    if not mismatches
                    else "; ".join(mismatches),
                )
        elif len(slot_materials) <= 1:
            mat_ok = material_matches(primary_raw, expect_material)
            add_check(
                f"{label}:expected_material",
                mat_ok,
                f"filament_type[0]={primary_raw!r} vs expected {expect_material!r}",
            )
        else:
            matched_slots = [
                f"slot {i} ({raw})"
                for i, (raw, _) in enumerate(slot_materials)
                if material_matches(raw, expect_material)
            ]
            add_check(
                f"{label}:expected_material",
                bool(matched_slots),
                f"matched {matched_slots} for {expect_material!r}"
                if matched_slots
                else f"no slot in {[r for r, _ in slot_materials]} matches {expect_material!r}",
            )

    aux_raw = cfg.get("additional_cooling_fan_speed")
    aux_list = as_list(aux_raw)
    if not aux_list:
        add_check(f"{label}:aux_fan", False, "additional_cooling_fan_speed is missing or empty")
        return primary_family, "missing", {i: False for i in range(len(slot_materials))}

    if len(aux_list) == 1:
        aux_display = f"{str(aux_list[0]).strip().rstrip('%')}%"
    else:
        aux_display = "/".join(f"{str(v).strip().rstrip('%')}%" for v in aux_list)

    aux_failures: list[str] = []
    slot_aux_passed: dict[int, bool] = {}
    slot_summaries: list[str] = []
    total_slots = max(len(slot_materials), len(aux_list))
    for idx in range(total_slots):
        slot_raw, slot_family = slot_materials[idx] if idx < len(slot_materials) else ("", "")
        slot_ok = True
        if idx >= len(aux_list):
            slot_ok = False
            aux_failures.append(
                f"slot {idx} ({slot_raw or 'unknown'}) missing additional_cooling_fan_speed entry"
            )
            slot_summaries.append(f"slot {idx} ({slot_family or 'unknown'})=missing")
        else:
            val = aux_list[idx]
            num = parse_number(val)
            if num is None:
                slot_ok = False
                aux_failures.append(f"slot {idx} non-numeric value {val!r}")
                slot_summaries.append(f"slot {idx} ({slot_family or 'unknown'})={val!r}")
            else:
                if expect_aux_max is not None and num > expect_aux_max:
                    slot_ok = False
                    aux_failures.append(
                        f"slot {idx} ({slot_raw or 'unknown'}) aux={val}% > max {expect_aux_max}%"
                    )
                if slot_family in ZERO_AUX_MATERIALS and not allow_aux and num != 0:
                    slot_ok = False
                    aux_failures.append(
                        f"slot {idx} ({slot_raw}) aux={val}% (must be 0% unless --allow-aux)"
                    )
                slot_summaries.append(
                    f"slot {idx} ({slot_family or slot_raw or 'unknown'})={str(val).strip().rstrip('%')}%"
                )
        slot_aux_passed[idx] = slot_ok

    if aux_failures:
        add_check(f"{label}:aux_fan", False, "; ".join(aux_failures))
    else:
        rule = f"<= {expect_aux_max}% & material rules ok" if expect_aux_max is not None else "material rule ok"
        detail = (
            f"aux={aux_list} ({rule})"
            if total_slots <= 1
            else f"aux=[{', '.join(slot_summaries)}] ({rule})"
        )
        add_check(f"{label}:aux_fan", True, detail)
    return primary_family, aux_display, slot_aux_passed


def extract_expected_bed_temps(
    cfg: dict[str, Any],
    slot_indices: list[int] | None = None,
) -> tuple[list[float], str]:
    indices = slot_indices if slot_indices is not None else [0]
    bed_type_raw = str(cfg.get("curr_bed_type", "")).strip()
    bed_key = bed_type_raw.lower()
    keys = BED_TYPE_TO_KEYS.get(bed_key)
    if not keys:
        if "textured" in bed_key and "cool" in bed_key:
            keys = ("textured_cool_plate_temp_initial_layer", "textured_cool_plate_temp")
        elif "textured" in bed_key:
            keys = ("textured_plate_temp_initial_layer", "textured_plate_temp")
        elif "supertack" in bed_key:
            keys = ("supertack_plate_temp_initial_layer", "supertack_plate_temp")
        elif "cool" in bed_key:
            keys = ("cool_plate_temp_initial_layer", "cool_plate_temp")
        elif "eng" in bed_key:
            keys = ("eng_plate_temp_initial_layer", "eng_plate_temp")
        elif "hot" in bed_key or "smooth" in bed_key or "high temp" in bed_key:
            keys = ("hot_plate_temp_initial_layer", "hot_plate_temp")
        else:
            keys = (
                "textured_plate_temp_initial_layer",
                "textured_plate_temp",
                "hot_plate_temp_initial_layer",
                "hot_plate_temp",
            )
    temps: list[float] = []
    for k in keys:
        vals = as_list(cfg.get(k))
        for idx in indices:
            if 0 <= idx < len(vals):
                num = parse_number(vals[idx])
                if num is not None and num not in temps:
                    temps.append(num)
    return temps, bed_type_raw


def extract_expected_nozzle_temps(
    cfg: dict[str, Any],
    slot_indices: list[int] | None = None,
) -> list[float]:
    indices = slot_indices if slot_indices is not None else [0]
    temps: list[float] = []
    for k in ("nozzle_temperature_initial_layer", "nozzle_temperature"):
        vals = as_list(cfg.get(k))
        for idx in indices:
            if 0 <= idx < len(vals):
                num = parse_number(vals[idx])
                if num is not None and num not in temps:
                    temps.append(num)
    return temps


def extract_expected_nozzle_range_high(
    cfg: dict[str, Any],
    slot_indices: list[int] | None = None,
) -> float | None:
    indices = slot_indices if slot_indices is not None else [0]
    vals = as_list(cfg.get("nozzle_temperature_range_high"))
    found: list[float] = []
    for idx in indices:
        if 0 <= idx < len(vals):
            num = parse_number(vals[idx])
            if num is not None:
                found.append(num)
    return max(found) if found else None


def extract_time_and_grams_from_gcode(gcode_text: str) -> tuple[str | None, str | None]:
    found_time: str | None = None
    found_grams: str | None = None
    for line in gcode_text.splitlines():
        s = line.strip()
        if not s.startswith(";"):
            continue
        if found_time is None:
            for pat in TIME_COMMENT_PATTERNS:
                m = pat.search(s)
                if m:
                    found_time = m.group(1).strip()
                    break
        if found_grams is None:
            for pat in GRAMS_COMMENT_PATTERNS:
                m = pat.search(s)
                if m:
                    raw = m.group(1).strip()
                    nums = [parse_number(part) for part in raw.split(",")]
                    valid = [n for n in nums if n is not None]
                    if valid:
                        found_grams = f"{sum(valid):.2f}g" if len(valid) > 1 else f"{valid[0]:.2f}g"
                    else:
                        found_grams = raw
                    break
        if found_time is not None and found_grams is not None:
            break
    return found_time, found_grams


def extract_time_and_grams_from_slice_info(zf: zipfile.ZipFile) -> tuple[str | None, str | None]:
    if "Metadata/slice_info.config" not in zf.namelist():
        return None, None
    try:
        xml_text = zf.read("Metadata/slice_info.config").decode("utf-8", errors="replace")
        root = ET.fromstring(xml_text)
    except (KeyError, ET.ParseError):
        return None, None

    pred_sec: float | None = None
    weight_g: float | None = None
    for elem in root.iter():
        tag = strip_tag_ns(elem.tag)
        if tag == "metadata":
            key = elem.attrib.get("key")
            val = elem.attrib.get("value")
            if key == "prediction" and pred_sec is None:
                pred_sec = parse_number(val)
            elif key == "weight" and weight_g is None:
                weight_g = parse_number(val)
        elif tag == "filament" and weight_g is None:
            weight_g = parse_number(elem.attrib.get("used_g"))

    time_str: str | None = None
    if pred_sec is not None:
        time_str = format_duration_seconds(int(round(pred_sec)))
    grams_str = f"{weight_g:.2f}g" if weight_g is not None else None
    return time_str, grams_str


def extract_per_plate_time_and_grams_from_slice_info(
    zf: zipfile.ZipFile,
) -> dict[int, tuple[str | None, str | None]]:
    if "Metadata/slice_info.config" not in zf.namelist():
        return {}
    try:
        xml_text = zf.read("Metadata/slice_info.config").decode("utf-8", errors="replace")
        root = ET.fromstring(xml_text)
    except (KeyError, ET.ParseError):
        return {}

    per_plate: dict[int, tuple[str | None, str | None]] = {}
    seq_idx = 0
    for elem in root.iter():
        if strip_tag_ns(elem.tag) != "plate":
            continue
        seq_idx += 1
        meta = direct_metadata_map(elem)
        plate_id = parse_positive_int(meta.get("index")) or seq_idx
        pred_sec = parse_number(meta.get("prediction"))
        weight_g = parse_number(meta.get("weight"))
        if weight_g is None:
            fil_weights: list[float] = []
            for child in elem.iter():
                if strip_tag_ns(child.tag) == "filament":
                    w = parse_number(child.attrib.get("used_g"))
                    if w is not None:
                        fil_weights.append(w)
            if fil_weights:
                weight_g = sum(fil_weights)
        time_str = format_duration_seconds(int(round(pred_sec))) if pred_sec is not None else None
        grams_str = f"{weight_g:.2f}g" if weight_g is not None else None
        per_plate[plate_id] = (time_str, grams_str)
    return per_plate


def audit_gcode(
    plate_name: str,
    gcode_text: str,
    rt_cfg: dict[str, Any],
    material_family: str,
    add_check,
    *,
    slot_indices: list[int] | None = None,
    plate_brim_overrides: list[str | None] | None = None,
    plate_id: int | None = None,
    plate_label: str = "",
) -> dict[str, Any]:
    prefix = f"gcode[{plate_name}]"
    slot_materials = resolve_slot_materials(rt_cfg)
    num_slots = len(slot_materials)
    requested_slots = list(slot_indices) if slot_indices is not None else [0]
    if num_slots > 0:
        bad_slots = [s for s in requested_slots if s < 0 or s >= num_slots]
        if bad_slots:
            add_check(
                f"{prefix}:extruder_slot_range",
                False,
                f"plate references out-of-range extruder slot(s) {bad_slots} (available 0..{num_slots - 1})",
            )
        valid_slots = [s for s in requested_slots if 0 <= s < num_slots] or [0]
    else:
        valid_slots = requested_slots or [0]

    expected_families: list[str] = []
    for s in valid_slots:
        if s < num_slots:
            fam = slot_materials[s][1]
            if fam and fam not in expected_families:
                expected_families.append(fam)
    if not expected_families and material_family:
        expected_families = [material_family]

    global_brim = str(rt_cfg.get("brim_type", "")).strip().lower()
    effective_brims: list[str] = []
    if plate_brim_overrides:
        effective_brims = [(b if b else global_brim) for b in plate_brim_overrides]
        require_no_brim = all(b == "no_brim" for b in effective_brims)
        override_allows_brim = (global_brim == "no_brim") and not require_no_brim
    else:
        require_no_brim = global_brim == "no_brim"
        override_allows_brim = False

    exp_nozzle_temps = extract_expected_nozzle_temps(rt_cfg, valid_slots)
    nozzle_range_high = extract_expected_nozzle_range_high(rt_cfg, valid_slots)
    exp_bed_temps, bed_type = extract_expected_bed_temps(rt_cfg, valid_slots)
    exp_pos_bed = [t for t in exp_bed_temps if t > 0]

    has_brim_feature = False
    in_start_gcode = True
    current_feature = "Unknown"
    relative_e = True
    last_e = 0.0
    modal_f: float | None = None

    start_m109_205 = False
    nozzle_temps: list[float] = []
    bed_temps: list[float] = []
    filament_types_seen: list[str] = []
    feature_speeds: dict[str, list[float]] = {}

    for raw_line in gcode_text.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            continue
        if stripped.startswith(";"):
            fm = FEATURE_RE.match(stripped)
            if fm:
                current_feature = fm.group(1).strip()
                in_start_gcode = False
                if current_feature.lower() == "brim":
                    has_brim_feature = True
            elif START_END_COMMENT_RE.match(stripped):
                in_start_gcode = False
            continue

        code = stripped.split(";", 1)[0].strip()
        if not code:
            continue

        # Check M1002 set_filament_type:<TYPE>
        m_ft = SET_FILAMENT_TYPE_RE.search(code)
        if m_ft:
            filament_types_seen.append(m_ft.group(1).strip())

        parts = code.split()
        cmd = parts[0].upper()

        if cmd == "M82":
            relative_e = False
            continue
        if cmd == "M83":
            relative_e = True
            continue

        tokens: dict[str, float] = {}
        for m in TOKEN_RE.finditer(" ".join(parts[1:])):
            tokens[m.group(1).upper()] = float(m.group(2))

        if cmd == "G92":
            if "E" in tokens:
                last_e = tokens["E"]
            continue

        if cmd in ("M104", "M109"):
            temp = tokens.get("S")
            if temp is None:
                temp = tokens.get("R")
            if temp is not None:
                nozzle_temps.append(temp)
                if cmd == "M109" and in_start_gcode and "S" in tokens and abs(tokens["S"] - 205.0) < 0.01:
                    start_m109_205 = True
            continue

        if cmd in ("M140", "M190"):
            temp = tokens.get("S")
            if temp is None:
                temp = tokens.get("R")
            if temp is not None:
                bed_temps.append(temp)
            continue

        if cmd in ("G0", "G1"):
            if "F" in tokens:
                modal_f = tokens["F"]

            is_extruding = False
            if "E" in tokens:
                e_val = tokens["E"]
                if relative_e:
                    is_extruding = e_val > 0
                else:
                    is_extruding = e_val > last_e
                    last_e = e_val

            has_xy = ("X" in tokens) or ("Y" in tokens)
            if is_extruding and has_xy:
                in_start_gcode = False
                if modal_f is not None and modal_f > 0:
                    feature_speeds.setdefault(current_feature, []).append(modal_f / 60.0)

    # Brim check (respecting object-level brim_type overrides when present)
    if require_no_brim:
        brim_reason = (
            "brim_type='no_brim'"
            if global_brim == "no_brim"
            else f"object brim_type override(s) {effective_brims}"
        )
        add_check(
            f"{prefix}:no_brim",
            not has_brim_feature,
            "absent" if not has_brim_feature else f"found '; FEATURE: Brim' with {brim_reason}",
        )
    elif override_allows_brim:
        add_check(
            f"{prefix}:no_brim",
            True,
            f"object-level brim_type override(s) {effective_brims} permit '; FEATURE: Brim'",
        )

    # M1002 set_filament_type check (ignore intermediate UNKNOWN emitted by P2S start G-code)
    active_filament_types = [
        ft for ft in filament_types_seen if ft.strip().upper() != "UNKNOWN"
    ]
    if not active_filament_types:
        add_check(
            f"{prefix}:m1002_filament_type",
            False,
            f"missing non-UNKNOWN executable M1002 set_filament_type:<TYPE> (seen={filament_types_seen})",
        )
    else:
        matched = [
            ft
            for ft in active_filament_types
            if not expected_families
            or any(material_matches(ft, fam) for fam in expected_families)
        ]
        ok = len(matched) == len(active_filament_types)
        filtered_note = (
            f" (filtered UNKNOWN from seen={filament_types_seen})"
            if len(active_filament_types) != len(filament_types_seen)
            else ""
        )
        expected_desc = (
            expected_families[0]
            if len(expected_families) == 1
            else (str(expected_families) if expected_families else "any")
        )
        add_check(
            f"{prefix}:m1002_filament_type",
            ok,
            f"active={active_filament_types}, expected family={expected_desc}{filtered_note}",
        )

    # Generic un-templated M109 S205 check
    if start_m109_205:
        close_to_cfg = any(abs(t - 205.0) <= 5.0 for t in exp_nozzle_temps)
        missing_ft = len(active_filament_types) == 0
        missing_bed = bool(exp_pos_bed) and not any(t > 0 for t in bed_temps)
        if missing_ft or missing_bed or not close_to_cfg:
            reasons = []
            if missing_ft:
                reasons.append("missing non-UNKNOWN M1002 set_filament_type")
            if missing_bed:
                reasons.append("missing positive M140/M190 bed heating")
            if not close_to_cfg:
                reasons.append(f"205C not within +/-5C of configured nozzle {exp_nozzle_temps}")
            add_check(
                f"{prefix}:no_generic_m109_s205",
                False,
                "generic un-templated M109 S205 in start G-code (" + ", ".join(reasons) + ")",
            )
        else:
            add_check(
                f"{prefix}:no_generic_m109_s205",
                True,
                "M109 S205 matches configured nozzle temp and template markers are present",
            )
    else:
        add_check(f"{prefix}:no_generic_m109_s205", True, "no generic start M109 S205")

    # Executable nozzle temp check
    pos_nozzle = [t for t in nozzle_temps if t > 0]
    if not pos_nozzle:
        add_check(f"{prefix}:nozzle_temp", False, "no positive executable M104/M109 temperature commands")
    else:
        max_nz = max(pos_nozzle)
        per_slot_temps = [extract_expected_nozzle_temps(rt_cfg, [s]) for s in valid_slots]
        hit_print_temp = all(
            any(abs(actual - exp) <= 5.0 for actual in pos_nozzle for exp in s_temps)
            for s_temps in per_slot_temps
            if s_temps
        )
        within_ceiling = True
        ceiling_temps = list(exp_nozzle_temps)
        if nozzle_range_high is not None:
            ceiling_temps.append(nozzle_range_high)
        max_allowed = (max(ceiling_temps) + 5.0) if ceiling_temps else None
        cfg_note = f"configured={exp_nozzle_temps}" if exp_nozzle_temps else "no configured nozzle temp"
        if max_allowed is not None:
            within_ceiling = max_nz <= max_allowed
            range_label = (
                f"{nozzle_range_high:.0f}" if nozzle_range_high is not None else "n/a"
            )
            cfg_note += f", range_high={range_label}, max_allowed={max_allowed:.0f}C"
        ok_bounds = True
        bounds_note = ""
        bounded_families = [f for f in expected_families if f in MATERIAL_NOZZLE_BOUNDS]
        if bounded_families:
            lo = min(MATERIAL_NOZZLE_BOUNDS[f][0] for f in bounded_families)
            hi = max(MATERIAL_NOZZLE_BOUNDS[f][1] for f in bounded_families)
            ok_bounds = lo <= max_nz <= hi
            bounds_label = "/".join(bounded_families)
            bounds_note = f", {bounds_label} bounds=[{lo:.0f},{hi:.0f}]"
        add_check(
            f"{prefix}:nozzle_temp",
            hit_print_temp and within_ceiling and ok_bounds,
            f"max={max_nz:.0f}C, all_pos={sorted({int(round(x)) for x in pos_nozzle})}, "
            f"hit_print_temp={hit_print_temp}, within_ceiling={within_ceiling}, "
            f"{cfg_note}{bounds_note}",
        )

    # Executable bed temp check
    pos_bed = [t for t in bed_temps if t > 0]
    if exp_pos_bed:
        if not pos_bed:
            add_check(
                f"{prefix}:bed_temp",
                False,
                f"no positive executable M140/M190 commands (expected {exp_pos_bed} for {bed_type!r})",
            )
        else:
            hit_bed = any(abs(actual - exp) <= 5.0 for actual in pos_bed for exp in exp_pos_bed)
            within_bed_max = max(pos_bed) <= max(exp_pos_bed) + 5.0
            ok_bed = hit_bed and within_bed_max
            add_check(
                f"{prefix}:bed_temp",
                ok_bed,
                f"seen_pos={sorted({int(round(x)) for x in pos_bed})}, expected={exp_pos_bed} ({bed_type!r})",
            )
    else:
        add_check(
            f"{prefix}:bed_temp",
            True,
            f"no positive bed temp required ({bed_type!r}), seen={sorted({int(round(x)) for x in bed_temps})}",
        )

    feedrate_summary: dict[str, dict[str, Any]] = {}
    for feat, speeds in sorted(feature_speeds.items()):
        feedrate_summary[feat] = {
            "count": len(speeds),
            "min_mm_s": round(min(speeds), 1),
            "median_mm_s": round(statistics.median(speeds), 1),
            "max_mm_s": round(max(speeds), 1),
        }

    time_str, grams_str = extract_time_and_grams_from_gcode(gcode_text)
    temps_summary = (
        f"N:{int(round(max(pos_nozzle)))}C/B:{int(round(max(pos_bed)))}C"
        if pos_nozzle and pos_bed
        else (f"N:{int(round(max(pos_nozzle)))}C/B:none" if pos_nozzle else "N:none/B:none")
    )

    return {
        "plate": plate_name,
        "plate_id": plate_id,
        "plate_label": plate_label,
        "slots": valid_slots,
        "expected_families": expected_families,
        "time": time_str,
        "grams": grams_str,
        "temps": temps_summary,
        "nozzle_temps_c": sorted({int(round(x)) for x in pos_nozzle}),
        "bed_temps_c": sorted({int(round(x)) for x in pos_bed}),
        "filament_types": active_filament_types,
        "feature_feedrates_mm_s": feedrate_summary,
    }


def check_workspace_result_json(workspace_root: pathlib.Path | None, phase: str) -> dict[str, Any] | None:
    if workspace_root is None:
        return None
    stray = workspace_root / "result.json"
    exists = stray.exists()
    return {
        "check": f"workspace_root:no_stray_result_json:{phase}",
        "passed": not exists,
        "detail": f"found stray {stray}" if exists else f"clean ({stray} absent)",
    }


def verify_single_file(
    file_path: pathlib.Path,
    *,
    args: argparse.Namespace,
    slicer_bin: pathlib.Path | None,
) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []

    def add_check(name: str, passed: bool, detail: str) -> None:
        checks.append({"check": name, "passed": bool(passed), "detail": detail})

    result: dict[str, Any] = {
        "file": str(file_path),
        "status": "FAIL",
        "time": "n/a",
        "grams": "n/a",
        "temps": "n/a",
        "aux_fan": "n/a",
        "diffs": "n/a",
        "feature_feedrates_mm_s": {},
        "checks": checks,
    }

    if not file_path.is_file():
        add_check("input:exists", False, f"file does not exist: {file_path}")
        return result

    # 1. Archive hygiene (Prepare-ready project .3mf)
    try:
        zf_ctx = zipfile.ZipFile(file_path, "r")
    except (zipfile.BadZipFile, OSError) as exc:
        add_check("archive:valid_zip", False, f"cannot open as zip archive: {exc}")
        return result

    with zf_ctx as zf:
        names = zf.namelist()
        name_set = set(names)
        add_check("archive:valid_zip", True, f"{len(names)} archive entries")

        for required in ("Metadata/project_settings.config", "Metadata/model_settings.config"):
            ok = required in name_set
            add_check(f"archive:required:{required}", ok, "present" if ok else "missing")

        forbidden_hits: list[str] = []
        for entry in names:
            for reason, pat in FORBIDDEN_ARCHIVE_PATTERNS:
                if pat.match(entry):
                    forbidden_hits.append(f"{entry} ({reason})")
        add_check(
            "archive:no_embedded_sliced_artifacts",
            not forbidden_hits,
            "clean" if not forbidden_hits else "forbidden entries: " + ", ".join(forbidden_hits),
        )

        in_model_info: dict[str, Any] | None = None
        if "Metadata/model_settings.config" in name_set:
            model_xml = zf.read("Metadata/model_settings.config").decode("utf-8", errors="replace")
            in_model_info = check_model_settings_xml(
                model_xml,
                forbid_gcode_file=True,
                allow_multiplate=args.allow_multiplate,
                expect_plates=args.expect_plates,
                label="input_model_settings",
                add_check=add_check,
            )

        if "Metadata/project_settings.config" not in name_set:
            return result

        try:
            in_cfg = json.loads(zf.read("Metadata/project_settings.config").decode("utf-8"))
            if not isinstance(in_cfg, dict):
                raise ValueError("top-level JSON is not an object")
        except (json.JSONDecodeError, ValueError, UnicodeDecodeError) as exc:
            add_check("project_settings:json_parse", False, f"invalid JSON: {exc}")
            return result

    # 2. Preset & diff manifest
    preset_id = in_cfg.get("print_settings_id")
    if args.allow_custom_preset:
        ok = isinstance(preset_id, str) and bool(preset_id.strip())
        add_check(
            "project_settings:print_settings_id",
            ok,
            f"{preset_id!r} (--allow-custom-preset)" if ok else "missing or empty",
        )
    else:
        ok, detail = is_system_preset_name(preset_id)
        add_check("project_settings:print_settings_id", ok, detail)

    fil_ids = in_cfg.get("filament_settings_id")
    fil_ids_ok = (
        isinstance(fil_ids, list)
        and len(fil_ids) >= 1
        and all(isinstance(item, str) for item in fil_ids)
    )
    add_check(
        "project_settings:filament_settings_id",
        fil_ids_ok,
        f"len={len(fil_ids)}" if fil_ids_ok else f"invalid filament_settings_id: {fil_ids!r}",
    )

    in_diffs = in_cfg.get("different_settings_to_system")
    expected_diff_len = (1 + len(fil_ids) + 1) if fil_ids_ok else None
    diffs_ok = (
        isinstance(in_diffs, list)
        and expected_diff_len is not None
        and len(in_diffs) == expected_diff_len
        and all(isinstance(item, str) for item in in_diffs)
    )
    result["diffs"] = format_diff_summary(in_diffs)
    if diffs_ok:
        add_check(
            "project_settings:different_settings_to_system",
            True,
            f"len={len(in_diffs)} (expected {expected_diff_len}), counts={result['diffs']}",
        )
    else:
        add_check(
            "project_settings:different_settings_to_system",
            False,
            f"got {in_diffs!r}, expected list of strings with length {expected_diff_len}",
        )

    material_family, aux_display, in_slot_aux_ok = check_material_and_aux(
        in_cfg,
        expect_material=args.expect_material,
        expect_aux_max=args.expect_aux_max,
        allow_aux=args.allow_aux,
        label="input",
        add_check=add_check,
    )
    result["aux_fan"] = aux_display

    exp_nz = extract_expected_nozzle_temps(in_cfg)
    exp_bd, _ = extract_expected_bed_temps(in_cfg)
    if exp_nz or exp_bd:
        nz_s = f"{int(round(exp_nz[0]))}C" if exp_nz else "n/a"
        bd_s = f"{int(round(exp_bd[0]))}C" if exp_bd else "n/a"
        result["temps"] = f"cfg N:{nz_s}/B:{bd_s}"

    if args.no_slice:
        if in_model_info and len(in_model_info["plates"]) > 1:
            in_slot_materials = resolve_slot_materials(in_cfg)
            noslice_plates: list[dict[str, Any]] = []
            for pinfo in in_model_info["plates"]:
                p_slots = pinfo["slots"]
                p_valid_slots = [s for s in p_slots if 0 <= s < len(in_slot_materials)]
                p_mats: list[str] = []
                for s in p_slots:
                    if 0 <= s < len(in_slot_materials):
                        mat_label = in_slot_materials[s][1] or in_slot_materials[s][0] or f"slot{s}"
                    else:
                        mat_label = f"slot{s}?"
                    if mat_label not in p_mats:
                        p_mats.append(mat_label)
                p_nz = extract_expected_nozzle_temps(in_cfg, p_valid_slots) if p_valid_slots else []
                p_bd, _ = extract_expected_bed_temps(in_cfg, p_valid_slots) if p_valid_slots else ([], "")
                if p_nz or p_bd:
                    p_nz_s = f"{int(round(p_nz[0]))}C" if p_nz else "n/a"
                    p_bd_s = f"{int(round(p_bd[0]))}C" if p_bd else "n/a"
                    p_temps = f"cfg N:{p_nz_s}/B:{p_bd_s}"
                else:
                    p_temps = "n/a"
                p_all_valid = len(p_valid_slots) == len(p_slots)
                p_aux_ok = all(in_slot_aux_ok.get(s, False) for s in p_slots)
                noslice_plates.append(
                    {
                        "plate_id": pinfo["plate_id"],
                        "name": format_plate_label(pinfo["plate_id"], pinfo["plater_name"]),
                        "gcode_file": None,
                        "slots": p_slots,
                        "material": "/".join(p_mats) if p_mats else "n/a",
                        "status": "PASS" if (p_all_valid and p_aux_ok) else "FAIL",
                        "time": "n/a",
                        "grams": "n/a",
                        "temps": p_temps,
                        "aux_fan": format_slot_aux(in_cfg, p_slots),
                        "nozzle_temps_c": [],
                        "bed_temps_c": [],
                        "filament_types": [],
                    }
                )
            result["plates"] = noslice_plates
            result["temps"] = f"{len(noslice_plates)} plates"
        add_check("round_trip:skipped", True, "--no-slice specified")
        result["status"] = "PASS" if all(c["passed"] for c in checks) else "FAIL"
        return result

    # 3. Zero-override round-trip slice
    if slicer_bin is None:
        add_check("round_trip:slicer_binary", False, "no Bambu Studio / OrcaSlicer CLI binary found")
        return result

    with tempfile.TemporaryDirectory(prefix="verify_3mf_") as tmpdir_str:
        tmpdir = pathlib.Path(tmpdir_str)
        cmd = [
            str(slicer_bin),
            "--slice",
            "0",
            "--debug",
            "1",
            "--outputdir",
            str(tmpdir),
            "--export-3mf",
            "rt_sliced.3mf",
            str(file_path.resolve()),
        ]
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(tmpdir),
                capture_output=True,
                text=True,
                check=False,
            )
        except OSError as exc:
            add_check("round_trip:cli_exec", False, f"failed to execute {slicer_bin}: {exc}")
            return result

        add_check(
            "round_trip:cli_exit_code",
            proc.returncode == 0,
            f"returncode={proc.returncode}"
            + (f" stderr={proc.stderr.strip()[:200]!r}" if proc.returncode != 0 and proc.stderr.strip() else ""),
        )
        if proc.returncode != 0:
            return result

        res_json_path = tmpdir / "result.json"
        if not res_json_path.is_file():
            add_check("round_trip:result_json", False, "missing result.json in temp --outputdir")
            return result

        try:
            res_data = json.loads(res_json_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            add_check("round_trip:result_json", False, f"invalid result.json: {exc}")
            return result

        rc = res_data.get("return_code")
        add_check("round_trip:result_return_code", rc == 0, f"return_code={rc!r}")

        err_str = res_data.get("error_string")
        add_check(
            "round_trip:result_error_string",
            err_str == "Success.",
            f"error_string={err_str!r}",
        )

        warn_msg = res_data.get("warning_message")
        warn_empty = (
            warn_msg is None
            or (isinstance(warn_msg, str) and not warn_msg.strip())
            or (isinstance(warn_msg, list) and len(warn_msg) == 0)
        )
        add_check(
            "round_trip:result_warning_message",
            warn_empty,
            "empty" if warn_empty else f"non-empty warning_message={warn_msg!r}",
        )

        sliced_plates = res_data.get("sliced_plates")
        if isinstance(sliced_plates, list):
            plate_ok, plate_suffix = evaluate_plate_count(
                len(sliced_plates),
                allow_multiplate=args.allow_multiplate,
                expect_plates=args.expect_plates,
            )
            add_check(
                "round_trip:sliced_plates",
                plate_ok,
                f"len(sliced_plates)={len(sliced_plates)}{plate_suffix}",
            )
        else:
            add_check("round_trip:sliced_plates", False, f"invalid sliced_plates={sliced_plates!r}")

        rt_path = tmpdir / "rt_sliced.3mf"
        if not rt_path.is_file():
            add_check("round_trip:output_3mf", False, "rt_sliced.3mf was not written in temp --outputdir")
            return result

        try:
            rt_zf_ctx = zipfile.ZipFile(rt_path, "r")
        except (zipfile.BadZipFile, OSError) as exc:
            add_check("round_trip:output_3mf", False, f"rt_sliced.3mf is not a valid zip: {exc}")
            return result

        with rt_zf_ctx as rt_zf:
            rt_names = rt_zf.namelist()
            rt_name_set = set(rt_names)

            rt_model_info: dict[str, Any] | None = None
            if "Metadata/model_settings.config" not in rt_name_set:
                add_check("round_trip:model_settings_present", False, "missing Metadata/model_settings.config")
            else:
                rt_model_xml = rt_zf.read("Metadata/model_settings.config").decode("utf-8", errors="replace")
                rt_model_info = check_model_settings_xml(
                    rt_model_xml,
                    forbid_gcode_file=False,
                    allow_multiplate=args.allow_multiplate,
                    expect_plates=args.expect_plates,
                    label="rt_model_settings",
                    add_check=add_check,
                )

            if "Metadata/project_settings.config" not in rt_name_set:
                add_check("round_trip:project_settings_present", False, "missing Metadata/project_settings.config")
                return result

            try:
                rt_cfg = json.loads(rt_zf.read("Metadata/project_settings.config").decode("utf-8"))
                if not isinstance(rt_cfg, dict):
                    raise ValueError("top-level JSON is not an object")
            except (json.JSONDecodeError, ValueError, UnicodeDecodeError) as exc:
                add_check("round_trip:project_settings_json", False, f"invalid JSON: {exc}")
                return result

            # Verify every key listed in input different_settings_to_system kept its exact value
            # (Bambu Studio CLI commonly clears/rewrites the manifest list on rt_sliced.3mf export).
            if not diffs_ok:
                add_check(
                    "round_trip:diff_keys_survived",
                    False,
                    "skipped value comparison because input different_settings_to_system manifest was invalid",
                )
            else:
                diff_mismatches: list[str] = []
                checked_diff_keys = 0
                seen_checked: set[str] = set()
                for idx, in_slot in enumerate(in_diffs):
                    slot_name = (
                        "process"
                        if idx == 0
                        else ("machine" if idx == len(in_diffs) - 1 else f"filament[{idx - 1}]")
                    )
                    for key in sorted(parse_diff_slot_keys(str(in_slot))):
                        if key in seen_checked:
                            continue
                        seen_checked.add(key)
                        checked_diff_keys += 1
                        if key not in in_cfg or key not in rt_cfg:
                            diff_mismatches.append(
                                f"{slot_name}:{key} missing (in={key in in_cfg}, rt={key in rt_cfg})"
                            )
                        elif rt_cfg.get(key) != in_cfg.get(key):
                            diff_mismatches.append(
                                f"{slot_name}:{key}: {in_cfg.get(key)!r} -> {rt_cfg.get(key)!r}"
                            )
                rt_diffs = rt_cfg.get("different_settings_to_system")
                rt_diff_note = (
                    f" (rt manifest={format_diff_summary(rt_diffs)})"
                    if rt_diffs != in_diffs
                    else ""
                )
                add_check(
                    "round_trip:diff_keys_survived",
                    not diff_mismatches,
                    f"all {checked_diff_keys} input diff key values unchanged across {len(in_diffs)} slots{rt_diff_note}"
                    if not diff_mismatches
                    else "; ".join(diff_mismatches),
                )

            # Assert required survival keys unchanged
            key_mismatches: list[str] = []
            for key in REQUIRED_SURVIVAL_KEYS:
                if key not in in_cfg or key not in rt_cfg:
                    key_mismatches.append(
                        f"{key} missing (in={key in in_cfg}, rt={key in rt_cfg})"
                    )
                elif rt_cfg.get(key) != in_cfg.get(key):
                    key_mismatches.append(f"{key}: {in_cfg.get(key)!r} -> {rt_cfg.get(key)!r}")
            add_check(
                "round_trip:required_keys_survived",
                not key_mismatches,
                f"all {len(REQUIRED_SURVIVAL_KEYS)} required keys unchanged"
                if not key_mismatches
                else "; ".join(key_mismatches),
            )

            # Re-verify material & Aux fan on round-tripped config
            rt_material_family, rt_aux_display, rt_slot_aux_ok = check_material_and_aux(
                rt_cfg,
                expect_material=args.expect_material,
                expect_aux_max=args.expect_aux_max,
                allow_aux=args.allow_aux,
                label="rt",
                add_check=add_check,
            )
            result["aux_fan"] = rt_aux_display
            effective_material = rt_material_family or material_family

            # Audit plate G-code files (sorted numerically by plate index)
            plate_gcodes = sorted(
                (n for n in rt_names if re.match(r"^Metadata/plate_[^/]*\.gcode$", n, re.IGNORECASE)),
                key=lambda n: (
                    extract_plate_id_from_gcode_path(n) is None,
                    extract_plate_id_from_gcode_path(n) or 0,
                    n,
                ),
            )
            gcodes_ok, gcode_suffix = evaluate_plate_count(
                len(plate_gcodes),
                allow_multiplate=args.allow_multiplate,
                expect_plates=args.expect_plates,
            )
            add_check(
                "round_trip:plate_gcode_count",
                gcodes_ok,
                f"found {len(plate_gcodes)} plate G-code file(s){gcode_suffix}: {plate_gcodes}",
            )

            per_plate_slice_info = extract_per_plate_time_and_grams_from_slice_info(rt_zf)
            slice_time, slice_grams = extract_time_and_grams_from_slice_info(rt_zf)
            rt_slot_materials = resolve_slot_materials(rt_cfg)
            all_feature_speeds: dict[str, dict[str, Any]] = {}
            plate_summaries: list[dict[str, Any]] = []
            plate_breakdowns: list[dict[str, Any]] = []
            for idx, pg in enumerate(plate_gcodes):
                plate_id = extract_plate_id_from_gcode_path(pg) or (idx + 1)
                rt_plate_info = (
                    rt_model_info["plates_by_id"].get(plate_id) if rt_model_info else None
                )
                in_plate_info = (
                    in_model_info["plates_by_id"].get(plate_id) if in_model_info else None
                )
                plate_info = rt_plate_info or in_plate_info
                plater_name = (
                    rt_plate_info["plater_name"]
                    if rt_plate_info and rt_plate_info["plater_name"]
                    else (in_plate_info["plater_name"] if in_plate_info else "")
                )
                plate_label = format_plate_label(plate_id, plater_name)
                plate_slots = plate_info["slots"] if plate_info else [0]
                plate_brim_overrides = plate_info["brim_overrides"] if plate_info else None

                gcode_text = rt_zf.read(pg).decode("utf-8", errors="replace")
                checks_before = len(checks)
                summary = audit_gcode(
                    pg,
                    gcode_text,
                    rt_cfg,
                    effective_material,
                    add_check,
                    slot_indices=plate_slots,
                    plate_brim_overrides=plate_brim_overrides,
                    plate_id=plate_id,
                    plate_label=plate_label,
                )
                plate_summaries.append(summary)
                gcode_ok = all(c["passed"] for c in checks[checks_before:])
                aux_ok = all(rt_slot_aux_ok.get(s, False) for s in plate_slots)
                plate_status = "PASS" if (gcode_ok and aux_ok) else "FAIL"

                si_time, si_grams = per_plate_slice_info.get(plate_id, (None, None))
                plate_time = (
                    summary["time"]
                    or si_time
                    or (slice_time if len(plate_gcodes) == 1 else None)
                    or "n/a"
                )
                plate_grams = (
                    summary["grams"]
                    or si_grams
                    or (slice_grams if len(plate_gcodes) == 1 else None)
                    or "n/a"
                )
                plate_mats: list[str] = []
                for s in plate_slots:
                    if 0 <= s < len(rt_slot_materials):
                        mat_label = rt_slot_materials[s][1] or rt_slot_materials[s][0] or f"slot{s}"
                    else:
                        mat_label = f"slot{s}?"
                    if mat_label not in plate_mats:
                        plate_mats.append(mat_label)
                plate_material_label = (
                    "/".join(plate_mats) if plate_mats else (effective_material or "n/a")
                )
                plate_breakdowns.append(
                    {
                        "plate_id": plate_id,
                        "name": plate_label,
                        "gcode_file": pg,
                        "slots": plate_slots,
                        "material": plate_material_label,
                        "status": plate_status,
                        "time": plate_time,
                        "grams": plate_grams,
                        "temps": summary["temps"],
                        "aux_fan": format_slot_aux(rt_cfg, plate_slots),
                        "nozzle_temps_c": summary["nozzle_temps_c"],
                        "bed_temps_c": summary["bed_temps_c"],
                        "filament_types": summary["filament_types"],
                    }
                )

                if len(plate_gcodes) == 1:
                    all_feature_speeds = summary["feature_feedrates_mm_s"]
                else:
                    for feat, stats in summary["feature_feedrates_mm_s"].items():
                        all_feature_speeds[f"{pathlib.Path(pg).name}:{feat}"] = stats

            if len(plate_breakdowns) > 1:
                result["plates"] = plate_breakdowns
                secs = [parse_duration_seconds(pb["time"]) for pb in plate_breakdowns]
                result["time"] = (
                    format_duration_seconds(sum(secs))
                    if all(s is not None for s in secs)
                    else "n/a"
                )
                gs = [parse_grams_value(pb["grams"]) for pb in plate_breakdowns]
                result["grams"] = f"{sum(gs):.2f}g" if all(g is not None for g in gs) else "n/a"
                result["temps"] = f"{len(plate_breakdowns)} plates"
            elif plate_summaries:
                first = plate_summaries[0]
                result["time"] = first["time"] or slice_time or "n/a"
                result["grams"] = first["grams"] or slice_grams or "n/a"
                result["temps"] = first["temps"]
            elif slice_time or slice_grams:
                result["time"] = slice_time or "n/a"
                result["grams"] = slice_grams or "n/a"
            result["feature_feedrates_mm_s"] = all_feature_speeds

    result["status"] = "PASS" if all(c["passed"] for c in checks) else "FAIL"
    return result


def print_human_report(
    workspace_checks: list[dict[str, Any]],
    missing_inputs: list[str],
    results: list[dict[str, Any]],
) -> None:
    if workspace_checks:
        print("=== Workspace Hygiene ===")
        for chk in workspace_checks:
            tag = "PASS" if chk["passed"] else "FAIL"
            print(f"  [{tag}] {chk['check']}: {chk['detail']}")
        print()

    for missing in missing_inputs:
        print(f"=== Missing Input: {missing} ===")
        print(f"  [FAIL] input:glob_or_path: no files matched {missing!r}")
        print()

    for res in results:
        print(f"=== {res['file']} [{res['status']}] ===")
        for chk in res["checks"]:
            tag = "PASS" if chk["passed"] else "FAIL"
            print(f"  [{tag}] {chk['check']}: {chk['detail']}")
        if res["feature_feedrates_mm_s"]:
            print("  Modal extrusion feedrates (mm/s):")
            for feat, st in res["feature_feedrates_mm_s"].items():
                print(
                    f"    - {feat}: count={st['count']} "
                    f"min={st['min_mm_s']} med={st['median_mm_s']} max={st['max_mm_s']}"
                )
        print()

    print("=== Summary Table ===")
    headers = ("File", "Status", "Time", "Grams", "Temps", "Aux Fan", "Diffs")
    rows = [
        (
            pathlib.Path(r["file"]).name,
            r["status"],
            r["time"],
            r["grams"],
            r["temps"],
            r["aux_fan"],
            r["diffs"],
        )
        for r in results
    ]
    for m in missing_inputs:
        rows.append((m, "FAIL", "n/a", "n/a", "n/a", "n/a", "n/a"))

    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(str(cell)))

    def fmt_row(cols: tuple[str, ...]) -> str:
        return " | ".join(str(c).ljust(widths[i]) for i, c in enumerate(cols))

    print(fmt_row(headers))
    print("-+-".join("-" * w for w in widths))
    for row in rows:
        print(fmt_row(row))
    print()

    for r in results:
        plates = r.get("plates")
        if not plates or len(plates) <= 1:
            continue
        print(f"=== Per-Plate Summary: {pathlib.Path(r['file']).name} ===")
        p_headers = ("Plate", "Material", "Status", "Time", "Grams", "Temps", "Aux Fan")
        p_rows = [
            (
                p["name"],
                p["material"],
                p["status"],
                p["time"],
                p["grams"],
                p["temps"],
                p["aux_fan"],
            )
            for p in plates
        ]
        p_widths = [len(h) for h in p_headers]
        for row in p_rows:
            for i, cell in enumerate(row):
                p_widths[i] = max(p_widths[i], len(str(cell)))

        def fmt_p_row(cols: tuple[str, ...]) -> str:
            return " | ".join(str(c).ljust(p_widths[i]) for i, c in enumerate(cols))

        print(fmt_p_row(p_headers))
        print("-+-".join("-" * w for w in p_widths))
        for row in p_rows:
            print(fmt_p_row(row))
        print()


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    workspace_root = pathlib.Path(args.workspace_root) if args.workspace_root else None
    workspace_checks: list[dict[str, Any]] = []

    pre_ws = check_workspace_result_json(workspace_root, "pre")
    if pre_ws is not None:
        workspace_checks.append(pre_ws)

    files, missing = expand_input_files(args.files)
    slicer_bin = None if args.no_slice else detect_slicer(args.slicer)

    results: list[dict[str, Any]] = []
    for path in files:
        results.append(verify_single_file(path, args=args, slicer_bin=slicer_bin))

    post_ws = check_workspace_result_json(workspace_root, "post")
    if post_ws is not None:
        workspace_checks.append(post_ws)

    overall_pass = (
        not missing
        and bool(results)
        and all(c["passed"] for c in workspace_checks)
        and all(r["status"] == "PASS" for r in results)
    )

    print_human_report(workspace_checks, missing, results)

    summary_payload = {
        "overall_pass": overall_pass,
        "workspace_hygiene": workspace_checks,
        "missing_inputs": missing,
        "files": results,
    }
    print("=== JSON Summary ===")
    print(json.dumps(summary_payload, indent=2))
    return 0 if overall_pass else 1


if __name__ == "__main__":
    sys.exit(main())
