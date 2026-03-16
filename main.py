from __future__ import annotations

import argparse
import os
from pathlib import Path

from src.survey_insight_engine import SurveyInsightConfig, SurveyInsightEngine


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Survey Trust Analyzer CLI")
    parser.add_argument("--data", required=True, help="Path to input CSV/XLSX dataset.")
    parser.add_argument(
        "--report-path",
        default="output/report.md",
        help="Path to report markdown output file.",
    )
    parser.add_argument(
        "--gigachat-api-key",
        default=os.getenv("GIGACHAT_API_KEY", ""),
        help="GigaChat API key. Defaults to env var GIGACHAT_API_KEY.",
    )
    parser.add_argument(
        "--text-sample-size",
        type=int,
        default=300,
        help="Max sampled free-text rows per text column.",
    )
    parser.add_argument(
        "--alpha",
        type=float,
        default=0.05,
        help="Statistical significance threshold.",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Disable progress logs.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    data_path = Path(args.data)
    if not data_path.exists():
        raise FileNotFoundError(f"Input dataset does not exist: {data_path}")

    cfg = SurveyInsightConfig(
        gigachat_api_key=args.gigachat_api_key,
        text_sample_size=args.text_sample_size,
        alpha=args.alpha,
        report_path=args.report_path,
        verbose=not args.quiet,
    )
    engine = SurveyInsightEngine(cfg)
    result = engine.run(str(data_path))

    print("Analysis completed.")
    print(f"Report: {result['report_path']}")
    artifacts = result.get("artifacts", {})
    for key, value in artifacts.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
