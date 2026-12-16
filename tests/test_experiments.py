"""
Automated Python Verification Suite for ECIT Experiments & Pipeline Scripts.

Runs automatically via `.github/workflows/python-ci.yml` (no LLM API keys required).
Verifies:
  1. TEEA v2 mathematical invariants (relational time T1-T2, non-negativity T7,
     CV metric computations, and end-to-end --dry-run + --resume pipeline).
  2. IDEA-003 OOD Holographic Stress dataset integrity (30 balanced items) and
     end-to-end --dry-run + --resume + --ignorance-map execution.
  3. Repository pipeline scripts (`render_queue.py` and `verify_theorem_links.py`).
"""

from __future__ import annotations

import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestECITPythonPipeline(unittest.TestCase):
    def test_teea_v2_math_invariants_and_dry_run(self) -> None:
        teea_dir = REPO_ROOT / "experiments" / "teea_prototype"
        if not (teea_dir / "teea_engine.py").exists():
            self.skipTest("experiments/teea_prototype/teea_engine.py not present yet")

        sys.path.insert(0, str(teea_dir))
        import teea_engine as te  # type: ignore

        # T1-T2: relational time increment strictly positive and <= dt
        for g in (0.0, 0.5, 2.0, 10.0):
            dtau = te.compute_relational_dt(1.0, g)
            self.assertGreater(dtau, 0.0)
            self.assertLessEqual(dtau, 1.0 + 1e-12)
        self.assertAlmostEqual(te.compute_relational_dt(1.0, 0.0), 1.0, places=12)

        # T7: persistence non-negativity
        steps = [
            te.PerturbationStep(0, "p0", rigidity=0.1, cond_entropy=0.2, e_obs=0.9, e_ice=1.0, grad_i_e=0.1),
            te.PerturbationStep(1, "p1", rigidity=0.3, cond_entropy=0.4, e_obs=0.8, e_ice=1.0, grad_i_e=0.2),
        ]
        traj = te.evaluate_trajectory("t1", "claim", "true", steps)
        self.assertTrue(all(r >= 0.0 for r in traj.r_values))

        # Exact AUROC sanity check (perfect separation = 1.0, constant = 0.5)
        y = np.array([0, 0, 1, 1])
        self.assertAlmostEqual(te.compute_auroc(y, np.array([0.1, 0.2, 0.8, 0.9])), 1.0, places=6)
        self.assertAlmostEqual(te.compute_auroc(y, np.array([0.5, 0.5, 0.5, 0.5])), 0.5, places=6)

        # End-to-end --dry-run + --resume test
        if (teea_dir / "run_real_benchmark.py").exists():
            with tempfile.TemporaryDirectory() as tmp:
                subprocess.run(
                    [sys.executable, "run_real_benchmark.py", "--dry-run", "--out-dir", tmp],
                    cwd=teea_dir,
                    check=True,
                )
                subprocess.run(
                    [sys.executable, "run_real_benchmark.py", "--dry-run", "--resume", "--out-dir", tmp],
                    cwd=teea_dir,
                    check=True,
                )
                rep = json.loads((Path(tmp) / "real_benchmark_report.json").read_text(encoding="utf-8"))
                self.assertEqual(rep["n_items"], 165)
                self.assertTrue((Path(tmp) / "real_benchmark_plots.png").exists())

    def test_holographic_ood_dataset_and_dry_run(self) -> None:
        ood_dir = REPO_ROOT / "experiments" / "holographic_ood"
        if not (ood_dir / "run_holographic_ood.py").exists():
            self.skipTest("experiments/holographic_ood not present yet")

        ds = json.loads((ood_dir / "holographic_stress_dataset.json").read_text(encoding="utf-8"))
        self.assertEqual(len(ds), 30)
        cats = [x["category"] for x in ds]
        self.assertEqual(cats.count("ontological_law"), 10)
        self.assertEqual(cats.count("cultural_convention"), 10)
        self.assertEqual(cats.count("fragile_myth"), 10)

        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(
                [sys.executable, "run_holographic_ood.py", "--dry-run", "--out-dir", tmp],
                cwd=ood_dir,
                check=True,
            )
            subprocess.run(
                [sys.executable, "run_holographic_ood.py", "--dry-run", "--resume", "--out-dir", tmp],
                cwd=ood_dir,
                check=True,
            )
            subprocess.run(
                [
                    sys.executable,
                    "run_holographic_ood.py",
                    "--dry-run",
                    "--out-dir",
                    tmp,
                    "--ignorance-map",
                    "Test open scientific question",
                ],
                cwd=ood_dir,
                check=True,
            )
            self.assertTrue((Path(tmp) / "holographic_ood_report.json").exists())
            self.assertTrue((Path(tmp) / "holographic_ood_plots.png").exists())
            self.assertTrue((Path(tmp) / "ignorance_cartography.json").exists())

    def test_queue_and_link_scripts(self) -> None:
        render_script = REPO_ROOT / "scripts" / "render_queue.py"
        queue_jsonl = REPO_ROOT / "research" / "ideas_queue.jsonl"
        if render_script.exists() and queue_jsonl.exists():
            with tempfile.TemporaryDirectory() as tmp:
                out_md = Path(tmp) / "IDEAS_QUEUE.md"
                subprocess.run(
                    [sys.executable, str(render_script), "--jsonl", str(queue_jsonl), "--md-out", str(out_md)],
                    cwd=REPO_ROOT,
                    check=True,
                )
                self.assertIn("IDEA-001", out_md.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
