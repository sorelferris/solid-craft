"""Assembly in installed position. Z=0 is the mouth of the PiPER-X flange."""

from build123d import Location
from cadpy.assembly import AssemblyHelper

from geometry import SHOULDER, arm_plug, wrist_plate


def gen_step():
    assembly = AssemblyHelper("AmazingHand on PiPER-X")
    plug = assembly.add(arm_plug(), "PiPER-X keyed plug")
    plate = assembly.add(wrist_plate(), "AmazingHand wrist plate")
    shoulder = assembly.rigid_frame(plug, "shoulder", Location((0, 0, SHOULDER)))
    underside = assembly.rigid_frame(plate, "underside", Location())
    assembly.connect(shoulder, underside, label="Registered mounting faces")
    return assembly.build()
