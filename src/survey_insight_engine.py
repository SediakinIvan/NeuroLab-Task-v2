from __future__ import annotations

import json
import logging
import re
import time
import uuid
from html import escape
from itertools import combinations
from math import sqrt
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd
import requests
import urllib3
try:
    from scipy import stats as scipy_stats
except ImportError:  # pragma: no cover - environment dependent
    scipy_stats = None


@dataclass
class SurveyInsightConfig:
    """
    Minimum configuration for the one-class survey insight pipeline.
    """

    gigachat_api_key: str = ""
    text_sample_size: int = 300
    alpha: float = 0.05
    report_path: str = "output/report.md"
    gigachat_api_url: str = "https://gigachat.devices.sberbank.ru/api/v1/chat/completions"
    gigachat_auth_url: str = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
    gigachat_scope: str = "GIGACHAT_API_PERS"
    gigachat_model: str = "GigaChat"
    gigachat_timeout_sec: int = 60
    gigachat_max_retries: int = 3
    gigachat_verify_ssl: bool = True
    verbose: bool = True

    def validate(self) -> None:
        if self.text_sample_size <= 0:
            raise ValueError("text_sample_size must be > 0.")
        if not (0 < self.alpha < 1):
            raise ValueError("alpha must be in (0, 1).")
        if self.gigachat_timeout_sec <= 0:
            raise ValueError("gigachat_timeout_sec must be > 0.")
        if self.gigachat_max_retries <= 0:
            raise ValueError("gigachat_max_retries must be > 0.")


class SurveyInsightEngine:
    """
    A single-class engine for mixed survey analytics:
    numeric/categorical testing + free-text interpretation via GigaChat.
    """

    def __init__(self, config: SurveyInsightConfig):
        self.config = config
        self.config.validate()
        self._load_meta: dict[str, Any] = {}
        self._artifact_paths: dict[str, str] = {}
        self._gigachat_access_token: str | None = None
        self._gigachat_token_expires_at: float = 0.0
        self.logger = logging.getLogger(self.__class__.__name__)
        self.logger.setLevel(logging.INFO)
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
            self.logger.addHandler(handler)
        self.logger.propagate = False
        if not self.config.gigachat_verify_ssl:
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

    def run(self, data_path: str) -> dict[str, Any]:
        """
        Full pipeline contract:
        1) load and profile data
        2) generate and test hypotheses
        3) analyze free-text with GigaChat
        4) synthesize conclusions
        5) render final report
        """
        self._log(f"Pipeline started for: {data_path}")
        dataset = self._load_data(data_path)
        self._log("Step 1/5 complete: dataset loaded.")
        profile = self._profile_columns(dataset)
        self._log("Step 2/5 complete: profile built.")
        hypotheses = self._build_hypotheses(dataset, profile)
        self._log(f"Hypothesis candidates generated: {len(hypotheses)}")
        tested_hypotheses = [self._test_hypothesis(dataset, h) for h in hypotheses]
        self._log("Step 3/5 complete: hypotheses tested.")
        text_insights = self._analyze_text_with_gigachat(dataset, profile)
        self._log("Step 4/5 complete: free-text analysis completed.")
        conclusions = self._synthesize_conclusions(
            profile=profile,
            tested_hypotheses=tested_hypotheses,
            text_insights=text_insights,
        )
        report_path = self._render_report(
            profile=profile,
            tested_hypotheses=tested_hypotheses,
            text_insights=text_insights,
            conclusions=conclusions,
        )
        self._log(f"Step 5/5 complete: artifacts written to {report_path}")
        return {
            "profile": profile,
            "hypotheses": tested_hypotheses,
            "text_insights": text_insights,
            "conclusions": conclusions,
            "report_path": str(report_path),
            "artifacts": self._artifact_paths,
        }

    # ---- Internal pipeline methods (Phase 2+) ----
    def _load_data(self, data_path: str) -> pd.DataFrame:
        path = Path(data_path)
        if not path.exists():
            raise FileNotFoundError(f"Dataset path does not exist: {path}")

        suffix = path.suffix.lower()
        if suffix == ".csv":
            dataset = self._read_csv_with_fallback(path)
        elif suffix in {".xlsx", ".xls"}:
            dataset = pd.read_excel(path)
            self._load_meta = {"source_type": "excel", "encoding": None}
        else:
            raise ValueError("Unsupported file type. Use CSV or XLSX/XLS.")

        dataset = self._normalize_column_names(dataset)
        if dataset.empty:
            raise ValueError("Loaded dataset is empty.")
        self._log(f"Loaded dataset with shape {dataset.shape}.")
        return dataset

    def _profile_columns(self, dataset: pd.DataFrame) -> dict[str, Any]:
        numeric_cols: list[str] = []
        categorical_cols: list[str] = []
        free_text_cols: list[str] = []

        for col in dataset.columns:
            if self._is_numeric_column(dataset[col]):
                numeric_cols.append(col)
                continue

            if self._is_free_text_column(dataset[col]):
                free_text_cols.append(col)
            else:
                categorical_cols.append(col)

        quality_checks = self._build_quality_checks(dataset)
        missing_pct_by_col = (
            dataset.isna().mean().mul(100).sort_values(ascending=False).round(2).to_dict()
        )

        profile = {
            "shape": {"rows": int(dataset.shape[0]), "columns": int(dataset.shape[1])},
            "source_meta": self._load_meta,
            "column_groups": {
                "numeric": numeric_cols,
                "categorical": categorical_cols,
                "free_text": free_text_cols,
            },
            "quality_checks": quality_checks,
            "missing_pct_total": round(float(dataset.isna().mean().mean() * 100), 2),
            "missing_pct_by_col": missing_pct_by_col,
            "top_columns_by_missing_pct": list(missing_pct_by_col.items())[:10],
            "top_columns_by_non_null_count": self._top_non_null_columns(dataset, limit=10),
        }
        self._log(
            "Column groups -> numeric: "
            f"{len(numeric_cols)}, categorical: {len(categorical_cols)}, free_text: {len(free_text_cols)}"
        )
        return profile

    def _build_hypotheses(self, dataset: pd.DataFrame, profile: dict[str, Any]) -> list[dict[str, Any]]:
        groups = profile["column_groups"]
        numeric_cols: list[str] = groups["numeric"]
        categorical_cols: list[str] = groups["categorical"]
        low_variance = set(profile["quality_checks"]["low_variance_columns"])

        candidates: list[dict[str, Any]] = []

        # numeric-numeric relationships
        for x_col, y_col in combinations(numeric_cols, 2):
            if x_col in low_variance or y_col in low_variance:
                continue
            tags = self._build_relevance_tags(x_col, y_col)
            candidates.append(
                self._build_candidate(
                    dataset=dataset,
                    x_col=x_col,
                    y_col=y_col,
                    pair_type="numeric_numeric",
                    suggested_test="spearman",
                    tags=tags,
                    text=f"Есть ли связь между '{x_col}' и '{y_col}'?",
                )
            )

        # numeric-categorical relationships
        for num_col in numeric_cols:
            if num_col in low_variance:
                continue
            for cat_col in categorical_cols:
                if cat_col in low_variance:
                    continue
                unique_count = int(dataset[cat_col].nunique(dropna=True))
                if unique_count < 2 or unique_count > 20:
                    continue
                tags = self._build_relevance_tags(num_col, cat_col)
                candidates.append(
                    self._build_candidate(
                        dataset=dataset,
                        x_col=num_col,
                        y_col=cat_col,
                        pair_type="numeric_categorical",
                        suggested_test="t_test_or_anova",
                        tags=tags,
                        text=f"Отличается ли '{num_col}' между группами '{cat_col}'?",
                    )
                )

        # categorical-categorical relationships
        for x_col, y_col in combinations(categorical_cols, 2):
            if x_col in low_variance or y_col in low_variance:
                continue
            unique_x = int(dataset[x_col].nunique(dropna=True))
            unique_y = int(dataset[y_col].nunique(dropna=True))
            if unique_x < 2 or unique_y < 2 or unique_x > 12 or unique_y > 12:
                continue
            tags = self._build_relevance_tags(x_col, y_col)
            candidates.append(
                self._build_candidate(
                    dataset=dataset,
                    x_col=x_col,
                    y_col=y_col,
                    pair_type="categorical_categorical",
                    suggested_test="chi_square",
                    tags=tags,
                    text=f"Связаны ли категориальные ответы '{x_col}' и '{y_col}'?",
                )
            )

        candidates.sort(key=lambda item: item["priority_score"], reverse=True)
        return candidates[:80]

    def _test_hypothesis(self, dataset: pd.DataFrame, hypothesis: dict[str, Any]) -> dict[str, Any]:
        pair_type = hypothesis["pair_type"]
        if pair_type == "numeric_numeric":
            result = self._test_numeric_numeric(dataset, hypothesis)
        elif pair_type == "numeric_categorical":
            result = self._test_numeric_categorical(dataset, hypothesis)
        else:
            result = self._test_categorical_categorical(dataset, hypothesis)

        result["confidence"] = self._confidence_label(result)
        return result

    def _analyze_text_with_gigachat(self, dataset: pd.DataFrame, profile: dict[str, Any]) -> dict[str, Any]:
        free_text_cols: list[str] = profile["column_groups"]["free_text"]
        numeric_cols: list[str] = profile["column_groups"]["numeric"]
        if not self.config.gigachat_api_key.strip():
            return {
                "columns_analyzed": 0,
                "themes_total": 0,
                "processed_columns": [],
                "notes": ["GigaChat API key is not configured; text analysis skipped."],
            }
        if not free_text_cols:
            return {
                "columns_analyzed": 0,
                "themes_total": 0,
                "processed_columns": [],
                "notes": ["No free-text columns detected."],
            }

        processed_columns: list[dict[str, Any]] = []
        themes_total = 0
        numeric_targets = self._choose_numeric_targets(numeric_cols)

        for text_col in free_text_cols:
            self._log(f"Analyzing free-text column: {text_col}")
            prepared = self._prepare_text_samples(dataset[text_col], self.config.text_sample_size)
            if not prepared:
                processed_columns.append(
                    {
                        "column": text_col,
                        "sampled_text_count": 0,
                        "themes": [],
                        "theme_numeric_links": [],
                        "notes": ["No non-empty text after preprocessing."],
                    }
                )
                continue

            llm_payload = self._gigachat_extract_themes(text_col, prepared)
            themes = self._normalize_theme_payload(llm_payload)
            themes = self._enforce_grounded_themes(themes, prepared)
            themes_total += len(themes)
            links = self._map_themes_to_numeric(
                dataset=dataset,
                text_col=text_col,
                themes=themes,
                numeric_cols=numeric_targets,
            )
            processed_columns.append(
                {
                    "column": text_col,
                    "sampled_text_count": len(prepared),
                    "themes": themes,
                    "theme_numeric_links": links,
                    "notes": llm_payload.get("notes", []),
                }
            )

        return {
            "columns_analyzed": len(free_text_cols),
            "themes_total": themes_total,
            "processed_columns": processed_columns,
            "model_meta": {
                "provider": "gigachat",
                "model": self.config.gigachat_model,
                "api_url": self.config.gigachat_api_url,
            },
        }

    def _synthesize_conclusions(
        self,
        profile: dict[str, Any],
        tested_hypotheses: list[dict[str, Any]],
        text_insights: dict[str, Any],
    ) -> dict[str, Any]:
        significant = [h for h in tested_hypotheses if h.get("is_significant")]
        significant.sort(
            key=lambda h: (h.get("confidence") == "high", abs(h.get("effect_size") or 0), h.get("sample_size", 0)),
            reverse=True,
        )
        top_hypotheses = significant[:12]
        interpreted_hypotheses = [self._interpret_hypothesis(h) for h in top_hypotheses]
        llm_quantitative_conclusion = self._build_llm_quantitative_conclusion(top_hypotheses)

        text_findings = self._summarize_text_insights(text_insights)
        risk_flags = self._build_risk_flags(profile, tested_hypotheses, text_insights)

        confidence_counts = {"high": 0, "medium": 0, "low": 0}
        for item in tested_hypotheses:
            level = str(item.get("confidence", "low"))
            if level not in confidence_counts:
                level = "low"
            confidence_counts[level] += 1

        return {
            "summary": {
                "tested_hypotheses_total": len(tested_hypotheses),
                "significant_hypotheses_total": len(significant),
                "text_columns_analyzed": int(text_insights.get("columns_analyzed", 0)),
                "themes_total": int(text_insights.get("themes_total", 0)),
            },
            "confidence_distribution": confidence_counts,
            "key_findings": interpreted_hypotheses,
            "llm_quantitative_conclusion": llm_quantitative_conclusion,
            "text_findings": text_findings,
            "risk_flags": risk_flags,
            "final_conclusion": self._build_final_conclusion(significant, text_findings, risk_flags),
        }

    def _render_report(
        self,
        profile: dict[str, Any],
        tested_hypotheses: list[dict[str, Any]],
        text_insights: dict[str, Any],
        conclusions: dict[str, Any],
    ) -> Path:
        output_path = Path(self.config.report_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        markdown_path = output_path if output_path.suffix.lower() == ".md" else output_path.with_suffix(".md")
        html_path = markdown_path.with_suffix(".html")
        json_path = markdown_path.with_name("results.json")

        report_markdown = self._build_markdown_report(
            profile=profile,
            tested_hypotheses=tested_hypotheses,
            text_insights=text_insights,
            conclusions=conclusions,
        )
        markdown_path.write_text(report_markdown, encoding="utf-8")

        payload = {
            "profile": profile,
            "hypotheses": tested_hypotheses,
            "text_insights": text_insights,
            "conclusions": conclusions,
        }
        json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

        html_path.write_text(self._markdown_to_simple_html(report_markdown), encoding="utf-8")
        self._artifact_paths = {
            "report_markdown": str(markdown_path),
            "report_html": str(html_path),
            "results_json": str(json_path),
        }
        return markdown_path

    # ---- Helpers for Phase 2 ----
    def _read_csv_with_fallback(self, path: Path) -> pd.DataFrame:
        for encoding in ("utf-8", "cp1251"):
            try:
                dataset = pd.read_csv(path, encoding=encoding)
                self._load_meta = {"source_type": "csv", "encoding": encoding}
                return dataset
            except UnicodeDecodeError:
                continue
        raise ValueError("Could not decode CSV using utf-8 or cp1251.")

    def _normalize_column_names(self, dataset: pd.DataFrame) -> pd.DataFrame:
        cleaned: list[str] = []
        seen: dict[str, int] = {}
        for idx, col in enumerate(dataset.columns):
            candidate = str(col).strip()
            if not candidate:
                candidate = f"column_{idx + 1}"
            seen[candidate] = seen.get(candidate, 0) + 1
            if seen[candidate] > 1:
                candidate = f"{candidate}__{seen[candidate]}"
            cleaned.append(candidate)
        dataset.columns = cleaned
        return dataset

    def _is_numeric_column(self, series: pd.Series) -> bool:
        if pd.api.types.is_numeric_dtype(series):
            return True
        non_null = series.dropna()
        if non_null.empty:
            return False
        coerced = pd.to_numeric(non_null, errors="coerce")
        ratio = float(coerced.notna().mean())
        return ratio >= 0.9

    def _is_free_text_column(self, series: pd.Series) -> bool:
        non_null = series.dropna().astype(str).str.strip()
        if non_null.empty:
            return False

        sample = non_null.head(min(500, len(non_null)))
        avg_len = float(sample.str.len().mean())
        max_len = int(sample.str.len().max())
        token_counts = sample.str.split().map(len)
        avg_tokens = float(token_counts.mean())
        unique_ratio = float(sample.nunique() / len(sample))

        return bool(
            max_len >= 60
            or (avg_len >= 20 and unique_ratio >= 0.5)
            or (avg_tokens >= 4 and unique_ratio >= 0.5)
        )

    def _build_quality_checks(self, dataset: pd.DataFrame) -> dict[str, Any]:
        missing_fraction = dataset.isna().mean()
        high_missing_cols = missing_fraction[missing_fraction > 0.4].index.tolist()
        low_variance_cols: list[str] = []

        for col in dataset.columns:
            nunique = dataset[col].nunique(dropna=True)
            if nunique <= 1:
                low_variance_cols.append(col)

        return {
            "duplicate_rows": int(dataset.duplicated().sum()),
            "high_missing_columns": high_missing_cols,
            "low_variance_columns": low_variance_cols,
            "high_missing_threshold": 0.4,
        }

    def _top_non_null_columns(self, dataset: pd.DataFrame, limit: int = 10) -> list[dict[str, Any]]:
        counts = dataset.notna().sum().sort_values(ascending=False).head(limit)
        return [{"column": col, "non_null_count": int(value)} for col, value in counts.items()]

    # ---- Helpers for Phase 3 ----
    def _build_candidate(
        self,
        dataset: pd.DataFrame,
        x_col: str,
        y_col: str,
        pair_type: str,
        suggested_test: str,
        tags: list[str],
        text: str,
    ) -> dict[str, Any]:
        pair_df = dataset[[x_col, y_col]].dropna()
        sample_size = int(len(pair_df))
        coverage = float(sample_size / max(1, len(dataset)))
        score = coverage * 0.7 + (0.3 if "trust_related" in tags else 0.0)
        if pair_type == "numeric_numeric":
            x_var = float(pd.to_numeric(pair_df[x_col], errors="coerce").var())
            y_var = float(pd.to_numeric(pair_df[y_col], errors="coerce").var())
            if x_var > 0 and y_var > 0:
                score += 0.1

        return {
            "hypothesis_id": f"{pair_type}:{x_col}::{y_col}",
            "hypothesis_text": text,
            "x_col": x_col,
            "y_col": y_col,
            "pair_type": pair_type,
            "suggested_test": suggested_test,
            "sample_size": sample_size,
            "coverage": round(coverage, 4),
            "relevance_tags": tags,
            "priority_score": round(float(score), 4),
        }

    def _build_relevance_tags(self, x_col: str, y_col: str) -> list[str]:
        tags: list[str] = []
        combined = f"{x_col} {y_col}".lower()
        trust_tokens = ("trust", "довер", "институт", "government", "state")
        if any(token in combined for token in trust_tokens):
            tags.append("trust_related")
        return tags

    def _test_numeric_numeric(self, dataset: pd.DataFrame, hypothesis: dict[str, Any]) -> dict[str, Any]:
        x_col = hypothesis["x_col"]
        y_col = hypothesis["y_col"]
        pair_df = dataset[[x_col, y_col]].dropna()
        x = pd.to_numeric(pair_df[x_col], errors="coerce")
        y = pd.to_numeric(pair_df[y_col], errors="coerce")
        clean = pd.DataFrame({"x": x, "y": y}).dropna()
        caveats: list[str] = []

        if len(clean) < 10:
            caveats.append("Too few observations for stable correlation.")
            return self._base_result(hypothesis, "spearman", None, None, len(clean), caveats)

        if scipy_stats is None:
            corr = float(clean["x"].corr(clean["y"], method="spearman"))
            caveats.append("scipy not installed; p-value unavailable.")
            return self._base_result(hypothesis, "spearman", None, corr, len(clean), caveats)

        corr, p_value = scipy_stats.spearmanr(clean["x"], clean["y"], nan_policy="omit")
        return self._base_result(
            hypothesis,
            "spearman",
            None if pd.isna(p_value) else float(p_value),
            None if pd.isna(corr) else float(corr),
            len(clean),
            caveats,
        )

    def _test_numeric_categorical(self, dataset: pd.DataFrame, hypothesis: dict[str, Any]) -> dict[str, Any]:
        num_col = hypothesis["x_col"]
        cat_col = hypothesis["y_col"]
        pair_df = dataset[[num_col, cat_col]].dropna()
        pair_df[num_col] = pd.to_numeric(pair_df[num_col], errors="coerce")
        pair_df = pair_df.dropna(subset=[num_col])
        caveats: list[str] = []

        grouped = [g[num_col].values for _, g in pair_df.groupby(cat_col) if len(g) > 1]
        if len(grouped) < 2:
            caveats.append("Insufficient groups with at least 2 observations.")
            return self._base_result(hypothesis, "group_test", None, None, len(pair_df), caveats)

        if scipy_stats is None:
            caveats.append("scipy not installed; inferential test unavailable.")
            return self._base_result(hypothesis, "group_test", None, None, len(pair_df), caveats)

        if len(grouped) == 2:
            stat, p_value = scipy_stats.ttest_ind(grouped[0], grouped[1], equal_var=False, nan_policy="omit")
            effect = self._cohens_d(grouped[0], grouped[1])
            method = "welch_t_test"
        else:
            stat, p_value = scipy_stats.f_oneway(*grouped)
            effect = self._eta_squared_from_anova(float(stat), len(grouped), len(pair_df))
            method = "anova"

        return self._base_result(
            hypothesis,
            method,
            None if pd.isna(p_value) else float(p_value),
            effect,
            len(pair_df),
            caveats,
            extra={"test_statistic": None if pd.isna(stat) else float(stat), "groups_count": len(grouped)},
        )

    def _test_categorical_categorical(
        self, dataset: pd.DataFrame, hypothesis: dict[str, Any]
    ) -> dict[str, Any]:
        x_col = hypothesis["x_col"]
        y_col = hypothesis["y_col"]
        pair_df = dataset[[x_col, y_col]].dropna()
        caveats: list[str] = []

        if len(pair_df) < 20:
            caveats.append("Too few observations for stable contingency analysis.")
            return self._base_result(hypothesis, "chi_square", None, None, len(pair_df), caveats)

        if scipy_stats is None:
            caveats.append("scipy not installed; chi-square p-value unavailable.")
            return self._base_result(hypothesis, "chi_square", None, None, len(pair_df), caveats)

        contingency = pd.crosstab(pair_df[x_col], pair_df[y_col])
        if contingency.shape[0] < 2 or contingency.shape[1] < 2:
            caveats.append("Not enough category diversity for chi-square.")
            return self._base_result(hypothesis, "chi_square", None, None, len(pair_df), caveats)

        chi2, p_value, _, _ = scipy_stats.chi2_contingency(contingency)
        effect = self._cramers_v(float(chi2), contingency.values.sum(), contingency.shape)
        return self._base_result(
            hypothesis,
            "chi_square",
            float(p_value),
            effect,
            len(pair_df),
            caveats,
            extra={
                "test_statistic": float(chi2),
                "table_shape": [int(contingency.shape[0]), int(contingency.shape[1])],
            },
        )

    def _base_result(
        self,
        hypothesis: dict[str, Any],
        method: str,
        p_value: float | None,
        effect_size: float | None,
        sample_size: int,
        caveats: list[str],
        extra: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        result = {
            "hypothesis_id": hypothesis["hypothesis_id"],
            "hypothesis_text": hypothesis["hypothesis_text"],
            "pair_type": hypothesis["pair_type"],
            "columns": {"x": hypothesis["x_col"], "y": hypothesis["y_col"]},
            "method": method,
            "sample_size": int(sample_size),
            "p_value": p_value,
            "effect_size": effect_size,
            "effect_strength": self._effect_strength_label(effect_size),
            "is_significant": bool(p_value is not None and p_value <= self.config.alpha),
            "priority_score": hypothesis["priority_score"],
            "relevance_tags": hypothesis["relevance_tags"],
            "caveats": caveats,
        }
        if extra:
            result.update(extra)
        return result

    def _effect_strength_label(self, effect_size: float | None) -> str:
        if effect_size is None or pd.isna(effect_size):
            return "unknown"
        value = abs(float(effect_size))
        if value < 0.1:
            return "negligible"
        if value < 0.3:
            return "small"
        if value < 0.5:
            return "moderate"
        return "strong"

    def _confidence_label(self, result: dict[str, Any]) -> str:
        sample_size = int(result.get("sample_size", 0))
        p_value = result.get("p_value")
        effect_size = result.get("effect_size")
        if sample_size < 30:
            return "low"
        if p_value is None:
            return "low"
        if p_value <= self.config.alpha and effect_size is not None and abs(effect_size) >= 0.3:
            return "high"
        if p_value <= self.config.alpha:
            return "medium"
        return "low"

    def _cohens_d(self, group_a: Any, group_b: Any) -> float | None:
        series_a = pd.Series(group_a).dropna().astype(float)
        series_b = pd.Series(group_b).dropna().astype(float)
        if len(series_a) < 2 or len(series_b) < 2:
            return None
        mean_diff = series_a.mean() - series_b.mean()
        var_a = series_a.var(ddof=1)
        var_b = series_b.var(ddof=1)
        pooled_var = ((len(series_a) - 1) * var_a + (len(series_b) - 1) * var_b) / (
            len(series_a) + len(series_b) - 2
        )
        if pooled_var <= 0:
            return None
        return float(mean_diff / sqrt(pooled_var))

    def _eta_squared_from_anova(self, f_stat: float, k_groups: int, n_total: int) -> float | None:
        if n_total <= k_groups or k_groups < 2:
            return None
        numerator = f_stat * (k_groups - 1)
        denominator = numerator + (n_total - k_groups)
        if denominator <= 0:
            return None
        return float(numerator / denominator)

    def _cramers_v(self, chi2: float, n_total: int, shape: tuple[int, int]) -> float | None:
        if n_total <= 0:
            return None
        r_count, c_count = shape
        denominator = min(r_count - 1, c_count - 1)
        if denominator <= 0:
            return None
        return float(sqrt((chi2 / n_total) / denominator))

    # ---- Helpers for Phase 4 ----
    def _prepare_text_samples(self, series: pd.Series, max_size: int) -> list[str]:
        non_null = series.dropna().astype(str)
        normalized_to_original: dict[str, str] = {}
        for value in non_null:
            normalized = self._normalize_text(value)
            if not normalized:
                continue
            if normalized not in normalized_to_original:
                normalized_to_original[normalized] = value.strip()

        unique_values = list(normalized_to_original.values())
        if not unique_values:
            return []
        if len(unique_values) <= max_size:
            return unique_values

        sampled = pd.Series(unique_values).sample(n=max_size, random_state=42).tolist()
        return sampled

    def _normalize_text(self, text: str) -> str:
        text = text.strip().lower()
        text = re.sub(r"\s+", " ", text)
        text = re.sub(r"[^\w\sа-яА-ЯёЁ]", " ", text)
        text = re.sub(r"\s+", " ", text).strip()
        return text

    def _choose_numeric_targets(self, numeric_cols: list[str], limit: int = 8) -> list[str]:
        if not numeric_cols:
            return []
        preferred = [c for c in numeric_cols if self._is_trust_related_name(c)]
        fallback = [c for c in numeric_cols if c not in preferred]
        return (preferred + fallback)[:limit]

    def _is_trust_related_name(self, col_name: str) -> bool:
        name = col_name.lower()
        return any(
            token in name for token in ("trust", "довер", "институт", "гос", "government", "state")
        )

    def _gigachat_extract_themes(self, column_name: str, texts: list[str]) -> dict[str, Any]:
        prompt = self._build_gigachat_prompt(column_name, texts)
        response_text = self._call_gigachat(prompt)
        parsed = self._safe_parse_json(response_text)
        if parsed is None:
            return {"themes": [], "notes": ["Model output is not valid JSON."]}
        return parsed

    def _build_llm_quantitative_conclusion(self, top_hypotheses: list[dict[str, Any]]) -> str:
        if not top_hypotheses:
            return "No statistically significant quantitative findings to summarize."
        if not self.config.gigachat_api_key.strip():
            return "GigaChat API key is not configured; LLM quantitative conclusion skipped."

        findings_lines: list[str] = []
        for item in top_hypotheses[:10]:
            x_col = item.get("columns", {}).get("x", "")
            y_col = item.get("columns", {}).get("y", "")
            p_value = item.get("p_value")
            effect = item.get("effect_size")
            p_text = "n/a" if p_value is None else f"{float(p_value):.4f}"
            effect_text = "n/a" if effect is None else f"{float(effect):.3f}"
            findings_lines.append(
                f"- {x_col} vs {y_col}; method={item.get('method')}; p={p_text}; effect={effect_text}; confidence={item.get('confidence')}"
            )

        prompt = (
            "Quantitative findings from dataset analysis:\n"
            + "\n".join(findings_lines)
            + "\n\nPlease provide a concise free-text conclusion (4-7 sentences). "
            "Focus only on the listed statistics, avoid causal claims, and mention uncertainty where needed."
        )
        system_prompt = (
            "you have some statistical results from dataset analisys, "
            "please make conclusions about the dataset in free text format"
        )
        return self._call_gigachat(prompt, system_prompt=system_prompt).strip()

    def _build_gigachat_prompt(self, column_name: str, texts: list[str]) -> str:
        joined_texts = "\n".join([f"- {item}" for item in texts])
        return (
            "Ты аналитик опросов. Проанализируй ответы респондентов и верни JSON без лишнего текста.\n"
            f"Колонка: {column_name}\n"
            "Требуемый JSON-формат:\n"
            "{\n"
            '  "themes": [\n'
            "    {\n"
            '      "theme_name": "краткое название темы",\n'
            '      "summary": "1-2 предложения",\n'
            '      "sentiment": "negative|neutral|positive|mixed",\n'
            '      "keywords": ["слово1", "слово2"],\n'
            '      "quotes": ["короткая цитата 1", "короткая цитата 2"]\n'
            "    }\n"
            "  ],\n"
            '  "notes": ["важные ограничения или наблюдения"]\n'
            "}\n"
            "Условия:\n"
            "- Выдели 3-7 тем.\n"
            "- Используй только факты из текста.\n"
            "- Цитаты должны быть дословными фрагментами.\n"
            "- Ответ строго JSON.\n\n"
            f"Тексты:\n{joined_texts}"
        )

    def _call_gigachat(self, prompt: str, system_prompt: str | None = None) -> str:
        access_token = self._get_gigachat_access_token()
        if not access_token:
            return json.dumps(
                {"themes": [], "notes": ["GigaChat auth failed: access token not available."]},
                ensure_ascii=False,
            )

        messages: list[dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        payload = {
            "model": self.config.gigachat_model,
            "temperature": 0,
            "messages": messages,
        }
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }

        last_error = "Unknown GigaChat error."
        for attempt in range(1, self.config.gigachat_max_retries + 1):
            try:
                response = requests.post(
                    self.config.gigachat_api_url,
                    headers=headers,
                    json=payload,
                    timeout=self.config.gigachat_timeout_sec,
                    verify=self.config.gigachat_verify_ssl,
                )
                if response.status_code >= 400:
                    last_error = f"HTTP {response.status_code}: {response.text[:300]}"
                    time.sleep(min(2 * attempt, 6))
                    continue
                data = response.json()
                content = (
                    data.get("choices", [{}])[0]
                    .get("message", {})
                    .get("content")
                )
                if not content:
                    last_error = "Empty model content in response."
                    time.sleep(min(2 * attempt, 6))
                    continue
                return str(content)
            except requests.RequestException as exc:
                last_error = str(exc)
                time.sleep(min(2 * attempt, 6))
            except (ValueError, KeyError, TypeError) as exc:
                last_error = f"Malformed response: {exc}"
                time.sleep(min(2 * attempt, 6))

        return json.dumps({"themes": [], "notes": [f"GigaChat call failed: {last_error}"]}, ensure_ascii=False)

    def _get_gigachat_access_token(self) -> str | None:
        api_key = self.config.gigachat_api_key.strip()
        if not api_key:
            return None

        # Allow passing already-issued bearer token.
        if api_key.lower().startswith("bearer "):
            return api_key.split(" ", 1)[1].strip()

        now = time.time()
        if self._gigachat_access_token and now < (self._gigachat_token_expires_at - 60):
            return self._gigachat_access_token

        headers = {
            "Authorization": f"Basic {api_key}",
            "RqUID": str(uuid.uuid4()),
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
        }
        data = {"scope": self.config.gigachat_scope}

        last_error = "Unknown auth error."
        for attempt in range(1, self.config.gigachat_max_retries + 1):
            try:
                response = requests.post(
                    self.config.gigachat_auth_url,
                    headers=headers,
                    data=data,
                    timeout=self.config.gigachat_timeout_sec,
                    verify=self.config.gigachat_verify_ssl,
                )
                if response.status_code >= 400:
                    last_error = f"HTTP {response.status_code}: {response.text[:300]}"
                    time.sleep(min(2 * attempt, 6))
                    continue

                payload = response.json()
                token = str(payload.get("access_token", "")).strip()
                expires_at_ms = payload.get("expires_at")
                if not token:
                    last_error = "No access_token in auth response."
                    time.sleep(min(2 * attempt, 6))
                    continue

                self._gigachat_access_token = token
                if isinstance(expires_at_ms, (int, float)):
                    self._gigachat_token_expires_at = float(expires_at_ms) / 1000.0
                else:
                    self._gigachat_token_expires_at = now + 1800
                return token
            except requests.RequestException as exc:
                last_error = str(exc)
                time.sleep(min(2 * attempt, 6))
            except (TypeError, ValueError, KeyError) as exc:
                last_error = f"Malformed auth response: {exc}"
                time.sleep(min(2 * attempt, 6))

        self._log(f"GigaChat auth failed: {last_error}")
        return None

    def _safe_parse_json(self, raw_text: str) -> dict[str, Any] | None:
        try:
            return json.loads(raw_text)
        except json.JSONDecodeError:
            start = raw_text.find("{")
            end = raw_text.rfind("}")
            if start == -1 or end == -1 or end <= start:
                return None
            snippet = raw_text[start : end + 1]
            try:
                return json.loads(snippet)
            except json.JSONDecodeError:
                return None

    def _normalize_theme_payload(self, payload: dict[str, Any]) -> list[dict[str, Any]]:
        themes = payload.get("themes", [])
        if not isinstance(themes, list):
            return []
        normalized: list[dict[str, Any]] = []
        for idx, item in enumerate(themes):
            if not isinstance(item, dict):
                continue
            keywords = item.get("keywords", [])
            if not isinstance(keywords, list):
                keywords = []
            quotes = item.get("quotes", [])
            if not isinstance(quotes, list):
                quotes = []
            normalized.append(
                {
                    "theme_id": f"theme_{idx + 1}",
                    "theme_name": str(item.get("theme_name", f"Theme {idx + 1}")).strip(),
                    "summary": str(item.get("summary", "")).strip(),
                    "sentiment": str(item.get("sentiment", "unknown")).strip().lower(),
                    "keywords": [str(k).strip() for k in keywords if str(k).strip()],
                    "quotes": [str(q).strip() for q in quotes if str(q).strip()][:3],
                }
            )
        return normalized

    def _enforce_grounded_themes(self, themes: list[dict[str, Any]], source_texts: list[str]) -> list[dict[str, Any]]:
        """
        Keep only evidence-grounded theme details:
        - keywords must appear in source texts
        - quotes must be supported by source texts
        - themes without any evidence are dropped
        """
        normalized_texts = [self._normalize_text(text) for text in source_texts if self._normalize_text(text)]
        joined = " ".join(normalized_texts)
        grounded: list[dict[str, Any]] = []

        for theme in themes:
            keywords = [self._normalize_text(k) for k in theme.get("keywords", []) if k]
            grounded_keywords = sorted({k for k in keywords if k and k in joined})

            grounded_quotes: list[str] = []
            for quote in theme.get("quotes", []):
                quote_norm = self._normalize_text(quote)
                if not quote_norm:
                    continue
                if any(quote_norm in text for text in normalized_texts):
                    grounded_quotes.append(quote)

            if not grounded_keywords and not grounded_quotes:
                continue

            evidence_hits = 0
            for text in normalized_texts:
                if any(keyword in text for keyword in grounded_keywords):
                    evidence_hits += 1
                    continue
                if any(self._normalize_text(q) in text for q in grounded_quotes):
                    evidence_hits += 1

            enriched = dict(theme)
            enriched["keywords"] = grounded_keywords[:8]
            enriched["quotes"] = grounded_quotes[:3]
            enriched["evidence_hits"] = int(evidence_hits)
            grounded.append(enriched)

        grounded.sort(key=lambda item: item.get("evidence_hits", 0), reverse=True)
        return grounded

    def _map_themes_to_numeric(
        self,
        dataset: pd.DataFrame,
        text_col: str,
        themes: list[dict[str, Any]],
        numeric_cols: list[str],
    ) -> list[dict[str, Any]]:
        if not themes or not numeric_cols:
            return []

        source = dataset[[text_col] + numeric_cols].copy()
        source[text_col] = source[text_col].fillna("").astype(str).map(self._normalize_text)
        links: list[dict[str, Any]] = []

        for theme in themes:
            keywords = [self._normalize_text(k) for k in theme.get("keywords", []) if k]
            keywords = [k for k in keywords if k]
            if not keywords:
                continue

            pattern = "|".join(re.escape(k) for k in keywords)
            has_theme = source[text_col].str.contains(pattern, regex=True)
            if has_theme.sum() < 5:
                continue

            for num_col in numeric_cols:
                values = pd.to_numeric(source[num_col], errors="coerce")
                theme_values = values[has_theme].dropna()
                other_values = values[~has_theme].dropna()
                if len(theme_values) < 5 or len(other_values) < 5:
                    continue

                delta = float(theme_values.mean() - other_values.mean())
                links.append(
                    {
                        "theme_id": theme["theme_id"],
                        "theme_name": theme["theme_name"],
                        "numeric_column": num_col,
                        "mean_with_theme": round(float(theme_values.mean()), 4),
                        "mean_without_theme": round(float(other_values.mean()), 4),
                        "delta_mean": round(delta, 4),
                        "n_with_theme": int(len(theme_values)),
                        "n_without_theme": int(len(other_values)),
                    }
                )

        links.sort(key=lambda item: abs(item["delta_mean"]), reverse=True)
        return links[:30]

    # ---- Helpers for Phase 5 ----
    def _interpret_hypothesis(self, hypothesis: dict[str, Any]) -> dict[str, Any]:
        x_col = hypothesis.get("columns", {}).get("x", "x")
        y_col = hypothesis.get("columns", {}).get("y", "y")
        method = hypothesis.get("method", "unknown")
        p_value = hypothesis.get("p_value")
        effect = hypothesis.get("effect_size")
        confidence = hypothesis.get("confidence", "low")

        p_text = "n/a" if p_value is None else f"{float(p_value):.4f}"
        effect_text = "n/a" if effect is None else f"{float(effect):.3f}"
        interpretation = (
            f"Обнаружена статистически значимая связь между '{x_col}' и '{y_col}' "
            f"(метод: {method}, p={p_text}, эффект={effect_text})."
        )
        if confidence == "low":
            interpretation += " Доверие к выводу ограничено из-за низкой устойчивости результата."

        return {
            "hypothesis_id": hypothesis.get("hypothesis_id"),
            "interpretation": interpretation,
            "confidence": confidence,
            "effect_strength": hypothesis.get("effect_strength", "unknown"),
            "risk_flags": self._risk_flags_for_hypothesis(hypothesis),
        }

    def _risk_flags_for_hypothesis(self, hypothesis: dict[str, Any]) -> list[str]:
        flags: list[str] = []
        if int(hypothesis.get("sample_size", 0)) < 30:
            flags.append("low_sample_size")
        if hypothesis.get("p_value") is None:
            flags.append("no_p_value")
        if hypothesis.get("effect_size") is None:
            flags.append("no_effect_size")
        if hypothesis.get("effect_strength") in {"unknown", "negligible"}:
            flags.append("weak_effect")
        if hypothesis.get("confidence") == "low":
            flags.append("low_confidence")
        if hypothesis.get("caveats"):
            flags.append("method_caveats")
        return flags

    def _summarize_text_insights(self, text_insights: dict[str, Any]) -> list[dict[str, Any]]:
        findings: list[dict[str, Any]] = []
        for column_info in text_insights.get("processed_columns", []):
            col_name = column_info.get("column", "")
            themes = column_info.get("themes", [])
            links = column_info.get("theme_numeric_links", [])
            if not themes:
                continue
            top_theme = themes[0]
            findings.append(
                {
                    "column": col_name,
                    "main_theme": top_theme.get("theme_name", ""),
                    "main_sentiment": top_theme.get("sentiment", "unknown"),
                    "theme_count": len(themes),
                    "strongest_numeric_link": links[0] if links else None,
                    "notes": column_info.get("notes", []),
                }
            )
        return findings

    def _build_risk_flags(
        self,
        profile: dict[str, Any],
        tested_hypotheses: list[dict[str, Any]],
        text_insights: dict[str, Any],
    ) -> list[dict[str, str]]:
        risks: list[dict[str, str]] = []
        missing_total = float(profile.get("missing_pct_total", 0.0))
        if missing_total >= 20:
            risks.append(
                {"severity": "high", "risk": "high_missingness", "details": f"Overall missingness is {missing_total:.2f}%."}
            )
        elif missing_total >= 10:
            risks.append(
                {"severity": "medium", "risk": "moderate_missingness", "details": f"Overall missingness is {missing_total:.2f}%."}
            )

        low_conf = sum(1 for h in tested_hypotheses if h.get("confidence") == "low")
        if tested_hypotheses and low_conf / len(tested_hypotheses) > 0.5:
            risks.append(
                {
                    "severity": "medium",
                    "risk": "many_low_confidence_tests",
                    "details": "More than half of tested hypotheses have low confidence.",
                }
            )

        if text_insights.get("columns_analyzed", 0) > 0 and text_insights.get("themes_total", 0) == 0:
            risks.append(
                {
                    "severity": "medium",
                    "risk": "text_theme_extraction_failed",
                    "details": "Text columns were detected, but no stable themes were extracted.",
                }
            )

        if not risks:
            risks.append({"severity": "low", "risk": "no_major_risks_detected", "details": "No major data-quality risk flags."})
        return risks

    def _log(self, message: str) -> None:
        if self.config.verbose:
            self.logger.info(message)

    def _build_final_conclusion(
        self,
        significant_hypotheses: list[dict[str, Any]],
        text_findings: list[dict[str, Any]],
        risk_flags: list[dict[str, str]],
    ) -> str:
        sig_count = len(significant_hypotheses)
        text_count = len(text_findings)
        high_risk = any(flag["severity"] == "high" for flag in risk_flags)

        if sig_count == 0 and text_count == 0:
            return (
                "По текущему набору данных не выявлено устойчивых количественных или качественных паттернов; "
                "рекомендуется улучшить полноту и качество исходных ответов."
            )
        if high_risk:
            return (
                f"Найдено {sig_count} значимых количественных паттернов и {text_count} качественных текстовых наблюдений, "
                "однако выводы следует интерпретировать осторожно из-за высоких рисков качества данных."
            )
        return (
            f"Найдено {sig_count} значимых количественных паттернов и {text_count} качественных текстовых наблюдений; "
            "результаты можно использовать как основу для практических управленческих гипотез."
        )

    def _build_markdown_report(
        self,
        profile: dict[str, Any],
        tested_hypotheses: list[dict[str, Any]],
        text_insights: dict[str, Any],
        conclusions: dict[str, Any],
    ) -> str:
        shape = profile.get("shape", {})
        rows = shape.get("rows", 0)
        cols = shape.get("columns", 0)
        source_meta = profile.get("source_meta", {})
        quality = profile.get("quality_checks", {})

        lines: list[str] = []
        lines.append("# Survey Trust Analyzer Report")
        lines.append("")
        lines.append("## 1) Dataset Profile")
        lines.append(f"- Rows: **{rows}**")
        lines.append(f"- Columns: **{cols}**")
        lines.append(f"- Source type: `{source_meta.get('source_type', 'unknown')}`")
        lines.append(f"- Encoding: `{source_meta.get('encoding', 'n/a')}`")
        lines.append(f"- Total missingness: **{profile.get('missing_pct_total', 0)}%**")
        lines.append(f"- Duplicate rows: **{quality.get('duplicate_rows', 0)}**")
        lines.append("")
        lines.append("## 2) Top Quantitative Findings")

        top_significant = [h for h in tested_hypotheses if h.get("is_significant")][:10]
        if not top_significant:
            lines.append("- No statistically significant hypotheses detected.")
        else:
            for item in top_significant:
                x_col = item.get("columns", {}).get("x", "")
                y_col = item.get("columns", {}).get("y", "")
                p_value = item.get("p_value")
                p_text = "n/a" if p_value is None else f"{float(p_value):.4f}"
                effect = item.get("effect_size")
                effect_text = "n/a" if effect is None else f"{float(effect):.3f}"
                lines.append(
                    f"- `{x_col}` vs `{y_col}` | method: `{item.get('method')}` | "
                    f"p={p_text} | effect={effect_text} | confidence={item.get('confidence')}"
                )
        lines.append("")
        lines.append("## 3) Free-text Insights")

        processed_columns = text_insights.get("processed_columns", [])
        if not processed_columns:
            lines.append("- No free-text insights available.")
        else:
            for col_info in processed_columns:
                lines.append(f"### Column: `{col_info.get('column', '')}`")
                lines.append(f"- Sampled answers: {col_info.get('sampled_text_count', 0)}")
                themes = col_info.get("themes", [])
                if not themes:
                    lines.append("- Themes: none")
                else:
                    for theme in themes[:5]:
                        lines.append(
                            f"- Theme: **{theme.get('theme_name', '')}** "
                            f"({theme.get('sentiment', 'unknown')}) - {theme.get('summary', '')}"
                        )
                        quotes = theme.get("quotes", [])[:2]
                        for quote in quotes:
                            lines.append(f"  - Quote: \"{quote}\"")
                links = col_info.get("theme_numeric_links", [])[:3]
                for link in links:
                    lines.append(
                        f"- Numeric link: `{link.get('theme_name')}` -> `{link.get('numeric_column')}` "
                        f"(delta_mean={link.get('delta_mean')})"
                    )
                lines.append("")

        lines.append("## 4) Conclusions")
        lines.append(
            f"- Tested hypotheses: **{conclusions.get('summary', {}).get('tested_hypotheses_total', 0)}**"
        )
        lines.append(
            f"- Significant hypotheses: **{conclusions.get('summary', {}).get('significant_hypotheses_total', 0)}**"
        )
        lines.append(
            f"- Text columns analyzed: **{conclusions.get('summary', {}).get('text_columns_analyzed', 0)}**"
        )
        lines.append(f"- Final conclusion: {conclusions.get('final_conclusion', '')}")
        lines.append(
            f"- LLM conclusion from quantitative findings: "
            f"{conclusions.get('llm_quantitative_conclusion', '')}"
        )
        lines.append("")
        lines.append("## 5) Risk Flags")
        for risk in conclusions.get("risk_flags", []):
            lines.append(f"- [{risk.get('severity', 'low')}] {risk.get('risk', '')}: {risk.get('details', '')}")
        lines.append("")
        lines.append("## 6) Recommendations")
        lines.append("- Use high-confidence findings as candidates for management hypotheses.")
        lines.append("- Re-run analysis after reducing missingness and clarifying low-variance questions.")
        lines.append("- Validate key findings on a holdout sample or repeated survey wave.")
        lines.append("")
        return "\n".join(lines)

    def _markdown_to_simple_html(self, markdown: str) -> str:
        body = escape(markdown)
        return (
            "<!doctype html><html lang='ru'><head><meta charset='utf-8'>"
            "<title>Survey Trust Analyzer Report</title>"
            "<style>body{font-family:Arial,sans-serif;max-width:1100px;margin:24px auto;line-height:1.5;}"
            "pre{white-space:pre-wrap;word-break:break-word;background:#f7f7f7;padding:16px;border-radius:8px;}"
            "</style></head><body><h1>Survey Trust Analyzer Report</h1><pre>"
            f"{body}</pre></body></html>"
        )
