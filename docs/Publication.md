# Scientific publication compiler

Select side-by-side, stacked, field-only, or scientific-plate layout. The scientific plate combines the frozen spatial field, chosen native time/diagnostic series and numerical evidence table. Add a plain-text annotation, optionally mark an explicit nearest physical probe, control geometry/contours/direction arrows, choose pixels, theme, transparency and DPI. SVG uses local references only; no external DTD, script or network assets. Figure output and provenance are non-overwriting and hashed.

The SDK `make_figure(..., publication={"layout":"scientific-plate","annotation":"Aligned dielectric","contours":True})` and CLI `aetherem plot RUN --out plate.svg --publication settings.json --pixels '[1920,1080]'` use the same bounded options. Annotations are display text, never evaluated. Explicit probe histories require recorded temporal fields.

Video uses the actual selected field's native time axis, including half-step H. Every frame has provenance; repeated states repeat the exact observed figure. Static fields cannot be animated as a solver evolution. Presentation fps, output pixels and annotation are separate from physical dt. FFmpeg and ffprobe remain external and optional for core use.
