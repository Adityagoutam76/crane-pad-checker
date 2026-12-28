"""Run this file: python3 run.py"""
import csv

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import Rectangle

import crane as cr

OUT = cr.HERE / "outputs"
COLOUR = {"PASS": "#2e86c1", "WARNING": "#d68910", "FAIL": "#c0392b"}


def save_csv(name, rows):
    with open(OUT / name, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        for r in rows:
            w.writerow({k: round(v, 2) if isinstance(v, float) else v for k, v in r.items()})


def reason(r):
    out = []
    if r["utilisation_pct"] > 100:
        out.append("ground overstressed")
    elif r["utilisation_pct"] >= 90:
        out.append("close to bearing limit")
    if r["setback_m"] < r["setback_needed_m"]:
        out.append("mat too close to trench")
    if r["lowest_load_t"] < 0:
        out.append("outrigger uplift")
    return ", ".join(out) or "-"


def chart_utilisation(before, after):
    fig, ax = plt.subplots(figsize=(9, 4.8))
    x = range(len(before))
    ax.bar([i - 0.2 for i in x], [r["utilisation_pct"] for r in before], 0.4,
           color=[COLOUR[r["status"]] for r in before], label="Initial mat")
    ax.bar([i + 0.2 for i in x], [r["utilisation_pct"] if r else 0 for r in after], 0.4,
           color="#7dcea0", label="Selected mat")
    ax.axhline(100, ls="--", color="black", label="Limit")
    ax.axhline(90, ls=":", color="gray", label="Warning")
    ax.set_xticks(list(x), [f"Stage {r['stage']}" for r in before])
    ax.set_ylabel("Bearing utilisation (%)")
    ax.set_title("Ground bearing before and after mat selection (assumed data)")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / "utilisation.png", dpi=180)
    plt.close(fig)


def chart_safe_map(crane, lift, zones, pick):
    radii = [12 + 0.25 * i for i in range(33)]
    offsets = [7 + 0.2 * i for i in range(26)]
    code = {"PASS": 0, "WARNING": 1, "FAIL": 2}
    grid = [[code[cr.check_stage(crane, lift, zones, pick["mat_side_m"],
                                 pick["mat_thick_m"], o, rad)["status"]]
             for rad in radii] for o in offsets]
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.imshow(grid, origin="lower", aspect="auto", vmin=0, vmax=2,
              cmap=ListedColormap(["#a9dfbf", "#f9e79f", "#f5b7b1"]),
              extent=[radii[0], radii[-1], offsets[0], offsets[-1]])
    ax.plot(lift["radius_m"], lift["crane_offset_m"], "ko", label="Planned position")
    ax.set_xlabel("Lift radius (m)")
    ax.set_ylabel("Crane centre to trench edge (m)")
    ax.set_title(f"Stage {pick['stage']} position map: green pass, yellow warning, red fail")
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "safe_position_map.png", dpi=180)
    plt.close(fig)


def chart_plan(crane, lifts, results):
    a, b = crane["outrigger_half_length_m"], crane["outrigger_half_width_m"]
    fig, axes = plt.subplots(len(lifts), 1, figsize=(6, 3.2 * len(lifts)))
    for ax, lift, r in zip(axes, lifts, results):
        off, side = lift["crane_offset_m"], r["mat_side_m"]
        for sx in (-1, 1):
            for sy in (-1, 1):
                ax.add_patch(Rectangle((sx * a - side / 2, off + sy * b - side / 2),
                                       side, side, fc=COLOUR[r["status"]], alpha=0.6))
        ax.plot(0, off, "k+", ms=12)
        ax.axhline(0, color="brown", lw=3)
        ax.axhline(r["setback_needed_m"], color="red", ls="--")
        ax.set_title(f"Stage {r['stage']} ({r['status']}): trench at y=0, dashed = minimum setback",
                     fontsize=9)
        ax.set_xlim(-9, 9)
        ax.set_ylim(-1, off + b + 3)
        ax.set_aspect("equal")
    fig.tight_layout()
    fig.savefig(OUT / "plan_layout.png", dpi=150)
    plt.close(fig)


def mass_haul():
    g = cr.read_table("ground.csv")
    x, total = [g[0]["chainage_m"]], [0.0]
    for p, q in zip(g, g[1:]):
        dx = q["chainage_m"] - p["chainage_m"]
        cut = (p["cut_area_m2"] + q["cut_area_m2"]) / 2 * dx
        fill = (p["fill_area_m2"] + q["fill_area_m2"]) / 2 * dx
        x.append(q["chainage_m"])
        total.append(total[-1] + 0.9 * cut - fill)   # 0.9 = assumed shrinkage
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot(x, total, marker="o")
    ax.axhline(0, ls="--", color="gray")
    ax.set_xlabel("Chainage (m)")
    ax.set_ylabel("Cumulative usable cut minus fill (m3)")
    ax.set_title("Mass-haul balance")
    fig.tight_layout()
    fig.savefig(OUT / "mass_haul.png", dpi=180)
    plt.close(fig)
    return total[-1]


def main():
    OUT.mkdir(exist_ok=True)
    crane = cr.load_crane()
    lifts, zones = cr.read_table("lifts.csv"), cr.read_table("soil.csv")
    before = [cr.check_stage(crane, l, zones) for l in lifts]
    after = [cr.best_mat(crane, l, zones) for l in lifts]
    save_csv("initial_check.csv", before)
    picked = [r for r in after if r]
    if picked:
        save_csv("selected_mats.csv", picked)

    lines = ["# Crane pad screening report (assumed data)", "",
             "| Stage | Peak leg (t) | Initial mat | Use % | Status | Reason | Selected mat | New use % |",
             "|---|---|---|---|---|---|---|---|"]
    for b, a in zip(before, after):
        sel = f"{a['mat_side_m']} m x {a['mat_thick_m']} m" if a else "none: move crane"
        new = f"{a['utilisation_pct']:.0f}" if a else "-"
        lines.append(f"| {b['stage']} | {b['peak_load_t']:.1f} | {b['mat_side_m']} m x {b['mat_thick_m']} m "
                     f"| {b['utilisation_pct']:.0f} | {b['status']} | {reason(b)} | {sel} | {new} |")
    net = mass_haul()
    lines += ["", f"Net earthworks balance: {net:.0f} m3 (negative means import fill)."]
    (OUT / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    chart_utilisation(before, after)
    final = [a or b for a, b in zip(after, before)]
    chart_plan(crane, lifts, final)
    worst = max(range(len(lifts)), key=lambda i: before[i]["utilisation_pct"])
    chart_safe_map(crane, lifts[worst], zones, final[worst])

    print("\n".join(lines))
    print("\nDONE. Open the outputs folder.")


if __name__ == "__main__":
    main()
