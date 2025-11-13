#!/usr/bin/env bash
# Regenerate all ChipFlow configs with LibreLane defaults

set -e

# Array of configs: path:process:variant:description
CONFIGS=(
    # Sky130
    "chipflow-backend/packages/techno-sky130/src/chipflow/backend/plugins/techno_sky130/config/sky130hd.json:sky130:hd:Sky130 HD"
    "chipflow-backend/packages/techno-c4m-sky130/src/chipflow/backend/plugins/setup_c4m_sky130/config/sky130.json:sky130:c4m:Sky130 C4M"
    "chipflow-backend/packages/techno-c4m-sky130/src/chipflow/backend/plugins/setup_c4m_sky130/config/sky130_caravel.json:sky130:c4m_caravel:Sky130 C4M Caravel"

    # GF180
    "chipflow-backend/packages/techno-c4m-gf180/src/chipflow/backend/plugins/setup_c4m_gf180/config/gf180.json:gf180:c4m:GF180 C4M"
    "chipflow-backend/packages/techno-c4m-gf180/src/chipflow/backend/plugins/setup_c4m_gf180/config/gf180_caravel.json:gf180:c4m_caravel:GF180 C4M Caravel"

    # IHP SG13G2
    "chipflow-backend/packages/techno-ihp-sg13g2/src/chipflow/backend/plugins/techno_ihp_sg13g2/config/ihp_sg13g2.json:ihp:sg13g2:IHP SG13G2"
    "chipflow-backend/packages/techno-ihp-sg13g2/src/chipflow/backend/plugins/techno_ihp_sg13g2/config/ihp_sg13g2_pga144.json:ihp:sg13g2_pga144:IHP SG13G2 PGA144"

    # GF130 BCD
    "chipflow-backend/packages/techno-gf130/src/chipflow/backend/plugins/setup_gf130bcd/config/gf130bcd.json:gf130:bcd:GF130 BCD"
    "chipflow-backend/packages/techno-gf130/src/chipflow/backend/plugins/setup_gf130bcd/config/gf130bcd_pga144.json:gf130:bcd_pga144:GF130 BCD PGA144"

    # Helvellyn2
    "chipflow-backend/packages/techno-helvellyn2/src/chipflow/backend/plugins/setup_helvellyn2/config/helvellyn2.json:helvellyn2:base:Helvellyn2"
    "chipflow-backend/packages/techno-helvellyn2/src/chipflow/backend/plugins/setup_helvellyn2/config/flexic_cf20.json:helvellyn2:flexic_cf20:Helvellyn2 FlexIC CF20"
)

echo "Regenerating all ChipFlow configs with LibreLane defaults..."
echo ""

for config in "${CONFIGS[@]}"; do
    IFS=':' read -r path process variant description <<< "$config"

    output="configs/processes/${process}_${variant}_generated.toml"

    if [ ! -f "$path" ]; then
        echo "⚠ Skipping $path (not found)"
        continue
    fi

    echo "Converting $process/$variant..."
    uv run tools/convert_config.py json2toml "$path" "$output" \
        --process "$process" \
        --variant "$variant" \
        --description "$description" 2>&1 | grep -v "dev-dependencies"
done

echo ""
echo "✓ All configs regenerated with LibreLane defaults"
