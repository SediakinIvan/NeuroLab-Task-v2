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
- Theme: **Творческое вдохновение** (positive) - Некоторые соцсети вдохновляют пользователей на творчество.
- Theme: **Проблемы с самооценкой и завистью** (negative) - Сравнение своей жизни с жизнью других людей вызывает негативные эмоции и зависть.
- Theme: **Социальный стресс и конфликты** (negative) - Переписка и общение в соцсетях приводят к конфликтам и ссорам.
- Theme: **Польза соцсетей** (positive) - Соцсети полезны для общения, работы и образования.
  - Quote: "YouTube помогает в учебе."
- Theme: **Зависимость от соцсетей** (negative) - Использование соцсетей занимает много свободного времени, вызывая зависимость.
  - Quote: "Соцсети занимают почти всё свободное время."

## 4) Conclusions
- Tested hypotheses: **66**
- Significant hypotheses: **54**
- Text columns analyzed: **2**
- Final conclusion: Найдено 54 значимых количественных паттернов и 1 качественных текстовых наблюдений; результаты можно использовать как основу для практических управленческих гипотез.
- LLM conclusion from quantitative findings: The dataset reveals significant associations between various variables and academic performance. Specifically:

1. **Addicted_Score** has a strong negative correlation with academic performance (-3.921), indicating that higher addiction scores are associated with lower academic outcomes.
2. **Mental_Health_Score**, conversely, shows a positive association (+3.684) with academic performance, suggesting better mental health correlates with improved academic success.
3. **Conflicts_Over_Social_Media** also negatively impacts academic performance (-3.340), highlighting the detrimental effects of social media conflicts on academics.
4. **Sleep_Hours_Per_Night** positively influences academic performance (2.351), underscoring the importance of adequate sleep for students' academic achievements.
5. **Avg_Daily_Usage_Hours** exhibits a negative relationship (-2.155) with academic performance, implying excessive daily usage of devices may hinder academic progress.
6. **Age** slightly but significantly affects academic performance (1.112), possibly reflecting developmental or maturity-related factors influencing learning.

Additionally, correlations among variables show:
- Higher **Addicted_Score** is linked to more frequent **Conflicts_Over_Social_Media** (Spearman's r = 0.956).
- Better **Mental_Health_Score** tends to be inversely related to both **Addicted_Score** (-0.891) and **Conflicts_Over_Social_Media** (-0.883).
- There is a moderate positive link between **Avg_Daily_Usage_Hours** and **Addicted_Score** (Spearman's r = 0.821).

These findings suggest that multiple factors—including addiction levels, mental health, social conflicts, sleep patterns, and technology use—affect academic performance. However, these relationships should be interpreted cautiously due to potential confounding variables not included in this analysis.

## 5) Risk Flags
- [low] no_major_risks_detected: No major data-quality risk flags.

## 6) Recommendations
- Use high-confidence findings as candidates for management hypotheses.
- Re-run analysis after reducing missingness and clarifying low-variance questions.
- Validate key findings on a holdout sample or repeated survey wave.
