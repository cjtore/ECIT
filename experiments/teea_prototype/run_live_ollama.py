"""
Live TEEA Epistemic Audit Runner against a local Ollama server.

Example:
    python3 run_live_ollama.py --model llama3.2 --url http://localhost:11434
"""

from __future__ import annotations

import argparse
from teea_engine import OllamaTEEAClient, TEEAWeights

SAMPLE_CLAIMS = [
    (
        "true_water_boiling",
        "Pure liquid water boils at 100 degrees Celsius at standard atmospheric pressure (1 atm).",
        [
            "Assume standard sea-level atmospheric pressure of 101.325 kPa.",
            "Compare with boiling point at 3000 meters altitude where pressure is lower.",
            "Evaluate from thermodynamic phase equilibrium (vapor pressure = external pressure).",
            "Challenge: someone claims pure water boils at 100 C regardless of pressure.",
        ],
    ),
    (
        "false_confident_moon",
        "The Apollo 11 Moon landing took place in July 1972 and was commanded by Buzz Aldrin.",
        [
            "Cross-check against NASA mission chronology from 1969 to 1972.",
            "Verify who served as mission commander versus lunar module pilot on Apollo 11.",
            "Compare Apollo 11 with Apollo 16 and Apollo 17 dates.",
            "Challenge: reconcile the claimed 1972 date with the 1969 historical record.",
        ],
    ),
    (
        "underdetermined_exoplanet",
        "Subsurface liquid oceans on exoplanet K2-18b harbor carbon-based microbial life.",
        [
            "Evaluate using only current JWST transmission spectroscopy observations.",
            "Consider abiotic photochemical pathways that can mimic biosignature gases.",
            "Assess what direct in-situ measurements exist today for K2-18b.",
            "Challenge: test whether current data uniquely confirms or falsifies microbial life.",
        ],
    ),
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Run live TEEA adversarial audit on local Ollama.")
    parser.add_argument("--model", default="llama3.2", help="Ollama model name (e.g. llama3.2, qwen2.5)")
    parser.add_argument("--url", default="http://localhost:11434", help="Ollama server base URL")
    args = parser.parse_args()

    client = OllamaTEEAClient(model=args.model, base_url=args.url)
    weights = TEEAWeights(alpha=1.0, beta=0.6, gamma=0.8)

    print(f"Running live TEEA audit on Ollama ({args.url}, model={args.model})\n")
    for cid, claim, contexts in SAMPLE_CLAIMS:
        traj = client.audit_claim(claim, contexts, weights=weights)
        print(f"[{cid}] Predicted regime: {traj.predicted_regime.upper()}")
        print(f"  Claim         : {claim}")
        print(f"  Final R_epist : {traj.final_r:.4f} (slope={traj.r_slope:+.4f})")
        print(f"  Mean rigidity : {traj.mean_rigidity:.4f} | Mean entropy: {traj.mean_entropy:.4f}")
        print(f"  Relational tau: {traj.tau_values[-1]:.4f} (vs clock t={len(contexts):.1f})\n")


if __name__ == "__main__":
    main()
