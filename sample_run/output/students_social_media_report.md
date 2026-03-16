# Survey Trust Analyzer Report

## 1) Dataset Profile
- Rows: **200**
- Columns: **15**
- Source type: `csv`
- Encoding: `utf-8`
- Total missingness: **0.0%**
- Duplicate rows: **0**

## 2) Top Quantitative Findings
- `Student_ID` vs `Sleep_Hours_Per_Night` | method: `spearman` | p=0.0092 | effect=0.184 | confidence=medium
- `Student_ID` vs `Conflicts_Over_Social_Media` | method: `spearman` | p=0.0101 | effect=0.181 | confidence=medium
- `Age` vs `Avg_Daily_Usage_Hours` | method: `spearman` | p=0.0000 | effect=-0.563 | confidence=high
- `Age` vs `Sleep_Hours_Per_Night` | method: `spearman` | p=0.0000 | effect=0.441 | confidence=high
- `Age` vs `Mental_Health_Score` | method: `spearman` | p=0.0000 | effect=0.514 | confidence=high
- `Age` vs `Conflicts_Over_Social_Media` | method: `spearman` | p=0.0000 | effect=-0.507 | confidence=high
- `Age` vs `Addicted_Score` | method: `spearman` | p=0.0000 | effect=-0.526 | confidence=high
- `Avg_Daily_Usage_Hours` vs `Sleep_Hours_Per_Night` | method: `spearman` | p=0.0000 | effect=-0.718 | confidence=high
- `Avg_Daily_Usage_Hours` vs `Mental_Health_Score` | method: `spearman` | p=0.0000 | effect=-0.684 | confidence=high
- `Avg_Daily_Usage_Hours` vs `Conflicts_Over_Social_Media` | method: `spearman` | p=0.0000 | effect=0.781 | confidence=high

## 3) Free-text Insights
- No free-text insights available.
## 4) Conclusions
- Tested hypotheses: **66**
- Significant hypotheses: **54**
- Text columns analyzed: **0**
- Final conclusion: Найдено 54 значимых количественных паттернов и 0 качественных текстовых наблюдений; результаты можно использовать как основу для практических управленческих гипотез.

## 5) Risk Flags
- [low] no_major_risks_detected: No major data-quality risk flags.

## 6) Recommendations
- Use high-confidence findings as candidates for management hypotheses.
- Re-run analysis after reducing missingness and clarifying low-variance questions.
- Validate key findings on a holdout sample or repeated survey wave.
