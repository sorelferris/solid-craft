"""Machined wiring chamber, open at the hand end for connector installation."""

from geometry import wire_cup


def gen_step():
    return wire_cup()
