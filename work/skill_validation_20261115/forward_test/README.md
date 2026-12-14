# Forward skill validation - complete

Target: `ShipSaves/Fixture.na` (isolated synthetic fixture only).

- Added one native type-0 shaft, instanceId 100. Total parts: 2 -> 3; added 1 <= 2.
- Requested endpoints [3,-7,-120] -> [3,-6.6,-100], radius 0.3 m.
- Final quantized XML endpoint maximum error: 5.343e-7 m. Radius error < 1.3e-15 m.
- Native 24-sided ring, maximum radial face sagitta 0.00256654 m; not an analytic smooth cylinder.
- Positive actual triangle volume: 5.5916094725 m^3.
- All 24 front-ring points are inside the actual fixture hull; minimum face clearance ~0.994 m. Other end intentionally free.
- Existing type-0 material/armor/physics copied to new shaft. Existing instances 7 and 99 and both original groups retained byte-for-byte, including position x=3.00000004 and unknown mod fields. New shaft remains ungrouped, preserving group definitions.
- `publish_na.py` backed up the exact original, guarded starting hash, atomically replaced only the isolated target and byte-verified the result.
- Preview: two supported geometry parts. Mod part 99 / type 35795 / fixture.namod is omitted from preview, retained in XML.
- Preview is base-color offline geometry, not game loading, mod rendering, collision, buoyancy or thrust verification. A rod does not grant propulsion behavior.

## Artifacts

`candidate.na`: validated candidate. `input.na` and `backup_before/Fixture.na`: exact original.
`geometry_validation.json`: endpoint/radius/volume/contact checks from final XML.
`diff.json` and `installed_validation.json`: structural and preservation checks.
`construction.json`: source hash, coordinate basis and change mapping.
`installation.json`: guarded save/backup evidence.
`previews`: side, perspective, connection images and skipped-parts report.
`build_forward.py`: reproducible construction and checks. Re-running after installation is not intended; original input is frozen.
`finalize_forward.py`: package and installed verification.

## Skill trial findings

The documented make_round_hull/mesh, audit compare with preserve-groups, Blender render with views-json and publish workflow all completed without code changes or a blocker.
No OBJ was needed because the assigned user coordinates are the geometric source of truth.
Environment issue: Windows PowerShell Get-Content requires -Encoding UTF8 to read Chinese skill prose correctly. Publish CLI stdout paths were garbled by the console decoder; saved UTF-8 JSON paths remain correct. This does not affect the model or reports.
Bytecode writes were disabled and Blender temporary/user-resource locations were assigned below this test directory; skill files remained read-only.

## Resume

This stage is frozen and installed in the isolated target. No real LocalLow/ShipSaves or other project was read or written. Game runtime test remains false. No further model edits are pending.
