# LibreLane Hybrid Configuration System - Executive Summary

**TL;DR:** Add optional explicit file paths to LibreLane while keeping auto-discovery for backward compatibility. Unlocks commercial PDK support without breaking existing users.

---

## The Problem

**LibreLane only works with Open PDKs** (Sky130, GF180MCU, IHP SG13G2) that follow standardized directory structure.

**Cannot be used with proprietary PDKs** (GF130, TSMC, Intel, Samsung) because:
- Non-standard directory layouts
- Multiple variants (metal stacks, track heights, IP blocks)
- Vendor-specific organization

**This blocks:** Commercial adoption, industrial users, academic researchers with licensed PDKs.

---

## The Solution

**Hybrid Configuration System:**

```yaml
# Option 1: Auto-discovery (current, unchanged)
STD_CELL_LIBRARY: sky130_fd_sc_hd
# LibreLane auto-discovers from $PDK_ROOT

# Option 2: Explicit paths (NEW - for proprietary PDKs)
STD_CELL_LIBRARY: gf130bcd_9t
pdk_files:
  liberty:
    nom_*: [/pdk/gf130/IP005093/lib/*.lib]
  lef: [/pdk/gf130/IP005093/lef/*.lef]

# Option 3: Hybrid (NEW - best of both)
STD_CELL_LIBRARY: sky130_fd_sc_hd
# Auto-discover most files, override specific ones
pdk_files:
  liberty:
    custom_corner: [/custom/corner.lib]
```

**Logic:** Explicit paths override auto-discovery when provided, otherwise fall back to current behavior.

---

## Benefits for Open PDKs

Even though auto-discovery works, explicit paths enable:

1. **Pin PDK versions** - Reproducible builds across PDK updates
2. **Custom corners** - Automotive/aerospace/radiation-hardened characterization
3. **Patched files** - Quick fixes for PDK bugs
4. **Multi-PDK designs** - Mix Sky130 + GF180 in one design
5. **CI/CD optimization** - Use PDK subsets instead of full 50GB+ downloads
6. **Local development** - Each developer can have PDK in different location

---

## Benefits for Proprietary PDKs

**Essential for basic functionality:**

1. **Works at all** - Currently impossible without this
2. **Metal stack selection** - Choose 5M vs 8M variants
3. **Track variants** - 6-track vs 9-track configurations
4. **Vendor variants** - ARM vs GF implementations
5. **IP block mixing** - Combine different IP blocks per design needs

---

## Implementation Impact

### Code Changes
- **Phase 1 (Core):** ~500 lines, 4-6 weeks
- **Full implementation:** ~2000 lines, 12-16 weeks

### Backward Compatibility
- **100% compatible** - existing configs work unchanged
- **Progressive enhancement** - add features as needed
- **No breaking changes** - purely additive

### Risk
- **Low** - falls back to current behavior
- **Well-tested** - similar to ChipFlow's proven approach
- **Optional** - users can ignore new features

---

## Comparison

| Feature | Current LibreLane | Proposed | ChipFlow | Commercial Tools |
|---------|-------------------|----------|----------|------------------|
| Open PDKs | ✓ Auto-discovery | ✓ Auto + explicit | Manual only | Manual only |
| Proprietary PDKs | ✗ Not supported | ✓ Explicit paths | ✓ Explicit paths | ✓ Explicit paths |
| Pin versions | ✗ | ✓ | ✓ | ✓ |
| Custom corners | Limited | ✓ | ✓ | ✓ |
| Multi-PDK | ✗ | ✓ | ✓ | ✓ |
| Simplicity | ✓ Simple | ✓ Simple or powerful | Complex | Complex |

**Result:** Best of all worlds - simple when you want it, powerful when you need it.

---

## Example: GF130 Before/After

### Before (Impossible)
```yaml
# This doesn't work - no auto-discovery for GF130
STD_CELL_LIBRARY: gf130bcd_9t
# ✗ LibreLane can't find files
```

### After (Works!)
```yaml
STD_CELL_LIBRARY: gf130bcd_9t
pdk_files:
  root: /pdk/gf130
  liberty:
    nom_*: [${root}/IP005093/lib/*.lib]
  lef: [${root}/IP005093/lef/*.lef]
  gds: [${root}/IP005093/gds/*.gds]
  tech_lef:
    nom_*: ${root}/gf130bcd.pdk/.../8M_6Mx_1Ix_1Ox_SM_LB/.../6t_GF.lef
# ✓ Works perfectly
```

---

## Adoption Strategy

### Existing Users
**No action needed** - configs continue to work as-is.

### New Users (Proprietary PDKs)
Use explicit paths from day one.

### Power Users
Start with auto-discovery, add overrides as needed.

---

## Success Metrics

- **Proprietary PDK configs** deployed in production
- **Zero backward compatibility issues**
- **90%+ test coverage**
- **Complete documentation** for top 5 proprietary PDKs

---

## Recommendation

**Implement Phase 1 immediately** (4-6 weeks, ~500 lines):
- Core hybrid file resolution
- Minimal config changes
- Low risk, high value
- Unblocks commercial adoption

**Then iterate** based on user feedback:
- Phase 2: Enhanced config formats
- Phase 3: Documentation & examples
- Phase 4: TOML support (optional)

---

## Business Impact

### Unlocks New Markets
- **Commercial semiconductor companies** using proprietary PDKs
- **Industrial users** with licensed PDKs
- **Automotive/aerospace** requiring custom corners
- **Academic institutions** with commercial PDK access

### Competitive Advantage
- **Only open-source tool** supporting both Open and proprietary PDKs
- **ChipFlow compatibility** - unified config format
- **Industry-standard approach** - explicit paths like commercial tools

### Community Growth
- **Broader user base** beyond Open PDK enthusiasts
- **More contributors** from commercial/industrial background
- **Better testing** with real-world proprietary PDK usage

---

## Questions?

See full proposal: `LIBRELANE_HYBRID_CONFIG_PROPOSAL.md`

**Contact:** Based on ChipFlow-LibreLane integration analysis
