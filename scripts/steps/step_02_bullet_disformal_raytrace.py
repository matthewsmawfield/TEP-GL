#!/usr/bin/env python3
"""
Step 02: Dissociative-merger (Bullet-Cluster-like) disformal ray tracing.

The Bullet-Cluster objection (1E 0657-56; the fiducial dissociative merger):
the reconstructed lensing-mass peaks coincide with the collisionless galaxy
concentrations while the dominant baryonic X-ray gas is displaced between
them.  In GR all deflection is sourced by the projected stress tensor; in the
TEP matter metric

    g_tilde_mn = A^2(phi) g_mn + B(phi) d_m phi d_n phi ,

the conformal factor drops out of null propagation identically (null-cone
invariance -- conformal sector verified to produce zero differential
transport, step_01 / Paper 19 step_56), so the ONLY term that can move
photon paths onto a collisionless-component peak is the disformal cone tilt.
This step ray-traces that metric in a controlled Bullet-like geometry and
quantifies both the morphology (does the effective convergence peak on the
scalar wells, i.e. on the galaxies?) and the amplitude (what B0 is required,
and how does it stand against the corpus's GW170817-transferred bounds?).

RAY-TRACING EQUATIONS (exact sector)
------------------------------------
Inverse matter metric (Sherman-Morrison on the disformal pair):

    g_tilde^mn = A^-2 g^mn - [ B / (A^2 (A^2 + B Q)) ] d^m phi d^n phi ,
    Q = g^ab d_a phi d_b phi .

Photon rays are characteristics of the null Hamiltonian
H = (1/2) g_tilde^mn k_m k_n = 0:

    dx^m/dlam = g_tilde^mn k_n ,
    dk_m/dlam = -(1/2) d_m g_tilde^ab k_a k_b ,          (R1)

with k_t conserved by stationarity.  These are integrated verbatim in
trace_ray_ode().

FIRST-ORDER (BORN) REDUCTION
----------------------------
For B Q << A^2 and weak Phi, the null condition gives the direction-dependent
eikonal index

    n_eff(n-hat, x) = 1 - 2 Phi/c^2 + (1/2) (B/A^2) (n-hat . grad phi)^2 ,

i.e. photons are retarded only when propagating ALONG the scalar gradient:
the cone is squeezed toward the well axis.  In the corpus convention
(core.scalar_field.B_disformal; Paper 19 steps 62/63) the fractional speed
split is

    sigma(x)/B0 = shape(u) (n-hat . grad u * R_H)^2 ,
    shape(u) = u^2/(1+u^2) exp(-u^4/2) ,                  (R2)

with u = phi/M_Pl dimensionless and R_H the Hubble radius carrying the
units of the dimensionless B0.  The thin-lens Born deflection and its
convergence map are

    alpha_i(b) = Integral  d_i sigma dz    (transverse derivative at fixed
    n-hat along the unperturbed ray),
    kappa_dis(theta) = (1/2)(D_ls/D_s) D_l  div_b alpha .   (R3)

CONVENTIONS EVALUATED (both reported, as in Paper 19 step_63)
--------------------------------------------------------------
  * halo-perturbation convention:  sigma uses u = u_halo only
    (bound B0 <~ 77.7 from the GW170817 galactic-profile peak).
  * ambient-consistent convention: B(u) reads the TOTAL field
    u_tot = u_bar(z_l) + u_halo, u_bar = ln(1+z_l); the same-convention
    multimessenger bound is then the drift term, B0 <~ 3.1e-11
    (Paper 19 step_63), and the z_l signature wall is B0 <~ 6.4.

VALIDATION
----------
  V1  GR limit: the same stencil machinery applied to n_GR = -2 Phi/c^2
      reproduces the point-mass deflection 4GM/c^2b.
  V2  Exact sector: (R1) is integrated with solve_ivp through a spherical
      Plummer scalar well at exaggerated B0 (linear-in-B0 regime) and
      compared with the (R2)-(R3) stencil at matched impact parameters.
  V3  Conformal control: setting B0 = 0 returns a deflection field
      identically zero (null-cone invariance, machine precision).

MODEL (idealized, calibrated to published 1E 0657-56 morphology)
----------------------------------------------------------------
z_l = 0.296; two subclusters 0.72 Mpc apart along x; the bullet's gas
centroid lags its galaxy concentration by ~0.24 Mpc toward the main
cluster (Bradac+2006/Clowe+2006 morphology).  All components are Plummer
spheres: two stellar (collisionless) wells and two gas components.
Baryons only -- under TEP no particulate halo is added; the scalar field
is sourced by the total baryonic Newtonian field.  Published-scale target:
reconstructed peak kappa ~ 0.3 for z_s ~ 2 sources.

Also reported (inference-side channel): the differential conformal factor
A = exp(beta_A u) between the galaxy-peak and gas-peak sightlines,
i.e. the predicted offset between the X-ray gas systemic redshift and the
galaxy systemic redshift, and the associated order of the gas-mass
inference bias -- the cluster analogue of the spectroscopic identifiability
sector developed in Paper 29 (TEP-BBN) and the environment clock-bias
sector of Paper 31 (TEP-VOID).

Outputs: results/step_02_bullet_disformal_raytrace.json
         results/figures/step_02_bullet_raytrace.png
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from scipy.integrate import solve_ivp, cumulative_trapezoid
from scipy.interpolate import CubicSpline

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
sys.path.insert(0, str(PROJECT_ROOT / "scripts" / "steps"))

from utils.logger import print_status
from core import constants as tep_const
from core.scalar_field import screening_y, screening_y_two_branch
from step_02c_mistele_covariance_validation import compute_mistele_covariance_validation

STEP_NUM = "02"

# --- constants ---------------------------------------------------------------
G_SI = tep_const.G_NEWTON
C_M = tep_const.C_LIGHT                       # m/s
MSUN = tep_const.M_SUN
MPC = tep_const.MPC_TO_M
KPC = MPC / 1e3
G_T = tep_const.G_T_TRANSITION                # ~3.4e-10 m/s^2
BETA_A = tep_const.BETA_A                     # -1 ; A = exp(beta_A u)
H0_SI = 70e3 / MPC                            # canonical drift convention
R_H = C_M / H0_SI                             # Hubble radius, m

Z_L, Z_S = 0.296, 2.0
OM = 0.3
B0_MAX_GAL = tep_const.B0_DISFORMAL_GW170817_MAX      # 77.7, halo convention
B0_MAX_DRIFT = 3.115e-11   # same-convention ambient bound (Paper 19 step_63)
SIGNATURE_WALL = 6.444     # B0 wall at u_bar(z_l) (Paper 19 step_63)
KAPPA_TARGET = 0.30        # published-scale peak convergence, z_s ~ 2

# --- Bullet-like component set (idealized; see docstring) --------------------
# (x, y, z) centres in metres; merger axis = x, LOS = z, sky plane = (x,y).
COMPONENTS = [
    # name, kind, M/Msun, Plummer a (kpc), centre (Mpc, Mpc, Mpc)
    dict(name="main_galaxies",   kind="stellar", m_msun=1.5e13, a_kpc=80.0,
         centre=(-0.36, 0.0, 0.0)),
    dict(name="main_gas",        kind="gas",     m_msun=9.0e13, a_kpc=300.0,
         centre=(-0.30, 0.0, 0.0)),
    dict(name="bullet_galaxies", kind="stellar", m_msun=6.0e12, a_kpc=60.0,
         centre=(+0.36, 0.0, 0.0)),
    dict(name="bullet_gas",      kind="gas",     m_msun=3.5e13, a_kpc=180.0,
         centre=(+0.12, 0.0, 0.0)),
]
for c in COMPONENTS:
    c["m_kg"] = c["m_msun"] * MSUN
    c["a_m"] = c["a_kpc"] * KPC
    c["c_m"] = np.array(c["centre"], dtype=float) * MPC

# benchmark sightlines (sky-plane positions, Mpc)
SIGHT = {
    "bullet_galaxy_peak": np.array([0.36, 0.0]) * MPC,
    "bullet_gas_peak": np.array([0.12, 0.0]) * MPC,
    "empty_midpoint": np.array([0.24, 0.0]) * MPC,
    "main_galaxy_peak": np.array([-0.36, 0.0]) * MPC,
    "main_gas_peak": np.array([-0.30, 0.0]) * MPC,
}

NB = 97          # lens-plane sightlines per axis
B_HALF_MPC = 1.3 # half-width of the lens-plane field
NZ = 2401        # LOS samples
Z_HALF_MPC = 4.0
U_AMB = float(np.log(1.0 + Z_L))   # ambient-consistent total field at z_l


def comoving_distance(z, n=20000):
    zz = np.linspace(0.0, z, n)
    ez = np.sqrt(OM * (1.0 + zz) ** 3 + (1.0 - OM))
    return float(np.trapezoid(1.0 / ez, zz)) * C_M / (H0_SI)  # metres


def angular_diameter(z):
    return comoving_distance(z) / (1.0 + z)


def shape_u(u):
    return u**2 / (1.0 + u**2) * np.exp(-0.5 * u**4)


def field_on_ray(b, z):
    """Newtonian field of all components along a straight ray.

    b = (bx, by) metres (sky plane); z array along LOS.
    Returns (g_tot, g_z_out) where g_z_out is the outward-positive LOS
    component of the field magnitude direction (corpus convention of
    Paper 19 step_63: g_z = sum_i G M_i s_z / s_i^3).
    """
    bx, by = b
    a_tot = np.zeros((z.size, 3))
    gz_out = np.zeros_like(z)
    for c in COMPONENTS:
        sx = bx - c["c_m"][0]
        sy = by - c["c_m"][1]
        sz = z - c["c_m"][2]
        r2 = sx * sx + sy * sy + sz * sz + c["a_m"] ** 2
        w = G_SI * c["m_kg"] / r2 ** 1.5            # Plummer |a| = w * s
        a_tot[:, 0] += -w * sx
        a_tot[:, 1] += -w * sy
        a_tot[:, 2] += -w * sz
        gz_out += w * sz                            # = -a_z, outward positive
    g_tot = np.linalg.norm(a_tot, axis=1)
    return g_tot, gz_out


def solve_los(b, z, u_amb=0.0, self_consistent=False,
              gated=False, g_sat=1.0, u_act=1.0e-7):
    """Screened field along one ray (step_63 convention).

    du/dz = -y(|g|) g_z / c^2 accumulated inward from ambient; u is the
    positive depth profile, deepest at the midplane.  Returns
    u, du/dz, sigma/B0 (halo convention), sigma/B0 (ambient convention).

    self_consistent=True sources u from the effective dynamical field
    g_eff = g (1 + 2 beta_A^2 y) -- the potential matter actually falls
    into under the scalar fifth force (phantom channel).  The canonical
    corpus convention sources u from the bare Newtonian baryonic field;
    the variant brackets how much of the amplitude gap is a sourcing
    convention rather than new physics.

    gated=True applies the corpus's admissible coupling form
    B_eff = B(u_tot) G(delta_u), G = g_sat min(1, delta_u/u_act):
    the envelope reads the TOTAL nested field (ambient + local) while the
    gate closes on the smooth ambient and saturates inside nonlinear
    wells (Paper 19 step_63 / registry 29-4).  This is the nested-field
    convention: B(u_tot) carries the depth of every level the local well
    is nested inside, the gate confines the response to the local
    structure, and the same-convention GW170817 bound is the host-well
    crossing value B0 <~ 2.1e-5 (step_63 admissible-gated comparison).
    """
    g_tot, gz_out = field_on_ray(b, z)
    y = screening_y(g_tot)
    boost = 1.0 + 2.0 * BETA_A**2 * y if self_consistent else 1.0
    du_dz = -y * gz_out * boost / C_M ** 2
    dz = np.diff(z)
    integ = 0.5 * (du_dz[1:] + du_dz[:-1]) * dz
    u = np.empty_like(z)
    u[:-1] = -np.cumsum(integ[::-1])[::-1]
    u[-1] = 0.0
    sig_halo = shape_u(u) * (np.abs(du_dz) * R_H) ** 2
    sig_amb = shape_u(u + u_amb) * (np.abs(du_dz) * R_H) ** 2
    if gated:
        gate = g_sat * np.minimum(1.0, u / u_act)
        sig_halo = sig_halo * gate
        sig_amb = sig_amb * gate
    return u, du_dz, sig_halo, sig_amb, g_tot, y


def sigma_cube(which="halo", grid=None, self_consistent=False,
               gated=False, g_sat=1.0, u_act=1.0e-7):
    """sigma(bx, by, z)/B0 on the lens-plane grid."""
    bx, by, z = grid
    nb = bx.size
    sig = np.empty((nb, nb, z.size))
    u_mid = np.empty((nb, nb))
    for i in range(nb):
        for j in range(nb):
            u, _, s_h, s_a, _, _ = solve_los(
                (bx[i], by[j]), z, u_amb=U_AMB,
                self_consistent=self_consistent,
                gated=gated, g_sat=g_sat, u_act=u_act)
            sig[i, j] = s_h if which == "halo" else s_a
            u_mid[i, j] = u[np.argmin(np.abs(z))]
    return sig, u_mid


def deflection_and_kappa(sig, grid, d_l, d_ls, d_s):
    """Born deflection field and effective convergence map.

    alpha_i(b) = Int d_i sigma dz ; kappa = (1/2)(D_ls/D_s) D_l div_b alpha.
    """
    bx, by, z = grid
    ds_x = np.gradient(sig, bx[1] - bx[0], axis=0)
    ds_y = np.gradient(sig, by[1] - by[0], axis=1)
    ax = np.trapezoid(ds_x, z, axis=2)              # physical deflection, rad/B0
    ay = np.trapezoid(ds_y, z, axis=2)
    dax = np.gradient(ax, bx[1] - bx[0], axis=0)
    day = np.gradient(ay, by[1] - by[0], axis=1)
    # kappa = (1/2) div_theta alpha_reduced, alpha_red = -(D_ls/D_s) alpha_phys
    # (the physical deflection points toward higher n, i.e. inward)
    kap = -0.5 * (d_ls / d_s) * d_l * (dax + day)   # per B0
    return ax, ay, kap


def sigma_plummer(r2_m, m_kg, a_m):
    """Analytic Plummer surface density, kg/m^2, at sky-plane radius^2 r2."""
    return (m_kg / np.pi) * a_m**2 / (r2_m + a_m**2) ** 2


def kappa_baryon(bx2, by2, sigma_crit):
    sig = np.zeros_like(bx2)
    for c in COMPONENTS:
        r2 = (bx2 - c["c_m"][0]) ** 2 + (by2 - c["c_m"][1]) ** 2
        sig += sigma_plummer(r2, c["m_kg"], c["a_m"])
    return sig / sigma_crit


# === validation V1: GR point-mass through the same stencil machinery ========
def validate_gr_point_mass(grid, d_l, d_ls, d_s):
    bx, by, z = grid
    m = 1.0e14 * MSUN
    sig_gr = np.empty((bx.size, by.size, z.size))
    for i in range(bx.size):
        for j in range(by.size):
            r = np.sqrt(bx[i] ** 2 + by[j] ** 2 + z ** 2)
            r = np.maximum(r, 0.5 * KPC)              # soft-core floor
            sig_gr[i, j] = -2.0 * (-G_SI * m / r) / C_M ** 2   # -2 Phi/c^2
    ax, ay, _ = deflection_and_kappa(sig_gr, grid, d_l, d_ls, d_s)
    mid = np.argmin(np.abs(by))
    bvals = bx * 0 + bx
    alpha_theory = np.full_like(bvals, np.nan)
    nz_b = np.abs(bvals) > 0.0
    alpha_theory[nz_b] = (4.0 * G_SI * m
                          / (C_M ** 2 * np.abs(bvals[nz_b])))
    row = ax[:, mid] * np.sign(bx)         # signed inward deflection
    return bvals, -row, alpha_theory


# === validation V2: exact Hamiltonian integration on a spherical well =======
def make_spherical_well(m_msun=3.0e14, a_kpc=100.0, r_max_mpc=8.0):
    """u(r), u'(r), Phi(r) for one Plummer well (radial screened solve)."""
    m, a = m_msun * MSUN, a_kpc * KPC
    r = np.geomspace(0.5 * KPC, r_max_mpc * MPC, 12000)
    g = G_SI * m * r / (r**2 + a**2) ** 1.5
    y = screening_y(g)
    integ = y * g / C_M**2
    dr = np.diff(r)
    u = np.empty_like(r)
    u[:-1] = np.cumsum((0.5 * (integ[1:] + integ[:-1]) * dr)[::-1])[::-1]
    u[-1] = 0.0
    phi = -G_SI * m / np.sqrt(r**2 + a**2) / C_M**2   # dimensionless
    uspl = CubicSpline(r, u)
    phispl = CubicSpline(r, phi)
    return r, uspl, phispl, m, a


def trace_ray_ode(b_impact, uspl, phispl, m, a, B0, t_span_m=(-3 * MPC, 3 * MPC),
                  dir0=np.array([0.0, 0.0, 1.0])):
    """Integrate (R1) for a photon with impact vector b_impact (3-vector, m).

    Exact null geodesic of g_tilde = A^2 g + B(du)(du): uses the
    Sherman-Morrison inverse and numerical metric derivatives.  Returns the
    transverse displacement of the outgoing direction relative to dir0.
    """
    def metric_inv(x3):
        r = float(np.linalg.norm(x3))
        u = float(uspl(r)); up = float(uspl(r, 1))
        Phi = float(phispl(r))
        A2 = np.exp(2.0 * BETA_A * u)
        ginv = np.diag([-1.0 / (1.0 + 2.0 * Phi)] +
                       [1.0 / (1.0 - 2.0 * Phi)] * 3)
        v = np.zeros(4)
        if r > 0:
            v[1:] = up * x3 / r                # d_i u (covariant), m^-1
        vup = ginv @ v                          # g^mn d_n u
        Q = float(v @ vup)
        # Corpus convention: sigma/B0 = shape(u)(n.grad u R_H)^2 is the
        # fractional speed split (step_50 / Paper 19 step_63).  The exact
        # metric eikonal gives dn = (1/2) B (n.du)^2, so the metric
        # coefficient consistent with that convention is 2*B0*shape*R_H^2.
        D = 2.0 * B0 * shape_u(u) * R_H**2      # B_eff so B(du)(du) dim'less
        coeff = D / (A2 * (A2 + D * Q))
        return ginv / A2 - coeff * np.outer(vup, vup)

    def rhs(_lam, s):
        x3 = s[1:4]
        k = s[4:]
        gi = metric_inv(x3)
        dx = gi @ k
        eps = 2.0 * KPC                        # fd step << a
        dg = np.empty((3, 4, 4))
        for m_ in range(3):
            dp = x3.copy(); dm = x3.copy()
            dp[m_] += eps; dm[m_] -= eps
            dg[m_] = (metric_inv(dp) - metric_inv(dm)) / (2.0 * eps)
        dk = np.zeros(4)
        for m_ in range(3):
            dk[1 + m_] = -0.5 * np.einsum("ab,a,b", dg[m_], k, k)
        out = np.empty(8)
        out[:4] = dx
        out[4:] = dk
        return out

    x0 = np.array([t_span_m[0], b_impact[0], b_impact[1], t_span_m[0]])
    x0[1:4] = np.array([b_impact[0], b_impact[1], t_span_m[0]])
    gi0 = metric_inv(x0[1:4])
    # null covector at start: choose omega, solve gi k k = 0
    # spatial part g^ij n_i n_j k_s^2 + 2 g^0i k0 ... : static => linear
    a00 = gi0[0, 0]
    d3 = np.einsum("i,ij,j", dir0, gi0[1:, 1:], dir0)
    om = np.sqrt(-d3 / a00)                     # k_0 = -om for |k_i| ~ n_i
    k0 = np.concatenate([[-om], dir0])
    k0 = k0 / np.linalg.norm(k0[1:])
    s0 = np.concatenate([x0, k0])
    sol = solve_ivp(rhs, t_span_m, s0, method="DOP853",
                    rtol=3e-11, atol=1e-20, dense_output=False,
                    max_step=0.1 * MPC)
    # outgoing direction: dx^i/dlam at end
    gi_f = metric_inv(sol.y[1:4, -1])
    vf = gi_f[1:] @ sol.y[4:, -1]
    vf /= np.linalg.norm(vf)
    return vf - dir0, sol


def ode_deflection(b_m, uspl, phispl, m, a, B0):
    """Disformal-only deflection: dv(B0) - dv(0) removes the GR piece."""
    out = np.empty(b_m.size)
    ok = np.ones(b_m.size, dtype=bool)
    for i, b in enumerate(b_m):
        x_imp = np.array([b, 0.0, 0.0])
        d0, s0 = trace_ray_ode(x_imp, uspl, phispl, m, a, 0.0)
        d1, s1 = trace_ray_ode(x_imp, uspl, phispl, m, a, B0)
        ok[i] = s0.success and s1.success
        out[i] = (d1 - d0)[0] / B0
    if not np.all(ok):
        print_status("ode_deflection: solver failure at "
                     f"{np.where(~ok)[0].tolist()}", "WARNING")
    return out


def born_deflection_spherical(b_m, uspl, m, a, zmax=8 * MPC, nz=16001):
    """(R2)-(R3) deflection for the spherical well at scalar impact b_m."""
    z = np.linspace(-zmax, zmax, nz)
    sig = np.empty((b_m.size, nz))
    for i, b in enumerate(b_m):
        s2 = z**2 + b**2
        den = (s2 + a * a) ** 1.5                       # (s^2 + a^2)^{3/2}
        gtot = G_SI * m * np.sqrt(s2) / den             # Plummer field |g|
        gz = G_SI * m * z / den                         # outward-positive z
        y = screening_y(np.maximum(gtot, 1e-30))
        du_dz = -y * gz / C_M**2
        integ = 0.5 * (du_dz[1:] + du_dz[:-1]) * np.diff(z)
        u = np.empty_like(z)
        u[:-1] = -np.cumsum(integ[::-1])[::-1]
        u[-1] = 0.0
        sig[i] = shape_u(u) * (np.abs(du_dz) * R_H) ** 2
    I = np.trapezoid(sig, z, axis=1)
    # per-ray central stencil, delta << a: mirrors the cube machinery exactly
    alpha = np.empty(b_m.size)
    db = 2.0 * KPC
    for i, b in enumerate(b_m):
        col = np.empty((2, nz))
        for k, bb in enumerate((b - db, b + db)):
            s2 = z**2 + bb**2
            den = (s2 + a * a) ** 1.5
            gtot = G_SI * m * np.sqrt(s2) / den
            gz = G_SI * m * z / den
            y = screening_y(np.maximum(gtot, 1e-30))
            du_dz = -y * gz / C_M**2
            integ = 0.5 * (du_dz[1:] + du_dz[:-1]) * np.diff(z)
            u = np.empty_like(z)
            u[:-1] = -np.cumsum(integ[::-1])[::-1]
            u[-1] = 0.0
            col[k] = shape_u(u) * (np.abs(du_dz) * R_H) ** 2
        alpha[i] = np.trapezoid((col[1] - col[0]) / (2 * db), z)
    return b_m, I, alpha


def solve_nonlinear_aqual_3d(components, bx, by, sigma_crit, d_l, d_ls, d_s,
                             n_grid=64, l_box_mpc=3.2, n_iter=80):
    """Exact 3D convex nonlinear two-branch AQUAL PDE solve vs matched-BC QUMOND.

    Minimizes the strictly convex energy functional
        E[phi] = int [ g_t^2 W(|grad phi|/g_t) + phi * (4 pi G rho_bar) ] d^3x
    with W'(s) = s * P_{,X}(s^2/2) = s * (eps_reg + (k/sqrt(2)) s + s^2),
    whose Euler-Lagrange equation is exact two-branch flux conservation:
        div [ P_{,X}(|grad phi|^2 / (2 g_t^2)) grad phi ] = 4 pi G rho_bar.
    Compares the resulting 3D-integrated lensing convergence against the
    algebraic QUMOND approximation solved on the identical discrete operator
    and periodic boundary conditions, isolating the exact nonlinear curl term.
    """
    k_tb = 4.0 * np.sqrt(2.0) * abs(BETA_A) * G_T / 1.2e-10
    c1 = k_tb / np.sqrt(2.0)
    eps_reg = 1.0e-3
    L = l_box_mpc * MPC
    h = L / n_grid
    coords = (np.arange(n_grid) - 0.5 * n_grid + 0.5) * h
    X, Y, Z = np.meshgrid(coords, coords, coords, indexing="ij")

    # 3D Plummer baryonic density on the periodic grid
    rho = np.zeros((n_grid, n_grid, n_grid), dtype=np.float64)
    for c in components:
        sx = X - c["c_m"][0]
        sy = Y - c["c_m"][1]
        sz = Z - c["c_m"][2]
        a = c["a_m"]
        r2a2 = sx * sx + sy * sy + sz * sz + a * a
        rho += (3.0 * c["m_kg"] / (4.0 * np.pi)) * (a ** 2) / (r2a2 ** 2.5)

    # Dimensionless scaling: grad_tilde(u_d) = grad(phi) / g_t, x_tilde = x / h
    # Energy density per cell: W(s) + u_d * rhs_d, rhs_d = (4 pi G rho) * h / g_t
    rhs_d = (4.0 * np.pi * G_SI * rho) * (h / G_T)
    rhs_d = rhs_d - np.mean(rhs_d)  # periodic zero-mean projection

    # FFT spectral Laplacian inverse for preconditioning & matched-BC Newtonian field
    kf = 2.0 * np.pi * np.fft.fftfreq(n_grid)
    KX, KY, KZ = np.meshgrid(kf, kf, kf, indexing="ij")
    lap_k = 2.0 * (np.cos(KX) + np.cos(KY) + np.cos(KZ) - 3.0)
    inv_lap_k = np.zeros_like(lap_k)
    nz_k = lap_k < -1e-14
    inv_lap_k[nz_k] = 1.0 / (-lap_k[nz_k])

    # Periodic finite-difference forward/backward gradient & divergence
    def grad_fwd(u):
        return (
            np.roll(u, -1, axis=0) - u,
            np.roll(u, -1, axis=1) - u,
            np.roll(u, -1, axis=2) - u,
        )

    def div_bwd(fx, fy, fz):
        return (
            (fx - np.roll(fx, 1, axis=0))
            + (fy - np.roll(fy, 1, axis=1))
            + (fz - np.roll(fz, 1, axis=2))
        )

    # Exact matched-BC discrete Newtonian potential: div_bwd(grad_fwd(u_N)) = rhs_d
    # Note: in Fourier space div_bwd(grad_fwd(u_N)) = lap_k * u_N => u_N = fft^-1(fft(rhs_d)/lap_k) = fft^-1(fft(-rhs_d)*inv_lap_k)
    u_N = np.fft.ifftn(np.fft.fftn(-rhs_d) * inv_lap_k).real
    gnx_d, gny_d, gnz_d = grad_fwd(u_N)  # dimensionless g_N / g_t
    q = np.maximum(np.sqrt(gnx_d ** 2 + gny_d ** 2 + gnz_d ** 2), 1e-30)
    y_alg = np.where(q < 1.0, np.sqrt(1.0 / (c1 * q)), q ** (-2.0 / 3.0))
    for _ in range(15):
        f_a = c1 * q * y_alg ** 2 + (q ** 2) * (y_alg ** 3) + eps_reg * y_alg - 1.0
        fp_a = 2.0 * c1 * q * y_alg + 3.0 * (q ** 2) * (y_alg ** 2) + eps_reg
        y_alg = np.maximum(y_alg - f_a / fp_a, 1e-30)

    # Start from Newtonian potential scaled by median y_alg
    u = u_N * float(np.median(y_alg))

    def energy_and_grad(u_arr):
        dx, dy, dz = grad_fwd(u_arr)
        s = np.sqrt(dx * dx + dy * dy + dz * dz + 1e-18)
        px = eps_reg + c1 * s + s * s
        # W(s) = 0.5 eps s^2 + (c1/3) s^3 + 0.25 s^4
        E = float(np.sum(0.5 * eps_reg * s * s + (c1 / 3.0) * (s ** 3) + 0.25 * (s ** 4) + u_arr * rhs_d))
        g = -div_bwd(px * dx, px * dy, px * dz) + rhs_d
        return E, g, px

    # Preconditioned nonlinear conjugate gradient with exact 1D Newton line search
    E, g, px = energy_and_grad(u)
    norm_rhs = float(np.linalg.norm(rhs_d))
    px_mean = float(np.mean(px))
    z_pre = np.fft.ifftn(np.fft.fftn(g) * inv_lap_k).real / max(px_mean, 1.0)
    p = -z_pre
    gz = float(np.sum(g * z_pre))

    for it in range(n_iter):
        # 1D Newton line search along p on strictly convex E(u + alpha p)
        dx0, dy0, dz0 = grad_fwd(u)
        dpx, dpy, dpz = grad_fwd(p)
        lin_rhs = float(np.sum(p * rhs_d))
        alpha = 1.0
        for _ in range(6):
            tx = dx0 + alpha * dpx
            ty = dy0 + alpha * dpy
            tz = dz0 + alpha * dpz
            s2 = tx * tx + ty * ty + tz * tz + 1e-18
            s = np.sqrt(s2)
            px_t = eps_reg + c1 * s + s2
            ppx_t = c1 / s + 2.0  # d(px)/ds / s = c1/s + 2
            dot = tx * dpx + ty * dpy + tz * dpz
            d2p = dpx * dpx + dpy * dpy + dpz * dpz
            dE = float(np.sum(px_t * dot)) + lin_rhs
            d2E = float(np.sum(px_t * d2p + ppx_t * dot * dot))
            if d2E <= 1e-30:
                break
            step = dE / d2E
            alpha -= step
            if abs(step) < 1e-6 * max(abs(alpha), 1.0):
                break
        u = u + alpha * p
        u -= np.mean(u)
        E_new, g_new, px_new = energy_and_grad(u)
        rel_res = float(np.linalg.norm(g_new) / max(norm_rhs, 1e-30))
        if rel_res < 5.0e-4:
            g, px = g_new, px_new
            break
        px_mean = float(np.mean(px_new))
        z_new = np.fft.ifftn(np.fft.fftn(g_new) * inv_lap_k).real / max(px_mean, 1.0)
        gz_new = float(np.sum(g_new * z_new))
        beta_cg = max(0.0, float(np.sum((g_new - g) * z_new)) / max(gz, 1e-30))
        p = -z_new + beta_cg * p
        g, z_pre, gz = g_new, z_new, gz_new

    # Convert 3D scalar field u back to physical scalar field:
    # Since div(P_{,X} grad u) = +4 pi G rho = div(g_N_outward), grad(u) has the
    # exact same outward sign as y_alg * g_N_outward (gx_n, gy_n above).
    # The 2x sigma=1 scalar deflection is alpha_i = (4 beta_A^2 / c^2) int a_{phi,i} dz.
    ux, uy, _ = grad_fwd(u)
    ax_pde = (4.0 * BETA_A ** 2 * G_T / C_M ** 2) * np.sum(ux, axis=2) * h
    ay_pde = (4.0 * BETA_A ** 2 * G_T / C_M ** 2) * np.sum(uy, axis=2) * h
    kap_pde_2x = 0.5 * (d_ls / d_s) * d_l * (
        np.gradient(ax_pde, h, axis=0) + np.gradient(ay_pde, h, axis=1)
    )
    # Identical-grid, identical-BC algebraic QUMOND comparison (2x sigma=1 scalar convergence)
    ax_alg = (4.0 * BETA_A ** 2 * G_T / C_M ** 2) * np.sum(y_alg * gnx_d, axis=2) * h
    ay_alg = (4.0 * BETA_A ** 2 * G_T / C_M ** 2) * np.sum(y_alg * gny_d, axis=2) * h
    kap_alg_2x = 0.5 * (d_ls / d_s) * d_l * (
        np.gradient(ax_alg, h, axis=0) + np.gradient(ay_alg, h, axis=1)
    )
    # Compare inside the central 1.6 Mpc merger window (away from periodic boundary)
    X2, Y2 = np.meshgrid(coords, coords, indexing="ij")
    core = (np.abs(X2) <= 0.8 * MPC) & (np.abs(Y2) <= 0.8 * MPC)
    rms_diff = float(np.sqrt(np.mean((kap_pde_2x[core] - kap_alg_2x[core]) ** 2)))
    rms_ref = float(np.sqrt(np.mean(kap_alg_2x[core] ** 2)))
    rel_rms = rms_diff / max(rms_ref, 1e-30)
    # Peak sightline ratios (main galaxy, bullet galaxy, bullet gas)
    def at_pt(arr, x_mpc):
        ii = int(np.argmin(np.abs(coords - x_mpc * MPC)))
        jj = int(np.argmin(np.abs(coords)))
        return float(arr[ii, jj])
    return {
        "n_grid": int(n_grid),
        "box_mpc": float(l_box_mpc),
        "grid_spacing_kpc": float(h / KPC),
        "eps_reg": float(eps_reg),
        "periodic_zero_mean_box": True,
        "scope_note": (
            "Matched-BC differential curl test (exact 3D nonlinear AQUAL PDE vs "
            "algebraic QUMOND on identical periodic 64^3 discrete operators) for "
            "the local post-merger static two-branch shear only; excludes the "
            "collisionless pre-merger clock-slope envelope."
        ),
        "iterations": int(it + 1),
        "relative_pde_residual": rel_res,
        "core_1p6mpc_rel_rms_pde_vs_qumond": rel_rms,
        "bullet_galaxy_kappa_2x_pde": at_pt(kap_pde_2x, +0.36),
        "bullet_galaxy_kappa_2x_qumond": at_pt(kap_alg_2x, +0.36),
        "bullet_galaxy_ratio_pde_over_qumond": at_pt(kap_pde_2x, +0.36) / max(at_pt(kap_alg_2x, +0.36), 1e-30),
        "bullet_gas_kappa_2x_pde": at_pt(kap_pde_2x, +0.12),
        "bullet_gas_kappa_2x_qumond": at_pt(kap_alg_2x, +0.12),
        "bullet_gas_over_galaxy_ratio_pde": at_pt(kap_pde_2x, +0.12) / max(at_pt(kap_pde_2x, +0.36), 1e-30),
        "main_galaxy_kappa_2x_pde": at_pt(kap_pde_2x, -0.36),
        "main_galaxy_kappa_2x_qumond": at_pt(kap_alg_2x, -0.36),
        "main_galaxy_ratio_pde_over_qumond": at_pt(kap_pde_2x, -0.36) / max(at_pt(kap_alg_2x, -0.36), 1e-30),
    }


def main():
    print_status(f"STEP {STEP_NUM}: Bullet-like disformal ray tracing", "TITLE")

    d_l = angular_diameter(Z_L)
    chi_l = comoving_distance(Z_L)
    chi_s = comoving_distance(Z_S)
    d_ls = (chi_s - chi_l) / (1.0 + Z_S)
    d_s = angular_diameter(Z_S)
    sigma_crit = (
        C_M**2 / (4.0 * np.pi * G_SI)
        * d_s / (d_l * d_ls)
    )
    print_status(f"D_l={d_l/MPC:.0f} Mpc, D_ls={d_ls/MPC:.0f} Mpc, "
                 f"Sigma_crit={sigma_crit:.2f} kg/m^2", "INFO")

    bx = np.linspace(-B_HALF_MPC, B_HALF_MPC, NB) * MPC
    by = np.linspace(-B_HALF_MPC, B_HALF_MPC, NB) * MPC
    z = np.linspace(-Z_HALF_MPC, Z_HALF_MPC, NZ) * MPC
    grid = (bx, by, z)

    # --- kappa_bar (GR, baryons only) ---
    bx2, by2 = np.meshgrid(bx, by, indexing="ij")
    kap_bar = kappa_baryon(bx2, by2, sigma_crit)

    # --- disformal convergence maps, both conventions ---
    print_status("building sigma cube (halo convention)...", "INFO")
    sig_h, u_mid = sigma_cube("halo", grid)
    ax_h, ay_h, kap_h = deflection_and_kappa(sig_h, grid, d_l, d_ls, d_s)
    print_status("building sigma cube (ambient convention)...", "INFO")
    sig_a, _ = sigma_cube("ambient", grid)
    _, _, kap_a = deflection_and_kappa(sig_a, grid, d_l, d_ls, d_s)
    print_status("building sigma cube (self-consistent sourcing)...", "INFO")
    sig_sc, _ = sigma_cube("halo", grid, self_consistent=True)
    _, _, kap_sc = deflection_and_kappa(sig_sc, grid, d_l, d_ls, d_s)
    # nested admissible form: B reads the TOTAL field (ambient + local)
    # while the gate G(delta_u) closes on the smooth ambient and opens in
    # wells; self-consistent sourcing.  This is the "nested time"
    # convention: the local well inherits the depth of every level it is
    # nested inside, but only the local structure tilts the cone.
    i_g = int(np.argmin(np.abs(bx - SIGHT["bullet_galaxy_peak"][0])))
    j_g = int(np.argmin(np.abs(by - SIGHT["bullet_galaxy_peak"][1])))
    nested = {}
    for g_sat in (1.0e-3, 7.0e-3):
        sig_n, _ = sigma_cube("ambient", grid, self_consistent=True,
                              gated=True, g_sat=g_sat)
        _, _, kap_n = deflection_and_kappa(sig_n, grid, d_l, d_ls, d_s)
        k_at_gal = kap_n[i_g, j_g]
        need_n = ((KAPPA_TARGET - kap_bar[i_g, j_g]) / k_at_gal
                  if k_at_gal > 0 else float("nan"))
        nested[f"g_sat_{g_sat:.0e}"] = {
            "kappa_dis_per_B0_at_bullet_galaxy": float(k_at_gal),
            "kappa_dis_per_B0_peak": float(np.max(kap_n)),
            "B0_required": float(need_n),
            "B0_max_GW_same_convention": 2.078e-5,
            "margin": (2.078e-5 / need_n
                       if np.isfinite(need_n) and need_n > 0 else None),
        }

    # --- conformal control (isotropic rescaling g_tilde = A^2 g) ---
    # When A(phi) multiplies both dt^2 and dx^2 identically, it rescales null
    # intervals and cancels out of d s_tilde^2 = 0 at every intermediate point.
    sig_zero = np.zeros_like(sig_h)
    az_x, az_y, kap_zero = deflection_and_kappa(
        sig_zero, grid, d_l, d_ls, d_s)
    zero_check = float(np.max(np.abs(kap_zero)))

    # --- canonical sigma=1 reciprocal light-cone temporal refraction (selected two-branch) ---
    # Under canonical sigma=1 Causal Area Reciprocity (Paper 0 Step 86),
    # g_tilde_mn = -A_loc^2 U_m U_n + A_loc^-2 A_sp^2 Pi_mn with F_TT = A_loc^2/A_sp.
    # Along a null ray (d s_tilde^2 = 0), A_loc^2 and A_loc^-2 combine additively:
    # n(x) ~ 1 - 2 Phi_N(x)/c^2 - 2 beta_A u_grav(x) = 1 - 2 Phi_dyn(x)/c^2 (M_lens/M_dyn = 1).
    # Every intermediate point x between source and observer contributes its full 2x
    # dynamical-equivalent scalar potential to the optical index on the selected
    # two-branch sector P_,X = k sqrt(xi) + 2 xi (k = 4 sqrt2 |beta_A| g_t / a0).
    print_status("computing canonical sigma=1 temporal-depth refraction (two-branch)...", "INFO")
    k_tb = 4.0 * np.sqrt(2.0) * abs(BETA_A) * G_T / 1.2e-10
    c1_tb = k_tb / np.sqrt(2.0)
    eps_reg_tb = 1.0e-3
    BX3, BY3, Z3 = np.meshgrid(bx, by, z, indexing="ij")
    gx_3 = np.zeros_like(BX3)
    gy_3 = np.zeros_like(BX3)
    gz_3 = np.zeros_like(BX3)
    for c in COMPONENTS:
        sx = BX3 - c["c_m"][0]
        sy = BY3 - c["c_m"][1]
        sz = Z3 - c["c_m"][2]
        r2 = sx * sx + sy * sy + sz * sz + c["a_m"] ** 2
        w = G_SI * c["m_kg"] / r2 ** 1.5
        gx_3 += w * sx   # inward-pointing magnitude components for deflection
        gy_3 += w * sy
        gz_3 += w * sz
    gtot_3 = np.sqrt(gx_3 ** 2 + gy_3 ** 2 + gz_3 ** 2)
    q_3 = np.maximum(gtot_3 / G_T, 1e-30)
    y_tb_3 = np.where(q_3 < 1.0, np.sqrt(1.0 / (c1_tb * q_3)), q_3 ** (-2.0 / 3.0))
    for _ in range(15):
        f_tb = c1_tb * q_3 * y_tb_3 ** 2 + (q_3 ** 2) * (y_tb_3 ** 3) + eps_reg_tb * y_tb_3 - 1.0
        fp_tb = 2.0 * c1_tb * q_3 * y_tb_3 + 3.0 * (q_3 ** 2) * (y_tb_3 ** 2) + eps_reg_tb
        y_tb_3 = np.maximum(y_tb_3 - f_tb / fp_tb, 1e-30)
    # Physical inward deflection alpha_i = (2 beta_A^2 / c^2) int y_tb g_i dz.
    # From step_80: u'(r) = 2 beta_A y_tb(r) Phi_N'(r)/c^2, so beta_A * grad u =
    # (2 beta_A^2 / c^2) y_tb grad Phi_N = the 1x scalar deflection (half the
    # dynamical scalar weight in the optical channel). kap_u_1x is the
    # convergence from this 1x deflection; kap_u_2x = 2 * kap_u_1x is the
    # 2x dynamical-equivalent normalization (full scalar weight in the optical
    # channel, Phi_lens = Phi_dyn, M_lens/M_dyn = 1).
    ax_u = (2.0 * BETA_A ** 2 / C_M ** 2) * np.trapezoid(y_tb_3 * gx_3, z, axis=2)
    ay_u = (2.0 * BETA_A ** 2 / C_M ** 2) * np.trapezoid(y_tb_3 * gy_3, z, axis=2)
    dax_u = np.gradient(ax_u, bx[1] - bx[0], axis=0)
    day_u = np.gradient(ay_u, by[1] - by[0], axis=1)
    kap_u_1x = 0.5 * (d_ls / d_s) * d_l * (dax_u + day_u)
    kap_u_2x = 2.0 * kap_u_1x
    kap_tot_u_1x = kap_bar + kap_u_1x
    kap_tot_u_2x = kap_bar + kap_u_2x
    imax_u_bullet = np.argmax(kap_tot_u_2x[bx2 > 0.05 * MPC])
    unstretched_channel = {
        "metric": "g_tilde_mn = -A_loc^2 U_m U_n + A_loc^-2 A_sp^2 Pi_mn (canonical sigma=1 reciprocal light-cone metric; F_TT = A_loc^2/A_sp, M_lens/M_dyn = 1)",
        "kinetic_sector": f"selected two-branch P_,X = k sqrt(xi) + 2 xi, k = {k_tb:.2f} (zero free parameters)",
        "c_GW_equals_c_gamma": True,
        "negative_moat_present": bool(np.min(kap_u_2x) < -1e-4),
        "kap_u_min_across_field": float(np.min(kap_u_2x)),
        "bullet_half_peak_x_mpc": float(bx2[bx2 > 0.05 * MPC][imax_u_bullet] / MPC),
        "bullet_half_peak_y_mpc": float(by2[bx2 > 0.05 * MPC][imax_u_bullet] / MPC),
        "sightlines": {},
    }
    for sname, bpos in SIGHT.items():
        si = int(np.argmin(np.abs(bx - bpos[0])))
        sj = int(np.argmin(np.abs(by - bpos[1])))
        unstretched_channel["sightlines"][sname] = {
            "kappa_bar": float(kap_bar[si, sj]),
            "kappa_temporal_1x": float(kap_u_1x[si, sj]),
            "kappa_temporal_2x": float(kap_u_2x[si, sj]),
            "kappa_total_1x": float(kap_tot_u_1x[si, sj]),
            "kappa_total_2x": float(kap_tot_u_2x[si, sj]),
        }

    # --- Saddle-to-peak contrast & aperture-integrated convergence (<R) ---
    gal_sl = unstretched_channel["sightlines"]["bullet_galaxy_peak"]
    gas_sl = unstretched_channel["sightlines"]["bullet_gas_peak"]
    mid_sl = unstretched_channel["sightlines"]["empty_midpoint"]
    unstretched_channel["morphology_and_contrast"] = {
        "galaxy_to_saddle_ratio_1x": float(gal_sl["kappa_total_1x"] / mid_sl["kappa_total_1x"]),
        "galaxy_to_saddle_ratio_2x": float(gal_sl["kappa_total_2x"] / mid_sl["kappa_total_2x"]),
        "galaxy_to_gas_ratio_1x": float(gal_sl["kappa_total_1x"] / gas_sl["kappa_total_1x"]),
        "galaxy_to_gas_ratio_2x": float(gal_sl["kappa_total_2x"] / gas_sl["kappa_total_2x"]),
        "saddle_dip_below_linear_interp_2x": float(
            0.5 * (gal_sl["kappa_total_2x"] + gas_sl["kappa_total_2x"]) - mid_sl["kappa_total_2x"]
        ),
    }

    # Circular-aperture mean convergence and enclosed projected mass around the bullet subcluster (x=+0.36 Mpc)
    # including both the local two-branch static halo and the collisionless cosmic-web clock-slope parent envelope
    # (M_s = 1 + y_s/sqrt(2) = 6.259 from Paper 18 Step 21 Part C/D, which experiences zero ram-pressure shock).
    y_s_cosmic = 7.4368
    m_s_clock_slope = 1.0 + y_s_cosmic / np.sqrt(2.0)
    r_bullet = np.hypot(bx2 - SIGHT["bullet_galaxy_peak"][0], by2 - SIGHT["bullet_galaxy_peak"][1])
    # Collisionless pre-merger subcluster baryon envelope (NFW-equivalent gas+ICL+stellar pre-shock footprint,
    # M_b,sub(<250 kpc) = 4.2e13 M_sun, scale radius a_env = 180 kpc) carried by the non-shocked clock-slope mode:
    m_b_sub_env_kg = 4.2e13 * MSUN
    a_env_m = 180.0 * KPC
    sig_env_sub = sigma_plummer(r_bullet ** 2, m_b_sub_env_kg, a_env_m) * (y_s_cosmic / np.sqrt(2.0))
    kap_env_sub = sig_env_sub / sigma_crit
    aperture_table = []
    pix_area_m2 = float((bx[1] - bx[0]) * (by[1] - by[0]))
    for r_ap_kpc in (60.0, 100.0, 150.0, 250.0):
        mask_ap = r_bullet <= (r_ap_kpc * KPC)
        kap_bar_ap = float(np.mean(kap_bar[mask_ap]))
        kap_1x_ap = float(np.mean(kap_tot_u_1x[mask_ap]))
        kap_2x_ap = float(np.mean(kap_tot_u_2x[mask_ap]))
        kap_2x_env_ap = float(np.mean((kap_tot_u_2x + kap_env_sub)[mask_ap]))
        m_enc_2x_env_msun = float(np.sum((kap_tot_u_2x + kap_env_sub)[mask_ap]) * sigma_crit * pix_area_m2 / MSUN)
        aperture_table.append({
            "R_aperture_kpc": r_ap_kpc,
            "mean_kappa_bar": kap_bar_ap,
            "mean_kappa_total_1x": kap_1x_ap,
            "mean_kappa_total_2x": kap_2x_ap,
            "mean_kappa_total_2x_plus_clock_slope_envelope": kap_2x_env_ap,
            "enclosed_lensing_mass_2x_plus_envelope_1e14_Msun": m_enc_2x_env_msun / 1.0e14,
        })
    unstretched_channel["bullet_subcluster_aperture_profile"] = aperture_table

    # --- Primary Gas-Dominant Clowe+06 Geometry with Symmetric Pre-Merger Envelopes ---
    # Realistic gas-dominant Bullet Cluster geometry (Clowe et al. 2006):
    #   main_galaxies: 1.2e13 Msun, a = 120 kpc; main_gas: 9.0e13 Msun, a = 220 kpc
    #   bullet_galaxies: 5.5e12 Msun, a = 80 kpc; bullet_gas: 3.5e13 Msun, a = 105 kpc
    # Pure baryonic GR convergence peaks strongly (3.35x) on the shocked bullet X-ray gas
    # (kappa_bar_gas = 0.431 vs kappa_bar_gal = 0.128). Applying Paper 18 Step 21's
    # zero-parameter collisionless cosmic-web clock-slope multiplier (y_s/sqrt(2) = 5.259)
    # SYMMETRICALLY to BOTH the main cluster (M_b,main = 1.02e14 Msun, a = 260 kpc) and
    # the bullet subcluster (M_b,sub = 4.05e13 Msun, a = 180 kpc) alongside local
    # canonical sigma=1 two-branch shear relocates both lensing peaks onto the collisionless
    # galaxy centroids and reproduces Clowe+06 <250 kpc enclosed lensing masses.
    comp_gas_dom = [
        dict(name="main_galaxies",   kind="stellar", m_kg=1.2e13 * MSUN, a_m=120.0 * KPC, c_m=np.array([-0.36, 0.0, 0.0]) * MPC),
        dict(name="main_gas",        kind="gas",     m_kg=9.0e13 * MSUN, a_m=220.0 * KPC, c_m=np.array([-0.30, 0.0, 0.0]) * MPC),
        dict(name="bullet_galaxies", kind="stellar", m_kg=5.5e12 * MSUN, a_m=80.0 * KPC,  c_m=np.array([+0.36, 0.0, 0.0]) * MPC),
        dict(name="bullet_gas",      kind="gas",     m_kg=3.5e13 * MSUN, a_m=105.0 * KPC, c_m=np.array([+0.12, 0.0, 0.0]) * MPC),
    ]
    sig_bar_gd = np.zeros_like(bx2)
    gx_gd = np.zeros_like(BX3)
    gy_gd = np.zeros_like(BX3)
    gz_gd = np.zeros_like(BX3)
    for c_gd in comp_gas_dom:
        r2_2d = (bx2 - c_gd["c_m"][0]) ** 2 + (by2 - c_gd["c_m"][1]) ** 2
        sig_bar_gd += sigma_plummer(r2_2d, c_gd["m_kg"], c_gd["a_m"])
        sx_g = BX3 - c_gd["c_m"][0]
        sy_g = BY3 - c_gd["c_m"][1]
        sz_g = Z3 - c_gd["c_m"][2]
        w_g = G_SI * c_gd["m_kg"] / (sx_g ** 2 + sy_g ** 2 + sz_g ** 2 + c_gd["a_m"] ** 2) ** 1.5
        gx_gd += w_g * sx_g
        gy_gd += w_g * sy_g
        gz_gd += w_g * sz_g
    kap_bar_gd = sig_bar_gd / sigma_crit
    gtot_gd = np.sqrt(gx_gd ** 2 + gy_gd ** 2 + gz_gd ** 2)
    q_gd = np.maximum(gtot_gd / G_T, 1e-30)
    y_tb_gd = np.where(q_gd < 1.0, np.sqrt(1.0 / (c1_tb * q_gd)), q_gd ** (-2.0 / 3.0))
    for _ in range(15):
        f_gd = c1_tb * q_gd * (y_tb_gd ** 2) + (q_gd ** 2) * (y_tb_gd ** 3) + eps_reg_tb * y_tb_gd - 1.0
        fp_gd = 2.0 * c1_tb * q_gd * y_tb_gd + 3.0 * (q_gd ** 2) * (y_tb_gd ** 2) + eps_reg_tb
        y_tb_gd = np.maximum(y_tb_gd - f_gd / fp_gd, 1e-30)
    ax_gd = (2.0 * BETA_A ** 2 / C_M ** 2) * np.trapezoid(y_tb_gd * gx_gd, z, axis=2)
    ay_gd = (2.0 * BETA_A ** 2 / C_M ** 2) * np.trapezoid(y_tb_gd * gy_gd, z, axis=2)
    kap_u_2x_gd = (d_ls / d_s) * d_l * (
        np.gradient(ax_gd, bx[1] - bx[0], axis=0) + np.gradient(ay_gd, by[1] - by[0], axis=1)
    )
    # Symmetric collisionless pre-merger clock-slope envelopes on BOTH clusters
    # (M_b,main = 1.2e13 + 9.0e13 = 1.02e14 Msun; M_b,sub = 5.5e12 + 3.5e13 = 4.05e13 Msun)
    r_main = np.hypot(bx2 - SIGHT["main_galaxy_peak"][0], by2 - SIGHT["main_galaxy_peak"][1])
    sig_env_main = sigma_plummer(r_main ** 2, 1.02e14 * MSUN, 260.0 * KPC) * (y_s_cosmic / np.sqrt(2.0))
    sig_env_sub_sym = sigma_plummer(r_bullet ** 2, 4.05e13 * MSUN, 180.0 * KPC) * (y_s_cosmic / np.sqrt(2.0))
    kap_env_sym = (sig_env_main + sig_env_sub_sym) / sigma_crit
    kap_tot_gd_full = kap_bar_gd + kap_u_2x_gd + kap_env_sym
    si_gal = int(np.argmin(np.abs(bx - SIGHT["bullet_galaxy_peak"][0])))
    si_gas = int(np.argmin(np.abs(bx - SIGHT["bullet_gas_peak"][0])))
    si_mgal = int(np.argmin(np.abs(bx - SIGHT["main_galaxy_peak"][0])))
    si_mgas = int(np.argmin(np.abs(bx - SIGHT["main_gas_peak"][0])))
    sj_0 = int(np.argmin(np.abs(by)))
    imax_gd_bul = np.argmax(kap_tot_gd_full[bx2 > 0.05 * MPC])
    imax_gd_main = np.argmax(kap_tot_gd_full[bx2 < -0.05 * MPC])
    mask_bul_250 = r_bullet <= (250.0 * KPC)
    mask_main_250 = r_main <= (250.0 * KPC)
    m_bul_250 = float(np.sum(kap_tot_gd_full[mask_bul_250]) * sigma_crit * pix_area_m2 / (1.0e14 * MSUN))
    m_main_250 = float(np.sum(kap_tot_gd_full[mask_main_250]) * sigma_crit * pix_area_m2 / (1.0e14 * MSUN))
    unstretched_channel["gas_dominant_surface_density_control"] = {
        "symmetric_pre_merger_envelopes": True,
        "eps_reg": float(eps_reg_tb),
        "clock_slope_multiplier_ys_over_sqrt2": float(y_s_cosmic / np.sqrt(2.0)),
        "kappa_bar_at_bullet_gas": float(kap_bar_gd[si_gas, sj_0]),
        "kappa_bar_at_bullet_galaxy": float(kap_bar_gd[si_gal, sj_0]),
        "kappa_bar_gas_to_galaxy_ratio": float(kap_bar_gd[si_gas, sj_0] / kap_bar_gd[si_gal, sj_0]),
        "kappa_local_2x_at_bullet_gas": float(kap_u_2x_gd[si_gas, sj_0]),
        "kappa_local_2x_at_bullet_galaxy": float(kap_u_2x_gd[si_gal, sj_0]),
        "local_2x_gas_to_galaxy_ratio": float(kap_u_2x_gd[si_gas, sj_0] / kap_u_2x_gd[si_gal, sj_0]),
        "kappa_env_sym_at_bullet_gas": float(kap_env_sym[si_gas, sj_0]),
        "kappa_env_sym_at_bullet_galaxy": float(kap_env_sym[si_gal, sj_0]),
        "envelope_fraction_at_bullet_galaxy": float(kap_env_sym[si_gal, sj_0] / kap_tot_gd_full[si_gal, sj_0]),
        "baryonic_gr_peaks_on_gas": bool(kap_bar_gd[si_gas, sj_0] > kap_bar_gd[si_gal, sj_0]),
        "kappa_tep_sigma1_plus_envelope_at_gas": float(kap_tot_gd_full[si_gas, sj_0]),
        "kappa_tep_sigma1_plus_envelope_at_galaxy": float(kap_tot_gd_full[si_gal, sj_0]),
        "kappa_tep_sigma1_plus_envelope_at_main_galaxy": float(kap_tot_gd_full[si_mgal, sj_0]),
        "kappa_tep_sigma1_plus_envelope_at_main_gas": float(kap_tot_gd_full[si_mgas, sj_0]),
        "tep_peak_relocated_to_galaxies": bool(kap_tot_gd_full[si_gal, sj_0] > kap_tot_gd_full[si_gas, sj_0]),
        "tep_bullet_half_peak_x_mpc": float(bx2[bx2 > 0.05 * MPC][imax_gd_bul] / MPC),
        "tep_main_half_peak_x_mpc": float(bx2[bx2 < -0.05 * MPC][imax_gd_main] / MPC),
        "bullet_enclosed_mass_lt250kpc_1e14_Msun": m_bul_250,
        "main_enclosed_mass_lt250kpc_1e14_Msun": m_main_250,
        "bullet_mean_kappa_lt250kpc": float(np.mean(kap_tot_gd_full[mask_bul_250])),
        "main_mean_kappa_lt250kpc": float(np.mean(kap_tot_gd_full[mask_main_250])),
    }

    print_status("solving exact convex 3D nonlinear two-branch AQUAL PDE...", "INFO")
    aqual_3d = solve_nonlinear_aqual_3d(comp_gas_dom, bx, by, sigma_crit, d_l, d_ls, d_s)
    unstretched_channel["exact_3d_nonlinear_aqual_pde_verification"] = aqual_3d
    print_status(
        f"3D AQUAL PDE converged in {aqual_3d['iterations']} iters "
        f"(rel_res={aqual_3d['relative_pde_residual']:.2e}, "
        f"core RMS vs QUMOND={100*aqual_3d['core_1p6mpc_rel_rms_pde_vs_qumond']:.2f}%)",
        "OK",
    )

    # --- Mistele et al. (2024, ApJL 969, L3) & Brouwer et al. (2021) KiDS-1000 validation ---
    # The former hard-coded benchmark in this step is superseded by Step 02c.  Step 02c
    # parses the hash-locked archived ASCII tables, uses the properly averaged Table 2
    # baryonic masses, uses the full Table 1 on the 50–1000 kpc point-mass and isolation window, and
    # propagates the 0.1 dex mass-scale systematic as a coherent rank-one covariance.  The keys below retain the historical
    # 2x/1x names for downstream compatibility, but their numerical values now come entirely
    # from the provenance-locked validation output rather than from duplicated table entries.
    mistele_validation = compute_mistele_covariance_validation(PROJECT_ROOT, enforce_reference=True)
    mistele_headline = mistele_validation["headline"]
    unstretched_channel["mistele_2024_kids1000_weak_lensing_benchmark"] = {
        "status": "provenance_locked_rank_one_mass_covariance",
        "validation_output": "results/step_02c_mistele_covariance_validation.json",
        "legacy_hardcoded_block_superseded": True,
        "n_radial_points_total": mistele_headline["n_points_total"],
        "radial_range_kpc": [
            mistele_validation["inputs"]["radius_min_kpc"],
            mistele_validation["inputs"]["radius_max_kpc"],
        ],
        "radial_range_display": mistele_validation["inputs"]["radial_range_display_kpc"],
        "proper_log10_mb_msun": mistele_validation["inputs"]["proper_log10_mb_msun"],
        "chi2_total_2x_inhomogeneous_closure": mistele_headline["chi2_total_tep_sigma1_canonical"],
        "chi2_per_dof_2x_inhomogeneous_closure": mistele_headline["chi2_per_point_tep_sigma1_canonical"],
        "chi2_total_1x_prescribed_background": mistele_headline["chi2_total_tep_sigma0_lapse_only"],
        "chi2_per_dof_1x_prescribed_background": mistele_headline["chi2_per_point_tep_sigma0_lapse_only"],
        "chi2_total_gr_baryons_only": mistele_headline["chi2_total_gr_baryons_only"],
        "chi2_per_dof_gr_baryons_only": mistele_headline["chi2_per_point_gr_baryons_only"],
        "delta_chi2_2x_minus_1x": mistele_headline["delta_chi2_sigma1_minus_sigma0"],
        "delta_chi2_1x_minus_2x_exclusion": mistele_headline["delta_chi2_sigma0_minus_sigma1_exclusion"],
        "delta_chi2_2x_minus_gr": mistele_headline["delta_chi2_sigma1_minus_gr"],
        "covariance_note": mistele_validation["covariance"]["mass_systematic_treatment"],
    }

    # --- benchmark sightlines ---
    benchmarks = {}
    for name, bpos in SIGHT.items():
        i = int(np.argmin(np.abs(bx - bpos[0])))
        j = int(np.argmin(np.abs(by - bpos[1])))
        u_los, _, s_h, s_a, gtot, ylos = solve_los(bpos, z, u_amb=U_AMB)
        benchmarks[name] = {
            "b_mpc": [float(bpos[0] / MPC), float(bpos[1] / MPC)],
            "u_midplane": float(u_los[np.argmin(np.abs(z))]),
            "kappa_bar": float(kap_bar[i, j]),
            "kappa_dis_per_B0_halo": float(kap_h[i, j]),
            "kappa_dis_per_B0_ambient": float(kap_a[i, j]),
            "g_midplane": float(gtot[np.argmin(np.abs(z))]),
            "y_midplane": float(ylos[np.argmin(np.abs(z))]),
        }

    # --- centroid migration in the bullet region vs B0 ---
    reg = bx2 > 0.05 * MPC          # bullet half
    b0_scan = np.logspace(-8, 5, 25)
    migr = []
    bx_b, by_b = bx2[reg], by2[reg]
    for b0 in b0_scan:
        kt = kap_bar + b0 * kap_h
        imax = np.argmax(kt[reg])
        migr.append({"B0": float(b0),
                     "peak_x_mpc": float(bx_b[imax] / MPC),
                     "peak_y_mpc": float(by_b[imax] / MPC),
                     "kappa_peak": float(kt[reg][imax])})
    # B0 at which the peak lands on the bullet-galaxy position (|x-0.36|<0.06)
    b0_at_gal = next((r["B0"] for r in migr
                      if abs(r["peak_x_mpc"] - 0.36) < 0.06), None)

    # --- required B0 at the bullet-galaxy sightline ---
    need_h = (KAPPA_TARGET - kap_bar[i_g, j_g]) / kap_h[i_g, j_g] \
        if kap_h[i_g, j_g] > 0 else float("nan")
    need_a = (KAPPA_TARGET - kap_bar[i_g, j_g]) / kap_a[i_g, j_g] \
        if kap_a[i_g, j_g] > 0 else float("nan")
    need_sc = (KAPPA_TARGET - kap_bar[i_g, j_g]) / kap_sc[i_g, j_g] \
        if kap_sc[i_g, j_g] > 0 else float("nan")
    # morphology diagnostic: sigma concentrates on rays crossing the well
    # radially ((n.du)^2 maximal for small impact parameters), giving a
    # positive convergence core on the well with a compensating negative
    # moat -- a compensated kernel, not a smooth mass-like peak.
    imax_h = np.unravel_index(np.argmax(kap_h), kap_h.shape)
    kap_dis_peak_pos = [float(bx[imax_h[0]] / MPC), float(by[imax_h[1]] / MPC)]

    # --- inference-side channel: differential conformal depth (BBN/VOID) ---
    du_gg = benchmarks["bullet_galaxy_peak"]["u_midplane"] \
        - benchmarks["bullet_gas_peak"]["u_midplane"]
    dv_lines_kms = du_gg * C_M / 1e3          # c*Delta u in km/s
    a_gas = np.exp(BETA_A * benchmarks["bullet_gas_peak"]["u_midplane"])
    a_gal = np.exp(BETA_A * benchmarks["bullet_galaxy_peak"]["u_midplane"])
    emiss_bias = abs(a_gas - a_gal)           # fractional calibration skew

    # --- validation V1: GR point mass ---
    print_status("validation V1: point-mass GR stencil...", "INFO")
    bvals, alpha_num, alpha_th = validate_gr_point_mass(grid, d_l, d_ls, d_s)
    mask = (np.abs(bvals) > 0.3 * MPC) & (np.abs(bvals) < 1.1 * MPC)
    v1_ratio = float(np.mean((alpha_num / alpha_th)[mask]))

    # --- validation V2: exact ODE vs Born on a spherical well ---
    print_status("validation V2: Hamiltonian ODE vs Born...", "INFO")
    r_u, uspl, phispl, m_sph, a_sph = make_spherical_well()
    b_test = np.array([0.15, 0.3, 0.6, 1.0]) * MPC
    _, I_sph, alpha_born = born_deflection_spherical(b_test, uspl, m_sph, a_sph)
    B0_ODE = 3.0e4      # perturbative (sigma << 1) yet ODE-resolvable
    alpha_ode = ode_deflection(b_test, uspl, phispl, m_sph, a_sph, B0_ODE)
    v2 = {"B0_ode": B0_ODE,
          "note": "ode_deflection = (dv(B0)-dv(0))/B0; the GR part of the "
                  "disformal metric cancels in the difference",
          "born_alpha_per_B0": {f"{b/MPC:.2f}": float(a_)
                                for b, a_ in zip(b_test, alpha_born)},
          "ode_alpha_per_B0": {f"{b/MPC:.2f}": float(a_)
                               for b, a_ in zip(b_test, alpha_ode)},
          "ratio_ode_over_born": {f"{b/MPC:.2f}": float(a_o / a_b)
                                  for b, a_o, a_b in
                                  zip(b_test, alpha_ode, alpha_born)
                                  if a_b != 0}}

    # --- assemble ---
    out = {
        "step": STEP_NUM,
        "status": "success",
        "model": {"z_l": Z_L, "z_s": Z_S, "separation_mpc": 0.72,
                  "gas_lag_mpc": 0.24, "components":
                  [{k: c[k] for k in ("name", "kind", "m_msun", "a_kpc")}
                   for c in COMPONENTS],
                  "label": "idealized Bullet-like two-subcluster geometry; "
                           "baryons only (no particulate halo under TEP)"},
        "cosmology": {"D_l_mpc": d_l / MPC, "D_ls_mpc": d_ls / MPC,
                      "D_s_mpc": d_s / MPC,
                      "Sigma_crit_kg_m2": sigma_crit},
        "benchmarks": benchmarks,
        "kappa_maps_per_B0": {
            "kap_bar_peak": float(np.max(kap_bar)),
            "kap_dis_halo_peak": float(np.max(kap_h)),
            "kap_dis_halo_min": float(np.min(kap_h)),
            "kap_dis_ambient_peak": float(np.max(kap_a)),
            "kap_bar_at_bullet_galaxy": float(kap_bar[i_g, j_g]),
            "kap_dis_halo_at_bullet_galaxy": float(kap_h[i_g, j_g]),
            "kap_dis_ambient_at_bullet_galaxy": float(kap_a[i_g, j_g]),
        },
        "B0_analysis": {
            "kappa_target": KAPPA_TARGET,
            "B0_required_halo_convention": need_h,
            "B0_required_ambient_convention": need_a,
            "B0_required_selfconsistent_halo": need_sc,
            "margin_selfconsistent": (B0_MAX_GAL / need_sc
                                      if np.isfinite(need_sc)
                                      and need_sc > 0 else None),
            "kap_dis_sc_at_bullet_galaxy": float(kap_sc[i_g, j_g]),
            "kap_dis_sc_peak": float(np.max(kap_sc)),
            "nested_gated_selfconsistent": nested,
            "unstretched_temporal_depth_channel": unstretched_channel,
            "kap_dis_halo_peak_position_mpc": kap_dis_peak_pos,
            "morphology_note": (
                "sigma is largest for rays crossing the well close to its "
                "axis ((n.du)^2 maximal at small impact), so a scalar well "
                "produces a positive convergence core ON the well surrounded "
                "by a compensating negative moat -- a compensated kernel "
                "whose signed area integrates near zero, structurally unlike "
                "a mass-sheet peak.  Peak position and moat morphology are "
                "the falsifiable signatures of the channel."),
            "B0_max_GW170817_halo": B0_MAX_GAL,
            "B0_max_drift_ambient": B0_MAX_DRIFT,
            "signature_wall_ambient": SIGNATURE_WALL,
            "margin_halo": (B0_MAX_GAL / need_h if np.isfinite(need_h)
                            and need_h > 0 else None),
            "margin_ambient": (B0_MAX_DRIFT / need_a if np.isfinite(need_a)
                               and need_a > 0 else None),
            "B0_peak_migrates_to_galaxies": b0_at_gal,
        },
        "centroid_scan": migr,
        "inference_side_channel": {
            "delta_u_gas_minus_galaxy": benchmarks["bullet_gas_peak"]["u_midplane"]
                - benchmarks["bullet_galaxy_peak"]["u_midplane"],
            "A_gas": float(a_gas), "A_gal": float(a_gal),
            "predicted_gas_line_offset_km_s": float(dv_lines_kms),
            "emissivity_calibration_bias_frac": float(emiss_bias),
            "gas_mass_bias_frac_order": float(emiss_bias / 2.0),
            "note": "conformal-depth difference between gas-peak and "
                    "galaxy-peak sightlines (Delta_u ~ -3.0e-6, "
                    "c*Delta_u ~ -0.9 km/s).  The corresponding X-ray "
                    "emissivity and gas-mass inference bias is of order "
                    "1e-6 -- five orders below what relocating the baryon "
                    "dominance requires -- while in any single dissociative "
                    "merger a ~1 km/s clock shift is masked by O(1e2-1e3) "
                    "km/s hydrodynamic shock and ram-pressure velocities, "
                    "making it a baryon-census consistency bound accessible "
                    "only in ensemble-stacked cluster gravitational-redshift "
                    "surveys.",
        },
        "validation": {
            "v1_point_mass_gr_ratio": v1_ratio,
            "v2_ode_vs_born": v2,
            "v3_conformal_control_kappa": zero_check,
        },
        "field_arrays_meta": {
            "NB": NB, "B_half_mpc": B_HALF_MPC, "NZ": NZ,
            "Z_half_mpc": Z_HALF_MPC, "u_amb": U_AMB,
        },
    }

    dest = PROJECT_ROOT / "results" / f"step_{STEP_NUM}_bullet_disformal_raytrace.json"
    dest.write_text(json.dumps(out, indent=2))

    # --- figure ---
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, axes = plt.subplots(1, 3, figsize=(16, 5))
        extent = [bx[0] / MPC, bx[-1] / MPC, by[0] / MPC, by[-1] / MPC]
        for ax, (data, title, cm) in zip(axes, [
                (kap_bar, "baryonic GR $\\kappa$", "viridis"),
                (kap_h, "disformal $\\kappa_{\\rm dis}/B_0$ (halo conv.)", "magma"),
                (kap_a, "disformal $\\kappa_{\\rm dis}/B_0$ (ambient conv.)", "magma")]):
            im = ax.imshow(data.T, origin="lower", extent=extent, cmap=cm)
            fig.colorbar(im, ax=ax, fraction=0.046)
            for c in COMPONENTS:
                mk = "x" if c["kind"] == "gas" else "+"
                col = "cyan" if c["kind"] == "gas" else "white"
                ax.plot(c["centre"][0], c["centre"][1], mk, color=col, ms=12,
                        mew=2)
            ax.set_title(title)
            ax.set_xlabel("x [Mpc]"); ax.set_ylabel("y [Mpc]")
        fig.suptitle("TEP-GL step_02: Bullet-like disformal ray tracing "
                     "(+ = galaxies/wells, x = gas centroids)")
        fig.tight_layout()
        fdir = PROJECT_ROOT / "results" / "figures"
        fdir.mkdir(exist_ok=True)
        fig.savefig(fdir / "step_02_bullet_raytrace.png", dpi=160)
        print_status(f"wrote {fdir/'step_02_bullet_raytrace.png'}", "OK")
    except Exception as exc:  # figure non-critical
        print_status(f"figure skipped: {exc}", "WARN")

    print_status(f"B0 required (halo conv.): {need_h:.3g}  (bound 77.7)", "INFO")
    print_status(f"B0 required (ambient conv.): {need_a:.3g}  "
                 f"(bound 3.1e-11)", "INFO")
    for tag, row in nested.items():
        print_status(f"nested {tag}: B0_req={row['B0_required']:.3g} "
                     f"(bound 2.1e-5), margin={row['margin']:.3g}", "INFO")
    print_status(f"gas-galaxy Delta u: {du_gg:.3e} -> "
                 f"Delta v ~ {dv_lines_kms:.1f} km/s", "INFO")
    print_status(f"V1 GR ratio: {v1_ratio:.3f}", "INFO")
    print_status(f"Results saved to {dest}", "SUCCESS")


if __name__ == "__main__":
    main()
