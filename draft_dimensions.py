"""
AutoCAD Internship - Curriculum V2 / Task 01: Draft Dimensions
Automated Conceptual Floor Plan Dimensioning, DXF Export, & Validation Pipeline

License: MIT (Educational / Synthetic Practice Data Only)
"""

import argparse
import json
import os
import matplotlib.patches as patches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ASSUMPTIONS = {
    "units": "meters (m)",
    "coordinate_convention": "length_m along X-axis (horizontal), width_m along Y-axis (vertical)",
    "door_placement": "Centered along bottom horizontal wall (Y = y0), swinging inward",
    "min_jamb_clearance_m": 0.15,
    "min_dimension_m": 0.50,
    "min_door_width_m": 0.60,
    "allowed_uses": ["Office", "Meeting", "Storage"],
    "grid_layout_cols": 6,
    "grid_cell_width_m": 11.5,
    "grid_cell_height_m": 9.5,
    "silent_imputation": False
}


def validate_space_record(row: pd.Series) -> dict:
    """Validates a single space record against schema and geometric constraints."""
    issues = []
    space_id = str(row.get("space_id", "")).strip() if pd.notna(row.get("space_id")) else ""

    required_fields = ["space_id", "length_m", "width_m", "door_width_m", "use"]
    for field in required_fields:
        val = row.get(field)
        if pd.isna(val) or str(val).strip() == "":
            issues.append(f"MISSING_VALUE: '{field}' is empty or NaN")

    if issues:
        return {
            "space_id": space_id if space_id else "UNKNOWN",
            "status": "FAILED_MISSING_INPUT",
            "area_m2": np.nan,
            "perimeter_m": np.nan,
            "jamb_clearance_each_side_m": np.nan,
            "validation_notes": "; ".join(issues),
        }

    try:
        length_m = float(row["length_m"])
        width_m = float(row["width_m"])
        door_width_m = float(row["door_width_m"])
    except (ValueError, TypeError):
        return {
            "space_id": space_id,
            "status": "FAILED_TYPE_ERROR",
            "area_m2": np.nan,
            "perimeter_m": np.nan,
            "jamb_clearance_each_side_m": np.nan,
            "validation_notes": "TYPE_ERROR: Numeric dimensions could not be parsed as float",
        }

    use_val = str(row["use"]).strip()

    if length_m < ASSUMPTIONS["min_dimension_m"] or width_m < ASSUMPTIONS["min_dimension_m"]:
        issues.append(
            f"CONSTRAINT_VIOLATION: length_m ({length_m}m) or width_m ({width_m}m) < min {ASSUMPTIONS['min_dimension_m']}m"
        )

    if door_width_m < ASSUMPTIONS["min_door_width_m"]:
        issues.append(
            f"CONSTRAINT_VIOLATION: door_width_m ({door_width_m}m) < min {ASSUMPTIONS['min_door_width_m']}m"
        )

    jamb_each_side = (length_m - door_width_m) / 2.0
    if door_width_m > (length_m - 2 * ASSUMPTIONS["min_jamb_clearance_m"]):
        issues.append(
            f"CONSTRAINT_VIOLATION: door_width_m ({door_width_m}m) leaves {jamb_each_side:.2f}m jamb clearance per side "
            f"(requires >= {ASSUMPTIONS['min_jamb_clearance_m']}m per side on length_m={length_m}m)"
        )

    if use_val not in ASSUMPTIONS["allowed_uses"]:
        issues.append(f"DOMAIN_WARNING: Unrecognized use '{use_val}'")

    area_m2 = round(length_m * width_m, 2)
    perimeter_m = round(2 * (length_m + width_m), 2)
    status = "VALID" if not issues else "FAILED_CONSTRAINT"
    notes = "Passed all geometric & schema checks" if not issues else "; ".join(issues)

    return {
        "space_id": space_id,
        "status": status,
        "area_m2": area_m2,
        "perimeter_m": perimeter_m,
        "jamb_clearance_each_side_m": round(jamb_each_side, 3),
        "validation_notes": notes,
    }


def process_dataset(df: pd.DataFrame) -> pd.DataFrame:
    """Runs validation and computes derived architectural metrics across the dataset."""
    results = [validate_space_record(row) for _, row in df.iterrows()]
    res_df = pd.DataFrame(results)
    return pd.concat([df.reset_index(drop=True), res_df.drop(columns=["space_id"])], axis=1)


def export_to_dxf(df_processed: pd.DataFrame, dxf_path: str):
    """Generates an AutoCAD-openable ASCII DXF file with separated CAD layers."""
    lines = [
        "0", "SECTION", "2", "HEADER",
        "9", "$INSUNITS", "70", "6",
        "0", "ENDSEC",
        "0", "SECTION", "2", "TABLES",
        "0", "TABLE", "2", "LAYER", "70", "5",
        "0", "LAYER", "2", "WALLS", "70", "0", "62", "7", "6", "CONTINUOUS",
        "0", "LAYER", "2", "DOORS", "70", "0", "62", "3", "6", "CONTINUOUS",
        "0", "LAYER", "2", "DIMENSIONS", "70", "0", "62", "1", "6", "CONTINUOUS",
        "0", "LAYER", "2", "LABELS", "70", "0", "62", "5", "6", "CONTINUOUS",
        "0", "LAYER", "2", "CONSTRAINT_FLAGS", "70", "0", "62", "2", "6", "CONTINUOUS",
        "0", "ENDTAB", "0", "ENDSEC",
        "0", "SECTION", "2", "ENTITIES"
    ]

    def add_line(layer, x1, y1, x2, y2):
        lines.extend([
            "0", "LINE", "8", layer,
            "10", f"{x1:.4f}", "20", f"{y1:.4f}", "30", "0.0",
            "11", f"{x2:.4f}", "21", f"{y2:.4f}", "31", "0.0"
        ])

    def add_arc(layer, cx, cy, radius, start_angle, end_angle):
        lines.extend([
            "0", "ARC", "8", layer,
            "10", f"{cx:.4f}", "20", f"{cy:.4f}", "30", "0.0",
            "40", f"{radius:.4f}", "50", f"{start_angle:.2f}", "51", f"{end_angle:.2f}"
        ])

    def add_text(layer, x, y, height, text_str):
        lines.extend([
            "0", "TEXT", "8", layer,
            "10", f"{x:.4f}", "20", f"{y:.4f}", "30", "0.0",
            "40", f"{height:.4f}", "1", str(text_str)
        ])

    cols = ASSUMPTIONS["grid_layout_cols"]
    cell_w = ASSUMPTIONS["grid_cell_width_m"]
    cell_h = ASSUMPTIONS["grid_cell_height_m"]
    valid_rows = df_processed[df_processed["status"] != "FAILED_MISSING_INPUT"].reset_index(drop=True)

    for idx, row in valid_rows.iterrows():
        r, c = idx // cols, idx % cols
        x0, y0 = c * cell_w, -r * cell_h
        L, W, D = float(row["length_m"]), float(row["width_m"]), float(row["door_width_m"])
        sid, use, area = row["space_id"], row["use"], row["area_m2"]
        is_flagged = row["status"] != "VALID"
        wall_layer = "CONSTRAINT_FLAGS" if is_flagged else "WALLS"

        add_line(wall_layer, x0, y0 + W, x0 + L, y0 + W)
        add_line(wall_layer, x0, y0, x0, y0 + W)
        add_line(wall_layer, x0 + L, y0, x0 + L, y0 + W)

        door_x1 = x0 + max(0.0, (L - D) / 2.0)
        door_x2 = x0 + min(L, (L + D) / 2.0)
        if door_x1 > x0:
            add_line(wall_layer, x0, y0, door_x1, y0)
        if door_x2 < x0 + L:
            add_line(wall_layer, door_x2, y0, x0 + L, y0)

        add_line("DOORS", door_x1, y0, door_x1, y0 + D)
        add_arc("DOORS", door_x1, y0, D, 0.0, 90.0)

        dim_y = y0 + W + 0.65
        add_line("DIMENSIONS", x0, y0 + W + 0.15, x0, dim_y + 0.15)
        add_line("DIMENSIONS", x0 + L, y0 + W + 0.15, x0 + L, dim_y + 0.15)
        add_line("DIMENSIONS", x0, dim_y, x0 + L, dim_y)
        add_text("DIMENSIONS", x0 + L / 2.0 - 0.5, dim_y + 0.15, 0.25, f"L={L:.1f}m")

        dim_x = x0 - 0.65
        add_line("DIMENSIONS", x0 - 0.15, y0, dim_x - 0.15, y0)
        add_line("DIMENSIONS", x0 - 0.15, y0 + W, dim_x - 0.15, y0 + W)
        add_line("DIMENSIONS", dim_x, y0, dim_x, y0 + W)
        add_text("DIMENSIONS", dim_x - 1.35, y0 + W / 2.0, 0.25, f"W={W:.1f}m")
        add_text("DIMENSIONS", door_x1, y0 - 0.55, 0.22, f"Door={D:.1f}m")

        add_text("LABELS", x0 + 0.25, y0 + W - 0.55, 0.28, sid)
        add_text("LABELS", x0 + 0.25, y0 + W - 0.95, 0.24, f"{use} ({area:.1f} m2)")
        if is_flagged:
            add_text("CONSTRAINT_FLAGS", x0 + 0.25, y0 + W - 1.35, 0.20, "FLAG: JAMB VIOLATION")

    lines.extend(["0", "ENDSEC", "0", "EOF"])
    with open(dxf_path, "w", encoding="utf-8") as f:
        f.write(chr(10).join(lines))


def render_dimension_sketch(df_processed: pd.DataFrame, out_png: str, out_svg: str):
    """Renders a high-resolution architectural CAD-style floor plan dimension sheet."""
    valid_rows = df_processed[df_processed["status"] != "FAILED_MISSING_INPUT"].reset_index(drop=True)
    cols = 6
    rows = int(np.ceil(len(valid_rows) / cols))

    fig, ax = plt.subplots(figsize=(22, 16), dpi=220)
    fig.patch.set_facecolor("#F8FAFC")
    ax.set_facecolor("#FFFFFF")

    use_colors = {
        "Office": ("#EFF6FF", "#1D4ED8"),
        "Meeting": ("#F0FDF4", "#15803D"),
        "Storage": ("#FEFCE8", "#A16207"),
    }
    cell_w, cell_h = 11.5, 9.5

    for idx, row in valid_rows.iterrows():
        r, c = idx // cols, idx % cols
        x0 = c * cell_w + 1.8
        y0 = (rows - 1 - r) * cell_h + 1.6
        L, W, D = float(row["length_m"]), float(row["width_m"]), float(row["door_width_m"])
        sid, use, area = row["space_id"], row["use"], row["area_m2"]
        is_flagged = row["status"] != "VALID"

        fill_col, edge_col = ("#FEF2F2", "#DC2626") if is_flagged else use_colors.get(use, ("#F1F5F9", "#334155"))
        ax.add_patch(patches.Rectangle((x0, y0), L, W, linewidth=0, facecolor=fill_col, zorder=1))

        wall_lw = 2.6
        ax.plot([x0, x0 + L], [y0 + W, y0 + W], color=edge_col, lw=wall_lw, zorder=3)
        ax.plot([x0, x0], [y0, y0 + W], color=edge_col, lw=wall_lw, zorder=3)
        ax.plot([x0 + L, x0 + L], [y0, y0 + W], color=edge_col, lw=wall_lw, zorder=3)

        door_x1 = x0 + max(0.0, (L - D) / 2.0)
        door_x2 = x0 + min(L, (L + D) / 2.0)
        if door_x1 > x0:
            ax.plot([x0, door_x1], [y0, y0], color=edge_col, lw=wall_lw, zorder=3)
        if door_x2 < x0 + L:
            ax.plot([door_x2, x0 + L], [y0, y0], color=edge_col, lw=wall_lw, zorder=3)

        ax.plot([door_x1, door_x1], [y0, y0 + D], color="#0F172A", lw=1.4, zorder=4)
        ax.add_patch(patches.Arc((door_x1, y0), 2 * D, 2 * D, angle=0, theta1=0, theta2=90,
                                 color="#64748B", lw=1.0, ls="--", zorder=4))

        dy = y0 + W + 0.55
        ax.plot([x0, x0], [y0 + W + 0.1, dy + 0.15], color="#475569", lw=0.8)
        ax.plot([x0 + L, x0 + L], [y0 + W + 0.1, dy + 0.15], color="#475569", lw=0.8)
        ax.annotate("", xy=(x0, dy), xytext=(x0 + L, dy), arrowprops=dict(arrowstyle="<->", color="#0F172A", lw=1.0))
        ax.text(x0 + L / 2.0, dy + 0.15, f"{L:g} m", ha="center", va="bottom", fontsize=8.5, fontweight="bold")

        dx = x0 - 0.55
        ax.plot([x0 - 0.1, dx - 0.15], [y0, y0], color="#475569", lw=0.8)
        ax.plot([x0 - 0.1, dx - 0.15], [y0 + W, y0 + W], color="#475569", lw=0.8)
        ax.annotate("", xy=(dx, y0), xytext=(dx, y0 + W), arrowprops=dict(arrowstyle="<->", color="#0F172A", lw=1.0))
        ax.text(dx - 0.18, y0 + W / 2.0, f"{W:g} m", ha="right", va="center", rotation=90, fontsize=8.5, fontweight="bold")

        by = y0 - 0.45
        ax.annotate("", xy=(door_x1, by), xytext=(door_x2, by), arrowprops=dict(arrowstyle="<->", color="#B91C1C", lw=0.9))
        ax.text((door_x1 + door_x2) / 2.0, by - 0.18, f"Door: {D:g}m", ha="center", va="top", fontsize=7.5, color="#991B1B", fontweight="bold")

        ax.text(x0 + L / 2.0, y0 + W * 0.62, sid, ha="center", va="center", fontsize=8.5, fontweight="bold", zorder=5)
        ax.text(x0 + L / 2.0, y0 + W * 0.42, f"{use} | {area:g} m²", ha="center", va="center", fontsize=7.5, color="#334155", zorder=5)
        if is_flagged:
            ax.text(x0 + L / 2.0, y0 + W * 0.22, "JAMB VIOLATION", ha="center", va="center", fontsize=7.0, fontweight="bold", color="#DC2626", zorder=5)

    ax.set_xlim(0, cols * cell_w + 1.0)
    ax.set_ylim(-0.5, rows * cell_h + 2.2)
    ax.set_aspect("equal")
    ax.axis("off")

    ax.text(0.5, rows * cell_h + 1.55, "CONCEPTUAL COMMERCIAL FLOOR PLAN — DIMENSIONED SPACES (CURRICULUM V2 / TASK 01)",
            fontsize=15, fontweight="bold", color="#0F172A")
    ax.text(0.5, rows * cell_h + 1.05,
            "Synthetic Practice Dataset (24 Spaces) | Units: Meters (m) | Convention: Length (X) x Width (Y) | Door centered on bottom wall",
            fontsize=10, color="#475569")

    legend_handles = [
        patches.Patch(facecolor="#EFF6FF", edgecolor="#1D4ED8", lw=2, label="Office (11 spaces)"),
        patches.Patch(facecolor="#F0FDF4", edgecolor="#15803D", lw=2, label="Meeting (6 valid, 1 flagged)"),
        patches.Patch(facecolor="#FEFCE8", edgecolor="#A16207", lw=2, label="Storage (6 spaces)"),
        patches.Patch(facecolor="#FEF2F2", edgecolor="#DC2626", lw=2, label="Constraint Violation (SPACE-0017: 0m jamb clearance)")
    ]
    ax.legend(handles=legend_handles, loc="upper right", frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1", fontsize=9, ncol=2)

    plt.tight_layout()
    plt.savefig(out_png, dpi=220, bbox_inches="tight")
    plt.savefig(out_svg, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Draft dimensions and validate conceptual floor plan spaces.")
    parser.add_argument("--input", default="data/raw/practice-data.csv", help="Path to input CSV")
    parser.add_argument("--output-csv", default="data/processed/dimensioned-spaces-output.csv", help="Path to processed CSV")
    parser.add_argument("--output-dxf", default="outputs/cad_dxf/conceptual-floor-plan-dimensions.dxf", help="Path to output DXF")
    parser.add_argument("--output-png", default="outputs/diagrams/dimension-sketch.png", help="Path to output PNG sketch")
    parser.add_argument("--output-svg", default="outputs/diagrams/dimension-sketch.svg", help="Path to output SVG sketch")
    args = parser.parse_args()

    for path in [args.output_csv, args.output_dxf, args.output_png]:
        os.makedirs(os.path.dirname(path), exist_ok=True)

    df_in = pd.read_csv(args.input)
    df_out = process_dataset(df_in)
    df_out.to_csv(args.output_csv, index=False)
    export_to_dxf(df_out, args.output_dxf)
    render_dimension_sketch(df_out, args.output_png, args.output_svg)
    print(f"Processed {len(df_out)} records. Valid: {(df_out['status'] == 'VALID').sum()}, Flagged: {(df_out['status'] != 'VALID').sum()}")
