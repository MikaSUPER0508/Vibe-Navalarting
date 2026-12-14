# Five-part raised-ridge star

User requested replacing the previously flat five-point star with the reference's genuinely three-dimensional five raised ridges, and explicitly requires exactly5 parts. Work is limited to the separate custom star asset; do not modify V9 or place the star on a ship.

Input snapshot: input/五角星_原生5件.napart and same-name PNG from the installed CustomParts folder. Original napart SHA-256 aad3081c5c7ff696c35ccdf8eabc7ae697b400d58d7f00d0c41f82bd893af228. Input manifest includes source paths, asset/thumbnail hashes, and the unchanged V9 digest. Reference is the user's e264f4e6-2b6d-4734-9e57-83933633251e.png, used for the five folded ridges; the existing regular-star outline is preserved exactly.

Candidate: candidate/五角星_原生5件/五角星_原生5件.napart,5 native701 parts, SHA-256 e5f5c7bd290c815710e16a183cf83335809de839b0c459473650aa22760fd62b.

Construction: each point is one closed pyramid-shaped native hexahedron. Four apex corners of that701 coincide at the common center[0,0,0.12]; its opposite face is the original kite footprint on Z=0. This produces two visible front triangles on different native faces per point, yielding actual sharp convex ridges under the game's independent face normals. Using one warped front quad would have averaged normals across its diagonal and weakened the ridge; the chosen topology avoids that. Zero-area collapsed apex triangles are intentional; all remaining native triangles have valid outward winding and each solid has positive volume. No mesh is replaced with a convex hull for validation/rendering.

Dimensions: height1 m, width1.0514622 m, relief0.12 m, flat backZ0. Same redFF0000 on all5 pieces; lighting differences come from geometry. Metadata Parts5, bounds and center match the actual XML. Rendered with STUDIO light and the game's independent-face vertex normals, not painted highlights.

validate.py confirms five parts, ten visible roof triangles, five actual convex ridges, five concave valleys, closed non-overlapping projection, exact old outline, correct metadata, positive volume, actual F convexity/winding and no trilinear sign folds. Surface samples on each ridge are higher than samples on both neighboring slopes. The V9 file was unchanged during validation. No game runtime load test was performed.

Rendered actual candidate XML in previews/front.png, angle.png, side.png, thumbnail.png; inspected front and angle. Preview manifest is bound to candidate hash. deliver.py guards both installed asset and PNG against the snapshot hashes, backs up the original flat asset, and atomically updates the same CustomParts/五角星_原生5件 location. Delivery locations/digests are in delivery.json. Stage archive includes construction, validation, rendering and required geometry helpers.

The navalart-native-shipwright skill was updated this turn and read, along with native-format.md, reduction-validation.md and recovery-delivery.md. It now has substantive instructions; prior empty-stub knowledge is obsolete. All work was performed locally without subagents or CUA.
