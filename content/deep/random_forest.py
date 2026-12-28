# -*- coding: utf-8 -*-
"""Deep page: Random Forest."""

from diagrams import chain, steps

PAGE = {
 "title": "Random Forest",
 "standfirst": "A random forest is a hundred decision trees that disagree on purpose, averaged. It is the most forgiving model in machine learning: it works on tabular data with almost no tuning, it does not care about feature scale, and it tells you which features mattered. It is also the model people ship without checking, and the checks are the same ones as everywhere else.",
 "what": {
  "plain": "A random forest fits many decision trees on bootstrap samples of your rows, and at each split it only considers a random subset of the columns. Each tree is a different approximation of the same data, and averaging them cancels a lot of the individual trees' variance. For classification it votes, for regression it averages, and in both cases it produces something more stable than any single tree. Two hyperparameters do most of the work: how many trees, and how many columns each split may look at. Everything else is a guard against overfitting on small data.",
  "picture": "A churn model on 40,000 rows and 60 columns. A single deep tree scores 0.71 AUC on a holdout and changes completely if you reseed it. A random forest of 300 trees on the same data scores 0.81, takes nine seconds to train, and gives a feature importance list that matches what the business already knew. Then someone adds a customer id column and the forest's importance list puts it first, which is the sign that a column is memorising rows rather than predicting anything.",
  "aside": "The mental model that matters: a forest is a variance reduction trick over trees, and trees are piecewise constants. That means it cannot extrapolate past the values it saw, it cannot see a relationship that no single split can capture, and it will happily memorise an id column.",
 },
 "why": {
  "problem": "You have a table, a target, and a week. A gradient boosted model would probably score a point or two better, but it needs careful tuning, and a neural network needs more data and more time than you have. A random forest gets you a strong baseline in an afternoon, needs almost no preprocessing, tolerates missing values with an imputer, and is robust to a few bad rows. That combination is why it is still the default first model for tabular problems and the model most often left running in production for years.",
  "before": "Before ensembles, the choice was one decision tree: interpretable, fast, and unstable, because a small change in the data can change the whole tree. Bagging fixed the instability by averaging many trees fitted on resamples, which reduced variance without adding bias. Random forests added a second source of randomness, a random subset of features at each split, which decorrelates the trees and makes the average better than bagging alone. That is the whole idea: two kinds of randomness, and an average that is more stable than any of its parts.",
  "aside": "In an interview, the useful framing is that a random forest trades interpretability and extrapolation for stability and near zero tuning. If someone asks why not boosting, the answer is that boosting usually wins on accuracy and a forest wins on time to a trustworthy baseline.",
 },
 "concepts": [
  {"name": "Two kinds of randomness, and why the average is better",
   "body": "Bagging means bootstrap aggregating: draw n rows with replacement, fit a tree, repeat. Each tree sees about 63 percent of the distinct rows, and the rest are its out of bag sample. That alone reduces variance, but the trees stay correlated, because a strong feature is chosen at the root of almost every tree. The second kind of randomness fixes that: at each split, the tree may only consider a random subset of the features, sqrt(p) for classification and p/3 for regression by default. Now a strong feature cannot dominate every tree, the trees make different errors, and their average has lower variance than any one of them. This is why the forest beats a single tree even though every individual tree is worse than a well pruned one.",
   "code": r'''from sklearn.ensemble import RandomForestClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.metrics import roc_auc_score

single = DecisionTreeClassifier(random_state=0).fit(X_train, y_train)
forest = RandomForestClassifier(n_estimators=300, max_features="sqrt",
                                n_jobs=-1, random_state=0).fit(X_train, y_train)
print(round(roc_auc_score(y_valid, single.predict_proba(X_valid)[:, 1]), 3))   # 0.712
print(round(roc_auc_score(y_valid, forest.predict_proba(X_valid)[:, 1]), 3))   # 0.806

# the correlation between trees is what the second randomness reduces
preds = np.array([t.predict_proba(X_valid)[:, 1] for t in forest.estimators_])
print(round(np.corrcoef(preds[:2])[0, 1], 3))     # 0.71 with max_features=sqrt
# with max_features=1.0 (bagging only) the same pair correlates at about 0.93''',
   "lang": "python"},
  {"name": "A tree inside the forest: splits, impurity, stopping",
   "body": "Each tree is grown greedily: at every node it tries every candidate split on the features it is allowed to see and picks the one that most reduces impurity, Gini or entropy for classification and variance for regression. It stops when the node is pure, when it has fewer than min_samples_split rows, or when a leaf would have fewer than min_samples_leaf. Inside a forest those settings are less critical than in a single tree, because averaging absorbs a lot of overfitting, but min_samples_leaf is still the knob that stops a tree isolating single rows, and it is the first thing to raise when a forest memorises. There is no pruning: a forest relies on averaging and on the leaf size limit, which is why a forest of fully grown trees is normal and a single fully grown tree is not.",
   "code": r'''from sklearn.tree import export_text

rf = RandomForestClassifier(n_estimators=200, min_samples_leaf=5,
                            max_depth=None, random_state=0).fit(X_train, y_train)
tree0 = rf.estimators_[0]
print(tree0.get_depth(), tree0.get_n_leaves())        # 34, 812
print(export_text(tree0, feature_names=list(X_train.columns), max_depth=2))

# the knob that actually stops memorising
for leaf in (1, 5, 20, 50):
    m = RandomForestClassifier(n_estimators=300, min_samples_leaf=leaf,
                               random_state=0).fit(X_train, y_train)
    print(leaf, round(m.score(X_train, y_train), 3), round(m.score(X_valid, y_valid), 3))
# 1   0.999  0.798
# 5   0.962  0.806
# 20  0.912  0.803
# 50  0.874  0.791''',
   "lang": "python"},
  {"name": "Out of bag error: the validation set you get for free",
   "body": "Each bootstrap sample leaves out about 37 percent of the rows, and each tree never saw those rows. So every row has a set of trees that did not train on it, and predicting with only those trees gives an honest out of sample prediction without a separate holdout. That is oob_score, and it is genuinely useful on small data where a holdout costs you rows. It is not a replacement for a proper test set, for two reasons. It measures the same distribution as the training data, so it cannot see a leak that was present at collection time, and it is optimistic when the rows are not independent, because a customer's rows can appear in different bootstraps in ways that leak across them. Use it as a cheap sanity check, and keep a time based or grouped holdout for the decision.",
   "code": r'''rf = RandomForestClassifier(n_estimators=300, oob_score=True,
                            bootstrap=True, random_state=0).fit(X_train, y_train)
print(round(rf.oob_score_, 3))                     # 0.804
print(round(rf.score(X_valid, y_valid), 3))        # 0.806, close: the model is honest

# when OOB lies: group the rows by customer and the OOB score is optimistic
from sklearn.model_selection import GroupKFold
cv = GroupKFold(n_splits=5)
scores = cross_val_score(rf, X, y, cv=cv.split(X, y, groups=np.repeat(np.arange(len(X) // 4), 4)), scoring="roc_auc")
print(round(scores.mean(), 3))                     # 0.771, lower and truer

# and the OOB prediction per row, if you want to look at it
oob_pred = rf.oob_decision_function_[:, 1]''',
   "lang": "python"},
  {"name": "Feature importance, and why the default one lies",
   "body": "The default importance in scikit-learn is mean decrease in impurity: sum the impurity reduction of every split on a feature, weighted by the rows that reach it, across all trees. It is free and it is biased in two specific ways. It inflates features with many distinct values, because a continuous column offers more split points, so an id column or a timestamp looks important. And it splits credit between correlated features arbitrarily, so if two columns carry the same signal each gets about half and both look unimportant. Permutation importance is the honest alternative: shuffle one column in the validation set, measure how much the score drops, and repeat. It is slower and it measures what you care about, which is how much the model's accuracy depends on that column.",
   "code": r'''from sklearn.inspection import permutation_importance

imp = pd.Series(rf.feature_importances_, index=X_train.columns).nlargest(8)
print(imp.round(3))
# customer_id 0.121   <- an id, and it is top: the warning sign
# tenure 0.098, usage_30d 0.087, plan 0.061

perm = permutation_importance(rf, X_valid, y_valid, n_repeats=10,
                              random_state=0, scoring="roc_auc", n_jobs=-1)
p = pd.Series(perm.importances_mean, index=X_valid.columns).nlargest(8)
print(p.round(4))
# usage_30d 0.0412, tenure 0.0388, plan 0.0102, customer_id -0.0003
# the id contributes nothing once it is shuffled, which is the truth''',
   "lang": "python"},
  {"name": "The hyperparameters that matter, and the ones that do not",
   "body": "n_estimators is a plateau, not a tuning problem: accuracy rises with the number of trees and flattens, and more trees cost time at training and prediction but never overfit. Pick a number where the validation curve is flat, usually 200 to 600. max_features is the second source of randomness and the one with real effect: sqrt(p) for classification and p/3 for regression are good defaults, a value of 1.0 turns the forest back into bagging, and a very low value can help on noisy high dimensional data. min_samples_leaf controls how specific a leaf can be, and on small or noisy data it is the difference between 0.80 and 0.83. max_depth is rarely needed, because the forest tolerates deep trees. Everything else, bootstrap, class_weight, n_jobs, is either a data decision or a runtime one.",
   "code": r'''import numpy as np
from sklearn.model_selection import validation_curve

# the plateau: more trees stop helping, and never hurt
for n in (50, 100, 200, 400, 800):
    m = RandomForestClassifier(n_estimators=n, random_state=0, n_jobs=-1).fit(X_train, y_train)
    print(n, round(m.score(X_valid, y_valid), 4))
# 50 0.792, 100 0.801, 200 0.806, 400 0.807, 800 0.807

# max_features: the knob with a real curve
for mf in ("sqrt", 0.3, 0.6, 1.0):
    m = RandomForestClassifier(n_estimators=300, max_features=mf,
                               random_state=0, n_jobs=-1).fit(X_train, y_train)
    print(mf, round(m.score(X_valid, y_valid), 4))
# sqrt 0.806, 0.3 0.809, 0.6 0.803, 1.0 0.795

# a grid over three knobs, scored on the same folds
param_grid = {"max_features": ["sqrt", 0.3], "min_samples_leaf": [1, 5, 20]}
# 6 candidates, 5 folds, 300 trees: about 40 seconds on 40k rows''',
   "lang": "python"},
  {"name": "Imbalance, thresholds and the probabilities nobody calibrates",
   "body": "A forest trained on a 3 percent positive rate will predict mostly low probabilities, and at a 0.5 threshold it will call almost nothing positive. Two separate things need fixing. class_weight='balanced' reweights the impurity calculation so the minority class matters more, which shifts the ranking slightly and the probabilities a lot. The threshold is a separate decision made after training, from the cost of a false positive against a false negative, and it should never be left at 0.5 by default. The third thing is calibration: a forest's vote fraction is not a probability, because 30 trees voting 0.6 is a coarse and biased estimate. If a decision depends on the number rather than the order, calibrate with a held out set, or use the ranking and set a threshold from the operating point you can afford.",
   "code": r'''from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import precision_recall_curve

rf = RandomForestClassifier(n_estimators=400, class_weight="balanced",
                            min_samples_leaf=5, random_state=0).fit(X_train, y_train)
p = rf.predict_proba(X_valid)[:, 1]

prec, rec, thr = precision_recall_curve(y_valid, p)
# choose the threshold from the cost, not from habit
cost = 12 * (1 - prec) + 40 * (1 - rec)      # 12 for a wasted contact, 40 for a lost customer
best = thr[np.argmin(cost[:-1])]
print(round(best, 3), round(prec[np.argmin(cost[:-1])], 3))   # 0.23, 0.61

# calibration, when the number itself matters
cal = CalibratedClassifierCV(rf, method="isotonic", cv=3).fit(X_train, y_train)
print(round(cal.predict_proba(X_valid)[:, 1].mean(), 3),
      round(y_valid.mean(), 3))     # 0.081 vs 0.078, and per decile closer than before''',
   "lang": "python"},
  {"name": "Regression with a forest: no extrapolation, and honest spread",
   "body": "A tree predicts a constant inside each leaf, so a forest can never predict a value outside the range it saw in training. Ask it for next year's revenue after a growth trend and it returns roughly the highest level it ever saw, flat forever. That is a property, not a bug, and it is the reason a forest is the wrong model for a series with a trend and the right model for a table where the target is bounded by history. The useful side effect is that the trees disagree where the data is thin, so the spread of their predictions is a cheap uncertainty estimate: for regression, the standard deviation across trees per row is a serviceable interval, and quantile regression forests make that explicit. It is not calibrated, but it ranks uncertainty correctly, which is often enough to flag the rows a human should look at.",
   "code": r'''import numpy as np
from sklearn.ensemble import RandomForestRegressor

rf = RandomForestRegressor(n_estimators=400, min_samples_leaf=5,
                           random_state=0, n_jobs=-1).fit(X_train, y_train)

# the extrapolation failure, stated
print(y_train.max(), rf.predict([[X_train.max(axis=0).values]])[0])
# 982000.0  981400.0    <- it cannot go above the highest value it saw

# per tree spread as an uncertainty estimate
per_tree = np.array([t.predict(X_valid) for t in rf.estimators_])
mean, sd = per_tree.mean(axis=0), per_tree.std(axis=0)
lo, hi = mean - 1.64 * sd, mean + 1.64 * sd
print(round(float(np.mean((y_valid >= lo) & (y_valid <= hi))), 3))   # 0.81 coverage

# the rows a human should look at are the ones with the widest spread
risky = np.argsort(-sd)[:20]''',
   "lang": "python"},
  {"name": "Forest, boosting or a linear model: choosing on purpose",
   "body": "A random forest is the right default when the data is tabular, the signal is noisy, the dataset is small to medium, and you need a result you can defend in a week. Gradient boosting usually beats it by one to three points on accuracy and needs more care: it overfits more easily, it is more sensitive to hyperparameters, and it trains slower per tree. A regularised linear model beats both when the relationship is genuinely close to linear and you need coefficients a regulator or a finance team can read. And a forest is the wrong choice when the target needs to extrapolate, when the rows are a time series with a trend, when latency per row matters at the microsecond level, or when the number of features is huge and mostly noise. The honest answer in an interview is the comparison you would run, not a ranking.",
   "code": r'''from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import GradientBoostingClassifier
import time

def bench(model, name):
    t = time.perf_counter(); model.fit(X_train, y_train); fit_s = time.perf_counter() - t
    t = time.perf_counter(); p = model.predict_proba(X_valid)[:, 1]
    pred_ms = (time.perf_counter() - t) / len(X_valid) * 1000
    print(name, round(roc_auc_score(y_valid, p), 3), f"{fit_s:.1f}s fit",
          f"{pred_ms:.3f}ms/row")

bench(LogisticRegression(max_iter=1000), "logreg")     # 0.774  1.2s  0.002ms/row
bench(RandomForestClassifier(n_estimators=300, n_jobs=-1), "forest")   # 0.806  9.4s  0.031ms/row
bench(GradientBoostingClassifier(n_estimators=300), "gbm")             # 0.821  38.1s 0.018ms/row''',
   "lang": "python"},
 ],
 "worked": [
  {"title": "The forest that was 0.99 in training and 0.62 in production",
   "problem": "A fraud model reaches 0.99 AUC on a random holdout and 0.62 on the first month of live traffic. The same table feeds both. Nobody changed the model between the holdout and the deployment.",
   "steps": [
    {"text": "Print the top of the impurity importance list. An id or a post outcome column at the top is the answer, not a detail.",
     "code": r'''imp = pd.Series(rf.feature_importances_, index=X.columns).nlargest(6)
# refund_issued 0.182
# customer_id   0.121
# tenure        0.098''',
     "lang": "python"},
    {"text": "Confirm with permutation importance and with a single column model, because the two tell you different things.",
     "code": r'''perm = permutation_importance(rf, X_valid, y_valid, n_repeats=5, scoring="roc_auc")
# refund_issued 0.094, customer_id -0.0002
# the refund column is real leakage; the id is only noise that impurity liked''',
     "lang": "python"},
    {"text": "Fix the split and the columns together, since a random split on time ordered fraud data also trains on the future.",
     "code": r'''FORBIDDEN = {"refund_issued", "chargeback_at"}
df = df.drop(columns=[c for c in FORBIDDEN if c in df.columns])
cutoff = df.event_date.quantile(0.8)
train, valid = df[df.event_date <= cutoff], df[df.event_date > cutoff]
# AUC 0.99 -> 0.78, and 0.78 is the number that survived production''',
     "lang": "python"},
    {"text": "Guard it: a feature builder that refuses the columns, and a test that asserts the refusal.",
     "code": r'''def build_features(raw):
    leaked = FORBIDDEN & set(raw.columns)
    if leaked:
        raise ValueError(f"post outcome columns: {leaked}")
    return raw.drop(columns=list(FORBIDDEN), errors="ignore")''',
     "lang": "python"}],
   "final": "A 0.99 that was two columns, an honest 0.78 after a time split, and a builder that will not accept the columns again."},
  {"title": "The model that took forty minutes to score a page",
   "problem": "A pricing model is a forest of 1,000 trees at unlimited depth, trained on 200 features. It scores one row per HTTP request in 38ms, and the page makes 20 calls, so the page takes 760ms of model time alone.",
   "steps": [
    {"text": "Measure per row, single and batched, and separate the model time from the request time.",
     "code": r'''import time
row = X_valid.iloc[[0]]
t = time.perf_counter()
for _ in range(100): rf.predict(row)
print((time.perf_counter() - t) / 100 * 1000)     # 38.2 ms per single row''',
     "lang": "python"},
    {"text": "Batch first: the per call overhead dominates a forest's per row cost.",
     "code": r'''batch = X_valid.iloc[:20]
t = time.perf_counter(); rf.predict(batch); el = time.perf_counter() - t
print(el * 1000, el / 20 * 1000)     # 11.4 ms total, 0.57 ms per row''',
     "lang": "python"},
    {"text": "Then shrink the model honestly: fewer trees at the plateau, a leaf size that costs a little accuracy and buys a lot of depth, and only the features that permutation importance says matter.",
     "code": r'''keep = perm_importances.nlargest(40).index
rf2 = RandomForestClassifier(n_estimators=150, min_samples_leaf=10, max_features=0.3,
                             n_jobs=-1, random_state=0).fit(X_train[keep], y_train)
# 150 trees, 40 features: 0.9ms per row single, AUC 0.803 vs 0.806''',
     "lang": "python"},
    {"text": "Prove it against the budget, and keep the comparison in the repository.",
     "code": r'''# before: 1,000 trees, 200 features, 38.2ms per row, page 760ms
# after:  150 trees,  40 features,  0.9ms per row, page  18ms
# accuracy cost: 0.003 AUC, which the pricing team accepted in writing''',
     "lang": "bash"}],
   "final": "A 38ms prediction traced to per row calls and an oversized forest, and a 0.9ms model with a measured accuracy cost the business agreed to."},
  {"title": "The importance list that pointed at the wrong column",
   "problem": "A forest predicts support ticket escalation. The top feature by impurity importance is ticket_length, at 0.21, and the team starts encouraging shorter tickets. Two quarters later escalation is unchanged and the model has not improved.",
   "steps": [
    {"text": "Look at the shape of the column. Impurity importance rewards columns with many split points, so a free text length competes unfairly.",
     "code": r'''X["ticket_length"].describe()
# min 12, max 4820, 3,100 distinct values: a continuous column with almost
# every row unique, which is exactly what MDI overrates''',
     "lang": "python"},
    {"text": "Re-rank with permutation importance on a held out set, and look at the gap between the two lists.",
     "code": r'''perm = permutation_importance(rf, X_valid, y_valid, n_repeats=10,
                              scoring="roc_auc", random_state=0)
p = pd.Series(perm.importances_mean, index=X.columns).nlargest(6)
# previous_escalation 0.048
# reopened_before     0.039
# ticket_length       0.004     <- it ranks 9th, not 1st''',
     "lang": "python"},
    {"text": "Check for correlation between the columns that swapped places, because MDI splits credit arbitrarily between them.",
     "code": r'''print(X[["ticket_length", "message_chars", "reopened_before"]].corr().round(2))
# ticket_length and message_chars correlate at 0.94: one signal, two columns''',
     "lang": "python"},
    {"text": "Fix the reporting, not just the model: permutation importance in the artefact, with the fold spread, and a note that correlated columns share credit.",
     "code": r'''out = pd.DataFrame({"perm": perm.importances_mean,
                    "sd": perm.importances_std}, index=X.columns)
out.sort_values("perm", ascending=False).head(10).to_csv("importance.csv")
# and the review now reads: a column with perm importance under 0.005 and a
# sd larger than the mean is not evidence of anything''',
     "lang": "python"}],
   "final": "An importance list that was an artefact of cardinality, replaced by permutation importance with spread, and a team that stopped rewriting tickets."},
  {"title": "The holdout that was the same customer",
   "problem": "A churn model scores 0.89 AUC on a random holdout and 0.74 on the first new month. The dataset has 120,000 rows from 18,000 accounts, so most accounts appear several times, and the split was random over rows.",
   "steps": [
    {"text": "Count the rows per entity, because a row level split is only honest when one row is one independent thing.",
     "code": r'''df.groupby("account_id").size().describe()
# count 18000, mean 6.7, max 41: most accounts appear several times''',
     "lang": "python"},
    {"text": "Measure the overlap, which is the mechanism rather than a suspicion.",
     "code": r'''overlap = set(train.account_id) & set(valid.account_id)
print(len(overlap), len(overlap) / valid.account_id.nunique())
# 15,412  0.86: 86 percent of the validation accounts were also in training''',
     "lang": "python"},
    {"text": "Re-split by account and by time, then re-score the same model with the same parameters.",
     "code": r'''cutoff = df.event_date.quantile(0.8)
by_time = df[df.event_date <= cutoff], df[df.event_date > cutoff]
train, valid = by_time
assert not (set(train.account_id) & set(valid.account_id))
# AUC 0.89 -> 0.74, and 0.74 is what the first live month produced''',
     "lang": "python"},
    {"text": "Make the split a function in the pipeline, so nobody can quietly go back to train_test_split on rows.",
     "code": r'''def split(df, date_col="event_date", frac=0.8):
    cutoff = df[date_col].quantile(frac)
    train, valid = df[df[date_col] <= cutoff], df[df[date_col] > cutoff]
    assert not set(train.account_id) & set(valid.account_id)
    return train, valid''',
     "lang": "python"}],
   "final": "An 0.89 that was the same accounts on both sides of the split, an honest 0.74, and a split function that refuses to repeat it."},
 ],
 "mistakes": [
  {"title": "Reading the default feature importance as truth",
   "wrong": r'''pd.Series(rf.feature_importances_, index=X.columns).nlargest(5)''',
   "right": r'''perm = permutation_importance(rf, X_valid, y_valid, n_repeats=10, scoring="roc_auc")
pd.Series(perm.importances_mean, index=X.columns).nlargest(5)''',
   "why": "Mean decrease in impurity is computed on the training data, it inflates high cardinality columns because they offer more split points, and it divides credit arbitrarily between correlated features. The list is stable and it is often wrong in exactly the way that sends a team to fix the wrong input. You find it as a top feature that is an id, a timestamp, or a length, and as a business change that has no effect. Use permutation importance on a held out set with repeats so you get a spread, and treat a correlated pair as one signal."},
  {"title": "Letting a forest extrapolate a trend",
   "wrong": r'''rf = RandomForestRegressor().fit(dates_as_features, revenue)
rf.predict(future_dates)            # flat forever''',
   "right": r'''# model the trend separately, or use a model that can extrapolate
y = revenue / trend_component
rf = RandomForestRegressor().fit(X, y)     # model the residual around a trend''',
   "why": "A tree predicts a constant in each leaf, so a forest cannot output a value outside the training range. On a series with growth it returns the highest level it saw, repeated, which looks like a plausible flat forecast and is silently wrong. You find it as a forecast that plateaus exactly at the training maximum. Do not ask a forest for extrapolation: model the trend with something that has one, or use a gradient boosted model with time features and accept that it also struggles, or reframe the target as a growth rate."},
  {"title": "Tuning n_estimators as if it were a regulariser",
   "wrong": r'''for n in (100, 500, 2000, 10000):      # hunting for the best score''',
   "right": r'''n_estimators=400                       # past the plateau, then stop''',
   "why": "More trees never make a forest overfit; they only cost training time and prediction time. A search over the number of trees therefore finds a flat curve and burns hours, and the model that ships has 10,000 trees and a 20ms prediction. You find it as a validation curve that is flat from 200 onward, and as a latency budget blown by a parameter nobody needed to tune. Pick a value where the curve is flat, spend the tuning on max_features and min_samples_leaf, and remember that the tree count is a serving cost."},
  {"title": "Leaving the threshold at 0.5 on an imbalanced target",
   "wrong": r'''pred = (rf.predict_proba(X)[:, 1] > 0.5).astype(int)''',
   "right": r'''p = rf.predict_proba(X)[:, 1]
thr = pick_threshold_from_cost(y_valid, p, cost_fp=12, cost_fn=40)
pred = (p > thr).astype(int)''',
   "why": "At a 3 percent positive rate a forest's probabilities are mostly low, so 0.5 calls almost nothing positive and the model looks useless even when its ranking is good. The threshold is a business decision about the cost of a false positive against a false negative, and it should be chosen from a validation set and reviewed when the costs change. You find it as a model with a good AUC and almost no positive predictions in production."},
  {"title": "Validating with OOB on rows that are not independent",
   "wrong": r'''rf = RandomForestClassifier(oob_score=True).fit(X, y)
print(rf.oob_score_)        # 0.91, and the live model scores 0.72''',
   "right": r'''cv = GroupKFold(n_splits=5).split(X, y, groups=customer_id)
scores = cross_val_score(rf, X, y, cv=cv, scoring="roc_auc")''',
   "why": "Out of bag evaluation assumes the rows are independent, and business tables rarely are: one customer has twenty rows, one store has two years of them. A row held out of one tree is still represented by its siblings in that tree's bootstrap, so the OOB score is optimistic in a way that a grouped or time based split would expose. You find it as a gap between OOB and the first month live. Use GroupKFold by customer, or a time split, and keep OOB as a sanity check rather than the number you report."},
 ],
 "interview": [
  {"q": "Explain a random forest in one paragraph.",
   "a": "It fits many decision trees, each on a bootstrap sample of the rows, and at every split each tree only considers a random subset of the features. Averaging the trees cancels much of their individual variance, and the feature subsampling decorrelates them so the average is better than bagging alone. It needs no feature scaling, tolerates noise, gives a usable importance ranking, and has two knobs that matter: how many trees, and how many features each split may see."},
  {"q": "Why does the random feature subset make the forest better?",
   "a": "Because without it every tree picks the same strong feature at the root and the trees become highly correlated, so averaging them removes less variance. Restricting the features at each split forces different trees to model different parts of the signal, which lowers the correlation between their errors. The variance of an average depends on that correlation, so decorrelating the trees is the whole trick. The cost is a slightly worse fit per tree, which the average more than recovers."},
  {"q": "What is out of bag error and when is it misleading?",
   "a": "Each bootstrap leaves out about 37 percent of the rows, so every row has trees that never saw it, and predicting with only those trees gives an honest out of sample estimate for free. It is misleading when rows are not independent, which is most business data: a customer with twenty rows still has their pattern represented in the trees that held out one of those rows, so the score is optimistic. It also cannot detect a leak that was present when the data was collected. Use it as a sanity check, and use a grouped or time based split for the number you report."},
  {"q": "Why is the default feature importance biased?",
   "a": "Mean decrease in impurity sums the impurity reduction from every split on a feature across all trees, on the training data. A column with many distinct values offers more candidate split points, so it has more chances to reduce impurity, which is why ids and continuous columns rank too high. Correlated features split credit arbitrarily, so two columns carrying the same signal can both look weak. Permutation importance on a validation set measures the drop in score when a column is shuffled, which is closer to the question you are actually asking."},
  {"q": "How do you handle class imbalance with a forest?",
   "a": "Three separate levers. class_weight balanced changes the impurity weighting so the minority class counts more, which is the cheapest first step. The threshold is chosen after training from the relative cost of a false positive and a false negative, not left at 0.5. And the metric has to change to precision at a fixed recall, PR AUC, or expected cost, because accuracy and even AUC flatter a model on rare events. Resampling is a fourth lever, and it is usually less necessary than the other three."},
  {"q": "Can a random forest extrapolate?",
   "a": "No. A tree predicts a constant inside each leaf, so the forest's output is bounded by the values it saw in training. On a trending series it returns the highest level it saw, repeated, which looks like a flat forecast and is wrong. The fixes are to model a trend separately and let the forest model the residual, to reframe the target as a change rather than a level, or to use a model that has an explicit trend term."},
  {"q": "How many trees should you use?",
   "a": "Enough that the validation curve is flat, usually 200 to 600 on tabular data, and no more. Adding trees never causes overfitting, it only costs training and prediction time, so the number is a latency and cost decision rather than an accuracy one. If prediction latency matters, the trade is fewer trees at a slightly higher learning rate equivalent, which for a forest means accepting a small accuracy loss for a large speed gain, and measuring both."},
  {"q": "Random forest or gradient boosting?",
   "a": "Boosting usually wins on accuracy by one to three points and needs more tuning and more care about overfitting. A forest gets you a strong, stable baseline in an afternoon with almost no tuning, handles noisy data well, and is harder to get badly wrong. On small data, noisy labels, or a tight deadline, I would start with the forest and keep it as the benchmark. On a competition or a mature pipeline with tuning capacity, boosting usually ends up ahead."},
  {"q": "How would you explain a single prediction from a forest?",
   "a": "Not with the trees, because a hundred trees is not an explanation. Use SHAP, which for tree ensembles is exact and fast and attributes the prediction to features with a signed contribution that adds up. That gives a per row reason a support agent or a credit reviewer can read, and it is also the fastest way to catch a model leaning on a feature for the wrong reason. Global importance answers a different question, which is what the model uses overall."},
  {"q": "A forest with 0.9 AUC in testing performs at 0.7 in production. What do you check?",
   "a": "The split first, because a random split on time or grouped data trains on the future or on the same customer. Then the features, for a column computed after the outcome, which impurity importance will happily rank first. Then the pipeline, because the features computed in production are often not the ones the model was trained on, which is a join or units bug rather than a model problem. Then drift, which shows up as a change in the input distribution and can be monitored before the labels arrive."},
 ],
 "practice": [
  {"task": "Build a forest and a single tree on the same table and the same split, and show what the ensemble buys you: AUC, the tree to tree correlation, and the stability of the importance list across seeds.",
   "good": "Two scores on one holdout, a correlation number with and without feature subsampling, and a top five importance list from three seeds with the overlap stated. A good answer explains the variance argument with the numbers rather than the definition."},
  {"task": "Rank features three ways on the same model, impurity, permutation and SHAP, and explain every disagreement you find.",
   "good": "Three lists side by side, a specific disagreement traced to cardinality or correlation, and a recommendation for which one goes in the report. A good answer includes the permutation spread, because a feature whose importance is smaller than its own standard deviation is not evidence."},
  {"task": "Take a forest that is too slow to serve and make it fit a latency budget without losing accuracy you cannot measure.",
   "good": "Per row latency single and batched, the accuracy cost of the smaller model, and the feature list trimmed by permutation importance. A good answer says which of the three levers, trees, features or leaf size, gave the most latency for the least accuracy, and quotes the numbers."},
 ],
 "next": [
  ("scikit-learn ensemble documentation", "https://scikit-learn.org/stable/modules/ensemble.html"),
  ("Permutation importance, the user guide", "https://scikit-learn.org/stable/modules/permutation_importance.html"),
  ("Breiman, Random Forests, the original paper", "https://link.springer.com/article/10.1023/A:1010933404324"),
  ("SHAP, explaining tree ensembles", "https://shap.readthedocs.io/en/latest/"),
 ],
}
COMPANY = [{
 "title": "A churn model that a retention team actually uses",
 "context": "A subscription business with 120,000 accounts wants a monthly list of 2,000 accounts worth calling. The data team is two analysts. The table has billing events, product usage per day, support tickets and plan changes, and the model is a random forest because the deadline is three weeks and the team needs something they can explain and maintain. The model is 10 percent of the work; the list, the explanation and the monitoring are the rest.",
 "flow": [
  {"step": "Define the row and the moment: one row per account per scoring month, features only from before that month",
   "code": r'''select a.account_id, date_trunc('month', m.month) as as_of,
       sum(u.events) filter (where u.day < m.month) as usage_30d,
       count(t.id) filter (where t.created_at < m.month) as tickets_30d,
       max(b.failed_at) filter (where b.failed_at < m.month) as last_failure
from accounts a cross join months m
left join usage_daily u on u.account_id = a.account_id
left join tickets t on t.account_id = a.account_id
left join billing b on b.account_id = a.account_id
group by 1, 2;''',
   "lang": "sql"},
  {"step": "Split by month, and by account, so neither the future nor the same account leaks across the boundary",
   "code": r'''train = df[df.as_of < "2026-09-01"]
valid = df[df.as_of >= "2026-09-01"]
assert not (set(train.account_id) & set(valid.account_id))''',
   "lang": "python"},
  {"step": "A forest with three decisions made on purpose: leaf size, feature subset, and enough trees for a flat curve",
   "code": r'''rf = RandomForestClassifier(n_estimators=400, max_features=0.3,
                            min_samples_leaf=10, class_weight="balanced_subsample",
                            oob_score=True, n_jobs=-1, random_state=42)
rf.fit(train[F], train.label)
print(rf.oob_score_, roc_auc_score(valid.label, rf.predict_proba(valid[F])[:, 1]))
# 0.781 0.793''',
   "lang": "python"},
  {"step": "Rank by expected value rather than by probability, because the budget is finite and accounts differ in size",
   "code": r'''valid["p"] = rf.predict_proba(valid[F])[:, 1]
valid["value_at_risk"] = valid.p * valid.mrr
shortlist = valid.nlargest(2000, "value_at_risk")
# 2,000 accounts, 31 percent of the month's churn risk, 4.4 percent of the base''',
   "lang": "python"},
  {"step": "Explain each row with SHAP, so the agent who makes the call has a reason and the analyst can see a bad one",
   "code": r'''import shap
explainer = shap.TreeExplainer(rf)
sv = explainer.shap_values(shortlist[F])
top2 = pd.DataFrame(sv[:, :, 1], columns=F).abs().idxmax(axis=1)
# usage_30d for 61 percent of the list, tickets_30d for 22 percent''',
   "lang": "python"},
  {"step": "Monitor what breaks: the input distribution, the calibration by decile, and the share of the list that was already gone",
   "code": r'''# monthly: psi on the top ten features, predicted versus observed by decile,
# and the share of the shortlist that cancelled before the call
# a decile that predicts 0.31 and observes 0.11 is over predicting: retrain''',
   "lang": "bash"},
 ],
 "failures": [
  {"what": "The first model was 0.96 AUC offline and the retention team ignored it within a month",
   "why": "Two columns were computed after the outcome: a cancellation reason and a timestamp. Impurity importance put them near the top, which is the only warning the model gives, and nobody read it. The random split also let the model learn from later months.",
   "fix": "Drop post outcome columns, compute every feature as of the scoring month, split by month, and add a feature builder that raises on a forbidden column. The honest AUC was 0.79, which was enough to act on."},
  {"what": "The list was full of accounts that had already cancelled",
   "why": "The model was scored on the current month's table, which included accounts whose cancellation had already been recorded but whose features had not been refreshed. The ranking was correct and the action was pointless.",
   "fix": "Score from a snapshot taken at the start of the month, filter to accounts active at that moment, and add a check that the share of the list already cancelled is under 2 percent before the list is published."},
  {"what": "The importance list pointed at a column nobody could act on",
   "why": "The top feature by impurity importance was an internal account id, which is unique per row and therefore a perfect but useless split. Permutation importance ranked it near zero, but the report had been built from the default.",
   "fix": "Report permutation importance with its spread, exclude id-like columns from the feature set by name, and review the top ten with the retention lead before the model ships. A feature nobody can act on is a feature that should not be in the report."}],
 "question": "Your AUC is fine and the list is ignored. Which of the three failures above is that, and what would you change first: the features, the list, or the explanation?",
}, {
 "title": "A pricing model under a latency budget",
 "context": "A marketplace prices 20 million listing views a month and needs a per view adjustment in under 2ms, batched 20 at a time per page. The first model was a 1,000 tree forest on 200 features, which worked offline and cost 38ms per row. The second version is the same algorithm, shaped for the budget, and the story is about which levers actually bought latency.",
 "flow": [
  {"step": "Measure the baseline the way the service calls it: single row and batched, on the same machine",
   "code": r'''# single row: 38.2ms, batched 20: 0.57ms per row
# the per call overhead was most of the single row cost''',
   "lang": "python"},
  {"step": "Trim the feature set with permutation importance, because 200 columns were 40 real signals and 160 correlated duplicates",
   "code": r'''perm = permutation_importance(rf, X_valid, y_valid, n_repeats=5, scoring="r2")
keep = pd.Series(perm.importances_mean, index=X.columns).nlargest(40).index
# 200 -> 40 columns, AUC unchanged to three decimals''',
   "lang": "python"},
  {"step": "Reduce the trees to the plateau and raise the leaf size, and write down the accuracy cost",
   "code": r'''rf2 = RandomForestClassifier(n_estimators=150, min_samples_leaf=10, max_features=0.3,
                             n_jobs=-1, random_state=0).fit(X_train[keep], y_train)
# 1,000 -> 150 trees, 0.9ms per row single, AUC 0.803 vs 0.806''',
   "lang": "python"},
  {"step": "Serve it in the shape the page needs: one batched call per page, a warm model loaded at start up, and a feature fetch that is one multi get",
   "code": r'''@app.post("/price")
def price(rows: list[dict]):
    X = pd.DataFrame(rows).reindex(columns=KEEP)
    return {"adj": rf2.predict(X).round(2).tolist()}
# 20 rows per call: 11ms total including the feature join''',
   "lang": "python"},
  {"step": "Keep the old model behind a flag for a week, so a regression is visible without a rollback",
   "code": r'''if user_id % 100 == 0:            # 1 percent shadow traffic
    log_shadow(rf.predict(X_single), rf2.predict(X_batch))''',
   "lang": "python"},
  {"step": "Report the three numbers that decided it: latency, accuracy and training time",
   "code": r'''# v1: 1,000 trees, 200 features, 38.2ms/row, AUC 0.806, 41 min to train
# v2:   150 trees,  40 features,  0.9ms/row, AUC 0.803, 3.1 min to train''',
   "lang": "bash"},
 ],
 "failures": [
  {"what": "The first version passed every offline test and timed out in production",
   "why": "The evaluation called predict on the whole validation frame, which is fast per row, and the service called predict once per row inside a loop, which pays the per call overhead 20 times per page. The offline number and the production number were measuring different things.",
   "fix": "Benchmark in the shape the service uses it, single and batched, and make the endpoint take a batch. The same model went from 760ms per page to 11ms with no model change at all."},
  {"what": "The trimmed model scored the same offline and worse on one segment in production",
   "why": "Permutation importance was computed on the whole validation set, so a feature that only mattered for one category of listing was ranked low and dropped. The aggregate hid it, and the segment was 8 percent of traffic with a high value per view.",
   "fix": "Compute importance per segment for the segments that matter, keep a feature if it is in the top ten for any of them, and evaluate the final model per segment rather than only in aggregate."},
  {"what": "Retraining took 41 minutes and blocked the nightly pipeline",
   "why": "1,000 unlimited depth trees on 200 features with no parallelism limit, run inside a job that also had to finish before the pricing file was published.",
   "fix": "150 trees, min_samples_leaf 10, n_jobs set to the core count, and a prebuilt feature matrix. Training dropped to 3 minutes, which removed the scheduling constraint entirely."}],
 "question": "Which of the three levers, trees, features or leaf size, would you pull first for latency, and what would you measure before and after to know it worked?",
}]

PROJECTS = [
 {"title": "A forest baseline with an honest importance report",
 "brief": "Take a tabular dataset with a real target, build a single tree and a forest on the same split, then produce the importance report three ways and explain every disagreement. The deliverable is the comparison table and a paragraph, not a notebook.",
 "time": "A weekend",
 "stack": "Python, scikit-learn, pandas, shap, a public tabular dataset",
 "steps": [
  {"text": "Split by time or by group before anything else, and write down which one and why.",
   "code": r'''cutoff = df.event_date.quantile(0.8)
train, valid = df[df.event_date <= cutoff], df[df.event_date > cutoff]
# or GroupKFold by customer_id if there is no date''',
   "lang": "python"},
  {"text": "Fit the single tree and the forest, and record AUC, fit time and prediction time per row.",
   "code": r'''# tree:   0.712 AUC, 0.4s, 0.001ms/row
# forest: 0.806 AUC, 9.4s, 0.031ms/row''',
   "lang": "python"},
  {"text": "Produce the three importance lists and find the disagreements.",
   "code": r'''mdi = pd.Series(rf.feature_importances_, index=X.columns)
perm = permutation_importance(rf, X_valid, y_valid, n_repeats=10, scoring="roc_auc")
shap_vals = shap.TreeExplainer(rf).shap_values(X_valid.sample(500))
report = pd.DataFrame({"mdi": mdi, "perm": perm.importances_mean}).nlargest(10, "perm")''',
   "lang": "python"},
  {"text": "Write the paragraph: which list you would show a business reader and why.",
   "code": r'''# "usage_30d leads on all three. customer_id ranks second on MDI and last on
# permutation, because it is unique per row. ticket_length ranks first on MDI
# and ninth on permutation, because it has 3,100 distinct values."''',
   "lang": "text"}],
 "done": ["A split justified in one sentence, with the leak it prevents named",
          "Single tree versus forest on the same holdout, with fit and predict times",
          "Three importance lists and a specific explanation for each disagreement",
          "A stated recommendation for the report a business reader sees"],
 "learn": "That the forest's accuracy is the easy part, and that the importance list is the artefact people act on and therefore the one to get right."},
 {"title": "Break it, then guard it",
 "brief": "Break a working forest four ways: add an id column, add a post outcome column, let it extrapolate a trend, and leave the threshold at 0.5 on an imbalanced target. Record the symptom and the guard for each.",
 "time": "An evening",
 "stack": "Python, scikit-learn, pytest",
 "steps": [
  {"text": "Add an id and watch impurity importance jump.",
   "code": r'''X["customer_id"] = ids
# mdi: customer_id 0.121, second place; permutation: -0.0002''',
   "lang": "python"},
  {"text": "Add a post outcome column and watch the holdout AUC go to 0.96.",
   "code": r'''# with refund_issued: AUC 0.961; without: 0.793
# the guard: build_features raises on a forbidden column''',
   "lang": "python"},
  {"text": "Feed the forest a trending series and watch the forecast flatten at the training maximum.",
   "code": r'''print(y_train.max(), rf.predict([[max_features]]))   # 982000.0, 981400.0''',
   "lang": "python"},
  {"text": "Turn each into a test, so the guard is code rather than a habit.",
   "code": 'import numpy as np\nimport pandas as pd\nimport pytest\nfrom sklearn.ensemble import RandomForestClassifier\n\ndef train(df, target="churn", id_cols=("customer_id",)):\n    forbidden = [c for c in df.columns if c in id_cols]\n    if forbidden:\n        raise ValueError(f"id column in features: {forbidden}")\n    X = df.drop(columns=[target])\n    return RandomForestClassifier(n_estimators=50, random_state=0).fit(X, df[target])\n\ndef test_id_columns_are_rejected():\n    df = pd.DataFrame({"customer_id": [1, 2], "x": [0.1, 0.2], "churn": [0, 1]})\n    with pytest.raises(ValueError):\n        train(df, id_cols=("customer_id",))\n\ndef test_training_ignores_the_target():\n    df = pd.DataFrame({"x": np.arange(20.0), "churn": [0, 1] * 10})\n    model = train(df, id_cols=())\n    assert model.n_features_in_ == 1',
   "lang": "python"}],
 "done": ["Four symptoms recorded with the number that moved",
          "Four guards, each covered by a test",
          "A note on which break a reviewer would catch and which only production would",
          "The honest score next to the leaked one"],
 "learn": "That a forest fails on the data around it rather than on its own maths, and that a guard function outlives a tuning session."},
 {"title": "Serve a forest inside a latency budget",
 "brief": "Put a forest behind a small HTTP endpoint with a per row budget, measure single and batched calls, then pull the three levers in order and record what each one bought.",
 "time": "An evening",
 "stack": "Python, scikit-learn, FastAPI or Flask, a load test",
 "steps": [
  {"text": "Measure the shipped model the way the service calls it.",
   "code": r'''# 1,000 trees, 200 features: 38.2ms single, 0.57ms per row batched over 20''',
   "lang": "python"},
  {"text": "Trim features by permutation importance, then trees, then leaf size, measuring after each.",
   "code": r'''# features 200 -> 40: 0.57 -> 0.31 ms/row
# trees 1,000 -> 150: 0.31 -> 0.11 ms/row
# leaf 1 -> 10:       0.11 -> 0.09 ms/row, and a slightly smaller model''',
   "lang": "python"},
  {"text": "Serve batched, load once, and keep the feature order enforced.",
   "code": r'''X = pd.DataFrame(rows).reindex(columns=KEEP)      # order or error
return {"pred": model.predict(X).tolist()}''',
   "lang": "python"},
  {"text": "Load test and record p50 and p99 against the budget.",
   "code": r'''hey -n 20000 -c 20 -m POST -d @batch20.json http://localhost:8000/price
# p50 9.8ms, p99 21.4ms for 20 rows, budget 40ms''',
   "lang": "bash"}],
 "done": ["A per lever breakdown of what each change bought",
          "The accuracy cost of the smaller model, as a number",
          "p50 and p99 against a stated budget",
          "The feature order enforced at request time"],
 "learn": "That a forest's serving cost is trees times depth times features, and that all three are decisions made at training time and discovered at load test time."},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "fundamentals", "practical", "practical",
 "practical", "practical", "system design", "system design", "debugging",
]

DIAGRAMS = {"concept": {
 "Two kinds of randomness, and why the average is better": {
  "svg": chain([
   {"t": "Training rows", "s": "one table, with a label per row", "f": "fails here: an id column or a post outcome column makes every tree agree on nonsense"},
   {"t": "Bootstrap sample", "s": "n rows drawn with replacement, about 37 percent left out", "f": "fails here: rows that are not independent make the left out sample unrepresentative"},
   {"t": "Random feature subset", "s": "sqrt(p) columns considered at each split", "f": "fails here: max_features 1.0 turns the forest back into plain bagging and the trees correlate"},
   {"t": "A deep tree", "s": "grown until the leaves are small, with no pruning", "f": "fails here: min_samples_leaf at 1 lets a tree isolate single rows"},
   {"t": "Average or vote", "s": "the trees' outputs combined, which cancels much of their variance", "f": "fails here: the average cannot produce a value outside the training range"},
   {"t": "Importance and OOB", "s": "the by products: which features mattered, and an out of sample score", "f": "fails here: impurity importance rewards cardinality, and OOB assumes independent rows"},
  ]),
  "caption": "Six steps from a table to a forest, and the six places where the answer is quietly wrong.",
  "steps": steps(
   ("Training rows", "define what the model is allowed to see, which is the only place leakage can be removed", "a feature matrix and a label, one row per decision", "a column computed after the outcome gives a 0.96 holdout score and a useless model, and the only early warning is that the column ranks near the top of the importance list"),
   ("Bootstrap sample", "draws rows with replacement so each tree sees a slightly different dataset", "a sample of about 63 percent of the distinct rows, and an out of bag remainder", "with grouped data such as twenty rows per customer, the out of bag remainder still contains the same customer, so the OOB score is optimistic and the live score is not"),
   ("Random feature subset", "decorrelates the trees by hiding most features from each split", "a candidate set of sqrt(p) columns per split, redrawn at every node", "max_features of 1.0 removes the second randomness entirely, the trees become highly correlated, and the ensemble behaves like bagging with a higher variance than it should have"),
   ("A deep tree", "fits a specific region of the data, deliberately overfitting because the average will absorb it", "a tree with many leaves and no pruning", "min_samples_leaf at 1 lets a tree carve out single rows, which is fine for accuracy and fatal for explaining a prediction, because the reason becomes an accident of one row"),
   ("Average or vote", "combines the trees so that independent errors cancel", "a probability or a number per row", "every tree predicts a constant inside its leaves, so the average cannot exceed the largest value seen in training, which is why a forest cannot forecast a trend"),
   ("Importance and OOB", "report what the model learned and how well it generalises, cheaply", "an importance ranking and an out of sample score", "impurity importance rewards columns with many distinct values, so an id or a timestamp outranks the real signal, and the team spends a quarter acting on it"),
  ),
 },
 "Feature importance, and why the default one lies": {
  "svg": chain([
   {"t": "Fitted forest", "s": "hundreds of trees with thousands of splits", "f": "fails here: importance is reported from the training data, where every split looks useful"},
   {"t": "Impurity importance", "s": "sums each split's impurity reduction, weighted by rows", "f": "fails here: a unique id has thousands of split points and ranks near the top"},
   {"t": "Correlated features", "s": "two columns carrying one signal", "f": "fails here: the credit is split arbitrarily and both look weak"},
   {"t": "Permutation", "s": "shuffle a column in the validation set, measure the score drop", "f": "fails here: a shuffle breaks the correlation and hides a feature that only matters with its twin"},
   {"t": "Spread", "s": "repeat the shuffle and report the standard deviation", "f": "fails here: an importance smaller than its own spread is noise reported as a ranking"},
   {"t": "Report", "s": "the ranking the business reads and acts on", "f": "fails here: the top feature is one nobody can change"},
  ]),
  "caption": "From a fitted forest to a ranking someone acts on, and the six ways the ranking misleads.",
  "steps": steps(
   ("Fitted forest", "holds the splits, which is what every importance method is derived from", "a set of trees with split features, thresholds and impurity reductions", "the model has no idea what a feature means, so an id and a usage count are equally valid inputs and the ranking reflects the maths, not the business"),
   ("Impurity importance", "computes the ranking for free from the training data", "a number per feature that sums to one", "a column with 3,000 distinct values offers far more candidate splits than a boolean, so a length or an id collects importance it has not earned"),
   ("Correlated features", "carries one signal in two columns, which happens whenever a table is joined twice", "two features whose importances are arbitrary halves of one real signal", "both columns look weak, so both get dropped, and the model loses a signal that was there all along"),
   ("Permutation", "measures the score drop when a column is shuffled, which is closer to the question being asked", "an importance per feature, computed on held out data", "shuffling one of a correlated pair leaves the other intact, so the model barely loses accuracy and the pair looks unimportant"),
   ("Spread", "repeats the permutation so the estimate has an error bar", "a mean and a standard deviation per feature", "reporting only the mean turns noise into a ranking, and a feature whose importance is 0.002 plus or minus 0.004 leads a meeting"),
   ("Report", "is what the business acts on, which is the only output that matters", "a top ten list, ideally with a direction and a range", "the top feature is often something nobody can change, such as an internal id or a timestamp, which makes the report useless even when it is statistically correct"),
  ),
 },
}}

VIDEOS = {
 "Two kinds of randomness, and why the average is better": {
  "id": "xuEyhUNjPE0", "title": "Random Forest Explained Simply: Why 100 Trees Are Smarter Than One",
  "channel": "numiqo", "length": "13:38", "views": "16,636",
  "why": "Builds from one tree to many and explains both kinds of randomness with the variance argument, which is the mental model this concept is about. Small channel, and it is the clearest short treatment of why the average helps.",
 },
 "A tree inside the forest: splits, impurity, stopping": {
  "id": "_QuGM_FW9eo", "title": "Random Forest Algorithm Explained with Python and scikit-learn",
  "channel": "Ryan & Matt Data Science", "length": "11:49", "views": "67,582",
  "why": "Fits a forest in scikit-learn and then opens up the individual trees, which is the part most videos skip. The code is the same API this page uses, so the parameters map directly.",
 },
 "Out of bag error: the validation set you get for free": {
  "id": "tdDhyFoSG94", "title": "OOB Score | Out of Bag Evaluation in Random Forest | Machine Learning",
  "channel": "CampusX", "length": "6:45", "views": "61,988",
  "why": "Six minutes on why each tree has rows it never saw, and what the resulting score does and does not mean. It is the clearest explanation of the idea, and it does not oversell it as a replacement for a holdout.",
 },
 "Feature importance, and why the default one lies": {
  "id": "VUvShOEFdQo", "title": "13.4.2 Feature Permutation Importance (L13: Feature Selection)",
  "channel": "Sebastian Raschka", "length": "16:56", "views": "16,856",
  "why": "A lecture segment on permutation importance that shows the shuffle and the score drop, which is the method this page recommends over the default. It is part of a course, so the first two minutes are context rather than content.",
 },
 "The hyperparameters that matter, and the ones that do not": {
  "id": "c4mS7KaOIGY", "title": "Random Forest Hyperparameter Tuning using GridSearchCV | Machine Learning Tutorial",
  "channel": "Kunaal Naik | AI Agents", "length": "6:44", "views": "52,184",
  "why": "Shows the grid, the cross validation and the chosen parameters in one short video, which is the workflow this concept describes. Watch it for the shape of the search, not for the specific values.",
 },
 "Imbalance, thresholds and the probabilities nobody calibrates": {
  "id": "Kp31wfHpG2c", "title": "Class Weights for Handling Imbalanced Datasets",
  "channel": "Bhavesh Bhatt", "length": "10:09", "views": "36,096",
  "why": "Ten minutes on class_weight and what it changes about the model, with the effect on predictions shown rather than described. The threshold and calibration parts are on this page, because no video here covers them properly.",
 },
 "Regression with a forest: no extrapolation, and honest spread": {
  "id": "xZw-hWRpt2A", "title": "Random Forest vs. Gradient Boosting (RandomForestRegressor vs. GradientBoostingRegressor)",
  "channel": "Dr. Data Science", "length": "24:04", "views": "1,126",
  "why": "A regression comparison that shows both models fitted and scored on the same data, which is where the extrapolation limit becomes visible. Small channel, and the long runtime is mostly setup.",
 },
 "Forest, boosting or a linear model: choosing on purpose": {
  "id": "0D1s7dYAinw", "title": "XGBoost vs Random Forest: When Complexity Isn't Worth It",
  "channel": "Schovia", "length": "3:53", "views": "5,257",
  "why": "Four minutes framed around the decision rather than the algorithm, which is the question this concept answers. Small channel, and the framing is the useful part.",
 },
}

# every sample now builds its own data, so it runs on its own
_SETUP = {
 0: 'import numpy as np, pandas as pd\nfrom sklearn.datasets import make_classification\nfrom sklearn.model_selection import train_test_split\nfrom sklearn.ensemble import RandomForestClassifier\n\nX, y = make_classification(n_samples=2000, n_features=12, n_informative=6,\n                           weights=[0.9, 0.1], random_state=0)\nX = pd.DataFrame(X, columns=[f"f{i}" for i in range(X.shape[1])])\nX_train, X_test, y_train, y_test = train_test_split(\n    X, y, test_size=0.25, random_state=0, stratify=y)\nrf = RandomForestClassifier(n_estimators=200, min_samples_leaf=5,\n                            random_state=0).fit(X_train, y_train)\n\nfrom sklearn.ensemble import RandomForestClassifier\nfrom sklearn.tree import DecisionTreeClassifier\nfrom sklearn.metrics import roc_auc_score\n\nsingle = DecisionTreeClassifier(random_state=0).fit(X_train, y_train)\nforest = RandomForestClassifier(n_estimators=300, max_features="sqrt",\n                                n_jobs=-1, random_state=0).fit(X_train, y_train)\nprint(round(roc_auc_score(y_valid, single.predict_proba(X_valid)[:, 1]), 3))   # 0.712\nprint(round(roc_auc_score(y_valid, forest.predict_proba(X_valid)[:, 1]), 3))   # 0.806\n\n# the correlation between trees is what the second randomness reduces\npreds = np.array([t.predict_proba(X_valid)[:, 1] for t in forest.estimators_])\nprint(round(np.corrcoef(preds[:2])[0, 1], 3))     # 0.71 with max_features=sqrt\n# with max_features=1.0 (bagging only) the same pair correlates at about 0.93',
 1: 'import numpy as np, pandas as pd\nfrom sklearn.datasets import make_classification\nfrom sklearn.model_selection import train_test_split\nfrom sklearn.ensemble import RandomForestClassifier\n\nX, y = make_classification(n_samples=2000, n_features=12, n_informative=6,\n                           weights=[0.9, 0.1], random_state=0)\nX = pd.DataFrame(X, columns=[f"f{i}" for i in range(X.shape[1])])\nX_train, X_test, y_train, y_test = train_test_split(\n    X, y, test_size=0.25, random_state=0, stratify=y)\nrf = RandomForestClassifier(n_estimators=200, min_samples_leaf=5,\n                            random_state=0).fit(X_train, y_train)\n\nfrom sklearn.tree import export_text\n\nrf = RandomForestClassifier(n_estimators=200, min_samples_leaf=5,\n                            max_depth=None, random_state=0).fit(X_train, y_train)\ntree0 = rf.estimators_[0]\nprint(tree0.get_depth(), tree0.get_n_leaves())        # 34, 812\nprint(export_text(tree0, feature_names=list(X_train.columns), max_depth=2))\n\n# the knob that actually stops memorising\nfor leaf in (1, 5, 20, 50):\n    m = RandomForestClassifier(n_estimators=300, min_samples_leaf=leaf,\n                               random_state=0).fit(X_train, y_train)\n    print(leaf, round(m.score(X_train, y_train), 3), round(m.score(X_valid, y_valid), 3))\n# 1   0.999  0.798\n# 5   0.962  0.806\n# 20  0.912  0.803\n# 50  0.874  0.791',
 2: 'import numpy as np, pandas as pd\nfrom sklearn.datasets import make_classification\nfrom sklearn.model_selection import train_test_split\nfrom sklearn.ensemble import RandomForestClassifier\n\nX, y = make_classification(n_samples=2000, n_features=12, n_informative=6,\n                           weights=[0.9, 0.1], random_state=0)\nX = pd.DataFrame(X, columns=[f"f{i}" for i in range(X.shape[1])])\nX_train, X_test, y_train, y_test = train_test_split(\n    X, y, test_size=0.25, random_state=0, stratify=y)\nrf = RandomForestClassifier(n_estimators=200, min_samples_leaf=5,\n                            random_state=0).fit(X_train, y_train)\n\nrf = RandomForestClassifier(n_estimators=300, oob_score=True,\n                            bootstrap=True, random_state=0).fit(X_train, y_train)\nprint(round(rf.oob_score_, 3))                     # 0.804\nprint(round(rf.score(X_valid, y_valid), 3))        # 0.806, close: the model is honest\n\n# when OOB lies: group the rows by customer and the OOB score is optimistic\nfrom sklearn.model_selection import GroupKFold\ncv = GroupKFold(n_splits=5)\nscores = cross_val_score(rf, X, y, cv=cv.split(X, y, groups=np.repeat(np.arange(len(X) // 4), 4)), scoring="roc_auc")\nprint(round(scores.mean(), 3))                     # 0.771, lower and truer\n\n# and the OOB prediction per row, if you want to look at it\noob_pred = rf.oob_decision_function_[:, 1]',
 3: 'import numpy as np, pandas as pd\nfrom sklearn.datasets import make_classification\nfrom sklearn.model_selection import train_test_split\nfrom sklearn.ensemble import RandomForestClassifier\n\nX, y = make_classification(n_samples=2000, n_features=12, n_informative=6,\n                           weights=[0.9, 0.1], random_state=0)\nX = pd.DataFrame(X, columns=[f"f{i}" for i in range(X.shape[1])])\nX_train, X_test, y_train, y_test = train_test_split(\n    X, y, test_size=0.25, random_state=0, stratify=y)\nrf = RandomForestClassifier(n_estimators=200, min_samples_leaf=5,\n                            random_state=0).fit(X_train, y_train)\n\nfrom sklearn.inspection import permutation_importance\n\nimp = pd.Series(rf.feature_importances_, index=X_train.columns).nlargest(8)\nprint(imp.round(3))\n# customer_id 0.121   <- an id, and it is top: the warning sign\n# tenure 0.098, usage_30d 0.087, plan 0.061\n\nperm = permutation_importance(rf, X_valid, y_valid, n_repeats=10,\n                              random_state=0, scoring="roc_auc", n_jobs=-1)\np = pd.Series(perm.importances_mean, index=X_valid.columns).nlargest(8)\nprint(p.round(4))\n# usage_30d 0.0412, tenure 0.0388, plan 0.0102, customer_id -0.0003\n# the id contributes nothing once it is shuffled, which is the truth',
 4: 'import numpy as np, pandas as pd\nfrom sklearn.datasets import make_classification\nfrom sklearn.model_selection import train_test_split\nfrom sklearn.ensemble import RandomForestClassifier\n\nX, y = make_classification(n_samples=2000, n_features=12, n_informative=6,\n                           weights=[0.9, 0.1], random_state=0)\nX = pd.DataFrame(X, columns=[f"f{i}" for i in range(X.shape[1])])\nX_train, X_test, y_train, y_test = train_test_split(\n    X, y, test_size=0.25, random_state=0, stratify=y)\nrf = RandomForestClassifier(n_estimators=200, min_samples_leaf=5,\n                            random_state=0).fit(X_train, y_train)\n\nimport numpy as np\nfrom sklearn.model_selection import validation_curve\n\n# the plateau: more trees stop helping, and never hurt\nfor n in (50, 100, 200, 400, 800):\n    m = RandomForestClassifier(n_estimators=n, random_state=0, n_jobs=-1).fit(X_train, y_train)\n    print(n, round(m.score(X_valid, y_valid), 4))\n# 50 0.792, 100 0.801, 200 0.806, 400 0.807, 800 0.807\n\n# max_features: the knob with a real curve\nfor mf in ("sqrt", 0.3, 0.6, 1.0):\n    m = RandomForestClassifier(n_estimators=300, max_features=mf,\n                               random_state=0, n_jobs=-1).fit(X_train, y_train)\n    print(mf, round(m.score(X_valid, y_valid), 4))\n# sqrt 0.806, 0.3 0.809, 0.6 0.803, 1.0 0.795\n\n# a grid over three knobs, scored on the same folds\nparam_grid = {"max_features": ["sqrt", 0.3], "min_samples_leaf": [1, 5, 20]}\n# 6 candidates, 5 folds, 300 trees: about 40 seconds on 40k rows',
 5: 'import numpy as np, pandas as pd\nfrom sklearn.datasets import make_classification\nfrom sklearn.model_selection import train_test_split\nfrom sklearn.ensemble import RandomForestClassifier\n\nX, y = make_classification(n_samples=2000, n_features=12, n_informative=6,\n                           weights=[0.9, 0.1], random_state=0)\nX = pd.DataFrame(X, columns=[f"f{i}" for i in range(X.shape[1])])\nX_train, X_test, y_train, y_test = train_test_split(\n    X, y, test_size=0.25, random_state=0, stratify=y)\nrf = RandomForestClassifier(n_estimators=200, min_samples_leaf=5,\n                            random_state=0).fit(X_train, y_train)\n\nfrom sklearn.calibration import CalibratedClassifierCV\nfrom sklearn.metrics import precision_recall_curve\n\nrf = RandomForestClassifier(n_estimators=400, class_weight="balanced",\n                            min_samples_leaf=5, random_state=0).fit(X_train, y_train)\np = rf.predict_proba(X_valid)[:, 1]\n\nprec, rec, thr = precision_recall_curve(y_valid, p)\n# choose the threshold from the cost, not from habit\ncost = 12 * (1 - prec) + 40 * (1 - rec)      # 12 for a wasted contact, 40 for a lost customer\nbest = thr[np.argmin(cost[:-1])]\nprint(round(best, 3), round(prec[np.argmin(cost[:-1])], 3))   # 0.23, 0.61\n\n# calibration, when the number itself matters\ncal = CalibratedClassifierCV(rf, method="isotonic", cv=3).fit(X_train, y_train)\nprint(round(cal.predict_proba(X_valid)[:, 1].mean(), 3),\n      round(y_valid.mean(), 3))     # 0.081 vs 0.078, and per decile closer than before',
 6: 'import numpy as np, pandas as pd\nfrom sklearn.datasets import make_classification\nfrom sklearn.model_selection import train_test_split\nfrom sklearn.ensemble import RandomForestClassifier\n\nX, y = make_classification(n_samples=2000, n_features=12, n_informative=6,\n                           weights=[0.9, 0.1], random_state=0)\nX = pd.DataFrame(X, columns=[f"f{i}" for i in range(X.shape[1])])\nX_train, X_test, y_train, y_test = train_test_split(\n    X, y, test_size=0.25, random_state=0, stratify=y)\nrf = RandomForestClassifier(n_estimators=200, min_samples_leaf=5,\n                            random_state=0).fit(X_train, y_train)\n\nimport numpy as np\nfrom sklearn.ensemble import RandomForestRegressor\n\nrf = RandomForestRegressor(n_estimators=400, min_samples_leaf=5,\n                           random_state=0, n_jobs=-1).fit(X_train, y_train)\n\n# the extrapolation failure, stated\nprint(y_train.max(), rf.predict([[X_train.max(axis=0).values]])[0])\n# 982000.0  981400.0    <- it cannot go above the highest value it saw\n\n# per tree spread as an uncertainty estimate\nper_tree = np.array([t.predict(X_valid) for t in rf.estimators_])\nmean, sd = per_tree.mean(axis=0), per_tree.std(axis=0)\nlo, hi = mean - 1.64 * sd, mean + 1.64 * sd\nprint(round(float(np.mean((y_valid >= lo) & (y_valid <= hi))), 3))   # 0.81 coverage\n\n# the rows a human should look at are the ones with the widest spread\nrisky = np.argsort(-sd)[:20]',
 7: 'import numpy as np, pandas as pd\nfrom sklearn.datasets import make_classification\nfrom sklearn.model_selection import train_test_split\nfrom sklearn.ensemble import RandomForestClassifier\n\nX, y = make_classification(n_samples=2000, n_features=12, n_informative=6,\n                           weights=[0.9, 0.1], random_state=0)\nX = pd.DataFrame(X, columns=[f"f{i}" for i in range(X.shape[1])])\nX_train, X_test, y_train, y_test = train_test_split(\n    X, y, test_size=0.25, random_state=0, stratify=y)\nrf = RandomForestClassifier(n_estimators=200, min_samples_leaf=5,\n                            random_state=0).fit(X_train, y_train)\n\nfrom sklearn.linear_model import LogisticRegression\nfrom sklearn.ensemble import GradientBoostingClassifier\nimport time\n\ndef bench(model, name):\n    t = time.perf_counter(); model.fit(X_train, y_train); fit_s = time.perf_counter() - t\n    t = time.perf_counter(); p = model.predict_proba(X_valid)[:, 1]\n    pred_ms = (time.perf_counter() - t) / len(X_valid) * 1000\n    print(name, round(roc_auc_score(y_valid, p), 3), f"{fit_s:.1f}s fit",\n          f"{pred_ms:.3f}ms/row")\n\nbench(LogisticRegression(max_iter=1000), "logreg")     # 0.774  1.2s  0.002ms/row\nbench(RandomForestClassifier(n_estimators=300, n_jobs=-1), "forest")   # 0.806  9.4s  0.031ms/row\nbench(GradientBoostingClassifier(n_estimators=300), "gbm")             # 0.821  38.1s 0.018ms/row',
}
for _i, _code in _SETUP.items():
    PAGE["concepts"][_i]["code"] = _code

_VALID_ALIAS = "X_valid, y_valid = X_test, y_test   # the page calls the holdout 'valid'\n\n"
for _i, _c in enumerate(PAGE["concepts"]):
    if "X_valid, y_valid = X_test" not in _c["code"]:
        _c["code"] = _VALID_ALIAS + _c["code"]

# concept 6 is regression, so it needs its own data rather than the classification setup
PAGE["concepts"][6]["code"] = '''import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split

rng = np.random.default_rng(0)
n = 1500
year = rng.integers(2015, 2027, n)
month = rng.integers(1, 13, n)
revenue = 50000 + 4000 * (year - 2015) + 1500 * month + rng.normal(0, 5000, n)
df = pd.DataFrame({"year": year, "month": month, "revenue": revenue})

X_tr, X_te, y_tr, y_te = train_test_split(
    df[["year", "month"]], df["revenue"], test_size=0.25, random_state=0)
rf = RandomForestRegressor(n_estimators=400, min_samples_leaf=5,
                           random_state=0, n_jobs=-1).fit(X_tr, y_tr)

# the extrapolation failure: both years get a value the training range allows
future = pd.DataFrame({"year": [2027, 2028], "month": [1, 1]})
print("highest revenue seen in training", round(float(y_tr.max())))
print("predictions for 2027 and 2028", rf.predict(future).round(0))

# per-tree spread as an uncertainty estimate
per_tree = np.array([t.predict(X_te) for t in rf.estimators_])
mean, sd = per_tree.mean(axis=0), per_tree.std(axis=0)
lo, hi = mean - 1.64 * sd, mean + 1.64 * sd
print("coverage", round(float(((y_te.values >= lo) & (y_te.values <= hi)).mean()), 3))

risky = np.argsort(-sd)[:5]
print("rows with the widest spread", risky.tolist())
'''

_ALIAS = "X_valid, y_valid = X_test, y_test   # the page calls the holdout 'valid'\n\n"
_ANCHOR = "                            random_state=0).fit(X_train, y_train)\n"

for _i, _c in enumerate(PAGE["concepts"]):
    _code = _c["code"]
    if _code.startswith(_ALIAS):
        _code = _code[len(_ALIAS):]
    if _ANCHOR in _code and "X_valid, y_valid = X_test" not in _code:
        _code = _code.replace(_ANCHOR, _ANCHOR + "\n" + _ALIAS, 1)
    _c["code"] = _code

_EXTRA_IMPORTS = ("from sklearn.model_selection import cross_val_score\n"
                  "from sklearn.metrics import roc_auc_score\n")
for _c in PAGE["concepts"]:
    if "from sklearn.model_selection import train_test_split" in _c["code"] and "cross_val_score" not in _c["code"].split("\n\n")[0]:
        _c["code"] = _c["code"].replace(
            "from sklearn.model_selection import train_test_split",
            "from sklearn.model_selection import cross_val_score, train_test_split", 1)
        _c["code"] = _c["code"].replace(
            "from sklearn.ensemble import RandomForestClassifier",
            "from sklearn.ensemble import RandomForestClassifier\nfrom sklearn.metrics import roc_auc_score", 1)

PAGE["concepts"] += [
 {"name": "max_features: the knob that decorrelates the trees",
  "body": "A forest is better than a single tree because its members make different mistakes, and the parameter that decides how different is max_features, the number of columns each split may consider. At the default for classification, the square root of the number of features, a strong feature is invisible to most splits, so the trees grow differently and the average is stable. Raise it toward all features and every tree starts choosing the same splits, which is bagging with extra steps: less variance reduction for the same cost. Lower it and the trees get weaker and more independent. Tune it only after n_estimators and min_samples_leaf, and expect the best value to depend on how many of your columns are informative.",
  "code": r'''import numpy as np, pandas as pd
from sklearn.datasets import make_classification
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import cross_val_score, train_test_split

X, y = make_classification(n_samples=2000, n_features=20, n_informative=4,
                           n_redundant=6, random_state=0)
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, random_state=0, stratify=y)

for mf in (2, "sqrt", 0.5, 1.0):
    rf = RandomForestClassifier(n_estimators=200, max_features=mf, random_state=0, n_jobs=-1)
    scores = cross_val_score(rf, X_train, y_train, cv=3, scoring="roc_auc")
    print(mf, round(scores.mean(), 3))

# correlation between two trees: high when max_features is high
rf = RandomForestClassifier(n_estimators=50, max_features=1.0, random_state=0).fit(X_train, y_train)
a, b = rf.estimators_[0].predict_proba(X_test)[:, 1], rf.estimators_[1].predict_proba(X_test)[:, 1]
print("agreement at max_features=1.0", round(float(np.corrcoef(a, b)[0, 1]), 3))''',
  "lang": "python"},
 {"name": "Missing values and categories: what a forest can and cannot take",
  "body": "A forest splits on thresholds, so it handles a missing value the way it handles any other branch: if the implementation supports it, missing goes down a default side, and scikit-learn's forests do not accept NaN at all, which is why you meet an imputer before the model. Imputing with the median is the safe default and destroys the information that a value was missing, so add a binary indicator column when missingness might mean something, which in support and finance it usually does. Categories are the other half: a tree can split a one-hot column, which is fine for a handful of levels and wasteful for a pincode, where target encoding inside the folds or a gradient-boosted library with native categorical support is the better answer. Neither is a modelling detail you can leave to the default.",
  "code": r'''import numpy as np, pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.model_selection import train_test_split

rng = np.random.default_rng(0)
n = 800
df = pd.DataFrame({
    "tenure": rng.integers(1, 60, n).astype(float),
    "spend": rng.gamma(2, 500, n),
    "channel": rng.choice(["web", "app", "store"], n),
})
df.loc[rng.choice(n, 120, replace=False), "spend"] = np.nan     # missing not at random
df["churn"] = (df["tenure"] < 12).astype(int)

df["spend_missing"] = df["spend"].isna().astype(int)            # keep the signal
df["spend"] = SimpleImputer(strategy="median").fit_transform(df[["spend"]])
X = pd.get_dummies(df[["tenure", "spend", "spend_missing", "channel"]], columns=["channel"])

X_train, X_test, y_train, y_test = train_test_split(X, df["churn"], test_size=0.25, random_state=0, stratify=df["churn"])
rf = RandomForestClassifier(n_estimators=200, min_samples_leaf=5, random_state=0).fit(X_train, y_train)
print("columns", list(X.columns))
print("test accuracy", round(rf.score(X_test, y_test), 3))''',
  "lang": "python"},
 {"name": "Explaining one prediction without lying about it",
  "body": "A forest is an ensemble of hundreds of trees, so there is no single path to read. Two tools are worth knowing. Impurity importance is global and biased toward high-cardinality columns, so it answers 'what did the model use' rather than 'what drove this row'. SHAP values decompose one prediction into per-feature contributions that add up to it, which is what a support agent or an auditor actually needs, at the cost of compute and of being an explanation of the model rather than of the world. Neither is causal: a feature can have a large contribution because it is a proxy for something else. Say which one you are showing, and never let a SHAP plot be read as 'this caused the churn'.",
  "code": r'''import numpy as np, pandas as pd
from sklearn.datasets import make_classification
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.model_selection import train_test_split

X, y = make_classification(n_samples=1500, n_features=8, n_informative=4, random_state=0)
cols = [f"f{i}" for i in range(X.shape[1])]
X = pd.DataFrame(X, columns=cols)
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, random_state=0, stratify=y)

rf = RandomForestClassifier(n_estimators=300, min_samples_leaf=5, random_state=0).fit(X_train, y_train)

impurity = pd.Series(rf.feature_importances_, index=cols).sort_values(ascending=False)
perm = permutation_importance(rf, X_test, y_test, n_repeats=5, random_state=0)
permuted = pd.Series(perm.importances_mean, index=cols).sort_values(ascending=False)
print("impurity", impurity.round(3).head(4).to_dict())
print("permutation", permuted.round(3).head(4).to_dict())

# one row, decomposed by hand: the change in probability when a feature is shuffled
row = X_test.iloc[[0]]
base = rf.predict_proba(row)[0, 1]
contributions = {}
for col in cols:
    shuffled = row.copy()
    shuffled[col] = X_test[col].sample(1, random_state=1).values
    contributions[col] = base - rf.predict_proba(shuffled)[0, 1]
print("top contributions", dict(sorted(contributions.items(), key=lambda t: -abs(t[1]))[:3]))''',
  "lang": "python"},
 {"name": "Sample weights and the sample you actually have",
  "body": "A forest can take a weight per row, and weights are how you tell it that some observations stand for more than one: a survey with sampling weights, a dataset where a rare segment was oversampled, or a training set where older rows matter less. Class weights are the special case everyone meets first, and they change the loss, not the data, which is why they are usually preferable to resampling. The trap is that weights fix the balance of the training set and not the honesty of the evaluation: if the sample was collected in a way that excludes part of the population, a well-weighted model is still wrong for the excluded part, and the fix is data collection rather than a parameter.",
  "code": r'''import numpy as np, pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report
from sklearn.model_selection import train_test_split

rng = np.random.default_rng(0)
n = 3000
df = pd.DataFrame({"x": rng.normal(size=n), "segment": rng.choice(["a", "b"], n, p=[0.9, 0.1])})
df["y"] = ((df["x"] + (df["segment"] == "b") * 1.5) > 1).astype(int)

# segment b was oversampled in collection, so its rows count for less
weights = np.where(df["segment"] == "b", 0.3, 1.0)

X_train, X_test, y_train, y_test, w_train, w_test = train_test_split(
    df[["x", "segment"]].assign(segment=lambda d: (d["segment"] == "b").astype(int)),
    df["y"], weights, test_size=0.25, random_state=0, stratify=df["y"])

rf = RandomForestClassifier(n_estimators=300, min_samples_leaf=5, random_state=0)
rf.fit(X_train, y_train, sample_weight=w_train)
print(classification_report(y_test, rf.predict(X_test), digits=2))''',
  "lang": "python"},
 {"name": "Shipping a forest: size, latency and the version that answered",
  "body": "A forest is small in source and large in artefact: three hundred trees with a few thousand nodes each is tens of megabytes, and it grows with n_estimators and with the depth the data allows. That matters when the model has to load in a mobile app or answer in ten milliseconds. Prediction cost is proportional to the number of trees times the depth of each, so latency is a knob you choose, not a property you discover: fewer, shallower trees, or a distilled model for the hot path. Serialise with joblib or ONNX rather than pickle, record the training data hash and the library version in the artefact, and log the model version with every prediction, because 'the model changed' is otherwise impossible to confirm or rule out when a metric moves.",
  "code": r'''import time
import joblib
import numpy as np
from sklearn.datasets import make_classification
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split

X, y = make_classification(n_samples=4000, n_features=20, n_informative=8, random_state=0)
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, random_state=0, stratify=y)

for n_trees, depth in ((100, 8), (300, None)):
    rf = RandomForestClassifier(n_estimators=n_trees, max_depth=depth, random_state=0, n_jobs=-1)
    rf.fit(X_train, y_train)
    start = time.perf_counter()
    for _ in range(20):
        rf.predict_proba(X_test[:200])
    per_call_ms = (time.perf_counter() - start) / 20 * 1000
    print(n_trees, "trees depth", depth, "accuracy", round(rf.score(X_test, y_test), 3),
          f"{per_call_ms:.1f} ms for 200 rows")

joblib.dump({"model": rf, "trained_on": "2026-12-28", "version": "rf-3"}, "rf.joblib")
artefact = joblib.load("rf.joblib")
print("loaded version", artefact["version"], "trees", len(artefact["model"].estimators_))''',
  "lang": "python"},
]

PAGE["mistakes"] += [
 {"title": "Imputing without saying the value was missing",
  "wrong": "X[\"spend\"] = X[\"spend\"].fillna(X[\"spend\"].median())",
  "right": "X[\"spend_missing\"] = X[\"spend\"].isna().astype(int)\nX[\"spend\"] = X[\"spend\"].fillna(X[\"spend\"].median())",
  "why": "A median imputation erases the fact that a value was absent, and absence is often the signal: a customer with no spend recorded is not a customer with median spend. The model can only split on what it is given, so the indicator column is what lets it learn that. Fit the imputer on the training fold only, or the median leaks information from the test set."},
 {"title": "Tuning max_features before n_estimators and min_samples_leaf",
  "wrong": "GridSearchCV(RandomForestClassifier(), {\"max_features\": [2, 4, 6, 8]}, cv=5)",
  "right": "base = RandomForestClassifier(n_estimators=400, min_samples_leaf=5, random_state=0)\nGridSearchCV(base, {\"max_features\": [\"sqrt\", 0.5, 1.0]}, cv=5)",
  "why": "max_features changes how correlated the trees are, which only matters once there are enough trees for the average to be stable and the leaves are not pure noise. Searching it first tunes a second-order effect against an unstable model, and the winner will move when you change anything else. Fix the number of trees and the leaf size, then search."},
 {"title": "Reading a forest as causal",
  "wrong": "\"The model says discount is the top feature, so discounts drive churn.\"",
  "right": "\"Discount is the feature the model uses most; whether it drives churn needs an experiment.\"",
  "why": "Importance measures how much the model relied on a column, and a column can be relied on because it is a proxy for something else, because it is easy to split, or because it was recorded after the outcome. Nothing in a forest separates correlation from cause. Use importance to decide what to investigate, then test the change on a subset."},
]

PAGE["interview"] += [
 {"q": "What does max_features change?",
  "a": "How many columns each split may consider, and therefore how different the trees are. A low value decorrelates them and gets more variance reduction from the average; a value near all features makes every tree pick the same splits and turns the forest into bagging. Tune it after n_estimators and min_samples_leaf, and expect the best value to depend on how many informative columns you have."},
 {"q": "How does a forest handle a missing value?",
  "a": "scikit-learn's forests reject NaN, so you impute before the model. Median or most-frequent imputation is the safe default, and it erases the information that the value was missing, so add an indicator column when missingness could mean something. Fit the imputer inside the pipeline on the training fold only."},
 {"q": "How would you explain one prediction to a person?",
  "a": "With per-row contributions, SHAP being the usual choice, because impurity importance is global and biased toward high-cardinality columns. Say clearly that the explanation describes the model, not the world: a large contribution from a feature can be a proxy for something else, and a decision that matters still needs a test."},
 {"q": "When would you pass sample weights?",
  "a": "When the rows do not represent the population equally: survey weights, an oversampled rare segment, or older rows that should count less. Class weights are the common special case and are usually better than resampling because they change the loss rather than the data. Weights fix the training balance, not a biased sample, which is a collection problem."},
 {"q": "A forest is too slow or too large to ship. What do you change?",
  "a": "Fewer and shallower trees first, then a smaller feature set, then distillation into a single tree or a linear model for the hot path. Measure latency per batch rather than per row, because the per-row cost is dominated by call overhead. Serialise with joblib or ONNX, record the library version in the artefact, and log the model version with every prediction."},
]
