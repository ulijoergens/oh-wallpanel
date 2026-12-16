# Desk wedge for the Waveshare ESP32-S3-Touch-LCD-7B

A desk case for the touch version of the 7" board. The glass, with its black border, is the top of the case. There is no bezel: the wedge only encloses what is behind the glass. It sits on the table with the screen rising 15° towards the back. Both parts print without supports.

![front](preview_front.png)

| File | Part | Print orientation |
|---|---|---|
| `shell.stl` | Wedge walls under the glass outline. The glass overhangs them by 0.5 mm. A 3 mm lip under the glass border (stepped at 45°) takes an optional foam or VHB strip. Four corner columns take the base plate screws. The rear wall has the BOOT/RESET tongues, vent slots and the cable notch. 192 × 106 × 41.5 mm. | base down, as exported |
| `base_plate.stl` | Closes the shell from below. Four tilted tubes reach up to the panel's four M3 tabs, and screws through them pull the panel onto the shell's rim. Vent slots. | flat, tubes up, as exported |
| `test_tongues.stl` | The middle of the rear wall with both tongues, for a quick fit test of the buttons. | base down |

Assembled: 193 wide × 107 deep. The glass edge is 14.7 mm above the table at the front and 43 mm at the back. The front height is set by the HY2.0 sockets on the board, the deepest parts behind the glass.

## BOOT and RESET

The buttons sit on the top edge of the PCB and are pressed towards the bottom edge. Each one is under a flexible tongue in the rear wall: cut free on three sides, thinned to 1.6 mm, with a nub on the inside that rests 0.25 mm (`NUB_GAP`) in front of the button. Press the tongue to press the button.

![section through the BOOT button](preview_button_closeup.png)

## You need

- **A USB-C cable with a 90° plug angled towards the back of the board** ("up/down angle"). It sits beside the PCB under the glass overhang. The cable drops onto the base plate and leaves through the notch at the back left. A side-angled plug does not fit. The model assumes a head of about 11 × 12 mm that reaches at most 3.4 mm towards the glass from the port centre (`PLUG_*`).
- 4 × M3×6 (base plate tubes into the panel's tabs) and 4 × M3×8 pan head for plastic (plate to shell).
- Optional: a 1 mm foam or VHB strip on the lip, and rubber feet.

## Assembly

1. Plug the cable into the **USB** port (the upper one on the left edge) with the cable pointing away from the glass.
2. Lay the panel face down on a soft cloth. Put the shell on it, rim first. Lead the cable through the rear notch.
3. Drop the base plate in. Screw the panel's tabs to the tubes with 4 × M3×6 through the tubes from below.
4. Screw the plate to the shell with 4 × M3×8. Stick rubber feet under the plate.

![exploded view](preview_exploded.png)

## Check before printing

These values are not in Waveshare's data:

| Parameter | Value | What |
|---|---|---|
| `GLASS_R` | 2.0 | Glass corner radius. The shell's outline uses it, so any real radius of 2 mm or more is covered. |
| `TAB_HOLE` | 3.0 | The panel's four tab holes, assumed to be M3 threads. If they are plain holes, the VHB strip has to hold the panel. |
| `PLUG_*` | | The size of your plug's head. |

## Files

`case.py` is parametric and needs `manifold3d`, `numpy` and `trimesh`. Here, run it with `PYTHONPATH=/workspace/tools/cadlib /workspace/esp/bin/python3 case.py`. It writes the STL files and `case_assembly.step` (coloured assembly for FreeCAD or Fusion 360, written by `step_export.py`). It also checks that nothing clashes between the parts, the board dummy and the plug dummy on both USB ports, that nothing reaches below the table, and that each part is one piece. If any check fails, it exits with an error.

The board data comes from Waveshare's dimension drawing and from the STEP model `ESP32-S3-Touch-LCD-7B-20251025.stp` in their mechanical files: component positions and depths, the tab positions, and the button and USB port positions.

`render.py` draws the `preview_*.png` images: a small software renderer, so no OpenGL or PIL is needed.
