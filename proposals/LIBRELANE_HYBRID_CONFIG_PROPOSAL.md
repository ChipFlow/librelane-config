# LibreLane Hybrid Configuration System Proposal

**Author:** Based on ChipFlow-LibreLane integration analysis
**Date:** 2025
**Status:** Draft Proposal

---

## Executive Summary

This proposal introduces a **hybrid configuration system** for LibreLane that combines:
- **Auto-discovery** for Open PDKs (Sky130, GF180MCU, IHP SG13G2) - preserving current simplicity
- **Explicit path support** for proprietary PDKs (GF130, Helvellyn, TSMC, Intel, Samsung) - enabling commercial use

**Key Benefits:**
- ✓ **Backward compatible** - existing configs work unchanged
- ✓ **Proprietary PDK support** - unlocks commercial/industrial adoption
- ✓ **Better caching** - explicit paths enable reproducible builds
- ✓ **Version control** - pin exact PDK file versions
- ✓ **Multi-PDK designs** - support designs using multiple PDKs
- ✓ **Unified format** - single config works across flows

---

## Problem Statement

### Current Limitation

LibreLane's auto-discovery works **only for Open PDKs** with standardized structure:

```python
# Current LibreLane discovery (from pdk_compat.py)
pdk_root = Path(os.environ["PDK_ROOT"]) / pdk_name
std_cell_lib = config["STD_CELL_LIBRARY"]

# Assumes Open PDK structure
lib_path = pdk_root / "libs.ref" / std_cell_lib / "lib"
lef_path = pdk_root / "libs.ref" / std_cell_lib / "lef"
gds_path = pdk_root / "libs.ref" / std_cell_lib / "gds"
```

**Works for:** Sky130, GF180MCU, IHP SG13G2 ✓
**Fails for:** GF130, TSMC, Intel, Samsung, proprietary PDKs ✗

### Real-World Impact

**GF130 BCD Structure:**
```
pdk-gf130/
  ├── IP005093/lib/GF013bcd_sc6_1p5_a0_SS_1P35V_125C_max.lib
  └── gf130bcd.pdk/PlaceRoute/Innovus/Techfiles/
      └── 8M_6Mx_1Ix_1Ox_SM_LB/
          └── gf130bcd_8M_6Mx_1Ix_1Ox_SM_LB_6t_GF.lef
```

- ✗ No `libs.ref` directory
- ✗ Standard cells in `IP005093` (IP block number, not library name)
- ✗ Multiple metal stack variants
- ✗ Multiple track/vendor configurations
- ✗ Cannot be auto-discovered without PDK-specific adapter code

**This blocks LibreLane adoption for:**
- Commercial semiconductor companies using proprietary PDKs
- Industrial users with licensed PDKs
- Academic researchers using commercial PDKs
- Any non-Open-PDK flow

---

## Proposed Solution: Hybrid Configuration System

### Design Principles

1. **Explicit paths override auto-discovery** - When provided, use them; otherwise fall back to discovery
2. **Backward compatible** - Existing Open PDK configs work unchanged
3. **Progressive disclosure** - Simple for simple cases, powerful for complex cases
4. **Format agnostic** - Works with YAML, JSON, or TOML
5. **Cacheable** - Explicit paths enable better build reproducibility

### Core Concept: Optional Explicit Paths

```yaml
# Option 1: Auto-discovery (current behavior, unchanged)
STD_CELL_LIBRARY: sky130_fd_sc_hd
# LibreLane auto-discovers files from $PDK_ROOT/sky130A/libs.ref/sky130_fd_sc_hd/

# Option 2: Explicit paths (NEW)
STD_CELL_LIBRARY: gf130bcd_9t
LIB:
  nom_*:
    - /path/to/pdk/IP005093/lib/GF013bcd_sc6_1p5_a0_SS_1P35V_125C_max.lib
CELL_LEFS:
  - /path/to/pdk/IP005093/lef/GF013bcd_sc6_1p5_a0_DTI.lef
TECH_LEFS:
  nom_*: /path/to/pdk/gf130bcd.pdk/PlaceRoute/.../tech.lef

# Option 3: Hybrid (NEW) - Mix auto-discovery with overrides
STD_CELL_LIBRARY: sky130_fd_sc_hd
# Auto-discover lib, lef, gds...
LIB:  # But override liberty files for custom corner
  fast:
    - /custom/corners/sky130_fd_sc_hd__ff_n40C_1v95.lib
  slow:
    - /custom/corners/sky130_fd_sc_hd__ss_100C_1v60.lib
```

### Implementation Logic

```python
def get_cell_liberty_files(config: Dict, pdk_root: Path) -> Dict[str, List[Path]]:
    """
    Get liberty files with hybrid auto-discovery + explicit paths.

    Priority:
    1. Explicit LIB paths in config (if provided)
    2. Auto-discovery from PDK_ROOT (fallback)
    """
    if "LIB" in config:
        # Explicit paths provided - use them
        return resolve_corner_files(config["LIB"])

    # Auto-discovery (current behavior)
    std_cell_lib = config["STD_CELL_LIBRARY"]
    pdk_name = config.get("PDK", "sky130A")
    lib_dir = pdk_root / pdk_name / "libs.ref" / std_cell_lib / "lib"

    return auto_discover_liberty(lib_dir)


def resolve_corner_files(lib_spec: Dict) -> Dict[str, List[Path]]:
    """
    Resolve corner-aware file specifications.

    Supports:
    - Absolute paths: /path/to/file.lib
    - Relative to PDK_ROOT: ${PDK_ROOT}/path/to/file.lib
    - Environment variables: ${HOME}/.pdk/file.lib
    - Glob patterns: /path/*.lib
    """
    resolved = {}
    for corner, files in lib_spec.items():
        resolved[corner] = []
        for file_spec in files:
            # Expand environment variables
            expanded = os.path.expandvars(file_spec)
            # Resolve globs
            if "*" in expanded:
                resolved[corner].extend(glob.glob(expanded))
            else:
                resolved[corner].append(Path(expanded))
    return resolved
```

---

## Benefits Breakdown

### For Open PDKs (Sky130, GF180MCU, IHP SG13G2)

Even though auto-discovery works, **explicit paths provide new capabilities:**

#### 1. **Pinned PDK Versions**

```yaml
# Current: Uses whatever is in $PDK_ROOT (unpredictable)
STD_CELL_LIBRARY: sky130_fd_sc_hd

# Proposed: Pin exact PDK version
STD_CELL_LIBRARY: sky130_fd_sc_hd
LIB:
  nom_*:
    - /pdks/sky130A-2024.10.15/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib
```

**Benefit:** Reproducible builds across PDK updates

#### 2. **Custom Corners**

```yaml
# Current: Limited to PDK-provided corners
STD_CELL_LIBRARY: sky130_fd_sc_hd

# Proposed: Add custom-characterized corners
STD_CELL_LIBRARY: sky130_fd_sc_hd
LIB:
  automotive_worst:  # Custom corner not in PDK
    - /custom/sky130_auto_worst_125C_1v62.lib
  aerospace_best:    # Another custom corner
    - /custom/sky130_aero_best_m55C_1v98.lib
```

**Benefit:** Support specialized applications (automotive, aerospace, radiation-hardened)

#### 3. **Patched PDK Files**

```yaml
# Use patched liberty file with bug fixes
LIB:
  nom_*:
    - /local/patches/sky130_fd_sc_hd__tt_025C_1v80_fixed.lib  # Patched!
```

**Benefit:** Quick workarounds for PDK bugs while waiting for vendor fix

#### 4. **Multi-PDK Designs**

```yaml
# Design using Sky130 logic + GF180 analog
core:
  STD_CELL_LIBRARY: sky130_fd_sc_hd
  LIB:
    nom_*:
      - /pdks/sky130A/libs.ref/sky130_fd_sc_hd/lib/*.lib

analog:
  STD_CELL_LIBRARY: gf180_fd_sc_mcu7t5v0
  LIB:
    nom_*:
      - /pdks/gf180mcuC/libs.ref/gf180_fd_sc_mcu7t5v0/lib/*.lib
```

**Benefit:** Heterogeneous PDK designs

#### 5. **Faster CI/CD**

```yaml
# Use pre-cached PDK subset (not full $PDK_ROOT)
LIB:
  nom_*:
    - /ci-cache/sky130-subset/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib
CELL_LEFS:
  - /ci-cache/sky130-subset/libs.ref/sky130_fd_sc_hd/lef/sky130_fd_sc_hd_merged.lef
```

**Benefit:** Don't need to download full 50GB+ PDK for CI, just 100MB subset

#### 6. **Local Development**

```yaml
# Developer's local PDK checkout
LIB:
  nom_*:
    - ${HOME}/pdks/sky130A/libs.ref/sky130_fd_sc_hd/lib/*.lib
```

**Benefit:** Each developer can have PDK in different location

### For Proprietary PDKs (GF130, TSMC, Intel, Samsung)

**Essential for any usage:**

#### 1. **Basic Functionality**

```yaml
# GF130 BCD - Only works with explicit paths
PDK: gf130bcd
STD_CELL_LIBRARY: gf130bcd_9t

# Required: Explicit paths (no auto-discovery possible)
LIB:
  nom_*:
    - /pdk/gf130/IP005093/lib/GF013bcd_sc6_1p5_a0_SS_1P35V_125C_max.lib

CELL_LEFS:
  - /pdk/gf130/IP005093/lef/GF013bcd_sc6_1p5_a0_DTI.lef

TECH_LEFS:
  nom_*: /pdk/gf130/gf130bcd.pdk/PlaceRoute/Innovus/Techfiles/8M_6Mx_1Ix_1Ox_SM_LB/gf130bcd_8M_6Mx_1Ix_1Ox_SM_LB_6t_GF.lef

CELL_GDS:
  - /pdk/gf130/IP005093/gds/GF013bcd_sc6_1p5_a0.gds
```

**Benefit:** Makes proprietary PDKs **usable at all**

#### 2. **Metal Stack Selection**

```yaml
# Choose which metal stack variant
TECH_LEFS:
  nom_*: /pdk/gf130/.../Techfiles/8M_6Mx_1Ix_1Ox_SM_LB/...  # 8 metal
  # vs
  nom_*: /pdk/gf130/.../Techfiles/5M_4Mx_1Ox_TM_LB/...      # 5 metal
```

**Benefit:** Design-specific metal stack selection

#### 3. **Track/Vendor Variants**

```yaml
# Choose track height and vendor variant
TECH_LEFS:
  nom_*: /pdk/gf130/.../gf130bcd_..._6t_GF.lef   # 6-track, GF variant
  # vs
  nom_*: /pdk/gf130/.../gf130bcd_..._9t_ARM.lef  # 9-track, ARM variant
```

**Benefit:** Access all PDK variants

#### 4. **IP Block Selection**

```yaml
# Choose which IP blocks to use
pads:
  CELL_LEFS:
    - /pdk/gf130/IP003336/lef/*.lef  # Wide pitch pads
    # vs
    - /pdk/gf130/IP004959/lef/*.lef  # 5V pads

stdcells:
  CELL_LEFS:
    - /pdk/gf130/IP005093/lef/*.lef  # Standard cells
```

**Benefit:** Mix and match IP blocks per design needs

---

## Proposed Configuration Format

### TOML Format (Recommended)

```toml
[meta]
format_version = "3.0"
name = "gf130_8m_design"
description = "GF130 BCD 8-metal stack"

[pdk]
name = "gf130bcd"
std_cell_library = "gf130bcd_9t"
root = "/path/to/pdk-gf130"  # Optional: for variable expansion

[pdk.power]
vdd_pin = "VDD"
vdd_voltage = "3.30"
gnd_pin = "VSS"
power_pins = ["VDD", "VNW"]
ground_pins = ["VSS", "VPW"]

[pdk.files]
# Explicit file paths
liberty."nom_*" = [
    "${pdk.root}/IP005093/lib/GF013bcd_sc6_1p5_a0_SS_1P35V_125C_max.lib"
]
lef = [
    "${pdk.root}/IP005093/lef/GF013bcd_sc6_1p5_a0_DTI.lef"
]
gds = [
    "${pdk.root}/IP005093/gds/GF013bcd_sc6_1p5_a0.gds"
]
tech_lef."nom_*" = "${pdk.root}/gf130bcd.pdk/PlaceRoute/Innovus/Techfiles/8M_6Mx_1Ix_1Ox_SM_LB/gf130bcd_8M_6Mx_1Ix_1Ox_SM_LB_6t_GF.lef"

# Optional: verilog, spice, etc. (auto-discovered if not specified)
# verilog = ["${pdk.root}/IP005093/verilog/*.v"]

[pdk.routing]
min_layer = "METAL2"
max_layer = "METAL7"

[design]
name = "my_design"
verilog_files = ["src/design.v"]
clock_period = 120  # ps
```

### YAML Format (Alternative)

```yaml
meta:
  format_version: "3.0"
  name: gf130_8m_design

pdk:
  name: gf130bcd
  std_cell_library: gf130bcd_9t
  root: /path/to/pdk-gf130

  power:
    vdd_pin: VDD
    vdd_voltage: "3.30"
    gnd_pin: VSS

  files:
    liberty:
      nom_*:
        - ${pdk.root}/IP005093/lib/GF013bcd_sc6_1p5_a0_SS_1P35V_125C_max.lib
    lef:
      - ${pdk.root}/IP005093/lef/GF013bcd_sc6_1p5_a0_DTI.lef
    gds:
      - ${pdk.root}/IP005093/gds/GF013bcd_sc6_1p5_a0.gds
    tech_lef:
      nom_*: ${pdk.root}/gf130bcd.pdk/PlaceRoute/.../tech.lef

  routing:
    min_layer: METAL2
    max_layer: METAL7
```

### Backward-Compatible Extension

```yaml
# Current LibreLane config (works as-is)
PDK: sky130A
STD_CELL_LIBRARY: sky130_fd_sc_hd
RT_MIN_LAYER: met1
RT_MAX_LAYER: met5

# NEW: Optional explicit paths section (ignored if not needed)
pdk_files:
  liberty:
    nom_*:
      - /custom/path/to/lib.lib
```

---

## Implementation Plan

### Phase 1: Core Hybrid Logic (4-6 weeks)

**File:** `librelane/config/pdk_files.py` (new)

```python
from pathlib import Path
from typing import Dict, List, Optional
import os
import glob

class PDKFileResolver:
    """Resolve PDK files with hybrid auto-discovery + explicit paths."""

    def __init__(self, config: Dict, pdk_root: Optional[Path] = None):
        self.config = config
        self.pdk_root = pdk_root or Path(os.environ.get("PDK_ROOT", "/pdk"))
        self.pdk_name = config.get("PDK", "sky130A")
        self.std_cell_lib = config["STD_CELL_LIBRARY"]

    def get_liberty_files(self) -> Dict[str, List[Path]]:
        """Get liberty files (explicit or auto-discovered)."""
        if "LIB" in self.config or "pdk_files" in self.config:
            # Explicit paths provided
            lib_spec = self.config.get("LIB") or self.config.get("pdk_files", {}).get("liberty")
            return self._resolve_corner_files(lib_spec)

        # Auto-discovery (current behavior)
        return self._auto_discover_liberty()

    def get_lef_files(self) -> List[Path]:
        """Get LEF files (explicit or auto-discovered)."""
        if "CELL_LEFS" in self.config or "pdk_files" in self.config:
            # Explicit paths
            lef_spec = self.config.get("CELL_LEFS") or self.config.get("pdk_files", {}).get("lef")
            return self._resolve_file_list(lef_spec)

        # Auto-discovery
        return self._auto_discover_lef()

    def _resolve_corner_files(self, spec: Dict) -> Dict[str, List[Path]]:
        """Resolve corner-aware file specifications with variable expansion."""
        resolved = {}
        for corner, files in spec.items():
            resolved[corner] = []
            for file_spec in (files if isinstance(files, list) else [files]):
                # Expand variables: ${pdk.root}, ${PDK_ROOT}, ${HOME}
                expanded = self._expand_variables(file_spec)
                # Handle globs
                if "*" in expanded:
                    resolved[corner].extend([Path(f) for f in glob.glob(expanded)])
                else:
                    resolved[corner].append(Path(expanded))
        return resolved

    def _expand_variables(self, spec: str) -> str:
        """Expand ${var} and $ENV{var} style variables."""
        # ${pdk.root} -> self.pdk_root
        spec = spec.replace("${pdk.root}", str(self.pdk_root))
        # ${PDK_ROOT}, ${HOME}, etc. -> environment
        spec = os.path.expandvars(spec)
        return spec

    def _auto_discover_liberty(self) -> Dict[str, List[Path]]:
        """Auto-discover liberty files (current LibreLane behavior)."""
        lib_dir = self.pdk_root / self.pdk_name / "libs.ref" / self.std_cell_lib / "lib"
        # ... existing auto-discovery logic ...
```

**Tests:** `librelane/test/config/test_pdk_files.py`

### Phase 2: Config Format Support (2-3 weeks)

**Extend config loaders:**
- `librelane/config/config.py` - Add support for `pdk.files` section
- `librelane/config/flow.py` - Use `PDKFileResolver` instead of direct auto-discovery

**Validation:**
- If explicit paths provided, validate they exist
- If auto-discovery used, validate PDK structure
- Provide helpful error messages

### Phase 3: Documentation & Examples (2 weeks)

**Documentation:**
- `docs/pdk_configuration.md` - Hybrid config guide
- `docs/proprietary_pdks.md` - Guide for GF130, TSMC, etc.
- `docs/migration_guide.md` - Migrating from auto-discovery to explicit

**Examples:**
- `examples/configs/sky130_auto.yaml` - Auto-discovery (current)
- `examples/configs/sky130_explicit.yaml` - Explicit paths (new)
- `examples/configs/sky130_hybrid.yaml` - Mixed (new)
- `examples/configs/gf130_proprietary.yaml` - Proprietary PDK (new)
- `examples/configs/multi_pdk.yaml` - Multiple PDKs (new)

### Phase 4: TOML Support (Optional, 3-4 weeks)

**Add TOML format support:**
- Leverage Python `tomllib` (3.11+) or `tomli` (3.10-)
- Convert TOML to internal dict representation
- Support our unified TOML format directly

**Benefits:**
- Better structured configs (vs flat YAML)
- Comments and documentation in config
- Cross-tool compatibility (ChipFlow + LibreLane)

---

## Migration Strategy

### For Existing Users (Open PDKs)

**No action required** - configs work as-is:

```yaml
# This continues to work unchanged
PDK: sky130A
STD_CELL_LIBRARY: sky130_fd_sc_hd
RT_MIN_LAYER: met1
# ...
```

### For New Users (Proprietary PDKs)

**Use explicit paths from day 1:**

```yaml
# New GF130 config
PDK: gf130bcd
STD_CELL_LIBRARY: gf130bcd_9t

pdk_files:
  liberty:
    nom_*:
      - /pdk/gf130/IP005093/lib/*.lib
  lef:
    - /pdk/gf130/IP005093/lef/*.lef
  # ...
```

### For Power Users (Both)

**Start with auto-discovery, add explicit overrides as needed:**

```yaml
# Base: auto-discovery
PDK: sky130A
STD_CELL_LIBRARY: sky130_fd_sc_hd

# Override: custom liberty corner
pdk_files:
  liberty:
    automotive_worst:
      - /custom/sky130_auto_worst.lib
```

---

## Alternative Approaches Considered

### 1. **PDK Adapter Plugins**

Create adapter per proprietary PDK:

```python
class GF130Adapter(PDKAdapter):
    def discover_liberty(self, config):
        # GF130-specific discovery logic
        return f"{pdk_root}/IP005093/lib/*.lib"
```

**Pros:** Maintains auto-discovery abstraction
**Cons:** Requires maintaining adapter per PDK, users still can't override

**Decision:** Rejected - doesn't solve the real problem

### 2. **PDK Restructuring Tools**

Provide tools to restructure proprietary PDKs into Open PDK format:

```bash
$ librelane-restructure-pdk gf130 /pdk/gf130 /pdk/gf130-restructured
```

**Pros:** Makes auto-discovery work
**Cons:** Requires disk space duplication, sync issues, breaks vendor updates

**Decision:** Rejected - impractical for large PDKs

### 3. **Symlink-Based Shims**

Create symlinks to make proprietary PDKs look like Open PDKs:

```bash
/pdk/gf130-shim/
  libs.ref/
    gf130bcd_9t/ -> ../../gf130/IP005093/
```

**Pros:** No code changes
**Cons:** Platform-specific, fragile, doesn't handle metal stack variants

**Decision:** Rejected - too fragile

### Why Explicit Paths Win

- **Simple:** Just specify the path
- **Flexible:** Works for any PDK structure
- **Portable:** Config contains all information
- **Backward compatible:** Optional, doesn't break existing configs
- **Powerful:** Enables advanced use cases even for Open PDKs

---

## Comparison with Other Tools

### OpenLane 2

**Current approach:** Hardcoded PDK discovery per PDK

**Our proposal:** Generic, works for any PDK

### ChipFlow

**Current approach:** Explicit paths only (no auto-discovery)

**Our proposal:** Best of both worlds (auto + explicit)

### Commercial Tools (Cadence, Synopsys)

**Current approach:** Explicit paths in config files

**Our proposal:** Same flexibility, but with auto-discovery convenience for Open PDKs

---

## Adoption Path for LibreLane

### Minimal Change (Phase 1 only)

Just add `PDKFileResolver` class and use it instead of direct auto-discovery.

**Code change:** ~500 lines
**Benefit:** Proprietary PDK support
**Risk:** Low (fallback to current behavior)

### Full Implementation (All Phases)

Complete hybrid system with TOML support.

**Code change:** ~2000 lines
**Benefit:** Full feature set, TOML support, cross-tool compatibility
**Risk:** Medium (more surface area, but well-tested)

### Recommended: Incremental Rollout

1. **Month 1-2:** Phase 1 (Core hybrid logic)
2. **Month 3:** Phase 2 (Config format support)
3. **Month 4:** Phase 3 (Documentation)
4. **Month 5-6:** Phase 4 (TOML support - optional)

---

## Success Metrics

### Adoption Metrics

- **Proprietary PDK support:** # of non-Open-PDK configs in wild
- **User feedback:** Survey existing users on impact
- **Issue reports:** Track backward compatibility issues (target: 0)

### Technical Metrics

- **Test coverage:** 90%+ coverage for `PDKFileResolver`
- **Performance:** No regression in Open PDK auto-discovery speed
- **Compatibility:** 100% backward compatibility with existing configs

### Community Metrics

- **Documentation:** Complete examples for top 5 proprietary PDKs
- **Contributors:** At least 2 external contributors to PDK adapter examples
- **Tutorials:** Video/blog tutorials showing proprietary PDK setup

---

## Conclusion

The **hybrid configuration system** is a natural evolution of LibreLane that:

1. **Preserves simplicity** for Open PDK users (backward compatible)
2. **Enables industrial use** with proprietary PDKs (new capability)
3. **Adds advanced features** even for Open PDK users (version pinning, custom corners, multi-PDK)
4. **Aligns with industry standards** (explicit paths like commercial tools)
5. **Enables cross-tool compatibility** (unified TOML format with ChipFlow)

**Recommendation:** Implement Phase 1 (core hybrid logic) immediately to unblock proprietary PDK users, then progressively add remaining phases based on community feedback.

---

## Appendix A: Example Configs

### A.1: Sky130 with Auto-Discovery (Current)

```yaml
PDK: sky130A
STD_CELL_LIBRARY: sky130_fd_sc_hd
DESIGN_NAME: counter
VERILOG_FILES: [src/counter.v]
CLOCK_PERIOD: 10
```

### A.2: Sky130 with Explicit Paths (New)

```yaml
PDK: sky130A
STD_CELL_LIBRARY: sky130_fd_sc_hd

pdk_files:
  liberty:
    nom_*:
      - /pdks/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib
  lef:
    - /pdks/sky130A/libs.ref/sky130_fd_sc_hd/lef/sky130_fd_sc_hd_merged.lef
  gds:
    - /pdks/sky130A/libs.ref/sky130_fd_sc_hd/gds/sky130_fd_sc_hd.gds

DESIGN_NAME: counter
VERILOG_FILES: [src/counter.v]
CLOCK_PERIOD: 10
```

### A.3: GF130 Proprietary (New, Required)

```yaml
PDK: gf130bcd
STD_CELL_LIBRARY: gf130bcd_9t

VDD_PIN: VDD
VDD_PIN_VOLTAGE: "3.30"
GND_PIN: VSS

pdk_files:
  root: /pdk/gf130  # Base path for variables

  liberty:
    nom_*:
      - ${root}/IP005093/lib/GF013bcd_sc6_1p5_a0_SS_1P35V_125C_max.lib

  lef:
    - ${root}/IP005093/lef/GF013bcd_sc6_1p5_a0_DTI.lef

  gds:
    - ${root}/IP005093/gds/GF013bcd_sc6_1p5_a0.gds

  tech_lef:
    nom_*: ${root}/gf130bcd.pdk/PlaceRoute/Innovus/Techfiles/8M_6Mx_1Ix_1Ox_SM_LB/gf130bcd_8M_6Mx_1Ix_1Ox_SM_LB_6t_GF.lef

RT_MIN_LAYER: METAL2
RT_MAX_LAYER: METAL7

DESIGN_NAME: my_design
VERILOG_FILES: [src/design.v]
CLOCK_PERIOD: 120
```

### A.4: Multi-PDK Design (New)

```yaml
# Heterogeneous design: Sky130 digital + GF180 analog

designs:
  digital_core:
    PDK: sky130A
    STD_CELL_LIBRARY: sky130_fd_sc_hd
    VERILOG_FILES: [src/digital.v]
    # Auto-discovery works

  analog_block:
    PDK: gf180mcuC
    STD_CELL_LIBRARY: gf180mcu_fd_sc_mcu7t5v0
    VERILOG_FILES: [src/analog.v]
    # Auto-discovery works

  mixed_signal:
    PDK: gf130bcd
    STD_CELL_LIBRARY: gf130bcd_9t
    VERILOG_FILES: [src/adc.v]

    # Explicit paths required
    pdk_files:
      liberty:
        nom_*:
          - /pdk/gf130/IP005093/lib/*.lib
      # ...
```

---

## Appendix B: Conversion from ChipFlow Unified TOML

Our unified TOML format can be directly used by LibreLane with this proposal:

```python
def chipflow_toml_to_librelane(toml_path: Path) -> Dict:
    """Convert ChipFlow unified TOML to LibreLane hybrid config."""
    import tomli

    with open(toml_path, "rb") as f:
        config = tomli.load(f)

    librelane_config = {}

    # Meta
    librelane_config["PDK"] = config["pdk"]["name"]
    librelane_config["STD_CELL_LIBRARY"] = config["pdk"]["std_cell_library"]

    # Power
    if "power" in config["pdk"]:
        librelane_config["VDD_PIN"] = config["pdk"]["power"]["vdd_pin"]
        librelane_config["VDD_PIN_VOLTAGE"] = config["pdk"]["power"]["vdd_voltage"]
        librelane_config["GND_PIN"] = config["pdk"]["power"]["gnd_pin"]

    # Files (NEW: pdk_files section)
    librelane_config["pdk_files"] = {
        "liberty": config["pdk"]["std"]["liberty"],
        "lef": config["pdk"]["std"]["lef"],
        "gds": config["pdk"]["std"]["gds"],
        "tech_lef": config["pdk"]["tech"]["tech_lef"],
    }

    # Routing
    if "routing" in config["pdk"]:
        librelane_config["RT_MIN_LAYER"] = config["pdk"]["routing"]["min_layer"]
        librelane_config["RT_MAX_LAYER"] = config["pdk"]["routing"]["max_layer"]

    return librelane_config
```

**Result:** ChipFlow configs become directly usable by LibreLane! ✓

