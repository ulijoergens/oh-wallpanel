#!/usr/bin/env python3
"""Desk wedge for the Waveshare ESP32-S3-Touch-LCD-7B (touch version). The panel's glass with its
black border is the top of the case: the wedge only engulfs what is behind the glass and sits on
the table, the screen rising TILT deg towards the back. No bezel over the glass.

Two parts, printable without supports:
  shell.stl       vertical walls under the glass outline (the glass overhangs them by INSET), a
                  narrow lip under the glass border for a foam / VHB strip, four corner columns
                  for the base plate screws. The rear wall has two flexible tongues over the BOOT
                  and RESET buttons (a nub on the inside of each tongue presses the side-actuated
                  button at the top edge of the PCB), vent slots and the cable notch. Print base
                  down, as exported (open at the bottom and the top).
  base_plate.stl  closes the shell from below. Four tilted tubes reach up to the panel's four M3
                  tabs: short screws from below pull the panel onto the shell's rim. Print flat,
                  as exported (tubes up).

The USB-C plug is 90 deg angled towards the back of the board ("up/down angle"): it sits beside the
PCB under the glass overhang, the cable drops into the case and leaves through the rear notch.

Assembly: plug the cable into the "USB" (or "UART") port, cable pointing away from the glass.
Lay the panel face down on a soft cloth, put the shell on it rim first (optional: 1 mm foam or
VHB strip on the lip), cable through the rear notch. Drop the base plate in, screw the panel's
tabs to the tubes (4 x M3x6 from below, through the tubes), then the plate to the shell
(4 x M3x8 pan head for plastic). Rubber feet under the plate.

Coordinates: panel coordinates: front view x to the right, y up (towards the BOOT/RESET edge),
z out of the glass, z = 0 on the glass front, origin at the centre of the active area. Desk:
X = x, Y backwards, Z up; the panel is turned by TILT about x and lifted by H0. All sizes in mm.
Board data: Waveshare dimension drawing and the STEP model ESP32-S3-Touch-LCD-7B-20251025.stp.
Run:  python3 case.py            (needs manifold3d, numpy, trimesh)
"""
import os
import sys

import numpy as np
from manifold3d import CrossSection, JoinType, Manifold
import trimesh

from step_export import write_step

# ---------------------------------------------------------------- the board (drawing + STEP model)
GLASS_X0, GLASS_X1 = -96.48, 96.48          # touch glass 192.96 x 110.76
GLASS_Y0, GLASS_Y1 = -56.40, 54.36
GLASS_R = 2.0                               # glass corner radius: NOT on the drawing; the shell's
                                            # outline uses it, so the glass covers any real corner
GLASS_T = 1.1                               # glass + touch layer
LCD = (-81.05, -51.18, 84.35, 46.42)        # display module + metal frame behind the glass
LCD_BACK = -6.0                             # its back (ribs)
TABS = [(x, y) for x in (-61.61, 64.59) for y in (-32.87, 32.78)]   # the metal frame's 4 M3 tabs
TAB_BACK = -8.5                             # tab back face
TAB_HOLE = 3.0
PCB = (-55.09, -26.79, 50.93, 46.22)        # x0 y0 x1 y1
PCB_BACK = -10.1
PARTS_BACK = -13.7                          # low parts on the PCB back (USB-C, module, buttons)
HEADERS = (45.40, -23.91, 50.42, 22.95, -18.4)   # HY2.0 sockets: the deepest parts
TP_FPC = (-4.94, -52.89, 13.06, -12.24, -11.45)  # touch flex, round the bottom edge of the module
BUTTONS = {"boot": 4.12, "reset": -6.98}    # actuator centres x (side-actuated, pressed towards -y)
BTN_Y, BTN_Z = 46.87, -11.93                # actuator tip, centre depth
BTN_BODY = (-10.03, 41.87, 7.17, 46.87)
USB_PORTS = {"usb": 10.52, "uart": -4.58}   # port centres y; mouths at the PCB's left edge
PORT_Z = -11.32

# ---------------------------------------------------------------- the plug (USB-C, 90 deg up/down)
PORT = "usb"
PLUG_L, PLUG_W = 11.0, 12.0                 # head: out from the PCB edge (-x), width along y
PLUG_UP, PLUG_DOWN = 3.4, 7.0               # head extent towards / away from the glass, from the port centre
CABLE_D = 4.5

# ---------------------------------------------------------------- case
TILT = 15.0
INSET = 0.5                  # glass overhangs the shell by this much
TAPE = 0.5                   # glass back <-> rim (foam / VHB strip)
WALL = 2.4
LIP = 3.0                    # rim lip inwards under the glass border (45 deg below it)
KEEP = 0.6                   # clearance shell <-> board
PLATE_T = 3.0
FLOOR_CLEAR = 1.5            # deepest board part above the base plate
FIT = 0.3                    # base plate in the shell
COL_D = 8.0                  # shell corner columns
COL_INSET = 4.6              # column centre from the inside of the walls
PILOT_D, CLEAR_D, HEAD_D = 2.5, 3.4, 6.2
PLATE_SCREW = 8.0            # M3x8: 3 plate + 5 in the column
TUBE_D = 8.0                 # tubes to the tabs
TUBE_BORE = 6.4              # screwdriver / head bore
LEDGE = 2.5                  # tube wall the tab screw passes (M3x6: 2.5 + ~3 in the tab)
TONGUE_W = 7.0               # flexible tongues over BOOT / RESET
TONGUE_T = 1.6               # thinned from the outside
SLOT = 0.8
TONGUE_FREE = 4.0            # tongue reaches this far above the actuator
TONGUE_LEN = 18.0            # hinge this far below its free end
NUB_W, NUB_H = 2.4, 1.4      # nub on the actuator (x, z)
NUB_GAP = 0.25               # nub <-> actuator at rest
NOTCH = (-61.0, 9.0, 7.0)    # cable notch in the rear wall: centre x, width, height above the plate
VENT_W, VENT_H = 1.8, 10.0
VENT_X = [x for x in range(-88, 92, 8) if abs(x) > 24 and abs(x + 61) > 9]

SEG = 64
T = np.radians(TILT)
Z_RIM = -GLASS_T - TAPE      # rim plane (panel z)


def to_desk(m, h0):
    return m.rotate([TILT, 0, 0]).translate([0, 0, h0])


def desk_pt(x, y, z, h0):
    return np.array([x, y * np.cos(T) - z * np.sin(T), y * np.sin(T) + z * np.cos(T) + h0])


def box(x0, y0, z0, x1, y1, z1):
    x0, x1 = sorted((x0, x1))
    y0, y1 = sorted((y0, y1))
    z0, z1 = sorted((z0, z1))
    return Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def cyl(x, y, z0, z1, d, seg=SEG):
    return Manifold.cylinder(z1 - z0, d / 2, d / 2, seg).translate([x, y, z0])


def rrect(x0, y0, x1, y1, r):
    if r <= 0.05:
        return CrossSection.square([x1 - x0, y1 - y0]).translate([x0, y0])
    return CrossSection.square([x1 - x0 - 2 * r, y1 - y0 - 2 * r]).translate([x0 + r, y0 + r]).offset(
        r, JoinType.Round, 2, SEG)


# ---------------------------------------------------------------- board dummy (panel coordinates)
def board_dummy(m=0.0):
    """The panel; m enlarges every box (keep-out for the shell)."""
    b = Manifold.extrude(rrect(GLASS_X0 - m, GLASS_Y0 - m, GLASS_X1 + m, GLASS_Y1 + m, GLASS_R), GLASS_T + 2 * m)
    b = b.translate([0, 0, -GLASS_T - m])
    x0, y0, x1, y1 = LCD
    b += box(x0 - m, y0 - m, LCD_BACK - m, x1 + m, y1 + m, -GLASS_T + 0.01)
    for x, y in TABS:
        tab = box(x - 4.5 - m, y - 4.5 - m, TAB_BACK - m, x + 4.5 + m, y + 4.5 + m, LCD_BACK + 0.01)
        if m == 0:
            tab -= cyl(x, y, TAB_BACK - 1, TAB_BACK + 2.0, TAB_HOLE)
        b += tab
    x0, y0, x1, y1 = PCB
    b += box(x0 - m, y0 - m, PCB_BACK - m, x1 + m, y1 + m, LCD_BACK + 0.01)
    b += box(x0 + 1 - m, y0 + 1 - m, PARTS_BACK - m, x1 - 1 + m, y1 - 1 + m, PCB_BACK + 0.01)
    x0, y0, x1, y1, z = HEADERS
    b += box(x0 - m, y0 - m, z - m, x1 + m, y1 + m, PCB_BACK + 0.01)
    x0, y0, x1, y1, z = TP_FPC
    b += box(x0 - m, y0 - m, z - m, x1 + m, y1 + m, -GLASS_T + 0.01)
    x0, y0, x1, y1 = BTN_BODY
    b += box(x0 - m, y0 - m, PARTS_BACK - m, x1 + m, y1 + m, PCB_BACK + 0.01)
    return b


def plug_dummy(port, h0):
    y = USB_PORTS[port]
    x1 = PCB[0] - 0.1
    head = box(x1 - PLUG_L, y - PLUG_W / 2, PORT_Z - PLUG_DOWN, x1, y + PLUG_W / 2, PORT_Z + PLUG_UP)
    head = to_desk(head, h0)
    p = desk_pt(x1 - PLUG_L / 2, y, PORT_Z - PLUG_DOWN + 1.0, h0)
    cable = cyl(p[0], p[1], PLATE_T + 0.01, p[2], CABLE_D)       # straight down onto the plate
    return head + cable


def lift():
    """H0 so that the deepest board part is FLOOR_CLEAR above the base plate."""
    t = to_trimesh(to_desk(board_dummy(), 0.0))
    return PLATE_T + FLOOR_CLEAR - t.bounds[0][2]


# ---------------------------------------------------------------- shell (desk coordinates)
def outline(off, h0):
    """Glass outline inset by INSET + off, at the rim plane, projected onto the table."""
    i = INSET + off
    cs = rrect(GLASS_X0 + i, GLASS_Y0 + i, GLASS_X1 - i, GLASS_Y1 - i, max(GLASS_R - i, 0.0))
    pts = [[(x, y * np.cos(T) - Z_RIM * np.sin(T)) for x, y in poly] for poly in cs.to_polygons()]
    return CrossSection(pts)


def below_rim(m, h0):
    big = 600.0
    above = to_desk(Manifold.cube([big, big, big]).translate([-big / 2, -big / 2, Z_RIM]), h0)
    return m - above


def rear_wall_y():
    """Desk Y of the rear wall's outer and inner face."""
    yo = (GLASS_Y1 - INSET) * np.cos(T) - Z_RIM * np.sin(T)
    yi = (GLASS_Y1 - INSET - WALL) * np.cos(T) - Z_RIM * np.sin(T)
    return yo, yi


def plate_screws(h0):
    """Desk positions of the base plate screws, in the shell's corners."""
    b = outline(WALL + COL_INSET, h0).bounds()
    return [(x, y) for x in (b[0] + 0.5, b[2] - 0.5) for y in (b[1] + 0.5, b[3] - 0.5)]


def make_shell(h0):
    top = h0 + 60
    s = Manifold.extrude(outline(0, h0), top) - Manifold.extrude(outline(WALL, h0), top + 2).translate([0, 0, -1])
    # lip under the glass border: rings stepping inwards at 45 deg (0.5 mm steps)
    n = int(round(LIP / 0.5))
    for k in range(1, n + 1):
        ring = Manifold.extrude(outline(WALL - 0.01, h0), top) - \
            Manifold.extrude(outline(WALL + LIP * k / n, h0), top + 2).translate([0, 0, -1])
        band = to_desk(box(-300, -300, Z_RIM - LIP * (n - k + 1) / n - 0.01, 300, 300, Z_RIM + 0.01), h0)
        s += ring ^ band
    for x, y in plate_screws(h0):
        s += cyl(x, y, 0, top, COL_D)
    s = below_rim(s, h0)
    s = s - box(-400, -400, -50, 400, 400, PLATE_T)                # the plate sits inside the walls
    s += Manifold.extrude(outline(0, h0), PLATE_T) - Manifold.extrude(outline(WALL, h0), PLATE_T + 2).translate([0, 0, -1])
    for x, y in plate_screws(h0):
        s -= cyl(x, y, PLATE_T - 0.01, PLATE_T + PLATE_SCREW - PLATE_T + 0.5, PILOT_D)
    # flexible tongues + nubs over BOOT / RESET
    y_out, y_in = rear_wall_y()
    for x in BUTTONS.values():
        a = desk_pt(x, BTN_Y, BTN_Z, h0)               # actuator tip
        z1 = a[2] + TONGUE_FREE
        z0 = z1 - TONGUE_LEN
        w = TONGUE_W / 2
        s -= box(x - w - SLOT, y_in - 1, z0, x - w, y_out + 1, z1 + SLOT)         # side slots
        s -= box(x + w, y_in - 1, z0, x + w + SLOT, y_out + 1, z1 + SLOT)
        s -= box(x - w - SLOT, y_in - 1, z1, x + w + SLOT, y_out + 1, z1 + SLOT)  # top slot
        s -= box(x - w, y_in + TONGUE_T, z0 + 2.0, x + w, y_out + 1, z1)          # thinned from outside
        # nub from the tongue's inner face to the actuator (along desk Y), 45 deg underside
        nub_y0 = a[1] + NUB_GAP
        depth = y_in - nub_y0
        nub = box(x - NUB_W / 2, nub_y0, a[2] - NUB_H / 2, x + NUB_W / 2, y_in + 0.01, a[2] + NUB_H / 2)
        nub += Manifold.hull(box(x - NUB_W / 2, y_in - 0.01, a[2] - NUB_H / 2 - depth, x + NUB_W / 2, y_in + 0.01, a[2] - NUB_H / 2) +
                             box(x - NUB_W / 2, nub_y0, a[2] - NUB_H / 2 - 0.01, x + NUB_W / 2, y_in, a[2] - NUB_H / 2))
        s += nub
    # cable notch in the rear wall (open at the bottom), vent slots in the rear wall
    cx, cw, ch = NOTCH
    s -= box(cx - cw / 2, y_in - 1, -1, cx + cw / 2, y_out + 1, PLATE_T + ch)
    for x in VENT_X:
        s -= box(x - VENT_W / 2, y_in - 1, PLATE_T + 4, x + VENT_W / 2, y_out + 1, PLATE_T + 4 + VENT_H)
    s -= to_desk(board_dummy(KEEP), h0)
    return s


# ---------------------------------------------------------------- base plate (desk coordinates)
def tube_axis(x, y, t0, t1, d, h0):
    """Cylinder along the panel normal through tab (x, y), from TAB_BACK + t0 to TAB_BACK + t1."""
    c = Manifold.cylinder(t1 - t0, d / 2, d / 2, SEG).translate([x, y, TAB_BACK + t0])
    return to_desk(c, h0)


def make_plate(h0):
    p = Manifold.extrude(outline(WALL + FIT, h0), PLATE_T)
    for x, y in TABS:
        p += tube_axis(x, y, -80, 0, TUBE_D, h0)
    p = p - box(-400, -400, -500, 400, 400, 0)         # flat bottom
    for x, y in plate_screws(h0):
        p -= cyl(x, y, -1, PLATE_T + 1, CLEAR_D)
        p -= cyl(x, y, -1, 1.2, HEAD_D)                 # head recess
    for x, y in TABS:
        p -= tube_axis(x, y, -90, -LEDGE, TUBE_BORE, h0)
        p -= tube_axis(x, y, -90, 1, CLEAR_D, h0)
    for x in range(-60, 61, 12):                        # vent slots
        p -= box(x - 1.5, -30, -1, x + 1.5, 30, PLATE_T + 1)
    return p


# ---------------------------------------------------------------- output
def to_trimesh(m):
    mesh = m.to_mesh()
    return trimesh.Trimesh(vertices=np.asarray(mesh.vert_properties)[:, :3], faces=np.asarray(mesh.tri_verts))


def build():
    h0 = lift()
    return h0, make_shell(h0), make_plate(h0), to_desk(board_dummy(), h0), {p: plug_dummy(p, h0) for p in USB_PORTS}


def main():
    out = os.path.dirname(os.path.abspath(__file__))
    h0, shell, plate, board, plugs = build()
    parts = {"shell": shell, "base_plate": plate}

    checks = {"shell/base_plate": (shell ^ plate).volume()}
    for n, m in parts.items():
        checks[f"board/{n}"] = (board ^ m).volume()
        for p, plug in plugs.items():
            checks[f"plug({p})/{n}"] = (plug ^ m).volume()
    for p, plug in plugs.items():
        checks[f"plug({p})/board"] = (plug ^ board).volume()
    lo = min(to_trimesh(m).bounds[0][2] for m in (shell, plate, board))
    checks["below the table"] = max(0.0, -lo)

    # fit test: the middle of the rear wall with both tongues and the lip (print base down like
    # the shell; to test, hold it with the lip on the glass back over the buttons)
    y_out, y_in = rear_wall_y()
    z_hinge = desk_pt(0, BTN_Y, BTN_Z, h0)[2] + TONGUE_FREE - TONGUE_LEN
    test = (shell ^ box(-22, y_in - 10, z_hinge - 3, 18, y_out + 1, 200)).translate([0, 0, -(z_hinge - 3)])
    parts_out = dict(parts, test_tongues=test)
    for name, m in parts_out.items():
        t = to_trimesh(m)
        t.export(os.path.join(out, name + ".stl"))
        ext = t.bounds[1] - t.bounds[0]
        print(f"{name}.stl: {ext[0]:.1f} x {ext[1]:.1f} x {ext[2]:.1f} mm, volume {t.volume / 1000:.1f} cm3, "
              f"watertight {t.is_watertight}, {len(t.faces)} triangles")
    to_trimesh(board).export(os.path.join(out, "preview_board.stl"))
    to_trimesh(plugs[PORT]).export(os.path.join(out, "preview_plug.stl"))
    colours = {"shell": (0.20, 0.20, 0.22), "base_plate": (0.20, 0.45, 0.80),
               "board_dummy": (0.10, 0.45, 0.25), "usb_plug_dummy": (0.6, 0.6, 0.6)}
    asm = [(n, np.asarray(m.to_mesh().vert_properties)[:, :3], np.asarray(m.to_mesh().tri_verts), colours[n])
           for n, m in (("shell", shell), ("base_plate", plate), ("board_dummy", board), ("usb_plug_dummy", plugs[PORT]))]
    faces = write_step(os.path.join(out, "case_assembly.step"), asm, "wallpanel7b_wedge")
    print("case_assembly.step: " + ", ".join(f"{k} {v} faces" for k, v in faces.items()))

    bb = np.array([to_trimesh(m).bounds for m in (shell, plate, board)])
    lo3, hi3 = bb[:, 0].min(0), bb[:, 1].max(0)
    print(f"desk: {hi3[0] - lo3[0]:.0f} wide x {hi3[1] - lo3[1]:.0f} deep; glass front edge {desk_pt(0, GLASS_Y0, 0, h0)[2]:.1f} mm "
          f"high, rear edge {desk_pt(0, GLASS_Y1, 0, h0)[2]:.1f}; tilt {TILT:.0f} deg, H0 {h0:.2f}")
    for x in BUTTONS.values():
        a = desk_pt(x, BTN_Y, BTN_Z, h0)
        print(f"  button x {x:+.2f}: actuator at desk Y {a[1]:.2f}, Z {a[2]:.2f}; rear wall inner Y {rear_wall_y()[1]:.2f}")
    bad = {k: v for k, v in checks.items() if v > 1e-6}
    for name, m in parts.items():
        n = len(m.decompose())
        if n != 1:
            bad[name + " not one piece"] = n
    for k, v in checks.items():
        if v > 1e-6:
            print(f"  clash {k}: {v:.3f}")
    print("clash check: " + ("OK" if not bad else "FAILED " + ", ".join(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
