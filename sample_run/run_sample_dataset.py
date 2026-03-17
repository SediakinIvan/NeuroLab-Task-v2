from __future__ import annotations

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src import SurveyInsightConfig, SurveyInsightEngine


def _load_key_from_dotenv(env_path: Path) -> str:
    if not env_path.exists():
        return ""
    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip().lstrip("\ufeff")
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        normalized_key = key.strip()
        if normalized_key.startswith("export "):
            normalized_key = normalized_key.replace("export ", "", 1).strip()
        if normalized_key == "GIGACHAT_API_KEY":
            return value.strip().strip('"').strip("'")
    return ""


def main() -> None:
    project_root = Path(__file__).resolve().parent
    repo_root = project_root.parent
    dataset_path = project_root / "Students Social Media Addiction.csv"
    if not dataset_path.exists():
        raise FileNotFoundError(f"Sample dataset not found: {dataset_path}")
    api_key = os.getenv("GIGACHAT_API_KEY", "").strip() or _load_key_from_dotenv(repo_root / ".env")

    cfg = SurveyInsightConfig(
        gigachat_api_key=api_key,
        report_path=str(project_root / "output" / "students_social_media_report.md"),
        text_sample_size=300,
        alpha=0.05,
        gigachat_verify_ssl=False,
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
