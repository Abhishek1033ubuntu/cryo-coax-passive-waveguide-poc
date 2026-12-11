# Case Study #5: Separated Fiber, RF Line Crosstalk & Co-Processor Noise POC Simulation
# Author: Abhishek Singh (ORCID: 0009-0004-6913-096X) | AI Support: Team Gemini AI
# Note: Simulated POC evaluation only; detailed literature refs governed by References.md.

import numpy as np
import pandas as pd


def sim_separated_signal_domains(
    n_qubits: int,
    mux_factor: int = 6,
    oe_mw_per_channel_4k: float = 0.25,
    mxc_leak_fraction_from_4k: float = 0.002,
    mxc_local_oe_uw_per_ch: float = 0.05,
    cond_uw_per_line_mxc: float = 0.0879,
    base_coax_rf_crosstalk_db: float = -47.7,
    post_oe_rf_crosstalk_db: float = -42.5,
    coproc_noise_leakage_db: float = -58.0,
):
    n_lines_mux = max(1, int(np.ceil(n_qubits / mux_factor)))
    mux_penalty_db = 2.0 * np.log2(max(mux_factor, 1))

    # 1) Coaxial 6x MUX: RF line coupling applies; no optical fiber or O/E co-processor in path
    coax_rf_xtalk = float(np.clip(base_coax_rf_crosstalk_db + mux_penalty_db, -90.0, -15.0))
    p_in_mw = 10.0 ** (-10.0 / 10.0)
    att_4k_coax_uw = n_lines_mux * p_in_mw * (1.0 - 10.0 ** (-20.0 / 10.0)) * 1e3
    att_mxc_coax_uw = (
        n_lines_mux
        * p_in_mw
        * (10.0 ** (-45.0 / 10.0))
        * (1.0 - 10.0 ** (-15.0 / 10.0))
        * 1e3
    )
    tot_mxc_coax_uw = cond_uw_per_line_mxc * n_lines_mux + att_mxc_coax_uw

    # 2) Optical + 4 K O/E Co-Processor: Fiber EM crosstalk is N/A; post-O/E RF & co-proc noise separate
    oe_4k_mw = n_lines_mux * oe_mw_per_channel_4k
    cond_mxc_opt_uw = 0.35 * cond_uw_per_line_mxc * n_lines_mux
    tot_mxc_opt_uw = (
        cond_mxc_opt_uw
        + (oe_4k_mw * 1e3 * mxc_leak_fraction_from_4k)
        + (n_lines_mux * mxc_local_oe_uw_per_ch)
    )

    return [
        {
            "Qubits": n_qubits,
            "MUX_Lines": n_lines_mux,
            "Arch": "6x_Coax_50Ohm_Graded",
            "4K_Load_mW": round(att_4k_coax_uw / 1e3, 2),
            "MXC_Total_uW": round(tot_mxc_coax_uw, 3),
            "Fiber_EM_Crosstalk_dB": "N/A",
            "RF_Line_Crosstalk_dB": round(coax_rf_xtalk, 1),
            "CoProc_Noise_Leakage_dB": "N/A",
        },
        {
            "Qubits": n_qubits,
            "MUX_Lines": n_lines_mux,
            "Arch": "Optical_4K_OE_CoProc",
            "4K_Load_mW": round(oe_4k_mw, 2),
            "MXC_Total_uW": round(tot_mxc_opt_uw, 3),
            "Fiber_EM_Crosstalk_dB": "N/A",
            "RF_Line_Crosstalk_dB": round(post_oe_rf_crosstalk_db, 1),
            "CoProc_Noise_Leakage_dB": round(coproc_noise_leakage_db, 1),
        },
    ]


if __name__ == "__main__":
    records = []
    for q in [500, 6000, 60000]:
        records.extend(sim_separated_signal_domains(q, mux_factor=6))
    print(pd.DataFrame(records).to_string(index=False))
