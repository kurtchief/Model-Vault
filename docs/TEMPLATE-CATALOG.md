# Meshory template catalog

Research snapshot: 2026-12-17. Primary source: [3D AI Studio templates](https://www.3daistudio.com/templates). A fresh review confirms the detailed heading, main browse link, category totals, and individually enumerated entries identify 77 templates (35 3D Printing, 32 Game Dev, 5 Product & E-commerce, 5 Branding & Marketing). The same live page still has older navigation text saying “Browse all 73 templates” and a “3D Printing 31” tile. The catalog follows the individually enumerated entries and preserves the conflicting live navigation labels as a source discrepancy. Category-level output formats below are those declared by the detailed page. Template input descriptions are derived from each public title and description. The page says a template runs a saved recipe of tools, prompts, and settings, but does not disclose the exact proprietary prompts, per-template engine/model version, or third-party licenses. Those are intentionally not reproduced or guessed.

Every row is an individually tracked implementation. **Workflow** describes the equivalent local flow target, not a claim that the reference uses that implementation. **E0** means the exact reference engine and license are not disclosed per template; choose a local adapter only after license and hardware review. Each row records its current status. A gallery card alone does not establish an implementation or acceptance result.

## Acceptance codes

- **P**: run the specified photo/text/sketch input through the complete workflow; create a non-empty STL or 3MF; check mesh integrity, reported dimensions and scale; open the output in a slicer and preserve the source input.
- **G3**: run the specified input and create GLB/FBX; reopen in Blender and a representative target game engine; verify mesh/materials, scale, provenance and rerun settings.
- **G2**: create PNG for the named 2D asset and verify dimensions/transparency where applicable; open in a game or image editor and preserve prompt/settings.
- **GA**: create a playable MP3/WAV asset or voice line; verify duration, decode, licensing and consent requirements, and store text/settings/provenance.
- **R**: create GLB and USDZ outputs; validate GLB in a web viewer and USDZ on a supported AR device; verify dimensions and product-shape source traceability.
- **B**: create the listed GLB/PNG/USDZ output(s); reopen each supported format and verify transparent/usable branding, dimensions, provenance and source attribution.
- **X**: run target parameters, generate a usable artifact in the listed format, validate dimensions/geometry/material structure, and preserve inputs/settings.

## Reference templates: 77

| ID | Category / template | Input | Target output | Equivalent workflow target | Engine / licensing | Acceptance | Status |
|---|---|---|---|---|---|---|---|
| P01 | Printing — Photo to Figurine | Person photo(s) | STL, 3MF | photo → figurine mesh → print prep | E0 | P | planned |
| P02 | Printing — Pet Figurine | Pet photo(s) | STL, 3MF | photo → pet figure → print prep | E0 | P | planned |
| P03 | Printing — Couple & Family Figurine | Couple/family photo | STL, 3MF | group photo → multi-subject figure → print prep | E0 | P | planned |
| P04 | Printing — Friends Figurine | One photo per friend | STL, 3MF | multi-image → group figure → print prep | E0 | P | planned |
| P05 | Printing — Custom Bobblehead | Person photo | STL, 3MF | portrait → bobblehead → print prep | E0 | P | planned |
| P06 | Printing — AI Action Figure | Person photo | STL, 3MF | photo → action-figure-style model → print prep | E0 | P | planned |
| P07 | Printing — Cartoon Character of You | Person photo | STL, 3MF | photo → cartoon figurine → print prep | E0 | P | planned |
| P08 | Printing — Marble Statue of You | Person photo | STL, 3MF | photo → statue → print prep | E0 | P | planned |
| P09 | Printing — Fantasy Warrior of You | Person photo | STL, 3MF | photo → fantasy figurine → print prep | E0 | P | planned |
| P10 | Printing — Hero Miniature of You | Person photo | STL, 3MF | photo → 32 mm hero → print prep | E0 | P | planned |
| P11 | Printing — Instant Lithophane Maker | Photo | STL, 3MF | image → relief depth map → print-ready lithophane | local inverted luminance height field | P | partial: dimensioned STL/3MF preset; physical lighting and slicer acceptance remain |
| P12 | Printing — Pet Memorial | Pet photo | STL, 3MF | photo → memorial figurine → print prep | E0 | P | planned |
| P13 | Printing — House Miniature | Home photo | STL, 3MF | photo → house miniature → print prep | E0 | P | planned |
| P14 | Printing — Car Scale Model | Car photo | STL, 3MF | photo → vehicle model → scale and print prep | E0 | P | planned |
| P15 | Printing — Relief Wall Art | Photo | STL, 3MF | image → relief plaque → print prep | E0 | P | planned |
| P16 | Printing — Holiday Ornament | Pet/photo | STL, 3MF | image → ornament → print prep | E0 | P | planned |
| P17 | Printing — Christmas Elf of You | Person photo | STL, 3MF | photo → seasonal figurine → print prep | E0 | P | planned |
| P18 | Printing — Elf Head of You | Person photo | STL, 3MF | photo → bust → print prep | E0 | P | planned |
| P19 | Printing — D&D Character Miniature | Character description/build | STL, 3MF | text → tabletop hero miniature → print prep | E0 | P | planned |
| P20 | Printing — Mimic Chest | Chest/theme description | STL, 3MF | text → creature prop → print prep | E0 | P | planned |
| P21 | Printing — D&D Dice Tray | Theme/description | STL, 3MF | text → tray geometry → print prep | E0 | P | planned |
| P22 | Printing — D&D Token Maker | Character image/description | STL, 3MF | character → round token → print prep | E0 | P | planned |
| P23 | Printing — Tabletop Miniature | Hero description | STL, 3MF | text → 32 mm miniature → print prep | E0 | P | planned |
| P24 | Printing — Monster Miniature | Monster description | STL, 3MF | text → tabletop monster → print prep | E0 | P | planned |
| P25 | Printing — Tabletop Terrain | Scene description | STL, 3MF | text → terrain piece → print prep | E0 | P | planned |
| P26 | Printing — Themed Chess Pieces | Theme description | STL, 3MF | theme → chess set geometry → print prep | E0 | P | planned |
| P27 | Printing — Dragon Sculpture | Dragon description | STL, 3MF | text → sculpture → print prep | E0 | P | planned |
| P28 | Printing — Anime Figure | Character description | STL, 3MF | text → anime figure → print prep | E0 | P | planned |
| P29 | Printing — Cosplay Prop | Prop description/sketch | STL, 3MF | sketch/text → full-size prop → print prep | E0 | P | planned |
| P30 | Printing — Character Planter & Vase | Character description | STL, 3MF | text → hollow planter/vase → wall check and print prep | E0 | P | planned |
| P31 | Printing — Instant Cookie Cutter Maker | Bounded SVG outlines | STL, 3MF | validate contours → offset and taper walls → export | shared SVG parser and Manifold cross-section offsets | P | automated validation complete: concave and nested contours generate closed cutter geometry; source preservation and topology rejection pass; slicer, dimensional tolerance and physical acceptance remain |
| P32 | Printing — Kid's Drawing to Toy | Child's drawing | STL, 3MF | drawing → toy model → print prep | E0 | P | planned |
| P33 | Printing — Halloween Costume Figurine | Person/pet photo | STL, 3MF | photo → seasonal figure → print prep | E0 | P | planned |
| P34 | Printing — Pumpkin Portrait | Face photo | STL, 3MF | photo → carved pumpkin portrait → print prep | E0 | P | planned |
| P35 | Printing — Halloween Decoration | Spooky decoration description | STL, 3MF | text → decoration mesh → print prep | E0 | P | planned |
| G01 | Game Dev — Low-Poly Prop | Sketch or idea | FBX, GLB | sketch/text → low-poly prop → game export | E0 | G3 | planned |
| G02 | Game Dev — Stylized Hand-Painted Prop | Idea | FBX, GLB | text → stylized prop/material → game export | E0 | G3 | planned |
| G03 | Game Dev — PS1 Retro Prop | Idea | FBX, GLB | text → retro prop → game export | E0 | G3 | planned |
| G04 | Game Dev — Roblox Prop | Idea | FBX, GLB | text → Roblox-ready prop → game export | E0 | G3 | planned |
| G05 | Game Dev — Stylized Modular Piece | Idea | FBX, GLB | text → modular level piece → game export | E0 | G3 | planned |
| G06 | Game Dev — Low-Poly Tree & Vegetation | Plant/tree idea | FBX, GLB | text → vegetation mesh → game export | E0 | G3 | planned |
| G07 | Game Dev — Stylized Rocks & Cliffs | Rock/cliff idea | FBX, GLB | text → rock formation → game export | E0 | G3 | planned |
| G08 | Game Dev — Stylized Building | Building idea | FBX, GLB | text → building mesh → game export | E0 | G3 | planned |
| G09 | Game Dev — Cozy Furniture & Props | Furniture idea | FBX, GLB | text → interior prop → game export | E0 | G3 | planned |
| G10 | Game Dev — Isometric Diorama | Scene description | FBX, GLB | text → diorama scene → game export | E0 | G3 | planned |
| G11 | Game Dev — Cozy Food & Crops | Food/crop idea | FBX, GLB | text → food/crop asset → game export | E0 | G3 | planned |
| G12 | Game Dev — Seamless Material | Material description | PNG/PBR maps | text → seamless PBR material set | E0 | G2 | planned |
| G13 | Game Dev — Realistic Prop | Sketch or idea | FBX, GLB | sketch/text → realistic PBR prop → game export | E0 | G3 | planned |
| G14 | Game Dev — Realistic Weapon | Sketch or idea | FBX, GLB | sketch/text → realistic weapon → game export | E0 | G3 | planned |
| G15 | Game Dev — Realistic Creature | Sketch or idea | FBX, GLB | sketch/text → realistic creature → game export | E0 | G3 | planned |
| G16 | Game Dev — Stylized Character | Character idea | FBX, GLB | text → stylized character → game export | E0 | G3 | planned |
| G17 | Game Dev — Game Character of You | Person photo | FBX, GLB | photo → stylized game character → game export | E0 | G3 | planned |
| G18 | Game Dev — Stylized Monster & Creature | Sketch or idea | FBX, GLB | sketch/text → creature → game export | E0 | G3 | planned |
| G19 | Game Dev — Stylized Animals & Critters | Animal idea | FBX, GLB | text → animal asset → game export | E0 | G3 | planned |
| G20 | Game Dev — Stylized Robot & Mech | Sketch or idea | FBX, GLB | sketch/text → robot/mech → game export | E0 | G3 | planned |
| G21 | Game Dev — Character Turnaround Sheet | Character description | PNG | text → front/side/back sheet | E0 | G2 | planned |
| G22 | Game Dev — Concept Art to 3D | Concept art | FBX, GLB | image → clean 3D game model → game export | E0 | G3 | planned |
| G23 | Game Dev — Stylized Weapon | Sketch or idea | FBX, GLB | sketch/text → stylized weapon → game export | E0 | G3 | planned |
| G24 | Game Dev — Stylized Loot & Items | Item idea | FBX, GLB | text → pickup asset → game export | E0 | G3 | planned |
| G25 | Game Dev — Stylized Vehicle | Sketch or idea | FBX, GLB | sketch/text → vehicle → game export | E0 | G3 | planned |
| G26 | Game Dev — Stylized Spaceship | Sketch or idea | FBX, GLB | sketch/text → spaceship → game export | E0 | G3 | planned |
| G27 | Game Dev — Inventory Icon | Item description | PNG | text → game inventory icon | E0 | G2 | planned |
| G28 | Game Dev — Pixel Art Sprite | Character description | PNG | text → pixel-art sprite | E0 | G2 | planned |
| G29 | Game Dev — Card Game Art | Card description | PNG | text → card illustration | E0 | G2 | planned |
| G30 | Game Dev — Game Title Logo | Game title/name | PNG | text → title graphic | E0 | G2 | planned |
| G31 | Game Dev — Game Sound Effects | Sound description | MP3/audio | text → sound effect | E0 | GA | planned |
| G32 | Game Dev — NPC Voice Lines | Voice line text | MP3/audio | text → consent-aware character voice | E0 | GA | planned |
| R01 | Product & E-commerce — Product Photo to 3D | Product photo | GLB, USDZ | photo → product model → web/AR export | E0 | R | planned |
| R02 | Product & E-commerce — Sketch to Product Prototype | Product sketch/idea | GLB, USDZ | sketch/text → prototype → web/AR export | E0 | R | planned |
| R03 | Product & E-commerce — 3D Packaging Mockup | Packaging description | GLB, USDZ | text → package shape/visual → web/AR export | E0 | R | planned |
| R04 | Product & E-commerce — Sneaker Designer | Shoe concept | GLB, USDZ | text → shoe concept → web/AR export | E0 | R | planned |
| R05 | Product & E-commerce — Jewelry Designer | Ring/pendant description | GLB, USDZ | text → jewelry model → web/AR export | E0 | R | planned |
| B01 | Branding & Marketing — 3D Logo | Logo image | GLB, PNG, USDZ | logo → extruded/3D branding → render/export | E0 | B | planned |
| B02 | Branding & Marketing — 3D Icon | Icon description | GLB, PNG, USDZ | text → coherent icon asset → render/export | E0 | B | planned |
| B03 | Branding & Marketing — Brand Mascot | Brand idea | GLB, PNG, USDZ | text → mascot → render/export | E0 | B | planned |
| B04 | Branding & Marketing — 3D Text & Lettering | Word/text | GLB, PNG, USDZ | text → 3D lettering → render/export | E0 | B | planned |
| B05 | Branding & Marketing — 3D Profile Avatar | Profile photo | GLB, PNG, USDZ | photo → avatar → render/export | E0 | B | planned |

## Additional templates required by the master mandate: 15

| ID | Template | Input | Target output | Workflow target | Engine / licensing | Acceptance | Status |
|---|---|---|---|---|---|---|---|
| X01 | Custom magnet | Photo + optional PNG/JPEG logo/text and insert dimensions | STL, 3MF | compose optional logo/text into image relief → shallow relief and bounded backside insert pockets → print prep | shared bounded image composition, relief, licensed font mask and manifold Boolean engines; no model weights | X | automated validation complete: synthetic tests verify content-addressed logo composition/provenance, closed STL, unchanged source photo/logo, STL/3MF pockets and invalid/missing input rejection; Greek/Cyrillic text with IBM Plex Sans checks glyph coverage; physical insert fit and slicer acceptance remain |
| X02 | Keychain | Text or PNG/JPEG logo and dimensions | STL, 3MF | dimensions + text/logo image → attachment loop and body + raised/recessed text or bounded grayscale logo relief → print prep | shared bounded image/font relief and Manifold union/difference | X | automated validation complete: tests cover text and logo paths, source preservation, attachment-hole clearance, closed STL and 3MF; optional text uses the shared licensed font selector; physical strength and hardware fit remain |
| X03 | Nameplate | Text/font/dimensions | STL, 3MF | selected licensed font → raised/recessed plate → print prep | shared bounded Aileron CC0 and IBM Plex Sans SIL OFL 1.1 font engine | X | automated validation complete: synthetic API regression generates Latin, Greek and Cyrillic text with IBM Plex Sans SemiBold, verifies ID/family/license provenance and checks the reopened STL for closed topology and 100×30×3 mm bounds; unsupported glyphs fail request validation without substitution; external slicer and physical acceptance remain |
| X04 | Multicolor wall sign | Supported Latin, Greek or Cyrillic text, selectable font, dimensions and two colors | 3MF | text → bounded raised lettering on a solid panel → per-facet material assignment → slicer review | shared licensed font engine; 3MF base materials, with no texture-based color claim | X | automated validation complete: emits closed millimeter mesh with body and raised-letter facet materials and fit report; test verifies IBM Plex Sans Bold provenance using Greek/Cyrillic text; representative slicer and physical print checks remain |
| X05 | Coaster | Diameter, body thickness, rim height, rim width, optional PNG/JPEG artwork and text | STL, 3MF | parameters/image → raised-rim body + bounded grayscale relief and optional raised or recessed text → print prep | shared bounded image relief, licensed font mask and Manifold union/difference | X | automated validation complete: synthetic tests cover both lettering styles, bounded grayscale artwork, unchanged source, closed STL and 3MF; optional text uses the shared font selector; physical cup-fit and slicer acceptance remain |
| X06 | Lightbox | PNG/JPEG image, panel width, perimeter border/relief, optional corner-hole diameter, rear-shell depth/wall, paired cable-exit width/height, paired light-strip width/thickness and paired left-side service-opening width/height | STL, 3MF | image → grayscale diffuser panel → optional rear shell, four mounting through-holes, side cable exit, left-side service opening and dimensioned inside-floor strip channel → fit review | local deterministic Pillow height field plus shared Apache-2.0 Manifold Boolean engine; no external model weights | X | automated validation complete: bounded closed panel and enclosure report optional holes, cable exit, strip-channel orientation/dimensions and remaining floor, and service-opening dimensions with explicit no-cover status; actual strip/wiring compatibility, electrical design, strain relief, enclosure strength, hardware and physical/slicer acceptance remain open |
| X07 | Layered filament relief | PNG/JPEG, palette, base color, dimensions and resolution | 3MF | image → bounded brightness quantization → closed layered mesh with facet material assignments → slicer review | deterministic Pillow resampling and local indexed-mesh 3MF exporter; no model weights | X | partial: bounded 32–64-cell output, 2–4 distinct relief colors, base color, progress, cancellation and staged no-overwrite publication are implemented. Automated topology/material and authenticated service tests pass. Slicer acceptance remains open. |
| X08 | Photo bust | Portrait photos | STL, 3MF | photos → bust/base → print prep | local adapter TBD; license review required | X | planned |
| X09 | Trophy | Base, stem, cup and wall dimensions; optional handle projection/tube, supported Latin/Greek/Cyrillic inscription, lettering style, font and depth | STL, 3MF | dimensions → single-piece cup with optional fused handles and raised or recessed plaque lettering → measured fit report | Local parametric CPU geometry, shared licensed font-mask and Apache-2.0 Manifold Boolean engine; no copied assets | X | automated validation complete: closed cup, optional handles and bounded raised/recessed text; API reports actual three-axis bounds, including handle overhang beyond the cup rim. Greek inscription with IBM Plex Sans, STL/3MF and cancellation checks pass. Structural strength, slicer and physical acceptance remain open. |
| X10 | Dimension-driven replacement part | Spacer/bore dimensions, optional closed SVG sketch profile with one circular bore, diametral clearance and optional flange dimensions | STL, 3MF | dimensions/SVG profile → cylindrical spacer, fused flanged bushing or extruded custom profile → measured fit report | Local parametric CPU geometry plus the shared bounded SVG and Apache-2.0 Manifold engines | X | partial: cylindrical spacer and fused flange report measured bounds, target bore, diametral clearance and radial wall. An optional SVG profile is limited to one outer contour and one circular bore that matches nominal bore plus clearance; profile width scales to the requested width and the minimum wall is checked. Source digest, STL bounds and parsed millimeter 3MF bounds are tested. STEP input and physical fit remain |
| X11 | Gridfinity organizer | Grid-cell dimensions, height units, bounded mating-foot clearance, wall/floor thickness, compartment counts and optional screw bores | STL, 3MF | parameters → manifold union of 42 mm-pitch body, per-cell feet and optional stacking lip → magnet-pocket / optional screw-bore difference → body/foot/baseplate-socket fit report | Original geometry plus Apache-2.0 `manifold3d==3.5.4`; dimensions use the [Gridfinity community design reference](https://gridfinity.xyz/specification/) and [independent dimension summary](https://kapycad.com/en/academy/standards/gridfinity), reviewed 2026-12-24. No reference code or assets copied. | X | automated validation complete: 1×1 through 3×3; nominal body stays 42n−0.5 mm (fixed 0.5 mm inter-bin gap); configurable 0.1–0.5 mm per-side clearance tunes only the foot/mating envelope and both are reported; 42 mm pitch, documented foot and socket profiles, optional 4.4 mm stacking lip, four 6.5 × 2.4 mm magnet pockets per cell at ±13 mm, optional 3 mm × 6 mm M3 bores, 7 mm units and repeatable STL/3MF. Native typed recipe accepts UI parameters and mirrors service bounds. Representative baseplate/slicer and physical acceptance remain open. |
| X12 | Stencil | SVG or PNG/JPEG contours, extrusion dimensions, bounded root/group/shape transforms and optional bridge width | Reviewable SVG, STL, 3MF | threshold/filter raster → validate nested contours → flatten bounded curves/arcs and compose affine transforms → extrude and Boolean through-holes/islands → optionally bridge islands → export print mesh; save SVG separately for review | Shared bounded raster tracer, SVG geometry and Boolean engines; no model weights | X | automated validation complete: up to 16 closed polygon/polyline/path contours with bounded quadratic/cubic and elliptical-arc flattening, root/group/shape matrix/translate/scale/rotate/skew functions, and raster-derived contours export STL/3MF; nested contours produce through-holes and depth-two islands follow even-odd fill. Direct raster and SVG workflows support optional island bridges. Restricted inline/local class CSS supports fill and fill-rule; shape lengths support percentages against viewBox/viewport plus em/ex/rem. The focused SVG selection passed 15/15, including CSS-class filled polylines. The complete Studio service suite passed 253/253 after the X14 cable-notch increment. Physical fit and slicer acceptance remain open. |
| X13 | Multicolor logo | Logo/palette | 3MF | logo → bounded nearest-palette raster cells → closed color shells and fit report | Original local CPU geometry; no model weights | X | partial: bounded 32–96-cell, 20–200 mm plaque with separate base and up to four palette materials, progress, cancellation and staged no-overwrite 3MF publication. Automated closed-shell/material and authenticated service tests pass. Slicer and physical validation remain open. |
| X14 | Phone stand | Stand dimensions/angle, optional device width/thickness/clearance and cable-notch width | STL, 3MF | parameters → stand geometry with optional centered front-lip cable notch → optional declared-device clearance report | local profile extrusion and bounded Apache-2.0 Manifold difference; STL/3MF and dimension-only fit reporting | X | automated validation complete: optional 6–24 mm notch opens through the front lip into the slot, preserves at least 5 mm of stand on each side and exports as a closed solid; tests check notch plane locations, unchanged outer bounds, decreased volume, 3MF bounds, legacy recipes and cancellation. The UI reports measured/requested device clearance and notch dimensions. Connector fit, stability and representative slicer acceptance remain open |
| X15 | Decorative insert | Opening dimensions/pattern | STL, 3MF | dimensions/style → insert geometry → fit check | local patterned height field | X | automated validation complete: diamond and ribbed STL/3MF inserts preserve declared dimensions/clearance, package integrity and cancellation cleanup. Physical fit against a representative opening remains open |

## Source and status rules

The reference page describes templates as saved recipes composed from its AI tools, with varied photo, multi-photo, sketch, text and logo inputs. Its category summaries state STL/3MF for printing; FBX/GLB/PNG/MP3 for game templates; GLB/USDZ for product; and GLB/PNG/USDZ for branding. Engines and license terms are not consistently identified per template on the catalog page. Before selecting local engines, verify each engine's code, model-weight and output-license terms, commercial-use restrictions, attribution, and deployment constraints. Never copy reference prompts, images, sample assets or branding.

Change a row from **planned** only when the corresponding workflow is executable, has schema and input validation, creates the declared output, passes its acceptance code on recorded fixtures, stores provenance/source relations, and documents the chosen engine and license. If an engine, GPU, slicer or AR device is unavailable, record **blocked** with the exact gate; do not mark the catalog entry implemented merely because it appears in a gallery.
