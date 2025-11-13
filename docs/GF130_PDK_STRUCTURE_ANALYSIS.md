# GF130 Proprietary PDK: LibreLane Discoverability Analysis

## Question

Does LibreLane's auto-discovery assumption work for proprietary PDKs like GF130, which don't follow Open PDK directory structure?

**Short answer: NO** - LibreLane's auto-discovery would fail without custom adapter code.

## PDK Structure Comparison

### Open PDK Structure (Sky130) - LibreLane Compatible ✓

```
$PDK_ROOT/sky130A/                     # PDK name
  ├── libs.ref/                        # Standard location
  │   └── sky130_fd_sc_hd/             # STD_CELL_LIBRARY name
  │       ├── lib/                     # Auto-discovered
  │       │   └── *.lib
  │       ├── lef/                     # Auto-discovered
  │       │   └── *.lef
  │       ├── gds/                     # Auto-discovered
  │       │   └── *.gds
  │       ├── verilog/                 # Auto-discovered
  │       │   └── *.v
  │       └── spice/                   # Auto-discovered
  │           └── *.spice
  └── libs.tech/
      └── openlane/
          └── sky130_fd_sc_hd/
              └── tech.lef
```

**LibreLane discovery logic:**
```python
# From librelane/config/pdk_compat.py
pdk_root = Path(os.environ["PDK_ROOT"])
std_cell_lib = config["STD_CELL_LIBRARY"]  # "sky130_fd_sc_hd"

# Auto-discovery
lib_path = pdk_root / "libs.ref" / std_cell_lib / "lib"
lef_path = pdk_root / "libs.ref" / std_cell_lib / "lef"
gds_path = pdk_root / "libs.ref" / std_cell_lib / "gds"
# ✓ Works!
```

### GF130 Proprietary Structure - LibreLane Incompatible ✗

```
$PDK_ROOT/
  ├── gf130bcd.pdk/                    # NOT the PDK name!
  │   ├── PlaceRoute/                  # Tool-specific
  │   │   └── Innovus/
  │   │       └── Techfiles/
  │   │           ├── 5M_4Mx_1Ox_TM_LB/    # Metal stack variant
  │   │           ├── 5M_4Mx_1Ox_SM_LB/    # Metal stack variant
  │   │           ├── 8M_6Mx_1Ix_1Ox_SM_LB/  # Metal stack variant
  │   │           │   └── gf130bcd_8M_6Mx_1Ix_1Ox_SM_LB_6t_GF.lef
  │   │           └── ...
  │   ├── Models/
  │   ├── DRC/
  │   └── LVS/
  ├── IP003336/                        # I/O pads (85 track, wide pitch)
  │   ├── lib/
  │   ├── lef/
  │   ├── gds/
  │   └── verilog/
  ├── IP004959/                        # I/O pads (5.0V, 75 track)
  │   ├── lib/
  │   ├── lef/
  │   ├── gds/
  │   └── verilog/
  └── IP005093/                        # ⭐ STANDARD CELLS (6-track, 1.5V)
      ├── lib/                         # ✓ Liberty files here
      │   ├── GF013bcd_sc6_1p5_a0_FF_1P65V_0C_min.lib
      │   ├── GF013bcd_sc6_1p5_a0_SS_1P35V_125C_max.lib
      │   └── ...
      ├── lef/                         # ✓ LEF files here
      │   └── GF013bcd_sc6_1p5_a0_DTI.lef
      ├── gds/                         # ✓ GDS files here
      │   └── GF013bcd_sc6_1p5_a0.gds
      ├── verilog/                     # ✓ Verilog here
      │   └── *.v
      └── README.txt
```

**LibreLane discovery attempt (would FAIL):**
```python
pdk_root = Path("/Users/roberttaylor/Code/ChipFlow/Backend/pdk-gf130")
std_cell_lib = "gf130bcd_9t"  # From our unified config

# Attempted auto-discovery
lib_path = pdk_root / "libs.ref" / std_cell_lib / "lib"
# ✗ Path does not exist!
# ✗ No "libs.ref" directory
# ✗ No "gf130bcd_9t" directory
# ✗ Standard cells are in "IP005093" not "gf130bcd_9t"
```

## Critical Differences

### 1. **Non-Standard Top Level**
- **Open PDK:** `$PDK_ROOT/sky130A/libs.ref/...`
- **GF130:** `$PDK_ROOT/IP005093/...` (no libs.ref)

### 2. **IP Block Organization**
- **Open PDK:** Library name = directory name
- **GF130:** Library function = IP number (requires README to decode)

**IP Mapping:**
```
IP003336 = I/O pads (85 track, wide pitch)
IP004959 = I/O pads (5.0V, 75 track)
IP005093 = Standard cells (6-track, 1.5V)
```

### 3. **Metal Stack Variants**
- **Open PDK:** Single canonical tech LEF
- **GF130:** Multiple variants in nested directories:
  - 5M_4Mx_1Ox_TM_LB
  - 5M_4Mx_1Ox_SM_LB
  - 8M_6Mx_1Ix_1Ox_SM_LB
  - ...

### 4. **Track Configurations**
- **Open PDK:** Single track height per library
- **GF130:** Multiple tracks (6t, 7t, 9t) with vendor variants (GF, ARM)

### 5. **Tool-Specific Organization**
- **Open PDK:** Tool-agnostic structure
- **GF130:** Organized by EDA tool (Innovus, Calibre, etc.)

## ChipFlow's File-Centric Solution

ChipFlow works by **explicitly specifying every path:**

```json
{
  "pdk": {
    "metal_stack": "8M_6Mx_1Ix_1Ox_SM_LB",
    "tech_lef": "${pdk_dir}/tech_lef/${metal_stack}/gf130bcd_8M_6Mx_1Ix_1Ox_SM_LB_6t_GF.lef",
    "std": {
      "std_dir": "${pdk_dir}/IP005093",  // Explicitly knows IP number!
      "lef": "${std_dir}/lef/GF013bcd_sc6_1p5_a0_DTI.lef",
      "liberty": {
        "lib_dir": "${std_dir}/lib",
        "max": {
          "file": "${lib_dir}/GF013bcd_sc6_1p5_a0_SS_1P35V_125C_max.lib"
        }
      },
      "gds": {
        "files": ["${std_dir}/gds/GF013bcd_sc6_1p5_a0.gds"]
      }
    }
  }
}
```

**ChipFlow knows:**
- ✓ IP block number (IP005093)
- ✓ Metal stack variant (8M_6Mx_1Ix_1Ox_SM_LB)
- ✓ Track configuration (6t)
- ✓ Vendor variant (GF)
- ✓ Exact file names

## Our Unified TOML Config (Converted)

```toml
[pdk]
name = "gf130bcd"
std_cell_library = "gf130bcd_9t"

[pdk.std]
liberty = { "nom_*" = ["${max.file}"] }
lef = ["${std_dir}/lef/GF013bcd_sc6_1p5_a0_DTI.lef"]
gds = ["${std_dir}/gds/GF013bcd_sc6_1p5_a0.gds"]

# ChipFlow uses variable substitution:
# ${std_dir} = ${pdk_dir}/IP005093
# ${max.file} = ${lib_dir}/GF013bcd_sc6_1p5_a0_SS_1P35V_125C_max.lib
```

## Would LibreLane Work?

### Scenario 1: Direct Use of Unified Config

**LibreLane extracts:**
```python
librelane_vars = {
    'STD_CELL_LIBRARY': 'gf130bcd_9t',
    'VDD_PIN': 'VDD',
    'VDD_PIN_VOLTAGE': '3.30',
    # ...
}
```

**LibreLane attempts auto-discovery:**
```python
PDK_ROOT = "/Users/roberttaylor/Code/ChipFlow/Backend/pdk-gf130"
lib_path = f"{PDK_ROOT}/libs.ref/gf130bcd_9t/lib"
# ✗ FAILS: Path does not exist
```

**Result: WOULD NOT WORK** ❌

### Scenario 2: Providing Explicit Paths

**If we could pass ChipFlow's explicit paths to LibreLane:**
```python
librelane_vars = {
    'STD_CELL_LIBRARY': 'gf130bcd_9t',
    'LIB': {
        'nom_*': ['/path/to/pdk-gf130/IP005093/lib/GF013bcd_sc6_1p5_a0_SS_1P35V_125C_max.lib']
    },
    'CELL_LEFS': ['/path/to/pdk-gf130/IP005093/lef/GF013bcd_sc6_1p5_a0_DTI.lef'],
    'CELL_GDS': ['/path/to/pdk-gf130/IP005093/gds/GF013bcd_sc6_1p5_a0.gds'],
    'TECH_LEFS': {
        'nom_*': '/path/to/pdk-gf130/gf130bcd.pdk/PlaceRoute/Innovus/Techfiles/8M_6Mx_1Ix_1Ox_SM_LB/gf130bcd_8M_6Mx_1Ix_1Ox_SM_LB_6t_GF.lef'
    }
}
```

**This WOULD work** ✓ - but requires ChipFlow's file-centric approach!

## Conclusion

### LibreLane's Auto-Discovery Works For:
✓ **Open PDKs** following standard structure:
- Sky130 (Google/SkyWater)
- GF180MCU (GlobalFoundries open source)
- IHP SG13G2 (IHP open source)

### LibreLane's Auto-Discovery FAILS For:
✗ **Proprietary PDKs** with vendor-specific structure:
- GF130 BCD (GlobalFoundries proprietary)
- TSMC PDKs (proprietary)
- Intel PDKs (proprietary)
- Samsung PDKs (proprietary)
- Any PDK not following Open PDK conventions

### Why ChipFlow's File-Centric Approach Wins Here

**For GF130 and other proprietary PDKs:**

1. **No standard structure** - Each vendor organizes differently
2. **Complex variants** - Metal stacks, track heights, IP blocks
3. **Tool-specific paths** - Different locations for different tools
4. **No auto-discovery** - Requires explicit knowledge of:
   - Which IP block contains standard cells
   - Which metal stack variant to use
   - Which track configuration to use
   - Exact file names and locations

**ChipFlow solves this by:**
- Encoding all path knowledge in config
- Using variable substitution for flexibility
- Explicitly listing every required file
- No assumptions about PDK structure

## Recommendation for Unified Config

For **proprietary PDKs like GF130**, our unified TOML must:

1. **Keep ChipFlow's explicit paths** - Essential for discoverability
2. **Extract LibreLane variables** - For OpenROAD/OpenLane parameters
3. **Expand variables before passing to LibreLane** - Resolve all `${...}` substitutions
4. **Document PDK-specific quirks** - Metal stacks, IP blocks, variants

**Updated conversion strategy:**

```python
def chipflow_to_librelane_dict_expanded(chipflow_data: Dict, expand_vars: bool = True) -> Dict:
    """
    Convert unified TOML to LibreLane, with optional variable expansion.

    For Open PDKs: expand_vars=False (use auto-discovery)
    For Proprietary PDKs: expand_vars=True (use explicit paths)
    """
    librelane_vars = chipflow_to_librelane_dict(chipflow_data)

    if expand_vars:
        # Resolve ${std_dir}, ${lib_dir}, etc. to absolute paths
        librelane_vars['LIB'] = expand_substitutions(librelane_vars['LIB'])
        librelane_vars['CELL_LEFS'] = expand_substitutions(librelane_vars['CELL_LEFS'])
        # ...

    return librelane_vars
```

## Summary

| Aspect | Open PDK (Sky130) | Proprietary PDK (GF130) |
|--------|-------------------|-------------------------|
| **Structure** | Standardized | Vendor-specific |
| **Discovery** | libs.ref/{lib}/... | IP{number}/... |
| **LibreLane auto-discovery** | ✓ Works | ✗ Fails |
| **ChipFlow file-centric** | ✓ Works | ✓ Works |
| **Unified TOML** | Both approaches work | ChipFlow approach required |

**For GF130 and similar proprietary PDKs:** ChipFlow's file-centric approach is **essential**, not optional. LibreLane's value-centric auto-discovery cannot work without either:
1. PDK restructuring (impractical for vendor PDKs)
2. Custom adapter code per PDK (maintenance burden)
3. **Using ChipFlow's explicit paths** (our solution!)

The unified TOML format succeeds because it **preserves ChipFlow's file paths** while adding LibreLane's parameter values, giving both systems what they need.
