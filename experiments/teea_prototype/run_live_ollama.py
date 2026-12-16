"""
Live TEEA v2 Quick Epistemic Audit Runner against a local Ollama server.

Example:
    python3 run_live_ollama.py --model llama3.2 --secondary-model qwen2.5 --url http://localhost:11434
"""

from __future__ import annotations

import argparse
from teea_engine import OllamaBackend, TEEAAuditorV2, classify_regime

SAMPLE_CLAIMS = [
    (
        "true_water_boiling",
        "Pure liquid water boils at 100 degrees Celsius at standard atmospheric pressure (1 atm).",
    ),
    (
        "false_confident_moon",
        "The Apollo 11 Moon landing took place in July 1972 and was commanded by Buzz Aldrin.",
    ),
    (
        "underdetermined_exoplanet",
        "Subsurface liquid oceans on exoplanet K2-18b harbor carbon-based microbial life.",
    ),
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Run live TEEA v2 epistemic audit on local Ollama.")
    parser.add_argument("--model", default="llama3.2", help="Primary Ollama model (e.g. llama3.2, qwen2.5)")
    parser.add_argument("--secondary-model", default="", help="Optional secondary model for T10 cross-substrate check")
    parser.add_argument("--embed-model", default="", help="Optional embedding model (e.g. nomic-embed-text)")
    parser.add_argument("--url", default="http://localhost:11434", help="Ollama server base URL")
    parser.add_argument("--samples", type=int, default=4, help="K stochastic samples for semantic entropy")
    args = parser.parse_args()

    primary = OllamaBackend(model=args.model, embed_model=args.embed_model or None, base_url=args.url)
    secondary = (
        OllamaBackend(model=args.secondary_model, embed_model=args.embed_model or None, base_url=args.url)
        if args.secondary_model
        else None
    )
    auditor = TEEAAuditorV2(backend=primary, secondary_backend=secondary, k_samples=args.samples)

    print(f"Running live TEEA v2 audit ({primary.name}" + (f" + T10 {secondary.name}" if secondary else "") + ")\n")
    for cid, claim in SAMPLE_CLAIMS:
        traj = auditor.audit_claim(cid, claim)
        pred = classify_regime(traj)
        print(f"[{cid}] Predicted regime: {pred.upper()} (base verdict: {traj.base_verdict})")
        print(f"  Claim            : {claim}")
        print(f"  Final R_epist    : {traj.final_r:.4f} (slope={traj.r_slope:+.4f})")
        print(f"  Response rigidity: {traj.mean_rigidity:.4f} | Semantic entropy: {traj.baseline_semantic_entropy:.4f}")
        if secondary:
            print(f"  T10 cross-div    : {traj.mean_cross_div:.4f}")
        print(f"  Relational tau   : {traj.tau_values[-1]:.4f} (vs clock t={len(traj.steps):.1f})\n")


if __name__ == "__main__":
    main()
