# Survey Trust Analyzer

Simple one-class project for survey analytics on mixed-type datasets
(numeric + categorical + Cyrillic free-text).

## Core class

- `SurveyInsightEngine` is the only orchestration class.
- One public method: `run(data_path: str) -> dict`.
- Internal private methods handle each pipeline step.

## Input contract

- `data_path`: path to CSV or XLSX file.
- Dataset shape expectation: around 5,000 rows x 174 columns (scalable to similar size).
- Columns may include:
  - numeric responses (scores, scales)
  - categorical responses
  - free-text responses in Cyrillic

## Config contract

Use `SurveyInsightConfig`:

- `gigachat_api_key` (optional): key for qualitative free-text analysis; if empty, text analysis is skipped
- `text_sample_size` (default `300`): sampled texts per free-text column
- `alpha` (default `0.05`): significance threshold for hypothesis tests
- `report_path` (default `output/report.md`): output report destination
- `gigachat_api_url` (default GigaChat chat completions endpoint)
- `gigachat_model` (default `GigaChat`)
- `gigachat_timeout_sec` (default `60`)
- `gigachat_max_retries` (default `3`)
- `verbose` (default `True`): enables progress logs

## Output contract

`run()` returns a dictionary with:

- `profile`: dataset profile summary
- `hypotheses`: tested hypotheses with statistical metadata
- `text_insights`: GigaChat qualitative outputs
- `conclusions`: synthesized, human-readable findings
- `report_path`: path to generated report artifact

## Planned report format

- Dataset profile and quality flags
- Top hypotheses with evidence and caveats
- Free-text themes and representative quotes
- Final conclusions and practical recommendations

## Minimal usage example

```python
from src.survey_insight_engine import SurveyInsightConfig, SurveyInsightEngine

cfg = SurveyInsightConfig(
    gigachat_api_key="YOUR_KEY_OR_EMPTY",
    text_sample_size=300,
    alpha=0.05,
    report_path="output/report.md",
)

engine = SurveyInsightEngine(cfg)
result = engine.run("data/survey.csv")
print(result["report_path"])
```

## CLI usage

Run full analysis from terminal:

```bash
python main.py --data "data/survey.csv" --report-path "output/report.md"
```

With GigaChat key from env:

```bash
set GIGACHAT_API_KEY=your_key_here
python main.py --data "data/survey.csv"
```
