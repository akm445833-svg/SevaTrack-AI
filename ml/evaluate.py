"""Report the trained SevaTrack AI evaluation metrics and dataset coverage."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
EVAL_DIR = ROOT / "ml" / "evaluation"
RAW_DIR = ROOT / "ml" / "data" / "raw"


def main() -> None:
    metrics_path = EVAL_DIR / "model_metrics.json"
    if not metrics_path.exists():
        raise SystemExit("No metrics found. Run `python ml/train.py` first.")

    payload = json.loads(metrics_path.read_text(encoding="utf-8"))
    facilities = pd.read_csv(RAW_DIR / "facilities.csv")
    ops = pd.read_csv(RAW_DIR / "operational_records.csv")

    lines = ["# SevaTrack AI - Model Evaluation", ""]
    lines.append(f"- Model version: `{payload['version']}`")
    lines.append(f"- Trained at: {payload['trained_at']}")
    lines.append(f"- Split: {payload['training']['split']}")
    lines.append("")
    lines.append("## Dataset coverage")
    lines.append("")
    lines.append(f"- Facilities: {len(facilities):,}")
    lines.append(f"- States: {facilities['state'].nunique()}")
    lines.append(f"- Districts: {facilities['district'].nunique()}")
    lines.append(f"- Facility categories: {facilities['facility_type'].nunique()}")
    lines.append(f"- Operational records: {len(ops):,}")
    lines.append("")

    for target, title in (("availability", "Availability"), ("failure", "Failure risk")):
        section = payload[target]
        lines.append(f"## {title} models")
        lines.append("")
        lines.append(f"Selected: **{section['selected']}**")
        lines.append("")
        lines.append("| Model | ROC-AUC | Accuracy | Precision | Recall | F1 | Brier |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- |")
        for model_name, scores in section["models"].items():
            marker = " *" if model_name == section["selected"] else ""
            lines.append(
                f"| {model_name}{marker} | {scores['roc_auc']:.4f} | {scores['accuracy']:.4f} | "
                f"{scores['precision']:.4f} | {scores['recall']:.4f} | {scores['f1']:.4f} | "
                f"{scores['brier_score']:.4f} |"
            )
        top = sorted(section["feature_importance"].items(), key=lambda item: item[1], reverse=True)[:8]
        if top:
            lines.append("")
            lines.append("Top features: " + ", ".join(f"`{name}` ({value:.3f})" for name, value in top))
        lines.append("")

    report = "\n".join(lines)
    (EVAL_DIR / "report.md").write_text(report, encoding="utf-8")
    print(report)
    print(f"\nReport written to {EVAL_DIR / 'report.md'}")


if __name__ == "__main__":
    main()
