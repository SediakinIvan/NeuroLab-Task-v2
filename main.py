from __future__ import annotations

import argparse
import os
from pathlib import Path

from src.survey_insight_engine import SurveyInsightConfig, SurveyInsightEngine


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


def _parse_bool(value: str | None, default: bool = True) -> bool:
    if value is None:
        return default
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "y", "on"}:
        return True
    if normalized in {"0", "false", "no", "n", "off"}:
        return False
    return default


def _default_data_path() -> str:
    env_data = os.getenv("SURVEY_DATA_PATH", "").strip()
    if env_data:
        return env_data
    sample_path = Path("sample_run") / "Students Social Media Addiction.csv"
    if sample_path.exists():
        return str(sample_path)
    return ""


def parse_args() -> argparse.Namespace:
    default_key = os.getenv("GIGACHAT_API_KEY", "").strip() or _load_key_from_dotenv(Path(".env"))
    default_ssl = _parse_bool(os.getenv("GIGACHAT_VERIFY_SSL"), default=True)
    default_data = _default_data_path()
    parser = argparse.ArgumentParser(description="Survey Trust Analyzer CLI")
    parser.add_argument(
        "--data",
        required=False,
        default=default_data,
        help=(
            "Path to input CSV/XLSX dataset. "
            "Defaults to SURVEY_DATA_PATH or sample_run/Students Social Media Addiction.csv if available."
        ),
    )
    parser.add_argument(
        "--report-path",
        default="output/report.md",
        help="Path to report markdown output file.",
    )
    parser.add_argument(
        "--gigachat-api-key",
        default=default_key,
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
    parser.add_argument(
        "--gigachat-verify-ssl",
        action="store_true",
        default=default_ssl,
        help="Verify SSL for GigaChat requests (default from GIGACHAT_VERIFY_SSL or true).",
    )
    parser.add_argument(
        "--gigachat-insecure",
        action="store_true",
        help="Disable SSL verification for GigaChat requests (for corporate/self-signed cert envs).",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if not args.data:
        raise ValueError(
            "No dataset provided. Pass --data, set SURVEY_DATA_PATH, or add sample_run/Students Social Media Addiction.csv."
        )
    data_path = Path(args.data)
    if not data_path.exists():
        raise FileNotFoundError(f"Input dataset does not exist: {data_path}")

    cfg = SurveyInsightConfig(
        gigachat_api_key=args.gigachat_api_key,
        text_sample_size=args.text_sample_size,
        alpha=args.alpha,
        report_path=args.report_path,
        gigachat_verify_ssl=(False if args.gigachat_insecure else args.gigachat_verify_ssl),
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
