#!/usr/bin/env python3
"""Step 02c: provenance-locked Mistele/Brouwer KiDS covariance validation.

This step supersedes the legacy hard-coded Mistele benchmark embedded in
step_02_bullet_disformal_raytrace.py.  It evaluates the zero-per-halo-parameter
TEP circular-velocity prediction against the published Mistele et al. (2024)
tables archived in data/external/. The publisher's full machine-readable
Table 1 supplies the velocities. Use the source paper's 50–1000 kpc
point-mass and isolation window, the properly averaged Table 2 baryonic
masses, and a coherent 0.1 dex mass-scale covariance. Retain the
previous ASCII-preview result and report the broader radial sample
and mass-bin covariance sensitivity for comparison.

The diagonal covariance contains the published statistical and deprojection
systematic errors.  Mistele et al. state that their full covariance matrices
are available on request; no unpublished radial covariance is fabricated here.
The Brouwer et al. (2021) ESD files and covariance archive are hash-locked as
provenance for the underlying KiDS lensing data release, but the numerical
validation below uses the Mistele ASCII circular-velocity and mass tables.

Reference regression values for the present canonical input files are
chi2 = 34.457 (sigma=1), 116.574 (sigma=0), and 1708.441 (baryonic GR) at
N = 40.  The script fails if either a source hash or these regression values
are not reproduced.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from utils.logger import print_status

STEP_NUM = "02c"
OUTPUT_PATH = PROJECT_ROOT / "results" / "step_02c_mistele_covariance_validation.json"

# The constants module is a value registry without intra-package imports.  It
# is loaded by path so this provenance validator remains executable even when
# the wider core package requires a newer Python feature than the local system
# interpreter provides.
_CONSTANTS_PATH = PROJECT_ROOT / "core" / "constants.py"
_spec = importlib.util.spec_from_file_location("tep_gl_constants", _CONSTANTS_PATH)
tep_const = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tep_const)

G_SI = tep_const.G_NEWTON
MSUN = tep_const.M_SUN
MPC = tep_const.MPC_TO_M
KPC = MPC / 1.0e3
G_T = tep_const.G_T_TRANSITION
BETA_A = tep_const.BETA_A
A0_MOND = tep_const.A0_MOND_BENCHMARK

# Same two-branch algebraic response used in step_02.  For
# P_,X = k sqrt(xi) + 2 xi the deep-branch equation is
# c1 q y^2 + q^2 y^3 = 1 with c1 = k/sqrt(2).
K_TWO_BRANCH = 4.0 * np.sqrt(2.0) * abs(BETA_A) * G_T / A0_MOND
C1_TWO_BRANCH = K_TWO_BRANCH / np.sqrt(2.0)

# SHA-256 locks for the archived external inputs.  These are provenance locks,
# not optional checksums: changing any input invalidates the validation.
EXPECTED_SHA256 = {
    "mistele_table1_mrt": (
        "data/external/mistele2024_arxiv/apjlad54b0t1_mrt.txt",
        "2d2f446b70fbc74d8fa6fe66b51f69ac7615dcec1214a4f75bb62f900c947c71",
    ),
    "mistele_table1_ascii": (
        "data/external/mistele2024_arxiv/apjlad54b0t1_ascii.txt",
        "dc4f0650c9be84445e6950f7d83a71364ffb07b6951aaac43e676fb1de59fb65",
    ),
    "mistele_table2_ascii": (
        "data/external/mistele2024_arxiv/apjlad54b0t2_ascii.txt",
        "36d7e8a647af4f7fb7ff63474eb33bbc8aa42524fb02b445aa35eec298af5614",
    ),
    "mistele_rar_eprint": (
        "data/external/mistele2024_arxiv/2310.15248.eprint",
        "439fb0ad375d3658d8efd46873be95b6cb8ae6aa0b4a80b564fe6e0d4ac64c25",
    ),
    "mistele_btfr_eprint": (
        "data/external/mistele2024_arxiv/2406.09685.eprint",
        "4a3ae0518cefddcb2aae64bed7c4fdf0eff1f8d6bcccbb8a55327081f87959e0",
    ),
    "mistele_rar_source": (
        "data/external/mistele2024_arxiv/src/lensing-RAR.tex",
        "561822fdde5a3c6d37dfdb85d75d358e9ea3c68cb27c0ef63b81413ecc6aa6b0",
    ),
    "mistele_btfr_source": (
        "data/external/mistele2024_arxiv/src2406/lensing-BTFR.tex",
        "727bfc7e3723f4d616b014a4ef009e17604e0d24fab8017c00a4b739a8836a55",
    ),
    "brouwer_rar_tar": (
        "data/external/brouwer2021_rar/brouwer2021_rar.tar",
        "73adc2d4e848fa0a6a43187f7b5447e749b92eaec4a795b9902b0beaf8a78733",
    ),
    "brouwer_readme": (
        "data/external/brouwer2021_rar/brouwer2021_rar_README.txt",
        "b3680580696c5dbf5671c700d5e8f90fbfd1dc614fa7e3e07b2f66d1624e8645",
    ),
    "brouwer_fig3_massbin1": (
        "data/external/brouwer2021_rar/extracted/Fig-3_Lensing-rotation-curves_Massbin-1.txt",
        "cd8171d248a5c660701c2fcfb5f39eea01ae57b5b9ec2bae233e5aef77e7d78e",
    ),
    "brouwer_fig3_massbin2": (
        "data/external/brouwer2021_rar/extracted/Fig-3_Lensing-rotation-curves_Massbin-2.txt",
        "279d82e4faee34041221b617f0ce9cfc97966c431616c94608b0983e60421ae7",
    ),
    "brouwer_fig3_massbin3": (
        "data/external/brouwer2021_rar/extracted/Fig-3_Lensing-rotation-curves_Massbin-3.txt",
        "88eca49e85504c1eb6ce11e09edcdda37c0903dd678f2207ed4bca4fa31f7a22",
    ),
    "brouwer_fig3_massbin4": (
        "data/external/brouwer2021_rar/extracted/Fig-3_Lensing-rotation-curves_Massbin-4.txt",
        "05853565ae193347adff22f8aec58c50f80b2e22866fb9c532137c6f198a79e1",
    ),
    "brouwer_fig3_covariance": (
        "data/external/brouwer2021_rar/extracted/Fig-3_Lensing-rotation-curves_Massbins_covmatrix.txt",
        "e2568b34578a4752c4cdc25c23cd38c896ac1c5e0477cce3fe8d7b32e4954445",
    ),
}

REFERENCE_CHI2 = {
    "tep_sigma1_canonical": 34.457,
    "tep_sigma0_lapse_only": 116.574,
    "gr_baryons_only": 1708.441,
}
REFERENCE_TOLERANCE = 5.0e-4
EXPECTED_PROPER_LOG_MB = np.array([10.10, 10.66, 10.96, 11.29])
EXPECTED_BIN_EDGES = [9.0, 10.5, 10.8, 11.1, 11.5]
MASS_SYSTEMATIC_DEX = 0.1
DERIVATIVE_STEP_DEX = 1.0e-4

MODELS = {
    "tep_sigma1_canonical": {
        "scalar_weight": 2.0,
        "label": "canonical sigma=1 reciprocal light-cone closure (2x optical weight)",
    },
    "tep_sigma0_lapse_only": {
        "scalar_weight": 1.0,
        "label": "minimal lapse-only sigma=0 diagnostic (1x optical weight)",
    },
    "gr_baryons_only": {
        "scalar_weight": 0.0,
        "label": "General Relativity with baryons only (no temporal refraction)",
    },
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_provenance(root: Path = PROJECT_ROOT) -> dict:
    provenance = {}
    errors = []
    for key, (rel, expected) in EXPECTED_SHA256.items():
        path = root / rel
        entry = {
            "path": rel,
            "expected_sha256": expected,
            "exists": path.exists(),
        }
        if not path.exists():
            errors.append(f"missing provenance input for {key}: {rel}")
        else:
            actual = sha256_file(path)
            entry.update({
                "actual_sha256": actual,
                "size_bytes": path.stat().st_size,
                "sha256_match": actual == expected,
            })
            if actual != expected:
                errors.append(f"sha256 mismatch for {key}: {rel}")
        provenance[key] = entry
    if errors:
        raise RuntimeError("provenance lock failed: " + "; ".join(errors))
    return provenance


def parse_table1(path: Path) -> dict:
    rows = []
    value_re = re.compile(r"^([0-9.]+) \+or- ([0-9.]+) \+or- ([0-9.]+)$")
    for line in path.read_text().splitlines():
        cells = [cell.strip() for cell in line.split("\t") if cell.strip()]
        if len(cells) != 6 or cells[0] != "All":
            continue
        try:
            logr = float(cells[1])
        except ValueError:
            continue
        parsed_cells = []
        for cell in cells[2:]:
            match = value_re.match(cell)
            if match is None:
                raise ValueError(f"unparseable Table 1 velocity cell: {cell!r}")
            parsed_cells.append(tuple(float(x) for x in match.groups()))
        rows.append((logr, parsed_cells))

    if len(rows) != 5:
        raise ValueError(f"expected the 5 published ASCII radial rows of Mistele Table 1, found {len(rows)}")
    if any(len(parsed) != 4 for _, parsed in rows):
        raise ValueError("expected four mass-bin velocity columns in every Table 1 row")

    logr = np.array([row[0] for row in rows], dtype=float)
    velocities = np.array([[cell[0] for cell in row[1]] for row in rows], dtype=float)
    stat_errors = np.array([[cell[1] for cell in row[1]] for row in rows], dtype=float)
    sys_errors = np.array([[cell[2] for cell in row[1]] for row in rows], dtype=float)

    text = path.read_text()
    edge_match = re.search(r"bin edges[^\n]*?\[([0-9., ]+)\]", text)
    if edge_match is None:
        raise ValueError("could not parse mass-bin edges from Table 1 note")
    bin_edges = [float(x.strip()) for x in edge_match.group(1).split(",")]
    if bin_edges != EXPECTED_BIN_EDGES:
        raise ValueError(f"unexpected mass-bin edges {bin_edges}; expected {EXPECTED_BIN_EDGES}")

    return {
        "log10_radius_kpc": logr,
        "radius_kpc": 10.0 ** logr,
        "velocity_km_s": velocities,
        "statistical_error_km_s": stat_errors,
        "deprojection_systematic_error_km_s": sys_errors,
        "mass_bin_edges": bin_edges,
    }


def parse_table1_mrt(path: Path) -> dict:
    """Read the full-table 'All' rows in the finite point-mass benchmark."""
    rows = []
    for line in path.read_text().splitlines():
        if line[:24].strip() != "All":
            continue
        radius = float(line[25:32])
        if radius >= 1000.0:
            continue
        # The published byte ranges retain any omitted velocity cells.
        values = [float(line[33 + 7 * k:39 + 7 * k]) for k in range(12)]
        rows.append((radius, values))
    radius = np.array([r for r, _ in rows])
    if len(rows) != 12 or not np.all(np.diff(radius) > 0):
        raise ValueError("expected 12 increasing all-galaxy radii below 1000 kpc")
    measurements = np.array([v for _, v in rows]).reshape(-1, 4, 3)
    return {
        "radius_kpc": radius,
        "log10_radius_kpc": np.log10(radius),
        "velocity_km_s": measurements[:, :, 0],
        "statistical_error_km_s": measurements[:, :, 1],
        "deprojection_systematic_error_km_s": measurements[:, :, 2],
        "mass_bin_edges": EXPECTED_BIN_EDGES,
    }


def summarize_window(table: dict, masses: np.ndarray, mask: np.ndarray) -> dict:
    """Apply the same calibrated models and covariance to a radial selection."""
    radius = table["radius_kpc"][mask]
    observed = table["velocity_km_s"][mask].T.ravel()
    stat = table["statistical_error_km_s"][mask].T.ravel()
    deproj = table["deprojection_systematic_error_km_s"][mask].T.ravel()
    diagonal = np.diag(stat**2 + deproj**2)
    mass = np.repeat(masses, len(radius))
    r_m = np.tile(radius * KPC, len(masses))
    same_bin = mass[:, None] == mass[None, :]
    models = {}
    for key, model in MODELS.items():
        weight = model["scalar_weight"]
        residual = observed - circular_velocity_km_s(mass, r_m, weight)
        shift = MASS_SYSTEMATIC_DEX * circular_velocity_derivative_dex(mass, r_m, weight)
        common = np.outer(shift, shift)
        models[key] = {
            "chi2_common_scale": float(residual @ np.linalg.solve(diagonal + common, residual)),
            "chi2_independent_mass_bins": float(
                residual @ np.linalg.solve(diagonal + common * same_bin, residual)
            ),
        }
    return {"n_points": len(observed), "radius_kpc": radius.tolist(), "models": models}


def parse_table2_proper_masses(path: Path) -> np.ndarray:
    masses = []
    pattern = re.compile(r"^All \(R < 300 kpc\)\s+([0-9.]+)\s+([0-9.]+) \+or- ([0-9.]+)")
    for line in path.read_text().splitlines():
        match = pattern.match(line.strip())
        if match:
            masses.append(float(match.group(1)))
        if len(masses) == 4:
            break
    masses = np.array(masses, dtype=float)
    if masses.shape != (4,):
        raise ValueError(f"expected four All (R < 300 kpc) mass rows in Table 2, found {masses.shape[0]}")
    if not np.allclose(masses, EXPECTED_PROPER_LOG_MB, atol=2.0e-12, rtol=0.0):
        raise ValueError(
            "properly averaged masses do not match the validated values "
            f"{EXPECTED_PROPER_LOG_MB.tolist()}: {masses.tolist()}"
        )
    return masses


def solve_two_branch_y(q):
    q = np.maximum(np.asarray(q, dtype=float), 1.0e-30)
    y = np.where(q < 1.0, np.sqrt(1.0 / (C1_TWO_BRANCH * q)), q ** (-2.0 / 3.0))
    for _ in range(50):
        residual = C1_TWO_BRANCH * q * y ** 2 + q ** 2 * y ** 3 - 1.0
        derivative = 2.0 * C1_TWO_BRANCH * q * y + 3.0 * q ** 2 * y ** 2
        y = np.maximum(y - residual / derivative, 1.0e-30)
    return y


def circular_velocity_km_s(log10_mass, radius_m, scalar_weight):
    mass_kg = (10.0 ** log10_mass) * MSUN
    g_bar = G_SI * mass_kg / radius_m ** 2
    q = g_bar / G_T
    y = solve_two_branch_y(q)
    return np.sqrt(radius_m * g_bar * (1.0 + scalar_weight * y)) / 1.0e3


def circular_velocity_derivative_dex(log10_mass, radius_m, scalar_weight):
    h = DERIVATIVE_STEP_DEX
    high = circular_velocity_km_s(log10_mass + h, radius_m, scalar_weight)
    low = circular_velocity_km_s(log10_mass - h, radius_m, scalar_weight)
    return (high - low) / (2.0 * h)


def validate_brouwer_archive(root: Path) -> dict:
    """Structural checks on the archived Brouwer Fig. 3 ESD release.

    These files are not used as a substitute for the unpublished Mistele
    covariance; the checks establish that the archived underlying KiDS release
    is complete and internally consistent.
    """
    extracted = root / "data" / "external" / "brouwer2021_rar" / "extracted"
    massbin_rows = []
    for index in range(1, 5):
        path = extracted / f"Fig-3_Lensing-rotation-curves_Massbin-{index}.txt"
        data = np.loadtxt(path)
        if data.shape != (15, 8):
            raise ValueError(f"unexpected Brouwer mass-bin table shape for bin {index}: {data.shape}")
        massbin_rows.append({
            "bin": index,
            "n_rows": int(data.shape[0]),
            "radius_min_mpc": float(np.min(data[:, 0])),
            "radius_max_mpc": float(np.max(data[:, 0])),
        })
    cov = np.loadtxt(extracted / "Fig-3_Lensing-rotation-curves_Massbins_covmatrix.txt")
    if cov.shape != (3600, 7):
        raise ValueError(f"unexpected Brouwer covariance table shape: {cov.shape}")
    diagonal = cov[np.isclose(cov[:, 0], cov[:, 1]) & np.isclose(cov[:, 2], cov[:, 3])]
    if diagonal.size == 0 or np.any(diagonal[:, 4] <= 0.0):
        raise ValueError("Brouwer covariance diagonal is missing or non-positive")
    return {
        "massbin_profiles": massbin_rows,
        "covariance_shape": [int(cov.shape[0]), int(cov.shape[1])],
        "n_positive_diagonal_entries": int(diagonal.shape[0]),
        "use_in_chi2": False,
        "note": (
            "Brouwer et al. Fig. 3 ESD products and their covariance are provenance-locked "
            "as the underlying KiDS release. They are not substituted for the unpublished "
            "Mistele et al. circular-velocity covariance; the chi-squared covariance here "
            "is the published diagonal velocity covariance plus the coherent rank-one "
            "mass-scale covariance."
        ),
    }


def compute_mistele_covariance_validation(root: Path = PROJECT_ROOT, enforce_reference: bool = True) -> dict:
    provenance = verify_provenance(root)
    full_table = parse_table1_mrt(root / EXPECTED_SHA256["mistele_table1_mrt"][0])
    preview = parse_table1(root / EXPECTED_SHA256["mistele_table1_ascii"][0])
    primary = full_table["radius_kpc"] > 50.0
    table1 = {key: value[primary] if isinstance(value, np.ndarray) else value
              for key, value in full_table.items()}
    proper_log_masses = parse_table2_proper_masses(root / EXPECTED_SHA256["mistele_table2_ascii"][0])
    brouwer_archive = validate_brouwer_archive(root)

    radius_kpc = table1["radius_kpc"]
    radius_m = radius_kpc * KPC
    observed = table1["velocity_km_s"]  # rows are radius, columns are mass bin
    stat = table1["statistical_error_km_s"]
    deproj = table1["deprojection_systematic_error_km_s"]
    n_radial = len(radius_kpc)
    n_mass = len(proper_log_masses)
    n_points = n_radial * n_mass

    # Flatten in mass-bin-major then radial order, matching the narrative
    # ordering of the four stacked mass-bin rotation curves.
    obs_flat = []
    diag_flat = []
    point_meta = []
    predictions = {key: [] for key in MODELS}
    mass_vectors = {key: [] for key in MODELS}

    for mass_index, log_mass in enumerate(proper_log_masses):
        v_obs = observed[:, mass_index]
        v_stat = stat[:, mass_index]
        v_sys = deproj[:, mass_index]
        obs_flat.extend(v_obs)
        diag_flat.extend(v_stat ** 2 + v_sys ** 2)
        for radial_index in range(n_radial):
            point_meta.append({
                "mass_bin_index": mass_index + 1,
                "radial_index": radial_index + 1,
                "log10_mb_msun": float(log_mass),
                "log10_radius_kpc": float(table1["log10_radius_kpc"][radial_index]),
                "radius_kpc": float(radius_kpc[radial_index]),
                "v_observed_km_s": float(v_obs[radial_index]),
                "v_statistical_error_km_s": float(v_stat[radial_index]),
                "v_deprojection_systematic_error_km_s": float(v_sys[radial_index]),
            })
        for key, spec in MODELS.items():
            weight = spec["scalar_weight"]
            pred = circular_velocity_km_s(log_mass, radius_m, weight)
            deriv = circular_velocity_derivative_dex(log_mass, radius_m, weight)
            predictions[key].extend(pred)
            mass_vectors[key].extend(MASS_SYSTEMATIC_DEX * deriv)

    obs_flat = np.array(obs_flat, dtype=float)
    diag_flat = np.array(diag_flat, dtype=float)
    diagonal_covariance = np.diag(diag_flat)

    model_results = {}
    for key, spec in MODELS.items():
        pred = np.array(predictions[key], dtype=float)
        mass_vector = np.array(mass_vectors[key], dtype=float)
        covariance = diagonal_covariance + np.outer(mass_vector, mass_vector)
        residual = obs_flat - pred
        chi2 = float(residual @ np.linalg.solve(covariance, residual))
        eigenvalues = np.linalg.eigvalsh(covariance)
        model_results[key] = {
            "label": spec["label"],
            "scalar_weight": spec["scalar_weight"],
            "chi2_total": chi2,
            "chi2_per_point": float(chi2 / n_points),
            "reference_chi2_total": REFERENCE_CHI2[key],
            "reference_abs_error": float(abs(chi2 - REFERENCE_CHI2[key])),
            "reference_match": bool(abs(chi2 - REFERENCE_CHI2[key]) <= REFERENCE_TOLERANCE),
            "covariance_min_eigenvalue_km2_s2": float(np.min(eigenvalues)),
            "covariance_max_eigenvalue_km2_s2": float(np.max(eigenvalues)),
        }
        for point, prediction_value, residual_value, mass_vector_value in zip(
            point_meta, pred, residual, mass_vector
        ):
            point.setdefault("predictions_km_s", {})[key] = float(prediction_value)
            point.setdefault("residuals_observed_minus_model_km_s", {})[key] = float(residual_value)
            point.setdefault("rank_one_mass_covariance_vector_km_s", {})[key] = float(mass_vector_value)

    canonical_chi2 = model_results["tep_sigma1_canonical"]["chi2_total"]
    sigma0_chi2 = model_results["tep_sigma0_lapse_only"]["chi2_total"]
    gr_chi2 = model_results["gr_baryons_only"]["chi2_total"]

    reference_match = all(result["reference_match"] for result in model_results.values())
    if enforce_reference and not reference_match:
        details = {
            key: (result["chi2_total"], result["reference_chi2_total"])
            for key, result in model_results.items()
        }
        raise RuntimeError(f"reference regression mismatch: {details}")

    return {
        "step": f"step_{STEP_NUM}_mistele_covariance_validation",
        "status": "success",
        "supersedes": {
            "legacy_location": "scripts/steps/step_02_bullet_disformal_raytrace.py:mistele_2024_kids1000_weak_lensing_benchmark",
            "legacy_defects": [
                "mass-bin centers or rounded means were used instead of the properly averaged Table 2 masses",
                "the 0.1 dex mass-scale systematic was added as independent diagonal noise rather than a coherent rank-one model covariance",
                "the previous update used the five-row ASCII preview instead of the full machine-readable table",
            ],
        },
        "inputs": {
            "velocity_table": "Mistele et al. (2024) Table 1, full machine-readable apjlad54b0t1_mrt.txt",
            "mass_table": "Mistele et al. (2024) Table 2, archived ASCII portion apjlad54b0t2_ascii.txt",
            "mass_bin_edges_log10_msun": table1["mass_bin_edges"],
            "proper_log10_mb_msun": proper_log_masses.tolist(),
            "n_mass_bins": n_mass,
            "n_radial_bins_per_mass_bin": n_radial,
            "n_points_total": n_points,
            "log10_radius_kpc": table1["log10_radius_kpc"].tolist(),
            "radius_min_kpc": float(np.min(radius_kpc)),
            "radius_max_kpc": float(np.max(radius_kpc)),
            "radial_range_display_kpc": "50-1000",
            "radial_range_note": (
                "50 < R < 1000 kpc follows Mistele et al.'s point-mass and isolation window. "
                "The selected tabulated bin centers run from 62.71 to 993.86 kpc."
            ),
        },
        "radial_sensitivity": {
            "primary_50_to_1000_kpc": summarize_window(full_table, proper_log_masses, primary),
            "all_tabulated_below_1000_kpc": summarize_window(
                full_table, proper_log_masses, np.ones_like(primary)
            ),
            "legacy_ascii_preview": summarize_window(
                preview, proper_log_masses, np.ones_like(preview["radius_kpc"], dtype=bool)
            ),
        },
        "model": {
            "two_branch_c1": float(C1_TWO_BRANCH),
            "G_T_m_s2": float(G_T),
            "a0_benchmark_m_s2": float(A0_MOND),
            "scalar_weight_sigma1": 2.0,
            "scalar_weight_sigma0": 1.0,
            "free_parameters_per_halo": 0,
        },
        "covariance": {
            "diagonal_terms": "published statistical and deprojection-systematic velocity variances",
            "mass_systematic_dex": MASS_SYSTEMATIC_DEX,
            "mass_systematic_treatment": (
                "one common rank-one covariance across all four mass bins and all radial points, "
                "with vector sigma_logM dV_model/dlog10 M_b evaluated by centered finite difference"
            ),
            "derivative_step_dex": DERIVATIVE_STEP_DEX,
            "radial_covariance_note": (
                "No unpublished Mistele radial covariance is fabricated. The archived Brouwer ESD "
                "covariance is provenance-locked but is not a substitute for the circular-velocity covariance."
            ),
        },
        "models": model_results,
        "headline": {
            "n_points_total": n_points,
            "chi2_total_tep_sigma1_canonical": canonical_chi2,
            "chi2_per_point_tep_sigma1_canonical": float(canonical_chi2 / n_points),
            "chi2_total_tep_sigma0_lapse_only": sigma0_chi2,
            "chi2_per_point_tep_sigma0_lapse_only": float(sigma0_chi2 / n_points),
            "chi2_total_gr_baryons_only": gr_chi2,
            "chi2_per_point_gr_baryons_only": float(gr_chi2 / n_points),
            "delta_chi2_sigma1_minus_sigma0": float(canonical_chi2 - sigma0_chi2),
            "delta_chi2_sigma0_minus_sigma1_exclusion": float(sigma0_chi2 - canonical_chi2),
            "delta_chi2_sigma1_minus_gr": float(canonical_chi2 - gr_chi2),
        },
        "regression": {
            "reference_tolerance": REFERENCE_TOLERANCE,
            "all_reference_values_match": bool(reference_match),
        },
        "provenance": provenance,
        "brouwer_archive_crosscheck": brouwer_archive,
        "points": point_meta,
    }


def write_result(result: dict, output_path: Path = OUTPUT_PATH) -> Path:
    output_path.write_text(json.dumps(result, indent=2) + "\n")
    return output_path


def run() -> dict:
    print_status("STEP 02c: Mistele/Brouwer covariance validation", "TITLE")
    result = compute_mistele_covariance_validation()
    out = write_result(result)
    headline = result["headline"]
    print_status(
        "  sigma=1 chi2/N = "
        f"{headline['chi2_total_tep_sigma1_canonical']:.3f}/{headline['n_points_total']} = "
        f"{headline['chi2_per_point_tep_sigma1_canonical']:.3f}",
        "INFO",
    )
    print_status(
        "  sigma=0 chi2/N = "
        f"{headline['chi2_total_tep_sigma0_lapse_only']:.3f}/{headline['n_points_total']} = "
        f"{headline['chi2_per_point_tep_sigma0_lapse_only']:.3f}",
        "INFO",
    )
    print_status(
        "  GR chi2/N = "
        f"{headline['chi2_total_gr_baryons_only']:.3f}/{headline['n_points_total']} = "
        f"{headline['chi2_per_point_gr_baryons_only']:.3f}",
        "INFO",
    )
    print_status(f"  wrote {out}", "INFO")
    return result


if __name__ == "__main__":
    run()
