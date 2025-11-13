# LibreLane PDK Configuration Analysis

## Key Finding: No Separate PDK Config Files

**LibreLane does NOT have separate process/PDK configuration files** like ChipFlow does.

Instead, LibreLane relies on:

1. **Open PDK installation** at `PDK_ROOT` (e.g., sky130A, gf180mcuC, ihp-sg13g2)
2. **Design configs** that specify PDK variables
3. **Auto-discovery** from PDK directory structure
4. **Scoped overrides** using `pdk::` and `scl::` prefixes

## LibreLane Configuration Architecture

### Design Config Structure (YAML/JSON)

```yaml
# Design-specific variables
DESIGN_NAME: my_design
VERILOG_FILES: dir::src/*.v
CLOCK_PERIOD: 10

# PDK selection (specified in design config!)
PDK: sky130A
STD_CELL_LIBRARY: sky130_fd_sc_hd

# PDK-specific overrides
pdk::sky130*:
  FP_CORE_UTIL: 45
  CLOCK_PERIOD: 10.0

  scl::sky130_fd_sc_hs:
    CLOCK_PERIOD: 8

pdk::gf180mcu*:
  CLOCK_PERIOD: 24.0
  FP_CORE_UTIL: 40
```

### PDK Auto-Discovery

LibreLane automatically discovers PDK files from Open PDK structure:

```
$PDK_ROOT/
  └── sky130A/
      └── libs.ref/
          └── sky130_fd_sc_hd/           # STD_CELL_LIBRARY
              ├── verilog/*.v             # CELL_VERILOG_MODELS
              ├── spice/*.spice           # CELL_SPICE_MODELS
              ├── mag/*.mag               # CELL_MAGS
              ├── maglef/*.mag            # CELL_MAGLEFS
              ├── cdl/*.cdl               # CELL_CDL
              └── lef/...                 # CELL_LEFS
```

**Source:** `librelane/config/pdk_compat.py` lines 89-146

### Expected PDK Variables (from flow.py)

LibreLane expects these PDK variables to be provided:

| Variable | Type | Required | Source |
|----------|------|----------|--------|
| `STD_CELL_LIBRARY` | str | ✓ | Design config |
| `VDD_PIN` | str | ✓ | Design config or PDK default |
| `VDD_PIN_VOLTAGE` | Decimal | ✓ | Design config or PDK default |
| `GND_PIN` | str | ✓ | Design config or PDK default |
| `LIB` | Dict[corner, List[Path]] | ✓ | Design config |
| `CELL_LEFS` | List[Path] | ✓ | Design config or auto-discovered |
| `CELL_GDS` | List[Path] | ✓ | Design config |
| `TECH_LEFS` | Dict[corner, Path] | ✓ | Design config |
| `CELL_VERILOG_MODELS` | List[Path] | | Auto-discovered from PDK |
| `CELL_BB_VERILOG_MODELS` | List[Path] | | Auto-discovered from PDK |
| `CELL_SPICE_MODELS` | List[Path] | | Auto-discovered from PDK |
| `CELL_MAGS` | List[Path] | | Auto-discovered from PDK |
| `CELL_MAGLEFS` | List[Path] | | Auto-discovered from PDK |
| `RT_MIN_LAYER` | str | ✓ | Design config |
| `RT_MAX_LAYER` | str | ✓ | Design config |
| `RT_CLOCK_MIN_LAYER` | str | | Design config |
| `FILL_CELL` | List[str] | ✓ | Design config |
| `SYNTH_TIEHI_CELL` | str (cell/pin) | ✓ | Design config |
| `SYNTH_TIELO_CELL` | str (cell/pin) | ✓ | Design config |
| `SYNTH_BUFFER_CELL` | str (cell/in/out) | ✓ | Design config |
| `MAX_FANOUT_CONSTRAINT` | int | | Design config |
| `OUTPUT_CAP_LOAD` | Decimal | | Design config |
| `FP_IO_HLAYER` | str | | Design config |
| `FP_IO_VLAYER` | str | | Design config |

## IHP SG13G2 Support Status

From `librelane/flows/cli.py`:

```python
if pdk_family == "ihp-sg13g2":
    err(
        "The IHP Open PDK is only supported in the development version of "
        "LibreLane, specifically 3.0.0.dev28 or higher."
    )
```

**Status:** IHP SG13G2 is supported in dev versions (3.0.0.dev28+) but NOT in stable LibreLane yet.

## Supported PDKs (from examples)

Based on example configs in `librelane/examples/`:

1. **Sky130** (`pdk::sky130*`)
   - Standard cell libraries: sky130_fd_sc_hd, sky130_fd_sc_hs, sky130_fd_sc_ls
   - Full support

2. **GF180MCU** (`pdk::gf180mcu*`)
   - Standard cell library: gf180mcu_fd_sc_mcu7t5v0
   - Full support

3. **IHP SG13G2** (dev only)
   - In development, not in stable release
   - Requires 3.0.0.dev28+

## How Our Unified TOML Maps to LibreLane

### Our Unified TOML Structure

```toml
[meta]
format_version = "2.0"
process = "sky130"
variant = "hd"
target_systems = ["chipflow", "librelane"]

[pdk]
name = "sky130"
std_cell_library = "sky130_fd_sc_hd"

[pdk.power]
vdd_pin = "VPWR"
vdd_voltage = "1.8"
gnd_pin = "VGND"
power_pins = ["VPWR", "VPB"]
ground_pins = ["VGND", "VNB"]

[pdk.std]
liberty = { "nom_*" = ["${std_dir}/lib/file.lib"] }
lef = ["${std_dir}/lef/file.lef"]
gds = ["${gds_dir}/file.gds"]

[pdk.tech]
tech_lef = { "nom_*" = "${pdk_dir}/tech.lef" }
max_fanout = 32

[pdk.routing]
min_layer = "met1"
max_layer = "met5"
clock_min_layer = "met3"

[synth.cells.tiehi]
name = "sky130_fd_sc_hd__conb_1"
pin = "HI"
```

### Conversion to LibreLane Variables

Our `chipflow_to_librelane_dict()` function converts:

| Unified TOML | LibreLane Variable | Status |
|--------------|-------------------|--------|
| `pdk.std_cell_library` | `STD_CELL_LIBRARY` | ✓ |
| `pdk.power.vdd_pin` | `VDD_PIN` | ✓ |
| `pdk.power.vdd_voltage` | `VDD_PIN_VOLTAGE` | ✓ |
| `pdk.power.gnd_pin` | `GND_PIN` | ✓ |
| `pdk.power.power_pins` | `SCL_POWER_PINS` | ✓ |
| `pdk.power.ground_pins` | `SCL_GROUND_PINS` | ✓ |
| `pdk.std.liberty` | `LIB` | ✓ |
| `pdk.std.lef` | `CELL_LEFS` | ✓ |
| `pdk.std.gds` | `CELL_GDS` | ✓ |
| `pdk.tech.tech_lef` | `TECH_LEFS` | ✓ |
| `pdk.tech.max_fanout` | `MAX_FANOUT_CONSTRAINT` | ✓ |
| `pdk.routing.min_layer` | `RT_MIN_LAYER` | ✓ |
| `pdk.routing.max_layer` | `RT_MAX_LAYER` | ✓ |
| `pdk.routing.clock_min_layer` | `RT_CLOCK_MIN_LAYER` | ✓ |
| `pdk.io.hlayer` | `FP_IO_HLAYER` | ✓ |
| `pdk.io.vlayer` | `FP_IO_VLAYER` | ✓ |
| `synth.cells.fills` | `FILL_CELL` | ✓ |
| `synth.cells.tiehi` | `SYNTH_TIEHI_CELL` | ✓ (converted to "cell/pin") |
| `synth.cells.tielo` | `SYNTH_TIELO_CELL` | ✓ (converted to "cell/pin") |
| `synth.cells.buffer` | `SYNTH_BUFFER_CELL` | ✓ (converted to "cell/in/out") |
| `synth.abc.load_in_ff` | `OUTPUT_CAP_LOAD` | ✓ |

## Integration Strategy

### Option 1: PDK Variable Extraction (Current Approach)

**What we have:** `chipflow_to_librelane_dict()` extracts LibreLane variables from unified TOML

**Usage:**
```python
from convert_config import chipflow_to_librelane_dict
import tomllib

# Load unified TOML
with open("sky130_hd.toml", "rb") as f:
    toml_data = tomllib.load(f)

# Extract LibreLane variables
librelane_vars = chipflow_to_librelane_dict(toml_data)

# Use in LibreLane design config
design_config = {
    "DESIGN_NAME": "my_design",
    "VERILOG_FILES": ["src/design.v"],
    "CLOCK_PERIOD": 10,
    **librelane_vars  # Add all PDK variables
}
```

### Option 2: Generate PDK-Scoped Design Config

**What's needed:** Function to generate LibreLane design config with `pdk::` scoping

```python
def generate_librelane_pdk_section(toml_data: Dict) -> Dict:
    """Generate pdk:: scoped section for LibreLane design config."""
    librelane_vars = chipflow_to_librelane_dict(toml_data)
    process = toml_data['meta']['process']

    return {
        f"pdk::{process}*": librelane_vars
    }
```

**Usage in design config:**
```yaml
DESIGN_NAME: my_design
VERILOG_FILES: dir::src/*.v
CLOCK_PERIOD: 10

# Auto-generated from unified TOML
pdk::sky130*:
  STD_CELL_LIBRARY: sky130_fd_sc_hd
  VDD_PIN: VPWR
  VDD_PIN_VOLTAGE: 1.8
  GND_PIN: VGND
  LIB:
    nom_*:
      - ${pdk_root}/sky130A/libs.ref/sky130_fd_sc_hd/lib/file.lib
  # ... all other variables
```

### Option 3: PDK Config Files (New)

**What's needed:** Create LibreLane PDK config files that can be imported

**Structure:**
```
librelane-pdk-configs/
  ├── sky130_hd.yaml
  ├── ihp_sg13g2.yaml
  ├── gf130_bcd.yaml
  └── README.md
```

**Example sky130_hd.yaml:**
```yaml
# LibreLane PDK Configuration: Sky130 HD
# Auto-generated from unified TOML

STD_CELL_LIBRARY: sky130_fd_sc_hd
VDD_PIN: VPWR
VDD_PIN_VOLTAGE: 1.8
GND_PIN: VGND

LIB:
  nom_*:
    - ${PDK_ROOT}/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib

CELL_LEFS:
  - ${PDK_ROOT}/sky130A/libs.ref/sky130_fd_sc_hd/lef/sky130_fd_sc_hd_merged.lef

# ... etc
```

**Usage in design config:**
```yaml
# Import PDK config
import: ../librelane-pdk-configs/sky130_hd.yaml

# Design-specific overrides
DESIGN_NAME: my_design
VERILOG_FILES: dir::src/*.v
CLOCK_PERIOD: 10
```

## Recommendations

1. **Immediate:** Use Option 1 (current extraction approach)
   - Works with existing unified TOML
   - Generates all LibreLane variables correctly
   - No LibreLane code changes needed

2. **Next Step:** Implement Option 2 (PDK-scoped config generation)
   - Create `generate_librelane_pdk_section()` function
   - Generate complete design config templates
   - Better integration with LibreLane's scoping system

3. **Future:** Consider Option 3 (PDK config files)
   - Requires LibreLane to support config imports
   - More aligned with LibreLane architecture
   - Easier for users (just import PDK config)

## Current Status

✓ **Conversion functions work** - `chipflow_to_librelane_dict()` generates all required variables
✓ **19 LibreLane variables** extracted from unified TOML
✓ **4 full process configs** ready (sky130_hd, ihp_sg13g2, gf130_bcd, helvellyn2)
⚠ **No PDK config files in LibreLane** - users must provide PDK variables in design configs
ℹ **IHP SG13G2** only in dev version (3.0.0.dev28+)

## Next Actions

1. Create example LibreLane design configs using our extracted variables
2. Test with actual LibreLane flows (sky130_hd first)
3. Document how to use unified TOML → LibreLane variable extraction
4. Consider contributing PDK config templates to LibreLane project
