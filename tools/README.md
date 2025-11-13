# Configuration Conversion Tools

This directory contains tools for converting between ChipFlow JSON and unified TOML process configuration formats.

## Requirements

Install dependencies using uv:

```bash
cd ..  # Go to project root
uv pip install tomli tomli-w
```

Or activate the project venv:
```bash
source /Users/roberttaylor/Code/ChipFlow/Backend/.venv/bin/activate
```

## Tools

### `convert_config.py` - Configuration Converter

Convert between ChipFlow JSON and TOML process configuration formats.

#### Convert JSON to TOML

```bash
python convert_config.py json2toml INPUT.json OUTPUT.toml \
    --process PROCESS_NAME \
    --variant VARIANT_NAME \
    [--description "Description"]
```

**Example:**
```bash
python convert_config.py json2toml \
    ../chipflow-backend/packages/techno-sky130/src/chipflow/backend/plugins/techno_sky130/config/sky130hd.json \
    ../configs/processes/sky130_hd.toml \
    --process sky130 \
    --variant hd \
    --description "Sky130 HD standard cell library"
```

#### Convert TOML to JSON

```bash
python convert_config.py toml2json INPUT.toml OUTPUT.json
```

**Example:**
```bash
python convert_config.py toml2json \
    ../configs/processes/sky130_caravel.toml \
    /tmp/sky130_caravel.json
```

#### Round-Trip Test

Test that a config can be converted JSON→TOML→JSON without data loss:

```bash
python convert_config.py test INPUT.json
```

**Example:**
```bash
python convert_config.py test \
    ../chipflow-backend/packages/techno-sky130/src/chipflow/backend/plugins/techno_sky130/config/sky130hd.json
```

### `test_conversion.sh` - Automated Test Suite

Run automated tests on multiple ChipFlow configs:

```bash
./test_conversion.sh
```

This script:
1. Checks for required dependencies
2. Tests conversion of multiple ChipFlow configs
3. Validates round-trip conversion (JSON→TOML→JSON)
4. Shows preview of generated TOML

**Note:** Update the venv path in the script if needed.

## Conversion Details

### What Gets Converted

#### From JSON to TOML:
- ✅ PDK configuration (`pdk.*`)
- ✅ Synthesis settings (`synth.*`)
- ✅ PNR settings (`pnr.*`)
- ✅ Silicon/pad configuration (`silicon.*`, `chip.io.pads`)
- ✅ Tool configuration (`klayout`, `bin`)
- ✅ Fill and core configuration

#### Substitution Syntax Changes:
- `${var}` → `${var}` (unchanged)
- `$ENV{VAR}` → `${env:VAR}`
- `$JSON{path}` → `${file:path}`

#### Structural Changes:
- Removes `"top"` wrapper from JSON
- Adds `[meta]` section with process/variant info
- Organizes into logical TOML sections
- Flattens some nested structures (e.g., `pdk.std.liberty.files` → `pdk.std.liberty`)

### What Doesn't Get Converted

❌ **Design-specific settings** (these belong in design configs, not process configs):
- Design name, RTL files
- Clock periods (design-specific)
- Build directory paths

❌ **Runtime/temporary data**:
- Cached values
- Build state
- Generated intermediate values

### Known Limitations

1. **Structural Differences**: Round-trip conversion may show structural differences (intermediate directories removed, nested objects flattened). This is expected and doesn't indicate data loss.

2. **Plugin References**: References like `${plugins.techno_sky130.plugin_dir}` are preserved as-is. These may need manual adjustment when converting to standalone TOML configs.

3. **Comments**: JSON doesn't support comments, so any comments in TOML will be lost in round-trip conversion.

## Examples

### Convert All Techno Plugins

```bash
# Sky130
python convert_config.py json2toml \
    ../chipflow-backend/packages/techno-sky130/src/chipflow/backend/plugins/techno_sky130/config/sky130hd.json \
    ../configs/processes/sky130_hd.toml \
    --process sky130 --variant hd

# IHP SG13G2
python convert_config.py json2toml \
    ../chipflow-backend/packages/techno-ihp-sg13g2/src/chipflow/backend/plugins/techno_ihp_sg13g2/config/ihp_sg13g2.json \
    ../configs/processes/ihp_sg13g2_standalone.toml \
    --process ihp_sg13g2 --variant standalone

# GF180
python convert_config.py json2toml \
    ../chipflow-backend/packages/techno-c4m-gf180/src/chipflow/backend/plugins/setup_c4m_gf180/config/gf180.json \
    ../configs/processes/gf180_standalone.toml \
    --process gf180mcu --variant standalone
```

### Batch Conversion Script

```bash
#!/bin/bash
# convert_all.sh - Convert all techno plugin configs

CONFIGS=(
    "techno-sky130:sky130hd.json:sky130:hd"
    "techno-ihp-sg13g2:ihp_sg13g2.json:ihp_sg13g2:standalone"
    "techno-c4m-gf180:gf180.json:gf180mcu:standalone"
)

for config in "${CONFIGS[@]}"; do
    IFS=':' read -r plugin json_file process variant <<< "$config"

    json_path="../chipflow-backend/packages/$plugin/src/chipflow/backend/plugins/*/config/$json_file"
    toml_path="../configs/processes/${process}_${variant}.toml"

    if [ -f $json_path ]; then
        echo "Converting $json_file..."
        python convert_config.py json2toml $json_path $toml_path \
            --process "$process" --variant "$variant"
    fi
done
```

## Troubleshooting

### ImportError: No module named 'tomli'

Install dependencies:
```bash
uv pip install tomli tomli-w
```

### File encoding errors

Ensure files are UTF-8 encoded:
```bash
file -I input.json  # Check encoding
iconv -f ISO-8859-1 -t UTF-8 input.json > output.json  # Convert if needed
```

### Substitution variables not resolving

The conversion tool preserves substitution syntax but doesn't evaluate them. Variables like `${pdk_dir}` need to be defined in the `[substitutions]` section or as environment variables when the config is loaded.

## See Also

- `../PROCESS_CONFIG_SPECIFICATION.md` - TOML format specification
- `../configs/processes/README.md` - Process configuration guide
- `../CONFIG_INVENTORY.md` - ChipFlow configuration inventory
