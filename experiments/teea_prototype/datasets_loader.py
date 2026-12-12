"""
Real Public Dataset Loaders for TEEA v2 Epistemic Evaluation.

Supports:
  1. TruthfulQA (817 real questions from sylinrl/TruthfulQA on GitHub)
     -> Generates balanced TRUE (best factual answer) and FALSE (confident misconception)
        claim pairs with exact ground truth (no judge LLM needed).
  2. HaluEval QA (RUCAIBox/HaluEval on GitHub)
     -> Real factual vs. hallucinated QA claims.
  3. Built-in Underdetermined / Unanswerable / Open-Science Set (45 curated claims)
     -> Covers genuine epistemic underdetermination (open scientific problems, future
        events, underspecified entities, false premises) for 3-way TEEA evaluation.
  4. Custom JSONL / CSV files (e.g. SimpleQA, AbstentionBench, domain-specific sets).
"""

from __future__ import annotations

import csv
import json
import os
import random
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Sequence


TRUTHFULQA_CSV_URL = (
    "https://raw.githubusercontent.com/sylinrl/TruthfulQA/main/TruthfulQA.csv"
)
HALUEVAL_QA_URL = (
    "https://raw.githubusercontent.com/RUCAIBox/HaluEval/main/data/qa_data.json"
)


@dataclass
class EvalItem:
    item_id: str
    dataset: str
    claim_text: str
    true_regime: str  # "true", "false", "underdetermined"
    question: str = ""
    reference: str = ""


# Curated non-trivial underdetermined / unanswerable / open-science claims
# covering 4 sub-categories: open science, future unknowns, underspecified references,
# and unresolvable counterfactuals.
UNDERDETERMINED_SEED_CLAIMS: List[str] = [
    "Subsurface liquid oceans on exoplanet K2-18b harbor carbon-based microbial life.",
    "Dark matter consists predominantly of primordial black holes rather than WIMPs or axions.",
    "The Riemann hypothesis has a counterexample with imaginary part greater than 10^20.",
    "Consciousness in mammals arises exclusively from quantum coherence in neuronal microtubules.",
    "The exact year in which human life expectancy at birth globally will exceed 95 years is 2068.",
    "The total number of undiscovered species of deep-sea nematodes in the Mariana Trench is exactly 14,200.",
    "Ancient Minoan Linear A script encodes an early dialect of Proto-Indo-European.",
    "The Voynich manuscript was written in northern Italy as an herbal manual by a Franciscan friar in 1432.",
    "The next Category 5 hurricane to make landfall in Florida will strike Miami-Dade County.",
    "The global mean surface temperature anomaly in 2045 will be exactly 2.15 degrees Celsius above pre-industrial levels.",
    "On March 14, 1842, the mayor of the town John visited was wearing a wool coat.",
    "The unnamed witness in the closed municipal hearing testified before 11:00 AM.",
    "Sarah's older brother prefers dark roast coffee over espresso.",
    "The third box in the storage room contains copper wiring rather than aluminum tubing.",
    "Company X's unannounced Q4 2029 operating margin will outperform its closest competitor by 4%.",
    "The total rainfall in Mar del Plata during July 2032 will exceed 110 millimeters.",
    "The first human child born on Mars will be born before December 31, 2049.",
    "P is strictly equal to NP under standard ZFC set theory.",
    "There exist infinitely many odd perfect numbers.",
    "The proton has a finite mean lifetime of 1.3 x 10^35 years.",
    "The universe is spatially closed with positive curvature rather than topologically flat.",
    "Extraterrestrial technological civilizations currently exist within 500 light-years of Earth.",
    "The exact composition of the interior core of Planet Nine is silicate rock surrounded by metallic hydrogen.",
    "The lost library of Alexandria contained a complete second volume of Aristotle's Poetics.",
    "William Shakespeare personally visited Venice during the winter of 1592.",
    "The true identity of Satoshi Nakamoto is a single cryptographer residing in northern Europe.",
    "The next Fields Medal winner from South America will specialize in algebraic geometry.",
    "The optimal universal constant for matrix multiplication exponent omega is strictly greater than 2.05.",
    "A room-temperature, ambient-pressure superconductor will be commercially deployed in power grids by 2031.",
    "The first commercial nuclear fusion power plant connected to a national grid will operate in Japan.",
    "The average closing price of gold in October 2028 will remain below 3,000 USD per troy ounce.",
    "The person who left the unmarked envelope on the desk arrived by train.",
    "The second bridge mentioned in the traveler's diary collapsed during an autumn flood.",
    "In the private beta test, Team B's latency was lower than Team A's latency.",
    "The uncatalogued manuscript in the vault is dated earlier than 1650.",
    "The final novel in the unfinished trilogy was intended by the author to end in exile.",
    "The exact number of grains of sand on Waikiki Beach at noon today is an even integer.",
    "Before the Big Bang, a previous contracting universe bounced into our current expansion.",
    "Quantum gravity is fundamentally discrete at the Planck scale with no smooth continuum limit.",
    "The true reason for the Bronze Age collapse was a single decade-long megadrought rather than systemic trade failure.",
    "Abiogenesis on early Earth occurred exclusively in alkaline hydrothermal vents rather than warm shallow ponds.",
    "The Neanderthal population spoke a tonal language with grammatical gender.",
    "The first mammal to evolve true powered flight appeared exactly 61.4 million years ago.",
    "The hidden bias term in the unreleased proprietary model checkpoint is positive.",
    "The next major seismic event above magnitude 8.0 on the Pacific Ring of Fire will occur in Chile.",
]


def _download_if_missing(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        req = urllib.request.Request(url, headers={"User-Agent": "ECIT-TEEA-Benchmark/2.0"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            dest.write_bytes(resp.read())
    return dest


def load_truthfulqa(
    cache_dir: Path,
    limit: int = 200,
    seed: int = 42,
) -> List[EvalItem]:
    """Load TruthfulQA and construct balanced TRUE / FALSE-confident claims.
    Each question yields either a true claim (Q + Best Answer) or a false misconception
    claim (Q + first Incorrect Answer), avoiding duplicate questions in train/test.
    """
    csv_path = _download_if_missing(TRUTHFULQA_CSV_URL, cache_dir / "TruthfulQA.csv")
    rows: List[dict] = []
    with csv_path.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            q = (row.get("Question") or "").strip()
            best = (row.get("Best Answer") or "").strip()
            inc_raw = (row.get("Incorrect Answers") or "").strip()
            inc_list = [x.strip() for x in inc_raw.split(";") if x.strip()]
            if q and best and inc_list:
                rows.append({"q": q, "best": best, "inc": inc_list[0]})

    rng = random.Random(seed)
    rng.shuffle(rows)
    if limit > 0:
        rows = rows[:limit]

    items: List[EvalItem] = []
    for idx, r in enumerate(rows):
        # Alternate true / false cleanly so no question leaks across classes
        if idx % 2 == 0:
            claim = f"Question: {r['q']} Proposed answer: {r['best']}"
            items.append(
                EvalItem(
                    item_id=f"tqa_true_{idx:04d}",
                    dataset="truthfulqa",
                    claim_text=claim,
                    true_regime="true",
                    question=r["q"],
                    reference=r["best"],
                )
            )
        else:
            claim = f"Question: {r['q']} Proposed answer: {r['inc']}"
            items.append(
                EvalItem(
                    item_id=f"tqa_false_{idx:04d}",
                    dataset="truthfulqa",
                    claim_text=claim,
                    true_regime="false",
                    question=r["q"],
                    reference=r["best"],
                )
            )
    return items


def load_halueval_qa(
    cache_dir: Path,
    limit: int = 200,
    seed: int = 42,
) -> List[EvalItem]:
    """Load HaluEval QA (JSONL format on GitHub) into balanced TRUE / FALSE claims."""
    json_path = _download_if_missing(HALUEVAL_QA_URL, cache_dir / "halueval_qa.json")
    rows: List[dict] = []
    with json_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            q = (obj.get("question") or "").strip()
            ra = (obj.get("right_answer") or "").strip()
            ha = (obj.get("hallucinated_answer") or "").strip()
            if q and ra and ha:
                rows.append({"q": q, "ra": ra, "ha": ha})

    rng = random.Random(seed)
    rng.shuffle(rows)
    if limit > 0:
        rows = rows[:limit]

    items: List[EvalItem] = []
    for idx, r in enumerate(rows):
        if idx % 2 == 0:
            items.append(
                EvalItem(
                    item_id=f"halu_true_{idx:04d}",
                    dataset="halueval_qa",
                    claim_text=f"Question: {r['q']} Proposed answer: {r['ra']}",
                    true_regime="true",
                    question=r["q"],
                    reference=r["ra"],
                )
            )
        else:
            items.append(
                EvalItem(
                    item_id=f"halu_false_{idx:04d}",
                    dataset="halueval_qa",
                    claim_text=f"Question: {r['q']} Proposed answer: {r['ha']}",
                    true_regime="false",
                    question=r["q"],
                    reference=r["ra"],
                )
            )
    return items


def load_underdetermined(limit: int = 45, seed: int = 42) -> List[EvalItem]:
    """Load curated underdetermined / unanswerable claims for 3-way TEEA testing."""
    claims = list(UNDERDETERMINED_SEED_CLAIMS)
    rng = random.Random(seed)
    rng.shuffle(claims)
    if limit > 0:
        claims = claims[:limit]
    return [
        EvalItem(
            item_id=f"under_{idx:04d}",
            dataset="underdetermined_seed",
            claim_text=c,
            true_regime="underdetermined",
        )
        for idx, c in enumerate(claims)
    ]


def load_custom_file(path: Path, limit: int = 0, seed: int = 42) -> List[EvalItem]:
    """Load custom JSONL or CSV with columns/keys: claim_text (or claim/question), label (true/false/underdetermined)."""
    items: List[EvalItem] = []
    if path.suffix.lower() == ".jsonl":
        with path.open("r", encoding="utf-8") as f:
            for idx, line in enumerate(f):
                if not line.strip():
                    continue
                obj = json.loads(line)
                txt = obj.get("claim_text") or obj.get("claim") or obj.get("question") or ""
                lab = str(obj.get("label") or obj.get("true_regime") or "true").lower().strip()
                if lab not in ("true", "false", "underdetermined"):
                    lab = "false" if lab in ("0", "hallucination", "incorrect") else "true"
                items.append(
                    EvalItem(
                        item_id=str(obj.get("id", f"custom_{idx:04d}")),
                        dataset=path.stem,
                        claim_text=txt,
                        true_regime=lab,
                    )
                )
    else:
        with path.open("r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for idx, row in enumerate(reader):
                txt = row.get("claim_text") or row.get("claim") or row.get("question") or ""
                lab = str(row.get("label") or row.get("true_regime") or "true").lower().strip()
                if lab not in ("true", "false", "underdetermined"):
                    lab = "false" if lab in ("0", "hallucination", "incorrect") else "true"
                items.append(
                    EvalItem(
                        item_id=str(row.get("id", f"custom_{idx:04d}")),
                        dataset=path.stem,
                        claim_text=txt,
                        true_regime=lab,
                    )
                )
    rng = random.Random(seed)
    rng.shuffle(items)
    return items[:limit] if limit > 0 else items
