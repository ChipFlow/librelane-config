# ChipFlow vs LibreLane Configuration Comparison

## Executive Summary

Comprehensive comparison of PDK configurations from ChipFlow Backend and LibreLane for common technologies (Sky130, GF180).

**Key Findings:**
- ✓ **Unified TOML format works for both systems**
- ⚠ **Significant parameter differences** for same PDKs
- ℹ **Different configuration philosophies** (ChipFlow: complete files, LibreLane: targeted values)

## Comparison Methodology

1. **ChipFlow configs** → Converted from JSON to unified TOML
2. **LibreLane configs** → Extracted from test files, converted to unified TOML
3. **Comparison** → Field-by-field analysis of common technology (Sky130 HD)

## Sky130 HD Comparison

### High-Level Statistics

| Metric | Count |
|--------|-------|
| **Common keys** | 13 |
| **ChipFlow only** | 29 |
| **LibreLane only** | 13 |
| **Value matches** | 9 |
| **Value differences** | 4 |

### Matched Fields (9)

These fields have identical values in both systems:

| Field | Value |
|-------|-------|
| `pdk.routing.min_layer` | `met1` |
| `pdk.routing.max_layer` | `met5` |
| `pdk.io.hlayer` | `met3` |
| `pdk.io.vlayer` | `met2` |
| `synth.cells.tiehi.name` | `sky130_fd_sc_hd__conb_1` |
| `synth.cells.tiehi.pin` | `HI` |
| `synth.cells.tielo.name` | `sky130_fd_sc_hd__conb_1` |
| `synth.cells.tielo.pin` | `LO` |
| `synth.cells.tap.name` | `sky130_fd_sc_hd__tapvpwrvgnd_1` |

### Value Differences (4) ⚠

Fields present in both but with different values:

#### 1. Max Fanout Constraint

| System | Value | Note |
|--------|-------|------|
| **ChipFlow** | `32` | Higher fanout allowed |
| **LibreLane** | `10` | More conservative |

**Impact:** LibreLane's lower fanout may result in more buffering.

#### 2. ABC Driver Cell

| System | Value | Note |
|--------|-------|------|
| **ChipFlow** | `sky130_fd_sc_hd__buf_1` | Buffer cell |
| **LibreLane** | `sky130_fd_sc_hd__inv_2` | Inverter cell |

**Impact:** Different synthesis characteristics, ChipFlow uses buffer vs LibreLane uses inverter.

#### 3. Output Capacitive Load

| System | Value (fF) | Note |
|--------|------------|------|
| **ChipFlow** | `5.0` | Lower load assumption |
| **LibreLane** | `33.442` | Higher, more realistic |

**Impact:** Significant difference! LibreLane assumes ~6.7x higher load.

#### 4. Fill Cells

| System | Value | Note |
|--------|-------|------|
| **ChipFlow** | `['sky130_fd_sc_hd__decap_3', 'sky130_fd_sc_hd__fill_1', ...]` (5 cells) | Explicit list |
| **LibreLane** | `['sky130_fd_sc_hd__fill*']` | Wildcard pattern |

**Impact:** ChipFlow is explicit, LibreLane uses pattern matching.

### ChipFlow-Only Fields (29)

Fields present in ChipFlow but not in LibreLane config:

**File References (most important):**
- `pdk.std.liberty` - Liberty timing files (corner-aware)
- `pdk.std.lef` - Cell LEF layout files
- `pdk.std.gds` - Cell GDS files
- `pdk.tech.tech_lef` - Technology LEF (corner-aware)
- `pdk.std.site` - Site name ("unithd")

**Routing/Tech:**
- `pdk.routing.clock_min_layer` - Clock routing layer (met3)
- `pdk.rcx.rules_file` - Parasitic extraction rules
- `pdk.tech.ir_drop_layer` - IR drop analysis layer

**PNR Configuration:**
- `pnr.min_routing_layer`, `pnr.max_routing_layer`, `pnr.min_clk_routing_layer`
- `pnr.remove_abc_buffers`, `pnr.match_cell_footprint`
- `pnr.fastroute_script`
- `pnr.placer.density`, `pnr.placer.macro.halo`, `pnr.placer.io.*`

**Other:**
- `fill.config` - Fill configuration
- `tools.klayout.*` - KLayout configuration
- `synth.cells.dont_use` - Excluded cells list
- `synth.map.*` - Synthesis mapping files

**Why ChipFlow has more:** ChipFlow configs are **complete standalone definitions** including all file paths and tool configurations. LibreLane relies on Open PDK directory structure for file discovery.

### LibreLane-Only Fields (13)

Fields present in LibreLane but not in ChipFlow config:

**PDK Metadata:**
- `pdk.name` - PDK name ("sky130A")
- `pdk.std_cell_library` - Standard cell library name

**Power/Ground Details:**
- `pdk.power.vdd_pin` - VDD pin name ("VPWR")
- `pdk.power.vdd_voltage` - VDD voltage (1.80V)
- `pdk.power.gnd_pin` - GND pin name ("VGND")
- `pdk.power.power_pins` - All power pins list
- `pdk.power.ground_pins` - All ground pins list

**Tech:**
- `pdk.tech.max_transition` - Max transition time (0.75ns)

**Cell Details:**
- `synth.cells.buffer.name`, `.in_pin`, `.out_pin` - Explicit buffer cell definition
- `synth.cells.endcap.name` - Endcap cell
- `synth.cells.tap.distance` - Tap cell distance

**Why LibreLane has these:** LibreLane explicitly defines **PDK parameters** needed for flow configuration, while ChipFlow may derive these from other sources.

## Configuration Philosophy Differences

### ChipFlow Approach

**Complete, File-Centric:**
- Includes explicit file paths for all PDK resources
- Self-contained configuration
- Tool-specific sections (klayout, fill, pnr)
- Design-agnostic process configuration

**Advantages:**
- Standalone, portable
- Version control friendly
- Explicit dependencies
- Works without PDK installation

**Disadvantages:**
- Larger configuration files
- Path management required
- Duplication across variants

### LibreLane Approach

**Minimal, Value-Centric:**
- Defines only key parameters
- Relies on Open PDK directory structure
- File discovery from standard locations
- Design configs include PDK overrides

**Advantages:**
- Compact configurations
- PDK-version agnostic paths
- Easy per-design overrides
- Leverages PDK standards

**Disadvantages:**
- Requires PDK installation
- Hidden dependencies
- Less explicit
- Harder to version control PDK files

## Unified TOML Format Assessment

### Strengths ✓

1. **Accommodates both systems**
   - ChipFlow's file-centric approach (liberty, lef, gds)
   - LibreLane's value-centric approach (pins, voltages)

2. **Shared structure**
   - `pdk.routing`, `pdk.io`, `synth.cells` work for both
   - Cell definitions convertible: struct ↔ "cell/pin" string

3. **Extensible**
   - ChipFlow fields don't conflict with LibreLane
   - LibreLane fields enhance ChipFlow configs

### Gaps Identified

1. **Power/Ground Pins**
   - **Gap:** ChipFlow doesn't explicitly define VDD/GND pins
   - **Solution:** Add to ChipFlow configs (easy)
   - **Impact:** Required for LibreLane compatibility

2. **Standard Cell Library Name**
   - **Gap:** ChipFlow doesn't have `std_cell_library` field
   - **Solution:** Add `pdk.std_cell_library` field
   - **Impact:** Already in our unified format ✓

3. **Parameter Value Differences**
   - **Gap:** Different values for same parameters (fanout, cap load)
   - **Solution:** Document recommended values per system
   - **Impact:** Need per-system profiles

## Recommendations

### For Unified TOML Format

1. **Add Power/Ground Section** ✓ Already in unified format
   ```toml
   [pdk.power]
   vdd_pin = "VPWR"
   vdd_voltage = "1.8"
   gnd_pin = "VGND"
   power_pins = ["VPWR", "VPB"]
   ground_pins = ["VGND", "VNB"]
   ```

2. **Add PDK Metadata** ✓ Already in unified format
   ```toml
   [pdk]
   name = "sky130A"
   std_cell_library = "sky130_fd_sc_hd"
   ```

3. **Support Both File Paths and Auto-Discovery**
   ```toml
   [pdk.std]
   liberty = { "nom_*" = ["${std_dir}/lib/file.lib"] }  # ChipFlow
   lef = ["${std_dir}/lef/file.lef"]                    # ChipFlow
   # LibreLane will auto-discover from PDK_ROOT
   ```

4. **Document Parameter Profiles**
   ```toml
   [synth.abc]
   # ChipFlow defaults
   driver_cell = "sky130_fd_sc_hd__buf_1"
   load_in_ff = 5.0

   # LibreLane defaults (commented for reference)
   # driver_cell = "sky130_fd_sc_hd__inv_2"
   # load_in_ff = 33.442
   ```

### For ChipFlow Integration

1. **Add missing LibreLane fields to ChipFlow configs:**
   - `pdk.power.*` section ✓ (already added)
   - `pdk.std_cell_library` ✓ (already added)
   - `pdk.tech.max_transition`
   - `synth.cells.endcap`

2. **Consider parameter alignment:**
   - Document why ChipFlow uses different values
   - Provide guidance for users choosing values
   - Support per-tool parameter sets

### For LibreLane Integration

1. **Use ChipFlow file paths when available:**
   - If unified TOML has explicit file paths, use them
   - Fall back to auto-discovery if paths not present

2. **Support explicit cell definitions:**
   - Accept both wildcard patterns and explicit lists
   - Convert ChipFlow's explicit fills list to pattern

## GF180 MCU Comparison

**LibreLane Config Available:** Yes (from test file)
**ChipFlow Config Available:** Only minimal C4M variant

**Key Differences:**
- Layer naming: "Metal1" (LibreLane) vs "met1" (ChipFlow pattern)
- Power pins: "VDD" vs "VPWR" (different PDK)
- Voltage: 5.0V (GF180) vs 1.8V (Sky130)

**TODO:** Create full ChipFlow GF180 config for complete comparison

## Conclusion

✓ **Unified TOML format is viable** for both ChipFlow and LibreLane
✓ **Format accommodates** both philosophies (file-centric vs value-centric)
✓ **Common ground exists** for routing, I/O, cells
⚠ **Parameter differences** need documentation and profiles
ℹ **Complementary fields** from both systems enhance unified format

**Next Steps:**
1. Add LibreLane-specific fields to ChipFlow configs
2. Test unified TOML with actual LibreLane flows
3. Document parameter value recommendations
4. Create conversion profiles (chipflow-optimized vs librelane-optimized)

## Generated Files

- `configs/processes/sky130_hd_from_librelane.toml` - LibreLane → unified TOML
- `configs/processes/gf180_mcu_from_librelane.toml` - LibreLane → unified TOML
- `configs/processes/sky130_hd_comparison.json` - Detailed field comparison
- `compare_chipflow_librelane.py` - Comparison tool
