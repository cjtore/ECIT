"""
ECIT Multi-Agent Physics Stress Batch — Harness Común y Contrato de Salida.

Separa estrictamente tres estados posibles para cada experimento:
  - PASS      : El código ejecutó sin errores y la predicción ECIT cumplió los criterios.
  - FALSIFIED : El código ejecutó correctamente pero ECIT falló en el sistema físico
                (señal científica valiosa para corregir o acotar la teoría).
  - ERROR     : Fallo técnico (excepción, NaN/Inf, timeout o violación de contrato).
"""

from __future__ import annotations

import json
import math
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict

VALID_STATUSES = ("PASS", "FALSIFIED", "ERROR")


def _has_non_finite(obj: Any) -> bool:
    if isinstance(obj, float):
        return not math.isfinite(obj)
    if isinstance(obj, dict):
        return any(_has_non_finite(v) for v in obj.values())
    if isinstance(obj, (list, tuple)):
        return any(_has_non_finite(v) for v in obj)
    return False


def run_standardized_experiment(
    experiment_id: str,
    title: str,
    ecit_mechanism: str,
    hypothesis: str,
    falsification_criterion: str,
    fn: Callable[[], Dict[str, Any]],
    out_dir: Path,
    seed: int = 42,
    agent_source: str = "ecit-ci-batch",
) -> Dict[str, Any]:
    """Ejecuta un experimento físico con captura total de errores y escribe JSON estándar."""
    t0 = time.perf_counter()
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{experiment_id}.json"

    try:
        res = fn()
        status = str(res.get("status", "ERROR"))
        if status not in VALID_STATUSES:
            raise ValueError(f"Estado inválido devuelto por el experimento: {status!r}")
        metrics = res.get("metrics", {})
        if _has_non_finite(metrics):
            status = "ERROR"
            summary = "Se detectaron valores NaN o Inf en las métricas numéricas."
            tb = "Non-finite metric detected during contract validation."
        else:
            summary = str(res.get("summary", ""))
            tb = ""
        payload: Dict[str, Any] = {
            "schema_version": "1.0",
            "experiment_id": experiment_id,
            "title": title,
            "ecit_mechanism": ecit_mechanism,
            "hypothesis": hypothesis,
            "falsification_criterion": falsification_criterion,
            "status": status,
            "summary": summary,
            "metrics": metrics,
            "failure_mode": res.get("failure_mode", "" if status == "PASS" else summary),
            "seed": seed,
            "agent_source": agent_source,
            "timestamp_utc": timestamp,
            "elapsed_seconds": round(time.perf_counter() - t0, 3),
            "traceback": tb,
        }
    except Exception as exc:
        payload = {
            "schema_version": "1.0",
            "experiment_id": experiment_id,
            "title": title,
            "ecit_mechanism": ecit_mechanism,
            "hypothesis": hypothesis,
            "falsification_criterion": falsification_criterion,
            "status": "ERROR",
            "summary": f"{type(exc).__name__}: {exc}",
            "metrics": {},
            "failure_mode": f"Excepción en tiempo de ejecución: {type(exc).__name__}",
            "seed": seed,
            "agent_source": agent_source,
            "timestamp_utc": timestamp,
            "elapsed_seconds": round(time.perf_counter() - t0, 3),
            "traceback": traceback.format_exc(),
        }

    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[{experiment_id}] status={payload['status']} ({payload['elapsed_seconds']}s) -> {out_path}")
    print(f"  summary: {payload['summary']}")
    return payload
