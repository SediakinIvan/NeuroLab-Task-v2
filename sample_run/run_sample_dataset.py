from __future__ import annotations

import os
from pathlib import Path

from src import SurveyInsightConfig, SurveyInsightEngine


def main() -> None:
    project_root = Path(__file__).resolve().parent
    dataset_path = project_root / "Students Social Media Addiction.csv"
    if not dataset_path.exists():
        raise FileNotFoundError(f"Sample dataset not found: {dataset_path}")

    cfg = SurveyInsightConfig(
        gigachat_api_key=os.getenv("GIGACHAT_API_KEY", ""),
        report_path=str(project_root / "output" / "students_social_media_report.md"),
        text_sample_size=300,
        alpha=0.05,
        verbose=True,
    )

    engine = SurveyInsightEngine(cfg)
    result = engine.run(str(dataset_path))

    print("Sample dataset inference completed.")
    print(f"Main report: {result['report_path']}")
    for key, path in result.get("artifacts", {}).items():
        print(f"{key}: {path}")


if __name__ == "__main__":
    main()
