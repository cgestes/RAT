# RAT / MODUL.ARCORE panel / Rev A

Fabrication artwork in the Gargler / Blanks de dingue visual language.
Black FR4, copper under clear mask, exposed ENIG gold and white legends.
The rear carries white identification only, with no copper artwork.

## Use these files

- **Fabricator upload:** [Gerber ZIP](release/rat-panel-revA-gerbers.zip). One panel, seven Gerber layers and one metric Excellon file. All holes non-plated.
- **Editable project:** [KiCad project](release/kicad/rat-panel-revA.kicad_pro), with the `.kicad_pcb` alongside it.
- **Actual-size fit template:** [A4 PDF](release/output/pdf/rat-panel-revA-1to1.pdf), front art and drill geometry at 1:1.
- **Exported-layer render:** [rat-gerber-proof.png](release/rat-gerber-proof.png).
- **Validation:** [checks.json](release/checks.json), [KiCad DRC](release/drc.json), [drill report](release/drill-report.txt), [checksums](release/SHA256SUMS.txt).
- **Complete project:** [rat-panel-revA-project.zip](rat-panel-revA-project.zip), including fabrication files, sources, references and browser artwork.
- **Interactive preview:** [PanelDesign](../PanelDesign/rat-modularcore.html). Self-contained HTML with fitted/artwork modes and hole overlay. The artwork comes from the re-read Gerbers; hardware is illustrative.

## Mechanical definition

Panel: **39.99991 × 128.49974 mm**, 8 HP envelope; 14 holes.
Mount centres: X = 7.30000 / 32.70000 mm; Y = 3.00000 / 125.50000 mm in the panel lower-left coordinate convention.
`reference/mechanics.json` and `release/hole-map.json` use the upper-left origin, X right and Y down. Source archives and layout tables are preserved in `reference/`.

- The two MIX pot openings are corrected +0.459 mm in X to 11 and 29 mm, matching both control-PCB versions and the layout table.
- The source outline, other 12 holes and all hole diameters are retained.

| Feature | Diameter (mm) | Count |
| --- | ---: | ---: |
| Jack | 6.101 | 4 |
| Mount | 3.200 | 4 |
| Pot | 8.000 | 6 |

Print the PDF on A4 at **100% / Actual size**, with Fit to page disabled. Measure the 100 mm rule, then check the template against the control board, actual components and rails. Confirm thread and shaft lengths for a 1.6 mm panel. Physical fit and fabrication have not yet been tested.

## Fabrication specification

Target: [OSH Park After Dark](https://docs.oshpark.com/services/afterdark/), as for Gargler and the original branding panels.

| Setting | Required value |
| --- | --- |
| Construction | 2-layer PCB / nominal 1.6 mm / 1 oz copper |
| Core | Black, opaque FR4 |
| Mask | Clear on both sides |
| Exposed metal | ENIG gold |
| Legend | White |
| Holes | All non-plated |
| Stencil / assembly | None |

These finish selections are not encoded in the Gerber ZIP. Clear mask reveals the covered copper; opaque black mask would hide it. Select the specified materials/service when ordering, and keep fabrication markings off the front. Colours shown are simulations.

Holes over 6.35 mm are subject to the supplier's larger milling tolerances. This includes the 8 mm pot openings and any 6.501 mm toggle openings. Confirm fit with the actual hardware. Do not mirror any manufacturing file.

## Artwork and verification

The source drawing is `reference/source-artwork.svg`; the rear is `reference/rear-artwork.svg`. Text is outlined. Minimum-feature cleanup is applied before export. `PanelDesign/rat-artwork.svg` and the fitted preview show the final manufacturing geometry, not an earlier sketch.

The builder requires zero KiCad DRC violations. It then extracts the upload ZIP and re-reads every Gerber and the Excellon file with Gerbonara. It verifies:

- the outline, all 14 hole positions and diameters, and non-plated metadata;
- independent source-to-panel geometry, including the explicitly documented corrections/new frame;
- each exported artwork layer against its prepared geometry;
- widths and gaps: copper 0.153 mm, mask 0.102 mm, ink 0.127 mm;
- copper-to-hole space ≥0.381 mm, ink-to-hole space ≥0.20 mm, and artwork-to-edge space ≥0.49 mm;
- ink-to-mask space ≥0.10 mm, with no rear copper or decorative mask openings;
- true-size PDF geometry and disabled automatic print scaling.

Feature checks use KLayout on a 1 µm grid. Width/notch checks use a 45° angle filter to exclude tangents along one rounded tip; island gaps use no angle filter. Geometry checks are not a physical fit test or supplier CAM approval.

## Rebuild

Requires Python 3.12, KiCad CLI (validated with 10.0.5) and the Cairo shared library. From `PanelFab`:

```sh
uv run --python 3.12 --no-project --with-requirements source/requirements.txt python source/build.py --output /tmp/rat-rebuild
```

The builder finds `kicad-cli` on PATH, with a fallback to the macOS KiCad application; override with `--kicad-cli` if required. Omit `--output` to replace the generated `release` after all checks pass. It also regenerates sibling `PanelDesign` previews; preserve manual edits first. Source circuit boards and Gerbers are never modified.

`source/design.py` generates the original outlined SVGs and uses macOS DIN Condensed Bold. The font is **not** required to rebuild the supplied fabrication artwork, PDFs or previews. The board and SVGs contain outlined lettering. `geometry.py` and the SVG parser are adapted from the sibling Blanks de dingue/Gargler pipeline.

The project archive is a delivery snapshot; run the builder and repackage deliberately after edits. KiCad export timestamps can change archive hashes without changing physical geometry. Circuit provenance remains TOIL; original documentation is preserved in `reference/`.
