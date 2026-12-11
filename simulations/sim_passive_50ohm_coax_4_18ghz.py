# Case Study #5: 50.0-Ohm Enforced Passive Coaxial POC Across 4-18 GHz
# Author: Abhishek Singh (ORCID: 0009-0004-6913-096X) | AI Support: Team Gemini AI
# Note: Simulated POC evaluation only; detailed literature refs governed by References.md.

import numpy as np
import pandas as pd

CORE_LIBS = {
    "Graded_Cu_TaN_Ag_Au": {"sigma_rel": 1.03, "rq_nm": 12.0, "k_th_w_mk": 0.11},
    "Ag_Plated_Cu": {"sigma_rel": 1.05, "rq_nm": 25.0, "k_th_w_mk": 0.16},
    "OFHC_Cu_Smooth": {"sigma_rel": 1.00, "rq_nm": 20.0, "k_th_w_mk": 0.14},
}

MESH_LIBS = {
    "Adv_Graded_FoilBraid_99": {"cov": 0.99, "loss_factor": 1.02, "shield_eff_db": 25.0},
    "HighCov_Ag_Mesh_96pct": {"cov": 0.96, "loss_factor": 1.05, "shield_eff_db": 21.0},
    "Std_Cu_Braid_85pct": {"cov": 0.85, "loss_factor": 1.15, "shield_eff_db": 15.0},
}


def ba_for_50_ohm(eps_r: float, target_z0: float = 50.0) -> float:
    return float(np.exp(target_z0 * np.sqrt(max(eps_r, 1.0)) / 60.0))


def eval_passive_50ohm_coax(
    core_key: str,
    mesh_key: str,
    eps_r: float = 1.85,
    tau_dis_ns: float = 0.25,
    a_mm: float = 0.50,
    pitch_mm: float = 5.0,
    len_m: float = 0.50,
    freqs_ghz=(4.0, 8.0, 12.0, 18.0),
):
    core = CORE_LIBS[core_key]
    mesh = MESH_LIBS[mesh_key]

    ba_50 = ba_for_50_ohm(eps_r, 50.0)
    b_mm = a_mm * ba_50
    z0_calc = float((60.0 / np.sqrt(eps_r)) * np.log(ba_50))
    outer_dia_mm = 2.0 * b_mm

    area_mm2 = np.pi * (b_mm**2 - a_mm**2)
    ref_area_mm2 = np.pi * (1.68**2 - 0.50**2)
    mxc_cond_uw_per_line = float(0.8569 * (core["k_th_w_mk"] / 0.25) * (area_mm2 / ref_area_mm2))

    aperture_gap = max(1.0 - mesh["cov"], 1e-4)
    spacing_ratio = max(pitch_mm / max(b_mm, 1e-6), 1.05)
    discharge_rate_ghz = 1.0 / max(tau_dis_ns, 0.05)

    rows = []
    for f_ghz in freqs_ghz:
        alpha_db_m = float(
            (0.11 / np.sqrt(core["sigma_rel"]))
            * (1.0 + 0.003 * core["rq_nm"])
            * np.sqrt(f_ghz / 10.0)
            * np.sqrt(eps_r / 2.0)
            * mesh["loss_factor"]
        )
        tx_loss_db = float(alpha_db_m * len_m)

        discharge_supp_db = float(
            np.clip(14.0 * (discharge_rate_ghz / (discharge_rate_ghz + 0.5)) - 0.12 * f_ghz, -4.0, 14.0)
        )

        passive_xtalk_db = float(
            np.clip(
                -22.0
                + 20.0 * np.log10(aperture_gap)
                - 18.0 * np.log10(spacing_ratio)
                + 4.0 * np.log10(max(eps_r, 1.0))
                - 0.25 * f_ghz
                - 0.25 * (mesh["shield_eff_db"] - 15.0)
                - discharge_supp_db,
                -95.0,
                -10.0,
            )
        )

        rows.append(
            {
                "Core": core_key,
                "Mesh": mesh_key,
                "Freq_GHz": f_ghz,
                "Z0_Ohm": round(z0_calc, 1),
                "b_a_50Ohm": round(ba_50, 2),
                "Outer_Dia_mm": round(outer_dia_mm, 2),
                "Tx_Loss_dB": round(tx_loss_db, 4),
                "Passive_Xtalk_dB": round(passive_xtalk_db, 2),
                "MXC_Cond_uW_line": round(mxc_cond_uw_per_line, 4),
            }
        )
    return rows


if __name__ == "__main__":
    cand_rows = []
    for c_k, m_k in [
        ("Graded_Cu_TaN_Ag_Au", "Adv_Graded_FoilBraid_99"),
        ("Ag_Plated_Cu", "HighCov_Ag_Mesh_96pct"),
        ("OFHC_Cu_Smooth", "Std_Cu_Braid_85pct"),
    ]:
        cand_rows.extend(eval_passive_50ohm_coax(c_k, m_k, eps_r=1.85, tau_dis_ns=0.25))

    print("=== 50.0-Ohm Enforced Passive Candidates Across 4-18 GHz ===")
    print(pd.DataFrame(cand_rows).to_string(index=False))

    sweep_rows = []
    for eps_val in [1.35, 1.60, 1.85, 2.10]:
        for tau_val in [0.15, 0.25, 0.50, 1.00]:
            r10 = eval_passive_50ohm_coax(
                "Graded_Cu_TaN_Ag_Au", "Adv_Graded_FoilBraid_99",
                eps_r=eps_val, tau_dis_ns=tau_val, freqs_ghz=(10.0,)
            )[0]
            sweep_rows.append(
                {
                    "eps_r": eps_val,
                    "tau_dis_ns": tau_val,
                    "Z0_Ohm": r10["Z0_Ohm"],
                    "b_a_50Ohm": r10["b_a_50Ohm"],
                    "Outer_Dia_mm": r10["Outer_Dia_mm"],
                    "Tx_Loss_dB_10GHz": r10["Tx_Loss_dB"],
                    "Passive_Xtalk_dB_10GHz": r10["Passive_Xtalk_dB"],
                    "MXC_Cond_uW_line": r10["MXC_Cond_uW_line"],
                }
            )

    print("\n=== 50.0-Ohm Dielectric & Discharge Sweep at 10 GHz ===")
    print(pd.DataFrame(sweep_rows).to_string(index=False))
