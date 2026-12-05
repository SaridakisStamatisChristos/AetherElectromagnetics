# Editable video demonstrations

The frozen project controls presentation fps and duration independently of the physical Yee timestep. Choose a native wave field; no synthesized solver frames are inserted.

| Editable template | Native field | Experiment |
|---|---|---|
| tmz-pulse | E_z_V_m | Change Gaussian width, amplitude and source index; observe reflecting PEC walls and source-work accounting. |
| periodic-mode | E_y_V_m | Change the mode, physical length or grid size; compare the native probe to its discrete eigenmode. |

In the studio select a template, edit and validate it, save, run, choose the listed field and MP4, and set fps/duration. A provenance manifest is available separately. Use 30 fps and 6 s for a 180-frame demonstration. If FFmpeg is absent, the frame sequence remains in the workspace.

CLI: create and solve the template with `aetherem new` and `aetherem solve`; use the resulting run.json path with `aetherem frames RUN --out frames --field E_z_V_m --fps 30 --seconds 6`, then `aetherem video frames/manifest.json --out pulse.mp4`. For the second demonstration use the periodic template and E_y_V_m. These are recipes, not claims that clips have been rendered on this revision.
