# Deal-Win Prediction — Model Write-up

**Author:** Raj Mishra (RevOps Business Analyst)
**Platform:** Microsoft Fabric (free trial) · Spark · pandas · scikit-learn · MLflow
**Date:** 2026-06-28
**Cost:** ₹0 (ran entirely on the Fabric trial)

---

## 1. Goal
Train a machine-learning model that estimates the **probability each OPEN sales deal will be won (0–100%)**, learning from historical closed deals in the `RevOpsLakehouse`. The aim is to help leadership and reps focus effort on the deals most likely to close — sharper than stage-probability alone.

This extends the "Zero-Touch RevOps" capstone with a real, end-to-end ML pipeline.

## 2. Data
Source: `opportunities` table in `RevOpsLakehouse`, enriched with `accounts` (synthetic dataset, 2,000 deals).

| Metric | Value |
|---|---|
| Total deals | 2,000 |
| Closed deals (outcome known) | 883 |
| — Won / Lost | ~404 / ~479 |
| Win rate among closed | 45.8% |
| Open deals (to be scored) | 1,117 |

## 3. Approach (end-to-end pipeline)
1. **Load** the `opportunities` Delta table into a pandas DataFrame.
2. **Join** `segment` and `region` from `accounts` onto each deal (matched on `account_id`).
3. **Feature/label build:** train on **closed deals only**; label = `is_won`.
4. **Train/test split:** 75% train (662) / 25% test (221), `random_state=42`.
5. **Model:** `LogisticRegression`, tracked automatically with **MLflow** (experiment: `Deal-Win-Prediction`).
6. **Evaluate** with AUC on the held-out test set.
7. **Score** the 1,117 open deals and **write results back** to a new Delta table `opp_win_scores`.

## 4. Features and the fairness decision
**Features used (fair clues — known *before* a deal closes):**
`amount`, `segment`, `region`, `product_id` (categoricals one-hot encoded → 16 model columns).

**Deliberately excluded — `stage_probability` (data leakage):**
For closed deals this column is exactly `1.0` (won) or `0.0` (lost) — i.e. it *is* the label. Including it lets the model "cheat": it looks perfect in testing and fails on real open deals. Excluding it is a judgment call (a human checkpoint), not an automated one.

`sales-cycle length` was also excluded for this version: it depends on the close date, which open deals don't have yet (would be leakage / unavailable at scoring time).

## 5. Results
| Model | Features | Test AUC | Verdict |
|---|---|---|---|
| **Honest model** | amount, segment, region, product | **0.525** | ≈ coin flip — **not fit to ship** |
| Leakage demo (discarded) | + `stage_probability` alone | **1.000** | Fake-perfect — proves the trap |

- **AUC 0.525** means the model ranks a random won deal above a random lost deal only ~52.5% of the time — barely better than guessing (0.50).
- At the default cut-off the honest model predicted **zero** deals as "win" (the `precision ill-defined` warning) — concrete evidence the features carry no signal.
- Open-deal scores came back **near-uniform (~0.46–0.50)**: the model effectively says *"I can't tell these deals apart."* The slight ordering was driven entirely by `amount` — noise, not insight.

**Why so weak?** This is *synthetic* practice data where the win/loss outcome was generated essentially at random with respect to the available features. A model can only surface a signal that genuinely exists — so a coin-flip result here is the *correct, truthful* outcome, not a bug.

## 6. Honest conclusion
**Do not deploy this model.** With AUC ≈ 0.50, the scores are not reliable enough to guide rep effort; shipping them would misdirect attention and erode trust in RevOps analytics. The value delivered is the **working, reusable pipeline** and the **discipline to reject a model that isn't good enough** — exactly what should happen on real data with no signal.

## 7. What would make this work on real CRM data
- **Engagement features** from the `activities` table: number of calls/emails/meetings/demos, recency, and trend.
- **Velocity features:** days-in-current-stage, deal age (a leakage-safe version of cycle length).
- **Rep & account context:** rep quota attainment / tenure, account industry, prior won deals with the account.
- **Commercial signals:** discount %, number of stakeholders, competitor presence, product mix.
- **Modeling hygiene:** feature **scaling** (e.g. `StandardScaler` in a `Pipeline`) so large columns like `amount` don't dominate; try tree-based models (e.g. gradient boosting); **calibrate** probabilities; and keep watching for leakage.

## 8. Deliverables
- This write-up.
- Fabric notebook (`.ipynb`) — exported to the capstone GitHub repo.
- MLflow experiment `Deal-Win-Prediction` (logged run with metrics).
- Lakehouse table `opp_win_scores` (1,117 scored open deals).
- (Optional) Power BI "Top 10 open deals by win probability" view.

## 9. Key lesson (RevOps takeaway)
**Leakage is the #1 trap in predictive RevOps.** If one feature gives a near-perfect score, be suspicious — it's probably peeking at the answer (e.g. `close_reason`, `contract_signed_date`, a probability set only *after* closing). Validate honestly on held-out data, and be willing to say *"no usable signal"* rather than dressing up noise.
