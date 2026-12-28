"""Engineering calculations. Screening only, not an approved lift plan."""
import csv
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
G = 9.81
MAT_SIDES = [3.0, 3.5, 4.0, 4.5]
MAT_THICKS = [0.20, 0.25, 0.30]


def read_table(name):
    with open(HERE / "data" / name, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        for key, value in row.items():
            if key not in ("module", "zone", "name"):
                row[key] = float(value)
    return rows


def load_crane():
    return {r["name"]: r["value"] for r in read_table("crane.csv")}


def find_zone(chainage, zones):
    for z in zones:
        if z["from_m"] <= chainage <= z["to_m"]:
            return z
    raise ValueError(f"No soil zone at chainage {chainage}. Check data/soil.csv")


def outrigger_loads(crane, load_t, radius, slew_deg):
    """Loads in tonnes on four outriggers, assuming a rigid crane base.
    x is along the corridor, y is away from the trench."""
    hook = load_t * crane["dynamic_factor"]
    total = (crane["carrier_t"] + crane["upper_t"] + crane["counterweight_t"]
             + crane["boom_t"] + hook)
    # Moment of the rotating parts about the slew centre (t.m)
    moment = (hook * radius
              + crane["boom_t"] * crane["boom_radius_fraction"] * radius
              + crane["upper_t"] * crane["upper_x_m"]
              + crane["counterweight_t"] * crane["counterweight_x_m"])
    a = crane["outrigger_half_length_m"]
    b = crane["outrigger_half_width_m"]
    c = math.cos(math.radians(slew_deg))
    s = math.sin(math.radians(slew_deg))
    loads = {}
    for name, sx, sy in (("FL", 1, 1), ("FR", 1, -1), ("RL", -1, 1), ("RR", -1, -1)):
        loads[name] = total / 4 + moment * c * sx / (4 * a) + moment * s * sy / (4 * b)
    return loads


def worst_load(crane, load_t, radius, slew_from, slew_to):
    """Check every degree of the swing."""
    best = (0.0, "", 0.0)
    lowest = float("inf")
    for angle in range(int(slew_from), int(slew_to) + 1):
        for name, value in outrigger_loads(crane, load_t, radius, angle).items():
            lowest = min(lowest, value)
            if value > best[0]:
                best = (value, name, angle)
    return best[0], best[1], best[2], lowest


def effective_side(crane, force_kn, side, thick):
    """Widest square area the timber mat can spread the load over without
    exceeding its bending or shear strength (cantilever strip method)."""
    d = crane["float_width_m"]
    c_max = (side - d) / 2
    c = 0.0
    while c + 0.001 <= c_max:
        trial = c + 0.001
        q = force_kn / (d + 2 * trial) ** 2
        moment_ok = q * trial ** 2 / 2 <= crane["timber_bending_kpa"] * thick ** 2 / 6
        shear_ok = q * max(trial - thick, 0) <= crane["timber_shear_kpa"] * thick / 1.5
        if not (moment_ok and shear_ok):
            break
        c = trial
    return d + 2 * c


def check_pad(crane, zone, force_kn, side, thick, offset):
    b_eff = effective_side(crane, force_kn, side, thick)
    mat_weight = side * side * thick * crane["timber_unit_weight_kn_m3"]
    pressure = (force_kn + mat_weight) / b_eff ** 2
    water_factor = min(1.0, 0.5 + 0.5 * zone["water_depth_m"] / b_eff)
    q_allow = zone["q_allow_dry_kpa"] * water_factor
    setback = offset - crane["outrigger_half_width_m"] - side / 2
    setback_needed = zone["setback_ratio"] * zone["trench_depth_m"]
    util = 100 * pressure / q_allow
    if util > 100 or setback < setback_needed:
        status = "FAIL"
    elif util >= 90:
        status = "WARNING"
    else:
        status = "PASS"
    return {"effective_side_m": b_eff, "pressure_kpa": pressure,
            "water_factor": water_factor, "allowable_kpa": q_allow,
            "utilisation_pct": util, "setback_m": setback,
            "setback_needed_m": setback_needed, "status": status}


def check_stage(crane, lift, zones, side=None, thick=None, offset=None, radius=None):
    side = lift["mat_side_m"] if side is None else side
    thick = lift["mat_thick_m"] if thick is None else thick
    offset = lift["crane_offset_m"] if offset is None else offset
    radius = lift["radius_m"] if radius is None else radius
    zone = find_zone(lift["chainage_m"], zones)
    peak_t, leg, angle, lowest = worst_load(
        crane, lift["load_t"], radius, lift["slew_from_deg"], lift["slew_to_deg"])
    result = {"stage": int(lift["stage"]), "module": lift["module"], "zone": zone["zone"],
              "leg": leg, "slew_deg": angle, "peak_load_t": peak_t,
              "lowest_load_t": lowest, "force_kn": peak_t * G,
              "mat_side_m": side, "mat_thick_m": thick}
    result.update(check_pad(crane, zone, peak_t * G, side, thick, offset))
    if lowest < 0:
        result["status"] = "FAIL"
    return result


def best_mat(crane, lift, zones):
    """Smallest timber volume that gives PASS."""
    options = sorted(((s, t) for s in MAT_SIDES for t in MAT_THICKS),
                     key=lambda m: (m[0] * m[0] * m[1], m[0]))
    for side, thick in options:
        r = check_stage(crane, lift, zones, side, thick)
        if r["status"] == "PASS":
            return r
    return None
