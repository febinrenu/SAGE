"""Does the confidence signal predict correctness? Fit on dev, judge on test.

Everything here is plain NumPy: a logistic calibrator, expected calibration error, the Brier
score, AUROC and a reliability diagram rendered as SVG. The calibrator is fitted on rows from
the dev split only; the numbers that are reported come from the test split, which it never saw.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray

Row = Mapping[str, Any]
BINS = 10
MIN_FIT_ROWS = 20


@dataclass(frozen=True)
class Calibrator:
    """Logistic regression over named features, with its own standardisation."""

    features: tuple[str, ...]
    mean: tuple[float, ...]
    scale: tuple[float, ...]
    weights: tuple[float, ...]
    bias: float

    def predict(self, rows: Sequence[Row]) -> NDArray[np.float64]:
        matrix = _matrix(rows, self.features)
        z = (matrix - np.array(self.mean)) / np.array(self.scale)
        return _sigmoid(z @ np.array(self.weights) + self.bias)

    def to_json(self) -> dict[str, Any]:
        return {
            "features": list(self.features),
            "mean": list(self.mean),
            "scale": list(self.scale),
            "weights": list(self.weights),
            "bias": self.bias,
        }


def _sigmoid(z: NDArray[np.float64]) -> NDArray[np.float64]:
    out: NDArray[np.float64] = 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))
    return out


def feature_names(rows: Sequence[Row]) -> tuple[str, ...]:
    """``score`` plus every numeric factor the answering pipeline reported, in a stable order."""
    names: set[str] = set()
    for row in rows:
        names.update((row.get("confidence") or {}).get("factors", {}))
    return ("score", *sorted(names))


def _matrix(rows: Sequence[Row], features: Sequence[str]) -> NDArray[np.float64]:
    out = np.zeros((len(rows), len(features)))
    for i, row in enumerate(rows):
        conf = row.get("confidence") or {}
        for j, name in enumerate(features):
            value = conf.get("score") if name == "score" else (conf.get("factors") or {}).get(name)
            out[i, j] = float(value) if value is not None else 0.0
    return out


def usable(rows: Sequence[Row]) -> list[Row]:
    """Rows with a confidence signal and a scored outcome (failed calls are excluded)."""
    return [r for r in rows if r.get("confidence") and not r["scores"].get("error")]


def fit(
    rows: Sequence[Row],
    *,
    l2: float = 1.0,
    iterations: int = 200,
    features: Sequence[str] | None = None,
) -> Calibrator | None:
    """Fit a logistic calibrator. Returns None when there is too little signal to fit.

    Needs enough rows and both outcomes present; otherwise any fit would be noise. With
    ``features=("score",)`` it is Platt scaling of the raw score alone.
    """
    rows = usable(rows)
    y = np.array([1.0 if r["scores"]["correct"] else 0.0 for r in rows])
    if len(rows) < MIN_FIT_ROWS or y.min() == y.max():
        return None
    features = tuple(features) if features is not None else feature_names(rows)
    matrix = _matrix(rows, features)
    mean = matrix.mean(axis=0)
    scale = matrix.std(axis=0)
    scale[scale == 0] = 1.0
    z = (matrix - mean) / scale
    w = np.zeros(z.shape[1])
    b = 0.0
    for _ in range(iterations):  # Newton-Raphson with an L2 penalty on the weights
        p = _sigmoid(z @ w + b)
        grad_w = z.T @ (p - y) / len(y) + l2 * w / len(y)
        grad_b = float((p - y).mean())
        weight = p * (1 - p) + 1e-9
        hess_w = (z.T * weight) @ z / len(y) + l2 * np.eye(z.shape[1]) / len(y)
        hess_wb = (z.T @ weight) / len(y)
        hess_b = float(weight.mean())
        full = np.block([[hess_w, hess_wb[:, None]], [hess_wb[None, :], np.array([[hess_b]])]])
        step = np.linalg.solve(full, np.append(grad_w, grad_b))
        w -= step[:-1]
        b -= float(step[-1])
        if float(np.abs(step).max()) < 1e-8:
            break
    return Calibrator(
        features, tuple(map(float, mean)), tuple(map(float, scale)), tuple(map(float, w)), b
    )


def brier(p: NDArray[np.float64], y: NDArray[np.float64]) -> float:
    return float(np.mean((p - y) ** 2))


def auroc(p: NDArray[np.float64], y: NDArray[np.float64]) -> float | None:
    """Probability that a correct row scores above an incorrect one (ties count half)."""
    positives, negatives = p[y == 1], p[y == 0]
    if len(positives) == 0 or len(negatives) == 0:
        return None
    greater = (positives[:, None] > negatives[None, :]).sum()
    ties = (positives[:, None] == negatives[None, :]).sum()
    return float((greater + 0.5 * ties) / (len(positives) * len(negatives)))


def reliability_bins(
    p: NDArray[np.float64], y: NDArray[np.float64], bins: int = BINS
) -> list[dict[str, float]]:
    edges = np.linspace(0.0, 1.0, bins + 1)
    out: list[dict[str, float]] = []
    for low, high in itertools.pairwise(edges):
        last = high == 1.0
        mask = (p >= low) & ((p <= high) if last else (p < high))
        if mask.any():
            out.append(
                {
                    "low": float(low),
                    "high": float(high),
                    "count": float(mask.sum()),
                    "confidence": float(p[mask].mean()),
                    "accuracy": float(y[mask].mean()),
                }
            )
    return out


def ece(p: NDArray[np.float64], y: NDArray[np.float64], bins: int = BINS) -> float:
    total = len(p)
    return float(
        sum(
            b["count"] / total * abs(b["accuracy"] - b["confidence"])
            for b in reliability_bins(p, y, bins)
        )
    )


def evaluate(p: NDArray[np.float64], y: NDArray[np.float64]) -> dict[str, Any]:
    return {
        "rows": len(p),
        "base_rate": float(y.mean()) if len(y) else None,
        "ece": ece(p, y) if len(p) else None,
        "brier": brier(p, y) if len(p) else None,
        "auroc": auroc(p, y),
        "bins": reliability_bins(p, y) if len(p) else [],
    }


def _outcomes(rows: Sequence[Row]) -> NDArray[np.float64]:
    return np.array([1.0 if r["scores"]["correct"] else 0.0 for r in rows])


def _raw(rows: Sequence[Row]) -> NDArray[np.float64]:
    return np.array([float(r["confidence"]["score"]) for r in rows])


# The candidate mappings from the pipeline's signal to a probability. Which one is used is decided
# on the dev split alone, by cross-validation, so the test split still judges a choice it never saw.
METHODS: dict[str, str] = {
    "raw": "the raw score, unchanged",
    "score": "Platt scaling of the raw score",
    "factors": "logistic regression over the score and every reported factor",
}
CV_FOLDS = 5


def _fit_method(method: str, rows: Sequence[Row]) -> Calibrator | None:
    return fit(rows, features=("score",) if method == "score" else None)


def cross_validated_brier(dev: Sequence[Row], method: str) -> float | None:
    """Brier score of ``method`` on dev, each question predicted by a fit that never saw it.

    Folds are drawn by question id, so repeated runs of one question never sit on both sides.
    """
    ids = sorted({str(r.get("id")) for r in dev})
    if len(ids) < CV_FOLDS:
        return None
    predictions: list[NDArray[np.float64]] = []
    outcomes: list[NDArray[np.float64]] = []
    for k in range(CV_FOLDS):
        held_ids = set(ids[k::CV_FOLDS])
        held = [r for r in dev if str(r.get("id")) in held_ids]
        train = [r for r in dev if str(r.get("id")) not in held_ids]
        if method == "raw":
            predictions.append(_raw(held))
        else:
            calibrator = _fit_method(method, train)
            if calibrator is None:
                return None
            predictions.append(calibrator.predict(held))
        outcomes.append(_outcomes(held))
    return brier(np.concatenate(predictions), np.concatenate(outcomes))


def analyse(rows: Sequence[Row]) -> dict[str, Any]:
    """Choose a calibration method on dev rows, report raw and calibrated quality on test rows."""
    dev = usable([r for r in rows if r["split"] == "dev"])
    test = usable([r for r in rows if r["split"] == "test"])
    result: dict[str, Any] = {
        "dev_rows": len(dev),
        "test_rows": len(test),
        "calibrator": None,
        "method": None,
        "candidates": {},
        "raw": None,
        "calibrated": None,
        "verdict": "",
    }
    if test:
        result["raw"] = evaluate(_raw(test), _outcomes(test))
    if fit(dev) is None:
        result["verdict"] = (
            "Not enough dev rows with both correct and incorrect outcomes to fit a calibrator."
        )
        return result
    scores = {m: cross_validated_brier(dev, m) for m in METHODS}
    result["candidates"] = {
        m: {
            "description": METHODS[m],
            "dev_cv_brier": scores[m],
            "test": None,
        }
        for m in METHODS
    }
    viable = {m: s for m, s in scores.items() if s is not None}
    # Ties go to the simpler method (dict order: raw, score, factors).
    method = min(viable, key=lambda m: (round(viable[m], 4), list(METHODS).index(m)))
    result["method"] = method
    calibrators = {m: _fit_method(m, dev) for m in METHODS if m != "raw"}
    chosen = calibrators.get(method)
    result["calibrator"] = chosen.to_json() if chosen is not None else None
    if test:
        outcomes = _outcomes(test)
        for m in METHODS:
            c = calibrators.get(m)
            p = _raw(test) if m == "raw" else (c.predict(test) if c is not None else None)
            if p is not None:
                result["candidates"][m]["test"] = {
                    k: v for k, v in evaluate(p, outcomes).items() if k != "bins"
                }
        p = chosen.predict(test) if chosen is not None else _raw(test)
        result["calibrated"] = evaluate(p, outcomes)
    result["verdict"] = verdict(result)
    return result


def verdict(result: Mapping[str, Any]) -> str:
    """A plain statement of whether the signal predicts correctness, with the evidence."""
    scored = result.get("calibrated") or result.get("raw")
    if not scored or scored["auroc"] is None:
        return "The test split has no rows of both outcomes, so the signal cannot be judged."
    auc = scored["auroc"]
    if auc >= 0.8:
        strength = "predicts correctness well"
    elif auc >= 0.65:
        strength = "predicts correctness modestly"
    else:
        strength = "is a weak predictor of correctness and should not be relied on"
    method = result.get("method")
    using = f" Calibration used: {METHODS[method]}, chosen on dev." if method in METHODS else ""
    return (
        f"On {scored['rows']} held-out rows the confidence signal {strength} "
        f"(AUROC {auc:.2f}, ECE {scored['ece']:.3f}, Brier {scored['brier']:.3f}; "
        f"base accuracy {scored['base_rate']:.0%}).{using}"
    )


# --------------------------------------------------------------------------- rendering


def diagram_svg(bins: Sequence[Mapping[str, float]], title: str = "Reliability") -> str:
    """A reliability diagram: bin confidence against observed accuracy, diagonal = perfect."""
    size, pad = 360, 40
    inner = size - 2 * pad

    def x(v: float) -> float:
        return pad + v * inner

    def y(v: float) -> float:
        return size - pad - v * inner

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 {size} {size}" role="img" aria-label="{title}">',
        f'<rect width="{size}" height="{size}" fill="white"/>',
        f'<rect x="{pad}" y="{pad}" width="{inner}" height="{inner}" fill="none" stroke="#999"/>',
        f'<line x1="{x(0)}" y1="{y(0)}" x2="{x(1)}" y2="{y(1)}" stroke="#999" '
        'stroke-dasharray="4 3"/>',
    ]
    for b in bins:
        width = max(2.0, inner / BINS - 4)
        centre = x(b["confidence"])
        top = y(b["accuracy"])
        parts.append(
            f'<rect x="{centre - width / 2:.1f}" y="{top:.1f}" width="{width:.1f}" '
            f'height="{y(0) - top:.1f}" fill="#4a7bd0" opacity="0.8">'
            f"<title>n={int(b['count'])} confidence={b['confidence']:.2f} "
            f"accuracy={b['accuracy']:.2f}</title></rect>"
        )
    parts += [
        f'<text x="{size / 2}" y="{size - 8}" font-size="12" text-anchor="middle" '
        'fill="#333">mean confidence</text>',
        f'<text x="12" y="{size / 2}" font-size="12" text-anchor="middle" fill="#333" '
        f'transform="rotate(-90 12 {size / 2})">accuracy</text>',
        f'<text x="{size / 2}" y="20" font-size="13" text-anchor="middle" fill="#111">'
        f"{title}</text>",
        "</svg>",
    ]
    return "\n".join(parts)


def _fmt(value: float | None, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}f}"


def render(result: Mapping[str, Any], diagram_name: str | None = None) -> str:
    lines = [
        "# Confidence calibration",
        "",
        f"Fitted on {result['dev_rows']} dev rows; judged on {result['test_rows']} test rows "
        "that the calibrator never saw.",
        "",
        f"**{result['verdict']}**",
        "",
        "| Signal | ECE | Brier | AUROC |",
        "|---|---|---|---|",
    ]
    for label, key in (("Raw confidence score", "raw"), ("Calibrated", "calibrated")):
        scored = result.get(key)
        if scored:
            lines.append(
                f"| {label} | {_fmt(scored['ece'])} | {_fmt(scored['brier'])} | "
                f"{_fmt(scored['auroc'], 2)} |"
            )
    lines += [
        "",
        "ECE is the average gap between stated confidence and observed accuracy, weighted by bin "
        "size (lower is better). Brier is the mean squared error of the probability (lower is "
        "better). AUROC is the chance that a correct answer outranks an incorrect one "
        "(0.5 is chance, 1.0 is perfect).",
        "",
    ]
    candidates = result.get("candidates") or {}
    if candidates:
        lines += [
            "Every method considered. The one used is chosen by its cross-validated Brier score "
            "on dev (folds by question); the test columns are shown only to report it.",
            "",
            "| Method | Dev CV Brier | Test ECE | Test Brier | Test AUROC |",
            "|---|---|---|---|---|",
        ]
        for name, c in candidates.items():
            t = c.get("test") or {}
            mark = " (used)" if name == result.get("method") else ""
            lines.append(
                f"| {c['description']}{mark} | {_fmt(c.get('dev_cv_brier'))} | "
                f"{_fmt(t.get('ece'))} | {_fmt(t.get('brier'))} | {_fmt(t.get('auroc'), 2)} |"
            )
        lines.append("")
    if diagram_name:
        lines += [f"![Reliability diagram]({diagram_name})", ""]
    chosen = result.get("calibrated") or result.get("raw")
    if chosen:
        lines += ["| Bin | Rows | Mean confidence | Accuracy |", "|---|---|---|---|"]
        lines += [
            f"| {b['low']:.1f}-{b['high']:.1f} | {int(b['count'])} | "
            f"{b['confidence']:.2f} | {b['accuracy']:.2f} |"
            for b in chosen["bins"]
        ]
        lines.append("")
    return "\n".join(lines)


def is_finite(value: float | None) -> bool:
    return value is not None and math.isfinite(value)
