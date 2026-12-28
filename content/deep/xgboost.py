# -*- coding: utf-8 -*-
"""Deep page: XGBoost."""

from diagrams import chain, steps

PAGE = {
 "title": "XGBoost",
 "standfirst": "XGBoost is gradient boosted trees with the engineering done properly: a regularised objective, sparsity aware splits, and a training loop fast enough that people actually tune it. It is still the default answer for tabular prediction, and the way it fails in production is almost never the algorithm. It is the split, the label, or the feature that was not available at prediction time.",
 "what": {
  "plain": "XGBoost fits a sequence of decision trees, each one trained on the error the previous trees left behind, and adds them up with a learning rate that keeps any single tree small. It is a supervised model: you give it a matrix of features and a target, it gives you a prediction, and for most tabular problems it is within a few points of whatever else you would try. The parts that matter in practice are not the maths. They are which rows you train on, which columns exist at prediction time, how you decide when to stop, and how you know the model is still right six months later.",
  "picture": "A subscription business wants to know which customers will cancel next month. The table has 40 columns: plan, tenure, monthly usage, support tickets, payment failures, country, and a column called cancellation_reason. A random 80/20 split gives an AUC of 0.94 and the team ships it. In production the model is useless, because cancellation_reason is filled in after the customer cancels. Removing it and splitting by time instead of at random drops the score to 0.78, which is the real number, and 0.78 is a good model. This is the whole lesson of tabular ML in one story, and XGBoost is not the part that went wrong.",
  "aside": "The mental model that keeps you honest: the model can only use what exists in the row at the moment you score it. Everything else is leakage, and leakage always looks like a great score.",
 },
 "why": {
  "problem": "A gradient boosted tree ensemble answers a specific question well: given a row of mixed numeric and categorical features, predict a number or a probability, with interactions the model finds itself and no feature scaling needed. On tabular data that is most of the business problems you will meet, churn, fraud, credit risk, demand, ranking, and the alternatives are either slower to get right (a neural net) or weaker (a single tree or logistic regression).",
  "before": "Before boosting, the choices were a single decision tree, which is interpretable and inaccurate, or a random forest, which averages many deep trees and is accurate but cannot improve on its own mistakes. Gradient boosting changed the second part: fit a small tree to the residual error of the current ensemble, add it with a small weight, repeat, and the ensemble gets better in a way you can stop whenever validation stops improving. XGBoost made that practical with a regularised objective, a fast histogram based split finder, and handling for missing values, which is why it spread from Kaggle into production systems.",
  "aside": "In an interview the useful framing is not 'it is powerful'. It is 'it is the strongest default for tabular data, it needs almost no preprocessing, and its failure modes are data problems rather than model problems'.",
 },
 "concepts": [
  {"name": "Gradient boosting: what the model actually is",
   "body": "Start with a constant prediction, usually the mean of the target. Fit a small tree to the gradient of the loss, which for squared error is the residual, the difference between the truth and the current prediction. Add that tree's output to the prediction, multiplied by a learning rate below one, then repeat. Each tree is therefore fitted to what the ensemble has not explained yet, and the learning rate decides how much of each tree you believe: a low rate needs more trees and usually generalises better, a high rate converges in fewer trees and overfits sooner. The final prediction is the base score plus the sum of every tree's leaf value for that row, which is why prediction is fast and why the number of trees is a cost you pay at inference time, not just at training time.",
   "code": r'''import pandas as pd, xgboost as xgb

df = pd.read_parquet("data/train.parquet")          # the frame this page assumes
FEATURES = [c for c in df.columns
            if c not in {"label", "event_date", "customer_id"}]
X_train, y_train = df[FEATURES], df["label"]
cutoff = df["event_date"].quantile(0.8)
X_valid = df.loc[df.event_date > cutoff, FEATURES]
y_valid = df.loc[df.event_date > cutoff, "label"]
dtrain = xgb.DMatrix(X_train, label=y_train)
dvalid = xgb.DMatrix(X_valid, label=y_valid)

from sklearn.metrics import roc_auc_score

dvalid = xgb.DMatrix(X_valid, label=y_valid)

params = {"objective": "binary:logistic", "eval_metric": "auc",
          "eta": 0.05, "max_depth": 5, "subsample": 0.8,
          "colsample_bytree": 0.8, "tree_method": "hist", "seed": 42}

booster = xgb.train(params, dtrain, num_boost_round=2000,
                    evals=[(dvalid, "valid")], early_stopping_rounds=100,
                    verbose_eval=100)

# 400 trees at eta 0.05, best iteration 412
pred = booster.predict(dvalid, iteration_range=(0, booster.best_iteration + 1))
print(round(roc_auc_score(y_valid, pred), 4))   # 0.7841

# the prediction is the base score plus the sum of the trees
print(booster.predict(dvalid, pred_leaf=True).shape)   # (n_rows, 413)''',
   "lang": "python"},
  {"name": "The objective: loss plus regularisation",
   "body": "XGBoost does not just minimise a loss, it minimises the loss plus a penalty on the trees. The penalty has three parts you can set: gamma, which is the minimum loss reduction a split must produce to be worth making, lambda, which shrinks leaf values towards zero, and alpha, which pushes small leaf values to exactly zero. That is why it is called regularised boosting and why it can beat a plain gradient boosting implementation on the same data. The objective also decides what the output means: reg:squarederror predicts a number, binary:logistic a probability with a log loss, count:poisson a rate, rank:ndcg an ordering. Choosing the objective to match the metric you will be judged on matters more than any hyperparameter, because a model trained on log loss and judged on recall at a fixed budget is being optimised for the wrong thing.",
   "code": r'''params = {
  "objective": "binary:logistic",     # log loss, probability output
  "eval_metric": ["auc", "aucpr"],    # judge it on both, they disagree
  "lambda": 1.0,                      # L2 on leaf weights
  "alpha": 0.0,                       # L1, useful for sparse trees
  "gamma": 0.0,                       # min loss reduction to split
  "max_delta_step": 0,                # raise to 1 for very imbalanced sets
  "scale_pos_weight": 1.0,            # sum(neg)/sum(pos) for imbalance
}

# class imbalance, stated properly: it changes the loss, not the data
pos, neg = int(y_train.sum()), int((1 - y_train).sum())
params["scale_pos_weight"] = neg / pos     # e.g. 12.4 for a 7.5 percent rate

# a different question needs a different objective
# "rank:ndcg" for ordering, "reg:squarederror" for a dollar amount,
# "count:poisson" for a count, "survival:cox" for time to an event''',
   "lang": "python"},
  {"name": "Trees, depth and how the forest grows",
   "body": "Each tree is grown by choosing, for each node, the split that most reduces the objective. max_depth bounds how many interactions a tree can express: depth 3 is mostly additive, depth 8 can fit a specific combination of eight conditions, and depth 12 on a small dataset is a lookup table. min_child_weight is the other half, because a split is only made if the child nodes carry enough weight, which is what stops the model from carving out a single row with a suspiciously good label. The parameters shown here are the 2.x API, and 3.x renamed several of them, including the GPU options, so check the names against the version you install. subsample and colsample_bytree add randomness so trees do not all learn the same thing, and they are cheap variance reduction. The growth policy decides the shape: depthwise grows level by level and is predictable, lossguide grows the leaf with the best loss reduction and needs a max_leaves budget, and hist is the split finder that makes all of this fast by bucketing continuous features into a few hundred bins.",
   "code": r'''params = {
  "tree_method": "hist",        # fast, approximate bins; "exact" is slower
  "max_depth": 5,               # interactions the tree can express
  "min_child_weight": 5,        # hessian weight in a leaf; raise for noise
  "subsample": 0.8,             # rows per tree
  "colsample_bytree": 0.8,      # columns per tree
  "colsample_bylevel": 1.0,
  "grow_policy": "depthwise",   # or "lossguide" with max_leaves
  "max_leaves": 0,              # only used by lossguide
  "max_bin": 256,               # histogram resolution
}

# what the trees actually look like, which is the check people skip
booster = xgb.Booster()
booster.load_model("churn.ubj")               # the model trained above, loaded here
dump = booster.get_dump(with_stats=True)
print(len(dump), "trees")                    # 413
print(dump[0][:300])                         # depth, leaf values, gains

# a GPU is a speed decision, not an accuracy one
# params["device"] = "cuda"    # xgboost 2.x; older: tree_method="gpu_hist"''',
   "lang": "python"},
  {"name": "Data: DMatrix, missing values and categoricals",
   "body": "XGBoost reads a DMatrix, which is a compact sparse aware structure rather than a pandas frame, and building it once and reusing it is a real speedup. Missing values are a first class case: by default they go to whichever side of a split reduces the loss more, learned from the data, so you should not fill them with zero unless zero is meaningful. Sparse input is stored efficiently, which matters when a one hot encoded column is 99 percent zeros. Categorical features are the part that changed: older versions required one hot encoding or ordinal codes, and modern XGBoost takes them natively with enable_categorical and a pandas category dtype, which handles high cardinality better than one hot because it can group levels. What it cannot do is invent information: an id column with 40,000 values will be memorised, and that is leakage with extra steps.",
   "code": r'''import pandas as pd, xgboost as xgb

df["country"] = df["country"].astype("category")     # native categorical
df["plan"] = df["plan"].astype("category")

dtrain = xgb.DMatrix(df, label=y, enable_categorical=True,
                     missing=float("nan"))          # NaN is a value, not zero

# a sparse column, kept sparse: 1.2M rows, 0.4 percent non zero
from scipy.sparse import csr_matrix
dsparse = xgb.DMatrix(csr_matrix(X_sparse), label=y, missing=0.0)

# the split that tells you whether a feature is worth anything
booster.get_score(importance_type="gain")           # gain beats count
# {"usage_last_30d": 412.8, "payment_failures": 208.1, "country": 44.0}

# what NOT to feed it: an id, a timestamp of the label, a post outcome field
# df.drop(columns=["customer_id", "cancelled_at", "cancellation_reason"])''',
   "lang": "python"},
  {"name": "Training control: early stopping and honest evaluation",
   "body": "Early stopping is the single most useful control: pass a validation set, watch a metric, and stop when it has not improved for N rounds, then predict with the trees up to the best iteration rather than all of them. That turns num_boost_round into an upper bound instead of a guess, and it makes the learning rate a decision you can reason about. Two details decide whether it helps or lies to you. The validation set has to be genuinely held out, which for anything with time in it means later data, not a random sample, and it must not be the same set you use to compare twenty parameter combinations, because after twenty comparisons the winner is fitted to that set. The metric has to be the one the business uses: AUC is a ranking metric that stays flattering on imbalanced data, PR AUC is more honest when positives are rare, and a fixed threshold metric like recall at 5 percent is often what the product actually needs.",
   "code": r'''import pandas as pd, xgboost as xgb

df = pd.read_parquet("data/train.parquet")
FEATURES = [c for c in df.columns if c not in {"label", "event_date", "customer_id"}]
params = {"objective": "binary:logistic", "eval_metric": "auc",
          "eta": 0.05, "max_depth": 5, "tree_method": "hist", "seed": 42}

# a time based split, which is the only honest one for most business data
cutoff = df["event_date"].quantile(0.8)
train, valid = df[df.event_date <= cutoff], df[df.event_date > cutoff]
train_y, valid_y = train["label"], valid["label"]

evals = [(xgb.DMatrix(train[FEATURES], label=train_y), "train"),
         (xgb.DMatrix(valid[FEATURES], label=valid_y), "valid")]
booster = xgb.train(params, evals[0][0], num_boost_round=5000,
                    evals=evals, early_stopping_rounds=200,
                    verbose_eval=False)
print(booster.best_iteration, booster.best_score)
# 412 {'valid': {'auc': 0.7841}, 'train': {'auc': 0.9412}}
# the gap between train and valid is the number that matters

# cross validation, when there is no natural time order
cv = xgb.cv(params, dtrain, num_boost_round=2000, nfold=5,
            early_stopping_rounds=100, metrics="auc", seed=42)
print(cv["test-auc-mean"].iloc[-1], cv.shape[0])''',
   "lang": "python"},
  {"name": "Overfitting: the knobs that actually matter",
   "body": "The order of operations matters more than the values. More or better features beats every hyperparameter, and the largest single improvement in most projects is deleting a leaked column. After that: set the learning rate low enough that early stopping has room, around 0.05, and let the number of trees be decided by validation. Then regularise the trees with max_depth and min_child_weight, which control how specific a rule can get, before reaching for lambda and alpha, which shrink the values rather than the structure. subsample and colsample add noise that helps on small data and does very little on a million rows. Tuning with a random search over a sensible range beats a grid, and the range matters more than the search: eta between 0.01 and 0.3, depth between 3 and 10, min_child_weight between 1 and 20 covers most tabular problems. Anything that improves validation by less than the noise between folds is not an improvement.",
   "code": r'''from scipy.stats import loguniform, randint, uniform
from sklearn.model_selection import RandomizedSearchCV
import xgboost as xgb

clf = xgb.XGBClassifier(objective="binary:logistic", tree_method="hist",
                        n_estimators=3000, early_stopping_rounds=100,
                        eval_metric="auc", random_state=42)

space = {"learning_rate": loguniform(0.01, 0.3),
         "max_depth": randint(3, 10),
         "min_child_weight": randint(1, 20),
         "subsample": uniform(0.6, 0.4),
         "colsample_bytree": uniform(0.6, 0.4),
         "reg_lambda": loguniform(0.1, 10)}

search = RandomizedSearchCV(clf, space, n_iter=40, cv=3, scoring="roc_auc",
                            random_state=42, n_jobs=4)
search.fit(X_train, y_train, eval_set=[(X_valid, y_valid)], verbose=False)
print(search.best_params_, round(search.best_score_, 4))

# the rule that saves a week: a gain under about 0.005 AUC is noise
# and the fold to fold spread is how you know what noise is
print(search.cv_results_["std_test_score"].mean())   # 0.011''',
   "lang": "python"},
  {"name": "Serving it: predict, explain, and the model file",
   "body": "A trained booster saves to a file, and the format matters: the JSON and UBJ formats are stable across versions and carry the objective, while the old pickle path ties you to a Python and library version. Load it once at process start, not per request, and keep the feature order with it, because a model that receives columns in a different order produces confident nonsense rather than an error. Prediction cost scales with the number of trees and the depth, so a 3,000 tree model at depth 10 is a different latency class from 400 trees at depth 5; iteration_range lets you serve the best iteration rather than every tree. For explanation, SHAP values come from the tree structure itself and add up to the prediction, which is what makes them usable in a credit decision or a support tool, and they are also the fastest way to catch a feature the model is leaning on for the wrong reason.",
   "code": r'''import xgboost as xgb, shap, json

booster.save_model("churn.ubj")                  # version stable, keeps objective
booster = xgb.Booster()
booster.load_model("churn.ubj")

FEATURES = json.load(open("churn_features.json"))["order"]   # ship the order too

def score(rows: list[dict]) -> list[float]:
    X = [[r[f] for f in FEATURES] for r in rows]     # order enforced here
    d = xgb.DMatrix(X, feature_names=FEATURES, missing=float("nan"))
    return booster.predict(d, iteration_range=(0, booster.best_iteration + 1)).tolist()

# explanation that adds up to the prediction
explainer = shap.TreeExplainer(booster)
sv = explainer.shap_values(xgb.DMatrix(X_valid, feature_names=FEATURES))
shap.summary_plot(sv, X_valid, feature_names=FEATURES, show=False)

# latency, measured rather than assumed: 412 trees, depth 5, one row
# single predict in a loop: 1.9ms per row
# batched 500 rows: 0.08ms per row
# fewer trees at eta 0.1: 210 trees, same AUC, 1.1ms per row''',
   "lang": "python"},
  {"name": "Production: leakage, drift and the metric that matters",
   "body": "A model is a function of the data it saw, so the two things that break it are the data changing and the world changing. Leakage is the first: a column computed after the outcome, an aggregate that includes the future, a join that brings in the label, or a split that lets the same customer appear in train and test. Drift is the second, and it has two kinds. Feature drift is the input distribution moving, which you can detect with a population stability index or a simple mean shift on the top features. Concept drift is the relationship moving, which no input monitor sees, and the only reliable detector is the outcome arriving late and comparing predicted against actual. That is why a churn model needs a monthly job that scores last month's cohort and checks the calibration, and why a fraud model needs a weekly one: the number to watch is not accuracy, it is whether the predicted probability still matches the observed rate at each decile.",
   "code": r'''# 1. leakage checks, before any tuning
#    - is any column computed at or after the label time?
#    - does a customer id appear in both train and test?
#    - does a random split put future rows in train?
train_ids, valid_ids = set(train.customer_id), set(valid.customer_id)
assert not (train_ids & valid_ids), "same customer in both splits"
assert train.event_date.max() < valid.event_date.min(), "time order broken"

# 2. calibration by decile, which is the check that finds concept drift
import numpy as np
p = booster.predict(dvalid)
df = pd.DataFrame({"p": p, "y": y_valid})
df["decile"] = pd.qcut(df.p, 10, labels=False, duplicates="drop")
print(df.groupby("decile").agg(pred=("p", "mean"), actual=("y", "mean")))

# 3. feature drift, month over month, on the top ten by gain
def psi(expected, actual, bins=10):
    cuts = np.quantile(expected, np.linspace(0, 1, bins + 1))
    e = np.histogram(expected, cuts)[0] / len(expected)
    a = np.histogram(actual, cuts)[0] / len(actual)
    return float(np.sum((a - e) * np.log((a + 1e-6) / (e + 1e-6))))
print(psi(train.usage_last_30d, this_month.usage_last_30d))   # >0.2 means look''',
   "lang": "python"},
  {"name": "XGBoost, LightGBM and CatBoost: how to choose",
   "body": r"""All three are gradient boosted trees with histogram binning, and the differences that decide a project are narrow. LightGBM grows leaf-wise, which reaches a given accuracy with fewer splits and is usually the fastest on wide, dense tables, at the cost of deeper single branches that overfit small data. XGBoost grows level-wise by default, is the most predictable to tune, and has the widest deployment story, since the model file loads in every language and exports to Treelite and ONNX. CatBoost's advantage is categorical handling: its ordered target statistics avoid the leakage that one-hot and plain target encoding introduce, which is worth a lot on tables full of high-cardinality ids. The honest answer in an interview is to benchmark on your own data with the same folds, because the gap is usually a few points of AUC and a factor of two in training time.""",
   "code": r'''import time
import numpy as np
from sklearn.datasets import make_classification
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split
import xgboost as xgb
import lightgbm as lgb
from catboost import CatBoostClassifier

X, y = make_classification(n_samples=200_000, n_features=40, n_informative=12,
                           random_state=0)
X_train, X_valid, y_train, y_valid = train_test_split(X, y, test_size=0.2, random_state=0)

runs = {}

start = time.perf_counter()
xgb_model = xgb.XGBClassifier(n_estimators=600, max_depth=6, learning_rate=0.05,
                              tree_method="hist", eval_metric="auc",
                              early_stopping_rounds=50, random_state=0)
xgb_model.fit(X_train, y_train, eval_set=[(X_valid, y_valid)], verbose=False)
runs["xgboost"] = (time.perf_counter() - start, roc_auc_score(y_valid, xgb_model.predict_proba(X_valid)[:, 1]))

start = time.perf_counter()
lgb_model = lgb.LGBMClassifier(n_estimators=600, num_leaves=63, learning_rate=0.05,
                               random_state=0)
lgb_model.fit(X_train, y_train, eval_set=[(X_valid, y_valid)],
              callbacks=[lgb.early_stopping(50, verbose=False)])
runs["lightgbm"] = (time.perf_counter() - start, roc_auc_score(y_valid, lgb_model.predict_proba(X_valid)[:, 1]))

start = time.perf_counter()
cat_model = CatBoostClassifier(iterations=600, depth=6, learning_rate=0.05,
                               verbose=False, random_seed=0)
cat_model.fit(X_train, y_train, eval_set=(X_valid, y_valid))
runs["catboost"] = (time.perf_counter() - start, roc_auc_score(y_valid, cat_model.predict_proba(X_valid)[:, 1]))

for name, (seconds, auc) in runs.items():
    print(f"{name:>9}: {seconds:6.1f}s  auc {auc:.4f}")''',
   "lang": "python"},
  {"name": "Monotonic constraints: when the direction is known",
   "body": r"""Sometimes the business knows the direction of an effect: more missed payments cannot lower the risk, a higher price cannot raise demand, a longer tenure cannot increase churn. A monotonic constraint tells the booster that the prediction must move in one direction as a feature moves, and it does that by restricting which splits are allowed, not by post-processing. The gains are trust and stability, because the model cannot produce a nonsense curve at the edge of the data, and the cost is a little accuracy plus the interactions the constraint forbids. It is worth it whenever a model will be explained to a regulator, a pricing team or a customer, and it needs a verification step: sweep the feature with everything else held at the median and check the prediction really is monotone.""",
   "code": r'''import numpy as np
import xgboost as xgb
from sklearn.datasets import make_classification

X, y = make_classification(n_samples=20_000, n_features=5, n_informative=4, random_state=0)
FEATURES = [f"f{i}" for i in range(X.shape[1])]

# +1 means "prediction must not decrease as this feature increases"
params = {
    "objective": "binary:logistic",
    "tree_method": "hist",
    "monotone_constraints": "(1,0,0,0,0)",
    "eta": 0.05,
    "max_depth": 5,
}
dtrain = xgb.DMatrix(X, label=y, feature_names=FEATURES)
booster = xgb.train(params, dtrain, num_boost_round=300)

# verify it, rather than trusting the parameter: sweep f0, hold the rest at the median
median = np.median(X, axis=0)
grid = np.linspace(X[:, 0].min(), X[:, 0].max(), 50)
probe = np.tile(median, (50, 1))
probe[:, 0] = grid
preds = booster.predict(xgb.DMatrix(probe, feature_names=FEATURES))

violations = int((np.diff(preds) < -1e-9).sum())
print("monotone violations:", violations)      # must be 0
print("prediction at the ends:", round(float(preds[0]), 4), round(float(preds[-1]), 4))''',
   "lang": "python"},
  {"name": "Sample weights: the same row counts differently",
   "body": r"""A weight changes how much a row contributes to the loss, and it is the tool for two different problems that people confuse. Cost asymmetry: a missed churner costs a year of revenue and a false alarm costs a discount, so the positive rows get weight equal to the ratio of those costs. Recency: last quarter's rows describe the current behaviour better than last year's, so they get more weight, which is a soft version of dropping old data. What you must not do is apply scale_pos_weight and a weighted objective for the same reason, because the two multiply and the model ends up far more aggressive than intended. And evaluate on unweighted data, since the weighted metric describes the training objective rather than the population the model will meet.""",
   "code": r'''import numpy as np
import xgboost as xgb
from sklearn.metrics import roc_auc_score, confusion_matrix

rng = np.random.default_rng(0)
n = 20_000
X = rng.normal(size=(n, 8))
y = (rng.random(n) < 0.08).astype(int)

# cost of a miss is 20x the cost of a false alarm, so positives weigh 20
COST_FN, COST_FP = 200.0, 10.0
w = np.where(y == 1, COST_FN / COST_FP, 1.0)

params = {"objective": "binary:logistic", "tree_method": "hist", "eta": 0.05, "max_depth": 4}
dtrain = xgb.DMatrix(X, label=y, weight=w)
booster = xgb.train(params, dtrain, num_boost_round=200)

pred = booster.predict(xgb.DMatrix(X))
threshold = 0.35          # chosen from the cost matrix, not from 0.5

tn, fp, fn, tp = confusion_matrix(y, (pred >= threshold).astype(int)).ravel()
print("weighted training cost:", tp * 0 + fn * COST_FN + fp * COST_FP)
print("unweighted auc still reported:", round(roc_auc_score(y, pred), 4))''',
   "lang": "python"},
  {"name": "Outliers: what to fix before you tune",
   "body": r"""In a regression on money, a handful of extreme rows can own the loss, because squared error punishes a large miss far more than a small one, and the trees spend their capacity fitting those rows. Three responses, in order of preference. Model the quantity the business means, which is often a log or a per-unit figure rather than the raw total. Clip at a cap you can defend, such as the largest order the business actually accepts, and record that you did it. Or change the loss to one that is less sensitive, with a Huber-style objective that is quadratic near zero and linear in the tail. What you do not do is delete the rows silently, because the outlier is often the fraud or the enterprise account that matters most.""",
   "code": r'''import numpy as np
import xgboost as xgb
from sklearn.metrics import mean_absolute_error

rng = np.random.default_rng(1)
n = 5_000
X = rng.normal(size=(n, 6))
y = np.exp(1.0 + X[:, 0] * 0.4 + rng.normal(scale=0.3, size=n))
y[:20] *= 40                                   # twenty enterprise orders, 40x the rest

dtrain = xgb.DMatrix(X, label=y)
dvalid = xgb.DMatrix(X[:500], label=y[:500])

squared = xgb.train({"objective": "reg:squarederror", "tree_method": "hist"}, dtrain, 200)
huber = xgb.train({"objective": "reg:pseudohubererror", "tree_method": "hist"}, dtrain, 200)

for name, model in (("squared", squared), ("huber", huber)):
    pred = model.predict(dvalid)
    print(f"{name:>8}: MAE {mean_absolute_error(y[:500], pred):10.1f}  "
          f"max error {np.abs(y[:500] - pred).max():10.1f}")

# and the log target, which is what the business means by "percent bigger"
log_model = xgb.train({"objective": "reg:squarederror", "tree_method": "hist"},
                      xgb.DMatrix(X, label=np.log1p(y)), 200)
pred_log = np.expm1(log_model.predict(dvalid))
print(f"    log1p: MAE {mean_absolute_error(y[:500], pred_log):10.1f}")''',
   "lang": "python"},
 ],
 "worked": [
  {"title": "The model that scored 0.94 offline and did nothing in production",
   "problem": "A churn model reaches 0.94 AUC on a random holdout. The team ships it. In the first month it flags almost everyone as certain to churn, and the retention team stops trusting it. Nothing about the code changed between offline and online.",
   "steps": [
    {"text": "List every column and ask, for each one, whether it exists at the moment the score is computed. One of them will not.",
     "code": r'''for c in df.columns:
    print(c, df[c].dtype, df[c].isna().mean().round(3))
# cancellation_reason   object  0.981     <- 98 percent null, the 2 percent are churners
# cancelled_at          object  0.979''',
     "lang": "python"},
    {"text": "Prove it is leakage with a single feature model, which takes a minute and is worth doing every time.",
     "code": r'''xgb.train({"objective": "binary:logistic"}, 
          xgb.DMatrix(df[["cancelled_at_notnull"]], label=y), 10)
# AUC 0.98 from one boolean that is only true after the outcome''',
     "lang": "python"},
    {"text": "Fix the split as well as the columns, because a random split on time ordered data trains on the future.",
     "code": r'''cutoff = df.event_date.quantile(0.8)
train = df[df.event_date <= cutoff].drop(columns=["cancelled_at", "cancellation_reason"])
valid = df[df.event_date > cutoff].drop(columns=["cancelled_at", "cancellation_reason"])
# AUC 0.94 -> 0.78, and 0.78 is the honest number''',
     "lang": "python"},
    {"text": "Add the guard that stops it recurring: a test that fails if a forbidden column reaches the training frame.",
     "code": r'''FORBIDDEN = {"cancelled_at", "cancellation_reason", "refund_issued"}

def build_features(raw: pd.DataFrame) -> pd.DataFrame:
    leaked = FORBIDDEN & set(raw.columns)
    if leaked:
        raise ValueError(f"post outcome columns in features: {leaked}")
    return raw.drop(columns=list(FORBIDDEN), errors="ignore")''',
     "lang": "python"}],
   "final": "A 0.94 that was a timestamp, replaced by an honest 0.78 with a time based split, and a function that refuses the columns next time."},
  {"title": "Training that ran for six hours and predicted one value",
   "problem": "A demand model trains for six hours on 4 million rows and then predicts the same number for every row, give or take a rounding error. The team assumes XGBoost cannot handle the data size.",
   "steps": [
    {"text": "Look at the prediction distribution first. A constant output is a label or learning rate problem, not a capacity problem.",
     "code": r'''pred = booster.predict(dvalid)
print(pred.min(), pred.max(), pred.std())
# 41.2 41.9 0.03   <- the model learned the mean and nothing else''',
     "lang": "python"},
    {"text": "Check the label and the objective. A target scaled to millions with a squared error objective and a tiny learning rate produces exactly this.",
     "code": r'''print(y_train.describe())
# mean 412000.0, std 980000.0, max 12000000   <- raw units
# with eta 0.01 and 200 rounds, the model has moved 2 percent of the way''',
     "lang": "python"},
    {"text": "Fix the scale and give early stopping room, then confirm the model is actually learning from round to round.",
     "code": r'''y_train = np.log1p(y_train)      # or divide by a fixed unit
params = {"objective": "reg:squarederror", "eta": 0.05, "max_depth": 6,
          "tree_method": "hist", "eval_metric": "rmse"}
booster = xgb.train(params, dtrain, 3000, evals=[(dvalid, "valid")],
                    early_stopping_rounds=100, verbose_eval=100)
# [100] valid-rmse:0.412  [200] valid-rmse:0.398  [312] best''',
     "lang": "python"},
    {"text": "Make the six hours a measured number rather than a mystery, since hist plus a cached DMatrix is usually the difference.",
     "code": r'''# before: exact, DMatrix rebuilt inside the loop, 4 workers idle
# after:  tree_method hist, one DMatrix, nthread set to the core count
params["nthread"] = 16
# 6h10m -> 11m for the same data and a better rmse''',
     "lang": "python"}],
   "final": "A constant prediction traced to an unscaled target, a histogram method that turned six hours into eleven minutes, and a validation curve that shows the model learning."},
  {"title": "The model nobody could reproduce",
   "problem": "A fraud model is retrained quarterly. The new run scores 0.81 AUC where the previous quarter scored 0.86 on the same validation set, and nobody can tell whether the data changed or the code did. The notebook has no seed, the parameters were edited in place, and the xgboost version in production is different from the one in the notebook.",
   "steps": [
    {"text": "Pin the three things that make a run reproducible: the parameters, the seed, and the library version.",
     "code": r'''import xgboost, json, hashlib
print(xgboost.__version__)          # 2.1.3, and it goes in the model directory
params = {"objective": "binary:logistic", "eta": 0.05, "max_depth": 6,
          "subsample": 0.8, "colsample_bytree": 0.8, "seed": 42,
          "tree_method": "hist"}
json.dump(params, open("params.json", "w"), indent=2, sort_keys=True)
print(hashlib.sha256(json.dumps(params, sort_keys=True).encode()).hexdigest()[:12])''',
     "lang": "python"},
    {"text": "Hash the training data, not just the query, because a silent schema change is the usual difference between two quarters.",
     "code": r'''import pandas as pd
train = load_training_frame(cutoff="2026-09-30")
print(train.shape, sorted(train.columns)[:5])
print(pd.util.hash_pandas_object(train, index=True).sum())   # data fingerprint
# last quarter: (412033, 41)  finger 882144199211
# this quarter: (409871, 39)  finger 771223100984   <- two columns gone''',
     "lang": "python"},
    {"text": "Train the old parameters on the new data and the new parameters on the old data, so the difference is attributed rather than guessed.",
     "code": r'''# four runs: old params/old data, old params/new data,
#            new params/old data, new params/new data
# the AUC moved with the DATA, not the params: 0.86 -> 0.81 on both param sets''',
     "lang": "bash"},
    {"text": "Make the run a script with a lockfile and a saved artefact, so next quarter starts from a known state.",
     "code": r'''# requirements.txt: xgboost==2.1.3, pandas==2.2.3, scikit-learn==1.5.2
python train.py --params params.json --data-frame data/train.parquet \
  --out models/2026-Q4 --seed 42
# models/2026-Q4/{model.ubj,params.json,features.json,metrics.json,data_hash.txt}''',
     "lang": "bash"}],
   "final": "A 0.05 drop attributed to two missing columns rather than to the algorithm, and a run directory that answers the question next quarter."},
  {"title": "The model that was too slow to serve",
   "problem": "A ranking model scores in 40ms per request against a 15ms budget. It has 3,200 trees at depth 10 because that is what the tuning run chose, and the service calls predict once per row inside a loop.",
   "steps": [
    {"text": "Measure where the time goes before changing the model: trees, depth, or the call pattern.",
     "code": r'''import time, xgboost as xgb
d1 = xgb.DMatrix(X_valid.iloc[:1], feature_names=FEATURES)
t = time.perf_counter()
for _ in range(200): booster.predict(d1)
print((time.perf_counter() - t) / 200 * 1000)     # 41.2 ms per row''',
     "lang": "python"},
    {"text": "Batch first, because the per-call overhead is often most of it.",
     "code": r'''dB = xgb.DMatrix(X_valid.iloc[:500], feature_names=FEATURES)
t = time.perf_counter(); booster.predict(dB); el = time.perf_counter() - t
print(el / 500 * 1000)        # 0.09 ms per row, 460x cheaper per row''',
     "lang": "python"},
    {"text": "Then reduce the trees the honest way: a higher learning rate with early stopping finds the same accuracy in fewer trees.",
     "code": r'''params["eta"] = 0.15
booster2 = xgb.train(params, dtrain, 2000, evals=[(dvalid, "valid")],
                     early_stopping_rounds=50, verbose_eval=False)
# 214 trees, AUC 0.7812 vs 0.7841 with 3,200 trees: 1.9ms per row, batched
pred = booster2.predict(dvalid, iteration_range=(0, booster2.best_iteration + 1))''',
     "lang": "python"},
    {"text": "Cap the depth for latency as well as accuracy, and confirm the budget with the same test.",
     "code": r'''params["max_depth"] = 6
# 214 trees, depth 6: 1.1ms per row batched, AUC 0.7803
# the service now scores 50 candidates in 4ms and keeps the headroom''',
     "lang": "python"}],
   "final": "A 41ms prediction traced to per-row calls and 3,200 trees, and a 1.1ms model with the same accuracy, proved against the same budget."},
 ],
 "mistakes": [
  {"title": "A random split on data with time in it",
   "wrong": r'''X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=0)''',
   "right": r'''cutoff = df.event_date.quantile(0.8)
train, test = df[df.event_date <= cutoff], df[df.event_date > cutoff]''',
   "why": "A random split puts rows from next month into training and rows from last month into test, so the model learns from the future and is scored on the past. The score is inflated and the inflation is invisible, because the code looks exactly like the tutorial. You find it as a validation score that production never reproduces, or as a feature importance list topped by something time related. Split by time, use the last period as the test set, and check that the maximum training date is before the minimum test date."},
  {"title": "Early stopping on the training set",
   "wrong": r'''xgb.train(params, dtrain, 5000, evals=[(dtrain, "train")], early_stopping_rounds=50)''',
   "right": r'''xgb.train(params, dtrain, 5000, evals=[(dvalid, "valid")], early_stopping_rounds=50)''',
   "why": "Training loss keeps improving as long as you add trees, so early stopping on it never stops and the model is fitted until it memorises. The result is a model with a beautiful training curve and no generalisation, and it is easy to miss because the training metric is the only number in the log. You find it as a train and validation gap of twenty points, or as a model that needs thousands of trees. Always pass a held out set, and print both curves so the gap is visible."},
  {"title": "One hot encoding a high cardinality column",
   "wrong": r'''pd.get_dummies(df["postcode"])      # 18,000 columns, 99.9 percent zeros''',
   "right": r'''df["postcode"] = df["postcode"].astype("category")   # native categorical
xgb.DMatrix(df, enable_categorical=True, label=y)''',
   "why": "One hot encoding a column with thousands of levels produces a sparse matrix that is slow to build, memory hungry, and worse at generalising than a native categorical split, which can group levels that behave the same. It also hides leakage, because a level with three rows becomes a feature the model can memorise. You find it as a training time that grows with a single column, or as importance concentrated on a handful of rare levels. Use the native categorical support, or target encoding with out of fold statistics if the version predates it."},
  {"title": "Judging an imbalanced model on accuracy",
   "wrong": r'''print(accuracy_score(y_valid, (pred > 0.5).astype(int)))    # 0.961''',
   "right": r'''from sklearn.metrics import average_precision_score, roc_auc_score
print(average_precision_score(y_valid, pred), roc_auc_score(y_valid, pred))
# 0.34 and 0.81, which is the honest picture at a 3 percent base rate''',
   "why": "With a 3 percent positive rate, predicting zero for everything scores 97 percent accuracy and is worthless. Accuracy hides that, and a 0.5 threshold hides it further, because a well calibrated model on rare events rarely outputs above 0.5. You find it in a model that looks excellent in the report and catches nothing in production. Report PR AUC or precision at a fixed recall, choose the threshold from the business cost of a false positive and a false negative, and never ship a classifier without the base rate next to its score."},
  {"title": "Shipping a model without the feature order or the version",
   "wrong": r'''pickle.dump(booster, open("model.pkl", "wb"))
# later: booster = pickle.load(open("model.pkl", "rb")); booster.predict(df[df.columns])''',
   "right": r'''booster.save_model("model.ubj")
json.dump({"order": FEATURES, "xgboost": xgb.__version__}, open("manifest.json", "w"))
# load once at start up, reindex the frame, then predict''',
   "why": "A booster does not validate that the columns arrive in the order it was trained on, so a reordered frame produces confident nonsense instead of an error, and a pickle ties the artefact to a Python and library version that will drift. You find it as predictions that are subtly wrong after a refactor that touched nothing but column order. Save in a stable format, ship the feature list and the version beside the model, and assert the order at load time so a mismatch fails loudly."},
 ],
 "interview": [
  {"q": "Explain gradient boosting in a way that does not need the maths.",
   "a": "You start with a constant prediction. You fit a small tree to the mistakes the current prediction makes, add a fraction of that tree to the prediction, and repeat. Each tree is a correction, and the learning rate decides how much of each correction you take, so a smaller rate needs more trees and usually generalises better. XGBoost adds a penalty on the trees themselves so a correction has to earn its complexity, and it sums the trees at prediction time, which is why the number of trees is a serving cost as well as a training one."},
  {"q": "What does the regularisation in XGBoost actually do?",
   "a": "It penalises the trees, not the weights of a linear model. gamma is the minimum loss reduction a split must achieve to be allowed, so it prunes splits that barely help. lambda shrinks leaf values towards zero, which makes each tree's contribution smaller and the ensemble smoother. alpha pushes small leaf values to exactly zero, which is useful for sparse trees. min_child_weight is a different kind of regulariser: it requires a minimum amount of hessian weight in a child, which stops the model isolating a handful of rows."},
  {"q": "How do you choose the number of trees?",
   "a": "You do not choose it, you bound it. Set num_boost_round high, pass a validation set, use early stopping on the metric that matters, and serve the best iteration rather than all of them. That makes the learning rate the real decision: a low rate with early stopping usually wins by a small margin and costs more trees to serve, so on a latency budget a higher rate with fewer trees is often the better engineering choice."},
  {"q": "How do you handle missing values?",
   "a": "You leave them missing. XGBoost learns a default direction for each split, chosen from the data, so missingness becomes information rather than an imputation you have to defend. Filling with zero is only right when zero is meaningful, and filling with the mean destroys the signal that a value was absent. What you must check is why they are missing: a column that is null precisely because an outcome did not happen is leakage wearing a disguise."},
  {"q": "Your model has 0.95 AUC offline and 0.6 in production. What do you check first?",
   "a": "Whether every feature exists at scoring time, and whether the split respected time. The usual causes are a column computed after the label, an aggregate that includes future rows, the same entity appearing in train and test, or a random split on a time series. After that: whether the feature pipeline in production computes the same values as the training pipeline, which is a join or a units bug rather than a model bug. The score itself is the last thing to suspect."},
  {"q": "Why is accuracy the wrong metric for fraud detection?",
   "a": "Because positives are rare. At a 1 percent fraud rate, predicting no fraud for every row gives 99 percent accuracy and catches nothing, and a threshold of 0.5 on a calibrated model will rarely fire. The useful metrics are precision at a fixed recall, PR AUC, or the expected cost of false positives against missed fraud. The threshold is a business decision about that cost, not a default."},
  {"q": "How would you tune it, and in what order?",
   "a": "Features first, then the split, then the number of trees through early stopping, then tree shape with max_depth and min_child_weight, then sampling with subsample and colsample, and lambda last. Random search over a wide range beats a grid, cross validate on the metric you will report, and treat any gain smaller than the fold to fold variation as noise. Most of the gain in a real project comes from a better feature and a cleaner split, not from the search."},
  {"q": "XGBoost or a neural network for a tabular problem?",
   "a": "XGBoost by default, because on tabular data it matches or beats a neural network with far less tuning, trains in minutes on a CPU, handles missing values and mixed types natively, and is easier to explain. A neural network wins when there is unstructured input, text or images alongside the table, when the dataset is genuinely huge, or when you need multi task learning. The honest answer in an interview is to say which one you would try first and what would make you switch."},
  {"q": "How do you explain a prediction to a customer or a regulator?",
   "a": "SHAP values, because they come from the tree structure, are fast, and add up to the prediction, so you can say which features pushed this row up or down and by how much. Global importance from gain tells you what the model uses overall, which is a different question. For a regulated decision you also want the reason codes to be stable and monotonic where the business requires it, which is what monotone constraints are for."},
  {"q": "How do you know the model is still working six months later?",
   "a": "Two monitors. Input drift on the top features, which is cheap and catches a broken upstream pipeline within a day, and outcome monitoring when the labels arrive, which compares predicted probability against observed rate by decile. Input drift tells you something changed, outcome monitoring tells you whether it mattered. On top of that, a scheduled retrain with a fixed evaluation and a champion challenger comparison, so a new model replaces the old one on evidence rather than on a hunch."},
  {"q": "XGBoost or LightGBM for a new tabular model?",
   "a": r"""I benchmark on the actual table with the same folds, because the gap is usually small and the variance between runs is not. If the data is wide and dense I expect LightGBM to be faster; if it is small, leaf-wise growth can overfit and level-wise XGBoost is more predictable. The tie-breaker is deployment: XGBoost's model file loads everywhere and exports cleanly, which matters more than two points of training speed."""},
  {"q": "When would you constrain a model to be monotone?",
   "a": r"""When the direction is known and the model has to be explained: missed payments cannot lower risk, price cannot raise demand, tenure cannot increase churn. The constraint restricts which splits are allowed, so it costs a little accuracy and forbids some interactions, and it buys trust and stability at the edges of the data. I verify it by sweeping the feature with the rest held at the median and checking the prediction never moves the wrong way."""},
  {"q": "How do you weigh a missed churner against a false alarm?",
   "a": r"""With sample weights set from the cost ratio, and a threshold chosen from the same matrix rather than 0.5. A miss that costs a year of revenue against a discount that costs a month means the positive rows weigh more, and the operating point moves to whatever minimises expected cost. I do not also set scale_pos_weight for the same reason, because the two multiply. And I report the unweighted AUC alongside, since the weighted metric describes the objective rather than the population."""},
  {"q": "A few enormous orders are wrecking your regression. What do you do?",
   "a": r"""First decide what the business is predicting: a log or a per-unit target often makes the extremes ordinary. Then either clip at a cap I can defend and record it, or switch to a Huber-style loss that is linear in the tail. I would not delete the rows, because the outlier is often the enterprise account or the fraud case the model exists for. Then I check the error distribution by size bucket, not just the mean error."""},
 ],
 "practice": [
  {"task": "Take a public tabular dataset with a date column and build the honest baseline: a time based split, a logistic regression, then XGBoost with early stopping, and a table comparing them on the same holdout.",
   "good": "Three rows in one table on the same split, the XGBoost gain over the baseline stated in the metric you chose, and the train versus validation curve shown. A good answer says why the time split changes the number compared with a random split, and quotes both."},
  {"task": "Break your own model: add a leaked column and watch the score jump, then remove it and add a test that fails if it comes back.",
   "good": "The before and after score, the one line that identifies the leaked column, and the guard function or test in the repository. A good answer explains how the leak would have looked in production and which monitor would have caught it, eventually."},
  {"task": "Serve the model you trained: save it in a stable format, load it once, score a batch of 500 rows under a latency budget, and produce SHAP values for the top three rows.",
   "good": "A measured per row latency for single and batched calls, the feature order enforced at load time, and a SHAP output a non specialist can read. A good answer includes what happens when a column is missing at inference and why that should be an error rather than a zero."},
 ],
 "next": [
  ("XGBoost documentation", "https://xgboost.readthedocs.io/en/stable/"),
  ("Notes on parameter tuning, the official guide", "https://xgboost.readthedocs.io/en/stable/tutorials/param_tuning.html"),
  ("The introduction to boosted trees", "https://xgboost.readthedocs.io/en/stable/tutorials/model.html"),
  ("Categorical data, native support", "https://xgboost.readthedocs.io/en/stable/tutorials/categorical.html"),
 ],
}
COMPANY = [{
 "title": "Churn prediction for a subscription business",
 "context": "A subscription company with 180,000 paying accounts wants to know who is about to cancel, so the retention team can spend its small budget on the right 2,000 accounts a month. The data team is two people. The table has billing events, product usage per day, support tickets and plan changes, and the outcome is a cancellation with a date. The model is XGBoost, because the table is tabular and the deadline is a quarter, and the work is 10 percent modelling and 90 percent deciding what a row means.",
 "flow": [
  {"step": "Define the row: one per account per scoring date, with features computed strictly from data before that date",
   "code": r'''-- one row per account, as of the first of the month
select a.account_id, '2026-12-01'::date as as_of,
       sum(u.events) filter (where u.day >= '2026-11-01') as usage_30d,
       count(t.id) filter (where t.created_at >= '2026-11-01') as tickets_30d,
       max(b.failed_at) < '2026-12-01' as has_payment_failure,
       (a.cancelled_at is not null and a.cancelled_at < '2027-01-01') as label
from accounts a
left join usage_daily u on u.account_id = a.account_id and u.day < '2026-12-01'
left join tickets t on t.account_id = a.account_id and t.created_at < '2026-12-01'
left join billing b on b.account_id = a.account_id and b.failed_at < '2026-12-01'
group by 1, 2, a.cancelled_at;''',
   "lang": "sql"},
  {"step": "Split by scoring date, so the model is always tested on months it has never seen",
   "code": r'''train = df[df.as_of < "2026-09-01"]
valid = df[(df.as_of >= "2026-09-01") & (df.as_of < "2026-11-01")]
test  = df[df.as_of >= "2026-11-01"]
# the test set is the most recent month, which is the only one that matters''',
   "lang": "python"},
  {"step": "Train with early stopping on PR AUC, because at a 4 percent churn rate accuracy and AUC both flatter the model",
   "code": r'''params = {"objective": "binary:logistic", "eval_metric": "aucpr",
          "eta": 0.05, "max_depth": 5, "min_child_weight": 8,
          "subsample": 0.8, "colsample_bytree": 0.8, "tree_method": "hist",
          "seed": 42}
booster = xgb.train(params, xgb.DMatrix(train[F], label=train.label), 2000,
                    evals=[(xgb.DMatrix(valid[F], label=valid.label), "valid")],
                    early_stopping_rounds=100)
# best iteration 287, valid aucpr 0.41 against a 0.04 base rate''',
   "lang": "python"},
  {"step": "Turn the score into a list the retention team can act on: top 2,000 by expected value, not by probability",
   "code": r'''test["p"] = booster.predict(xgb.DMatrix(test[F]), iteration_range=(0, 287))
test["value_at_risk"] = test.p * test.mrr        # monthly revenue at stake
shortlist = test.nlargest(2000, "value_at_risk")
# 2,000 accounts, 34 percent of the month's churn risk, 4.1 percent of the base''',
   "lang": "python"},
  {"step": "Explain each row, because a retention agent who is told why will use the list and one who is not will ignore it",
   "code": r'''explainer = shap.TreeExplainer(booster)
sv = explainer.shap_values(xgb.DMatrix(shortlist[F], feature_names=F))
top = pd.DataFrame(sv, columns=F).abs().mean().nlargest(5)
# usage_30d 0.41, tickets_30d 0.22, plan_downgrade 0.11, ...
# per row: the two features that pushed the score up the most''',
   "lang": "python"},
  {"step": "Monitor the two things that break it: the feature pipeline and the calibration",
   "code": r'''# monthly: score the cohort, wait for the outcome, compare by decile
# decile  predicted  observed
# 10       0.31       0.28     -> still calibrated
#  9       0.18       0.11     -> over predicting, retrain or recalibrate
print(psi(train.usage_30d, this_month.usage_30d))    # input drift, >0.2 investigate''',
   "lang": "python"},
 ],
 "failures": [
  {"what": "The model was 0.94 AUC offline and the retention team stopped using it within a month",
   "why": "The feature set included a cancellation reason and a timestamp, both written after the outcome. A random split made it worse by letting the model learn from future months. Offline it looked excellent; in production those columns were null at scoring time, so the model fell back to its prior and flagged almost everyone.",
   "fix": "Drop post outcome columns, compute every feature as of the scoring date, split by time, and add a build_features function that raises if a forbidden column appears. The honest AUC was 0.78, which was still good enough to act on."},
  {"what": "A monthly retrain produced a model that was 8 points worse and nobody could say why",
   "why": "Two columns disappeared from the upstream table after a schema change, and the training script silently filled them with NaN, which XGBoost treats as a value with a learned default direction. The model trained, scored, and was worse for a reason no log line mentioned.",
   "fix": "Assert the expected feature list at the start of training, hash the training frame and store the hash beside the model, and fail the run rather than filling a missing column. The comparison across quarters then has a cause, not just a number."},
  {"what": "The shortlist was right and the outreach made no difference",
   "why": "The model ranked by probability of churn, and the highest probability accounts were the smallest ones, already gone. The retention budget was spent on accounts worth 40 rupees a month. Nobody had connected the model output to the value at stake.",
   "fix": "Rank by expected value, probability times monthly revenue at risk, and report the captured value rather than the captured count. The evaluation changed from AUC to revenue retained per hundred contacts, which is the number the business was actually paying for."}],
 "question": "Your model has a great AUC and the team ignores its output. Which of the three failures above is that, and what would you change first: the features, the ranking, or the explanation?",
}, {
 "title": "A ranking model for a feed",
 "context": "A content app shows a feed of 300 candidate items per user per session and wants them ordered so that the items a user actually opens come first. The team starts with a hand tuned score, moves to XGBoost with a pairwise ranking objective, and learns that the hard part is not the model but the labels, the candidate set and the offline metric that is allowed to disagree with the online one.",
 "flow": [
  {"step": "Build the training data from impressions with a label per impression, and group the rows by session because a ranking objective needs to know what was ranked together",
   "code": r'''# columns: session_id, item_id, features..., clicked
df = df.sort_values(["session_id", "position"])
groups = df.groupby("session_id").size().to_numpy()     # qid sizes
dtrain = xgb.DMatrix(df[FEATURES], label=df.clicked)
dtrain.set_group(groups)''',
   "lang": "python"},
  {"step": "Choose the objective for the question: ordering within a session, not a probability per item",
   "code": r'''params = {"objective": "rank:pairwise", "eval_metric": "ndcg@10",
          "eta": 0.05, "max_depth": 6, "tree_method": "hist", "seed": 42}
# rank:ndcg if the metric is graded, rank:pairwise for a click or no click''',
   "lang": "python"},
  {"step": "Feature the position, and then remove it from serving, because position affects clicks and clicks are the label",
   "code": r'''# training has position 1..300 and the model learns "top of feed gets clicked"
# at serving time every candidate has position 0, so the feature is constant
df["position"] = 0        # train with the served value, not the logged one
# and keep position_bias as a separate offline analysis''',
   "lang": "python"},
  {"step": "Evaluate offline on NDCG at the cutoff the product uses, and online on click through rate in an A/B test, and expect them to disagree",
   "code": r'''# offline: ndcg@10 0.412 vs 0.386 for the hand tuned score
# online:  ctr 4.1 percent vs 4.0 percent, not significant at 300k sessions
# the offline win was real but smaller than the offline number suggested''',
   "lang": "bash"},
  {"step": "Serve it inside the latency budget by scoring candidates in one batch, and cache the user features",
   "code": r'''# 300 candidates, 180 trees, depth 6: 3.1ms per session batched
d = xgb.DMatrix(np.array([r[f] for f in FEATURES for r in cands]), feature_names=FEATURES)
scores = booster.predict(d, iteration_range=(0, 180))''',
   "lang": "python"},
  {"step": "Keep a holdout of sessions scored by the old ranker, so a regression is visible without waiting for the experiment to reach significance",
   "code": r'''# 5 percent of sessions keep the old ordering, tagged in the log
# daily: ndcg of the new ranker against the logged clicks of the holdout
# a drop of 5 percent in three days triggers a rollback without a meeting''',
   "lang": "bash"},
 ],
 "failures": [
  {"what": "The ranker learned to put already clicked items at the top",
   "why": "The feature set included last_clicked_at for the item, which is null for items the user has never clicked and set for items they have. The model learned the label from a feature that only exists after the label, and offline NDCG went up while the feed showed the same item repeatedly.",
   "fix": "Remove every feature derived from the label event, add a leakage test on the feature list, and evaluate on a session split rather than a random row split so the same session cannot appear in train and test."},
  {"what": "Offline NDCG improved 6 percent and online CTR did not move",
   "why": "The offline evaluation used the logged clicks as the only truth, and the logged clicks came from the old ranker's ordering. Items the old ranker never showed had no chance to be clicked, so the offline metric could only reward the new model for agreeing with the old one.",
   "fix": "Add exploration to the logging policy, so a small share of sessions shows items the current model would not choose, and evaluate offline with inverse propensity weighting. Then treat the online A/B test as the decision and the offline metric as a filter."},
  {"what": "The ranker was fine at 10am and 40ms at 8pm",
   "why": "Scoring was batched but the user feature lookup was not, so at peak the model waited on 300 individual cache reads before it could build the matrix. The model latency was 3ms and the feature latency was 37ms, and only the total was on the dashboard.",
   "fix": "Fetch user and item features in one multi get, build the matrix from arrays rather than a list of dicts, and put the model time and the feature time on separate panels so the next regression is attributed in one glance."}],
 "question": "Your offline metric says better and your online experiment says no change. Which one do you believe, and what would you fix about the data before running the experiment again?",
}]

PROJECTS = [
 {"title": "An honest baseline on a public dataset",
 "brief": "Pick a tabular dataset with a date column, build the row definition yourself, and produce three models on the same time based split: a constant, a logistic regression, and XGBoost with early stopping. The deliverable is a table and a paragraph, not a notebook full of plots.",
 "time": "A weekend",
 "stack": "Python, pandas, scikit-learn, xgboost, a public dataset with timestamps",
 "steps": [
  {"text": "Write the row definition down before any code: what one row is, what the label is, and the exact moment the features are computed.",
   "code": r'''# one row = one customer, as of the first of a month
# label = cancelled within the following 30 days
# features = anything computed strictly before the as-of date
# split = last two months held out, never shuffled''',
   "lang": "text"},
  {"text": "Build the three baselines and evaluate them on the same holdout with the same metric.",
   "code": r'''from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score

print("constant", average_precision_score(y_test, [y_train.mean()] * len(y_test)))
lr = LogisticRegression(max_iter=1000).fit(X_train_s, y_train)
print("logreg", average_precision_score(y_test, lr.predict_proba(X_test_s)[:, 1]))
print("xgb", average_precision_score(y_test, booster.predict(dtest)))
# constant 0.041, logreg 0.182, xgb 0.241''',
   "lang": "python"},
  {"text": "Show the train and validation curves, and say out loud where the gap opens.",
   "code": r'''booster = xgb.train(params, dtrain, 3000, evals=[(dtrain, "train"), (dvalid, "valid")],
                    early_stopping_rounds=100, verbose_eval=50)
# [250] train-aucpr:0.612 valid-aucpr:0.238
# [400] train-aucpr:0.701 valid-aucpr:0.241  <- gap widening, stop here''',
   "lang": "python"},
  {"text": "Write the leakage audit: every column, where it comes from, and whether it exists at scoring time.",
   "code": r'''# column           source              at scoring time?
# usage_30d        usage_daily         yes
# tickets_30d      support tickets     yes
# cancellation_reason  crm, post cancel  NO -> dropped
# refund_issued    billing, post cancel NO -> dropped''',
   "lang": "text"}],
 "done": ["Three models on one time based split, with one metric, in one table",
          "The train versus validation gap shown and explained",
          "A leakage audit listing every column and when it exists",
          "A number for the XGBoost gain over logistic regression, which is often smaller than people expect"],
 "learn": "That the split and the row definition decide the score, and that a boosted model's value over a linear baseline is a number you should be able to quote."},
 {"title": "Break it, then guard it",
 "brief": "Take the model from the first project and break it in four ways: a leaked column, a random split, a target that needs scaling, and a model served with reordered columns. Each break gets a symptom, a diagnosis and a guard that lives in the repository.",
 "time": "An evening",
 "stack": "Python, xgboost, pytest",
 "steps": [
  {"text": "Leak a column and record the jump, then remove it.",
   "code": r'''# with cancellation_reason: aucpr 0.94
# without:                    aucpr 0.24
# the guard: build_features raises on a forbidden column''',
   "lang": "python"},
  {"text": "Shuffle the split and record the difference from the time split.",
   "code": r'''random_split_auc = 0.81      # rows from next month in train
time_split_auc   = 0.74      # the number that survives contact with production''',
   "lang": "python"},
  {"text": "Serve the model with the columns reordered and show that it does not error.",
   "code": r'''pred_wrong = booster.predict(xgb.DMatrix(X_valid[FEATURES[::-1]]))
# no exception, mean prediction moved from 0.11 to 0.34
# the guard: reindex to FEATURES at load time, and assert the names''',
   "lang": "python"},
  {"text": "Turn each guard into a test that fails loudly.",
   "code": r'''def test_feature_order_is_enforced():
    shuffled = X_valid[FEATURES[::-1]]
    with pytest.raises(ValueError):
        score(shuffled)          # score() reindexes and checks, by design

def test_no_forbidden_columns():
    with pytest.raises(ValueError):
        build_features(raw_with_leak)''',
   "lang": "python"}],
 "done": ["Four broken versions with the symptom recorded for each",
          "Four guards in the code, each covered by a test",
          "A note on which break a reviewer would catch and which only production would",
          "The honest score next to the leaked one, in the README"],
 "learn": "That tabular ML fails on data handling far more often than on modelling, and that a guard function is worth more than a better hyperparameter."},
 {"title": "Serve a model with a latency budget",
 "brief": "Put the trained booster behind a small HTTP endpoint with a 15ms budget for 50 candidates, measure single and batched calls, and reduce the tree count until the budget holds without losing accuracy you can measure.",
 "time": "An evening",
 "stack": "Python, FastAPI or Flask, xgboost, a load test",
 "steps": [
  {"text": "Measure the model as shipped, single row and batched, and write both numbers down.",
   "code": r'''# 3,200 trees depth 10: 41.2ms per single call, 0.09ms per row batched over 500''',
   "lang": "python"},
  {"text": "Retrain with a higher learning rate and early stopping to cut the tree count, and compare accuracy honestly.",
   "code": r'''# eta 0.15, early stopping: 214 trees, aucpr 0.238 vs 0.241
# latency: 1.1ms per row batched, 2.8ms for a 50 candidate request''',
   "lang": "python"},
  {"text": "Load once at startup, enforce the feature order, and return scores plus the top three contributing features.",
   "code": r'''@app.on_event("startup")
def load():
    global booster, FEATURES
    booster = xgb.Booster(); booster.load_model("model.ubj")
    FEATURES = json.load(open("manifest.json"))["order"]

@app.post("/score")
def score(rows: list[dict]):
    X = pd.DataFrame(rows).reindex(columns=FEATURES)     # order or error
    d = xgb.DMatrix(X, feature_names=FEATURES)
    return {"scores": booster.predict(d, iteration_range=(0, 214)).tolist()}''',
   "lang": "python"},
  {"text": "Load test it and record p50 and p99 against the budget.",
   "code": r'''hey -n 20000 -c 20 -m POST -d @batch50.json http://localhost:8000/score
# p50 3.1ms, p99 7.8ms, budget 15ms
# the tree count is now a number in the manifest, not a mystery''',
   "lang": "bash"}],
 "done": ["A measured p50 and p99 for the endpoint, against a stated budget",
          "The accuracy cost of the smaller model, quoted as a number",
          "The feature order enforced at load and at request time",
          "A note on what happens when a feature is missing from a request"],
 "learn": "That serving is a latency and interface problem, and that the number of trees is a product decision as much as a modelling one."},
]

INTERVIEW_KINDS = ['fundamentals', 'fundamentals', 'practical', 'practical', 'debugging', 'practical', 'practical', 'system design', 'system design', 'debugging', 'practical', 'practical', 'practical', 'practical']

DIAGRAMS = {"concept": {
 "Gradient boosting: what the model actually is": {
  "svg": chain([
   {"t": "Training rows", "s": "features plus a label, one row per prediction you will make", "f": "fails here: a column computed after the label makes the whole model a leak"},
   {"t": "Base prediction", "s": "one constant, usually the mean of the target", "f": "fails here: a target in raw millions with a tiny learning rate never moves far from it"},
   {"t": "Tree on the residuals", "s": "a small tree fitted to what the ensemble has not explained", "f": "fails here: a deep tree memorises the residuals of a few rows"},
   {"t": "Shrink by the learning rate", "s": "the tree's output is multiplied by eta before it is added", "f": "fails here: eta too high overfits in fifty trees, too low needs thousands"},
   {"t": "Add to the ensemble", "s": "prediction = base + sum of every tree's leaf value", "f": "fails here: every added tree is latency you pay on every request"},
   {"t": "Stop on validation", "s": "early stopping picks the iteration, not the maximum", "f": "fails here: stopping on the training curve never stops, and the model memorises"},
  ]),
  "caption": "Six steps from a table to a prediction, and the six places where a boosted model goes wrong.",
  "steps": steps(
   ("Training rows", "define what one row means and the exact moment its features are computed", "a matrix of features and a label, one row per decision", "a feature that only exists after the outcome gives an excellent offline score and a useless model, and nothing in the training code complains"),
   ("Base prediction", "gives the ensemble a starting point that is already reasonable", "a single number, the mean or the log odds of the target", "an unscaled target with a small learning rate leaves the model predicting almost the mean for every row, which looks like a capacity problem and is a units problem"),
   ("Tree on the residuals", "fits the error the current ensemble makes, which is why the model improves on itself", "a small tree with a leaf value per region", "a tree deep enough to isolate single rows memorises noise, and the training curve improves while validation does not"),
   ("Shrink by the learning rate", "decides how much of each tree is believed, trading trees for generalisation", "a scaled leaf contribution added to every row that reaches the leaf", "eta at 0.3 with no early stopping overfits within a hundred trees, and eta at 0.005 needs tens of thousands, which is a serving cost nobody budgeted"),
   ("Add to the ensemble", "sums the contributions so the prediction is the base score plus every tree that applies", "a prediction per row, plus one tree traversal per tree at inference", "3,200 trees at depth 10 is 41ms per single prediction, so the tree count is a latency decision made during training and discovered during load testing"),
   ("Stop on validation", "uses a held out set to choose the iteration that generalises, then serves only up to it", "a best iteration and a best score, used with iteration_range at predict time", "stopping on the training metric never stops, and comparing twenty parameter sets on the same validation set quietly fits the model to that set"),
  ),
 },
 "Training control: early stopping and honest evaluation": {
  "svg": chain([
   {"t": "All rows with dates", "s": "the full table, before any split", "f": "fails here: shuffling it destroys the only signal that time matters"},
   {"t": "Time based split", "s": "past rows train, later rows validate and test", "f": "fails here: a random split trains on the future and scores on the past"},
   {"t": "Validation set", "s": "held out rows the model never fits on", "f": "fails here: using it for twenty parameter choices fits the model to it"},
   {"t": "Round by round metric", "s": "auc, aucpr or rmse recorded after every tree", "f": "fails here: the wrong metric flatters a model that will not work"},
   {"t": "Early stopping", "s": "stops after N rounds without improvement", "f": "fails here: a patience smaller than the noise stops on a lucky round"},
   {"t": "Best iteration", "s": "the model served, and the tree count that goes with it", "f": "fails here: serving every tree instead of the best iteration costs latency for nothing"},
  ]),
  "caption": "How a validation set turns into a tree count, and the six places where the number becomes a lie.",
  "steps": steps(
   ("All rows with dates", "is the only place the split can be done correctly, because the date column has to exist before anything is shuffled", "a frame with an event date per row", "shuffling before splitting, even by accident in a helper function, destroys the order and makes every later step look correct while being wrong"),
   ("Time based split", "puts the newest period in test so the score reflects what production will see", "three frames: train, validation, test, in date order", "a random split on time ordered data puts next month in training, inflates the score, and the inflation is invisible because the code looks like a tutorial"),
   ("Validation set", "chooses the iteration and nothing else, so it must stay out of the fitting process", "rows the model sees only through the eval list", "comparing twenty parameter combinations on the same validation set turns it into a training set, and the test set is then the only honest number left"),
   ("Round by round metric", "records the metric that the business will judge the model on, after every tree", "a curve per set, train and validation", "optimising log loss and reporting recall at a fixed budget is optimising the wrong thing, and on imbalanced data accuracy looks excellent while the model catches nothing"),
   ("Early stopping", "ends training at the point where more trees stop helping the held out set", "a best iteration and the patience it was found with", "a patience shorter than the round to round noise stops on a lucky round, and the model is smaller and worse than it should be"),
   ("Best iteration", "becomes the tree count the service actually traverses", "a model file plus the iteration range to use at predict time", "serving all 3,000 trees instead of the best 287 multiplies inference cost by ten and changes nothing about the prediction"),
  ),
 },
}}

VIDEOS = {
 "Gradient boosting: what the model actually is": {
  "id": "yw-E__nDkKU", "title": "Gradient Boosting and XGBoost in Machine Learning: Easy Explanation for Data Science Interviews",
  "channel": "Emma Ding", "length": "11:16", "views": "75,711",
  "why": "Eleven minutes that build from a single tree to boosting to XGBoost specifically, framed for the interview question rather than the maths. The clearest short version of the mental model this page opens with.",
 },
 "The objective: loss plus regularisation": {
  "id": "xXZeVKP74ao", "title": "Gradient Boosting & XGboost - codecentric.AI Bootcamp",
  "channel": "codecentric.AI", "length": "8:47", "views": "6,248",
  "why": "Shows the objective with the regularisation term and what each of the three penalties does to a split, which is the part most tutorials skip on the way to the code. A small channel, and the slides are worth pausing on.",
 },
 "Trees, depth and how the forest grows": {
  "id": "GrJP9FLV3FE", "title": "XGBoost in Python from Start to Finish",
  "channel": "StatQuest with Josh Starmer", "length": "56:43", "views": "294,553",
  "why": "Builds a model in Python and inspects the trees it produced, which is the practical half of understanding depth and growth. Long, so watch the tree inspection section if you already know the theory.",
 },
 "Data: DMatrix, missing values and categoricals": {
  "id": "aXAafzOFyjk", "title": "Tune xgboost with early stopping to predict shelter animal status",
  "channel": "Julia Silge", "length": "30:38", "views": "3,660",
  "why": "A full tidymodels workflow on a real messy dataset, with the recipe step that decides how categoricals and missing values are handled before the model sees them. A small channel, and the only one here that treats the data step as the decision it is.",
 },
 "Training control: early stopping and honest evaluation": {
  "id": "ZVFeW798-2I", "title": "XGBoost Part 3 (of 4): Mathematical Details",
  "channel": "StatQuest with Josh Starmer", "length": "27:24", "views": "170,092",
  "why": "The derivation of what a tree is actually minimising, which is what makes the regularisation parameters and the shrinkage make sense instead of being numbers to copy. Watch part 1 and 2 first if the notation is new.",
 },
 "Overfitting: the knobs that actually matter": {
  "id": "FdnjR8ezC5I", "title": "How to prevent XGBoost and LightGBM from overfitting?",
  "channel": "a grain of data science salt", "length": "1:00", "views": "9,511",
  "why": "One minute that names the handful of parameters that matter for overfitting and what direction to move each one. It is a short, and it is the fastest correction to the habit of tuning everything.",
 },
 "Serving it: predict, explain, and the model file": {
  "id": "eLrtufRomh8", "title": "Understanding Model Predictions with SHAP - XGBoost vs Neural Networks (375)",
  "channel": "DigitalSreeni", "length": "40:53", "views": "6,053",
  "why": "Runs SHAP on a boosted model and on a network side by side, so the additivity of tree SHAP becomes visible rather than asserted. Long, and the first twenty minutes are the part that matters for explaining a prediction to someone else.",
 },
 "Production: leakage, drift and the metric that matters": {
  "id": "0D1s7dYAinw", "title": "XGBoost vs Random Forest: When Complexity Isn't Worth It",
  "channel": "Schovia", "length": "3:53", "views": "5,257",
  "why": "A short, honest comparison that starts from the question a production team actually asks, whether the extra model is worth the extra maintenance. Small channel, and the framing is the useful part.",
 },
}
