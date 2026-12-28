"""Run this file: python3 test.py  (checks the maths)"""
import math

import crane as cr

crane = cr.load_crane()

# 1. Four leg loads must add up to the total weight
loads = cr.outrigger_loads(crane, 40, 15, 60)
total = 75 + 30 + 80 + 18 + 40 * 1.10
assert math.isclose(sum(loads.values()), total)
print("PASS  leg loads add up to total weight")

# 2. Moments must balance about the slew centre
moment = 44 * 15 + 18 * 0.35 * 15 - 30 * 1.0 - 80 * 5.5
mx = sum(v * (4.35 if k[0] == "F" else -4.35) for k, v in loads.items())
my = sum(v * (4.35 if k[1] == "L" else -4.35) for k, v in loads.items())
assert math.isclose(mx, moment * math.cos(math.radians(60)))
assert math.isclose(my, moment * math.sin(math.radians(60)))
print("PASS  moments balance")

# 3. A thicker mat must never spread the load over a smaller area
assert cr.effective_side(crane, 1000, 4.0, 0.30) >= cr.effective_side(crane, 1000, 4.0, 0.20)
print("PASS  thicker mat spreads at least as far")

print("ALL TESTS PASSED")
