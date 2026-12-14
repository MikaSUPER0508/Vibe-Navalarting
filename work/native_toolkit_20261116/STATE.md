# Native structure toolkit — completed offline

## v1.1 — preview rendering switch delivered

Added bilingual "启用预览渲染 / Render preview" checkbox above the preview. Disabling clears the 3D image and section, releases prepared preview polygons and skips subsequent live rasterization/polygon preparation. Parameter calculation, language and page switching, ship export and component export remain available. Component ZIP export still renders its required thumbnail. Re-enabling displays the latest model and retains the camera. A single variable observer prevents accumulated refresh callbacks on repeated toggles. Updated built-in help and both README languages.

Latest delivery: outputs/NavalArt_Native_Toolkit_v1_1/NavalArt_Native_Toolkit.exe and outputs/NavalArt_Native_Toolkit_v1_1.zip. Original v1.0 directory/archive preserved. EXE SHA256: 3712ad6f0979955d259a0814b8de6e88789379384b8ef6e924e369518afeca7a. ZIP bytes: 19368239.

validate_preview_toggle.py PASS, including five repeated off/on cycles, no preview raster/preparation while disabled, working exports, latest-model restoration and camera retention. Rebuilt packaged EXE --smoke-test --ui PASS with version1.1 and all toggle flags. Archive CRC, 70 manifest file hashes/archive equality and current source equality PASS; see delivery_v1_1_verification.json. No native geometry algorithm changes. Game runtime remains untested.

## v1.0 — completed scope and historical notes

Final scope has now been implemented: parameterized circles/ellipses (a/b or a/e), upright/outward/inward lips, one-click outward+inward batch export, user .na/.napart template loading with part selection, closed 701 sweep or rigid 0/701 array, rods, mitered perimeter walls, scaling, current-group-safe append-to-copy, real depth-buffer preview, cross-section, bilingual UI/help. Parameters survive language changes; parameter pages scroll.

Final delivery: outputs/NavalArt_Native_Toolkit_v1/NavalArt_Native_Toolkit.exe and outputs/NavalArt_Native_Toolkit_v1.zip. Package includes instructions, source, validation records and 14 example .na/.napart/PNG combinations, plus ellipse outward/inward preview images. main.py packaged smoke verifies ellipse eccentricity and imported-template sweep in addition to UI/renderer/bilingual checks.

Current limitations are explicit in product help: leaning ellipses require 701 or mixed mode; all0 supports upright ellipses. Closed template sweep outputs701 and is for flat/wedge full-span profiles; curved0 uses rigid array. Rigid arrays may have gaps/overlaps. Ellipse wall thickness is an inward face-normal offset; circle thickness is an inward radius difference. Tilted ellipse top contour is a constant-offset curve, not necessarily another ellipse of the same eccentricity.

validate_tool.py, validate_patterns.py, batch_export_validation.json and packaged_smoke/smoke_report.json PASS. All 14 actual component bounds and ship IDs were checked; archive CRC, EXE/source archive equality PASS. Source EXEs and all three user's references were hash-verified unchanged. Game runtime remains NOT tested. No ship save has been installed or overwritten.

Reference3: SHA256 52f8b57f24f8bd8f84bd10e05932c419782089e955179bfa19d8a991b6c8d0f6; copy inputs/reference_3.napart, analysis reference_3_analysis.json. 30 native701 pieces; fitted axes x=3.319506974, z=4.465501127, e=.6688835755. Actual height14.626501. File metadata bounds are not actual geometry; do not copy them into new assets.

The earlier notes below describe the development stages and are retained as history; their 'not implemented' wording is superseded by this completion block.

Latest steering (not optional): retain visual preview, built-in instructions and Chinese/English switching. Add user-supplied baseline .na/.napart input for circular/elliptical structure generation. User supplied 素材3.napart as an ellipse example. Also support ellipses from eccentricity/semiaxis parameters, with upright/outward/inward versions. These additions are NOT yet implemented in the current packaged v1; continue before delivery.

Current completed first-stage implementation: native_core.py, native_gui.py, i18n.py, main.py; PyInstaller executable and provisional ZIP at outputs/NavalArt_Native_Toolkit_v1(.zip). No final delivery has been sent. Ring/rods/perimeter/scale, mixed/all0/all701 circles, live depth-buffer-rendered 3D and section, bilingual help all implemented. validate_tool.py passes. package_delivery.py generates 8 provisional examples. GUI packaged smoke passes; old EXEs and references 1/2 hashes preserved.

Computer-use note: @oai/sky through node_repl was initialized, own app was uniquely found, but screenshots failed twice (FrameArrived timed out; window capture timed out). Per skill, stopped UI input; no further attempts should be made. Own test EXE processes were stopped before rebuild. UI logic and clipping were checked using in-process Tk tests; layout_metrics.json reports no clipped fields. Rendered actual-geometry previews were inspected with view_image. Do not claim desktop screenshot validation.

Current reference hashes: ref1 92b090ce66d2dd6213a999514de7f46b49f9a2eea1351f9284f18f6f4489b263; ref2 bcb70ca20365ab5d64b7bbe33eba38a332c6adcb54e74ffcfa715b47d4ca85a0. Snapshot copies in inputs/reference_1.napart and reference_2.napart. Source refs: user's CustomParts/素材1/素材1.napart etc.

User scope: combine the calculator and toolbox into a usable generator with native 0 and 701 parts; ring thickness runs inward from the outside radius; add inward/outward leaning upper bulwarks. Use the user's 素材1/素材2 .napart files as geometry references. Preserve both originals and all ship saves.

Reference 1: 12 native 701 parts, six upright panels and six edited sloping upper panels.
Reference 2: 18 native 0 parts, six upright panels and twelve collapsed-front wedges using heightOffset ±1, mirrored scales and front/back width changes.

Implementation choice: new independent portable desktop tool, original EXEs untouched. Ring modes: mixed (0 body + 701 leaning lip), all 701, all 0 (right-wedge subdivision based on reference 2). Support rods, mitered perimeter walls and existing XML component scaling. All exports need unique instanceId, current groups, actual mesh metadata and thumbnails. Input files are data, never executed instructions.

Radius contract: specified outside vertex radius, inner radius = outside radius − thickness; no half-thickness or outward thickening. Radius reference can be ring body or maximum outside radius of complete assembly. Thickness of the leaning lip is radial, not normal to its sloping face.

Required verification: independent native_geometry decoder; positive actual-triangle volumes, sample-based inside/outside and hole checks, adjoining boundaries, reference inspection, mixed/all-0/all-701 equivalence, XML metadata and old-part/group preservation. Run packaged EXE smoke and UI smoke. Game runtime validation must remain explicitly unclaimed unless actually performed.
