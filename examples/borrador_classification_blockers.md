---
description: Non-negotiable rules for supervised classification projects (spec-driven ML)
alwaysApply: true # siempre?
---

# Classification (core)

## CORE (read first)

### General
MUST set a fixed **random_seed** everywhere possible.

### Datasets 
MUST have **validation** and **test** sets; MUST NOT allow overlap between train and validation or shared rows between train and test.

MUST ensure train precedes test when a temporal dimension exists; MUST ensure train and test come from the **same population**. The test set MUST be **representative** of the target problem; 

MUST check for **selection bias** by comparing X_train and X_test distributions using Kolmogorov-Smirnov. (TERMINAR.....)

### Feature engineering & selection
MUST fit feature-engineering artifacts (**scalers, encoders, resampling**, etc.) **on TRAIN only**; MUST NOT use validation or test data during fit.

MUST NOT use features with more than **60%** missing values. Features MUST be **legitimate** (available at inference time; e.g. do not use approved credit limit as a feature in a credit-limit model).

MUST NOT compute **Pearson correlation** using **label-encoded categorical values**.

MUST NOT use **Pearson correlation** to assess the relationship between a **categorical feature** and the **target** — regardless of whether the target is numeric or categorical.

MUST use **chi-sq** to establish significance when both feature and target are categorical; MUST always include **Cramer's V** to assess association strength, since **chi-sq** significance can be misleading with large samples when both feature and target are categorical.

Encoders/Imputers MUST handle all expected values/categories upfront; MUST NOT use an `'error'` strategy for unseen values.

MUST NOT use **Target encoding / mean encoding** excep **explicitly asked**. IF user requests using **Target encoding / mean encoding** you MUST also perform target encoding using a **k-fold cross-validation strategy** to avoid overfitting.  

Multicolinealidad (to do)

Que usan de feature selection? Vale la pena ponerlo aca?

IV - BORUTA
### Model selection
MUST avoid **overfitting** when selecting models.

MUST define a primary **success metric** and report secondary metrics. MUST include a **baseline model** and compare the final model against it.

MUST NOT use **accuracy** when the minority class to majority class ratio is smaller than **20%** (0.20); favor precision/recall/F1 or balanced accuracy instead.

MUST NOT use **AUC-ROC** as the primary decision metric when the minority class to majority class ratio is smaller than **0.01**; favor **PR-AUC/average precision** instead. PEDIR CLARIFICACION

When choosing a model, MUST prioritize **test** performance; if two models tie, MUST prioritize **interpretability**.

Final report: classification MUST break down results **per class**; regression MUST break them down **per target segment**. Classification report MUST include **error analysis** with misclassified cases.


<example title="Forbidden: correlation analysis methods">

```text
# BAD — Pearson on label-encoded categorical feature
df["city_encoded"] = df["city"].astype("category").cat.codes
correlation = df["city_encoded"].corr(df["target"])  # meaningless: arbitrary numeric order

# GOOD — categorical vs categorical target
from scipy.stats import chi2_contingency
contingency = pd.crosstab(df["city"], df["target"])
chi2, p, dof, expected = chi2_contingency(contingency)
# complement with Cramér's V for association strength

# GOOD — categorical feature vs numeric target with ANOVA
from scipy.stats import f_oneway
groups = [df.loc[df["city"] == c, "target"] for c in df["city"].unique()]
f_stat, p_value = f_oneway(*groups)
```
</example>

<example title="Forbidden: feature-engineering leakage">

```text
# BAD — scaler fit on the full dataset
scaler.fit(X_train + X_test)
X_train_scaled = scaler.transform(X_train)

# GOOD — fit on train only
scaler.fit(X_train)
X_train_scaled = scaler.transform(X_train)
X_test_scaled = scaler.transform(X_test)
```

</example>

<example title="Forbidden: illegitimate feature (data leakage)">

```text
# BAD — feature not available at prediction time
features = ["age", "customer_type", "approved_credit_limit"]  # NBO credit-limit model

# GOOD — only features known at inference time
features = ["age", "customer_type", "payment_history"]
```

</example>

<example title="Forbidden: encoder with 'error' strategy">

```text
# BAD — fails in production on new categories
encoder = OneHotEncoder(handle_unknown="error")

# GOOD — explicit strategy for unseen values
encoder = OneHotEncoder(handle_unknown="ignore")  # or explicit train-time mapping
```

</example>

## Merge checklist (anchor)

- [ ] Validation and test sets exist; no train/validation overlap or duplicate train/test rows.
- [ ] Train precedes test (if temporal dimension exists); train and test come from the same population; test set is representative; selection bias reviewed.
- [ ] Overfitting checked and controlled when selecting the final model.
- [ ] Feature-engineering artifacts (scalers, encoders, imputers) fit on TRAIN only — no validation/test data used during fit.
- [ ] No features with more than 60% missing values; all features legitimate (available at inference time).
- [ ] Encoders/imputers handle all expected values/categories upfront; no `'error'` strategy for unseen values.
- [ ] No Pearson correlation used between a categorical feature and the target (numeric or categorical); no Pearson computed on label-encoded categorical values.
- [ ] Categorical-vs-categorical association reported with chi-sq (significance) AND Cramér's V (strength) together — never chi-sq alone.
- [ ] Fixed `random_seed` set everywhere possible.
- [ ] Primary success metric defined; secondary metrics reported; baseline model included and compared against.
- [ ] Accuracy not used when the minority/majority class ratio is smaller than 20%.
- [ ] AUC-ROC not used as primary decision metric when the minority/majority class ratio is smaller than 0.01; PR-AUC/average precision used instead.
- [ ] Final model chosen by test performance; interpretability used only as a tiebreaker between comparable models.
- [ ] Final report broken down per class (classification) or per target segment (regression).
