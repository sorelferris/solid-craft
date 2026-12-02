"""Assembly in installed position. Z=0 is the mouth of the PiPER-X flange."""

from build123d import Location
from cadpy.assembly import AssemblyHelper

from geometry import CUP_HEIGHT, SHOULDER, arm_plug, wire_cup, wrist_plate


def gen_step():
    assembly = AssemblyHelper("AmazingHand on PiPER-X")
    plug = assembly.add(arm_plug(), "PiPER-X keyed plug")
    cup = assembly.add(wire_cup(), "Open storage cup")
    plate = assembly.add(wrist_plate(), "Removable wrist lid")
    shoulder = assembly.rigid_frame(plug, "shoulder", Location((0, 0, SHOULDER)))
    base = assembly.rigid_frame(cup, "base", Location())
    mouth = assembly.rigid_frame(cup, "mouth", Location((0, 0, CUP_HEIGHT)))
    lid_seat = assembly.rigid_frame(plate, "lid shoulder", Location())
    assembly.connect(shoulder, base, label="Registered cup base")
    assembly.connect(mouth, lid_seat, label="Removable wrist lid seated")
    return assembly.build()
