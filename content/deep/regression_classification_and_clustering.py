# -*- coding: utf-8 -*-
PAGE = {'title': 'Regression, classification and clustering', 'standfirst': 'The three shapes of a modelling problem, and the toolkit that handles each without leaking the answer or lying about the error.', 'what': {'plain': 'Regression predicts a number, classification predicts a class or a probability, and clustering finds groups when there is no label. The same table can support all three, and the choice comes from the decision, not from the algorithm.', 'picture': 'An order table with value, category, discount and customer age supports three questions: how much will this customer spend (regression), will they churn (classification), and what kinds of customers are there (clustering). Each needs a different split, metric and sanity check.', 'aside': 'On tabular data, gradient boosting still beats most deep learning, and a well-regularised linear model beats both when the data is small and the explanation matters.'}, 'why': {'problem': 'Most modelling failures are not algorithm failures: the split leaked, the metric did not match the decision, or the probability was never calibrated so the threshold means nothing. The toolkit exists to make each of those visible.', 'before': 'Before gradient boosting libraries, tabular work was linear models and hand-written rules, and the interpretability was free. The trade now is that you can fit a better model in an afternoon, so the discipline of validation and calibration matters more, not less.', 'aside': 'In an interview, the modelling question is usually a test of whether you check the split and the metric before naming an algorithm.'}, 'concepts': [{'name': 'Linear regression, and reading the coefficients', 'body': "Linear regression fits a coefficient per feature, and each coefficient is 'the change in the target for a one-unit change in that feature, holding the others fixed'. That sentence is the whole value and the whole trap: holding the others fixed is often impossible in real data.", 'code': 'from sklearn.linear_model import LinearRegression\nm = LinearRegression().fit(X_train, y_train)\nfor name, c in sorted(zip(X.columns, m.coef_), key=lambda t: -abs(t[1]))[:5]:\n    print(f"{name}: {c:+.2f} per unit")\n\n# interpretation needs units and context:\n# "+0.42 per rupee of discount" is not a lever if discounts are set after the order'}, {'name': 'Logistic regression: probabilities, not classes', 'body': 'Logistic regression models the log-odds of the positive class and squashes it into a probability with the sigmoid. Predicting a probability is the point: you can choose a threshold from costs, which a hard 0/1 classifier does not let you do.', 'code': 'from sklearn.linear_model import LogisticRegression\nm = LogisticRegression(max_iter=1000, class_weight="balanced").fit(X_train, y_train)\np = m.predict_proba(X_test)[:, 1]      # a probability, threshold later\n\n# coefficients are log-odds: exp(coef) is the odds multiplier per unit\nprint(dict(zip(X.columns, np.exp(m.coef_[0]).round(2))))'}, {'name': 'Regularisation: ridge, lasso, and why many columns need it', 'body': 'With many correlated columns, plain regression assigns huge opposing coefficients that fit the training set and generalise badly. Ridge shrinks them, lasso pushes some to exactly zero, and elastic net does both; the strength is a hyperparameter you tune on held-out data.', 'code': 'from sklearn.linear_model import RidgeCV, LassoCV\nridge = RidgeCV(alphas=np.logspace(-3, 3, 20)).fit(X_train, y_train)\nlasso = LassoCV(cv=5).fit(X_train, y_train)\nprint("kept", (lasso.coef_ != 0).sum(), "of", X.shape[1], "features")\n\n# standardise first: a penalty on unstandardised features punishes units, not relevance'}, {'name': 'Trees and gradient boosting on tabular data', 'body': 'A single tree splits on thresholds and is easy to read but unstable; a boosted forest of shallow trees is what actually wins on tabular problems. Depth and learning rate control how much it can memorise, and early stopping decides when to stop.', 'code': 'from sklearn.ensemble import HistGradientBoostingRegressor\nm = HistGradientBoostingRegressor(max_depth=4, learning_rate=0.06,\n                                  early_stopping=True, validation_fraction=0.15).fit(X_train, y_train)\nprint(m.n_iter_, "trees actually used")     # early stopping chose this\n\n# importance is a hint, not proof: check permutation importance on held-out data'}, {'name': 'Encoding categoricals without leaking', 'body': 'One-hot encoding is safe and explodes with high cardinality; target encoding is compact and leaks the target if it is computed before the split. Do target encoding inside cross-validation folds, or use out-of-fold values, and always keep an unseen-category fallback.', 'code': '# safe: fit the encoder on the training fold only\nfrom category_encoders import TargetEncoder\nenc = TargetEncoder(cols=["pincode"]).fit(X_train, y_train)\nX_train_e = enc.transform(X_train)\nX_test_e = enc.transform(X_test)        # unseen pincodes -> global mean\n\n# wrong: encoding on the full table before splitting -> the target leaks into a feature'}, {'name': 'Regression metrics, and when each lies', 'body': "MAE is the average absolute error in the target's units and is what most businesses mean. RMSE punishes large errors, so a few big misses dominate it. MAPE explodes when the target is near zero, which makes it useless for sparse demand.", 'code': 'from sklearn.metrics import mean_absolute_error, mean_squared_error\nmae = mean_absolute_error(y_test, preds)          # rupees, interpretable\nrmse = mean_squared_error(y_test, preds) ** 0.5   # rupees, large errors weighted\n\n# MAPE on orders with zeros:\n# y = [0, 100], pred = [10, 110] -> MAPE is undefined or 200% depending on the guard'}, {'name': 'Calibration: making a probability mean something', 'body': 'A model can rank well and still be badly calibrated: it says 0.8 for a group that churns 0.4 of the time. Calibration fixes the numbers with a monotone mapping fitted on held-out data, and without it a threshold is a guess.', 'code': 'from sklearn.calibration import CalibratedClassifierCV, calibration_curve\ncal = CalibratedClassifierCV(base_model, method="isotonic", cv=3).fit(X_train, y_train)\nfrac, mean_pred = calibration_curve(y_test, cal.predict_proba(X_test)[:, 1], n_bins=10)\n# plot frac against mean_pred: points on the diagonal mean calibrated\n\n# AUC unchanged by calibration; the threshold\'s meaning is not'}, {'name': 'Clustering a real table', 'body': 'Clustering needs scaled features, a distance that makes sense for the data, and a decision about k. On RFM-style customer tables the useful output is three to six segments a team can name and treat differently, not the mathematically optimal partition.', 'code': 'from sklearn.preprocessing import StandardScaler\nfrom sklearn.cluster import KMeans\nXs = StandardScaler().fit_transform(rfm[["recency", "frequency", "monetary"]])\nkm = KMeans(n_clusters=4, n_init=10, random_state=0).fit(Xs)\nrfm["segment"] = km.labels_\nprint(rfm.groupby("segment")[["recency", "frequency", "monetary"]].mean().round(1))'}], 'worked': [{'title': 'Predicting order value, with the metric chosen first', 'problem': 'Marketing wants to know what a customer will spend next month, to decide who gets a voucher. The error that matters is being wrong by a lot on a few people, or wrong by a little on everyone?', 'steps': [{'text': 'Decide what a wrong prediction costs before choosing the metric: a voucher to a low spender is cheap, a missed high spender is expensive.', 'code': '# asymmetric cost -> weight large errors, so RMSE or a quantile loss\n# symmetric cost -> MAE is the honest number'}, {'text': 'Build features from history only, and split by time.', 'code': 'feats = rfm(cutoff)          # recency, frequency, monetary, category share\ntrain = rows[cutoff < "2026-06-01"]; test = rows[cutoff >= "2026-06-01"]'}, {'text': 'Fit a linear baseline and a boosted model, then compare on MAE and RMSE together.', 'code': '# linear: MAE 410, RMSE 980\n# boosted: MAE 372, RMSE 760 -> better on both, and the gap is mostly big spenders'}, {'text': 'Read the errors rather than the score: who is being under-predicted, and does that matter for the voucher decision?', 'code': 'under = test[preds < y_test * 0.5]\nprint(under.describe())    # under-predicted: first-time buyers with one large order'}, {'text': 'Report the number in business terms, and state the decision it supports.', 'code': '# "within 372 rupees on average; under-predicts one-time big buyers"\n# -> do not use the score alone to exclude anyone from the voucher'}], 'final': 'A model judged on the metric the decision needs, with the error pattern named and a stated limit on how the score may be used.'}, {'title': 'A churn probability you can threshold', 'problem': 'The team wants to email the top 20 percent by risk. The model ranks well, but when they set a 0.7 threshold almost nobody is above it, and the campaign misses.', 'steps': [{'text': 'Check calibration before touching the threshold: bin the predictions and compare to actual rates.', 'code': 'frac, mean_pred = calibration_curve(y_test, p, n_bins=10)\n# predicted 0.7 bin actually churns at 0.38 -> badly over-confident'}, {'text': 'Calibrate on held-out data with isotonic regression, and re-check the curve.', 'code': 'cal = CalibratedClassifierCV(model, method="isotonic", cv=3).fit(X_train, y_train)'}, {'text': "Choose the threshold from the campaign's capacity, then read precision and recall at that point.", 'code': 'k = int(0.2 * len(y_test))                  # top 20 percent by risk\nthr = np.sort(cal.predict_proba(X_test)[:, 1])[-k]\nprint(thr, precision_score(y_test, p_cal > thr), recall_score(y_test, p_cal > thr))'}, {'text': 'Report the threshold with its meaning, and monitor the calibration monthly.', 'code': '# "0.31 means a 31% chance of churn in 120 days, calibrated on 6 months of data"'}], 'final': 'A probability a campaign can act on, with a threshold tied to capacity rather than a default, and a calibration check that runs every month.'}, {'title': 'Segments marketing can name and treat differently', 'problem': "A brand wants customer segments. The previous attempt produced seven clusters with names like 'Cluster 3' and nobody used them.", 'steps': [{'text': 'Start from three interpretable features: recency, frequency, monetary value.', 'code': 'rfm = df.groupby("customer").agg(recency=("days_ago", "min"), frequency=("order_id", "count"), monetary=("amount", "sum"))'}, {'text': 'Scale them, because monetary value is in thousands and recency in days.', 'code': 'Xs = StandardScaler().fit_transform(rfm)'}, {'text': 'Fit k=4, then read the segment means and name each from the numbers.', 'code': '# 0: recent, frequent, high value -> "regulars"\n# 1: recent, low frequency      -> "new"\n# 2: old, was frequent          -> "lapsed regulars"\n# 3: old, one order             -> "one-and-done"'}, {'text': 'Check stability across seeds, then translate into treatments.', 'code': '# regulars: early access; new: onboarding series; lapsed: win-back; one-and-done: exit survey'}], 'final': 'Four named segments with a treatment each, stable across runs. The value is the treatment, not the partition.'}], 'mistakes': [{'title': 'Reading coefficients as causes', 'wrong': '# "discount increases order value by 42 rupees per rupee"\ncoef["discount"] = 0.42', 'right': 'coefficients describe association given the other features; test a change with an experiment', 'why': 'A coefficient is conditional on the model and the features in it, and discounts are often set after the order value is known. You find it when a campaign built on the coefficient does nothing, or costs more than it returns. Use coefficients to describe and to sanity-check, and use an A/B test to decide.'}, {'title': 'Target encoding before the split', 'wrong': 'X["pincode_te"] = X.groupby("pincode")["y"].transform("mean")\nX_train, X_test = train_test_split(X)', 'right': 'fit the encoder inside each training fold, and map the test set with it', 'why': 'The encoded column contains the target for every row, including the test rows, so the model has seen the answer. You find it as a score that is excellent offline and flat in production, especially on high-cardinality columns. Encode inside folds, or use out-of-fold values, and keep an unseen-category fallback.'}, {'title': 'Optimising RMSE when the business needs MAE', 'wrong': '# tuned to minimise RMSE, then reported as "average error"', 'right': 'choose the loss from the cost of errors, and report the metric the decision uses', 'why': 'RMSE squares the errors, so a model tuned on it will chase a few outliers and be worse on the typical case. You find it when the average error is worse than a simpler model the team rejected, while RMSE looked better. Pick the loss that matches the cost, and report both numbers.'}, {'title': 'Reporting AUC when the decision needs a probability', 'wrong': 'print(roc_auc_score(y_test, p))   # 0.82, and no threshold in sight', 'right': 'calibration curve, then precision and recall at the threshold you will ship', 'why': 'AUC measures ranking, and it is unchanged by any monotone distortion of the probabilities, so a badly calibrated model scores identically. You find it when a 0.7 threshold flags almost nobody, or flags everybody. Calibrate, then report the confusion matrix at the shipped threshold.'}], 'interview': [{'q': 'How do you choose between regression, classification and clustering?', 'a': "From the decision. If the answer is an amount, it is regression; if it is a class or a probability you will threshold, classification; if there is no label and you are exploring structure, clustering. I would also check whether the business question can be reframed, because 'who will spend a lot' can be either a regression or a classification at a threshold."}, {'q': 'How do you interpret a linear regression coefficient?', 'a': "The expected change in the target for a one-unit change in that feature, holding the others fixed, in the target's units. The caveat is the holding-fixed part, which is often impossible, and that it is association rather than causation. For decisions I would run an experiment instead."}, {'q': 'Why use logistic regression instead of a classifier that outputs 0/1?', 'a': 'Because a probability lets you choose the threshold from costs and capacity, and lets you calibrate. A hard classifier hides that choice inside the model. Logistic regression is also interpretable through log-odds and is a strong baseline on tabular data.'}, {'q': 'Ridge versus lasso?', 'a': 'Ridge shrinks coefficients toward zero and handles correlated features gracefully; lasso pushes some to exactly zero, which gives feature selection but is unstable with correlated columns. Elastic net combines them. I standardise features first and pick the strength by cross-validation.'}, {'q': 'Why does gradient boosting win on tabular data?', 'a': 'It captures non-linearities and interactions without you specifying them, handles mixed feature types, and is robust to monotone transforms. It also trains fast on a few hundred thousand rows. The cost is that it is harder to explain and needs early stopping to avoid memorising.'}, {'q': 'How do you handle a categorical with 500 levels?', 'a': "One-hot explodes, so I use target encoding computed inside folds or out-of-fold, with smoothing and a fallback for unseen levels. Alternatively, frequency encoding or grouping rare levels into 'other'. The leakage risk is the thing to get right."}, {'q': 'MAE versus RMSE, which do you report?', 'a': "Both, and I choose the loss from the cost of errors. MAE is the typical error in the target's units and is what most businesses mean; RMSE weights large errors more. If a big miss is much worse than many small ones, RMSE is the honest objective."}, {'q': 'What does calibration mean and why does it matter?', 'a': "A calibrated model's predicted probability matches the observed frequency: of the customers it scores 0.3, about 30 percent churn. It matters because thresholds and expected-value calculations depend on the number meaning something. Isotonic or Platt scaling fitted on held-out data fixes it, and AUC does not notice."}, {'q': 'How do you pick k for customer segmentation?', 'a': 'From what the business can act on and from stability, not from an elbow chart alone. I try three to six, read the segment means, name them, and check that the assignment survives different seeds. If two segments get the same treatment, they should be one segment.'}, {'q': 'What would make you distrust a model that scores 0.95?', 'a': 'A leak: a random split on time-ordered data, a feature written after the outcome, or target encoding done before the split. I would audit feature timestamps, re-split by time, and compare against a naive baseline. A score far above the baseline is a warning until proven otherwise.'}], 'practice': [{'task': 'Predict next-month order value on any order table, choosing the metric from a stated cost of errors.', 'good': 'A time-based split, a linear baseline and a boosted model compared on MAE and RMSE, the error pattern described (who is under-predicted), and a stated limit on how the score may be used.'}, {'task': 'Produce a churn probability that is calibrated, and choose the threshold from a campaign capacity of 20 percent.', 'good': 'A calibration curve before and after, the threshold and its meaning, precision and recall at that point, and a monthly calibration check. A good answer explains why AUC alone was not enough.'}, {'task': 'Segment customers into named groups with a treatment each, and prove the segments are stable.', 'good': 'Scaled RFM features, k chosen from what can be acted on, segment means, names, a stability check across seeds, and the treatment per segment. A good answer says which segment it would drop.'}], 'next': [('scikit-learn, linear models', 'https://scikit-learn.org/stable/modules/linear_model.html'), ('scikit-learn, probability calibration', 'https://scikit-learn.org/stable/modules/calibration.html'), ('HistGradientBoosting documentation', 'https://scikit-learn.org/stable/modules/ensemble.html#histogram-based-gradient-boosting'), ('Category encoders documentation', 'https://contrib.scikit-learn.org/category_encoders/')]}

# Full rewrite: the page carried eight one-paragraph concepts at about 250 characters
# each, with samples that used data defined nowhere. These are the same eight, at the
# depth the rest of the site keeps, plus the concepts the page was missing.
PAGE["concepts"] = [
 {"name": "Linear regression: what a coefficient means",
  "body": "Linear regression chooses the coefficients that minimise squared error, and each coefficient is the change in the target for a one-unit change in that feature while every other feature stays fixed. That clause is the whole value and the whole trap. It is true of the model and false of the world whenever features move together, so a coefficient is a description of this data, not a lever. Read the units out loud before you believe a number: rupees per extra visit is a sentence someone can argue with, a coefficient of 40.2 is not. Report fit on data the model never saw, and use R-squared as the share of variance explained, never as a percentage of predictions that were right. A negative sign on a feature that should help is the fastest signal that two columns are carrying the same information.",
  "code": r'''import numpy as np, pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import train_test_split

rng = np.random.default_rng(0)
n = 400
df = pd.DataFrame({
    "discount": rng.uniform(0, 30, n),
    "visits": rng.poisson(4, n),
    "age": rng.integers(18, 70, n),
})
df["spend"] = 200 + 12 * df["discount"] + 40 * df["visits"] + rng.normal(0, 50, n)

X, y = df[["discount", "visits", "age"]], df["spend"]
X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.25, random_state=0)

m = LinearRegression().fit(X_tr, y_tr)
for name, c in sorted(zip(X.columns, m.coef_), key=lambda t: -abs(t[1])):
    print(f"{name}: {c:+.2f} per unit")     # discount near +12, visits near +40, age near 0
print("R2 on held out:", round(m.score(X_te, y_te), 3))''',
  "lang": "python"},
 {"name": "Logistic regression: probabilities, not labels",
  "body": 'Logistic regression models the log-odds of the positive class as a linear function of the features and squashes the result through the sigmoid, so the output is a probability and the coefficients are log-odds: exp(coefficient) is the multiplier on the odds per unit. Keeping the probability is the point, because the threshold is a business decision made from costs, not a property of the model. A fraud team that reviews ten cases a day wants the top ten by probability, not everything above 0.5. Read the confusion matrix at two or three thresholds and pick one; report precision and recall at that threshold rather than a single accuracy, which hides everything when the positive class is rare. The trap is treating the output as a label: a team that only ever sees yes and no cannot tell a confident 0.9 from a borderline 0.51, and cannot change its mind about the trade-off without retraining.',
  "code": r'''import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split

rng = np.random.default_rng(1)
n = 4000
df = pd.DataFrame({"visits": rng.poisson(3, n), "days_since": rng.integers(0, 120, n)})
logit = -3 + 0.8 * df["visits"] - 0.03 * df["days_since"]
df["churn"] = rng.random(n) < 1 / (1 + np.exp(-logit))

X_tr, X_te, y_tr, y_te = train_test_split(
    df[["visits", "days_since"]], df["churn"], test_size=0.25, random_state=0, stratify=df["churn"])

m = LogisticRegression(max_iter=1000).fit(X_tr, y_tr)
p = m.predict_proba(X_te)[:, 1]                 # a probability, threshold later
print("mean predicted", round(p.mean(), 3), "actual", round(y_te.mean(), 3))
print("odds multipliers", dict(zip(X_tr.columns, np.exp(m.coef_[0]).round(2))))

for t in (0.3, 0.5, 0.7):
    flag = p >= t
    precision = y_te[flag].mean() if flag.sum() else 0.0
    print(f"threshold {t}: flagged {flag.sum()}, precision {precision:.2f}")''',
  "lang": "python"},
 {"name": "Regularisation: ridge, lasso and why many columns need it",
  "body": "With many correlated columns, ordinary least squares assigns large opposing coefficients that fit the training rows and generalise badly: the model is using the cancellation between two features as a signal. Ridge adds a penalty on the squared size of the coefficients, which shrinks them toward each other and keeps every column. Lasso penalises the absolute size, which pushes some coefficients to exactly zero and therefore selects features. Elastic net mixes the two, which is what you want when the columns arrive in groups. The penalty is a hyperparameter, chosen by cross-validation on held-out folds, and the features must be standardised first, because a penalty applied to raw units punishes a feature for being measured in paise rather than rupees.",
  "code": r'''import numpy as np, pandas as pd
from sklearn.linear_model import RidgeCV, LassoCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

rng = np.random.default_rng(2)
n, p = 300, 40
X = pd.DataFrame(rng.normal(size=(n, p)), columns=[f"f{i}" for i in range(p)])
y = 3 * X["f0"] - 2 * X["f1"] + rng.normal(0, 1, n)      # only two features matter

ridge = make_pipeline(StandardScaler(), RidgeCV(alphas=np.logspace(-3, 3, 20))).fit(X, y)
lasso = make_pipeline(StandardScaler(), LassoCV(cv=5)).fit(X, y)

print("ridge alpha", round(ridge[-1].alpha_, 3))
print("lasso kept", int((lasso[-1].coef_ != 0).sum()), "of", p)
print("lasso picked", [X.columns[i] for i in np.flatnonzero(lasso[-1].coef_)])''',
  "lang": "python"},
 {"name": "Trees and gradient boosting on tabular data",
  "body": 'A single decision tree splits on thresholds and is easy to read, but it is unstable: a different sample gives a different tree, and grown deep it memorises the training rows. A boosted ensemble of shallow trees is what usually wins on tabular data, because each tree corrects the errors of the ones before it. Depth, learning rate and the number of trees control how much the model can memorise, and early stopping on a validation slice decides when to stop instead of a number someone guessed. Feature importance is a hint, not proof: gain-based importance favours high-cardinality columns, so confirm it with permutation importance on held-out data before you tell anyone which feature drives the outcome. On a table with a few thousand rows and mixed types, boosting usually beats a neural network, needs less tuning and trains in seconds, which is why it is still the default answer for tabular work.',
  "code": r'''import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.inspection import permutation_importance
from sklearn.model_selection import train_test_split

rng = np.random.default_rng(3)
n = 3000
df = pd.DataFrame({
    "visits": rng.poisson(4, n),
    "discount": rng.uniform(0, 30, n),
    "noise": rng.normal(size=n),
})
df["spend"] = (200 + 40 * df["visits"] + 12 * df["discount"]
               + (df["visits"] > 5) * 60 + rng.normal(0, 40, n))

X, y = df[["visits", "discount", "noise"]], df["spend"]
X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.25, random_state=0)

m = HistGradientBoostingRegressor(max_depth=4, learning_rate=0.06, early_stopping=True,
                                  validation_fraction=0.15, random_state=0).fit(X_tr, y_tr)
print("trees used", m.n_iter_, "test R2", round(m.score(X_te, y_te), 3))

imp = permutation_importance(m, X_te, y_te, n_repeats=5, random_state=0)
for name, v in sorted(zip(X_te.columns, imp.importances_mean), key=lambda t: -t[1]):
    print(name, round(v, 2))''',
  "lang": "python"},
 {"name": "Overfitting, bias and variance: the two ways to be wrong",
  "body": 'A model can be wrong because it is too simple to represent the pattern, which is bias, or because it has learned the noise in this particular sample, which is variance. They trade off against each other: a straight line through a curve underfits both sets, a depth-20 tree fits the training set almost perfectly and does worse on new rows. The only way to see the trade is two numbers side by side, training score and held-out score, as capacity increases. A large gap means variance, and the fixes are more data, a simpler model, regularisation or early stopping. Both scores low means bias, and the fixes are better features or a richer model, which no amount of extra data will substitute for. Cross-validation makes the picture steadier: the same capacity measured across five folds gives a mean and a spread, and a model whose held-out score moves by ten points between folds is telling you the sample is too small for the capacity.',
  "code": r'''import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeRegressor

rng = np.random.default_rng(4)
X = rng.uniform(-3, 3, size=(500, 1))
y = np.sin(X[:, 0]) * 10 + rng.normal(0, 1, 500)
X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.3, random_state=0)

for depth in (1, 3, 8, None):
    m = DecisionTreeRegressor(max_depth=depth, random_state=0).fit(X_tr, y_tr)
    print(f"depth {depth}: train {m.score(X_tr, y_tr):.2f} test {m.score(X_te, y_te):.2f}")

# depth 1 underfits both; depth 8 and None memorise the training rows and the
# held-out score falls: that gap is variance, and it is visible only because
# the two numbers are printed together''',
  "lang": "python"},
 {"name": "Multicollinearity: when two columns carry one signal",
  "body": "Multicollinearity is two or more features moving together closely enough that the model cannot separate their effects. The fit is often fine and the predictions are fine; what breaks is interpretation, because the coefficients become unstable, flip sign between samples, and can be huge with opposite signs. Detect it with a correlation matrix for pairs and a variance inflation factor for the whole set, and remember that the damage is to the story you tell, not always to the prediction. The fixes are to drop one of the pair, to combine them into a single feature such as price per square foot, or to keep both and stop quoting individual coefficients. If the question is causal, no model fixes it: you need an experiment.",
  "code": r'''import numpy as np, pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import train_test_split

rng = np.random.default_rng(5)
n = 500
rooms = rng.integers(1, 6, n)
size = rooms * 400 + rng.normal(0, 60, n)          # size and rooms move together
price = 50 * size + rng.normal(0, 2000, n)
df = pd.DataFrame({"rooms": rooms, "size": size, "price": price})

print(df[["rooms", "size"]].corr().round(2))
X_tr, X_te, y_tr, y_te = train_test_split(df[["rooms", "size"]], df["price"],
                                          test_size=0.25, random_state=0)
both = LinearRegression().fit(X_tr, y_tr)
print("both:", dict(zip(X_tr.columns, both.coef_.round(1))))   # one absorbs the other

single = LinearRegression().fit(X_tr[["size"]], y_tr)
print("size only:", round(single.coef_[0], 1),
      "test R2", round(single.score(X_te[["size"]], y_te), 3))''',
  "lang": "python"},
 {"name": "Class imbalance: what to change and what not to",
  "body": "When the positive class is one in a hundred, accuracy is a trap: predicting never is 99 percent right and useless. What you change is the decision, not the data. Start by measuring with precision, recall and average precision on the rare class, then choose a threshold from the cost of a false positive against a false negative. Class weights or resampling change what the model optimises and can help it find the rare signal, but they do not change the underlying information, and a resampled model's probabilities no longer match the real rate until you calibrate them. Keep the evaluation set at the real prevalence, or every number you report will be optimistic in a way that disappears in production. The question to ask is what a false positive costs against a false negative, because that ratio, not the prevalence, decides how the model should behave.",
  "code": r'''import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.model_selection import train_test_split

rng = np.random.default_rng(6)
n = 20000
X = pd.DataFrame({"visits": rng.poisson(3, n), "tenure": rng.integers(1, 60, n)})
prob = 1 / (1 + np.exp(-(-6 + 0.5 * X["visits"] - 0.02 * X["tenure"])))
y = rng.random(n) < prob                       # about one positive in a hundred

X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.3, random_state=0, stratify=y)
print("positive rate", round(y.mean(), 4))

for name, kw in (("plain", {}), ("weighted", {"class_weight": "balanced"})):
    m = LogisticRegression(max_iter=1000, **kw).fit(X_tr, y_tr)
    p = m.predict_proba(X_te)[:, 1]
    print(name, "average precision", round(average_precision_score(y_te, p), 3),
          "flagged at 0.5:", int((p >= 0.5).sum()))''',
  "lang": "python"},
]

PAGE["concepts"] += [
 {"name": "Residual analysis: the model's own errors tell you what it missed",
  "body": 'A residual is the difference between the truth and the prediction, and its pattern is more informative than any single score. Plot residuals against a feature and against the prediction: a curve means the model is missing a shape, a fan that widens means the error grows with size, and a few extreme values mean either a data bug or a segment the model does not represent. Group residuals by a segment you did not include, such as city or channel, and look at the mean: a residual mean that drifts from positive to negative across buckets is the model systematically over-predicting one group and under-predicting another. None of this shows up in MAE, which is exactly why it is worth the ten minutes. Do the same with time: plot residuals in the order the rows arrived, and a regime change shows up as a run of one sign rather than a random scatter.',
  "code": r'''import numpy as np, pandas as pd
from sklearn.linear_model import LinearRegression

rng = np.random.default_rng(7)
n = 600
x = rng.uniform(0, 100, n)
y = 20 + 3 * x + np.where(x > 70, 40, 0) + rng.normal(0, 10, n)   # a step a line cannot fit

m = LinearRegression().fit(x.reshape(-1, 1), y)
resid = y - m.predict(x.reshape(-1, 1))
buckets = pd.qcut(x, 5)
print(pd.DataFrame({"x": x, "resid": resid})
        .groupby(buckets, observed=True)["resid"].mean().round(1))
# the mean residual drifts by bucket: the model is missing a shape, not adding noise''',
  "lang": "python"},
 {"name": "Feature selection: fewer columns, better model",
  "body": "Feature selection is not about elegance, it is about the variance a useless column adds and the noise it lets the model fit. Three families cover the practice. Filter methods score each column on its own, with mutual information or correlation, and are fast and blind to interactions. Wrapper methods try subsets against a model, which is thorough and expensive. Embedded methods select while fitting, and lasso is the one to know: it drives useless coefficients to zero, so the model and the selection are the same step. Whatever you use, run it inside the cross-validation, because a feature chosen on the full data has already seen the test set, and keep the columns a human can defend even when a score says drop them.",
  "code": r'''import numpy as np, pandas as pd
from sklearn.feature_selection import SelectKBest, mutual_info_regression
from sklearn.linear_model import LassoCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

rng = np.random.default_rng(8)
n, p = 500, 60
X = pd.DataFrame(rng.normal(size=(n, p)), columns=[f"f{i}" for i in range(p)])
y = 2 * X["f3"] - X["f7"] + rng.normal(0, 1, n)

mi = mutual_info_regression(X, y, random_state=0)
print("filter top 3:", X.columns[np.argsort(mi)[-3:]].tolist())

lasso = make_pipeline(StandardScaler(), LassoCV(cv=5)).fit(X, y)
print("embedded kept", int((lasso[-1].coef_ != 0).sum()), "of", p)

kbest = SelectKBest(mutual_info_regression, k=5).fit_transform(X, y)
print("kbest shape", kbest.shape)''',
  "lang": "python"},
 {"name": "Regression metrics: MAE, RMSE, MAPE and when each lies",
  "body": "MAE is the average absolute error in the target's own units, which is what most businesses mean by being wrong. RMSE is the square root of the mean squared error, so a few large misses dominate it; use it when big errors are disproportionately bad, and say so. MAPE divides by the target, which makes it comparable across products and undefined wherever the target is zero, so it is the wrong metric for intermittent demand. R-squared is the share of variance explained, and it can be negative on held-out data when the model is worse than predicting the mean. Report the metric in the unit a person can act on, on rows the model never saw, and name the error you care about most before comparing models. Whichever you pick, compare models on the same rows and the same metric, and keep the per-segment error, because an average that looks acceptable often hides one group that is always wrong.",
  "code": r'''import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

y = np.array([0, 100, 250, 1000])
pred = np.array([10, 110, 200, 1600])

print("MAE", round(mean_absolute_error(y, pred), 1))
print("RMSE", round(mean_squared_error(y, pred) ** 0.5, 1))   # the 1000 row dominates
print("R2", round(r2_score(y, pred), 3))

mask = y != 0
print("MAPE on non-zero rows", round((np.abs((y - pred) / y)[mask]).mean() * 100, 1), "%")
# dividing by the zero row would make MAPE infinite, which is why it is excluded here''',
  "lang": "python"},
 {"name": "Calibration: making a probability mean something",
  "body": 'A model can rank perfectly and still be badly calibrated: it says 0.8 for a group that churns 0.4 of the time, so every threshold you pick from that number is wrong. Calibration fits a monotone mapping, usually Platt scaling for a small set or isotonic regression for a larger one, on data the model did not train on, and it changes the probabilities without changing the ranking, so AUC stays the same and the decisions get better. Check it with a reliability curve: bucket the predictions, and plot the observed rate against the mean predicted probability. A random forest is the usual offender, because its averaged votes sit away from 0 and 1; logistic regression is usually close to calibrated already. The reliability curve also tells you whether a model is over-confident, which is the failure that makes a threshold look safe when it is not.',
  "code": r'''import numpy as np, pandas as pd
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split

rng = np.random.default_rng(9)
n = 4000
X = pd.DataFrame({"a": rng.normal(size=n), "b": rng.normal(size=n)})
y = rng.random(n) < 1 / (1 + np.exp(-(1.5 * X["a"] - X["b"])))
X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.3, random_state=0, stratify=y)

rf = RandomForestClassifier(n_estimators=200, min_samples_leaf=20, random_state=0).fit(X_tr, y_tr)
cal = CalibratedClassifierCV(
    RandomForestClassifier(n_estimators=200, min_samples_leaf=20, random_state=0),
    method="isotonic", cv=3).fit(X_tr, y_tr)

for name, m in (("raw", rf), ("calibrated", cal)):
    frac, mean_pred = calibration_curve(y_te, m.predict_proba(X_te)[:, 1], n_bins=5)
    print(name, "predicted", mean_pred.round(2), "observed", frac.round(2))''',
  "lang": "python"},
 {"name": "Encoding categoricals without leaking the target",
  "body": "One-hot encoding is safe and explodes when a column has thousands of values: a pincode column becomes thousands of sparse columns and the model learns nothing from most of them. Target encoding replaces each category with the mean target for that category, which is compact and powerful, and it leaks the answer if you compute it on the whole table before splitting, because each row's own target is inside its own encoding. The safe pattern is out-of-fold: split first, compute the means on the other folds, map them onto the held-out fold, and use a global mean for categories the model has never seen. The same discipline applies to any encoding that reads the target. Frequency and count encodings are the other workhorses: they carry no target, so they cannot leak, and they let a tree separate a rare category from a common one without thousands of columns.",
  "code": r'''import numpy as np, pandas as pd
from sklearn.model_selection import KFold

rng = np.random.default_rng(10)
n = 3000
pincodes = [f"40{i:03d}" for i in range(50)]
df = pd.DataFrame({"pincode": rng.choice(pincodes, n)})
effect = dict(zip(pincodes, rng.normal(0, 1, len(pincodes))))
df["churn"] = (df["pincode"].map(effect) + rng.normal(0, 1, n)) > 0.5

df["pincode_te"] = np.nan
for tr, te in KFold(5, shuffle=True, random_state=0).split(df):
    means = df.iloc[tr].groupby("pincode")["churn"].mean()
    df.loc[df.index[te], "pincode_te"] = df.iloc[te]["pincode"].map(means)

df["pincode_te"] = df["pincode_te"].fillna(df["churn"].mean())   # unseen category fallback
print(df[["pincode", "churn", "pincode_te"]].head().round(3))''',
  "lang": "python"},
 {"name": "Clustering a real table: k-means and choosing k",
  "body": "k-means partitions rows into k groups by minimising the distance from each row to its group's centre, which means it assumes round, similarly sized clusters and a distance that makes sense. Scale the features first, or a monetary column measured in thousands will decide the clusters on its own. Choosing k is where most answers go wrong: inertia always falls as k rises, so the elbow is a hint, not an answer. Use silhouette to compare candidate values, then pick the k whose segments someone can name and act on, because a segmentation nobody uses is a failed model however good its score. On RFM-style customer tables three to six segments is usually the useful range. k-means also needs a seed and n_init, because it converges to a local optimum, and reporting the result of one random start is how two people get two different segmentations from the same table.",
  "code": r'''import numpy as np, pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

rng = np.random.default_rng(11)
n = 600
rfm = pd.DataFrame({
    "recency": rng.gamma(2, 10, n),
    "frequency": rng.poisson(6, n),
    "monetary": rng.gamma(2, 500, n),
})
Xs = StandardScaler().fit_transform(rfm)

for k in (2, 3, 4, 5, 6):
    km = KMeans(n_clusters=k, n_init=10, random_state=0).fit(Xs)
    print(k, "inertia", round(km.inertia_), "silhouette", round(silhouette_score(Xs, km.labels_), 3))

km = KMeans(n_clusters=4, n_init=10, random_state=0).fit(Xs)
rfm["segment"] = km.labels_
print(rfm.groupby("segment")[["recency", "frequency", "monetary"]].mean().round(1))''',
  "lang": "python"},
]

PAGE["concepts"] += [
 {"name": "DBSCAN: clusters as dense regions, noise as a first-class answer",
  "body": 'DBSCAN grows a cluster from every point that has at least min_samples neighbours within eps, and labels everything it cannot reach as noise. That gives it three properties k-means lacks: it finds clusters of any shape, it does not need k, and it tells you which points belong to nothing. The cost is that eps and min_samples are the real model, and they depend on scale, so standardise first and look at the k-distance plot to choose eps. It struggles when clusters have very different densities, because one eps cannot serve both. In fraud or anomaly work the noise label is often the output you wanted: the points that fit no pattern. Choose eps from the sorted k-distances: the knee of that curve is the radius where points stop having enough neighbours, and it is a measurement rather than a guess.',
  "code": r'''import numpy as np, pandas as pd
from sklearn.cluster import DBSCAN
from sklearn.preprocessing import StandardScaler

rng = np.random.default_rng(12)
a = rng.normal([0, 0], 0.5, size=(200, 2))
b = rng.normal([5, 5], 0.6, size=(120, 2))
scattered = rng.uniform(-2, 8, size=(30, 2))            # points that belong to nothing
X = StandardScaler().fit_transform(np.vstack([a, b, scattered]))

labels = DBSCAN(eps=0.4, min_samples=8).fit_predict(X)
print(pd.Series(labels).value_counts().sort_index())
# -1 is noise, and counting it is part of the answer, not a failure of the run''',
  "lang": "python"},
 {"name": "Hierarchical clustering and the dendrogram",
  "body": "Hierarchical clustering builds a tree instead of a flat partition: it starts with every point alone and repeatedly merges the two closest groups, or splits from one group down, recording the distance at which each merge happened. The dendrogram is that history, and cutting it at a height gives you a clustering, which means you can look at several k without refitting. Ward linkage merges the pair that increases within-cluster variance least, which behaves well on scaled numeric data; single linkage chains along the nearest points and is right for elongated shapes. The cost is memory and time that grow with the square of the rows, so it is for hundreds or a few thousand rows, and for the picture as much as the labels.",
  "code": r'''import numpy as np
from scipy.cluster.hierarchy import fcluster, linkage
from sklearn.preprocessing import StandardScaler

rng = np.random.default_rng(13)
X = np.vstack([rng.normal([0, 0], 0.4, (40, 2)), rng.normal([4, 4], 0.4, (40, 2))])
Z = linkage(StandardScaler().fit_transform(X), method="ward")

for k in (2, 3):
    print(k, np.bincount(fcluster(Z, k, criterion="maxclust")))

# each row of Z is a merge: group a, group b, distance, size
print("last merges", Z[-3:, 2].round(2))''',
  "lang": "python"},
 {"name": "Distance metrics: the choice that defines similarity",
  "body": 'Every clustering and every nearest-neighbour result is an opinion about what similar means, and the metric is where that opinion lives. Euclidean distance compares position, so a vector that is ten times larger is far away even when it points the same way. Cosine compares direction and ignores magnitude, which is why it is the default for text embeddings and for anything where volume is noise. Manhattan distance sums absolute differences and is more robust to one wild coordinate. Jaccard compares sets, and it is the right choice for presence and absence, such as which products a customer bought. Standardising features changes Euclidean distance as much as changing the metric does. Whatever you choose, state it with the result, because a clustering claim without a metric is a claim that cannot be checked or reproduced.',
  "code": r'''import numpy as np
from scipy.spatial.distance import cityblock, cosine, euclidean, jaccard

a = np.array([1.0, 0.0, 0.0])
b = np.array([10.0, 0.0, 0.0])          # same direction, ten times the magnitude

print("euclidean", euclidean(a, b))     # 9.0: far apart by position
print("cosine", round(cosine(a, b), 3)) # 0.0: identical direction
print("manhattan", cityblock(a, b))     # 9.0 here, but robust to one wild coordinate

print("jaccard", round(jaccard([1, 1, 0, 0], [1, 0, 1, 0]), 3))   # 2 of 3 union bits differ''',
  "lang": "python"},
 {"name": "Evaluating clusters when there are no labels",
  "body": "There is no accuracy for clustering, because there is no ground truth to compare against. What you can measure is internal: silhouette compares each point's distance to its own cluster against the nearest other cluster, and Davies-Bouldin averages the worst ratio of spread to separation, lower being better. Both reward compact, separated groups and both can be gamed by a large k, so compare candidates at the same scale and on the same data. The rest of the evaluation is human: are the segments stable across a resample, do they differ on something the business cares about, and can someone name each one in a sentence. A clustering that scores well and means nothing is the common failure. Stability is the cheapest external check: cluster a bootstrap sample and measure how often two rows land together, and a partition that survives resampling is one worth presenting.",
  "code": r'''import numpy as np
from sklearn.cluster import KMeans
from sklearn.datasets import make_blobs
from sklearn.metrics import davies_bouldin_score, silhouette_score

X, _ = make_blobs(n_samples=600, centers=4, cluster_std=0.8, random_state=0)

for k in (4, 9):
    labels = KMeans(n_clusters=k, n_init=10, random_state=0).fit_predict(X)
    print(k, "silhouette", round(silhouette_score(X, labels), 3),
          "davies-bouldin", round(davies_bouldin_score(X, labels), 3))
# the larger k is not better, and the two scores agree about which partition is tighter''',
  "lang": "python"},
 {"name": "Dimensionality reduction: PCA for structure, t-SNE for a picture",
  "body": 'PCA finds the directions in which the data varies most, in order, and projects onto the first few; the components are uncorrelated and the explained variance tells you how much you kept. It is linear, fast, deterministic, and safe to use as features or as a compression step before a model. t-SNE and UMAP are for visualisation: they preserve local neighbourhoods so clusters look separated on a two-dimensional plot, at the cost of global distances, which are meaningless in the output. Never feed t-SNE coordinates into a model and never read cluster sizes off a t-SNE plot, because both are artefacts of the algorithm. Use PCA or UMAP when you need features, t-SNE when you need to see. For visualisation, UMAP is usually faster and keeps more of the global shape than t-SNE, at the cost of a few hyperparameters and a result that still should not be measured.',
  "code": r'''import numpy as np, pandas as pd
from sklearn.decomposition import PCA
from sklearn.manifold import TSNE
from sklearn.preprocessing import StandardScaler

rng = np.random.default_rng(14)
X = pd.DataFrame(rng.normal(size=(500, 20)))
X.iloc[:, 1] = X.iloc[:, 0] * 2 + rng.normal(0, 0.1, 500)     # one near-duplicate column

Z = StandardScaler().fit_transform(X)
pca = PCA(n_components=5).fit(Z)
print("explained", pca.explained_variance_ratio_.round(3))
cum = np.cumsum(pca.explained_variance_ratio_)
print("components for 90 percent of variance:", int(np.searchsorted(cum, 0.9) + 1))

small = TSNE(n_components=2, perplexity=30, random_state=0).fit_transform(Z)
print("tsne shape", small.shape)      # a picture, not a feature set''',
  "lang": "python"},
 {"name": "Drift and retraining: the model is a snapshot of a moving world",
  "body": "A model learns a relationship at a moment, and the world moves: prices change, a competitor launches, a pandemic rewrites behaviour, a pipeline starts sending a field in a different unit. Data drift is the inputs moving, concept drift is the relationship itself changing, and both end with a model that is confidently wrong. Monitor three things: the distribution of each important feature against the training set, the distribution of predictions, and the realised error once the outcome arrives. A two-sample test such as Kolmogorov-Smirnov on a feature is enough to alert, and a dashboard of feature means over time catches the rest. Retraining needs a trigger and a guard: retrain on a schedule or on drift, then compare the new model to the old one on the same held-out period before it takes traffic.",
  "code": r'''import numpy as np, pandas as pd
from scipy.stats import ks_2samp

rng = np.random.default_rng(15)
train = pd.Series(rng.normal(50, 10, 2000), name="order_value")
live = pd.Series(rng.normal(58, 14, 500), name="order_value")

stat, p = ks_2samp(train, live)
print("KS", round(stat, 3), "p", round(p, 5))
print("train mean", round(train.mean(), 1), "live mean", round(live.mean(), 1))

# alert on the input distribution, and separately on realised error once labels arrive:
# a model can be right for the wrong reason while the inputs drift quietly''',
  "lang": "python"},
]

PAGE["mistakes"] += [
 {"title": "Splitting after scaling or encoding",
  "wrong": "X = StandardScaler().fit_transform(df[features])      # the whole table\nenc = TargetEncoder(cols=[\"pincode\"]).fit(df, df[\"churn\"])\nX_tr, X_te, y_tr, y_te = train_test_split(X, df[\"churn\"], test_size=0.3)",
  "right": "X_tr, X_te, y_tr, y_te = train_test_split(df[features], df[\"churn\"], test_size=0.3)\nscaler = StandardScaler().fit(X_tr)\nX_tr, X_te = scaler.transform(X_tr), scaler.transform(X_te)",
  "why": "A scaler or a target encoder fitted on the whole table has already seen the test rows: the mean and the standard deviation include them, and a target encoding literally contains their labels. The score you get is optimistic by an amount you cannot see, and it does not survive contact with production. Split first, fit every transformation on the training fold only, and put them in a pipeline so the order cannot be forgotten."},
 {"title": "Quoting R-squared as a percentage of correct predictions",
  "wrong": "\"The model is 94 percent accurate, R2 is 0.94.\"",
  "right": "\"On held-out data the model is off by 41 rupees on average, RMSE 68, R2 0.62.\"",
  "why": "R-squared is the share of variance explained by the model, not the share of predictions that were right, and on held-out data it can even be negative. Reporting it as accuracy makes a regression look like a classifier and hides the only number a business can act on, the error in the target's units. Report MAE and RMSE on rows the model never saw, and keep R-squared as the comparison between models."},
 {"title": "Reading a coefficient as a causal effect",
  "wrong": "\"Discounts add 12 rupees of spend per unit, so raise the discount.\"",
  "right": "\"Discount and spend move together in this data; the causal size needs an experiment, because discounts are given to customers already likely to buy.\"",
  "why": "A coefficient holds the other features fixed, and in observational data the other features include the reason the discount was given. The model cannot tell a lever from a symptom, so acting on the sign without an experiment is how a pricing team loses money. Use the model to predict, use an A/B test or a natural experiment to decide."},
 {"title": "Choosing k by the inertia elbow alone",
  "wrong": "km = KMeans(n_clusters=7).fit(Xs)   # the elbow looked sharpest here",
  "right": "for k in range(2, 8):\n    km = KMeans(n_clusters=k, n_init=10, random_state=0).fit(Xs)\n    print(k, silhouette_score(Xs, km.labels_))\n# then pick a k whose segments someone can name and use",
  "why": "Inertia falls every time k rises, so the elbow is a judgement about a curve, not a measurement, and two people reading the same plot pick different k. Silhouette compares separation against spread, and the final test is whether the segments mean something: a segmentation nobody acts on is a failed model even at the best score."},
 {"title": "Reporting accuracy on a class that is one percent of the data",
  "wrong": "\"Accuracy is 99 percent, so the churn model is working.\"",
  "right": "\"Average precision 0.31 against a 1 percent base rate, and recall 0.55 at the review threshold.\"",
  "why": "Predicting never churns is 99 percent accurate and worthless, so accuracy on an imbalanced problem mostly measures the base rate. Report precision, recall and average precision on the rare class at the threshold you will actually use, because those are the numbers that change with the model and that the team acts on."},
 {"title": "Treating a probability as the decision",
  "wrong": "pred = (model.predict_proba(X)[:, 1] >= 0.5).astype(int)",
  "right": "p = model.predict_proba(X)[:, 1]\nthreshold = cost_fp / (cost_fp + cost_fn)      # from the business, then tuned on validation\npred = p >= threshold",
  "why": "0.5 is a default, not a decision. When a missed fraud costs fifty times a false alarm, the right threshold is far below 0.5, and when a false alarm means calling a customer, it may be above. Calibrate first so the probability means what it says, then choose the threshold from the relative cost of the two mistakes."},
 {"title": "Clustering unscaled features",
  "wrong": "km = KMeans(n_clusters=4).fit(rfm[[\"recency\", \"frequency\", \"monetary\"]])",
  "right": "Xs = StandardScaler().fit_transform(rfm[[\"recency\", \"frequency\", \"monetary\"]])\nkm = KMeans(n_clusters=4, n_init=10, random_state=0).fit(Xs)",
  "why": "Distance is dominated by the column with the largest numbers, so monetary in thousands decides every cluster and recency, measured in days, barely moves the result. The segments look reasonable and are secretly one-dimensional. Scale first, or use a metric and a representation that make the units comparable."},
 {"title": "Using t-SNE coordinates as features",
  "wrong": "small = TSNE(n_components=2).fit_transform(X)\nmodel.fit(small, y)",
  "right": "pca = PCA(n_components=10).fit(X)\nmodel.fit(pca.transform(X), y)      # linear, stable, reusable on new rows",
  "why": "t-SNE preserves local neighbourhoods for a picture and throws away global structure, distances between clusters mean nothing, and it has no transform for new rows. A model trained on those two coordinates learns an artefact. Use PCA or UMAP when you need features, and keep t-SNE for showing the data to a person."},
]

PAGE["interview"] += [
 {"q": "Why is accuracy the wrong metric for a rare class?",
  "a": "Because predicting the majority class for every row already scores the base rate, so 99 percent accuracy can mean the model found nothing. Report precision, recall and average precision on the rare class at the threshold you will use, and keep the evaluation set at the real prevalence so the numbers match production."},
 {"q": "How do you read a coefficient in a linear model?",
  "a": "As the change in the target for a one-unit change in that feature with every other feature held fixed, in the target's units. That clause is the limit: if the features move together the model cannot separate them, and if the data is observational the coefficient is a correlation, not a causal effect."},
 {"q": "Ridge or lasso?",
  "a": "Ridge when many features each contribute a little and you want stable coefficients; it shrinks them and keeps all of them. Lasso when you suspect most features are useless, because it drives some to exactly zero and selects. Elastic net when features arrive in correlated groups, since lasso picks one of a group arbitrarily. Standardise first, and choose the strength by cross-validation."},
 {"q": "What does a residual plot tell you that a score does not?",
  "a": "The shape of what the model missed: a curve means a missing non-linearity, a widening fan means the error grows with size, and a drift in mean residual across a segment means the model is biased for that group. A single MAE hides all three, which is why the plot is worth drawing."},
 {"q": "How do you detect multicollinearity, and what do you do about it?",
  "a": "Correlation for pairs and variance inflation factor for the set; a VIF above about five says a column is largely explained by the others. Drop one of the pair, combine them into a single feature such as price per square foot, or keep both and stop quoting individual coefficients. Predictions often survive; the interpretation does not."},
 {"q": "How do you choose k in k-means?",
  "a": "Compare a range of k with silhouette or Davies-Bouldin on scaled features, treat the inertia elbow as a hint, and then choose the k whose clusters are stable across a resample and that someone can name and act on. A segmentation nobody uses is a failed model whatever its score."},
 {"q": "When would you use DBSCAN instead of k-means?",
  "a": "When the clusters are not round or not equal in size, when you do not know k, or when some points belong to no cluster and you want them labelled as noise. The cost is that eps and min_samples are the model, they depend on scale, and one eps cannot serve clusters of very different density."},
 {"q": "When is cosine distance better than Euclidean?",
  "a": "When magnitude is noise and direction is signal, which is the usual case for text and embedding vectors: two documents about the same topic at different lengths point the same way. Euclidean compares position, so it is right when the units are meaningful and comparable, such as age and income after scaling."},
 {"q": "How do you evaluate a clustering with no labels?",
  "a": "Internally with silhouette and Davies-Bouldin at the same scale across candidate values of k, then externally with the business: are the segments stable across a resample, do they differ on something that matters, and can each be described in one sentence. A high score with no usable segments is the usual failure."},
 {"q": "PCA or t-SNE?",
  "a": "PCA for features or compression: linear, deterministic, reusable on new rows, and it tells you how much variance each component keeps. t-SNE or UMAP for a two-dimensional picture: it preserves local neighbourhoods so clusters are visible, but distances between clusters and cluster sizes are artefacts, and there is no transform for new rows."},
 {"q": "How do you know a model in production has gone stale?",
  "a": "Monitor the input distributions against the training set with a two-sample test such as Kolmogorov-Smirnov, watch the distribution of predictions, and track the realised error once outcomes arrive. Input drift is the early warning, error drift is the alarm. Retrain on a schedule or on drift, then compare the new model to the live one on the same held-out period before it takes traffic."},
 {"q": "What is the difference between bias and variance, and how do you see it?",
  "a": "Bias is error from a model too simple to represent the pattern; variance is error from a model that learned this sample's noise. You see it by printing training and held-out scores as capacity rises: both low means bias, a large gap means variance. More data and regularisation reduce variance; better features reduce bias."},
 {"q": "Why calibrate a model that already ranks well?",
  "a": "Because a threshold and any expected-cost calculation read the probability, not the ranking. A random forest's averaged votes are often too far from 0 and 1, so 0.8 might mean 0.4 in reality. Isotonic or Platt calibration on held-out data fixes the numbers without changing the order, so AUC stays the same and the decisions improve."},
]
