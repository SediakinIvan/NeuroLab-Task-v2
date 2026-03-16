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
- Theme: **Проблемы взаимодействия в соцсетях** (negative) - Некоторые пользователи сталкиваются с конфликтами и негативом в соцсетях.
  - Quote: "В Snapchat общаюсь с друзьями, иногда ссоримся из-за переписок"
  - Quote: "В TikTok танцую и выкладываю, это весело, но иногда парень ругает"
- Theme: **Положительное влияние соцсетей на образование и развитие** (positive) - Многие респонденты используют социальные сети для самообразования и развития творческих способностей.
  - Quote: "YouTube помогает в учебе, на другие соцсети времени почти нет"
  - Quote: "Instagram помогает следить за модой, но иногда вызывает зависть к чужой жизни"
- Theme: **Пользовательские впечатления от социальных сетей** (mixed) - Социальные сети оказывают различное влияние на пользователей, от положительного до негативного.
  - Quote: "Соцсети помогают мне оставаться на связи с друзьями, но иногда отвлекают от учебы"
  - Quote: "Инстаграм вдохновляет меня на творчество, но из-за него я поздно ложусь спать"
- Theme: **Использование соцсетей для профессиональной деятельности** (positive) - Респонденты активно используют соцсети для профессионального продвижения и нетворкинга.
  - Quote: "LinkedIn использую для нетворкинга, это помогает карьере"
  - Quote: "LinkedIn использую для поиска работы, в остальных соцсетях не сижу"
- Theme: **Отрицательное влияние соцсетей на учебу и сон** (negative) - Некоторые респонденты отмечают негативное воздействие соцсетей на учебу и качество сна.
  - Quote: "Соцсети занимают почти всё свободное время, из-за них не высыпаюсь и учеба страдает"
  - Quote: "Snapchat отвлекает от учебы, но помогает общаться с друзьями"
- Numeric link: `Проблемы взаимодействия в соцсетях` -> `Student_ID` (delta_mean=-44.9474)
- Numeric link: `Положительное влияние соцсетей на образование и развитие` -> `Student_ID` (delta_mean=-29.8298)
- Numeric link: `Положительное влияние соцсетей на образование и развитие` -> `Age` (delta_mean=-1.4456)

## 4) Conclusions
- Tested hypotheses: **66**
- Significant hypotheses: **54**
- Text columns analyzed: **2**
- Final conclusion: Найдено 54 значимых количественных паттернов и 1 качественных текстовых наблюдений; результаты можно использовать как основу для практических управленческих гипотез.
- LLM conclusion from quantitative findings: The dataset reveals significant associations between various variables and academic performance. Specifically:

1. **Addicted_Score** has a strong negative correlation with academic performance (-3.921), indicating that higher addiction scores are associated with lower academic outcomes.
2. **Mental_Health_Score**, conversely, shows a positive relationship (+3.684) with academic performance, suggesting better mental health correlates with improved academic success.
3. **Conflicts_Over_Social_Media** also negatively impacts academic performance (-3.340), highlighting the detrimental effects of social media conflicts on academic achievement.
4. **Sleep_Hours_Per_Night** positively influences academic performance (2.351), underscoring the importance of adequate sleep for students' academic success.
5. **Avg_Daily_Usage_Hours** negatively affects academic performance (-2.155), implying excessive daily usage of devices is linked to poorer academic outcomes.
6. **Age** slightly but significantly contributes to academic performance (1.112), likely reflecting developmental stages or maturity levels affecting learning capabilities.

Additionally, correlations among variables show:
- Higher **Addicted_Score** is strongly correlated with increased **Avg_Daily_Usage_Hours** (0.821).
- There is a moderate inverse relationship between **Mental_Health_Score** and both **Addicted_Score** (-0.891) and **Conflicts_Over_Social_Media** (-0.883).

These findings suggest that improving mental health, reducing social media conflicts, optimizing sleep patterns, and limiting device usage can potentially enhance academic performance. However, these relationships should be interpreted cautiously due to potential confounding factors not accounted for in this analysis.

## 5) Risk Flags
- [low] no_major_risks_detected: No major data-quality risk flags.

## 6) Recommendations
- Use high-confidence findings as candidates for management hypotheses.
- Re-run analysis after reducing missingness and clarifying low-variance questions.
- Validate key findings on a holdout sample or repeated survey wave.
