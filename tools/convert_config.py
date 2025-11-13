#!/usr/bin/env -S uv run
# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "tomli>=2.0.1",
#     "tomli-w>=1.0.0",
#     "jinja2>=3.0.0",
#     "chipflow-backend",
# ]
#
# [tool.uv.sources]
# chipflow-backend = { path = "../chipflow-backend", editable = true }
# ///
"""
ChipFlow Configuration Converter

Converts between ChipFlow JSON format and unified TOML process configuration format.

Usage:
    # Convert JSON to TOML
    uv run convert_config.py json2toml input.json output.toml --process sky130 --variant caravel

    # Convert TOML to JSON
    uv run convert_config.py toml2json input.toml output.json

    # Round-trip test (JSON -> TOML -> JSON)
    uv run convert_config.py test input.json

    # Round-trip test (CfgFolder -> TOML -> CfgFolder)
    uv run convert_config.py test-cfg input.json --process sky130 --variant hd
"""

import json
import re
import sys
from pathlib import Path
from typing import Any, Dict
import argparse

# Try to import TOML library
try:
    if sys.version_info >= (3, 11):
        import tomllib
        import tomli_w as toml_writer
    else:
        import tomli as tomllib
        import tomli_w as toml_writer
except ImportError:
    print("Error: TOML library not found.")
    print("Install with: pip install tomli tomli-w")
    sys.exit(1)

# Import ChipFlow CfgFolder (managed by uv script dependencies)
try:
    from chipflow.backend.cfg import CfgFolder, BuilderConfig, CfgEval
    CFGFOLDER_AVAILABLE = True
except ImportError as e:
    CFGFOLDER_AVAILABLE = False
    IMPORT_ERROR = str(e)


# PDK-specific defaults for LibreLane compatibility
# These are injected when converting ChipFlow configs that lack them
PDK_DEFAULTS = {
    "sky130": {
        "pdk_name": "sky130A",
        "std_cell_libraries": {
            "hd": "sky130_fd_sc_hd",
            "hs": "sky130_fd_sc_hs",
            "ls": "sky130_fd_sc_ls",
            "ms": "sky130_fd_sc_ms",
            "hdll": "sky130_fd_sc_hdll",
            "c4m": "sky130_fd_sc_hd",  # C4M uses HD library
        },
        "power": {
            "vdd_pin": "VPWR",
            "vdd_voltage": "1.80",
            "gnd_pin": "VGND",
            "power_pins": ["VPWR", "VPB"],
            "ground_pins": ["VGND", "VNB"],
        },
        "tech": {
            "max_transition": "0.75",
        },
        "cells": {
            "buffer": {
                "name": "sky130_fd_sc_hd__buf_2",
                "in_pin": "A",
                "out_pin": "X",
            },
            "tap": {
                "name": "sky130_fd_sc_hd__tapvpwrvgnd_1",
                "distance": "13",
            },
            "endcap": {
                "name": "sky130_fd_sc_hd__decap_3",
            },
        },
    },
    "gf180": {
        "pdk_name": "gf180mcuC",
        "std_cell_libraries": {
            "c4m": "gf180mcu_fd_sc_mcu7t5v0",
            "mcu": "gf180mcu_fd_sc_mcu7t5v0",
        },
        "power": {
            "vdd_pin": "VDD",
            "vdd_voltage": "5.00",
            "gnd_pin": "VSS",
            "power_pins": ["VDD", "VNW"],
            "ground_pins": ["VSS", "VPW"],
        },
        "tech": {
            "max_transition": "1.5",
        },
        "cells": {
            "tap": {
                "distance": "20",
            },
        },
    },
    "ihp": {
        "pdk_name": "ihp-sg13g2",
        "std_cell_libraries": {
            "sg13g2": "sg13g2_stdcell",
        },
        "power": {
            "vdd_pin": "VDD",
            "vdd_voltage": "1.20",
            "gnd_pin": "VSS",
            "power_pins": ["VDD"],
            "ground_pins": ["VSS"],
        },
        "tech": {
            "max_transition": "0.5",
        },
    },
    "gf130": {
        "pdk_name": "gf130bcd",
        "std_cell_libraries": {
            "bcd": "gf130bcd_9t",
        },
        "power": {
            "vdd_pin": "VDD",
            "vdd_voltage": "3.30",
            "gnd_pin": "VSS",
            "power_pins": ["VDD", "VNW"],
            "ground_pins": ["VSS", "VPW"],
        },
        "tech": {
            "max_transition": "1.0",
        },
    },
    "helvellyn2": {
        "pdk_name": "helvellyn2",
        "std_cell_libraries": {
            "base": "helvellyn2_stdcell",
        },
        "power": {
            "vdd_pin": "VDD",
            "vdd_voltage": "1.80",
            "gnd_pin": "VSS",
            "power_pins": ["VDD"],
            "ground_pins": ["VSS"],
        },
        "tech": {
            "max_transition": "0.75",
        },
    },
}


def convert_substitution_to_toml(value: str) -> str:
    """
    Convert ChipFlow substitution syntax to TOML syntax.

    Conversions:
    - ${var} → ${var} (unchanged)
    - $ENV{VAR} → ${env:VAR}
    - $JSON{path} → ${file:path}
    """
    if not isinstance(value, str):
        return value

    # Convert $ENV{VAR} to ${env:VAR}
    value = re.sub(r'\$ENV\{([^}]+)\}', r'$${env:\1}', value)

    # Convert $JSON{path} to ${file:path}
    value = re.sub(r'\$JSON\{([^}]+)\}', r'$${file:\1}', value)

    return value


def convert_substitution_to_json(value: str) -> str:
    """
    Convert TOML substitution syntax to ChipFlow syntax.

    Conversions:
    - ${var} → ${var} (unchanged)
    - ${env:VAR} → $ENV{VAR}
    - ${file:path} → $JSON{path}
    """
    if not isinstance(value, str):
        return value

    # Convert ${env:VAR} to $ENV{VAR}
    value = re.sub(r'\$\{env:([^}]+)\}', r'$$ENV{\1}', value)

    # Convert ${file:path} to $JSON{path}
    value = re.sub(r'\$\{file:([^}]+)\}', r'$$JSON{\1}', value)

    return value


def process_value_to_toml(value: Any) -> Any:
    """Recursively process values for TOML conversion."""
    if isinstance(value, str):
        return convert_substitution_to_toml(value)
    elif isinstance(value, dict):
        return {k: process_value_to_toml(v) for k, v in value.items()}
    elif isinstance(value, list):
        return [process_value_to_toml(v) for v in value]
    else:
        return value


def process_value_to_json(value: Any) -> Any:
    """Recursively process values for JSON conversion."""
    if isinstance(value, str):
        return convert_substitution_to_json(value)
    elif isinstance(value, dict):
        return {k: process_value_to_json(v) for k, v in value.items()}
    elif isinstance(value, list):
        return [process_value_to_json(v) for v in value]
    else:
        return value


def apply_pdk_defaults(toml_config: Dict[str, Any], process: str, variant: str) -> None:
    """
    Apply PDK-specific defaults for LibreLane compatibility.

    This adds missing fields that LibreLane requires but ChipFlow configs may not have.

    Args:
        toml_config: TOML config dict to modify in-place
        process: Process name (e.g., "sky130", "gf180")
        variant: Variant name (e.g., "hd", "c4m")
    """
    if process not in PDK_DEFAULTS:
        return

    defaults = PDK_DEFAULTS[process]

    # Ensure pdk section exists
    if 'pdk' not in toml_config:
        toml_config['pdk'] = {}

    # Add PDK name if missing
    if 'name' not in toml_config['pdk'] and 'pdk_name' in defaults:
        toml_config['pdk']['name'] = defaults['pdk_name']

    # Add std_cell_library if missing
    if 'std_cell_library' not in toml_config['pdk']:
        if variant in defaults['std_cell_libraries']:
            toml_config['pdk']['std_cell_library'] = defaults['std_cell_libraries'][variant]

    # Add power section if missing
    if 'power' not in toml_config['pdk'] and 'power' in defaults:
        toml_config['pdk']['power'] = defaults['power'].copy()

    # Add tech section defaults
    if 'tech' not in toml_config['pdk']:
        toml_config['pdk']['tech'] = {}
    if 'max_transition' not in toml_config['pdk']['tech'] and 'tech' in defaults:
        if 'max_transition' in defaults['tech']:
            toml_config['pdk']['tech']['max_transition'] = defaults['tech']['max_transition']

    # Add cell defaults
    if 'cells' in defaults:
        if 'synth' not in toml_config:
            toml_config['synth'] = {}
        if 'cells' not in toml_config['synth']:
            toml_config['synth']['cells'] = {}

        for cell_type, cell_def in defaults['cells'].items():
            if cell_type not in toml_config['synth']['cells']:
                # Cell doesn't exist, add complete definition
                toml_config['synth']['cells'][cell_type] = cell_def.copy()
            else:
                # Cell exists, merge missing fields only
                existing_cell = toml_config['synth']['cells'][cell_type]
                if isinstance(existing_cell, dict) and isinstance(cell_def, dict):
                    for key, value in cell_def.items():
                        if key not in existing_cell:
                            existing_cell[key] = value


def json_to_toml(json_data: Dict[str, Any], process: str, variant: str, description: str = "") -> Dict[str, Any]:
    """
    Convert ChipFlow JSON config to unified TOML process config format.

    Args:
        json_data: ChipFlow JSON configuration (with 'top' wrapper)
        process: Process name (e.g., "sky130")
        variant: Configuration variant (e.g., "caravel")
        description: Human-readable description

    Returns:
        TOML-compatible dictionary (unified format supporting ChipFlow + LibreLane)
    """
    # Extract top-level config (remove 'top' wrapper)
    if 'top' in json_data:
        config = json_data['top']
    else:
        config = json_data

    toml_config = {}

    # Add meta section
    toml_config['meta'] = {
        'format_version': '2.0',
        'process': process,
        'variant': variant,
        'description': description or f"{process} {variant} - unified format",
        'target_systems': ['chipflow', 'librelane'],
    }

    # Extract substitutions (if any path-related configs exist)
    substitutions = {}
    if any(key in config for key in ['build_dir', 'scripts_dir', 'results_dir', 'reports_dir', 'objects_dir', 'logs_dir']):
        substitutions['paths'] = {}
        for key in ['build_dir', 'scripts_dir', 'results_dir', 'reports_dir', 'objects_dir', 'logs_dir']:
            if key in config:
                substitutions['paths'][key] = process_value_to_toml(config[key])

    if substitutions:
        toml_config['substitutions'] = substitutions

    # Map PDK configuration
    if 'pdk' in config:
        toml_config['pdk'] = {}
        pdk = config['pdk']

        # Map basic PDK settings
        if 'name' in pdk:
            toml_config['pdk']['name'] = process_value_to_toml(pdk['name'])
        if 'root' in pdk:
            toml_config['pdk']['root'] = process_value_to_toml(pdk['root'])
        if 'std_cell_library' in pdk:
            toml_config['pdk']['std_cell_library'] = process_value_to_toml(pdk['std_cell_library'])

        # Map power/ground configuration (for LibreLane)
        if 'power' in pdk:
            toml_config['pdk']['power'] = process_value_to_toml(pdk['power'])

        # Map corners section
        if 'corners' in pdk:
            toml_config['pdk']['corners'] = process_value_to_toml(pdk['corners'])

        # Map standard cell library
        if 'std' in pdk:
            toml_config['pdk']['std'] = {}
            std = pdk['std']

            # Liberty files (corner-aware for LibreLane)
            if 'liberty' in std:
                lib_val = std['liberty']['files'] if isinstance(std['liberty'], dict) and 'files' in std['liberty'] else std['liberty']
                lib_val = process_value_to_toml(lib_val)
                # Make corner-aware (unified format)
                toml_config['pdk']['std']['liberty'] = {'nom_*': lib_val}

            # GDS files
            if 'gds' in std:
                gds_val = std['gds']['files'] if isinstance(std['gds'], dict) and 'files' in std['gds'] else std['gds']
                toml_config['pdk']['std']['gds'] = process_value_to_toml(gds_val)

            # LEF files (as list)
            if 'lef' in std:
                lef_val = process_value_to_toml(std['lef'])
                toml_config['pdk']['std']['lef'] = [lef_val] if isinstance(lef_val, str) else lef_val

            # Site name
            if 'site' in std:
                toml_config['pdk']['std']['site'] = process_value_to_toml(std['site'])

            # Verilog models (for LibreLane)
            if 'verilog_models' in std:
                toml_config['pdk']['std']['verilog_models'] = process_value_to_toml(std['verilog_models'])

            # SPICE models (for LibreLane)
            if 'spice_models' in std:
                toml_config['pdk']['std']['spice_models'] = process_value_to_toml(std['spice_models'])

        # Map technology settings
        tech_keys = ['tech_lef', 'max_fanout', 'ir_drop_layer', 'pin_layer', 'tracks_file', 'max_transition']
        if any(key in pdk for key in tech_keys):
            toml_config['pdk']['tech'] = {}
            for key in tech_keys:
                if key in pdk:
                    val = process_value_to_toml(pdk[key])
                    # Make tech_lef corner-aware
                    if key == 'tech_lef':
                        toml_config['pdk']['tech'][key] = {'nom_*': val}
                    else:
                        toml_config['pdk']['tech'][key] = val

        # Map routing configuration (unified location)
        if 'routing' in pdk:
            toml_config['pdk']['routing'] = process_value_to_toml(pdk['routing'])

        # Map I/O configuration
        if 'io' in pdk and pdk['io']:
            toml_config['pdk']['io'] = process_value_to_toml(pdk['io'])

        # Map parasitic extraction
        if 'rcx' in pdk:
            toml_config['pdk']['rcx'] = process_value_to_toml(pdk['rcx'])

        # Map SRAM
        if 'sram' in pdk:
            toml_config['pdk']['sram'] = process_value_to_toml(pdk['sram'])

    # Map silicon configuration (pads, pad ring)
    if 'silicon' in config or 'chip' in config:
        toml_config['silicon'] = {}

        silicon = config.get('silicon', {})
        chip = config.get('chip', {})

        if 'process' in silicon:
            toml_config['silicon']['process'] = process_value_to_toml(silicon['process'])
        if 'pad_ring' in silicon:
            toml_config['silicon']['pad_ring'] = process_value_to_toml(silicon['pad_ring'])

        # Extract pads from chip.io.pads
        if 'io' in chip and 'pads' in chip['io'] and chip['io']['pads']:
            toml_config['silicon']['pads'] = process_value_to_toml(chip['io']['pads'])

    # Map synthesis configuration
    if 'synth' in config:
        synth = config['synth']

        if 'abc' in synth:
            toml_config['synth'] = {'abc': process_value_to_toml(synth['abc'])}

        if 'cells' in synth:
            if 'synth' not in toml_config:
                toml_config['synth'] = {}

            cells = synth['cells']
            toml_config['synth']['cells'] = {}

            # Convert cell structs to name/pin format (unified structure)
            for cell_key in ['tiehi', 'tielo', 'buffer', 'min_buf', 'tap', 'endcap']:
                if cell_key in cells:
                    cell = cells[cell_key]
                    if isinstance(cell, dict) and 'name' in cell:
                        # Structured format
                        toml_config['synth']['cells'][cell_key] = {}
                        toml_config['synth']['cells'][cell_key]['name'] = process_value_to_toml(cell['name'])
                        if 'out_port' in cell:
                            toml_config['synth']['cells'][cell_key]['pin'] = process_value_to_toml(cell['out_port'])
                        if 'in_port' in cell:
                            toml_config['synth']['cells'][cell_key]['in_pin'] = process_value_to_toml(cell['in_port'])
                        if 'in_port' in cell and 'out_port' in cell:
                            # Rename pin to out_pin for buffer cells
                            if 'pin' in toml_config['synth']['cells'][cell_key]:
                                toml_config['synth']['cells'][cell_key]['out_pin'] = toml_config['synth']['cells'][cell_key].pop('pin')
                        # Copy other fields (like distance for tap cells)
                        for k, v in cell.items():
                            if k not in ['name', 'in_port', 'out_port']:
                                toml_config['synth']['cells'][cell_key][k] = process_value_to_toml(v)
                    else:
                        # Simple value
                        toml_config['synth']['cells'][cell_key] = process_value_to_toml(cell)

            # Copy list-based cells (fills, decap, tristate, exclusions)
            for cell_key in ['fills', 'decap', 'tristate', 'exclusions', 'dont_use']:
                if cell_key in cells:
                    toml_config['synth']['cells'][cell_key] = process_value_to_toml(cells[cell_key])

        if 'map' in synth:
            if 'synth' not in toml_config:
                toml_config['synth'] = {}
            toml_config['synth']['map'] = process_value_to_toml(synth['map'])

        if 'yosys' in synth:
            if 'synth' not in toml_config:
                toml_config['synth'] = {}
            toml_config['synth']['yosys'] = process_value_to_toml(synth['yosys'])

    # Map PNR configuration
    if 'pnr' in config:
        pnr = config['pnr']
        toml_config['pnr'] = {}

        # Extract routing layers to pdk.routing (unified location)
        if 'routing' not in toml_config.get('pdk', {}):
            routing_layers = {}
            if 'min_routing_layer' in pnr:
                routing_layers['min_layer'] = process_value_to_toml(pnr['min_routing_layer'])
            if 'max_routing_layer' in pnr:
                routing_layers['max_layer'] = process_value_to_toml(pnr['max_routing_layer'])
            if 'min_clk_routing_layer' in pnr:
                routing_layers['clock_min_layer'] = process_value_to_toml(pnr['min_clk_routing_layer'])

            if routing_layers:
                if 'pdk' not in toml_config:
                    toml_config['pdk'] = {}
                toml_config['pdk']['routing'] = routing_layers

        # Extract I/O layers to pdk.io
        if 'placer' in pnr and 'io' in pnr['placer']:
            io_layers = pnr['placer']['io']
            if any(k in io_layers for k in ['hlayer', 'vlayer']):
                if 'pdk' not in toml_config:
                    toml_config['pdk'] = {}
                if 'io' not in toml_config['pdk']:
                    toml_config['pdk']['io'] = {}
                if 'hlayer' in io_layers:
                    toml_config['pdk']['io']['hlayer'] = process_value_to_toml(io_layers['hlayer'])
                if 'vlayer' in io_layers:
                    toml_config['pdk']['io']['vlayer'] = process_value_to_toml(io_layers['vlayer'])

        # Keep routing layers in pnr for ChipFlow backward compatibility
        for key in ['min_routing_layer', 'max_routing_layer', 'min_clk_routing_layer',
                    'remove_abc_buffers', 'match_cell_footprint', 'fastroute_script']:
            if key in pnr:
                toml_config['pnr'][key] = process_value_to_toml(pnr[key])

        if 'placer' in pnr:
            toml_config['pnr']['placer'] = process_value_to_toml(pnr['placer'])

    # Map core configuration
    if 'core' in config:
        toml_config['core'] = process_value_to_toml(config['core'])

    # Map fill configuration
    if 'fill' in config:
        toml_config['fill'] = process_value_to_toml(config['fill'])

    # Map KLayout configuration
    if 'klayout' in config:
        toml_config['tools'] = {'klayout': process_value_to_toml(config['klayout'])}

    # Map binary paths
    if 'bin' in config:
        toml_config['bin'] = process_value_to_toml(config['bin'])

    # Apply PDK-specific defaults for LibreLane compatibility
    apply_pdk_defaults(toml_config, process, variant)

    return toml_config


def extract_cfgfolder_raw(cfg: 'CfgFolder') -> Dict[str, Any]:
    """
    Extract raw configuration from CfgFolder, preserving substitution patterns.

    Unlike to_dict() which evaluates all substitutions, this extracts the raw
    values including ${var}, $ENV{VAR}, etc.

    Args:
        cfg: CfgFolder object to extract from

    Returns:
        Dictionary with raw config data (substitutions preserved as strings)
    """
    if not CFGFOLDER_AVAILABLE:
        raise ImportError("CfgFolder not available. Cannot extract config.")

    result = {}

    for name in cfg.local_names():
        value = cfg.cfg[name]

        if isinstance(value, CfgFolder):
            # Recursively extract subfolders
            result[name] = extract_cfgfolder_raw(value)
        elif isinstance(value, CfgEval):
            # Convert CfgEval to string representation (preserves ${var} syntax)
            result[name] = str(value)
        elif isinstance(value, (list, tuple)):
            # Process lists/tuples recursively
            result[name] = [
                str(v) if isinstance(v, CfgEval) else v
                for v in value
            ]
        else:
            # Use value as-is (string, int, float, bool)
            result[name] = value

    return result


def cfgfolder_to_toml(cfg: 'CfgFolder', process: str, variant: str, description: str = "") -> Dict[str, Any]:
    """
    Convert CfgFolder to TOML process config format.

    Args:
        cfg: CfgFolder object (typically from a techno plugin)
        process: Process name (e.g., "sky130")
        variant: Configuration variant (e.g., "caravel")
        description: Human-readable description

    Returns:
        TOML-compatible dictionary
    """
    if not CFGFOLDER_AVAILABLE:
        raise ImportError("CfgFolder not available. Cannot convert to TOML.")

    # Extract raw config data (preserving substitutions)
    raw_data = extract_cfgfolder_raw(cfg)

    # Wrap in 'top' if needed for compatibility with json_to_toml
    if 'top' not in raw_data:
        raw_data = {'top': raw_data}

    # Use existing JSON→TOML converter
    return json_to_toml(raw_data, process, variant, description)


def toml_to_cfgfolder(toml_data: Dict[str, Any], parent: 'CfgFolder' = None) -> 'CfgFolder':
    """
    Load TOML process config into a CfgFolder object.

    Args:
        toml_data: TOML process configuration
        parent: Parent CfgFolder (None for root config)

    Returns:
        CfgFolder object with loaded configuration
    """
    if not CFGFOLDER_AVAILABLE:
        raise ImportError("CfgFolder not available. Cannot load TOML.")

    # Convert TOML to JSON format
    json_data = toml_to_json(toml_data)

    # toml_to_json wraps result in 'top', so unwrap it
    if 'top' in json_data:
        json_data = json_data['top']

    # Create CfgFolder and load JSON data
    if parent is None:
        cfg = BuilderConfig()
    else:
        cfg = CfgFolder(parent)

    cfg.load(json_data)

    return cfg


def toml_to_json(toml_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Convert unified TOML process config to ChipFlow JSON format.

    Args:
        toml_data: TOML process configuration (unified format)

    Returns:
        ChipFlow JSON configuration (with 'top' wrapper)
    """
    config = {}

    # Skip meta section (not part of ChipFlow config)
    # Skip substitutions section (will be inline in values)

    # Map PDK configuration
    if 'pdk' in toml_data:
        config['pdk'] = {}
        pdk_toml = toml_data['pdk']

        if 'name' in pdk_toml:
            config['pdk']['name'] = process_value_to_json(pdk_toml['name'])
        if 'root' in pdk_toml:
            config['pdk']['root'] = process_value_to_json(pdk_toml['root'])

        # Map power configuration
        if 'power' in pdk_toml:
            config['pdk']['power'] = process_value_to_json(pdk_toml['power'])

        # Map corners
        if 'corners' in pdk_toml:
            config['pdk']['corners'] = process_value_to_json(pdk_toml['corners'])

        # Map standard cell library
        if 'std' in pdk_toml:
            config['pdk']['std'] = {}
            std = pdk_toml['std']

            # Liberty files (extract from corner dict)
            if 'liberty' in std:
                lib_val = std['liberty']
                # Extract from corner dict if needed
                if isinstance(lib_val, dict) and 'nom_*' in lib_val:
                    lib_val = lib_val['nom_*']
                config['pdk']['std']['liberty'] = {
                    'files': process_value_to_json(lib_val)
                }

            # GDS files
            if 'gds' in std:
                config['pdk']['std']['gds'] = {
                    'files': process_value_to_json(std['gds'])
                }

            # LEF files
            if 'lef' in std:
                lef_val = process_value_to_json(std['lef'])
                config['pdk']['std']['lef'] = lef_val[0] if isinstance(lef_val, list) and len(lef_val) == 1 else lef_val

            # Site
            if 'site' in std:
                config['pdk']['std']['site'] = process_value_to_json(std['site'])

            # Verilog/SPICE models (store for round-trip even if unused by ChipFlow)
            if 'verilog_models' in std:
                config['pdk']['std']['verilog_models'] = process_value_to_json(std['verilog_models'])
            if 'spice_models' in std:
                config['pdk']['std']['spice_models'] = process_value_to_json(std['spice_models'])

        # Map technology settings
        if 'tech' in pdk_toml:
            for key, value in pdk_toml['tech'].items():
                val = process_value_to_json(value)
                # Extract from corner dict if needed
                if isinstance(val, dict) and 'nom_*' in val:
                    val = val['nom_*']
                config['pdk'][key] = val

        # Map routing configuration (store for round-trip)
        if 'routing' in pdk_toml:
            config['pdk']['routing'] = process_value_to_json(pdk_toml['routing'])

        # Map I/O, SRAM, RCX
        for section in ['io', 'sram', 'rcx']:
            if section in pdk_toml:
                config['pdk'][section] = process_value_to_json(pdk_toml[section])

    # Map silicon configuration
    if 'silicon' in toml_data:
        silicon = toml_data['silicon']

        if 'process' in silicon or 'pad_ring' in silicon:
            config['silicon'] = {}
            if 'process' in silicon:
                config['silicon']['process'] = process_value_to_json(silicon['process'])
            if 'pad_ring' in silicon:
                config['silicon']['pad_ring'] = process_value_to_json(silicon['pad_ring'])

        if 'pads' in silicon:
            if 'chip' not in config:
                config['chip'] = {}
            if 'io' not in config['chip']:
                config['chip']['io'] = {}
            config['chip']['io']['pads'] = process_value_to_json(silicon['pads'])

    # Map synthesis
    if 'synth' in toml_data:
        synth_toml = toml_data['synth']
        config['synth'] = {}

        # Map ABC settings
        if 'abc' in synth_toml:
            config['synth']['abc'] = process_value_to_json(synth_toml['abc'])

        # Map cells with structured format conversion
        if 'cells' in synth_toml:
            cells_toml = synth_toml['cells']
            config['synth']['cells'] = {}

            # Convert structured cells back to ChipFlow format
            for cell_key in ['tiehi', 'tielo', 'buffer', 'min_buf', 'tap', 'endcap']:
                if cell_key in cells_toml:
                    cell = cells_toml[cell_key]
                    if isinstance(cell, dict) and 'name' in cell:
                        # Convert from name/pin structure to ChipFlow format
                        cell_dict = {'name': process_value_to_json(cell['name'])}

                        # Map pin fields
                        if 'pin' in cell:
                            cell_dict['out_port'] = process_value_to_json(cell['pin'])
                        if 'out_pin' in cell:
                            cell_dict['out_port'] = process_value_to_json(cell['out_pin'])
                        if 'in_pin' in cell:
                            cell_dict['in_port'] = process_value_to_json(cell['in_pin'])

                        # Copy other fields
                        for k, v in cell.items():
                            if k not in ['name', 'pin', 'in_pin', 'out_pin']:
                                cell_dict[k] = process_value_to_json(v)

                        config['synth']['cells'][cell_key] = cell_dict
                    else:
                        # Simple value
                        config['synth']['cells'][cell_key] = process_value_to_json(cell)

            # Copy list-based cells
            for cell_key in ['fills', 'decap', 'tristate', 'exclusions', 'dont_use']:
                if cell_key in cells_toml:
                    config['synth']['cells'][cell_key] = process_value_to_json(cells_toml[cell_key])

        # Map other synth sections
        for section in ['map', 'yosys']:
            if section in synth_toml:
                config['synth'][section] = process_value_to_json(synth_toml[section])

    # Map PNR
    if 'pnr' in toml_data:
        config['pnr'] = process_value_to_json(toml_data['pnr'])

    # Map core
    if 'core' in toml_data:
        config['core'] = process_value_to_json(toml_data['core'])

    # Map fill
    if 'fill' in toml_data:
        config['fill'] = process_value_to_json(toml_data['fill'])

    # Map tools
    if 'tools' in toml_data:
        if 'klayout' in toml_data['tools']:
            config['klayout'] = process_value_to_json(toml_data['tools']['klayout'])

    # Map binary paths
    if 'bin' in toml_data:
        config['bin'] = process_value_to_json(toml_data['bin'])

    # Wrap in 'top' for ChipFlow format
    return {'top': config}


# ============================================================================
# LibreLane Format Conversion Functions
# ============================================================================

def chipflow_to_librelane_dict(chipflow_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Convert unified TOML config to LibreLane flat format.

    Args:
        chipflow_data: Unified TOML configuration (may have 'top' wrapper)

    Returns:
        LibreLane-compatible configuration (flat ALL_CAPS dict)
    """
    # Remove 'top' wrapper if present
    if 'top' in chipflow_data:
        chipflow_data = chipflow_data['top']

    librelane = {}

    # Helper to convert corner-unaware to corner-aware
    def to_corner_dict(value, corner="nom_*"):
        if isinstance(value, dict) and any(k.endswith("_*") or "_" in k for k in value.keys()):
            return value  # Already corner-aware
        return {corner: value}

    # Helper to ensure list
    def ensure_list(value):
        if isinstance(value, list):
            return value
        return [value] if value is not None else []

    # Helper to convert cell struct to string (handles unified format)
    def cell_to_string(cell):
        if isinstance(cell, str):
            return cell

        name = cell.get('name', '')
        # Check for unified format fields (pin, in_pin, out_pin)
        in_port = cell.get('in_pin') or cell.get('in_port')
        out_port = cell.get('out_pin') or cell.get('pin') or cell.get('out_port')

        if in_port and out_port:
            return f"{name}/{in_port}/{out_port}"
        elif out_port:
            return f"{name}/{out_port}"
        return name

    # PDK configuration
    if 'pdk' in chipflow_data:
        pdk = chipflow_data['pdk']

        # STD_CELL_LIBRARY
        if 'std_cell_library' in pdk:
            librelane['STD_CELL_LIBRARY'] = pdk['std_cell_library']

        # Power/Ground pins
        if 'power' in pdk:
            power = pdk['power']
            if 'vdd_pin' in power:
                librelane['VDD_PIN'] = power['vdd_pin']
            if 'vdd_voltage' in power:
                librelane['VDD_PIN_VOLTAGE'] = power['vdd_voltage']
            if 'gnd_pin' in power:
                librelane['GND_PIN'] = power['gnd_pin']
            if 'power_pins' in power:
                librelane['SCL_POWER_PINS'] = power['power_pins']
            if 'ground_pins' in power:
                librelane['SCL_GROUND_PINS'] = power['ground_pins']

        # Corners
        if 'corners' in pdk:
            corners = pdk['corners']
            if 'default' in corners:
                librelane['DEFAULT_CORNER'] = corners['default']
            if 'sta_corners' in corners:
                librelane['STA_CORNERS'] = corners['sta_corners']

        # Standard cell library files
        if 'std' in pdk:
            std = pdk['std']

            # Liberty files (already corner-aware in unified format)
            if 'liberty' in std:
                lib_files = std['liberty']
                if isinstance(lib_files, dict) and 'files' in lib_files:
                    lib_files = lib_files['files']
                # Ensure corner-aware
                librelane['LIB'] = to_corner_dict(lib_files)

            # LEF files
            if 'lef' in std:
                librelane['CELL_LEFS'] = ensure_list(std['lef'])

            # GDS files
            if 'gds' in std:
                gds_files = std['gds']
                if isinstance(gds_files, dict) and 'files' in gds_files:
                    gds_files = gds_files['files']
                librelane['CELL_GDS'] = ensure_list(gds_files)

            # Verilog models
            if 'verilog_models' in std:
                librelane['CELL_VERILOG_MODELS'] = ensure_list(std['verilog_models'])

            # SPICE models
            if 'spice_models' in std:
                librelane['CELL_SPICE_MODELS'] = ensure_list(std['spice_models'])

        # Technology files
        if 'tech' in pdk:
            tech = pdk['tech']

            # Tech LEF (already corner-aware in unified format)
            if 'tech_lef' in tech:
                librelane['TECH_LEFS'] = to_corner_dict(tech['tech_lef'])

            # Max fanout
            if 'max_fanout' in tech:
                librelane['MAX_FANOUT_CONSTRAINT'] = tech['max_fanout']

            # Tracks file
            if 'tracks_file' in tech:
                librelane['FP_TRACKS_INFO'] = tech['tracks_file']

            # Max transition
            if 'max_transition' in tech:
                librelane['DEFAULT_MAX_TRAN'] = tech['max_transition']

        # Routing configuration (unified location)
        if 'routing' in pdk:
            routing = pdk['routing']
            if 'min_layer' in routing:
                librelane['RT_MIN_LAYER'] = routing['min_layer']
            if 'max_layer' in routing:
                librelane['RT_MAX_LAYER'] = routing['max_layer']
            if 'clock_min_layer' in routing:
                librelane['RT_CLOCK_MIN_LAYER'] = routing['clock_min_layer']
            if 'signal_wire_rc_layers' in routing:
                librelane['SIGNAL_WIRE_RC_LAYERS'] = routing['signal_wire_rc_layers']
            if 'clock_wire_rc_layers' in routing:
                librelane['CLOCK_WIRE_RC_LAYERS'] = routing['clock_wire_rc_layers']

        # I/O configuration
        if 'io' in pdk:
            io = pdk['io']
            if 'hlayer' in io:
                librelane['FP_IO_HLAYER'] = io['hlayer']
            if 'vlayer' in io:
                librelane['FP_IO_VLAYER'] = io['vlayer']

        # RCX
        if 'rcx' in pdk:
            rcx = pdk['rcx']
            if 'rules_file' in rcx:
                librelane['RCX_RULES'] = rcx['rules_file']

    # Synthesis
    if 'synth' in chipflow_data:
        synth = chipflow_data['synth']

        if 'cells' in synth:
            cells = synth['cells']

            # Fill cells
            if 'fills' in cells:
                librelane['FILL_CELL'] = cells['fills']

            # Decap cells
            if 'decap' in cells:
                librelane['DECAP_CELL'] = cells['decap']

            # Tristate cells
            if 'tristate' in cells:
                librelane['TRISTATE_CELLS'] = cells['tristate']

            # Tie cells (convert from structured format)
            if 'tiehi' in cells:
                librelane['SYNTH_TIEHI_CELL'] = cell_to_string(cells['tiehi'])
            if 'tielo' in cells:
                librelane['SYNTH_TIELO_CELL'] = cell_to_string(cells['tielo'])

            # Buffer cell
            if 'buffer' in cells or 'min_buf' in cells:
                buffer_cell = cells.get('buffer', cells.get('min_buf'))
                librelane['SYNTH_BUFFER_CELL'] = cell_to_string(buffer_cell)

            # Tap cell
            if 'tap' in cells:
                tap = cells['tap']
                if isinstance(tap, dict):
                    if 'name' in tap:
                        librelane['FP_WELLTAP_CELL'] = tap['name']
                    if 'distance' in tap:
                        librelane['FP_TAPCELL_DIST'] = tap['distance']
                else:
                    librelane['FP_WELLTAP_CELL'] = tap

            # Endcap cell
            if 'endcap' in cells:
                endcap = cells['endcap']
                if isinstance(endcap, dict) and 'name' in endcap:
                    librelane['FP_ENDCAP_CELL'] = endcap['name']
                else:
                    librelane['FP_ENDCAP_CELL'] = endcap

            # Exclusions
            if 'dont_use' in cells or 'exclusions' in cells:
                exclusions = cells.get('dont_use', cells.get('exclusions', {}))
                if isinstance(exclusions, dict):
                    if 'dont_use' in exclusions:
                        librelane['SYNTH_EXCLUDED_CELLS'] = exclusions['dont_use']
                    if 'pnr_exclude' in exclusions:
                        librelane['PNR_EXCLUDED_CELLS'] = exclusions['pnr_exclude']
                elif isinstance(exclusions, list):
                    librelane['SYNTH_EXCLUDED_CELLS'] = exclusions

        if 'abc' in synth:
            abc = synth['abc']
            if 'driver_cell' in abc:
                librelane['SYNTH_DRIVING_CELL'] = abc['driver_cell']
            if 'load_in_ff' in abc:
                librelane['OUTPUT_CAP_LOAD'] = str(abc['load_in_ff'])

    # PNR / Routing (fallback to old location if pdk.routing not present)
    if 'pnr' in chipflow_data and 'RT_MIN_LAYER' not in librelane:
        pnr = chipflow_data['pnr']

        if 'min_routing_layer' in pnr:
            librelane['RT_MIN_LAYER'] = pnr['min_routing_layer']
        if 'max_routing_layer' in pnr:
            librelane['RT_MAX_LAYER'] = pnr['max_routing_layer']
        if 'min_clk_routing_layer' in pnr:
            librelane['RT_CLOCK_MIN_LAYER'] = pnr['min_clk_routing_layer']

        if 'placer' in pnr and 'io' in pnr['placer'] and 'FP_IO_HLAYER' not in librelane:
            io = pnr['placer']['io']
            if 'hlayer' in io:
                librelane['FP_IO_HLAYER'] = io['hlayer']
            if 'vlayer' in io:
                librelane['FP_IO_VLAYER'] = io['vlayer']

    # Tools
    if 'tools' in chipflow_data:
        tools = chipflow_data['tools']
        if 'magic' in tools and 'streamout_tool' in tools['magic']:
            librelane['PRIMARY_GDSII_STREAMOUT_TOOL'] = tools['magic']['streamout_tool']

    return librelane


def toml_to_librelane_dict(toml_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Extract LibreLane configuration from TOML.

    If TOML has a [librelane] section, use that directly.
    Otherwise, convert from ChipFlow section.

    Args:
        toml_data: TOML process configuration

    Returns:
        LibreLane-compatible configuration dict
    """
    # If there's a dedicated librelane section, use it
    if 'librelane' in toml_data:
        return dict(toml_data['librelane'])

    # Otherwise, convert from ChipFlow sections
    chipflow_sections = {k: v for k, v in toml_data.items() if k not in ['meta', 'substitutions']}
    return chipflow_to_librelane_dict(chipflow_sections)


def add_librelane_section_to_toml(toml_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Add LibreLane section to existing TOML data.

    Converts ChipFlow sections to LibreLane format and adds as [librelane] section.

    Args:
        toml_data: TOML with ChipFlow sections

    Returns:
        TOML with both ChipFlow and LibreLane sections
    """
    if 'librelane' in toml_data:
        return toml_data  # Already has LibreLane section

    # Convert ChipFlow sections to LibreLane format
    chipflow_sections = {k: v for k, v in toml_data.items() if k not in ['meta', 'substitutions']}
    librelane_config = chipflow_to_librelane_dict(chipflow_sections)

    # Add to TOML
    toml_with_librelane = dict(toml_data)
    toml_with_librelane['librelane'] = librelane_config

    return toml_with_librelane


def round_trip_test(json_file: Path) -> bool:
    """
    Test round-trip conversion: JSON -> TOML -> JSON

    Returns True if round-trip preserves data (allowing for structural reorganization).
    """
    print(f"\n{'='*60}")
    print(f"Round-trip test: {json_file.name}")
    print(f"{'='*60}\n")

    # Load original JSON
    print("1. Loading original JSON...")
    with open(json_file, 'r') as f:
        original_json = json.load(f)
    print(f"   ✓ Loaded {len(json.dumps(original_json))} bytes")

    # Convert to TOML
    print("\n2. Converting JSON → TOML...")
    process = json_file.stem.split('_')[0] if '_' in json_file.stem else json_file.stem
    variant = '_'.join(json_file.stem.split('_')[1:]) if '_' in json_file.stem else 'default'
    toml_data = json_to_toml(original_json, process, variant)
    print(f"   ✓ Converted to TOML format")
    print(f"   Sections: {', '.join(toml_data.keys())}")

    # Convert back to JSON
    print("\n3. Converting TOML → JSON...")
    converted_json = toml_to_json(toml_data)
    print(f"   ✓ Converted back to JSON")
    print(f"   Size: {len(json.dumps(converted_json))} bytes")

    # Compare structures
    print("\n4. Comparing structures...")
    original_top = original_json.get('top', original_json)
    converted_top = converted_json.get('top', converted_json)

    def compare_dicts(d1, d2, path=""):
        """Recursively compare dictionaries."""
        differences = []

        # Check keys in d1
        for key in d1:
            if key not in d2:
                differences.append(f"  Missing in converted: {path}.{key}")
            elif type(d1[key]) != type(d2[key]):
                differences.append(f"  Type mismatch at {path}.{key}: {type(d1[key])} vs {type(d2[key])}")
            elif isinstance(d1[key], dict):
                differences.extend(compare_dicts(d1[key], d2[key], f"{path}.{key}"))

        # Check keys in d2 not in d1
        for key in d2:
            if key not in d1:
                differences.append(f"  Extra in converted: {path}.{key}")

        return differences

    differences = compare_dicts(original_top, converted_top)

    if differences:
        print("   ⚠ Structural differences detected:")
        for diff in differences[:10]:  # Show first 10
            print(diff)
        if len(differences) > 10:
            print(f"   ... and {len(differences) - 10} more")
        return False
    else:
        print("   ✓ Structures match!")
        return True


def round_trip_test_cfgfolder(json_file: Path, process: str = None, variant: str = None) -> bool:
    """
    Test round-trip conversion: CfgFolder → TOML → CfgFolder

    Args:
        json_file: Path to JSON config file to load into CfgFolder
        process: Process name (auto-detected from filename if not provided)
        variant: Variant name (auto-detected from filename if not provided)

    Returns:
        True if round-trip preserves data
    """
    if not CFGFOLDER_AVAILABLE:
        print("Error: CfgFolder not available. Cannot run CfgFolder round-trip test.")
        return False

    print(f"\n{'='*60}")
    print(f"CfgFolder Round-trip test: {json_file.name}")
    print(f"{'='*60}\n")

    # Auto-detect process and variant from filename
    if process is None:
        process = json_file.stem.split('_')[0] if '_' in json_file.stem else json_file.stem
    if variant is None:
        variant = '_'.join(json_file.stem.split('_')[1:]) if '_' in json_file.stem else 'default'

    # 1. Load JSON into CfgFolder
    print("1. Loading JSON into CfgFolder...")
    original_cfg = BuilderConfig()

    # Load JSON and handle 'top' wrapper
    with open(json_file, 'r') as f:
        json_data = json.load(f)

    # If JSON has 'top' wrapper, load its contents
    if 'top' in json_data:
        json_data = json_data['top']

    original_cfg.load(json_data)
    print(f"   ✓ Loaded into CfgFolder")

    # Extract raw data to see what we're working with
    original_raw = extract_cfgfolder_raw(original_cfg)
    print(f"   Keys: {', '.join(original_raw.keys())}")

    # 2. Convert CfgFolder → TOML
    print("\n2. Converting CfgFolder → TOML...")
    toml_data = cfgfolder_to_toml(original_cfg, process, variant)
    print(f"   ✓ Converted to TOML format")
    print(f"   Sections: {', '.join(toml_data.keys())}")

    # 3. Convert TOML → CfgFolder
    print("\n3. Converting TOML → CfgFolder...")
    converted_cfg = toml_to_cfgfolder(toml_data)
    print(f"   ✓ Converted back to CfgFolder")

    # 4. Compare CfgFolder structures
    print("\n4. Comparing CfgFolder structures...")
    converted_raw = extract_cfgfolder_raw(converted_cfg)

    def compare_dicts(d1, d2, path=""):
        """Recursively compare dictionaries."""
        differences = []

        # Check keys in d1
        for key in d1:
            if key.startswith('_'):
                continue  # Skip private keys
            if key not in d2:
                differences.append(f"  Missing in converted: {path}.{key}")
            elif type(d1[key]) != type(d2[key]):
                differences.append(f"  Type mismatch at {path}.{key}: {type(d1[key])} vs {type(d2[key])}")
            elif isinstance(d1[key], dict):
                differences.extend(compare_dicts(d1[key], d2[key], f"{path}.{key}"))
            elif isinstance(d1[key], list):
                if len(d1[key]) != len(d2[key]):
                    differences.append(f"  List length mismatch at {path}.{key}: {len(d1[key])} vs {len(d2[key])}")
            elif d1[key] != d2[key]:
                differences.append(f"  Value mismatch at {path}.{key}: {d1[key]} vs {d2[key]}")

        # Check keys in d2 not in d1
        for key in d2:
            if key.startswith('_'):
                continue
            if key not in d1:
                differences.append(f"  Extra in converted: {path}.{key}")

        return differences

    differences = compare_dicts(original_raw, converted_raw)

    if differences:
        print("   ⚠ Differences detected:")
        for diff in differences[:20]:  # Show first 20
            print(diff)
        if len(differences) > 20:
            print(f"   ... and {len(differences) - 20} more")
        return False
    else:
        print("   ✓ CfgFolder structures match!")
        return True


def main():
    parser = argparse.ArgumentParser(description='Convert ChipFlow configs between JSON and TOML formats')
    subparsers = parser.add_subparsers(dest='command', help='Command to execute')

    # JSON to TOML
    json2toml_parser = subparsers.add_parser('json2toml', help='Convert JSON to TOML')
    json2toml_parser.add_argument('input', type=Path, help='Input JSON file')
    json2toml_parser.add_argument('output', type=Path, help='Output TOML file')
    json2toml_parser.add_argument('--process', required=True, help='Process name (e.g., sky130)')
    json2toml_parser.add_argument('--variant', required=True, help='Variant name (e.g., caravel)')
    json2toml_parser.add_argument('--description', default='', help='Description')

    # TOML to JSON
    toml2json_parser = subparsers.add_parser('toml2json', help='Convert TOML to JSON')
    toml2json_parser.add_argument('input', type=Path, help='Input TOML file')
    toml2json_parser.add_argument('output', type=Path, help='Output JSON file')

    # Round-trip test (JSON)
    test_parser = subparsers.add_parser('test', help='Round-trip conversion test (JSON)')
    test_parser.add_argument('input', type=Path, help='Input JSON file')

    # Round-trip test (CfgFolder)
    test_cfg_parser = subparsers.add_parser('test-cfg', help='Round-trip conversion test (CfgFolder)')
    test_cfg_parser.add_argument('input', type=Path, help='Input JSON file to load into CfgFolder')
    test_cfg_parser.add_argument('--process', help='Process name (auto-detected if not provided)')
    test_cfg_parser.add_argument('--variant', help='Variant name (auto-detected if not provided)')

    args = parser.parse_args()

    if args.command == 'json2toml':
        # Load JSON
        with open(args.input, 'r') as f:
            json_data = json.load(f)

        # Convert to TOML
        toml_data = json_to_toml(json_data, args.process, args.variant, args.description)

        # Write TOML
        with open(args.output, 'wb') as f:
            toml_writer.dump(toml_data, f)

        print(f"✓ Converted {args.input} → {args.output}")

    elif args.command == 'toml2json':
        # Load TOML
        with open(args.input, 'rb') as f:
            toml_data = tomllib.load(f)

        # Convert to JSON
        json_data = toml_to_json(toml_data)

        # Write JSON
        with open(args.output, 'w') as f:
            json.dump(json_data, f, indent=2)

        print(f"✓ Converted {args.input} → {args.output}")

    elif args.command == 'test':
        success = round_trip_test(args.input)
        sys.exit(0 if success else 1)

    elif args.command == 'test-cfg':
        success = round_trip_test_cfgfolder(
            args.input,
            process=getattr(args, 'process', None),
            variant=getattr(args, 'variant', None)
        )
        sys.exit(0 if success else 1)

    else:
        parser.print_help()
        sys.exit(1)


if __name__ == '__main__':
    main()
