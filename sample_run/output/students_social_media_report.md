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
### Column: `Free_Time_Activity`
- Sampled answers: 110
- Themes: none

### Column: `Social_Media_Impact`
- Sampled answers: 107
- Themes: none

## 4) Conclusions
- Tested hypotheses: **66**
- Significant hypotheses: **54**
- Text columns analyzed: **2**
- Final conclusion: Найдено 54 значимых количественных паттернов и 0 качественных текстовых наблюдений; результаты можно использовать как основу для практических управленческих гипотез.
- LLM conclusion from quantitative findings: The dataset reveals significant associations between various variables and academic performance. Specifically:

1. **Addicted_Score** has a strong negative correlation with academic performance (-3.921), indicating that higher addiction scores are associated with lower academic outcomes.
2. **Mental_Health_Score**, conversely, shows a positive relationship (+3.684) with academic performance, suggesting better mental health correlates with improved academic performance.
3. **Conflicts_Over_Social_Media** also negatively impacts academic performance (-3.340), highlighting the detrimental effects of social media conflicts on academic success.
4. **Sleep_Hours_Per_Night** positively influences academic performance (2.351), underscoring the importance of adequate sleep for students' academic achievements.
5. **Avg_Daily_Usage_Hours** negatively affects academic performance (-2.155), implying excessive daily usage of technology is linked to poorer academic outcomes.
6. **Age** slightly but significantly contributes to academic performance (1.112), possibly reflecting developmental or maturity-related factors influencing learning.

Additionally, correlations among variables show:
- Higher **Addicted_Score** is strongly correlated with increased **Avg_Daily_Usage_Hours** (0.821).
- There is a moderate inverse relationship between **Mental_Health_Score** and both **Addicted_Score** (-0.891) and **Conflicts_Over_Social_Media** (-0.883).

These findings suggest that multiple factors—including addiction levels, mental health, social media conflicts, sleep patterns, and age—contribute to academic performance. However, these relationships should be interpreted cautiously due to potential confounding variables not accounted for in this analysis.

## 5) Risk Flags
- [medium] text_theme_extraction_failed: Text columns were detected, but no stable themes were extracted.

## 6) Recommendations
- Use high-confidence findings as candidates for management hypotheses.
- Re-run analysis after reducing missingness and clarifying low-variance questions.
- Validate key findings on a holdout sample or repeated survey wave.
