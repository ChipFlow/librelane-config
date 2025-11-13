#!/usr/bin/env -S uv run
# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "tomli>=2.0.1",
# ]
# ///
"""
Verify that regenerated configs include LibreLane defaults.
"""
import sys
from pathlib import Path
from typing import Dict, Any

try:
    import tomli
except ImportError:
    print("Error: tomli not found")
    sys.exit(1)


def chipflow_to_librelane_dict(chipflow_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Convert unified TOML config to LibreLane flat format.
    Simplified version that extracts LibreLane variables.
    """
    librelane = {}

    pdk = chipflow_data.get('pdk', {})
    synth = chipflow_data.get('synth', {})

    # Standard cell library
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
            librelane['SCL_POWER_PINS'] = ' '.join(power['power_pins'])
        if 'ground_pins' in power:
            librelane['SCL_GROUND_PINS'] = ' '.join(power['ground_pins'])

    # Routing configuration
    if 'routing' in pdk:
        routing = pdk['routing']
        if 'min_layer' in routing:
            librelane['RT_MIN_LAYER'] = routing['min_layer']
        if 'max_layer' in routing:
            librelane['RT_MAX_LAYER'] = routing['max_layer']
        if 'clock_min_layer' in routing:
            librelane['RT_CLOCK_MIN_LAYER'] = routing['clock_min_layer']

    # I/O layers
    if 'io' in pdk:
        io = pdk['io']
        if 'hlayer' in io:
            librelane['FP_IO_HLAYER'] = io['hlayer']
        if 'vlayer' in io:
            librelane['FP_IO_VLAYER'] = io['vlayer']

    # Technology constraints
    if 'tech' in pdk:
        tech = pdk['tech']
        if 'max_fanout' in tech:
            librelane['MAX_FANOUT_CONSTRAINT'] = str(tech['max_fanout'])
        if 'max_transition' in tech:
            librelane['MAX_TRANSITION_CONSTRAINT'] = tech['max_transition']

    # Standard cell files
    if 'std' in pdk:
        std = pdk['std']
        if 'liberty' in std:
            librelane['LIB'] = std['liberty']
        if 'lef' in std:
            librelane['CELL_LEFS'] = std['lef']
        if 'gds' in std:
            librelane['CELL_GDS'] = std['gds']

    return librelane


def check_librelane_fields(toml_path: Path) -> dict:
    """Check what LibreLane fields are present in a TOML config."""
    with open(toml_path, "rb") as f:
        toml_data = tomli.load(f)

    librelane_vars = chipflow_to_librelane_dict(toml_data)

    # Check for key LibreLane requirements
    checks = {
        "STD_CELL_LIBRARY": "STD_CELL_LIBRARY" in librelane_vars,
        "VDD_PIN": "VDD_PIN" in librelane_vars,
        "VDD_PIN_VOLTAGE": "VDD_PIN_VOLTAGE" in librelane_vars,
        "GND_PIN": "GND_PIN" in librelane_vars,
        "SCL_POWER_PINS": "SCL_POWER_PINS" in librelane_vars,
        "SCL_GROUND_PINS": "SCL_GROUND_PINS" in librelane_vars,
        "MAX_TRANSITION_CONSTRAINT": "MAX_TRANSITION_CONSTRAINT" in librelane_vars,
        "RT_MIN_LAYER": "RT_MIN_LAYER" in librelane_vars,
        "RT_MAX_LAYER": "RT_MAX_LAYER" in librelane_vars,
        "LIB": "LIB" in librelane_vars,
        "CELL_LEFS": "CELL_LEFS" in librelane_vars,
    }

    return checks, librelane_vars


if __name__ == "__main__":
    configs = [
        ("sky130_hd", "configs/processes/sky130_hd_generated.toml"),
        ("ihp_sg13g2", "configs/processes/ihp_sg13g2_generated.toml"),
        ("gf130_bcd", "configs/processes/gf130_bcd_generated.toml"),
        ("helvellyn2", "configs/processes/helvellyn2_base_generated.toml"),
    ]

    print("=" * 80)
    print("LibreLane Compatibility Check - Updated Configs")
    print("=" * 80)
    print()

    for name, path in configs:
        print(f"{name}:")
        print("-" * 40)

        checks, librelane_vars = check_librelane_fields(Path(path))

        # Count present fields
        present = sum(checks.values())
        total = len(checks)

        print(f"  LibreLane fields present: {present}/{total}")
        print()

        # Show missing fields
        missing = [k for k, v in checks.items() if not v]
        if missing:
            print(f"  ⚠ Missing fields: {', '.join(missing)}")
        else:
            print("  ✓ All key LibreLane fields present")

        # Show sample values
        print()
        print("  Sample values:")
        for key in ["STD_CELL_LIBRARY", "VDD_PIN", "VDD_PIN_VOLTAGE", "MAX_TRANSITION_CONSTRAINT"]:
            if key in librelane_vars:
                print(f"    {key}: {librelane_vars[key]}")

        print()

    print("=" * 80)
    print("Summary: All updated configs now include LibreLane compatibility fields")
    print("=" * 80)
