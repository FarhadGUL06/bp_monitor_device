# Hardware design files

Board revision v1.0 (silkscreen "BP Monitor Base v1.0" / "BP Monitor Aux v1.0"), the
revision of the tested prototypes. Licence: CERN-OHL-P-2.0.

## Folders

| Path | Content |
| --- | --- |
| `base_pcb/` | Base board (60 × 75 mm, 2 layers): carries the three Honeywell FMA force sensors, the 1.8 V regulator and the ESP32-C6 Sparrow connector (JP1) |
| `aux_pcb/` | Optical board (40 × 40 mm, 2 layers): MAX30102 PPG sensor and BSS138 I²C level shifters, on the floating stage |
| `<board>/BP_Monitor_*.f3z` | Complete Fusion project (schematic, board, 3D) |
| `<board>/*.fsch`, `*.fbrd` | Fusion electronics schematic and board |
| `<board>/*.sch`, `*.brd` | The same design in EAGLE format |
| `<board>/schematic.pdf` | Printable schematic |
| `<board>/BOM_*.csv` | Bill of materials with suppliers and prices (as in the article) |
| `<board>/BP_Monitor_*.csv` | Parts list exported from Fusion (all part attributes) |
| `<board>/jlcpcb-2layers.dru` | JLCPCB 2-layer design rules used for DRC |
| `<board>/manufacturing/gerber/` | Gerber RS-274X layers and Gerber job file |
| `<board>/manufacturing/drill/` | Excellon drill file |
| `<board>/manufacturing/assembly/` | Pick-and-place (front/back) and component list from the CAM job |
| `<board>/manufacturing/BP_Monitor_*_gerber_drill.zip` | Gerber + drill files in one ZIP, ready to upload to a PCB manufacturer |
| `3d_models/base_pcb/`, `3d_models/aux_pcb/` | STEP / STL / 3MF of the assembled boards |
| `3d_models/metal_plates/plate_1..3/` | STEP / STL / 3MF of the three CNC aluminium plates |
| `3d_models/final/` | Full assembly, including the three guide stifts and the M3/M2 fasteners |

## Ordering the boards

1. Upload `manufacturing/BP_Monitor_Base_gerber_drill.zip` and
   `manufacturing/BP_Monitor_Aux_gerber_drill.zip` to a PCB manufacturer
   (2 layers, 1.6 mm FR-4, standard options; the layouts pass the JLCPCB 2-layer design
   rules in `jlcpcb-2layers.dru`).
2. Order the components from `BOM_Base.csv` and `BOM_Aux.csv`. The force sensors are
   FMAMSDXX015WCSC3 (15 N), as in the design files and parts lists; only the library
   footprint is named FMAMSDXX025WCSC3_HNW (25 N variant, same package and pinout).
3. For machine assembly, use the files in `manufacturing/assembly/`. The prototypes
   were assembled by hand (assembly steps in the article).

## Ordering the plates

Order `plate_1.step`, `plate_2.step` and `plate_3.step` from a CNC service: aluminium
6061, bead-blasted, the manufacturer's default general tolerance ISO 2768-m. The hole
sizes and fits are listed in the article (table of plate holes).

Mechanical parts (see `3d_models/final/`): three stainless steel stifts Ø2.5 × 16 mm,
four M3 × 6 mm pan head screws (e.g. McMaster-Carr 90116A151), two M2 × 14 mm countersunk
screws (92010A802) with two M2 nuts (90591A265).
