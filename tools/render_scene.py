"""
render_scene.py — top-down PNG renderer for Waymo-style scenario JSON.

When madrona_gpudrive is available, delegates to GPUDriveTorchEnv +
MatplotlibVisualizer.  When the build is absent (diagnostic / CI mode),
falls back to a pure-matplotlib renderer that reads road polylines and
object positions directly from the JSON.

Usage:
    python tools/render_scene.py --scene data/processed/b110/SEC024.json \
                                 --out logs/renders/SEC024.png
"""
import argparse
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.lines as mlines
import numpy as np


# Road type draw params: (color, linewidth, zorder, alpha, linestyle)
ROAD_STYLE = {
    "road_edge":  ("#e8e8e8", 2.0, 2, 0.95, "-"),
    "lane":       ("#4a90d9", 0.9, 3, 0.80, "-"),
    "road_line":  ("#f5e642", 0.7, 3, 0.75, "--"),
    "crosswalk":  ("#a0ffa0", 1.2, 4, 0.85, "-"),
    "driveway":   ("#b0bec5", 0.8, 2, 0.65, ":"),
    "stop_sign":  ("#ff4444", 0.0, 5, 1.00, "-"),  # point only
}

OBJECT_COLORS = {
    "vehicle":    "#ff7043",
    "pedestrian": "#66bb6a",
    "cyclist":    "#ffa726",
    "other":      "#9e9e9e",
}

SDC_COLOR = "#00e5ff"
SENTINEL = -9999.0
BG_COLOR = "#0d0d1a"


def _parse_args():
    p = argparse.ArgumentParser(
        description="Render a Waymo-style scenario JSON to a top-down PNG."
    )
    p.add_argument("--scene", required=True, type=Path,
                   help="Path to scenario JSON.")
    p.add_argument("--out", required=True, type=Path,
                   help="Output PNG path.")
    p.add_argument("--timestep", type=int, default=0,
                   help="Timestep index to render (default: 0).")
    p.add_argument("--use-gpudrive", action="store_true",
                   help="Use GPUDriveTorchEnv backend (requires built madrona).")
    p.add_argument("--zoom-radius", type=float, default=None,
                   help="Axis half-width in metres; default = auto from scene bounds.")
    p.add_argument("--show-trajectory", action="store_true", default=True,
                   help="Overlay SDC trajectory ghost (default: on).")
    return p.parse_args()


def load_scene(scene_path: Path) -> dict:
    if not scene_path.exists():
        print(f"[render_scene] ERROR: scene file not found: {scene_path}", file=sys.stderr)
        sys.exit(1)
    try:
        with open(scene_path) as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        print(f"[render_scene] ERROR: malformed JSON in {scene_path}: {e}", file=sys.stderr)
        sys.exit(1)
    if not isinstance(data, dict):
        print(f"[render_scene] ERROR: JSON root is not an object in {scene_path}", file=sys.stderr)
        sys.exit(1)
    return data


def _scene_stats(scene: dict) -> dict:
    roads = scene.get("roads", [])
    objects = scene.get("objects", [])
    road_types = {}
    for r in roads:
        rt = r.get("type", "unknown")
        road_types[rt] = road_types.get(rt, 0) + 1

    all_x, all_y = [], []
    for r in roads:
        for pt in r.get("geometry", []):
            x, y = pt.get("x", SENTINEL), pt.get("y", SENTINEL)
            if x > SENTINEL and y > SENTINEL:
                all_x.append(x)
                all_y.append(y)

    bounds = None
    if all_x:
        bounds = dict(
            x_min=min(all_x), x_max=max(all_x),
            y_min=min(all_y), y_max=max(all_y),
        )
    return dict(
        num_roads=len(roads),
        num_objects=len(objects),
        road_types=road_types,
        bounds=bounds,
    )


def _draw_scale_bar(ax, x0, y0, length_m, color="white"):
    ax.plot([x0, x0 + length_m], [y0, y0], color=color, lw=2, zorder=10)
    ax.plot([x0, x0], [y0 - length_m*0.02, y0 + length_m*0.02], color=color, lw=1.5, zorder=10)
    ax.plot([x0 + length_m, x0 + length_m], [y0 - length_m*0.02, y0 + length_m*0.02], color=color, lw=1.5, zorder=10)
    ax.text(x0 + length_m/2, y0 + length_m*0.04, f"{length_m:.0f} m",
            ha="center", va="bottom", color=color, fontsize=7, zorder=10)


def _draw_north_arrow(ax, x, y, size, color="white"):
    ax.annotate("", xy=(x, y + size), xytext=(x, y),
                arrowprops=dict(arrowstyle="->", color=color, lw=1.5), zorder=10)
    ax.text(x, y + size * 1.15, "N", ha="center", va="bottom",
            color=color, fontsize=7, fontweight="bold", zorder=10)


def render_matplotlib_fallback(scene: dict, out_path: Path, timestep: int,
                                zoom_radius=None, show_trajectory=True):
    stats = _scene_stats(scene)
    print("Scene stats:")
    print(f"  roads:   {stats['num_roads']}")
    print(f"  objects: {stats['num_objects']}")
    print(f"  road type counts: {stats['road_types']}")
    if stats["bounds"]:
        b = stats["bounds"]
        print(f"  map bounds x=[{b['x_min']:.1f}, {b['x_max']:.1f}]  "
              f"y=[{b['y_min']:.1f}, {b['y_max']:.1f}]")

    fig, ax = plt.subplots(figsize=(14, 14))
    ax.set_aspect("equal", adjustable="box")
    ax.set_facecolor(BG_COLOR)
    fig.patch.set_facecolor(BG_COLOR)

    # --- Draw roads ---
    for road in scene.get("roads", []):
        rtype = road.get("type", "unknown")
        style = ROAD_STYLE.get(rtype, ("#888888", 0.8, 2, 0.7, "-"))
        color, lw, zo, alpha, ls = style
        pts = road.get("geometry", [])
        xs = [p["x"] for p in pts if p.get("x", SENTINEL) > SENTINEL]
        ys = [p["y"] for p in pts if p.get("y", SENTINEL) > SENTINEL]

        if rtype == "stop_sign":
            if xs:
                ax.scatter(xs[:1], ys[:1], color=color, s=60, zorder=zo,
                           marker="8", edgecolors="white", linewidths=0.5)
        elif rtype == "crosswalk" and len(xs) >= 3:
            poly = plt.Polygon(list(zip(xs, ys)), closed=True,
                               facecolor=color, edgecolor=color,
                               linewidth=lw, alpha=alpha * 0.5, zorder=zo)
            ax.add_patch(poly)
            poly_edge = plt.Polygon(list(zip(xs, ys)), closed=True,
                                    fill=False, edgecolor=color,
                                    linewidth=lw, alpha=alpha, zorder=zo + 1)
            ax.add_patch(poly_edge)
        elif len(xs) >= 2:
            ax.plot(xs, ys, color=color, linewidth=lw, alpha=alpha,
                    linestyle=ls, zorder=zo, solid_capstyle="round")
        elif len(xs) == 1:
            ax.scatter(xs, ys, color=color, s=20, zorder=zo)

    # --- SDC trajectory ghost ---
    sdc_idx = scene.get("metadata", {}).get("sdc_track_index", None)
    if show_trajectory and sdc_idx is not None:
        objects = scene.get("objects", [])
        if sdc_idx < len(objects):
            sdc = objects[sdc_idx]
            sdc_positions = sdc.get("position", [])
            sdc_valids = sdc.get("valid", [True] * len(sdc_positions))
            tx = [p["x"] for p, v in zip(sdc_positions, sdc_valids)
                  if v and p.get("x", SENTINEL) > SENTINEL]
            ty = [p["y"] for p, v in zip(sdc_positions, sdc_valids)
                  if v and p.get("y", SENTINEL) > SENTINEL]
            if len(tx) > 1:
                ax.plot(tx, ty, color=SDC_COLOR, linewidth=1.0, alpha=0.35,
                        zorder=4, linestyle="--")

    # --- Draw agents ---
    for i, obj in enumerate(scene.get("objects", [])):
        positions = obj.get("position", [])
        valids = obj.get("valid", [True] * len(positions))
        if timestep >= len(positions):
            continue
        if not valids[timestep]:
            continue
        pos = positions[timestep]
        x, y = pos.get("x", SENTINEL), pos.get("y", SENTINEL)
        if x <= SENTINEL or y <= SENTINEL:
            continue

        is_sdc = (i == sdc_idx)
        otype = obj.get("type", "other")
        color = SDC_COLOR if is_sdc else OBJECT_COLORS.get(otype, OBJECT_COLORS["other"])
        length = float(obj.get("length", 4.6))
        width = float(obj.get("width", 2.0))

        headings = obj.get("heading", [0.0] * len(positions))
        yaw = headings[timestep] if timestep < len(headings) else 0.0

        c, s = np.cos(yaw), np.sin(yaw)
        corners = np.array([
            [-length/2, -width/2],
            [ length/2, -width/2],
            [ length/2,  width/2],
            [-length/2,  width/2],
        ])
        rot = np.array([[c, -s], [s, c]])
        corners = corners @ rot.T + np.array([x, y])

        edge_color = "white" if is_sdc else "#333333"
        edge_lw = 1.2 if is_sdc else 0.3
        alpha = 1.0 if is_sdc else 0.88
        zo = 8 if is_sdc else 6
        poly = plt.Polygon(corners, closed=True, facecolor=color,
                           edgecolor=edge_color, linewidth=edge_lw,
                           alpha=alpha, zorder=zo)
        ax.add_patch(poly)

        # Forward direction pip
        fwd = np.array([c, s]) * length * 0.4
        ax.annotate("", xy=(x + fwd[0], y + fwd[1]), xytext=(x, y),
                    arrowprops=dict(arrowstyle="-|>", color=edge_color,
                                   lw=0.6, mutation_scale=6),
                    zorder=zo + 1)

    # --- Axis limits ---
    if zoom_radius is not None:
        b = stats["bounds"]
        cx = (b["x_min"] + b["x_max"]) / 2 if b else 0
        cy = (b["y_min"] + b["y_max"]) / 2 if b else 0
        ax.set_xlim(cx - zoom_radius, cx + zoom_radius)
        ax.set_ylim(cy - zoom_radius, cy + zoom_radius)
    else:
        ax.autoscale()
        ax.margins(0.03)

    xlim = ax.get_xlim()
    ylim = ax.get_ylim()
    scene_w = xlim[1] - xlim[0]
    scene_h = ylim[1] - ylim[0]

    # --- Scale bar (bottom-left, ~15% of scene width) ---
    raw_bar = scene_w * 0.15
    # round to nearest 10 m or 50 m
    mag = 10 ** int(np.log10(max(raw_bar, 1)))
    bar_m = round(raw_bar / mag) * mag
    bar_x = xlim[0] + scene_w * 0.04
    bar_y = ylim[0] + scene_h * 0.04
    _draw_scale_bar(ax, bar_x, bar_y, bar_m)

    # --- North arrow (bottom-left, above scale bar) ---
    arrow_x = xlim[0] + scene_w * 0.05
    arrow_y = ylim[0] + scene_h * 0.09
    _draw_north_arrow(ax, arrow_x, arrow_y, scene_h * 0.04)

    # --- Legend ---
    road_handles = [
        mlines.Line2D([], [], color=ROAD_STYLE[k][0],
                      linewidth=1.5, linestyle=ROAD_STYLE[k][4], label=k)
        for k in ("road_edge", "lane", "road_line", "crosswalk", "driveway")
    ] + [
        mlines.Line2D([], [], marker="8", color=ROAD_STYLE["stop_sign"][0],
                      markersize=6, linestyle="None", label="stop_sign")
    ]
    agent_handles = [
        mpatches.Patch(color=SDC_COLOR, label="SDC (ego)"),
    ] + [
        mpatches.Patch(color=c, label=k) for k, c in OBJECT_COLORS.items()
    ]
    leg = ax.legend(handles=road_handles + agent_handles,
                    loc="upper right", fontsize=7,
                    framealpha=0.6, facecolor="#1a1a3a",
                    labelcolor="white", edgecolor="#555577",
                    ncol=2)

    scenario_id = scene.get("scenario_id", scene.get("name", out_path.stem))
    ax.set_title(
        f"{scenario_id}  |  t={timestep*0.1:.1f}s  "
        f"|  {stats['num_roads']} road features, {stats['num_objects']} agents",
        color="white", fontsize=9, pad=8,
    )
    ax.tick_params(left=False, bottom=False, labelleft=False, labelbottom=False)
    for spine in ax.spines.values():
        spine.set_visible(False)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150, bbox_inches="tight",
                facecolor=fig.get_facecolor())
    plt.close(fig)
    print(f"Saved: {out_path.resolve()}")


def render_gpudrive(scene_path: Path, out_path: Path, timestep: int):
    build_log = Path("/home/youngjae/gpudrive/logs/gpudrive_build.log")
    try:
        import madrona_gpudrive  # noqa: F401
    except ImportError as e:
        msg = (
            f"[render_scene] --use-gpudrive requested but madrona_gpudrive "
            f"is not importable: {e}\n"
            f"[render_scene] Check build log: {build_log}\n"
            f"[render_scene] Falling back to matplotlib renderer."
        )
        print(msg, file=sys.stderr)
        scene = load_scene(scene_path)
        render_matplotlib_fallback(scene, out_path, timestep)
        return

    from gpudrive.env.config import EnvConfig, SceneConfig, RenderConfig, RenderMode
    from gpudrive.env.dataset import SceneDataLoader
    from gpudrive.env.env_torch import GPUDriveTorchEnv
    import torch

    device = "cuda" if torch.cuda.is_available() else "cpu"
    env_config = EnvConfig(num_worlds=1)
    render_config = RenderConfig(render_mode=RenderMode.MATPLOTLIB)

    data_loader = SceneDataLoader(
        root=str(scene_path.parent),
        batch_size=1,
        dataset_size=1,
        file_prefix=scene_path.stem,
    )

    env = GPUDriveTorchEnv(
        config=env_config,
        data_loader=data_loader,
        max_cont_agents=env_config.max_controlled_agents,
        device=device,
        render_config=render_config,
    )
    env.reset()

    from gpudrive.visualize.core import MatplotlibVisualizer
    controlled_mask = env.cont_agent_mask

    viz = MatplotlibVisualizer(
        sim_object=env.sim,
        controlled_agent_mask=controlled_mask,
        goal_radius=env_config.dist_to_goal_threshold,
        backend="torch",
        num_worlds=1,
        render_config=render_config,
        env_config=env_config,
    )

    for _ in range(timestep):
        actions = torch.zeros(
            (1, env_config.max_controlled_agents, env.action_space.shape[-1]),
            device=device,
        )
        env.step_dynamics(actions)

    figs = viz.plot_simulator_state(env_indices=[0], time_steps=[timestep])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    figs[0].savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(figs[0])
    print(f"Saved: {out_path.resolve()}")


def main():
    args = _parse_args()
    scene_path = Path(args.scene).resolve()
    out_path = Path(args.out).resolve()

    if not scene_path.exists():
        print(f"[render_scene] ERROR: scene file not found: {scene_path}", file=sys.stderr)
        sys.exit(1)

    scene = load_scene(scene_path)

    if args.use_gpudrive:
        render_gpudrive(scene_path, out_path, args.timestep)
    else:
        render_matplotlib_fallback(scene, out_path, args.timestep,
                                   args.zoom_radius,
                                   getattr(args, "show_trajectory", True))


if __name__ == "__main__":
    main()
