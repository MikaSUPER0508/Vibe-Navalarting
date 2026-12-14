# V8 final state

User approved all V7 areas except the foremost bow edge, then supplied a red-marked screenshot clarifying that the main problem is the diagonal join at the .875 bow frame and the blue upper rim. The user also requested a modest increase in anchor-pocket detail. Do not modify the stern or the rest of the hull.

Authoritative input is the live user-resaved V7 captured as `input.na`, 2485 parts, SHA-256 e838a4c9c1b562183e71a25f555b7645319fd79307803c13990591e281001470. It includes user recolors on 10331 and 14155, plus a 0.01242542 numeric adjustment on 10331. Preserve those; 10331 remains byte-for-byte unchanged and replacements of 14155 inherit its blue paint.

Current build is `build.py`. The final candidate has 2615 parts, SHA-256 c9d2ed22ae408a0011f31fcdf8396ef92e22479d7af389f072d9e589c18e6b3b. Do not use earlier prototype candidates or stale previews.

The build replaces exactly 22 original parts: ten upper bow pieces at u=.75..1 with bow_level>=13; six associated deck pieces 14152..14157; and six native-triangle anchor inner-wall parts. All other 2463 input parts have identical element fields in the candidate. Both sides of the marked .875 join are fitted by one cubic Hermite surface across .75..1, matching the previous section at .75; the original .875 kink is not retained as an interpolation control. A PCHIP stem profile removes the small reverse hook below the tip and smooths the foremost contour. The paint boundary and blue rim follow the fitted top edge. The waterline edge is pinned to existing parts and the smoothing fades in above it; no underwater or stern parts were changed.

Native independent-face shading matters: only dividing the old final section left a hard join. A first piecewise cubic prototype still concentrated the bend at .875. The final single cubic distributes it, with derivative-preserving regularization. `join_normals.json` records the marked join's median native normal mismatch dropping from 18.18 to 2.45 degrees. The maximum remains 11.85 degrees in the low fade region close to the preserved waterline edge; the visible upper marked area is substantially softer. Do not claim every old or new crease is eliminated.

Anchor pocket detail is limited to six coarse triangular inner faces, each replaced with three closed full-width quads. The blended source curvature is capped around 4.1 cm; original exterior mouth boundaries and central one-piece deck are unchanged. Pocket total is 26 parts (previously 14). No decorations, through holes or projecting boards are added.

`validate.py` checks exact preservation outside scope, palettes, positive volumes, symmetry, Jacobian signs, group membership, and new seam offsets. It passes; max new quad warp is 6.17 degrees (anchor), no folds or new seams over 2 mm. `join_normals.py` compares actual native face normals at the old and new joins. `render.py` reads actual candidate XML and reproduces the native independent-side normal behavior. Current views are bow, anchor_center and tip_close. Render manifest must match final candidate digest. No game runtime load test has been performed.

Deliver with `deliver.py` only after checking the live V7 digest. It writes a unique V8 in ShipSaves and outputs, with a backup of the actual user V7 and current previews. See `delivery.json` for verified destinations.

Shell: C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe, login false. Python: C:\Users\11596\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe; PYTHONPATH D:\GPT\2026-10-28\navalart-na-3000-vanguard-napoli-prussia\work\pylibs. Remove PYTHONPATH before Blender.
