# AutoCAD Internship — Curriculum V2 / Task 01: Draft Dimensions

## 1. Project Overview & Objective
This repository contains a reproducible, simulated commercial floor plan dimensioning and validation workflow completed for **Curriculum V2 / Task 01 (Draft Dimensions)**. Using the supplied 24-record synthetic practice dataset (`practice-data.csv`), the pipeline validates geometric and schema rules without silent data imputation, generates an **AutoCAD-openable ASCII DXF (`conceptual-floor-plan-dimensions.dxf`)**, renders vector/raster dimension sketches, and logs formal verification tests.

> **Disclaimer:** All spatial records and test cases in this repository are synthetic practice inputs created strictly for educational simulation. They do not represent real client floor plans or validated architectural/construction safety specifications.

---

## 2. Tools & Environment
* **CAD / Vector Output:** AutoCAD-compatible ASCII DXF R12/R2000 (`$INSUNITS = 6` [Meters]) openable directly in Autodesk AutoCAD, LibreCAD, and QCAD.
* **Automation & Verification Engine:** Python 3 (`pandas`, `numpy`, `matplotlib`).
* **Version Control & Structure:** Modular repository separating raw immutable inputs (`data/raw/`) from processed outputs (`data/processed/`, `outputs/`, `validation/`).

---

## 3. Documented Input Assumptions & Constraints
Recorded in `data/processed/initial-assumptions.json` prior to executing geometry generation:
1. **Units & Schema:** All linear measurements (`length_m`, `width_m`, `door_width_m`) are in **meters (`m`)**. `space_id` is preserved as text (`SPACE-0001` to `SPACE-0024`).
2. **Coordinate Convention:** `length_m` is drafted along the horizontal **X-axis**; `width_m` is drafted along the vertical **Y-axis**.
3. **Door Placement Convention:** Doors are centered horizontally along the bottom wall (`Y = y0`) with an inward 90-degree swing arc.
4. **No Silent Replacement:** Missing, empty, or non-numeric values are explicitly rejected (`FAILED_MISSING_INPUT` / `FAILED_TYPE_ERROR`) and never silently imputed.
5. **Geometric Constraints:**
   * Minimum room length or width: `>= 0.50 m`
   * Minimum door opening width: `>= 0.60 m`
   * **Minimum Wall Jamb Clearance:** At least `0.15 m` of structural wall pier is required on each side of a centered door opening (`door_width_m <= length_m - 0.30 m`).

---

## 4. Quantitative Results & Dataset Findings

Across the **24 practice spaces** (`practice-data.csv`):
* **Total Gross Floor Area:** `554.0 m²` (Mean: `23.08 m²`, Median: `21.0 m²`, Min: `4.0 m²`, Max: `48.0 m²`)
* **Validation Pass Rate:** **23 / 24 spaces passed (`VALID`)**; **1 space (`SPACE-0017`) triggered a geometric constraint violation (`FAILED_CONSTRAINT`)**.

| Space Use | Space Count | Total Area (m²) | Mean Area (m²) | Area Share (%) | Validation Status |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Office** | 11 | 278.0 | 25.27 | 50.18% | 11 Valid, 0 Flagged |
| **Meeting** | 7 | 163.0 | 23.29 | 29.42% | 6 Valid, 1 Flagged (`SPACE-0017`) |
| **Storage** | 6 | 113.0 | 18.83 | 20.40% | 6 Valid, 0 Flagged |
| **Total** | **24** | **554.0** | **23.08** | **100.00%** | **23 Valid, 1 Flagged** |

### Anomaly Highlight: `SPACE-0017`
* **Input Values:** `length_m = 2`, `width_m = 2`, `door_width_m = 2`, `use = Meeting`.
* **Observation:** Because `door_width_m` (`2.0 m`) equals the entire wall span `length_m` (`2.0 m`), left and right jamb clearances are `0.00 m`, leaving zero structural wall return to mount a door frame.
* **Handling:** Preserved raw input without modification, flagged as `FAILED_CONSTRAINT` in `dimensioned-spaces-output.csv`, highlighted in red on `dimension-sketch.png`, and isolated on the `CONSTRAINT_FLAGS` layer in `conceptual-floor-plan-dimensions.dxf`.

---

## 5. Validation Matrix (`validation/validation-template.csv`)

| Test ID | Test Case | Expected Result | Observed Result | Pass/Fail | Evidence |
| :--- | :--- | :--- | :--- | :---: | :--- |
| **T01** | **Normal input** (`SYN-T01-NORMAL`: L=5m, W=4m, Door=1m, Use=Meeting; plus 23 valid rows in `practice-data.csv`) | Passes validation (`VALID`), computes `area=20.0 m²`, `perimeter=18.0 m`, `jamb=2.0 m/side`, and exports layered CAD geometry. | `status=VALID`; `area_m2=20.0`; `perimeter_m=18.0`; `jamb_clearance_each_side_m=2.0`. Rendered cleanly to DXF and PNG. | **PASS** | `validation/synthetic-test-execution-log.csv`, `outputs/cad_dxf/conceptual-floor-plan-dimensions.dxf` |
| **T02** | **Missing or empty input** (`SYN-T02-MISSING`: L=6m, `width_m=NaN`, `door_width_m=""`, Use=Office) | Pipeline does not silently replace missing values; flags `FAILED_MISSING_INPUT`, outputs `NaN` for derived metrics, and omits CAD entity. | `status=FAILED_MISSING_INPUT`; `area_m2=NaN`; Notes: `MISSING_VALUE: 'width_m' is empty or NaN; MISSING_VALUE: 'door_width_m' is empty or NaN`. | **PASS** | `validation/synthetic-test-execution-log.csv`, `src/draft_dimensions.py` |
| **T03** | **Constraint violation** (`SYN-T03-CONSTRAINT` & raw `SPACE-0017`: L=2m, W=2m, Door=2m, Use=Meeting) | Flags jamb clearance violation (`0.00 m/side < 0.15 m/side` min) with `FAILED_CONSTRAINT` and isolates on `CONSTRAINT_FLAGS` layer. | `status=FAILED_CONSTRAINT`; `jamb_clearance_each_side_m=0.0`; flagged in both synthetic log and raw row 17 (`SPACE-0017`). | **PASS** | `validation/synthetic-test-execution-log.csv`, `data/processed/dimensioned-spaces-output.csv` |
| **T04** | **Minimum dimension boundary** (`SYN-T04-MIN-DIM`: L=0.3m, W=3m, Door=1m, Use=Storage) | Flags violation of `min_dimension_m` (`0.3m < 0.50m`) and jamb clearance with `FAILED_CONSTRAINT`. | `status=FAILED_CONSTRAINT`; Notes flagged both `length_m (0.3m) < min 0.5m` and negative jamb clearance (`-0.35m`). | **PASS** | `validation/synthetic-test-execution-log.csv` |

---

## 6. How to Reproduce
```bash
pip install -r requirements.txt
python src/draft_dimensions.py
```
*(Open `outputs/cad_dxf/conceptual-floor-plan-dimensions.dxf` in AutoCAD, LibreCAD, or QCAD to inspect the 5 CAD layers.)*

---

## 7. Limitations & Conclusion
* **Limitations:** Spaces are drafted as independent conceptual cells on a uniform layout grid rather than a single contiguous building shell with shared partition walls, wall thicknesses, or circulation corridors. Door swing direction is standardized inward on the bottom wall because orientation metadata is not supplied in `practice-data.csv`.
* **Conclusion:** The pipeline successfully transforms raw tabular spatial specifications into verified, layered CAD geometry (`.dxf`) and annotated visual dimension sheets while enforcing strict data-hygiene rules. Automatically flagging `SPACE-0017` demonstrates why programmatic constraint checks before CAD drafting prevent unbuildable zero-jamb door openings from entering downstream architectural drawings.
