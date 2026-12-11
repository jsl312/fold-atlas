# Fold Atlas (Agentic Final Project)

**English** · [한국어](README.ko.md)

A catalogue web page that follows folding patterns all the way to architectural elements.
Pick a pattern to fold and turn it in 3D; each element made from it comes with its own information, Blender renders and a Revit family.

## Showroom web page (final deliverable)

| Item | Details |
|---|---|
| View online | **https://jsl312.github.io/fold-atlas/06_visuals/web/** (GitHub Pages) |
| Open locally | Download the repository and open `06_visuals/web/index.html` in Chrome or Edge. Runs with no install, no server and no internet |
| Language | English by default; switch with EN · 한국어 at the top right |
| Intro video | `09_video/out/Fold_Atlas_intro.mp4` (how it is made: `09_video/README.md`) |
| Not included | Blender source files (.blend), demo zips, people and furniture assets, because of GitHub's 100 MB per-file limit and the RenderPeople no-redistribution licence |
| Third-party material | three.js r128 (MIT), furniture and plants from Poly Haven (CC0), people from RenderPeople free samples (in rendered images only), music "Inspired" by Kevin MacLeod (CC BY 4.0) |

### In the showroom

- **Walk**: scroll through one building with a folding element in each space: entrance (facade louver) → café (pendant) → lounge (stool table) → canopy hall (ceiling canopy) → reading room (curved partition) → shop (folding shelf) → exit. The walk loops back to the entrance.
- **Scenes**: click a space to see its element in several states.
- **3D simulator**: click the element in a scene to fold and unfold it, change its shape parameters, see inside, or compare it with a 1.7 m person.
- **Outputs**: save a parameter file that builds the same shape as a Revit family (pyRevit), and cutting sheets (SVG / DXF) for paper or sheet models.

## Current direction

| Item | Details |
|---|---|
| Final deliverable | A web page centred on the viewer (like Origami Simulator) |
| Patterns | Four, Yoshimura, Kresling, Kirigami and Miura-ori, with seven elements (fixed 2026-12-02; Waterbomb dropped; [allocation](02_research/패턴별_요소_배분.md)) |
| Per element | Basic information such as material and how it moves, Blender renders, a parametric Revit element |
| Linking the three tools | One parameter file exported from the web page is read by both the Blender and Revit scripts |
| Design | Exhibition feel: forms lit against a dark background |
| Tools | Blender 5.2, Revit 2027, pyRevit |

The earlier direction, a pavilion designed for a chosen site (outdoor lawn, indoor lounge), is on hold. Its calculations and research now feed into the element pages.

## Work stages

| Stage | Work | Status |
|---|---|---|
| 1 | Shared parameter file format | Done |
| 2 | Web 3D viewer (Yoshimura) | Done |
| 3 | Element definitions, two per pattern. Yoshimura: curved partition, ceiling canopy | Both done (canopy redone as a downward curve) |
| 4 | Blender renders | Done for the curved partition, ceiling canopy, Kresling pendant, stool table, Kirigami facade louver, display shelf and Miura acoustic curtain wall |
| 5 | Revit (pyRevit scripts) | All seven elements done; confirmed running in Revit 2027 |
| 6 | Merge into one page | Done, including a scenario of its own for each element (lounge, canopy hall, pendant hall, pop-up gallery lounge) |
| 6-1 | Model cutting sheets (SVG, DXF) | Done. Yoshimura and Kresling are saved at a chosen scale, sheet size and glue-tab width. Kirigami saves one sheet (slits, ligaments, wire holes) at 1:1 or a model scale. The display shelf draws the slits between ribbons, the 180° folds and rivet holes, splitting into two stock PP sheets (3000 × 1500) at 1:1. The Miura acoustic curtain is one fabric sheet (creases, tile positions) and 504 felt tiles (10 felt sheets at 1:1). Checked by calculation; opening in laser software and real cutting not yet done |
| 7 | Repeat for the next patterns | Kresling: 3D viewer; pendant design sheet, renders, Revit family, pendant hall layout, comparison video and persona test; stool table design sheet, renders, Revit family, gallery lounge layout, comparison video and persona test, all done. Kirigami: 3D viewer; entrance facade louver (two-storey skin, automatic control) design sheet, renders and Revit family; pop-up display shelf (one-sheet honeycomb) design sheet, renders and Revit family, all done. Miura-ori: 3D viewer; acoustic curtain wall (ceiling rail; absorbs when spread, reflects when gathered) design sheet, renders and Revit family, all done |

## Folders

| Folder | Contents |
|---|---|
| `00_brief/` | Assignment brief |
| `01_weekly/` | Weekly progress notes |
| `02_research/` | Pattern catalogue, case research, verification, reviews from the earlier direction |
| `03_tools/` | Earlier tools (crease-pattern generator, layout plan, etc.) |
| `04_patterns/` | Atlas data: `atlas.json` (pattern order), a folder per pattern (pattern card, element specs, parameter files), scenario layouts (one per element: lounge, canopy hall, pendant hall, gallery lounge) |
| `05_models/` | Blender and Revit scripts and models |
| `06_visuals/` | Renders, video, presentation material, and the showroom web page (`06_visuals/web/`) |
| `07_site/` | The Fold Atlas catalogue web page |
| `08_simulation/` | Reactions of 150 personas. The same 150 people are used for the lounge (tipping), canopy hall (reach, reverberation, wire loads), pendant hall (reaching the ring, head height, glare, hanging loads) and gallery lounge (tipping force, carrying between modes, storage, eye level) |
| `09_video/` | The intro video, made with Remotion |

## Key documents

The documents below are written in Korean.

- [Presentation script](발표_대본.md): scope of discussion, scope of work, demo order, expected questions
- [Demo guide](시연_안내.md): how to open it on another computer
- [Structure rules: pattern / element / scenario, checklist for a new pattern](00_brief/구조_규약.md)
- [Web deliverable and parameter file format](07_site/README.md)
- [Rules and limits of the model cutting sheets](07_site/README.md#모형-재단-도면)
- [Persona reaction simulation](08_simulation/README.md)
- [Lounge application](02_research/라운지_적용.md): five partitions and six zones, walkthrough comparison with ordinary partitions, rough acoustics
- [Canopy hall application](02_research/캐노피홀_적용.md): four canopies and five zones, walkthrough comparison with an ordinary fabric sail, persona test
- [Pendant hall application](02_research/펜던트홀_적용.md): the Kresling pendant's own scenario: five zones, five sizes by use, four lengths, comparison video with a cylindrical pendant, persona test
- [Gallery lounge application](02_research/갤러리라운지_적용.md): the stool table's own scenario: three modes (everyday, exhibition, reception), 18 units against 40 ordinary pieces of furniture, carrying between modes, comparison video, persona test
- [Kirigami entrance facade louver design](02_research/kirigami_louver_설계.md): geometry model (rigid slats, ligaments), entrance skin (7 bays × 2 storeys), automatic control (sun tracking, patterns), sun and wind calculations, renders, Revit family
- [Kirigami pop-up display shelf design](02_research/kirigami_shelf_설계.md): one-sheet honeycomb (slits between ribbons, 180° folds at the double walls), geometry model (one wall angle), 90° lock, load and deflection, renders, Revit family
- [Miura-ori acoustic curtain wall design](02_research/miura_acoustic_설계.md): rigid Miura model (one fold angle), one sheet hung from a ceiling rail, meeting (spread) and lecture (gathered), gaps between felt tiles and fabric hinges, weight and wire forces, acoustic basis
- [Kresling proposals](02_research/Kresling_활용_제안.md): research, four candidates, the two chosen elements (pendant, stool column)
- [Curved partition design](02_research/곡면파티션_설계.md): working principle, structural options, materials, open decisions
- [Folding pattern catalogue](02_research/접이패턴_카탈로그.md): 12 patterns folded and compared by space type
- [Case research](02_research/사례_리서치.md): 6 research projects and 6 built works
- [Verification: standing walls and the Kresling tower](02_research/검증_벽과_타워.md): wind calculations and simulator checks
- [Week 1 notes](01_weekly/week01.md), [Week 2 notes](01_weekly/week02.md)

### Earlier direction (on hold)

- [Indoor shift review](02_research/실내_전환_검토.md): roles of folding elements indoors, benefits and risks
- [Layout plan](02_research/배치_계획.md): outdoor lawn scheme
- [Site review](02_research/대지_검토.md): the lawn in front of the central library

## Links

- Origami Simulator: https://origamisimulator.org/
- Origami Simulator source: https://github.com/amandaghassaei/OrigamiSimulator
