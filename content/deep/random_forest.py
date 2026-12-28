# -*- coding: utf-8 -*-
"""Deep page: Random Forest."""

PAGE = {
 'title': 'Random Forest',
 'standfirst': 'A random forest is a hundred decision trees that disagree on purpose, averaged. It is the most forgiving model in machine learning: it works on tabular data with almost no tuning, it does not care about feature scale, and it tells you which features mattered. It is also the model people ship without checking, and the checks are the same ones as everywhere else.',
 'what': {
  'plain': 'A random forest fits many decision trees on bootstrap samples of your rows, and at each split it only considers a random subset of the columns. Each tree is a different approximation of the same data, and averaging them cancels a lot of the individual trees\' variance. For classification it votes, for regression it averages, and in both cases it produces something more stable than any single tree. Two hyperparameters do most of the work: how many trees, and how many columns each split may look at. Everything else is a guard against overfitting on small data.',
  'picture': 'A churn model on 40,000 rows and 60 columns. A single deep tree scores 0.71 AUC on a holdout and changes completely if you reseed it. A random forest of 300 trees on the same data scores 0.81, takes nine seconds to train, and gives a feature importance list that matches what the business already knew. Then someone adds a customer id column and the forest\'s importance list puts it first, which is the sign that a column is memorising rows rather than predicting anything.',
  'aside': 'The mental model that matters: a forest is a variance reduction trick over trees, and trees are piecewise constants. That means it cannot extrapolate past the values it saw, it cannot see a relationship that no single split can capture, and it will happily memorise an id column.',
 },
 'why': {
  'problem': 'You have a table, a target, and a week. A gradient boosted model would probably score a point or two better, but it needs careful tuning, and a neural network needs more data and more time than you have. A random forest gets you a strong baseline in an afternoon, needs almost no preprocessing, tolerates missing values with an imputer, and is robust to a few bad rows. That combination is why it is still the default first model for tabular problems and the model most often left running in production for years.',
  'before': 'Before ensembles, the choice was one decision tree: interpretable, fast, and unstable, because a small change in the data can change the whole tree. Bagging fixed the instability by averaging many trees fitted on resamples, which reduced variance without adding bias. Random forests added a second source of randomness, a random subset of features at each split, which decorrelates the trees and makes the average better than bagging alone. That is the whole idea: two kinds of randomness, and an average that is more stable than any of its parts.',
  'aside': 'In an interview, the useful framing is that a random forest trades interpretability and extrapolation for stability and near zero tuning. If someone asks why not boosting, the answer is that boosting usually wins on accuracy and a forest wins on time to a trustworthy baseline.',
 },
 'concepts': [
  {
   'name': 'Two kinds of randomness, and why the average is better',
   'body': 'Bagging means bootstrap aggregating: draw n rows with replacement, fit a tree on each draw, repeat a few hundred times, and average the predictions. Each tree sees about 63 percent of the distinct rows, and the rest become its out of bag sample. That alone reduces variance, but the trees stay correlated, because a strong feature gets chosen at the root of almost every tree and they all make the same mistake on the same rows. The second kind of randomness fixes that: at every split a tree may only consider a random subset of the features, so the strong feature is not available at every node and the trees disagree more. The variance of an average of correlated predictors falls with the correlation, so decorrelating the trees is what makes the average better than the individual trees rather than merely as good. The mistake it prevents is a forest with max_features equal to the number of columns, which is bagging: it costs three hundred trees\' worth of time and gains little over one, and its out of bag error looks the same as a single tree\'s. The listing compares the two settings on the same data.',
   'code': 'import numpy as np\nfrom sklearn.datasets import make_classification\nfrom sklearn.ensemble import RandomForestClassifier\nfrom sklearn.model_selection import train_test_split\n\nX, y = make_classification(n_samples=4000, n_features=12, n_informative=4,\n                           n_redundant=3, flip_y=0.08, random_state=0)\nX_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, random_state=0)\n\nfor max_features in (1.0, 0.5, "sqrt"):\n    forest = RandomForestClassifier(\n        n_estimators=300, max_features=max_features, oob_score=True,\n        n_jobs=-1, random_state=0,\n    ).fit(X_train, y_train)\n    print(f"max_features={str(max_features):5s} oob={forest.oob_score_:.4f} "\n          f"test={forest.score(X_test, y_test):.4f}")\n\n# the trees really do disagree less when every feature is available at every split\ndef tree_correlation(max_features):\n    forest = RandomForestClassifier(n_estimators=60, max_features=max_features,\n                                    random_state=0).fit(X_train, y_train)\n    votes = np.array([tree.predict(X_test) for tree in forest.estimators_])\n    return float(np.corrcoef(votes[0], votes[1])[0, 1])\n\nprint("correlation between two trees:",\n      {str(mf): round(tree_correlation(mf), 3) for mf in (1.0, "sqrt")})',
  },
  {
   'name': 'A tree inside the forest: splits, impurity, stopping',
   'body': 'Each tree grows greedily: at every node it tries every candidate split on the features it is allowed to see and keeps the one that most reduces impurity, Gini or entropy for classification and variance for regression. It stops when the node is pure, when it holds fewer rows than min_samples_split, or when a child would hold fewer than min_samples_leaf, and every leaf then predicts the majority class or the mean. The tree is grown deep on purpose: an unpruned tree has low bias and high variance, and the forest is what pays for the variance. The two stopping rules are where the bias and variance trade shows up in practice. A leaf of one row memorises noise, which is fine inside a forest and fatal in a single tree; a leaf of fifty rows smooths the prediction and makes the tree shallower. min_samples_leaf is the parameter to reach for when the model is overfitting, because it is the one that stops a split from isolating a handful of rows. The mistake it prevents is tuning max_depth by hand to stop overfitting, which throws away the deep interactions a forest is good at while leaving the noisy leaves the real problem. The listing prints one tree\'s structure and the effect of the leaf size.',
   'code': 'import numpy as np\nfrom sklearn.datasets import make_classification\nfrom sklearn.ensemble import RandomForestClassifier\nfrom sklearn.tree import export_text\n\nX, y = make_classification(n_samples=3000, n_features=8, n_informative=4, flip_y=0.1, random_state=1)\n\nfor leaf in (1, 10, 50):\n    forest = RandomForestClassifier(n_estimators=200, min_samples_leaf=leaf,\n                                    oob_score=True, n_jobs=-1, random_state=0).fit(X, y)\n    depths = [tree.get_depth() for tree in forest.estimators_]\n    leaves = [tree.get_n_leaves() for tree in forest.estimators_]\n    print(f"min_samples_leaf={leaf:3d} oob={forest.oob_score_:.4f} "\n          f"depth~{int(np.mean(depths))} leaves~{int(np.mean(leaves))}")\n\n# one tree, printed: the splits are thresholds, the leaves are class counts\nsingle = RandomForestClassifier(n_estimators=1, max_depth=2, random_state=0).fit(X, y)\nprint(export_text(single.estimators_[0], feature_names=[f"f{i}" for i in range(X.shape[1])],\n                  max_depth=2))',
  },
  {
   'name': 'Out of bag error: the validation set you get for free',
   'body': 'Each bootstrap sample leaves out about 37 percent of the rows, and each tree never saw those rows. So every row has a set of trees that did not train on it, and predicting with only those trees gives an honest out of sample prediction without a separate holdout. That is oob_score, and it is genuinely free: no split, no extra fit, and it is computed on the data you trained on. Two caveats. It is optimistic when rows are not independent, so a grouped or time-ordered dataset needs a real holdout or grouped cross-validation, because the same customer can appear in both the training and the out of bag side of different trees. And it is a single number for the whole model, so it cannot tell you how the model behaves on a segment. Use it as a cheap sanity check while you tune, and keep a real holdout for the number you report. The mistake it prevents is the team that tunes on the test set because it was the only split they had, and then reports an accuracy nobody can reproduce. The listing compares the out of bag score with a holdout and shows where it agrees.',
   'code': 'import numpy as np\nfrom sklearn.datasets import make_classification\nfrom sklearn.ensemble import RandomForestClassifier\nfrom sklearn.metrics import accuracy_score\nfrom sklearn.model_selection import train_test_split\n\nX, y = make_classification(n_samples=6000, n_features=15, n_informative=5,\n                           flip_y=0.05, random_state=3)\nX_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=3)\n\nforest = RandomForestClassifier(n_estimators=400, oob_score=True, n_jobs=-1,\n                                random_state=0).fit(X_train, y_train)\n\nprint("oob  ", round(forest.oob_score_, 4))\nprint("holdout", round(accuracy_score(y_test, forest.predict(X_test)), 4))\n\n# the out of bag prediction is a probability per row, from the trees that never saw it\noob_probability = forest.oob_decision_function_[:, 1]\nprint("rows with an oob prediction:", int((~np.isnan(oob_probability)).sum()), "of", len(y_train))\nprint("mean oob probability:", round(float(np.nanmean(oob_probability)), 3))\n\n# where the free estimate is optimistic: rows that are not independent\ngroups = np.repeat(np.arange(len(X_train) // 10), 10)\nprint("rows sharing a group with another row:", int((np.bincount(groups) > 1).sum()), "groups")',
  },
  {
   'name': 'Feature importance, and why the default one lies',
   'body': 'The default importance in scikit-learn is mean decrease in impurity: sum the impurity reduction of every split on a feature, weighted by the rows that reach it, across all trees. It is free and it is biased in two specific ways. It inflates features with many distinct values, because a continuous column offers more candidate thresholds and therefore more chances to look useful, so a random id column can rank above a real signal. And it is computed on the training data, so it rewards what the model memorised, not what generalises. Permutation importance is the honest alternative: shuffle one column in the validation set and measure how much the score drops, which answers the question people think impurity importance answers. Do it on held-out data, repeat it several times because shuffling is random, and read the spread rather than the mean alone. The mistake it prevents is dropping a feature that the model needs and keeping one that only encoded row order, both discovered after a release. The listing shows the id column that impurity importance ranks and permutation importance rejects.',
   'code': 'import numpy as np\nfrom sklearn.datasets import make_classification\nfrom sklearn.ensemble import RandomForestClassifier\nfrom sklearn.inspection import permutation_importance\nfrom sklearn.model_selection import train_test_split\n\nX, y = make_classification(n_samples=4000, n_features=6, n_informative=3, random_state=7)\nrng = np.random.default_rng(0)\n# a column with no signal but many distinct values, plus a real one\nX = np.column_stack([X, rng.normal(size=len(X)), rng.integers(0, 2, size=len(X))])\nnames = [f"signal{i}" for i in range(6)] + ["noise_continuous", "noise_binary"]\n\nX_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.3, random_state=0)\nforest = RandomForestClassifier(n_estimators=400, n_jobs=-1, random_state=0).fit(X_train, y_train)\n\nimpurity = sorted(zip(names, forest.feature_importances_), key=lambda pair: -pair[1])\nprint("impurity:", [(n, round(float(v), 3)) for n, v in impurity[:4]])\n\nperm = permutation_importance(forest, X_test, y_test, n_repeats=10, random_state=0, n_jobs=-1)\nranked = sorted(zip(names, perm.importances_mean, perm.importances_std), key=lambda row: -row[1])\nprint("permutation:", [(n, round(float(m), 3), round(float(s), 3)) for n, m, s in ranked[:4]])\nprint("noise_continuous impurity rank:",\n      [n for n, _ in impurity].index("noise_continuous") + 1)',
  },
  {
   'name': 'The hyperparameters that matter, and the ones that do not',
   'body': 'n_estimators is a plateau, not a tuning problem: accuracy rises with the number of trees and flattens, and more trees cost time at training and prediction but never overfit, because averaging more correlated-but-different predictors cannot make the variance worse. Pick a number where the validation curve is flat, usually two hundred to six hundred, and spend the tuning budget elsewhere. max_features is the second source of randomness and the knob that matters most after the leaf size: lower decorrelates the trees and helps when one feature dominates, higher helps when the signal is spread thinly across many columns. min_samples_leaf controls the smoothness of each tree and is the first thing to raise when the model overfits. max_depth and min_samples_split mostly duplicate that effect, and criterion rarely changes the ranking. Tune with a random or coarse grid over three parameters, not an exhaustive search over eight, and judge on out of bag or cross-validated score. The mistake it prevents is a week of grid search over max_depth and criterion that finds a configuration half a point better than the default and a model that is no more useful. The listing walks the two curves that matter.',
   'code': 'import numpy as np\nfrom sklearn.datasets import make_classification\nfrom sklearn.ensemble import RandomForestClassifier\nfrom sklearn.model_selection import cross_val_score, train_test_split\n\nX, y = make_classification(n_samples=5000, n_features=20, n_informative=6,\n                           n_redundant=4, flip_y=0.05, random_state=11)\nX_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, random_state=0)\n\nprint("trees: the plateau")\nfor n in (50, 100, 200, 400):\n    forest = RandomForestClassifier(n_estimators=n, n_jobs=-1, random_state=0).fit(X_train, y_train)\n    print(f"  n_estimators={n:3d} test={forest.score(X_test, y_test):.4f}")\n\nprint("max_features: decorrelation against signal")\nfor mf in ("sqrt", 0.3, 0.6):\n    scores = cross_val_score(RandomForestClassifier(n_estimators=300, max_features=mf,\n                                                    n_jobs=-1, random_state=0),\n                             X_train, y_train, cv=3)\n    print(f"  max_features={str(mf):5s} cv={scores.mean():.4f} +/- {scores.std():.4f}")\n\nprint("leaf size: the smoothness knob")\nfor leaf in (1, 5, 20):\n    forest = RandomForestClassifier(n_estimators=300, min_samples_leaf=leaf,\n                                    n_jobs=-1, random_state=0).fit(X_train, y_train)\n    train = forest.score(X_train, y_train)\n    test = forest.score(X_test, y_test)\n    print(f"  min_samples_leaf={leaf:2d} train={train:.4f} test={test:.4f} gap={train - test:.4f}")',
  },
  {
   'name': 'Imbalance, thresholds and the probabilities nobody calibrates',
   'body': 'A forest trained on a three percent positive rate predicts mostly low probabilities, and at a 0.5 threshold it calls almost nothing positive, so the accuracy looks fine and the recall is zero. Two separate things need fixing and they are often confused. class_weight=\'balanced\' reweights the impurity calculation so the minority class matters more, which shifts the ranking and usually lifts recall. The threshold is a decision, not a property of the model: pick it from the precision-recall curve at the cost the business actually pays, and report the confusion matrix at that threshold rather than at 0.5. And the probabilities themselves are not calibrated: a forest averages votes, so its scores are compressed toward the middle and mean something different from a probability. If a decision depends on the number, calibrate with a held-out set, or use the score only for ranking. The mistake it prevents is the fraud model with 99 percent accuracy that catches nothing, and the risk score that says 0.3 to everything and cannot be turned into a limit. The listing shows the recall at 0.5, the curve, and a calibrated version.',
   'code': 'import numpy as np\nfrom sklearn.calibration import CalibratedClassifierCV\nfrom sklearn.datasets import make_classification\nfrom sklearn.ensemble import RandomForestClassifier\nfrom sklearn.metrics import precision_recall_curve, precision_score, recall_score\nfrom sklearn.model_selection import train_test_split\n\nX, y = make_classification(n_samples=8000, n_features=15, n_informative=5,\n                           weights=[0.97], flip_y=0.01, random_state=5)\nX_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.3,\n                                                    stratify=y, random_state=0)\nprint("positive rate:", round(float(y.mean()), 4))\n\nplain = RandomForestClassifier(n_estimators=400, n_jobs=-1, random_state=0).fit(X_train, y_train)\npredicted = plain.predict(X_test)\nprint("at 0.5: precision", round(precision_score(y_test, predicted, zero_division=0), 3),\n      "recall", round(recall_score(y_test, predicted), 3))\n\nweighted = RandomForestClassifier(n_estimators=400, class_weight="balanced",\n                                  n_jobs=-1, random_state=0).fit(X_train, y_train)\nscores = weighted.predict_proba(X_test)[:, 1]\n\nprecision, recall, thresholds = precision_recall_curve(y_test, scores)\n# the threshold is a choice: here, the point with the best F1 on the curve\nf1 = 2 * precision * recall / np.clip(precision + recall, 1e-9, None)\nindex = int(np.argmax(f1[:-1]))\nchosen = thresholds[index]\nprint("weighted at 0.5 recall", round(recall_score(y_test, weighted.predict(X_test)), 3))\nprint("best-F1 threshold:", round(float(chosen), 3),\n      "precision", round(float(precision[index]), 3), "recall", round(float(recall[index]), 3))\n\ncalibrated = CalibratedClassifierCV(\n    RandomForestClassifier(n_estimators=300, class_weight="balanced", random_state=0),\n    method="isotonic", cv=3,\n).fit(X_train, y_train)\nraw_mean = float(scores.mean())\ncal_mean = float(calibrated.predict_proba(X_test)[:, 1].mean())\nprint("mean score raw", round(raw_mean, 3), "calibrated", round(cal_mean, 3))',
  },
  {
   'name': 'Regression with a forest: no extrapolation, and honest spread',
   'body': 'A tree predicts a constant inside each leaf, so a forest can never predict a value outside the range it saw in training. Ask it for next year\'s revenue after a growth trend and it returns roughly the highest level it ever saw, flat forever: that is a property of the model, not a bug, and it is why a forecast belongs to a model with a trend term. Inside the observed range a forest regression is strong, because it captures interactions and thresholds a linear model cannot. The other half is the spread: the individual trees disagree where the data is thin, so the standard deviation across trees is a usable uncertainty signal, and the width of the interval around a prediction tells you which rows the model has no evidence for. Do not read that spread as a confidence interval for a mean, because it is the disagreement of the trees, not a sampling distribution. The mistake it prevents is the demand forecast that plateaus at last year\'s peak while the business grows, and the point prediction with no interval on a row that had three similar examples in training. The listing shows the flat extrapolation and the per-row spread.',
   'code': 'import numpy as np\nfrom sklearn.ensemble import RandomForestRegressor\nfrom sklearn.metrics import mean_absolute_error\nfrom sklearn.model_selection import train_test_split\n\nrng = np.random.default_rng(0)\nmonths = np.arange(0, 60)\nrevenue = 100 + 2.5 * months + rng.normal(0, 8, size=len(months))     # a trend the forest cannot follow\nX = months.reshape(-1, 1)\n\nX_train, X_test, y_train, y_test = train_test_split(X, revenue, test_size=0.2, shuffle=False, random_state=0)\nforest = RandomForestRegressor(n_estimators=300, random_state=0).fit(X_train, y_train)\n\nfuture = np.arange(60, 72).reshape(-1, 1)\npredictions = forest.predict(future)\nprint("last training value:", round(float(y_train.max()), 1))\nprint("predictions for the next year:", [round(float(p), 1) for p in predictions[:4]])\nprint("flat, not extrapolated:", round(float(predictions.max() - predictions.min()), 2))\nprint("holdout mae inside the range:", round(mean_absolute_error(y_test, forest.predict(X_test)), 2))\n\n# the spread across trees: wide where the model has little evidence\nper_tree = np.array([tree.predict(future) for tree in forest.estimators_])\nspread = per_tree.std(axis=0)\nprint("spread by month ahead:", [round(float(s), 1) for s in spread[:4]])\nprint("all future months land in the last leaf, so the trees agree and the spread is flat:", \n      round(float(spread.max() - spread.min()), 2))',
  },
  {
   'name': 'Forest, boosting or a linear model: choosing on purpose',
   'body': 'A random forest is the right default when the data is tabular, the signal is noisy, the dataset is small to medium, and you need an answer you can defend in a week. Gradient boosting usually beats it by one to three points of accuracy on the same data and needs more care: it fits sequentially, so it overfits more easily, it is more sensitive to learning rate and tree count, and a bad early stopping rule turns it into a memoriser. A regularised linear model wins when the relationship is close to linear, the data is small, or the coefficients have to be explained to someone: it is a different kind of answer, not a worse one. Three questions decide: is the signal mostly additive, how much tuning budget do you have, and does anyone need to read the model. Compare on the same split with the same metric, and include a trivial baseline: a forest that beats a constant by two points is not a model. The mistake it prevents is spending two weeks tuning a boosted model to gain half a point over a forest the business already trusts, and the linear model that was the right answer all along because the effect had to be reported per unit. The listing runs all three on one split.',
   'code': 'import time\nfrom sklearn.datasets import make_classification\nfrom sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier\nfrom sklearn.linear_model import LogisticRegression\nfrom sklearn.metrics import roc_auc_score\nfrom sklearn.model_selection import train_test_split\nfrom sklearn.pipeline import make_pipeline\nfrom sklearn.preprocessing import StandardScaler\n\nX, y = make_classification(n_samples=20000, n_features=30, n_informative=8,\n                           n_redundant=6, flip_y=0.05, random_state=0)\nX_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, random_state=0)\n\nmodels = {\n    "logistic (scaled)": make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)),\n    "random forest": RandomForestClassifier(n_estimators=400, n_jobs=-1, random_state=0),\n    "gradient boosting": HistGradientBoostingClassifier(random_state=0),\n}\n\nfor name, model in models.items():\n    started = time.perf_counter()\n    model.fit(X_train, y_train)\n    auc = roc_auc_score(y_test, model.predict_proba(X_test)[:, 1])\n    print(f"{name:20s} auc={auc:.4f} fit={time.perf_counter() - started:.1f}s")\n\n# the baseline nobody reports\nprint(f"{\'constant\':20s} auc={roc_auc_score(y_test, [y_train.mean()] * len(y_test)):.4f}")',
  },
  {
   'name': 'max_features: the knob that decorrelates the trees',
   'body': 'A forest beats a single tree because its members make different mistakes, and the parameter that decides how different is max_features, the number of columns each split may consider. At the default for classification, the square root of the number of features, a strong feature is unavailable at most nodes, so trees that would otherwise share a root are forced apart. Set it to the number of features and you have bagging: the trees still differ because of the bootstrap, but they agree on the important splits, and the average is only slightly better than one tree. Lower it and the trees decorrelate further, at the cost of each tree seeing less signal, so there is a point where the variance gain stops paying for the bias. That point depends on how many features carry signal: with one dominant column, low max_features is a big win; with fifty equally useful columns, it can hurt. Tune it over two or three values, watch the out of bag score, and note that it also decides training time. The mistake it prevents is leaving it at 1.0 for years because it made one dataset 0.2 percent better. The listing measures accuracy and the correlation between two trees.',
   'code': 'import numpy as np\nfrom sklearn.datasets import make_classification\nfrom sklearn.ensemble import RandomForestClassifier\nfrom sklearn.model_selection import train_test_split\n\nX, y = make_classification(n_samples=6000, n_features=25, n_informative=3,\n                           n_redundant=2, flip_y=0.06, random_state=21)\nX_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, random_state=0)\n\nfor max_features in (1.0, 0.4, "sqrt", 2):\n    forest = RandomForestClassifier(n_estimators=300, max_features=max_features,\n                                    oob_score=True, n_jobs=-1, random_state=0).fit(X_train, y_train)\n    votes = np.array([tree.predict(X_test) for tree in forest.estimators_[:20]])\n    correlation = float(np.corrcoef(votes[0], votes[1])[0, 1])\n    print(f"max_features={str(max_features):5s} oob={forest.oob_score_:.4f} "\n          f"test={forest.score(X_test, y_test):.4f} tree-correlation={correlation:.3f}")',
  },
  {
   'name': 'Missing values and categories: what a forest can and cannot take',
   'body': 'A forest splits on thresholds, so it handles a missing value the way it handles any other branch, but only if the implementation supports it: scikit-learn\'s forests reject NaN outright, which is why you meet an imputer before the model, while HistGradientBoosting handles missing values natively by sending them down a learned default branch. Imputing with the median is the safe default and it destroys the information that the value was missing, which is often predictive, so add a binary is_missing column beside the imputed one. Categories are the other half: a tree cannot compare a string, so encode. One-hot is fine for a handful of levels and wasteful for a column with thousands, where a target encoder or an ordinal encoding with a domain order works better. Whatever you choose, fit the encoder inside a pipeline on the training fold only, or the validation score is computed on a leak. The mistake it prevents is the category encoded by alphabetical order, which tells the model that \'gold\' is between \'bronze\' and \'silver\', and the imputation fitted on the whole dataset that leaks the test set into training. The listing does both correctly.',
   'code': 'import numpy as np\nimport pandas as pd\nfrom sklearn.compose import ColumnTransformer\nfrom sklearn.ensemble import RandomForestClassifier\nfrom sklearn.impute import SimpleImputer\nfrom sklearn.model_selection import train_test_split\nfrom sklearn.pipeline import Pipeline\nfrom sklearn.preprocessing import OneHotEncoder\n\nrng = np.random.default_rng(0)\nrows = 3000\nframe = pd.DataFrame({\n    "tenure": rng.integers(1, 60, rows).astype(float),\n    "spend": rng.normal(500, 120, rows),\n    "plan": rng.choice(["basic", "pro", "enterprise"], rows),\n    "channel": rng.choice(["web", "app", "partner"], rows),\n})\nframe.loc[rng.choice(rows, 300, replace=False), "spend"] = np.nan       # missing at random\nrule = (frame["tenure"] < 12) & (frame["plan"] == "basic")\nnoise = rng.random(rows) < 0.12\nframe["churn"] = (rule ^ noise).astype(int)      # a real label is never perfectly predictable\n\nX_train, X_test, y_train, y_test = train_test_split(\n    frame.drop(columns=["churn"]), frame["churn"], test_size=0.25, stratify=frame["churn"], random_state=0)\n\nnumeric = Pipeline([\n    ("impute", SimpleImputer(strategy="median", add_indicator=True)),   # the indicator keeps "was missing"\n])\ncategorical = Pipeline([\n    ("encode", OneHotEncoder(handle_unknown="ignore")),\n])\n\nprepared = ColumnTransformer([\n    ("num", numeric, ["tenure", "spend"]),\n    ("cat", categorical, ["plan", "channel"]),\n])\n\nmodel = Pipeline([("prep", prepared), ("forest", RandomForestClassifier(n_estimators=300, n_jobs=-1, random_state=0))])\nmodel.fit(X_train, y_train)\nprint("test accuracy:", round(model.score(X_test, y_test), 3))\nprint("encoded width:", model.named_steps["prep"].transform(X_test[:3]).shape[1])\nprint("missing spend in test:", int(X_test["spend"].isna().sum()))\nprint("churn rate by plan:", frame.groupby("plan")["churn"].mean().round(3).to_dict())',
  },
  {
   'name': 'Explaining one prediction without lying about it',
   'body': 'A forest is hundreds of trees, so there is no single path to read, and two tools answer two different questions. Impurity importance is global and biased toward high-cardinality columns, so it answers what the model used rather than what drove this row. SHAP values decompose one prediction into a contribution per feature, relative to a baseline, and they add up to the prediction, which makes them the right tool for the question a support agent asks: why was this customer flagged. A partial dependence curve shows the average effect of one feature across the dataset, which is useful for a shape and misleading when features are correlated, because it averages over combinations that never occur. Read them as evidence about the model, not the world: a forest that learned a proxy explains the proxy confidently. Keep the explanation next to the decision, with the model version, or a complaint six months later cannot be reconstructed. The mistake it prevents is the declined application with the explanation that the model said so, and the feature the team removed because importance said so while every explanation for individual rows relied on it. The listing has a per-row contribution and a global shape.',
   'code': 'import numpy as np\nimport pandas as pd\nfrom sklearn.datasets import make_classification\nfrom sklearn.ensemble import RandomForestClassifier\nfrom sklearn.model_selection import train_test_split\n\nX, y = make_classification(n_samples=2000, n_features=5, n_informative=3, random_state=0)\nnames = [f"f{i}" for i in range(X.shape[1])]\nX_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.3, random_state=0)\nforest = RandomForestClassifier(n_estimators=200, random_state=0).fit(X_train, y_train)\n\ndef contributions(forest, row, background):\n    """A drop-in substitute for SHAP when the library is not installed: shuffle one column\n    against the background and measure how much the prediction moves."""\n    base = float(np.mean([tree.predict_proba(row.reshape(1, -1))[0, 1] for tree in forest.estimators_]))\n    out = {}\n    for index, name in enumerate(names):\n        moved = []\n        for _ in range(20):\n            perturbed = row.copy()\n            perturbed[index] = background[:, index][np.random.randint(len(background))]\n            moved.append(float(np.mean([tree.predict_proba(perturbed.reshape(1, -1))[0, 1]\n                                        for tree in forest.estimators_])))\n        out[name] = round(base - float(np.mean(moved)), 3)\n    return base, dict(sorted(out.items(), key=lambda pair: -abs(pair[1])))\n\nrow = X_test[0]\nbase, ranked = contributions(forest, row, X_train)\nprint("prediction:", round(base, 3), "| contributions:", ranked)\n\n# the global shape of one feature: set it for every row, average the prediction\ngrid = np.linspace(X_train[:, 0].min(), X_train[:, 0].max(), 5)\ncurve = []\nfor value in grid:\n    probe = X_train.copy()\n    probe[:, 0] = value\n    curve.append(round(float(forest.predict_proba(probe)[:, 1].mean()), 3))\nprint("feature f0 grid:", np.round(grid, 2).tolist())\nprint("average prediction:", curve)',
  },
  {
   'name': 'Sample weights and the sample you actually have',
   'body': 'A forest takes a weight per row, and weights are how you say that some observations stand for more than one: a survey with sampling weights, a dataset where a rare segment was oversampled, or a training set where older rows matter less. Class weights are the special case everyone meets first, and they are the same mechanism with the weight computed from the label balance. Weights change which splits reduce impurity most, so they change the model rather than only the reported metric. Two cautions. A weight changes the effective sample size, so an evaluation on weighted data is not comparable to an unweighted one unless you weight the evaluation too. And weights cannot invent rows: if a segment has twenty examples, weighting it up gives the model twenty examples that count as two hundred, which raises variance rather than fixing coverage. The mistake it prevents is the churn model trained on a sample where enterprise accounts were oversampled by design, and then reported with an accuracy that reflects the sample rather than the business. The listing trains with sampling weights and evaluates on the population.',
   'code': 'import numpy as np\nfrom sklearn.ensemble import RandomForestClassifier\nfrom sklearn.metrics import accuracy_score\nfrom sklearn.model_selection import train_test_split\n\nrng = np.random.default_rng(0)\nrows = 6000\nsegment = rng.choice(["small", "mid", "enterprise"], rows, p=[0.7, 0.25, 0.05])\nchurn = (rng.random(rows) < np.select([segment == "enterprise", segment == "mid"], [0.5, 0.2], 0.05)).astype(int)\nX = rng.normal(size=(rows, 4))\nX[:, 0] += np.where(segment == "enterprise", 1.5, 0.0)\n\n# the sample was collected with enterprise oversampled five times\nsampling_weight = np.where(segment == "enterprise", 0.2, 1.0)\n\nX_train, X_test, y_train, y_test, w_train, w_test, s_train, s_test = train_test_split(\n    X, churn, sampling_weight, segment, test_size=0.3, random_state=0)\n\nunweighted = RandomForestClassifier(n_estimators=300, n_jobs=-1, random_state=0).fit(X_train, y_train)\nweighted = RandomForestClassifier(n_estimators=300, n_jobs=-1, random_state=0).fit(\n    X_train, y_train, sample_weight=w_train)\n\ndef weighted_accuracy(model, s_mask, y_true, weights):\n    predicted = model.predict(X_test[s_mask])\n    return round(float(np.average(predicted == y_true[s_mask], weights=weights[s_mask])), 3)\n\nfor label, mask in (("enterprise", s_test == "enterprise"), ("small", s_test == "small")):\n    print(label, "unweighted", weighted_accuracy(unweighted, mask, y_test, w_test),\n          "weighted", weighted_accuracy(weighted, mask, y_test, w_test))\n\nprint("population accuracy:",\n      round(float(np.average(weighted.predict(X_test) == y_test, weights=w_test)), 3),\n      "| sample accuracy:", round(accuracy_score(y_test, weighted.predict(X_test)), 3))',
  },
  {
   'name': 'Shipping a forest: size, latency and the version that answered',
   'body': 'A forest is small in source and large in artefact: three hundred trees with a few thousand nodes each is tens of megabytes, and it grows with the number of trees and with the depth the data allows. That matters when the model has to load in a mobile app or answer in ten milliseconds. Prediction cost is proportional to the number of trees and their depth, so latency is bought back by fewer, shallower trees, by a smaller max_features, or by compiling the model to a format the runtime executes faster. Pickle is the format you must not use across versions: it is tied to the library version and to the class path, so a scikit-learn upgrade can make an old artefact unloadable. Use a versioned export, keep the version in the artefact, log it with every prediction, and keep the training data hash beside it so an answer can be reproduced. The mistake it prevents is the model that answered a customer last Tuesday and cannot be reloaded today because the environment moved on, which turns a complaint into an archaeology project. The listing sizes the artefact, times a batch of predictions and records the version.',
   'code': 'import json\nimport time\nimport numpy as np\nfrom sklearn.datasets import make_classification\nfrom sklearn.ensemble import RandomForestClassifier\nfrom sklearn.model_selection import train_test_split\n\nX, y = make_classification(n_samples=5000, n_features=20, n_informative=6, random_state=0)\nX_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=0)\n\nfor trees, depth in ((100, None), (300, None), (300, 8)):\n    forest = RandomForestClassifier(n_estimators=trees, max_depth=depth,\n                                    n_jobs=-1, random_state=0).fit(X_train, y_train)\n    batch = X_test[:2000]\n    started = time.perf_counter()\n    forest.predict_proba(batch)\n    elapsed_ms = (time.perf_counter() - started) * 1000\n    nodes = sum(tree.tree_.node_count for tree in forest.estimators_)\n    print(f"trees={trees:3d} depth={str(depth):4s} nodes={nodes:6d} "\n          f"latency={elapsed_ms:6.1f}ms for 2000 rows acc={forest.score(X_test, y_test):.3f}")\n\n# the artefact carries what a prediction needs to be explained later\nimport sklearn\nartefact = {\n    "version": 7,\n    "library": sklearn.__version__,\n    "trained_at": "2026-12-28",\n    "features": [f"f{i}" for i in range(X.shape[1])],\n    "trees": len(forest.estimators_),\n    "positive_rate": float(y_train.mean()),\n}\nprint(json.dumps(artefact, sort_keys=True))\nprint("artefact bytes (json metadata only):", len(json.dumps(artefact)))',
  },
 ],
 'worked': [
  {
   'title': 'The forest that was 0.99 in training and 0.62 in production',
   'problem': 'A fraud model reaches 0.99 AUC on a random holdout and 0.62 on the first month of live traffic. The same table feeds both. Nobody changed the model between the holdout and the deployment.',
   'steps': [
    {
     'text': 'Print the top of the impurity importance list. An id or a post outcome column at the top is the answer, not a detail.',
     'code': 'imp = pd.Series(rf.feature_importances_, index=X.columns).nlargest(6)\n# refund_issued 0.182\n# customer_id   0.121\n# tenure        0.098',
     'lang': 'python',
    },
    {
     'text': 'Confirm with permutation importance and with a single column model, because the two tell you different things.',
     'code': 'perm = permutation_importance(rf, X_valid, y_valid, n_repeats=5, scoring="roc_auc")\n# refund_issued 0.094, customer_id -0.0002\n# the refund column is real leakage; the id is only noise that impurity liked',
     'lang': 'python',
    },
    {
     'text': 'Fix the split and the columns together, since a random split on time ordered fraud data also trains on the future.',
     'code': 'FORBIDDEN = {"refund_issued", "chargeback_at"}\ndf = df.drop(columns=[c for c in FORBIDDEN if c in df.columns])\ncutoff = df.event_date.quantile(0.8)\ntrain, valid = df[df.event_date <= cutoff], df[df.event_date > cutoff]\n# AUC 0.99 -> 0.78, and 0.78 is the number that survived production',
     'lang': 'python',
    },
    {
     'text': 'Guard it: a feature builder that refuses the columns, and a test that asserts the refusal.',
     'code': 'def build_features(raw):\n    leaked = FORBIDDEN & set(raw.columns)\n    if leaked:\n        raise ValueError(f"post outcome columns: {leaked}")\n    return raw.drop(columns=list(FORBIDDEN), errors="ignore")',
     'lang': 'python',
    },
   ],
   'final': 'A 0.99 that was two columns, an honest 0.78 after a time split, and a builder that will not accept the columns again.',
  },
  {
   'title': 'The model that took forty minutes to score a page',
   'problem': 'A pricing model is a forest of 1,000 trees at unlimited depth, trained on 200 features. It scores one row per HTTP request in 38ms, and the page makes 20 calls, so the page takes 760ms of model time alone.',
   'steps': [
    {
     'text': 'Measure per row, single and batched, and separate the model time from the request time.',
     'code': 'import time\nrow = X_valid.iloc[[0]]\nt = time.perf_counter()\nfor _ in range(100): rf.predict(row)\nprint((time.perf_counter() - t) / 100 * 1000)     # 38.2 ms per single row',
     'lang': 'python',
    },
    {
     'text': 'Batch first: the per call overhead dominates a forest\'s per row cost.',
     'code': 'batch = X_valid.iloc[:20]\nt = time.perf_counter(); rf.predict(batch); el = time.perf_counter() - t\nprint(el * 1000, el / 20 * 1000)     # 11.4 ms total, 0.57 ms per row',
     'lang': 'python',
    },
    {
     'text': 'Then shrink the model honestly: fewer trees at the plateau, a leaf size that costs a little accuracy and buys a lot of depth, and only the features that permutation importance says matter.',
     'code': 'keep = perm_importances.nlargest(40).index\nrf2 = RandomForestClassifier(n_estimators=150, min_samples_leaf=10, max_features=0.3,\n                             n_jobs=-1, random_state=0).fit(X_train[keep], y_train)\n# 150 trees, 40 features: 0.9ms per row single, AUC 0.803 vs 0.806',
     'lang': 'python',
    },
    {
     'text': 'Prove it against the budget, and keep the comparison in the repository.',
     'code': '# before: 1,000 trees, 200 features, 38.2ms per row, page 760ms\n# after:  150 trees,  40 features,  0.9ms per row, page  18ms\n# accuracy cost: 0.003 AUC, which the pricing team accepted in writing',
     'lang': 'bash',
    },
   ],
   'final': 'A 38ms prediction traced to per row calls and an oversized forest, and a 0.9ms model with a measured accuracy cost the business agreed to.',
  },
  {
   'title': 'The importance list that pointed at the wrong column',
   'problem': 'A forest predicts support ticket escalation. The top feature by impurity importance is ticket_length, at 0.21, and the team starts encouraging shorter tickets. Two quarters later escalation is unchanged and the model has not improved.',
   'steps': [
    {
     'text': 'Look at the shape of the column. Impurity importance rewards columns with many split points, so a free text length competes unfairly.',
     'code': 'X["ticket_length"].describe()\n# min 12, max 4820, 3,100 distinct values: a continuous column with almost\n# every row unique, which is exactly what MDI overrates',
     'lang': 'python',
    },
    {
     'text': 'Re-rank with permutation importance on a held out set, and look at the gap between the two lists.',
     'code': 'perm = permutation_importance(rf, X_valid, y_valid, n_repeats=10,\n                              scoring="roc_auc", random_state=0)\np = pd.Series(perm.importances_mean, index=X.columns).nlargest(6)\n# previous_escalation 0.048\n# reopened_before     0.039\n# ticket_length       0.004     <- it ranks 9th, not 1st',
     'lang': 'python',
    },
    {
     'text': 'Check for correlation between the columns that swapped places, because MDI splits credit arbitrarily between them.',
     'code': 'print(X[["ticket_length", "message_chars", "reopened_before"]].corr().round(2))\n# ticket_length and message_chars correlate at 0.94: one signal, two columns',
     'lang': 'python',
    },
    {
     'text': 'Fix the reporting, not just the model: permutation importance in the artefact, with the fold spread, and a note that correlated columns share credit.',
     'code': 'out = pd.DataFrame({"perm": perm.importances_mean,\n                    "sd": perm.importances_std}, index=X.columns)\nout.sort_values("perm", ascending=False).head(10).to_csv("importance.csv")\n# and the review now reads: a column with perm importance under 0.005 and a\n# sd larger than the mean is not evidence of anything',
     'lang': 'python',
    },
   ],
   'final': 'An importance list that was an artefact of cardinality, replaced by permutation importance with spread, and a team that stopped rewriting tickets.',
  },
  {
   'title': 'The holdout that was the same customer',
   'problem': 'A churn model scores 0.89 AUC on a random holdout and 0.74 on the first new month. The dataset has 120,000 rows from 18,000 accounts, so most accounts appear several times, and the split was random over rows.',
   'steps': [
    {
     'text': 'Count the rows per entity, because a row level split is only honest when one row is one independent thing.',
     'code': 'df.groupby("account_id").size().describe()\n# count 18000, mean 6.7, max 41: most accounts appear several times',
     'lang': 'python',
    },
    {
     'text': 'Measure the overlap, which is the mechanism rather than a suspicion.',
     'code': 'overlap = set(train.account_id) & set(valid.account_id)\nprint(len(overlap), len(overlap) / valid.account_id.nunique())\n# 15,412  0.86: 86 percent of the validation accounts were also in training',
     'lang': 'python',
    },
    {
     'text': 'Re-split by account and by time, then re-score the same model with the same parameters.',
     'code': 'cutoff = df.event_date.quantile(0.8)\nby_time = df[df.event_date <= cutoff], df[df.event_date > cutoff]\ntrain, valid = by_time\nassert not (set(train.account_id) & set(valid.account_id))\n# AUC 0.89 -> 0.74, and 0.74 is what the first live month produced',
     'lang': 'python',
    },
    {
     'text': 'Make the split a function in the pipeline, so nobody can quietly go back to train_test_split on rows.',
     'code': 'def split(df, date_col="event_date", frac=0.8):\n    cutoff = df[date_col].quantile(frac)\n    train, valid = df[df[date_col] <= cutoff], df[df[date_col] > cutoff]\n    assert not set(train.account_id) & set(valid.account_id)\n    return train, valid',
     'lang': 'python',
    },
   ],
   'final': 'An 0.89 that was the same accounts on both sides of the split, an honest 0.74, and a split function that refuses to repeat it.',
  },
 ],
 'mistakes': [
  {
   'title': 'Reading the default feature importance as truth',
   'wrong': 'pd.Series(rf.feature_importances_, index=X.columns).nlargest(5)',
   'right': 'perm = permutation_importance(rf, X_valid, y_valid, n_repeats=10, scoring="roc_auc")\npd.Series(perm.importances_mean, index=X.columns).nlargest(5)',
   'why': 'Mean decrease in impurity is computed on the training data, it inflates high cardinality columns because they offer more split points, and it divides credit arbitrarily between correlated features. The list is stable and it is often wrong in exactly the way that sends a team to fix the wrong input. You find it as a top feature that is an id, a timestamp, or a length, and as a business change that has no effect. Use permutation importance on a held out set with repeats so you get a spread, and treat a correlated pair as one signal.',
  },
  {
   'title': 'Letting a forest extrapolate a trend',
   'wrong': 'rf = RandomForestRegressor().fit(dates_as_features, revenue)\nrf.predict(future_dates)            # flat forever',
   'right': '# model the trend separately, or use a model that can extrapolate\ny = revenue / trend_component\nrf = RandomForestRegressor().fit(X, y)     # model the residual around a trend',
   'why': 'A tree predicts a constant in each leaf, so a forest cannot output a value outside the training range. On a series with growth it returns the highest level it saw, repeated, which looks like a plausible flat forecast and is silently wrong. You find it as a forecast that plateaus exactly at the training maximum. Do not ask a forest for extrapolation: model the trend with something that has one, or use a gradient boosted model with time features and accept that it also struggles, or reframe the target as a growth rate.',
  },
  {
   'title': 'Tuning n_estimators as if it were a regulariser',
   'wrong': 'for n in (100, 500, 2000, 10000):      # hunting for the best score',
   'right': 'n_estimators=400                       # past the plateau, then stop',
   'why': 'More trees never make a forest overfit; they only cost training time and prediction time. A search over the number of trees therefore finds a flat curve and burns hours, and the model that ships has 10,000 trees and a 20ms prediction. You find it as a validation curve that is flat from 200 onward, and as a latency budget blown by a parameter nobody needed to tune. Pick a value where the curve is flat, spend the tuning on max_features and min_samples_leaf, and remember that the tree count is a serving cost.',
  },
  {
   'title': 'Leaving the threshold at 0.5 on an imbalanced target',
   'wrong': 'pred = (rf.predict_proba(X)[:, 1] > 0.5).astype(int)',
   'right': 'p = rf.predict_proba(X)[:, 1]\nthr = pick_threshold_from_cost(y_valid, p, cost_fp=12, cost_fn=40)\npred = (p > thr).astype(int)',
   'why': 'At a 3 percent positive rate a forest\'s probabilities are mostly low, so 0.5 calls almost nothing positive and the model looks useless even when its ranking is good. The threshold is a business decision about the cost of a false positive against a false negative, and it should be chosen from a validation set and reviewed when the costs change. You find it as a model with a good AUC and almost no positive predictions in production.',
  },
  {
   'title': 'Validating with OOB on rows that are not independent',
   'wrong': 'rf = RandomForestClassifier(oob_score=True).fit(X, y)\nprint(rf.oob_score_)        # 0.91, and the live model scores 0.72',
   'right': 'cv = GroupKFold(n_splits=5).split(X, y, groups=customer_id)\nscores = cross_val_score(rf, X, y, cv=cv, scoring="roc_auc")',
   'why': 'Out of bag evaluation assumes the rows are independent, and business tables rarely are: one customer has twenty rows, one store has two years of them. A row held out of one tree is still represented by its siblings in that tree\'s bootstrap, so the OOB score is optimistic in a way that a grouped or time based split would expose. You find it as a gap between OOB and the first month live. Use GroupKFold by customer, or a time split, and keep OOB as a sanity check rather than the number you report.',
  },
  {
   'title': 'Imputing without saying the value was missing',
   'wrong': 'X["spend"] = X["spend"].fillna(X["spend"].median())',
   'right': 'X["spend_missing"] = X["spend"].isna().astype(int)\nX["spend"] = X["spend"].fillna(X["spend"].median())',
   'why': 'A median imputation erases the fact that a value was absent, and absence is often the signal: a customer with no spend recorded is not a customer with median spend. The model can only split on what it is given, so the indicator column is what lets it learn that. Fit the imputer on the training fold only, or the median leaks information from the test set.',
  },
  {
   'title': 'Tuning max_features before n_estimators and min_samples_leaf',
   'wrong': 'GridSearchCV(RandomForestClassifier(), {"max_features": [2, 4, 6, 8]}, cv=5)',
   'right': 'base = RandomForestClassifier(n_estimators=400, min_samples_leaf=5, random_state=0)\nGridSearchCV(base, {"max_features": ["sqrt", 0.5, 1.0]}, cv=5)',
   'why': 'max_features changes how correlated the trees are, which only matters once there are enough trees for the average to be stable and the leaves are not pure noise. Searching it first tunes a second-order effect against an unstable model, and the winner will move when you change anything else. Fix the number of trees and the leaf size, then search.',
  },
  {
   'title': 'Reading a forest as causal',
   'wrong': '"The model says discount is the top feature, so discounts drive churn."',
   'right': '"Discount is the feature the model uses most; whether it drives churn needs an experiment."',
   'why': 'Importance measures how much the model relied on a column, and a column can be relied on because it is a proxy for something else, because it is easy to split, or because it was recorded after the outcome. Nothing in a forest separates correlation from cause. Use importance to decide what to investigate, then test the change on a subset.',
  },
 ],
 'interview': [
  {
   'q': 'Explain a random forest in one paragraph.',
   'a': 'It fits many decision trees, each on a bootstrap sample of the rows, and at every split each tree only considers a random subset of the features. Averaging the trees cancels much of their individual variance, and the feature subsampling decorrelates them so the average is better than bagging alone. It needs no feature scaling, tolerates noise, gives a usable importance ranking, and has two knobs that matter: how many trees, and how many features each split may see.',
  },
  {
   'q': 'Why does the random feature subset make the forest better?',
   'a': 'Because without it every tree picks the same strong feature at the root and the trees become highly correlated, so averaging them removes less variance. Restricting the features at each split forces different trees to model different parts of the signal, which lowers the correlation between their errors. The variance of an average depends on that correlation, so decorrelating the trees is the whole trick. The cost is a slightly worse fit per tree, which the average more than recovers.',
  },
  {
   'q': 'What is out of bag error and when is it misleading?',
   'a': 'Each bootstrap leaves out about 37 percent of the rows, so every row has trees that never saw it, and predicting with only those trees gives an honest out of sample estimate for free. It is misleading when rows are not independent, which is most business data: a customer with twenty rows still has their pattern represented in the trees that held out one of those rows, so the score is optimistic. It also cannot detect a leak that was present when the data was collected. Use it as a sanity check, and use a grouped or time based split for the number you report.',
  },
  {
   'q': 'Why is the default feature importance biased?',
   'a': 'Mean decrease in impurity sums the impurity reduction from every split on a feature across all trees, on the training data. A column with many distinct values offers more candidate split points, so it has more chances to reduce impurity, which is why ids and continuous columns rank too high. Correlated features split credit arbitrarily, so two columns carrying the same signal can both look weak. Permutation importance on a validation set measures the drop in score when a column is shuffled, which is closer to the question you are actually asking.',
  },
  {
   'q': 'How do you handle class imbalance with a forest?',
   'a': 'Three separate levers. class_weight balanced changes the impurity weighting so the minority class counts more, which is the cheapest first step. The threshold is chosen after training from the relative cost of a false positive and a false negative, not left at 0.5. And the metric has to change to precision at a fixed recall, PR AUC, or expected cost, because accuracy and even AUC flatter a model on rare events. Resampling is a fourth lever, and it is usually less necessary than the other three.',
  },
  {
   'q': 'Can a random forest extrapolate?',
   'a': 'No. A tree predicts a constant inside each leaf, so the forest\'s output is bounded by the values it saw in training. On a trending series it returns the highest level it saw, repeated, which looks like a flat forecast and is wrong. The fixes are to model a trend separately and let the forest model the residual, to reframe the target as a change rather than a level, or to use a model that has an explicit trend term.',
  },
  {
   'q': 'How many trees should you use?',
   'a': 'Enough that the validation curve is flat, usually 200 to 600 on tabular data, and no more. Adding trees never causes overfitting, it only costs training and prediction time, so the number is a latency and cost decision rather than an accuracy one. If prediction latency matters, the trade is fewer trees at a slightly higher learning rate equivalent, which for a forest means accepting a small accuracy loss for a large speed gain, and measuring both.',
  },
  {
   'q': 'Random forest or gradient boosting?',
   'a': 'Boosting usually wins on accuracy by one to three points and needs more tuning and more care about overfitting. A forest gets you a strong, stable baseline in an afternoon with almost no tuning, handles noisy data well, and is harder to get badly wrong. On small data, noisy labels, or a tight deadline, I would start with the forest and keep it as the benchmark. On a competition or a mature pipeline with tuning capacity, boosting usually ends up ahead.',
  },
  {
   'q': 'How would you explain a single prediction from a forest?',
   'a': 'Not with the trees, because a hundred trees is not an explanation. Use SHAP, which for tree ensembles is exact and fast and attributes the prediction to features with a signed contribution that adds up. That gives a per row reason a support agent or a credit reviewer can read, and it is also the fastest way to catch a model leaning on a feature for the wrong reason. Global importance answers a different question, which is what the model uses overall.',
  },
  {
   'q': 'A forest with 0.9 AUC in testing performs at 0.7 in production. What do you check?',
   'a': 'The split first, because a random split on time or grouped data trains on the future or on the same customer. Then the features, for a column computed after the outcome, which impurity importance will happily rank first. Then the pipeline, because the features computed in production are often not the ones the model was trained on, which is a join or units bug rather than a model problem. Then drift, which shows up as a change in the input distribution and can be monitored before the labels arrive.',
  },
  {
   'q': 'What does max_features change?',
   'a': 'How many columns each split may consider, and therefore how different the trees are. A low value decorrelates them and gets more variance reduction from the average; a value near all features makes every tree pick the same splits and turns the forest into bagging. Tune it after n_estimators and min_samples_leaf, and expect the best value to depend on how many informative columns you have.',
  },
  {
   'q': 'How does a forest handle a missing value?',
   'a': 'scikit-learn\'s forests reject NaN, so you impute before the model. Median or most-frequent imputation is the safe default, and it erases the information that the value was missing, so add an indicator column when missingness could mean something. Fit the imputer inside the pipeline on the training fold only.',
  },
  {
   'q': 'How would you explain one prediction to a person?',
   'a': 'With per-row contributions, SHAP being the usual choice, because impurity importance is global and biased toward high-cardinality columns. Say clearly that the explanation describes the model, not the world: a large contribution from a feature can be a proxy for something else, and a decision that matters still needs a test.',
  },
  {
   'q': 'When would you pass sample weights?',
   'a': 'When the rows do not represent the population equally: survey weights, an oversampled rare segment, or older rows that should count less. Class weights are the common special case and are usually better than resampling because they change the loss rather than the data. Weights fix the training balance, not a biased sample, which is a collection problem.',
  },
  {
   'q': 'A forest is too slow or too large to ship. What do you change?',
   'a': 'Fewer and shallower trees first, then a smaller feature set, then distillation into a single tree or a linear model for the hot path. Measure latency per batch rather than per row, because the per-row cost is dominated by call overhead. Serialise with joblib or ONNX, record the library version in the artefact, and log the model version with every prediction.',
  },
 ],
 'practice': [
  {
   'task': 'Build a forest and a single tree on the same table and the same split, and show what the ensemble buys you: AUC, the tree to tree correlation, and the stability of the importance list across seeds.',
   'good': 'Two scores on one holdout, a correlation number with and without feature subsampling, and a top five importance list from three seeds with the overlap stated. A good answer explains the variance argument with the numbers rather than the definition.',
  },
  {
   'task': 'Rank features three ways on the same model, impurity, permutation and SHAP, and explain every disagreement you find.',
   'good': 'Three lists side by side, a specific disagreement traced to cardinality or correlation, and a recommendation for which one goes in the report. A good answer includes the permutation spread, because a feature whose importance is smaller than its own standard deviation is not evidence.',
  },
  {
   'task': 'Take a forest that is too slow to serve and make it fit a latency budget without losing accuracy you cannot measure.',
   'good': 'Per row latency single and batched, the accuracy cost of the smaller model, and the feature list trimmed by permutation importance. A good answer says which of the three levers, trees, features or leaf size, gave the most latency for the least accuracy, and quotes the numbers.',
  },
 ],
 'next': [
  ('scikit-learn ensemble documentation', 'https://scikit-learn.org/stable/modules/ensemble.html'),
  ('Permutation importance, the user guide', 'https://scikit-learn.org/stable/modules/permutation_importance.html'),
  ('Breiman, Random Forests, the original paper', 'https://link.springer.com/article/10.1023/A:1010933404324'),
  ('SHAP, explaining tree ensembles', 'https://shap.readthedocs.io/en/latest/'),
 ],
}

VIDEOS = {
 'Two kinds of randomness, and why the average is better': {
  'id': 'xuEyhUNjPE0',
  'title': 'Random Forest Explained Simply: Why 100 Trees Are Smarter Than One',
  'channel': 'numiqo',
  'length': '13:38',
  'views': '16,636',
  'why': 'Builds from one tree to many and explains both kinds of randomness with the variance argument, which is the mental model this concept is about. Small channel, and it is the clearest short treatment of why the average helps.',
 },
 'A tree inside the forest: splits, impurity, stopping': {
  'id': '_QuGM_FW9eo',
  'title': 'Random Forest Algorithm Explained with Python and scikit-learn',
  'channel': 'Ryan & Matt Data Science',
  'length': '11:49',
  'views': '67,582',
  'why': 'Fits a forest in scikit-learn and then opens up the individual trees, which is the part most videos skip. The code is the same API this page uses, so the parameters map directly.',
 },
 'Out of bag error: the validation set you get for free': {
  'id': 'tdDhyFoSG94',
  'title': 'OOB Score | Out of Bag Evaluation in Random Forest | Machine Learning',
  'channel': 'CampusX',
  'length': '6:45',
  'views': '61,988',
  'why': 'Six minutes on why each tree has rows it never saw, and what the resulting score does and does not mean. It is the clearest explanation of the idea, and it does not oversell it as a replacement for a holdout.',
 },
 'Feature importance, and why the default one lies': {
  'id': 'VUvShOEFdQo',
  'title': '13.4.2 Feature Permutation Importance (L13: Feature Selection)',
  'channel': 'Sebastian Raschka',
  'length': '16:56',
  'views': '16,856',
  'why': 'A lecture segment on permutation importance that shows the shuffle and the score drop, which is the method this page recommends over the default. It is part of a course, so the first two minutes are context rather than content.',
 },
 'The hyperparameters that matter, and the ones that do not': {
  'id': 'c4mS7KaOIGY',
  'title': 'Random Forest Hyperparameter Tuning using GridSearchCV | Machine Learning Tutorial',
  'channel': 'Kunaal Naik | AI Agents',
  'length': '6:44',
  'views': '52,184',
  'why': 'Shows the grid, the cross validation and the chosen parameters in one short video, which is the workflow this concept describes. Watch it for the shape of the search, not for the specific values.',
 },
 'Imbalance, thresholds and the probabilities nobody calibrates': {
  'id': 'Kp31wfHpG2c',
  'title': 'Class Weights for Handling Imbalanced Datasets',
  'channel': 'Bhavesh Bhatt',
  'length': '10:09',
  'views': '36,096',
  'why': 'Ten minutes on class_weight and what it changes about the model, with the effect on predictions shown rather than described. The threshold and calibration parts are on this page, because no video here covers them properly.',
 },
 'Regression with a forest: no extrapolation, and honest spread': {
  'id': 'xZw-hWRpt2A',
  'title': 'Random Forest vs. Gradient Boosting (RandomForestRegressor vs. GradientBoostingRegressor)',
  'channel': 'Dr. Data Science',
  'length': '24:04',
  'views': '1,126',
  'why': 'A regression comparison that shows both models fitted and scored on the same data, which is where the extrapolation limit becomes visible. Small channel, and the long runtime is mostly setup.',
 },
 'Forest, boosting or a linear model: choosing on purpose': {
  'id': '0D1s7dYAinw',
  'title': 'XGBoost vs Random Forest: When Complexity Isn\'t Worth It',
  'channel': 'Schovia',
  'length': '3:53',
  'views': '5,257',
  'why': 'Four minutes framed around the decision rather than the algorithm, which is the question this concept answers. Small channel, and the framing is the useful part.',
 },
}

DIAGRAMS = {
 'concept': {
  'Two kinds of randomness, and why the average is better': {
   'svg': '<svg viewBox="0 0 360 552" role="img" aria-label="Training rows"><rect x="6" y="4" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="26" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Training rows</text><text x="16" y="40" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">one table, with a label per row</text><line x1="24" y1="58" x2="24" y2="74" stroke="#17130F" stroke-width="1.2"/><path d="M24 75 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="70" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: an id column or a post outcome column makes</text><text x="36" y="81" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">every tree agree on nonsense</text><rect x="6" y="102" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="124" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Bootstrap sample</text><text x="16" y="138" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">n rows drawn with replacement, about 37 percent left</text><text x="16" y="149" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">out</text><line x1="24" y1="156" x2="24" y2="172" stroke="#17130F" stroke-width="1.2"/><path d="M24 173 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="168" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: rows that are not independent make the left</text><text x="36" y="179" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">out sample unrepresentative</text><rect x="6" y="200" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="222" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Random feature subset</text><text x="16" y="236" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">sqrt(p) columns considered at each split</text><line x1="24" y1="254" x2="24" y2="270" stroke="#17130F" stroke-width="1.2"/><path d="M24 271 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="266" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: max_features 1.0 turns the forest back into</text><text x="36" y="277" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">plain bagging and the trees correlate</text><rect x="6" y="298" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="320" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">A deep tree</text><text x="16" y="334" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">grown until the leaves are small, with no pruning</text><line x1="24" y1="352" x2="24" y2="368" stroke="#17130F" stroke-width="1.2"/><path d="M24 369 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="364" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: min_samples_leaf at 1 lets a tree isolate</text><text x="36" y="375" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">single rows</text><rect x="6" y="396" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="418" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Average or vote</text><text x="16" y="432" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">the trees\' outputs combined, which cancels much of</text><text x="16" y="443" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">their variance</text><line x1="24" y1="450" x2="24" y2="466" stroke="#17130F" stroke-width="1.2"/><path d="M24 467 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="462" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: the average cannot produce a value outside</text><text x="36" y="473" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">the training range</text><rect x="6" y="494" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="516" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Importance and OOB</text><text x="16" y="530" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">the by products: which features mattered, and an out</text><text x="16" y="541" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">of sample score</text></svg>',
   'caption': 'Six steps from a table to a forest, and the six places where the answer is quietly wrong.',
   'steps': [
    {
     'box': 'Training rows',
     'does': 'define what the model is allowed to see, which is the only place leakage can be removed',
     'sends': 'a feature matrix and a label, one row per decision',
     'breaks': 'a column computed after the outcome gives a 0.96 holdout score and a useless model, and the only early warning is that the column ranks near the top of the importance list',
    },
    {
     'box': 'Bootstrap sample',
     'does': 'draws rows with replacement so each tree sees a slightly different dataset',
     'sends': 'a sample of about 63 percent of the distinct rows, and an out of bag remainder',
     'breaks': 'with grouped data such as twenty rows per customer, the out of bag remainder still contains the same customer, so the OOB score is optimistic and the live score is not',
    },
    {
     'box': 'Random feature subset',
     'does': 'decorrelates the trees by hiding most features from each split',
     'sends': 'a candidate set of sqrt(p) columns per split, redrawn at every node',
     'breaks': 'max_features of 1.0 removes the second randomness entirely, the trees become highly correlated, and the ensemble behaves like bagging with a higher variance than it should have',
    },
    {
     'box': 'A deep tree',
     'does': 'fits a specific region of the data, deliberately overfitting because the average will absorb it',
     'sends': 'a tree with many leaves and no pruning',
     'breaks': 'min_samples_leaf at 1 lets a tree carve out single rows, which is fine for accuracy and fatal for explaining a prediction, because the reason becomes an accident of one row',
    },
    {
     'box': 'Average or vote',
     'does': 'combines the trees so that independent errors cancel',
     'sends': 'a probability or a number per row',
     'breaks': 'every tree predicts a constant inside its leaves, so the average cannot exceed the largest value seen in training, which is why a forest cannot forecast a trend',
    },
    {
     'box': 'Importance and OOB',
     'does': 'report what the model learned and how well it generalises, cheaply',
     'sends': 'an importance ranking and an out of sample score',
     'breaks': 'impurity importance rewards columns with many distinct values, so an id or a timestamp outranks the real signal, and the team spends a quarter acting on it',
    },
   ],
  },
  'Feature importance, and why the default one lies': {
   'svg': '<svg viewBox="0 0 360 552" role="img" aria-label="Fitted forest"><rect x="6" y="4" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="26" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Fitted forest</text><text x="16" y="40" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">hundreds of trees with thousands of splits</text><line x1="24" y1="58" x2="24" y2="74" stroke="#17130F" stroke-width="1.2"/><path d="M24 75 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="70" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: importance is reported from the training</text><text x="36" y="81" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">data, where every split looks useful</text><rect x="6" y="102" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="124" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Impurity importance</text><text x="16" y="138" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">sums each split\'s impurity reduction, weighted by</text><text x="16" y="149" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">rows</text><line x1="24" y1="156" x2="24" y2="172" stroke="#17130F" stroke-width="1.2"/><path d="M24 173 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="168" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: a unique id has thousands of split points</text><text x="36" y="179" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">and ranks near the top</text><rect x="6" y="200" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="222" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Correlated features</text><text x="16" y="236" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">two columns carrying one signal</text><line x1="24" y1="254" x2="24" y2="270" stroke="#17130F" stroke-width="1.2"/><path d="M24 271 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="266" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: the credit is split arbitrarily and both</text><text x="36" y="277" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">look weak</text><rect x="6" y="298" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="320" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Permutation</text><text x="16" y="334" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">shuffle a column in the validation set, measure the</text><text x="16" y="345" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">score drop</text><line x1="24" y1="352" x2="24" y2="368" stroke="#17130F" stroke-width="1.2"/><path d="M24 369 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="364" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: a shuffle breaks the correlation and hides a</text><text x="36" y="375" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">feature that only matters with its twin</text><rect x="6" y="396" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="418" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Spread</text><text x="16" y="432" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">repeat the shuffle and report the standard deviation</text><line x1="24" y1="450" x2="24" y2="466" stroke="#17130F" stroke-width="1.2"/><path d="M24 467 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="462" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: an importance smaller than its own spread is</text><text x="36" y="473" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">noise reported as a ranking</text><rect x="6" y="494" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="516" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Report</text><text x="16" y="530" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">the ranking the business reads and acts on</text></svg>',
   'caption': 'From a fitted forest to a ranking someone acts on, and the six ways the ranking misleads.',
   'steps': [
    {
     'box': 'Fitted forest',
     'does': 'holds the splits, which is what every importance method is derived from',
     'sends': 'a set of trees with split features, thresholds and impurity reductions',
     'breaks': 'the model has no idea what a feature means, so an id and a usage count are equally valid inputs and the ranking reflects the maths, not the business',
    },
    {
     'box': 'Impurity importance',
     'does': 'computes the ranking for free from the training data',
     'sends': 'a number per feature that sums to one',
     'breaks': 'a column with 3,000 distinct values offers far more candidate splits than a boolean, so a length or an id collects importance it has not earned',
    },
    {
     'box': 'Correlated features',
     'does': 'carries one signal in two columns, which happens whenever a table is joined twice',
     'sends': 'two features whose importances are arbitrary halves of one real signal',
     'breaks': 'both columns look weak, so both get dropped, and the model loses a signal that was there all along',
    },
    {
     'box': 'Permutation',
     'does': 'measures the score drop when a column is shuffled, which is closer to the question being asked',
     'sends': 'an importance per feature, computed on held out data',
     'breaks': 'shuffling one of a correlated pair leaves the other intact, so the model barely loses accuracy and the pair looks unimportant',
    },
    {
     'box': 'Spread',
     'does': 'repeats the permutation so the estimate has an error bar',
     'sends': 'a mean and a standard deviation per feature',
     'breaks': 'reporting only the mean turns noise into a ranking, and a feature whose importance is 0.002 plus or minus 0.004 leads a meeting',
    },
    {
     'box': 'Report',
     'does': 'is what the business acts on, which is the only output that matters',
     'sends': 'a top ten list, ideally with a direction and a range',
     'breaks': 'the top feature is often something nobody can change, such as an internal id or a timestamp, which makes the report useless even when it is statistically correct',
    },
   ],
  },
 },
}

COMPANY = [
 {
  'title': 'A churn model that a retention team actually uses',
  'context': 'A subscription business with 120,000 accounts wants a monthly list of 2,000 accounts worth calling. The data team is two analysts. The table has billing events, product usage per day, support tickets and plan changes, and the model is a random forest because the deadline is three weeks and the team needs something they can explain and maintain. The model is 10 percent of the work; the list, the explanation and the monitoring are the rest.',
  'flow': [
   {
    'step': 'Define the row and the moment: one row per account per scoring month, features only from before that month',
    'code': 'select a.account_id, date_trunc(\'month\', m.month) as as_of,\n       sum(u.events) filter (where u.day < m.month) as usage_30d,\n       count(t.id) filter (where t.created_at < m.month) as tickets_30d,\n       max(b.failed_at) filter (where b.failed_at < m.month) as last_failure\nfrom accounts a cross join months m\nleft join usage_daily u on u.account_id = a.account_id\nleft join tickets t on t.account_id = a.account_id\nleft join billing b on b.account_id = a.account_id\ngroup by 1, 2;',
    'lang': 'sql',
   },
   {
    'step': 'Split by month, and by account, so neither the future nor the same account leaks across the boundary',
    'code': 'train = df[df.as_of < "2026-09-01"]\nvalid = df[df.as_of >= "2026-09-01"]\nassert not (set(train.account_id) & set(valid.account_id))',
    'lang': 'python',
   },
   {
    'step': 'A forest with three decisions made on purpose: leaf size, feature subset, and enough trees for a flat curve',
    'code': 'rf = RandomForestClassifier(n_estimators=400, max_features=0.3,\n                            min_samples_leaf=10, class_weight="balanced_subsample",\n                            oob_score=True, n_jobs=-1, random_state=42)\nrf.fit(train[F], train.label)\nprint(rf.oob_score_, roc_auc_score(valid.label, rf.predict_proba(valid[F])[:, 1]))\n# 0.781 0.793',
    'lang': 'python',
   },
   {
    'step': 'Rank by expected value rather than by probability, because the budget is finite and accounts differ in size',
    'code': 'valid["p"] = rf.predict_proba(valid[F])[:, 1]\nvalid["value_at_risk"] = valid.p * valid.mrr\nshortlist = valid.nlargest(2000, "value_at_risk")\n# 2,000 accounts, 31 percent of the month\'s churn risk, 4.4 percent of the base',
    'lang': 'python',
   },
   {
    'step': 'Explain each row with SHAP, so the agent who makes the call has a reason and the analyst can see a bad one',
    'code': 'import shap\nexplainer = shap.TreeExplainer(rf)\nsv = explainer.shap_values(shortlist[F])\ntop2 = pd.DataFrame(sv[:, :, 1], columns=F).abs().idxmax(axis=1)\n# usage_30d for 61 percent of the list, tickets_30d for 22 percent',
    'lang': 'python',
   },
   {
    'step': 'Monitor what breaks: the input distribution, the calibration by decile, and the share of the list that was already gone',
    'code': '# monthly: psi on the top ten features, predicted versus observed by decile,\n# and the share of the shortlist that cancelled before the call\n# a decile that predicts 0.31 and observes 0.11 is over predicting: retrain',
    'lang': 'bash',
   },
  ],
  'failures': [
   {
    'what': 'The first model was 0.96 AUC offline and the retention team ignored it within a month',
    'why': 'Two columns were computed after the outcome: a cancellation reason and a timestamp. Impurity importance put them near the top, which is the only warning the model gives, and nobody read it. The random split also let the model learn from later months.',
    'fix': 'Drop post outcome columns, compute every feature as of the scoring month, split by month, and add a feature builder that raises on a forbidden column. The honest AUC was 0.79, which was enough to act on.',
   },
   {
    'what': 'The list was full of accounts that had already cancelled',
    'why': 'The model was scored on the current month\'s table, which included accounts whose cancellation had already been recorded but whose features had not been refreshed. The ranking was correct and the action was pointless.',
    'fix': 'Score from a snapshot taken at the start of the month, filter to accounts active at that moment, and add a check that the share of the list already cancelled is under 2 percent before the list is published.',
   },
   {
    'what': 'The importance list pointed at a column nobody could act on',
    'why': 'The top feature by impurity importance was an internal account id, which is unique per row and therefore a perfect but useless split. Permutation importance ranked it near zero, but the report had been built from the default.',
    'fix': 'Report permutation importance with its spread, exclude id-like columns from the feature set by name, and review the top ten with the retention lead before the model ships. A feature nobody can act on is a feature that should not be in the report.',
   },
  ],
  'question': 'Your AUC is fine and the list is ignored. Which of the three failures above is that, and what would you change first: the features, the list, or the explanation?',
 },
 {
  'title': 'A pricing model under a latency budget',
  'context': 'A marketplace prices 20 million listing views a month and needs a per view adjustment in under 2ms, batched 20 at a time per page. The first model was a 1,000 tree forest on 200 features, which worked offline and cost 38ms per row. The second version is the same algorithm, shaped for the budget, and the story is about which levers actually bought latency.',
  'flow': [
   {
    'step': 'Measure the baseline the way the service calls it: single row and batched, on the same machine',
    'code': '# single row: 38.2ms, batched 20: 0.57ms per row\n# the per call overhead was most of the single row cost',
    'lang': 'python',
   },
   {
    'step': 'Trim the feature set with permutation importance, because 200 columns were 40 real signals and 160 correlated duplicates',
    'code': 'perm = permutation_importance(rf, X_valid, y_valid, n_repeats=5, scoring="r2")\nkeep = pd.Series(perm.importances_mean, index=X.columns).nlargest(40).index\n# 200 -> 40 columns, AUC unchanged to three decimals',
    'lang': 'python',
   },
   {
    'step': 'Reduce the trees to the plateau and raise the leaf size, and write down the accuracy cost',
    'code': 'rf2 = RandomForestClassifier(n_estimators=150, min_samples_leaf=10, max_features=0.3,\n                             n_jobs=-1, random_state=0).fit(X_train[keep], y_train)\n# 1,000 -> 150 trees, 0.9ms per row single, AUC 0.803 vs 0.806',
    'lang': 'python',
   },
   {
    'step': 'Serve it in the shape the page needs: one batched call per page, a warm model loaded at start up, and a feature fetch that is one multi get',
    'code': '@app.post("/price")\ndef price(rows: list[dict]):\n    X = pd.DataFrame(rows).reindex(columns=KEEP)\n    return {"adj": rf2.predict(X).round(2).tolist()}\n# 20 rows per call: 11ms total including the feature join',
    'lang': 'python',
   },
   {
    'step': 'Keep the old model behind a flag for a week, so a regression is visible without a rollback',
    'code': 'if user_id % 100 == 0:            # 1 percent shadow traffic\n    log_shadow(rf.predict(X_single), rf2.predict(X_batch))',
    'lang': 'python',
   },
   {
    'step': 'Report the three numbers that decided it: latency, accuracy and training time',
    'code': '# v1: 1,000 trees, 200 features, 38.2ms/row, AUC 0.806, 41 min to train\n# v2:   150 trees,  40 features,  0.9ms/row, AUC 0.803, 3.1 min to train',
    'lang': 'bash',
   },
  ],
  'failures': [
   {
    'what': 'The first version passed every offline test and timed out in production',
    'why': 'The evaluation called predict on the whole validation frame, which is fast per row, and the service called predict once per row inside a loop, which pays the per call overhead 20 times per page. The offline number and the production number were measuring different things.',
    'fix': 'Benchmark in the shape the service uses it, single and batched, and make the endpoint take a batch. The same model went from 760ms per page to 11ms with no model change at all.',
   },
   {
    'what': 'The trimmed model scored the same offline and worse on one segment in production',
    'why': 'Permutation importance was computed on the whole validation set, so a feature that only mattered for one category of listing was ranked low and dropped. The aggregate hid it, and the segment was 8 percent of traffic with a high value per view.',
    'fix': 'Compute importance per segment for the segments that matter, keep a feature if it is in the top ten for any of them, and evaluate the final model per segment rather than only in aggregate.',
   },
   {
    'what': 'Retraining took 41 minutes and blocked the nightly pipeline',
    'why': '1,000 unlimited depth trees on 200 features with no parallelism limit, run inside a job that also had to finish before the pricing file was published.',
    'fix': '150 trees, min_samples_leaf 10, n_jobs set to the core count, and a prebuilt feature matrix. Training dropped to 3 minutes, which removed the scheduling constraint entirely.',
   },
  ],
  'question': 'Which of the three levers, trees, features or leaf size, would you pull first for latency, and what would you measure before and after to know it worked?',
 },
]

PROJECTS = [
 {
  'title': 'A forest baseline with an honest importance report',
  'brief': 'Take a tabular dataset with a real target, build a single tree and a forest on the same split, then produce the importance report three ways and explain every disagreement. The deliverable is the comparison table and a paragraph, not a notebook.',
  'time': 'A weekend',
  'stack': 'Python, scikit-learn, pandas, shap, a public tabular dataset',
  'steps': [
   {
    'text': 'Split by time or by group before anything else, and write down which one and why.',
    'code': 'cutoff = df.event_date.quantile(0.8)\ntrain, valid = df[df.event_date <= cutoff], df[df.event_date > cutoff]\n# or GroupKFold by customer_id if there is no date',
    'lang': 'python',
   },
   {
    'text': 'Fit the single tree and the forest, and record AUC, fit time and prediction time per row.',
    'code': '# tree:   0.712 AUC, 0.4s, 0.001ms/row\n# forest: 0.806 AUC, 9.4s, 0.031ms/row',
    'lang': 'python',
   },
   {
    'text': 'Produce the three importance lists and find the disagreements.',
    'code': 'mdi = pd.Series(rf.feature_importances_, index=X.columns)\nperm = permutation_importance(rf, X_valid, y_valid, n_repeats=10, scoring="roc_auc")\nshap_vals = shap.TreeExplainer(rf).shap_values(X_valid.sample(500))\nreport = pd.DataFrame({"mdi": mdi, "perm": perm.importances_mean}).nlargest(10, "perm")',
    'lang': 'python',
   },
   {
    'text': 'Write the paragraph: which list you would show a business reader and why.',
    'code': '# "usage_30d leads on all three. customer_id ranks second on MDI and last on\n# permutation, because it is unique per row. ticket_length ranks first on MDI\n# and ninth on permutation, because it has 3,100 distinct values."',
    'lang': 'text',
   },
  ],
  'done': [
   'A split justified in one sentence, with the leak it prevents named',
   'Single tree versus forest on the same holdout, with fit and predict times',
   'Three importance lists and a specific explanation for each disagreement',
   'A stated recommendation for the report a business reader sees',
  ],
  'learn': 'That the forest\'s accuracy is the easy part, and that the importance list is the artefact people act on and therefore the one to get right.',
 },
 {
  'title': 'Break it, then guard it',
  'brief': 'Break a working forest four ways: add an id column, add a post outcome column, let it extrapolate a trend, and leave the threshold at 0.5 on an imbalanced target. Record the symptom and the guard for each.',
  'time': 'An evening',
  'stack': 'Python, scikit-learn, pytest',
  'steps': [
   {
    'text': 'Add an id and watch impurity importance jump.',
    'code': 'X["customer_id"] = ids\n# mdi: customer_id 0.121, second place; permutation: -0.0002',
    'lang': 'python',
   },
   {
    'text': 'Add a post outcome column and watch the holdout AUC go to 0.96.',
    'code': '# with refund_issued: AUC 0.961; without: 0.793\n# the guard: build_features raises on a forbidden column',
    'lang': 'python',
   },
   {
    'text': 'Feed the forest a trending series and watch the forecast flatten at the training maximum.',
    'code': 'print(y_train.max(), rf.predict([[max_features]]))   # 982000.0, 981400.0',
    'lang': 'python',
   },
   {
    'text': 'Turn each into a test, so the guard is code rather than a habit.',
    'code': 'import numpy as np\nimport pandas as pd\nimport pytest\nfrom sklearn.ensemble import RandomForestClassifier\n\ndef train(df, target="churn", id_cols=("customer_id",)):\n    forbidden = [c for c in df.columns if c in id_cols]\n    if forbidden:\n        raise ValueError(f"id column in features: {forbidden}")\n    X = df.drop(columns=[target])\n    return RandomForestClassifier(n_estimators=50, random_state=0).fit(X, df[target])\n\ndef test_id_columns_are_rejected():\n    df = pd.DataFrame({"customer_id": [1, 2], "x": [0.1, 0.2], "churn": [0, 1]})\n    with pytest.raises(ValueError):\n        train(df, id_cols=("customer_id",))\n\ndef test_training_ignores_the_target():\n    df = pd.DataFrame({"x": np.arange(20.0), "churn": [0, 1] * 10})\n    model = train(df, id_cols=())\n    assert model.n_features_in_ == 1',
    'lang': 'python',
   },
  ],
  'done': [
   'Four symptoms recorded with the number that moved',
   'Four guards, each covered by a test',
   'A note on which break a reviewer would catch and which only production would',
   'The honest score next to the leaked one',
  ],
  'learn': 'That a forest fails on the data around it rather than on its own maths, and that a guard function outlives a tuning session.',
 },
 {
  'title': 'Serve a forest inside a latency budget',
  'brief': 'Put a forest behind a small HTTP endpoint with a per row budget, measure single and batched calls, then pull the three levers in order and record what each one bought.',
  'time': 'An evening',
  'stack': 'Python, scikit-learn, FastAPI or Flask, a load test',
  'steps': [
   {
    'text': 'Measure the shipped model the way the service calls it.',
    'code': '# 1,000 trees, 200 features: 38.2ms single, 0.57ms per row batched over 20',
    'lang': 'python',
   },
   {
    'text': 'Trim features by permutation importance, then trees, then leaf size, measuring after each.',
    'code': '# features 200 -> 40: 0.57 -> 0.31 ms/row\n# trees 1,000 -> 150: 0.31 -> 0.11 ms/row\n# leaf 1 -> 10:       0.11 -> 0.09 ms/row, and a slightly smaller model',
    'lang': 'python',
   },
   {
    'text': 'Serve batched, load once, and keep the feature order enforced.',
    'code': 'X = pd.DataFrame(rows).reindex(columns=KEEP)      # order or error\nreturn {"pred": model.predict(X).tolist()}',
    'lang': 'python',
   },
   {
    'text': 'Load test and record p50 and p99 against the budget.',
    'code': 'hey -n 20000 -c 20 -m POST -d @batch20.json http://localhost:8000/price\n# p50 9.8ms, p99 21.4ms for 20 rows, budget 40ms',
    'lang': 'bash',
   },
  ],
  'done': [
   'A per lever breakdown of what each change bought',
   'The accuracy cost of the smaller model, as a number',
   'p50 and p99 against a stated budget',
   'The feature order enforced at request time',
  ],
  'learn': 'That a forest\'s serving cost is trees times depth times features, and that all three are decisions made at training time and discovered at load test time.',
 },
]

INTERVIEW_KINDS = [
 'fundamentals',
 'fundamentals',
 'fundamentals',
 'practical',
 'practical',
 'practical',
 'practical',
 'system design',
 'system design',
 'debugging',
]
