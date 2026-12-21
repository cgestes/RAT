# RAT: JLCPCB upload

**[Download UPLOAD-RAT-RevJ1.zip](UPLOAD-RAT-RevJ1.zip)**

Upload this ZIP intact as one design. For an existing order, use **Replace File** with this ZIP.
It contains only seven Gerber layers and one metric Excellon drill file, with all holes non-plated.
It is a byte-for-byte copy of the validated Rev J1 Gerber ZIP in `PanelFab/release`.

Choose 2-layer FR4, 1.6 mm, 1 oz copper, black solder mask, white silkscreen and ENIG gold. No stencil or assembly.
See [PanelFab](../PanelFab/README.md) for the full specification and fit checks.

**Do not upload a `-project.zip`, the repository ZIP, or the combined family bundle.**
Those contain editable sources and reference boards, so the intended manufacturing files are ambiguous.
