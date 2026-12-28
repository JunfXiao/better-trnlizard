"""Ideal heating and cooling of one zone: the effective setpoints never cross.

The deck moves the setpoints 0.2 K inwards (cooling set - 0.2, heating set + 0.2). With less than 0.4 K between them, the
effective heating setpoint was above the cooling setpoint, and Type 56 switched between full heating and full cooling. A
Type 395 wall on the star node (TB1 = TSTAR) sees each switch: units 56 and 200 did not converge (TRNSYS message 441).
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = (ROOT / "components" / "Lizard_DCK_Template.py").read_text(encoding="utf-8-sig")
SYSTEM = (ROOT / "components" / "Lizard_System.py").read_text(encoding="utf-8-sig")
SYSTEM_ON = object()   # any Heating / Cooling object


def setpoint_offset(heating, cooling, ctrl_ht="A1", ctrl_cl="A1"):
    block = re.search(r"^def idealSetpointOffset.*?(?=^\S)", SYSTEM, flags=re.M | re.S).group(0)
    namespace = {}
    exec(block, namespace)
    return namespace["idealSetpointOffset"](heating, cooling, ctrl_ht, ctrl_cl)


def effective_setpoints(cooling_set, heating_set, heating=SYSTEM_ON, cooling=SYSTEM_ON, operative=0, tair=23.0, top=23.0):
    """Tair_set_cl and Tair_set_ht of the template, evaluated like TRNSYS does."""
    values = {"yx_top_cl": operative, "yx_top_ht": operative, "ctrl_clbui": "A1", "ctrl_htbui": "A1", "aname": "A1",
              "setpoint_offset": setpoint_offset(heating, cooling)}
    names = {"Tset_cl_red_A1": cooling_set, "Tset_ht_red_A1": heating_set, "Tair_A1": tair, "Top_A1": top,
             "MIN": min, "MAX": max, "Not": lambda x: 0 if x else 1}
    result = []
    for kind in ("cl", "ht"):
        line = re.search(r"^Tair_set_%s_@aname\s*=([^!\n]*)" % kind, TEMPLATE, flags=re.M).group(1)
        result.append(eval(re.sub(r"@(\w+)", lambda match: str(values[match.group(1)]), line).strip(), names))
    return result


class IdealSetpointOverlapTests(unittest.TestCase):
    def test_close_setpoints_meet_in_the_middle(self):
        for operative in (0, 1):
            with self.subTest(operative=operative):
                cooling, heating = effective_setpoints(23.15, 22.85, operative=operative)
                self.assertAlmostEqual(23.0, cooling, places=9)
                self.assertAlmostEqual(23.0, heating, places=9)

    def test_setpoints_0_4_k_apart_or_more_keep_the_offset(self):
        for cooling_set, heating_set in ((23.2, 22.8), (26.0, 20.0)):
            cooling, heating = effective_setpoints(cooling_set, heating_set)
            self.assertAlmostEqual(cooling_set - 0.2, cooling, places=9)
            self.assertAlmostEqual(heating_set + 0.2, heating, places=9)

    def test_crossed_setpoints_are_not_moved_further(self):
        self.assertEqual([20.0, 22.0], effective_setpoints(20.0, 22.0))

    def test_one_system_alone_keeps_the_offset(self):
        # the setpoint of the missing system is a default (20 C) and says nothing
        self.assertEqual("0.2", setpoint_offset(SYSTEM_ON, None))
        self.assertEqual("0.2", setpoint_offset(None, SYSTEM_ON))
        self.assertEqual("0.2", setpoint_offset(None, None))

    def test_the_setpoints_of_the_control_zones_are_compared(self):
        offset = setpoint_offset(SYSTEM_ON, SYSTEM_ON, ctrl_ht="Office", ctrl_cl="Lab")
        self.assertIn("Tset_cl_red_Lab", offset)
        self.assertIn("Tset_ht_red_Office", offset)

    def test_the_zone_variables_use_it(self):
        self.assertRegex(SYSTEM, r"variables\['setpoint_offset'\]\s*=\s*idealSetpointOffset\(")


if __name__ == "__main__":
    unittest.main()
