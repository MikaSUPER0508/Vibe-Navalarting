# V7 handoff — final build path

Use `rebuild.py`, then `mesh_audit.py`, `render.py -- hull`, and `validate_final.py`.
`build.py` is a rejected prototype that rebuilt the approved stern. Do not use it for delivery.

The accepted file is `candidate.na` and is delivered by `deliver.py`. See `delivery.json` for verified destinations and digest.

Input: `input.na`, user-resaved V6, 2977 parts, SHA-256 34b51f71079eb90755b0f6a2efbd56de531f66dab248b26017c3ff592fec4f79. User deleted instance 1831 and changed the maximum on instance 12807. Keep these edits; 12807 was within the rebuilt hull region.

Final output: 2485 total parts, SHA-256 c63c7321984f427df38637b254ad09a8b6108f897c760129906bfec419c8a575.

Authority: original OBJ at E:\海军素材\模型\彼得罗巴甫洛夫斯克\彼得罗船体.obj; `source.py` reads the verified outer surface envelope from `petro_v3_fair_ends/envelope.pkl`.

The user rejected wholesale stern reconstruction. The approved aft cap is now byte-for-byte preserved (273 parts whose original minimum Z is below -110). Outside hull/deck, 869 parts including 384 propulsion pieces and the user-offset superstructure are unchanged. The requested chine alone is softened by a shared transverse displacement, capped around 10.2 cm (70 retained hull parts). Three old aft pieces extending across the repair join are trimmed at Z=-78.744003, without changing the aft cap.

The bow uses diagonal frames parallel to the raked stem, retaining few horizontal layers. Upright grid corner clamping was rejected because it created fins and solids covering the deck. Cell intersections, shared contact constraints, and final XML checks now report no new repair seams over 2 mm, no folded solids, and native quad warp below 10 degrees. Accepted aft projected overlapping edges are retained, not altered by those new-scope checks.

Anchor pockets use 14 parts with short planar faces, preserving broad openings and solid material between sides. Their original small protruding board is clamped flush. One central wooden deck piece spans the anchor area. All new main hull solids are full width native 701, mirrored within the same part. Deck rim 687C88, wooden top 675B4A with Wooden attribute. Five waterline layers remain fixed.

Validation passed in `validation.json`. Offline render scope is explicitly recorded in each `previews/*_render.json`; only the view names in the latest hull manifest are current. Other prototype PNGs remain in this work directory and must not be shipped as final previews. Three mod turret meshes are unavailable offline but their actual XML fields are unchanged. No game runtime load test was performed.

Windows shell: C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe, login false. The default pwsh executable is missing. Python: C:\Users\11596\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe; PYTHONPATH D:\GPT\2026-10-28\navalart-na-3000-vanguard-napoli-prussia\work\pylibs. Remove PYTHONPATH before Blender 4.1.1.
