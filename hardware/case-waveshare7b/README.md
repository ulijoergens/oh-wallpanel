# Desk wedge for the Waveshare ESP32-S3-Touch-LCD-7B

A desk case for the touch version of the 7" board. The glass, with its black border, is the top of the case. There is no bezel: the wedge only encloses what is behind the glass. It sits on the table with the screen rising 15° towards the back. Both parts print without supports.

![front](preview_front.png)

| File | Part | Print orientation |
|---|---|---|
| `shell.stl` | Wedge walls hidden under the glass: they start 1.5 mm inside the glass edge (corner radius matched to the glass, 7.88 mm) and lean another 2 mm inwards down to their foot (front and sides; the rear wall is vertical, the buttons sit just inside it). A 3 mm lip under the glass border (a fine staircase, ≤ 45° on the printer) takes a foam or VHB strip. The walls stand on the base plate. The rear wall has the BOOT/RESET tongues, vent slots and the cable notch. 190 × 104 × 37.6 mm. | base down, as exported |
| `base_plate.stl` | Ends 0.4 mm inside the walls' foot, so it never sticks out. The shell stands on it, and a low ridge inside the walls locates it. Four tilted tubes reach up to the panel's four M3 tabs. Screws through them pull plate and panel together and clamp the shell between them. Closed, no vent slots (their edges made the nozzle catch in PETG). | flat, tubes up, as exported |
| `test_tongues.stl` | The middle of the rear wall with both tongues, for a quick fit test of the buttons. | base down |

Assembled: the glass (193 × 107 mm seen from above) covers everything. Its edge is 13.9 mm above the table at the front and 42.5 mm at the back. The front height is set by the HY2.0 sockets on the board, the deepest parts behind the glass.

## BOOT and RESET

The buttons sit on the top edge of the PCB and are pressed towards the bottom edge. Each one is under a flexible tongue in the rear wall: cut free on three sides, thinned to 1.6 mm, with a nub on the inside that rests 0.25 mm (`NUB_GAP`) in front of the button. Press the tongue to press the button.

![section through the BOOT button](preview_button_closeup.png)

## You need

- **A USB-C cable with a 90° plug angled towards the back of the board** ("up/down angle"). It sits beside the PCB under the glass overhang. The cable drops onto the base plate and leaves through the notch at the back left. A side-angled plug does not fit. The model assumes a head of about 11 × 12 mm that reaches at most 3.4 mm towards the glass from the port centre (`PLUG_*`).
- 4 × M3×6 (base plate tubes into the panel's tabs).
- A 1 mm foam strip or VHB tape on the lip (it also takes up tolerances when the plate is screwed tight), and rubber feet.

## Assembly

1. Plug the cable into the **USB** port (the upper one on the left edge) with the cable pointing away from the glass.
2. Lay the panel face down on a soft cloth. Put the shell on it, rim first. Lead the cable through the rear notch.
3. Put the base plate on, with its ridge inside the walls. Screw it to the panel's tabs with 4 × M3×6 through the tubes from below. This clamps the shell between plate and glass.
4. Stick rubber feet under the plate.

![exploded view](preview_exploded.png)

## Check before printing

These values are not in Waveshare's data:

| Parameter | Value | What |
|---|---|---|
| `TAB_HOLE` | 3.0 | The panel's four tab holes, assumed to be M3 threads. If they are plain holes, the VHB strip has to hold the panel. |
| `PLUG_*` | | The size of your plug's head. |

## Files

`case.py` is parametric and needs `manifold3d`, `numpy` and `trimesh`. Here, run it with `PYTHONPATH=/workspace/tools/cadlib /workspace/esp/bin/python3 case.py`. It writes the STL files and `case_assembly.step` (coloured assembly for FreeCAD or Fusion 360, written by `step_export.py`). It also checks that nothing clashes between the parts, the board dummy and the plug dummy on both USB ports, that nothing reaches below the table, and that each part is one piece. If any check fails, it exits with an error.

The board data comes from Waveshare's dimension drawing and from the STEP model `ESP32-S3-Touch-LCD-7B-20251025.stp` in their mechanical files: component positions and depths, the tab positions, and the button and USB port positions.

`render.py` draws the `preview_*.png` images: a small software renderer, so no OpenGL or PIL is needed.
