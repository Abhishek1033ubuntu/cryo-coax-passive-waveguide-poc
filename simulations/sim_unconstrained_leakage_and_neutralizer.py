# Case Study #5 (Unconstrained Z0): Leakage, Mesh Discharge, Neutralizer ON/OFF & Phase Drift POC
# Author: Abhishek Singh (ORCID: 0009-0004-6913-096X) | AI Support: Team Gemini AI
# Note: Simulated POC evaluation only; detailed literature refs governed by References.md.

import numpy as np
import pandas as pd
from scipy.optimize import differential_evolution

CORE_LIBS = {
    "OFHC_Cu_Smooth": {"sigma_rel": 1.00, "rq_nm": 20.0},
    "Ag_Plated_Cu": {"sigma_rel": 1.05, "rq_nm": 25.0},
    "Graded_Cu_TaN_Ag_Au": {"sigma_rel": 1.03, "rq_nm": 12.0},
}

MESH_LIBS = {
    "Std_Cu_Braid_85pct": {"cov": 0.85, "loss_factor": 1.15},
    "HighCov_Ag_Mesh_96pct": {"cov": 0.96, "loss_factor": 1.05},
    "Adv_Graded_FoilBraid_99": {"cov": 0.99, "loss_factor": 1.02},
}


def simulate_coax_leakage(
    core_key: str,
    mesh_key: str,
    eps_r: float,
    tau_dis_ns: float,
    neutralizer_on: bool,
    neutralizer_cancel_eff: float = 0.75,
    freq_ghz: float = 10.0,
    a_mm: float = 0.50,
    b_mm: float = 1.65,
    pitch_mm: float = 4.5,
    len_m: float = 0.50,
):
    core = CORE_LIBS[core_key]
    mesh = MESH_LIBS[mesh_key]

    ba = max(b_mm / max(a_mm, 1e-6), 1.05)
    z0_ohm = float((60.0 / np.sqrt(eps_r)) * np.log(ba))

    alpha_db_m = float(
        (0.14 / np.sqrt(core["sigma_rel"]))
        * (1.0 + 0.004 * core["rq_nm"])
        * np.sqrt(freq_ghz / 10.0)
        * np.sqrt(eps_r / 2.0)
        * mesh["loss_factor"]
    )
    tx_loss_db = float(alpha_db_m * len_m)

    aperture_gap = max(1.0 - mesh["cov"], 1e-4)
    spacing_ratio = max(pitch_mm / max(b_mm, 1e-6), 1.05)
    discharge_rate_ghz = 1.0 / max(tau_dis_ns, 0.05)
    discharge_supp_db = float(
        np.clip(14.0 * (discharge_rate_ghz / (discharge_rate_ghz + 0.5)) - 0.12 * freq_ghz, -4.0, 14.0)
    )

    base_leak_db = (
        -22.0
        + 20.0 * np.log10(aperture_gap)
        - 18.0 * np.log10(spacing_ratio)
        + 4.0 * np.log10(max(eps_r, 1.0))
        - 0.25 * freq_ghz
        - discharge_supp_db
    )

    if neutralizer_on:
        residual_frac = max(1.0 - neutralizer_cancel_eff, 0.05)
        net_xtalk_db = float(np.clip(base_leak_db + 20.0 * np.log10(residual_frac), -95.0, -10.0))
    else:
        net_xtalk_db = float(np.clip(base_leak_db, -95.0, -10.0))

    loss_score = float((-net_xtalk_db) - 15.0 * tx_loss_db)
    return {
        "z0_ohm": round(z0_ohm, 2),
        "tx_loss_db": round(tx_loss_db, 4),
        "discharge_rate_ghz": round(discharge_rate_ghz, 3),
        "net_xtalk_db": round(net_xtalk_db, 2),
        "score": -loss_score,
    }


def eval_phase_drift_and_passive(
    eps_r: float = 1.16,
    tau_dis_ns: float = 0.25,
    freq_ghz: float = 10.0,
    a_mm: float = 0.50,
    b_mm: float = 1.65,
    pitch_mm: float = 4.5,
    cov: float = 0.99,
    base_cancel_eff: float = 0.75,
    phase_err_deg_list=(0.0, 5.0, 15.0, 30.0, 45.0, 90.0),
):
    aperture_gap = max(1.0 - cov, 1e-4)
    spacing_ratio = max(pitch_mm / max(b_mm, 1e-6), 1.05)
    discharge_rate_ghz = 1.0 / max(tau_dis_ns, 0.05)
    discharge_supp_db = float(
        np.clip(14.0 * (discharge_rate_ghz / (discharge_rate_ghz + 0.5)) - 0.12 * freq_ghz, -4.0, 14.0)
    )

    passive_xtalk_db = float(
        np.clip(
            -22.0
            + 20.0 * np.log10(aperture_gap)
            - 18.0 * np.log10(spacing_ratio)
            + 4.0 * np.log10(max(eps_r, 1.0))
            - 0.25 * freq_ghz
            - discharge_supp_db,
            -95.0,
            -10.0,
        )
    )

    v_leak = 10.0 ** (passive_xtalk_db / 20.0)
    v_ideal_cancel = base_cancel_eff * v_leak

    rows = []
    for err_deg in phase_err_deg_list:
        err_rad = np.deg2rad(err_deg)
        v_rem = abs(v_leak - v_ideal_cancel * np.exp(1j * err_rad))
        rem_db = float(np.clip(20.0 * np.log10(max(v_rem, 1e-12)), -95.0, -10.0))
        rows.append(
            {
                "Phase_Err_deg": err_deg,
                "Passive_OFF_dB": round(passive_xtalk_db, 2),
                "Neutralizer_ON_dB": round(rem_db, 2),
                "Gain_vs_Passive_dB": round(passive_xtalk_db - rem_db, 2),
            }
        )
    return pd.DataFrame(rows)


if __name__ == "__main__":
    opt_rows = []
    for core_k in CORE_LIBS:
        for mesh_k in MESH_LIBS:
            sol = differential_evolution(
                lambda x: simulate_coax_leakage(core_k, mesh_k, float(x[0]), float(x[1]), True)["score"],
                [(1.15, 4.50), (0.10, 10.00)],
                seed=42,
                maxiter=60,
                polish=True,
            )
            best_eps, best_tau = float(sol.x[0]), float(sol.x[1])
            w_on = simulate_coax_leakage(core_k, mesh_k, best_eps, best_tau, True)
            w_off = simulate_coax_leakage(core_k, mesh_k, best_eps, best_tau, False)
            opt_rows.append(
                {
                    "Core": core_k,
                    "Mesh": mesh_k,
                    "Opt_eps_r": round(best_eps, 3),
                    "Opt_tau_ns": round(best_tau, 3),
                    "Z0_Ohm": w_on["z0_ohm"],
                    "Tx_Loss_dB": w_on["tx_loss_db"],
                    "Xtalk_With_Neut_dB": w_on["net_xtalk_db"],
                    "Xtalk_Neut_Removed_dB": w_off["net_xtalk_db"],
                    "Delta_dB_Removed": round(w_off["net_xtalk_db"] - w_on["net_xtalk_db"], 2),
                }
            )

    print("=== Optimum Arrangements ===")
    print(pd.DataFrame(opt_rows).sort_values("Xtalk_With_Neut_dB").to_string(index=False))

    print("\n=== Phase Error Impact vs. Passive Baseline ===")
    print(eval_phase_drift_and_passive().to_string(index=False))
