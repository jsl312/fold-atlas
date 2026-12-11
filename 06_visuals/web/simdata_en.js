/* English text for the element pages in simdata.js (the specs from 04_patterns). Only the fields the simulator page
   shows are here; numbers, images and diagrams come from simdata.js. When LANG is "en" (i18n.js) these are merged
   over SIM_DATA: objects key by key, arrays and strings replaced whole. Keep in step with the Korean specs. */
(function(){
const BIM_ROWS = (now, update, calc) => [["Changes at once", now], ["Changes with Update Family", update], ["Calculated", calc]];
const MAT_NOTE = "The swatches are Blender renders, not photographs of real samples.";
const EN = {
"sim/kresling/column.json": {
  name: "Stool table that changes height",
  tag: "Standing",
  lead: "Fully folded it is a stool; open one layer at a time and it becomes a side table, a display plinth and a high table. Hold the top, twist and lift: one layer untwists, grows 0.20 m and clicks into place. Four pieces of furniture in one, so the same spot serves different uses through the day.",
  chips: [
    ["0.45 · 0.65 · 0.85 · 1.05", "m", "Self-locking heights"],
    ["0.40", "m", "Diameter (hexagon)"],
    ["3", "layers", "0.20 m per layer"],
    ["4.4", "%", "Peak strain while snapping"],
    ["25", "kg", "Total weight (base 18.5)"],
    ["59", "N", "Force that tips the high table"]
  ],
  materials: [
    {img: "renders/mat_pp.jpg", part: "Skin", name: "Polypropylene sheet 1.0 mm", note: "The pendant's material (0.35 mm), only thicker. Scored and folded. The 4.4% stretch while snapping is 54% of its yield strain (about 8%). It gives the shape, the twist and the click"},
    {img: "renders/mat_plywood.jpg", part: "Layer rings and top", name: "Birch plywood: rings 12 mm, top 25 mm with felt", note: "One hexagonal ring between each pair of layers, 4 in all. The top is a hexagon slightly larger than the rings: the seat and the table surface"},
    {img: "renders/mat_steel.jpg", part: "Core and base", name: "Three telescoping steel tubes (38 / 31 / 25 mm) and a 12 mm steel disc", note: "The central core carries people and objects. It has a notch at each stop height where a spring latch catches. The 0.50 m base disc keeps it from tipping"}
  ],
  materials_caption: MAT_NOTE,
  structure: {
    caption: "The skin gives shape and stops, the core carries the load",
    notes: [
      ["Action", "Hold the top, twist and lift: the top layer opens from 0.137 m to 0.336 m high while untwisting 86°. Press down and twist back to fold it again"],
      ["Stops", "A layer's panels keep their true shape only when fully open or fully folded. In between they must stretch up to 4.4%, so the stool clicks into four heights. At the same moment the core latch catches its notch"],
      ["Load", "A Kresling skin does not fold flat (a folded layer is 0.137 m), so the skin does not carry the seat load. The three steel tubes take it from the top down to the base; being round tubes, they work even as the top turns"],
      ["Core space", "A folded layer's panels come within 30 mm of the axis. So the widest tube is 38 mm across, 9.6 mm clear of the panels"],
      ["Rings", "The creases between layers keep their 0.20 m length in both states and all the way between. So plywood hexagon rings do not block the fold. Their edges stand 2–3 mm proud of the skin, reading as lines of wood between layers"],
      ["Tipping", "The base disc (0.50 m, 18.5 kg) is most of the weight. The higher it stands, the easier it tips: 59 N (lifting about 6 kg) tips the high table. The top lies inside the base, so sitting on the edge of the top does not tip it"]
    ]
  },
  performance: [
    ["Height", "Fully folded 0.45 m (stool) / one layer open 0.65 m (side table) / two 0.85 m (display plinth) / fully open 1.05 m (high table). Includes the 15 mm base and 25 mm top"],
    ["Weight", "About 25 kg (base 18.5, core 2.5, top 2.1, rings 1.2, skin 1.1)"],
    ["Tipping force", "Pushing the edge of the top sideways: 138 / 96 / 73 / 59 N (lowest stop first)"],
    ["Sitting on the edge", "1000 N (about 100 kg) on the edge of the top: does not tip. 220 N·m in the thinnest tube, 215 MPa (61% of the steel's 355 MPa yield)"],
    ["Strain", "Peak 4.35% while snapping (near a layer height of 0.26 m). 54% of PP's yield strain"],
    ["Core clearance", "9.6 mm (a folded layer's panels come within 30 mm of the axis)"],
    ["Flat pattern", "One PP strip: a parallelogram 1.20 m wide and about 1.03 m high"]
  ],
  bim: {
    title: "Revit family",
    caption: "A Generic Model family from the same parameter file",
    steps: [
      "Press <b>Save parameters</b> below to save the file <b>kresling_column.json</b>. A ready-made file is in 04_patterns/kresling/ (stool fully folded)",
      "In Revit, on the FoldAtlas tab, Kresling panel, press <b>Stool Family</b> and pick that file",
      "The family <b>FoldAtlas Stool 01</b> is placed at the level origin: the centre of the base, standing on the level",
      "To change the height, set <b>Open Layers</b> (0–3) in Type Properties and press <b>Update Family</b>. Layers open from the top; Height and Use come out as calculated values"
    ],
    params: BIM_ROWS("Skin Thickness, Skin Material, Wood Material, Steel Material, Felt Material, Show Core",
      "Open Layers, Sides, Radius, Layers, Open Twist, Closed Layer Height",
      "Height, Use, Lowest Height, Highest Height, Open Layer Height, Core Clearance"),
    note: "In a test outside Revit (a mock of the Revit API), every setting of 0–3 open layers built 46 solids (36 skin panels, 4 plywood rings, top and felt 2, base 1, steel tubes 3) without failure, with heights of 0.450 / 0.650 / 0.850 / 1.049 m, as calculated. Core Clearance is the narrowest gap between core and skin over the whole fold (9.6 mm); a warning appears if a size change takes it below 0. Confirmed running in Revit 2027 (12-04)."
  }
},
"sim/kresling/pendant.json": {
  name: "Pendant that changes length",
  tag: "Hanging",
  lead: "Light inside a Kresling tube hung from the ceiling. Push the bottom ring up and the layers twist and click shut one by one from the top; pull it down and they open one by one. Four lengths without touching the cable. For interiors.",
  chips: [
    ["1.36 ↔ 0.23", "m", "Length (open ↔ folded)"],
    ["4", "stops", "Self-locking lengths"],
    ["0.60", "m", "Diameter (hexagon)"],
    ["0.35", "mm", "PP sheet thickness"],
    ["2.0", "kg", "Total weight"],
    ["6.6", "N", "Per wire (3 wires)"],
    ["4.4", "%", "Peak strain while snapping"]
  ],
  materials: [
    {img: "renders/mat_pp.jpg", part: "Skin", name: "Translucent polypropylene sheet 0.35 mm", note: "About 0.32 kg/m². The creases are scored and folded, as in many folded lampshades. The 4.4% stretch while snapping is 55% of its yield strain (about 8%)"},
    {img: "renders/mat_aluminium.jpg", part: "Layer rings and top ring", name: "Aluminium flat bar 15 × 3 mm, hexagonal rings", note: "One between each pair of layers, 4 in all. The ring creases keep their length in both states, so the rings can be rigid. The LED module mounts on the top ring"},
    {img: "renders/mat_stainless.jpg", part: "Suspension", name: "Stainless steel wire 1.5 mm", note: "From three corners of the top ring to the ceiling. The same wire as the canopy"}
  ],
  materials_caption: MAT_NOTE,
  structure: {
    caption: "Each layer stops in only two places",
    notes: [
      ["Action", "Push the bottom ring up and a layer shortens from 0.45 m to 0.075 m while twisting 80°; the hand pushes and turns the ring. Pull down and it unwinds"],
      ["Stops", "A layer's panels keep their true shape only when open or folded. In between they must stretch up to 4.4%, so the layer does not pass through on its own"],
      ["Order", "Layers fold from the top. Folded layers gather under the top ring while the open tube rises unchanged. If all layers were equal, the bottom layer, carrying the least weight (4.5 / 9.0 / 13.5 N), would fold first, so the upper layers get deeper scores to snap at lower force. The difference between layers must exceed the weight difference (4.5 N per layer); this needs a physical test"],
      ["Rings", "The creases between layers keep their 0.30 m length in both states and all the way between. So rigid hexagon rings do not block the fold, and each layer stays a true hexagon"],
      ["Light", "The LED is fixed to the top ring, so the cable never has to stretch as the length changes. The bottom is open, throwing light on the table, and the sides glow softly through the PP"]
    ]
  },
  performance: [
    ["Weight", "About 2.0 kg (PP skin 0.78, 4 rings 0.79, LED and driver on the top ring 0.45)"],
    ["Wire load", "6.6 N on each of 3 wires; 9.9 N if one fails"],
    ["Lowest point", "With the top ring at 3.0 m: 1.64 / 2.02 / 2.40 / 2.77 m. The lowest stop is 0.89 m above the table"],
    ["Headroom", "The lowest stop (1.64 m) is at head height for a standing person. Hang it over tables only"],
    ["Strain", "Peak 4.4% while snapping (at a layer height of 0.32 m). 55% of PP's yield strain"],
    ["Holding folded", "If a layer opened by itself, the weight below would drop 0.38 m: about 5.1 J for the top layer to resist. Since layers fold from the top, the softest layer, at the top, carries the most weight"],
    ["Storage", "Fully folded: a hexagonal drum 0.23 m high"]
  ],
  bim: {
    title: "Revit family",
    caption: "A Generic Model family from the same parameter file",
    steps: [
      "Press <b>Save parameters</b> below to save the file <b>kresling_pendant.json</b>. A ready-made file is in 04_patterns/kresling/ (fully open, top ring 3.0 m, ceiling 4.5 m)",
      "In Revit, on the FoldAtlas tab, Kresling panel, press <b>Pendant Family</b> and pick that file",
      "The family <b>FoldAtlas Pendant 01</b> is placed at the level origin: the floor right below the pendant. The top ring hangs at Top Height and 3 wires rise to the ceiling",
      "To change the length, set <b>Closed Layers</b> (0–3) in Type Properties and press <b>Update Family</b>. Layers fold from the top; the lowest point comes out as a calculated value"
    ],
    params: BIM_ROWS("Skin Thickness, Skin Material, Ring Material, Wire Material, Show Wires",
      "Closed Layers, Sides, Radius, Layers, Open Twist, Closed Layer Height, Top Height, Ceiling Height",
      "Length, Lowest Point, Open Length, Closed Length, Open Layer Height, Wire Length"),
    note: "In a test outside Revit (a mock of the Revit API), every setting of 0–3 folded layers built 49 solids (36 skin panels, 4 rings, top plate and LED housing 2, wires, grippers and ceiling cups 7) without failure, with lowest points of 1.638 / 2.017 / 2.396 / 2.775 m, as calculated. The skin is drawn at least 1 mm thick instead of the real 0.35 mm. Confirmed running in Revit 2027 (12-04)."
  }
},
"sim/yoshimura/canopy.json": {
  name: "Ceiling canopy",
  tag: "Hanging",
  lead: "Hang the sheet by its two long edges only, and its weight pulls the middle down into a sail-like curve. It stops at the angle where its grooves close, so the groove width sets the shape, and the folds give a grain that a fabric sail lacks. For interiors with a 4.5 m ceiling.",
  chips: [
    ["3.98 × 2.51", "m", "Width × length (arch 120°)"],
    ["9", "mm", "PET felt panel thickness"],
    ["120", "°", "Arch angle, set by the closing grooves"],
    ["1.7 / 1.4", "mm", "Groove width (diagonal / horizontal)"],
    ["2", "pieces", "2.4 × 2.52 m each, joined at the lowest row"],
    ["23", "kg", "Total (with hangers)"],
    ["38", "N", "Per wire (6 wires)"]
  ],
  materials: [
    {img: "renders/mat_felt.jpg", part: "Panels and hinges", name: "PET felt 9 mm", note: "About 1.8 kg/m². Absorbs sound. The hinges are the 1.5 mm of the same felt left under each groove"},
    {img: "renders/mat_stainless.jpg", part: "Wires", name: "Stainless steel wire 1.5 mm with grippers", note: "0.35 m from the ceiling anchor to the edge. The grippers set the height"},
    {img: "renders/mat_aluminium.jpg", part: "Hanger plates (hidden from below)", name: "Aluminium T-plates", note: "Slotted into the middle of the edge panels' thickness; 2 mm thick. The wire leaves only through a small hole on the top face"},
    {img: "renders/mat_magnet.jpg", part: "Centre joint (hidden)", name: "Neodymium magnets and aluminium fin plates", note: "The same hidden joint as the curved partition. It joins the two pieces along the lowest row"}
  ],
  materials_caption: MAT_NOTE,
  structure: {
    caption: "Hung by the edges, shaped by the grooves",
    notes: [
      ["Hanging", "Three wires on each long edge, six in all; about 38 N per wire"],
      ["Shape", "The middle sags under its weight and the sheet folds further. At an arch of 120° the grooves close and it stops; from then on the sheet acts as one rigid piece"],
      ["Groove width", "Diagonal 1.72 mm, horizontal 1.41 mm. Narrower grooves give a shallower canopy (1.29 / 1.06 mm for 90°)"],
      ["Joint", "Split into two pieces along the lowest row, joined by magnets and fin plates. The edges carry the weight, so the joint sees almost no tension"]
    ]
  },
  performance: [
    ["Weight", "About 23 kg (felt 21.8 kg + hangers 1.5 kg)"],
    ["Wire load", "About 38 N per wire. If one lets go, its neighbour takes about 69 N"],
    ["Hinges", "About 91 N/m on the felt hinges along the edges"],
    ["Heights", "Ceiling 4.5 m, edges 4.15 m (0.35 m wires), lowest point 3.00 m"],
    ["Reach", "A 1.85 m adult jumping with an arm raised reaches about 2.86 m; the lowest point is 14 cm above that"],
    ["Fold depth", "2.0 cm (120°)"]
  ],
  bim: {
    title: "Revit family",
    caption: "A Generic Model family from the same parameter file",
    steps: [
      "Press <b>Save parameters</b> below to save the file <b>yoshimura_canopy.json</b>. A ready-made file is in 04_patterns/yoshimura/ (arch 120°, edges 4.15 m, ceiling 4.5 m)",
      "In Revit, on the FoldAtlas tab, press <b>Canopy Family</b> and pick that file",
      "The family <b>FoldAtlas Canopy 01</b> is placed at the level origin. Both edges hang at Edge Height above the level and 6 wires rise to the ceiling anchors",
      "To change the arch, set <b>Arch Angle</b> in Type Properties and press <b>Update Family</b>. The lowest point comes out as a calculated value"
    ],
    params: BIM_ROWS("Thickness, Panel Material, Wire Material, Show Wires",
      "Arch Angle (30–120°), Modules, Rows, Module Width, Panel Base Angle, Pieces, Edge Height, Ceiling Height",
      "Span, Length, Depth, Lowest Point, Wire Length"),
    note: "In a test outside Revit, arches of 90°, 110° and 120° built 216 panels plus wires, grippers and anchors without failure, with width and lowest point as calculated. Values above 120° are set to 120°, where the grooves close. The hanger plates and magnets inside the felt are not modelled. Canopy Family and Update Family also confirmed in Revit 2027 (234 solids at 120°, 0 failures, lowest point 3.0008 m)."
  }
},
"sim/yoshimura/partition.json": {
  name: "Curved partition",
  tag: "Standing",
  lead: "Stand the sheet up and it becomes a self-supporting curved wall. Its concave side becomes a place to gather. For interiors.",
  chips: [
    ["6.17 × 2.09", "m", "Width × height"],
    ["12", "mm", "PET felt panel thickness"],
    ["15.3", "°", "Fold angle of the diagonal creases"],
    ["2.8", "mm", "Groove width"],
    ["4", "pieces", "2.0 × 2.1 m each, all the same"],
    ["10 / 40", "kg", "One piece / total"],
    ["143", "N", "Push that tips it over"]
  ],
  materials: [
    {img: "renders/mat_felt.jpg", part: "Panels and hinges", name: "PET felt 12 mm", note: "About 2.4 kg/m². Absorbs sound. The hinges are the 1.5 mm of the same felt left under each groove"},
    {img: "renders/mat_steel.jpg", part: "Floor shoe", name: "Steel U-channel, black powder coat", note: "60 mm wide. Holds the sheet in position and its weight keeps it from tipping"},
    {img: "renders/mat_aluminium.jpg", part: "Top cap", name: "Aluminium U-channel", note: "24 mm wide. Holds the fold angle along the top edge. Light"},
    {img: "renders/mat_magnet.jpg", part: "Joints (hidden)", name: "Neodymium magnets and aluminium fin plates", note: "Set within the panel thickness. Magnets 8 mm across, fin plates 2 mm thick. The magnets pull the pieces together and the fin plates stop them from kinking"}
  ],
  materials_caption: MAT_NOTE,
  structure: {
    caption: "One groove is both hinge and stop",
    notes: [
      ["Action", "Folding the diagonal creases to 15.3° locks the whole sheet. The horizontal creases follow to 12.5° on their own (checked in the simulator)"],
      ["Stop", "Once a groove closes, it folds no further. Groove width: 2.8 mm for mountain folds, 2.3 mm for valley folds"],
      ["Fixing", "A floor shoe below and a cap on top hold the pose"],
      ["Joints", "Four pieces split along vertical lines, butted together with fin plates and magnets inside the panel thickness"]
    ]
  },
  performance: [
    ["Weight", "About 40 kg (assuming felt at 2.4 kg/m²)"],
    ["Tipping force", "About 143 N at the top edge; about 214 N with 20 kg added to the floor shoe"],
    ["Storage", "The four pieces stacked flat: 2.0 × 2.1 × 0.05 m, about 0.7% of the installed bounding volume"],
    ["Working range", "Arch angle 100–180°. The deeper the curve, the steadier it stands"]
  ],
  bim: {
    title: "Revit family",
    caption: "A Generic Model family from the same parameter file",
    steps: [
      "Press <b>Save parameters</b> below to save the file <b>yoshimura_partition.json</b>",
      "In Revit, on the FoldAtlas tab, press <b>Partition Family</b> and pick that file",
      "The family <b>FoldAtlas Partition 01</b> is built and placed, and an .rfa file is saved with it"
    ],
    params: BIM_ROWS("Thickness, Panel/Shoe/Cap Material, Show Floor Shoe, Show Top Cap",
      "Arch Angle, Modules, Rows, Module Width, Panel Base Angle, Pieces",
      "Span, Height, Plan Depth"),
    note: "Both buttons confirmed working in Revit 2027. A family rebuilt at an arch of 180° had the same span as the web page (5.1258 m)."
  }
},
"sim/kirigami/louver.json": {
  name: "Entrance facade louver",
  tag: "Facade",
  lead: "The entrance facade of a two-storey building, clad in 14 slit polycarbonate sheets. Each sheet's bottom bar is fixed; pulling the top bar up along vertical fins stretches the sheet and tilts its strips together into slats. Each sheet moves on its own: by day they follow the sun, and in the evening or for events the heights of the top bars draw lines and patterns across the facade.",
  chips: [
    ["8.8 × 6.9", "m", "Entrance facade (7 bays × 2 storeys)"],
    ["14", "sheets", "Including the short one over the door"],
    ["2.20 ↔ 3.07", "m", "Top bar height (0° ↔ 45°)"],
    ["0 ↔ 50", "%", "Open area seen from the front"],
    ["45", "°", "Blocks all sun above this"],
    ["6.0", "kg", "One sheet and its two bars"],
    ["2.8", "kN", "Per wire (assuming 1.0 kPa wind)"]
  ],
  materials: [
    {img: "renders/mat_pc.jpg", part: "Sheet", name: "UV-stabilised polycarbonate 1.5 mm, opaque white", note: "One 1.20 × 2.10 m sheet (1.20 × 0.70 m over the door), about 1.8 kg/m². Laser-cut slits (390 mm long, 10 mm ligaments); fold lines are half-depth scores on the front or back to suit mountain and valley. At night it glows softly with the light from inside"},
    {img: "renders/mat_aluminium.jpg", part: "Bars and vertical fins", name: "Bars: aluminium box 40 × 20 × 2; fins: aluminium 120 × 40", note: "8 fins stand from the ground to below the roof at 1.26 m spacing, giving the facade its vertical rhythm. Each fin holds a toothed belt, and each sheet has its own motor in a fin head (dark cover) at upper-floor level. The sheets hang from sliders on the bars, because stretching narrows them by up to 3.8 cm"},
    {img: "renders/mat_stainless.jpg", part: "Vertical wires", name: "Stainless steel wire 3 mm (7 × 19), 7 per sheet", note: "One per fold-line column, through the ligament holes, tensioned between the two bars. The ligaments always lie in the sheet plane, so the wires never block the fold, and they hold the sheet against the wind"}
  ],
  materials_caption: "The swatches are Blender renders, not photographs of real samples. The black lines on the sheet swatch are the laser slits.",
  structure: {
    caption: "One top-bar height sets the slat angle of each sheet",
    notes: [
      ["Action", "The bottom bar is fixed 0.10 m above the floor. A motor in the fin head at upper-floor level drives the toothed belts of the fins on either side, raising the top bar 0.87 m, from 2.20 m (closed) to 3.07 m (45°). A closed sheet covers the glazing band (0.10–2.20 m); as it opens it also covers the spandrel above"],
      ["Tilt", "Each strip has 6 slats linked by fold lines, and touches its neighbours only at the ligaments. When the sheet stretches by 1 / cos θ, every slat tilts by θ together. The slats themselves do not bend; the ligaments twist"],
      ["Weight", "The weight of the sheet and top bar (52 N) acts to shorten the sheet, that is, to close it. A motor brake holds the set height; if power fails, the sheet closes slowly. It cannot be left flapping open in the wind"],
      ["Automatic control", "Sun tracking: in the cooling season the slat angle is set 2° below the sun's profile angle, which blocks direct sun while leaving the most view out. With the sun behind the facade, 45°. On heating-season days it opens to 45° to let the sun in. For a south-facing entrance it stays at 45° all day in summer and at the equinoxes, and only moves in winter (10–27°). Facing west, it drops from 3 pm in summer"],
      ["Patterns", "In the evening and for events, each sheet's top-bar height is set on its own to draw lines across the facade: a wave (the top bars rise and fall over one wavelength) or opening toward the door (most open in the middle, closing toward the corners). Height grows as 1 / cos θ, so patterns are set by height, not by angle"],
      ["Wind", "At any tilt the ligaments lie in the sheet plane. The 7 vertical wires through them take the wind to the top and bottom bars, the bars pass it to the fins on either side, and the fins are fixed to the building at each floor"]
    ]
  },
  performance: [
    ["Size", "Facade 8.82 × 6.9 m, 7 bays × 2 storeys. The middle ground-floor bay is the door (1.1 m wide, 2.25 m high), with a short sheet above it (0.70 m folded, 0.99 m at 45°)"],
    ["Weight", "About 6.0 kg per sheet (sheet 4.54, two bars 1.45). Each motor lifts 52 N of sheet and top bar. All 14 sheets: about 80 kg"],
    ["Screening", "Closes the glazing band completely at 0°. Open to the front 15% at 22.5° and 50% at 45°"],
    ["Sun (Seoul, south-facing entrance)", "At 45° it blocks the sun at summer solstice noon (76°) and equinox noon (52.5°), and lets in 22% at winter solstice noon (29°). In sun tracking, the winter solstice slat angle is 19° at 9:00, 27° at noon and 10° at 16:00"],
    ["Sun (if the entrance faces west)", "At the summer solstice it lowers to 35° at 15:00, 24° at 17:00 and 13° at 18:00, blocking the low late-afternoon sun"],
    ["Wind", "Assuming 1.0 kPa (two storeys; to be set for the site): 2.5 kN on one closed sheet, 2.8 kN per wire (40 mm sag), half the breaking load of a 3 mm wire. Each fin takes 2.5 kN in total from the bars of its two neighbouring sheets"],
    ["Stretch", "41% at 45°. The top bar rises 0.87 m, from 2.20 to 3.07 m"]
  ],
  bim: {
    title: "Revit family",
    caption: "The whole entrance facade as one Generic Model family from the same parameter file",
    steps: [
      "Press <b>Save parameters</b> below to save the file <b>kirigami_louver.json</b>. A ready-made file is in 04_patterns/kirigami/ (7 bays × 2 storeys, opening toward the door)",
      "In Revit, on the FoldAtlas tab, Kirigami panel, press <b>Facade Family</b> and pick that file",
      "The family <b>FoldAtlas Facade 01</b> is placed at the level origin: the floor at the middle of the facade, on the sheet plane. Outside is toward -Y",
      "In Type Properties, set <b>Pattern</b> (0 same angle, 1 sun tracking, 2 wave, 3 open toward the door) and its value (Slat Angle, Sun Profile Angle, Wave Phase), then press <b>Update Family</b>. Top-bar heights (Top Bars) and Open Front come out as calculated values"
    ],
    params: BIM_ROWS("Sheet Material, Bar Material, Fin Material, Cable Material, Show Fins, Show Cables",
      "Pattern, Slat Angle, Sun Profile Angle, Wave Phase, Columns, Storeys, Column Pitch, Storey Height, Door Column, Base Height, Facets Across, Strips, Strip Width, Facet Length, Max Slat Angle, Sheet Thickness",
      "Pattern Name, Facade Width, Facade Height, Top Bars, Open Front"),
    note: "All the fold points of one strip lie on one plane perpendicular to the slats. So each strip is drawn as one solid: a single zigzag section extruded by the strip width along the slats. Drawn slat by slat it would take over 3,500 solids; this way the whole facade is 710 (560 strips, 28 bars, 24 fins and motor covers, 98 wires). In a test outside Revit (a mock of the Revit API), ten cases, including all four patterns, 0°, 19°, 45° and three storeys, ran without failure. The extruded strips differed from the web page's slats by at most 2e-15 m, and the top-bar heights matched the Blender scene. Confirmed running in Revit 2027 (12-04)."
  }
},
"sim/kirigami/shelf.json": {
  name: "Pop-up display shelf",
  tag: "Against a wall",
  lead: "Stored as a flat 2.95 m sheet; lift the top board and 18 cells stand up into a low display unit against the wall (1.75 × 0.94 × 0.30 m). One run of polypropylene sheet is divided into 6 ribbons with slits between them, left joined and folded 180° only where double walls form, so a single sheet becomes a honeycomb with no glue. As it lifts, the cells go from flat slots through hexagons to rectangles; fully open, the walls stand straight and take the load straight down.",
  chips: [
    ["1.75 × 0.94 × 0.30", "m", "Open size (with top and base boards)"],
    ["2.95", "m", "Folded length (72 mm thick)"],
    ["18 + 3", "cells", "Cells 0.25 × 0.30 m, plus 3 recesses on top"],
    ["8", "kg", "Load per cell (design)"],
    ["4.5", "×", "Buckling safety factor of the bottom walls (long-term)"],
    ["41", "kg", "Sheet 29, boards 12"]
  ],
  materials: [
    {img: "renders/mat_pp.jpg", part: "Sheet", name: "Polypropylene (PP-H) 6 mm, opaque", note: "Flat sheet 2.95 × 1.80 m. Three ribbons each are cut from two stock 3.0 × 1.5 m sheets and riveted together at the middle double wall. Fold lines are integral hinges routed down to 0.5 mm (PP takes repeated folding well); the 180° folds between ribbons are 12 mm grooves, two layers thick. The swatch is the same material render as the Kresling pendant's thin PP"},
    {img: "renders/mat_plywood.jpg", part: "Top and base boards", name: "Birch plywood 18 mm", note: "Two boards of 1.75 × 0.30 m, pinned with 4 quick-release pins each to the high double walls of the top ribbon and the flats of the bottom ribbon. The pins fix the spacing of the flats, locking the walls at 90°. To fold, pull the pins and store them separately"},
    {img: "renders/mat_aluminium.jpg", part: "Rivets and pins", name: "Aluminium blind rivets 4.8 mm (with washers), quick-release pins 8 mm", note: "Rivets at 100 mm along each double wall tie the two layers so they bend as one. The double walls stay together while folding, so the rivets never block the fold"}
  ],
  materials_caption: MAT_NOTE,
  structure: {
    caption: "One wall angle sets the shape of every cell",
    notes: [
      ["One sheet", "The flat sheet is 6 ribbons, each 0.30 m deep. Slits separate the ribbons, which are joined, folded 180°, only where two ribbons meet as a double wall (0.25 m long, 17 places). So the ribbons stack like an accordion, and as one sheet there is nothing to glue"],
      ["Opening", "At the fold lines within each ribbon (84 in all), flats (double walls, 0.25 m) and walls (0.15 m) alternate. Lift the sheet off the floor by its top board and every wall rises to the same angle: 0° is flat, hexagons in between, rectangular cells at 90° (with flats and walls of equal length, regular hexagons at 60°). Height = ribbons × wall height × sin(angle)"],
      ["Locking", "At 90° the top and base boards are pinned on. Fixing the spacing between double walls on a board fixes the wall angle, so every cell locks. 90° is the tallest pose, so without the lock the load would fold it back down"],
      ["Load path", "At 90° the walls stand straight, so the load in the cells runs down the walls straight to the floor. Each cell floor is a riveted double wall (two layers, 12 mm) spanning 0.25 m between the walls on either side"],
      ["Cells", "Rows of 4 and 3 cells alternate like a honeycomb (18 cells). The low flats of the top ribbon form 3 recesses under the top board; under the high flats of the bottom ribbon are 3 low cells, 0.15 m high"],
      ["Storage", "Pull the pins and lower the top board: the cells pass through hexagons and lie flat. Folded, the length grows from 1.75 m to 2.95 m and the thickness is 72 mm. A honeycomb gets shorter as it opens"]
    ]
  },
  performance: [
    ["Size", "Open 1.75 × 0.90 m (0.94 m with boards) × 0.30 m deep. 18 cells of 0.25 × 0.30 × 0.30 m, 3 recesses on top and 3 low cells below. Folded 2.95 × 0.30 m, 72 mm thick"],
    ["Weight", "Sheet 28.8 kg, boards 11.7 kg, 40.6 kg in all. Opening takes about 200 N (20 kg) on the top board; two people lift the two ends"],
    ["Loads", "Design load 8 kg per cell, 5 kg per top recess, 15 kg on the top board. Long-term cell floor deflection (assuming a creep modulus of 0.45 GPa) is 0.8 mm, within the limit (1/200 of the span, 1.25 mm)"],
    ["Walls", "237 N on each bottom wall. Long-term buckling load 1,066 N, a safety factor of 4.5. A 4 mm sheet gives 1.3, and 5 mm deflects beyond the limit, hence 6 mm"],
    ["Tipping", "Pushing the top edge of the empty shelf forward with 64 N (6.5 kg) tips it over. Tie it to the wall"],
    ["Sheet cutting", "Each 2.95 × 0.30 m ribbon fits a 3.0 × 1.5 m stock sheet. Two sheets, 58 slits, 17 folds of 180°"]
  ],
  bim: {
    title: "Revit family",
    caption: "One shelf as a Generic Model family from the same parameter file",
    steps: [
      "Press <b>Save parameters</b> below to save the file <b>kirigami_shelf.json</b>, including the current wall angle on the slider. A ready-made file is in 04_patterns/kirigami/ (90°, locked)",
      "In Revit, on the FoldAtlas tab, Kirigami panel, press <b>Shelf Family</b> and pick that file",
      "The family <b>FoldAtlas Shelf 01</b> is placed at the level origin: the floor at the middle of the shelf. The wall side (back) is +Y, the open front of the cells is -Y",
      "Set <b>Wall Angle</b> in Type Properties and press <b>Update Family</b> to show it opening or stored. The smallest value is the stored pose set by the sheet thickness (4.6°). Width, height, cell height and state (Stored, Opening, Locked) come out as calculated values"
    ],
    params: BIM_ROWS("Sheet Material, Board Material, Pin Material, Show Boards, Show Fold Edges",
      "Wall Angle, Flats Per Ribbon, Ribbons, Cell Width, Wall Height, Depth, Max Wall Angle, Sheet Thickness, Board Thickness",
      "Shelf Width, Shelf Height, Locked Width, Closed Length, Cell Height, Cells, State"),
    note: "A ribbon's section is the same all the way through its depth. So each ribbon is drawn as one solid: its folded section (given the sheet thickness) extruded through the depth. The geometry model has zero thickness, so, as in the renders, each sheet is moved half a thickness into its ribbon so the two layers of a double wall touch. At the defaults there are 29 solids (6 ribbons, 17 fold edges of 180°, 2 boards, 4 pins). Rivets and base-board pins are not drawn. In a test outside Revit (a mock of the Revit API), nine cases including 90°, 60°, 30°, stored and changed sizes ran without failure; section centrelines differed from the core geometry by at most 3e-17 m, and the gap between the two layers of a double wall was 0. Confirmed running in Revit 2027 (12-04)."
  }
}
};
if (window.LANG === "ko" || !window.SIM_DATA) return;
const merge = (a, b) => {
  for (const k of Object.keys(b)){
    const v = b[k];
    a[k] = v && typeof v === "object" && !Array.isArray(v) && a[k] && typeof a[k] === "object" && !Array.isArray(a[k]) ? merge(a[k], v) : v;
  }
  return a;
};
for (const key of Object.keys(EN)) if (SIM_DATA[key]) merge(SIM_DATA[key], EN[key]);
})();
