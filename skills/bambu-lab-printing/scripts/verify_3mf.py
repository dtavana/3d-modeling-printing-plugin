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
        help="Optional expected filament material family (e.g., PLA, PETG, TPU).",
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
        "--no-slice",
        action="store_true",
        help="Skip the slicer round-trip (run metadata/hygiene checks only).",
    )
    return parser.parse_args(argv)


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
    for prefix in ("PETG", "TPU", "PLA", "ABS", "ASA", "PC", "PA", "PVA", "HIPS"):
        if token == prefix or re.match(rf"^{prefix}(?:[^A-Z]|$)", token):
            return prefix
    parts = re.split(r"[\s\-_/]+", token)
    return parts[0] if parts else token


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


def check_model_settings_xml(
    xml_text: str,
    *,
    forbid_gcode_file: bool,
    allow_multiplate: bool,
    label: str,
    add_check,
) -> None:
    if forbid_gcode_file and GCODE_FILE_METADATA_RE.search(xml_text):
        add_check(f"{label}:gcode_file_metadata", False, "found forbidden <metadata key=\"gcode_file\" .../>")
    elif forbid_gcode_file:
        add_check(f"{label}:gcode_file_metadata", True, "no gcode_file metadata entries")

    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        add_check(f"{label}:xml_parse", False, f"invalid XML: {exc}")
        return

    if forbid_gcode_file:
        bad_meta = [
            elem
            for elem in root.iter()
            if strip_tag_ns(elem.tag) == "metadata" and elem.attrib.get("key") == "gcode_file"
        ]
        if bad_meta:
            add_check(f"{label}:gcode_file_xml", False, f"found {len(bad_meta)} gcode_file metadata element(s)")

    plates = [elem for elem in root.iter() if strip_tag_ns(elem.tag) == "plate"]
    if plates:
        ok = allow_multiplate or len(plates) == 1
        add_check(
            f"{label}:plate_count",
            ok,
            f"found {len(plates)} plate(s)" + (" (expected 1)" if not ok else ""),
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


def check_material_and_aux(
    cfg: dict[str, Any],
    *,
    expect_material: str | None,
    expect_aux_max: int | None,
    allow_aux: bool,
    label: str,
    add_check,
) -> tuple[str, str]:
    fil_types_raw = as_list(cfg.get("filament_type"))
    fil_ids_raw = as_list(cfg.get("filament_settings_id"))
    if not fil_types_raw and fil_ids_raw:
        fil_types = [str(x) for x in fil_ids_raw]
    else:
        fil_types = [str(x) for x in fil_types_raw]
    primary_raw = fil_types[0] if fil_types else ""
    primary_family = normalize_material_family(primary_raw)

    if expect_material:
        mat_ok = material_matches(primary_raw, expect_material)
        add_check(
            f"{label}:expected_material",
            mat_ok,
            f"filament_type[0]={primary_raw!r} vs expected {expect_material!r}",
        )

    aux_raw = cfg.get("additional_cooling_fan_speed")
    aux_list = as_list(aux_raw)
    aux_display = "missing"
    if not aux_list:
        add_check(f"{label}:aux_fan", False, "additional_cooling_fan_speed is missing or empty")
        return primary_family, aux_display

    aux_display = str(aux_list[0]).strip() + "%"
    aux_failures: list[str] = []
    for idx, val in enumerate(aux_list):
        num = parse_number(val)
        if num is None:
            aux_failures.append(f"slot {idx} non-numeric value {val!r}")
            continue
        slot_raw = fil_types[idx] if idx < len(fil_types) else primary_raw
        slot_family = normalize_material_family(slot_raw)
        if expect_aux_max is not None:
            if num > expect_aux_max:
                aux_failures.append(
                    f"slot {idx} ({slot_raw or 'unknown'}) aux={val}% > max {expect_aux_max}%"
                )
        elif slot_family in ZERO_AUX_MATERIALS and not allow_aux:
            if num != 0:
                aux_failures.append(
                    f"slot {idx} ({slot_raw}) aux={val}% (must be 0% unless --allow-aux)"
                )

    if aux_failures:
        add_check(f"{label}:aux_fan", False, "; ".join(aux_failures))
    else:
        rule = f"<= {expect_aux_max}%" if expect_aux_max is not None else "material rule ok"
        add_check(f"{label}:aux_fan", True, f"aux={aux_list} ({rule})")
    return primary_family, aux_display


def extract_expected_bed_temps(cfg: dict[str, Any]) -> tuple[list[float], str]:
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
        if vals:
            num = parse_number(vals[0])
            if num is not None:
                temps.append(num)
    return temps, bed_type_raw


def extract_expected_nozzle_temps(cfg: dict[str, Any]) -> list[float]:
    temps: list[float] = []
    for k in ("nozzle_temperature_initial_layer", "nozzle_temperature"):
        vals = as_list(cfg.get(k))
        if vals:
            num = parse_number(vals[0])
            if num is not None:
                temps.append(num)
    return temps


def extract_expected_nozzle_range_high(cfg: dict[str, Any]) -> float | None:
    vals = as_list(cfg.get("nozzle_temperature_range_high"))
    return parse_number(vals[0]) if vals else None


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
        total = int(round(pred_sec))
        hrs, rem = divmod(total, 3600)
        mins, secs = divmod(rem, 60)
        if hrs:
            time_str = f"{hrs}h {mins}m {secs}s"
        elif mins:
            time_str = f"{mins}m {secs}s"
        else:
            time_str = f"{secs}s"
    grams_str = f"{weight_g:.2f}g" if weight_g is not None else None
    return time_str, grams_str


def audit_gcode(
    plate_name: str,
    gcode_text: str,
    rt_cfg: dict[str, Any],
    material_family: str,
    add_check,
) -> dict[str, Any]:
    brim_type = str(rt_cfg.get("brim_type", "")).strip().lower()
    exp_nozzle_temps = extract_expected_nozzle_temps(rt_cfg)
    nozzle_range_high = extract_expected_nozzle_range_high(rt_cfg)
    exp_bed_temps, bed_type = extract_expected_bed_temps(rt_cfg)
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

    prefix = f"gcode[{plate_name}]"

    # Brim check
    if brim_type == "no_brim":
        add_check(
            f"{prefix}:no_brim",
            not has_brim_feature,
            "absent" if not has_brim_feature else "found '; FEATURE: Brim' with brim_type='no_brim'",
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
            if not material_family or material_matches(ft, material_family)
        ]
        ok = len(matched) == len(active_filament_types)
        filtered_note = (
            f" (filtered UNKNOWN from seen={filament_types_seen})"
            if len(active_filament_types) != len(filament_types_seen)
            else ""
        )
        add_check(
            f"{prefix}:m1002_filament_type",
            ok,
            f"active={active_filament_types}, expected family={material_family or 'any'}{filtered_note}",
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
        hit_print_temp = True
        within_ceiling = True
        ceiling_temps = list(exp_nozzle_temps)
        if nozzle_range_high is not None:
            ceiling_temps.append(nozzle_range_high)
        max_allowed = (max(ceiling_temps) + 5.0) if ceiling_temps else None
        cfg_note = "no configured nozzle temp"
        if exp_nozzle_temps:
            hit_print_temp = any(
                any(abs(actual - exp) <= 5.0 for actual in pos_nozzle)
                for exp in exp_nozzle_temps
            )
            cfg_note = f"configured={exp_nozzle_temps}"
        if max_allowed is not None:
            within_ceiling = max_nz <= max_allowed
            range_label = (
                f"{nozzle_range_high:.0f}" if nozzle_range_high is not None else "n/a"
            )
            cfg_note += f", range_high={range_label}, max_allowed={max_allowed:.0f}C"
        ok_bounds = True
        bounds_note = ""
        if material_family in MATERIAL_NOZZLE_BOUNDS:
            lo, hi = MATERIAL_NOZZLE_BOUNDS[material_family]
            ok_bounds = lo <= max_nz <= hi
            bounds_note = f", {material_family} bounds=[{lo:.0f},{hi:.0f}]"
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
            ok_bed = any(any(abs(actual - exp) <= 5.0 for actual in pos_bed) for exp in exp_pos_bed)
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

        if "Metadata/model_settings.config" in name_set:
            model_xml = zf.read("Metadata/model_settings.config").decode("utf-8", errors="replace")
            check_model_settings_xml(
                model_xml,
                forbid_gcode_file=True,
                allow_multiplate=args.allow_multiplate,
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

    material_family, aux_display = check_material_and_aux(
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
            plate_ok = (len(sliced_plates) >= 1) if args.allow_multiplate else (len(sliced_plates) == 1)
            add_check(
                "round_trip:sliced_plates",
                plate_ok,
                f"len(sliced_plates)={len(sliced_plates)}"
                + ("" if plate_ok else " (expected 1)"),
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

            if "Metadata/model_settings.config" not in rt_name_set:
                add_check("round_trip:model_settings_present", False, "missing Metadata/model_settings.config")
            else:
                rt_model_xml = rt_zf.read("Metadata/model_settings.config").decode("utf-8", errors="replace")
                check_model_settings_xml(
                    rt_model_xml,
                    forbid_gcode_file=False,
                    allow_multiplate=args.allow_multiplate,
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
            rt_material_family, rt_aux_display = check_material_and_aux(
                rt_cfg,
                expect_material=args.expect_material,
                expect_aux_max=args.expect_aux_max,
                allow_aux=args.allow_aux,
                label="rt",
                add_check=add_check,
            )
            result["aux_fan"] = rt_aux_display
            effective_material = rt_material_family or material_family

            # Audit plate G-code files
            plate_gcodes = sorted(
                n for n in rt_names if re.match(r"^Metadata/plate_[^/]*\.gcode$", n, re.IGNORECASE)
            )
            gcodes_ok = (len(plate_gcodes) >= 1) if args.allow_multiplate else (len(plate_gcodes) == 1)
            add_check(
                "round_trip:plate_gcode_count",
                gcodes_ok,
                f"found {len(plate_gcodes)} plate G-code file(s): {plate_gcodes}",
            )

            slice_time, slice_grams = extract_time_and_grams_from_slice_info(rt_zf)
            all_feature_speeds: dict[str, dict[str, Any]] = {}
            plate_summaries: list[dict[str, Any]] = []
            for pg in plate_gcodes:
                gcode_text = rt_zf.read(pg).decode("utf-8", errors="replace")
                summary = audit_gcode(pg, gcode_text, rt_cfg, effective_material, add_check)
                plate_summaries.append(summary)
                if len(plate_gcodes) == 1:
                    all_feature_speeds = summary["feature_feedrates_mm_s"]
                else:
                    for feat, stats in summary["feature_feedrates_mm_s"].items():
                        all_feature_speeds[f"{pathlib.Path(pg).name}:{feat}"] = stats

            if plate_summaries:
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
