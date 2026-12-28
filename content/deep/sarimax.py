# -*- coding: utf-8 -*-
"""Deep page: SARIMAX."""

from diagrams import chain, steps

PAGE = {
 "title": "SARIMAX",
 "standfirst": "SARIMAX is the classical answer to a series with memory: today depends on yesterday, on the error you made yesterday, on the same month last year, and on anything else you can measure. It is three lines of statsmodels and a week of deciding what p, d and q should be. This page is about that week.",
 "what": {
  "plain": "SARIMAX is a state space model with four moving parts: autoregressive terms that use past values, differencing that removes trend and seasonality, moving average terms that use past errors, and exogenous regressors that bring in other series. You choose the orders, p d q for the short term and P D Q s for the seasonal part, fit it with maximum likelihood, and forecast with an interval. It is the model behind the airline passenger example every course uses, and it is still the right tool when a series is short, autocorrelated, and driven by something you can measure.",
  "picture": "A finance team forecasts monthly cash collected. The series has a yearly shape, a level that moves with a payment terms change, and a marketing spend column that leads collections by a month. Prophet would fit the shape and ignore the spend. SARIMAX fits an AR(1) on the differenced series, a seasonal MA term at lag 12, and a coefficient on marketing spend, and the coefficient is the part the finance lead actually argues about. The forecast interval widens with the horizon, and the residuals pass a Ljung-Box test, which is the only evidence that the model has used the memory it was given.",
  "aside": "The mental model: SARIMAX is a small, explainable model of how yesterday turns into today. It needs a series long enough to estimate its parameters, and it will not find interactions or nonlinearity for you. When the data is short and the structure is real, it beats a bigger model.",
 },
 "why": {
  "problem": "Many business series are not a smooth trend plus a repeating shape. They are autocorrelated: a bad week is followed by another bad week because a backlog built up, and a good month is followed by a worse one because demand was pulled forward. A model that ignores that structure leaves it in the residuals, and the forecast interval is then too narrow. SARIMAX exists to use that structure explicitly, with parameters you can read and defend.",
  "before": "Before SARIMAX there was ARIMA, which handles trend but not seasonality, and seasonal ARIMA, which handles both but no outside information. SARIMAX is the state space version that adds exogenous regressors and handles missing values, and statsmodels implements it with a Kalman filter, which is also why it can produce prediction intervals that account for parameter uncertainty. The older path was hand differencing and fitting ARMA on the result, which works until you need to invert the differencing to get a level forecast back, and that inversion is where people lose a factor of the seasonal period.",
  "aside": "In interviews this is the model that separates people who have read about ARIMA from people who have fitted one, because the questions are about order selection, stationarity tests and what a residual diagnostic is for.",
 },
 "concepts": [
  {"name": "The four parts: AR, I, MA and X",
   "body": "AR(p) says today depends on the last p values: an AR(1) with a coefficient of 0.6 means 60 percent of yesterday carries into today. I(d) says the series was differenced d times before modelling, which turns a trend into a level; the forecast is then integrated back. MA(q) says today depends on the last q forecast errors, which is how the model corrects a shock that it could not predict. The seasonal versions of all three repeat at lag s, which is 12 for monthly data with a yearly shape and 7 for daily data with a weekly one. X is the exogenous part: one coefficient per column, estimated jointly with the rest, which is what makes the model usable for a decision, because you can ask what happens to the forecast if marketing spend goes up. The sum of these is a model with few parameters and a readable structure, which is its advantage and its limit.",
   "code": r'''import pandas as pd
from statsmodels.tsa.statespace.sarimax import SARIMAX

df = pd.read_csv("monthly.csv", index_col="month", parse_dates=True).asfreq("MS")
y, X = df["collected"], df[["marketing_spend", "terms_change"]]

model = SARIMAX(y, exog=X, order=(1, 1, 1), seasonal_order=(0, 1, 1, 12),
                enforce_stationarity=True, enforce_invertibility=True)
res = model.fit(disp=False)
print(res.summary())
# ar.L1 0.4123, ma.L1 -0.8812, ma.S.L12 -0.5011
# marketing_spend 0.1834 (p 0.004)     <- the coefficient the finance lead reads
# terms_change 412.9 (p 0.000)

# the same model without the exogenous columns, for comparison
base = SARIMAX(y, order=(1, 1, 1), seasonal_order=(0, 1, 1, 12)).fit(disp=False)
print(base.aic, res.aic)      # 1841.2  1798.6''',
   "lang": "python"},
  {"name": "Stationarity, differencing and the d that matters",
   "body": "ARMA terms assume the series has a constant mean and variance, and most business series do not. Differencing removes a trend: d=1 models the change rather than the level, d=2 models the change of the change and is almost always wrong, because it doubles the variance and creates a moving average structure that was not there. Seasonal differencing at lag 12 removes a repeating yearly pattern. The tests are ADF, whose null is a unit root, so a small p value means differencing is not needed, and KPSS, whose null is stationarity, so the two disagree in the useful way. Over-differencing is the common error and it is invisible in a plot: the forecast looks fine and the intervals are too wide, and the seasonal MA terms take strange values. Test, difference once, and check that the differenced series looks like noise around zero rather than a series with a new pattern.",
   "code": r'''from statsmodels.tsa.stattools import adfuller, kpss

def report(series, name):
    a = adfuller(series, autolag="AIC")
    k = kpss(series, regression="c", nlags="auto")
    print(f"{name}: ADF p={a[0]:.4f} (small = stationary), "
          f"KPSS p={k[1]:.4f} (small = NOT stationary)")

report(y, "level")            # ADF p=0.81, KPSS p=0.02  -> difference
report(y.diff().dropna(), "d=1")     # ADF p=0.01, KPSS p=0.10 -> stationary
report(y.diff().diff().dropna(), "d=2")  # ADF p=0.00 but variance doubled

# seasonal differencing, decided separately from the trend
report(y.diff(12).dropna(), "D=1")   # removes the yearly shape
print(y.diff().std(), y.diff().diff().std())   # 41.2  78.9, the cost of d=2''',
   "lang": "python"},
  {"name": "Reading ACF and PACF to choose p and q",
   "body": "The autocorrelation function plots the correlation of the series with its own lags, and the partial autocorrelation plots the same thing with the intermediate lags removed. For an AR(p) process the ACF decays gradually and the PACF cuts off after p lags. For an MA(q) process it is the other way round: the ACF cuts off after q and the PACF decays. For a mixed process neither cuts cleanly, which is why nobody reads these plots as reliably as the textbooks suggest, and why the practical answer is a small grid scored by information criterion and a holdout rather than a confident reading. The seasonal versions of both plots are where the value is: a spike at lag 12 in the ACF after seasonal differencing means a seasonal MA term is needed, which is the (0,1,1,12) that the airline model made famous.",
   "code": r'''from statsmodels.graphics.tsaplots import plot_acf, plot_pacf
import matplotlib.pyplot as plt

fig, ax = plt.subplots(2, 2, figsize=(10, 6))
plot_acf(y.diff().dropna(), lags=36, ax=ax[0, 0])       # decay = AR, cut = MA
plot_pacf(y.diff().dropna(), lags=36, ax=ax[0, 1])
plot_acf(y.diff(12).dropna(), lags=36, ax=ax[1, 0])     # the spike at 12
plot_pacf(y.diff(12).dropna(), lags=36, ax=ax[1, 1])
plt.tight_layout()

# the grid that replaces the guess, scored on a holdout rather than in sample
import itertools
best = []
for p, q, P, Q in itertools.product(range(3), range(3), range(2), range(2)):
    try:
        m = SARIMAX(train, exog=X_train, order=(p, 1, q), seasonal_order=(P, 1, Q, 12))
        r = m.fit(disp=False)
        fc = r.get_forecast(steps=len(test), exog=X_test)
        mae = (fc.predicted_mean - test).abs().mean()
        best.append(((p, 1, q, P, 1, Q, 12), round(r.aic, 1), round(mae, 1)))
    except Exception:
        continue
print(sorted(best, key=lambda t: t[2])[:3])
# ((1,1,1,0,1,1,12), 1798.6, 61.4)
# ((1,1,0,0,1,1,12), 1801.2, 63.9)
# ((2,1,1,0,1,1,12), 1800.1, 64.2)''',
   "lang": "python"},
  {"name": "Seasonality: the seasonal orders and the period",
   "body": "The seasonal orders are the same three ideas at a longer lag. P is seasonal AR, D seasonal differencing, Q seasonal MA, and s is the period: 12 for monthly data with a yearly cycle, 4 for quarterly, 7 for daily with a weekly cycle. The airline model (0,1,1)(0,1,1,12) is the default starting point for monthly series with a yearly shape and it is remarkable how often it is close to the best you can do. The mistake that costs most is setting s to the wrong number: s=12 on weekly data treats a 12 week cycle as the season, and s=52 on weekly data needs years of history to estimate. The other is forgetting D, which leaves the seasonal pattern in the residuals, where it shows up as a Ljung-Box failure at lag 12 rather than as a bad forecast, because the short term terms absorb it for a few steps.",
   "code": r'''import pandas as pd

# the airline model, and its close relatives
air = SARIMAX(y, order=(0, 1, 1), seasonal_order=(0, 1, 1, 12),
              simple_differencing=False).fit(disp=False)
print(air.aic, air.mae)          # 1802.4, 12.9 on the fitted sample

# the period is a property of the calendar, not a tuning knob
PERIOD = {"D": 7, "W": 52, "MS": 12, "QS": 4}[pd.infer_freq(y.index)]

# a second seasonal harmonic, when one is not enough (retail: festival + summer)
m = SARIMAX(y, order=(1, 1, 1), seasonal_order=(1, 1, 1, 12)).fit(disp=False)
print(m.summary().tables[1])

# the check that seasonal structure is gone
from statsmodels.stats.diagnostic import acorr_ljungbox
print(acorr_ljungbox(m.resid, lags=[12, 24], return_df=True))
# lb_stat  lb_pvalue
# 14.2     0.29        <- no seasonal autocorrelation left
# 31.8     0.10''',
   "lang": "python"},
  {"name": "Exogenous regressors: the X, and what it costs",
   "body": "Exog is what makes SARIMAX useful beyond a univariate curve: a promotion flag, a price index, a temperature, a marketing spend. The coefficient is estimated jointly with the ARMA structure, so it is a partial effect given the model, not a causal estimate, and it is the part of the summary a business reader will argue about. Two practical rules. Every exogenous column must be present at forecast time, so an exog model is only as good as your plan for the future values, and statsmodels raises if the columns are missing rather than guessing. And the model assumes the effect is linear and constant over the whole history, which is false for a promotion that saturated or a price change that shifted behaviour, so the residual plot is where you check it. For a purely seasonal series with no drivers, skip exog entirely: it costs parameters you may not have data to estimate.",
   "code": r'''# fit with exog
res = SARIMAX(y_train, exog=X_train, order=(1, 1, 1),
              seasonal_order=(0, 1, 1, 12)).fit(disp=False)

# forecast needs the future exog, which is a business input, not a model output
fc = res.get_forecast(steps=12, exog=X_future)
pred = fc.predicted_mean
ci = fc.conf_int(alpha=0.05)

# the failure, stated
res.get_forecast(steps=12)
# ValueError: exog contains 0 columns, but the model was fit with 2

# the scenario question this model can actually answer
X_low = X_future.copy(); X_low["marketing_spend"] *= 0.8
low = res.get_forecast(steps=12, exog=X_low).predicted_mean
print(pred.sum().round(0), low.sum().round(0))   # 18420 17110''',
   "lang": "python"},
  {"name": "Diagnostics: what a fitted model has to pass",
   "body": "A SARIMAX fit gives you a summary full of numbers, and only a few of them matter. The residuals should look like white noise: no autocorrelation left, checked with Ljung-Box at several lags including the seasonal one, no obvious pattern in the plot, and roughly constant variance. The coefficients should be significant, which they often are not, and a model with three insignificant coefficients is a model with too many parameters. The information criteria, AIC and BIC, compare models on the same data and penalise parameters, which is the right way to choose between orders, but they say nothing about out of sample accuracy and they are only comparable on identical samples, so a differencing choice invalidates the comparison. Convergence warnings are not cosmetic: a model that did not converge has parameters you should not interpret.",
   "code": r'''from statsmodels.stats.diagnostic import acorr_ljungbox
import numpy as np

res = SARIMAX(y, order=(1, 1, 1), seasonal_order=(0, 1, 1, 12)).fit(disp=False)

# 1. no autocorrelation left, including the seasonal lag
print(acorr_ljungbox(res.resid, lags=[6, 12, 24], return_df=True))
#  lag  lb_stat  lb_pvalue
#    6    4.812      0.568
#   12   13.401      0.340
#   24   29.115      0.216     <- all above 0.05, nothing left

# 2. coefficients that earn their place
print(res.summary().tables[1])       # look at the P>|z| column
# ar.L1  0.41  0.09  4.62  0.000
# ma.S.L12 -0.50 0.10 -5.10 0.000

# 3. convergence, which statsmodels reports as a warning rather than an error
print(res.mle_retvals["converged"])  # True
# if False: simplify the orders, scale the exog, or raise maxiter

# 4. residual plots, which catch what the tests miss
res.plot_diagnostics(figsize=(10, 6))   # histogram, Q-Q, correlogram''',
   "lang": "python"},
  {"name": "Forecasting: intervals, dynamic prediction and refits",
   "body": "get_forecast returns the mean and an interval for each step ahead, and the interval widens because uncertainty compounds through the AR terms, which is the behaviour you want and the number the business should plan against. get_prediction is the other method and it does something different: it can give in sample one step ahead predictions, which are useful for a residual check, or dynamic predictions from an origin, which is what a backtest uses. Three practical points. The interval from SARIMAX includes parameter uncertainty, unlike a naive ARIMA plugin forecast, which is one reason to prefer it. Every refit re-estimates everything, so for a weekly job the cheap path is to refit on a schedule and use res.append or res.extend to add new observations between refits. And a forecast from a differenced model is a level forecast after integration, so a mistake in the differencing shows up as a level offset that never corrects itself.",
   "code": r'''import numpy as np
import pandas as pd

# a 12 month forecast with an interval
fc = res.get_forecast(steps=12, exog=X_future)
out = pd.DataFrame({"mean": fc.predicted_mean,
                    "lo": fc.conf_int().iloc[:, 0],
                    "hi": fc.conf_int().iloc[:, 1]})
print(out.head(3).round(1))
#            mean      lo      hi
# 2027-01  1482.1  1401.2  1563.0
# 2027-02  1398.4  1291.0  1505.8

# one step ahead in sample, for a residual check
one_step = res.get_prediction(start=y.index[24], dynamic=False)

# a genuine backtest: predict from an origin, walk forward, score
origins = y.index[-18::3]
errs = []
for o in origins:
    r = SARIMAX(y[:o], exog=X[:o], order=(1, 1, 1),
                seasonal_order=(0, 1, 1, 12)).fit(disp=False)
    p = r.get_forecast(steps=3, exog=X[o:o + 3]).predicted_mean
    errs.append((p.values - y[o:o + 3].values).__abs__().mean())
print(round(np.mean(errs), 1))     # 58.4 mean absolute error at 3 months''',
   "lang": "python"},
  {"name": "Production: convergence, scaling and when to use something else",
   "body": "SARIMAX is a maximum likelihood fit, so it can fail: too many parameters for the data, a seasonal period with too few cycles, an exog column with a huge scale next to a small series, or a series with zeros and a log transform that was applied carelessly. The fixes are boring and effective: fewer parameters, scale the exog, start from a simpler model and use its estimates, and set enforce_stationarity and enforce_invertibility to keep the optimiser in a sensible region. In production the model needs a gate like any other: refit on a schedule, backtest at the decision horizon, refuse to publish if the error is above a threshold, and monitor residuals as new data arrives. And know when to stop: a series with strong nonlinear drivers, hundreds of related series, or sub daily frequency is usually better served by a gradient boosted model with lag features, which scales and needs no per series fitting.",
   "code": r'''# the failures, and the fix for each
# 1. no convergence, 40 parameters on 36 observations
res = SARIMAX(y, order=(1, 1, 1), seasonal_order=(0, 1, 1, 12)).fit(disp=False)

# 2. scale the exog: a spend column in rupees next to a series in thousands
X["marketing_spend"] = X["marketing_spend"] / 1e5
X["terms_change"] = X["terms_change"].astype(float)

# 3. keep the optimiser honest
res = SARIMAX(y, exog=X, order=(1, 1, 1), seasonal_order=(0, 1, 1, 12),
              enforce_stationarity=True, enforce_invertibility=True,
              trend="n").fit(disp=False, maxiter=200)

# 4. a scheduled refit with a gate
mae = backtest(y, X, horizon=3)          # rolling origin, as above
if mae > 75:
    raise SystemExit(f"gate: mae {mae:.1f} above 75, keeping yesterday's forecast")
res.save("sarimax.pkl")                  # or store the orders and refit on load''',
   "lang": "python"},
 
  {'name': "Backtesting: a date split and a walk forward",
   'body': "A time series cannot be split at random, because the model would be trained on the future it is supposed to predict. The split is a date: everything before it is training, everything after is the test, and the only honest score comes from predicting forward from a point the model has not seen. A single split is one sample, so the number that matters comes from a walk forward backtest: train on everything up to a date, predict the next step, move the date by one, refit or update, and repeat. That produces a distribution of errors per horizon, which is what you report, and it is the only way to answer how the model behaves when the world moves. The cost is that it is slower than one fit, so the usual compromise is to refit monthly and update the filter daily. The mistake: a single 80/20 split on a seasonal series, where the test window happens to be the December peak and the model looks excellent or terrible for a reason that has nothing to do with its quality.",
   'code': "import numpy as np\nimport pandas as pd\nfrom statsmodels.tsa.statespace.sarimax import SARIMAX\n\n# monthly series, and the split is a date, never a shuffle\nrng = np.random.default_rng(7)\nidx = pd.date_range(\"2020-01-01\", periods=72, freq=\"MS\")\ny = pd.Series(100 + np.arange(72) * 1.5 + rng.normal(0, 3, 72), index=idx)\n\ntrain, test = y.iloc[:-12], y.iloc[-12:]\n\n# walk forward: refit as each month arrives, predict one step ahead\nerrors = []\nfor i in range(len(test)):\n    history = y.iloc[: len(train) + i]\n    fit = SARIMAX(history, order=(1, 1, 0), seasonal_order=(0, 0, 0, 12)).fit(disp=False)\n    forecast = float(fit.forecast(steps=1).iloc[0])\n    errors.append(float(test.iloc[i]) - forecast)\n\nprint(len(errors), round(float(np.mean(np.abs(errors))), 2))",
   'lang': "python"},
  {'name': "Baselines you must beat, and error metrics that survive zeros",
   'body': "The first model in any forecast review is the seasonal naive one: next month equals the same month last year. It is free, it is hard to beat on a stable seasonal series, and any model that loses to it is not ready. Add the plain naive and the drift line for a series with a trend, and report all three next to the model, because a 12 percent improvement over a bad baseline means nothing. The metric matters as much as the baseline. MAE is in units and reads well to a business; RMSE punishes large misses; MAPE is intuitive and undefined at a zero actual, which is exactly what a new product's first months look like. For a series that can be zero, use a symmetric or scaled error instead of MAPE. The mistake: reporting MAPE on a series with zeros by quietly dropping those rows, which removes the hardest cases from the score and makes the model look better the more it misses.",
   'code': "import numpy as np\nimport pandas as pd\n\n\ndef seasonal_naive(y: pd.Series, horizon: int, period: int = 12) -> np.ndarray:\n    last = y.iloc[-period:].to_numpy()\n    return np.resize(last, horizon)\n\n\ndef mae(actual, predicted) -> float:\n    return float(np.mean(np.abs(np.asarray(actual) - np.asarray(predicted))))\n\n\ndef mape(actual, predicted) -> float:\n    actual = np.asarray(actual, dtype=float)\n    if (actual == 0).any():\n        raise ValueError(\"MAPE is undefined when an actual is zero\")\n    predicted = np.asarray(predicted, dtype=float)\n    return float(np.mean(np.abs((actual - predicted) / actual)) * 100)\n\n\nhistory = pd.Series([100, 110, 120, 130, 140, 150, 160, 170, 180, 190, 200, 210])\nactual = [220, 232, 238]\n\nprint(seasonal_naive(history, 3).tolist())\nprint(round(mae(actual, [218, 230, 236]), 2), round(mape(actual, [218, 230, 236]), 2))\n\n# a model that cannot beat the seasonal naive on a backtest is not a model\n# you can defend in a review, whatever its AIC says",
   'lang': "python"},
  {'name': "Choosing orders with AIC, BIC and a search",
   'body': "AIC and BIC both reward fit and punish parameters, and the difference is how hard they punish: BIC charges more per parameter, so it tends to pick the smaller model and AIC tends to pick the better fitting one. In practice you fit a grid of small orders, sort by one of them, and then look at the diagnostics of the top few rather than trusting the winner. Keep the grid small, because a search over a large space finds a model that fits the noise in your particular sample and generalises worse. The seasonal orders are usually chosen from the period and the strength of the seasonal pattern, not from the search, and the differencing order comes from a unit root test rather than from AIC. The mistake: reporting the best AIC from a search over hundreds of combinations and calling it the model, when the winner's residuals are autocorrelated and a one parameter simpler model backtests better.",
   'code': "import numpy as np\nimport pandas as pd\nfrom statsmodels.tsa.statespace.sarimax import SARIMAX\n\nrng = np.random.default_rng(3)\nidx = pd.date_range(\"2018-01-01\", periods=96, freq=\"MS\")\ny = pd.Series(50 + np.arange(96) * 0.8 + rng.normal(0, 2, 96), index=idx)\n\nrows = []\nfor p in range(3):\n    for q in range(3):\n        fit = SARIMAX(y, order=(p, 1, q), seasonal_order=(0, 0, 0, 12),\n                      trend=\"n\").fit(disp=False)\n        rows.append((p, q, round(float(fit.aic), 2), round(float(fit.bic), 2)))\n\nby_aic = sorted(rows, key=lambda row: row[2])[0]\nby_bic = sorted(rows, key=lambda row: row[3])[0]\nprint(\"aic:\", by_aic, \"bic:\", by_bic)\n\n# BIC charges more per parameter, so it picks the smaller model.\n# A lower AIC is a candidate, not a decision: check the residuals first.",
   'lang': "python"},
  {'name': "Logs, Box-Cox and the bias of a back-transformed forecast",
   'body': "A series whose spread grows with its level is a candidate for a log transform, which stabilises the variance and turns a multiplicative seasonal pattern into an additive one. The transform has a consequence people miss: a forecast on the log scale is a forecast of the median, and exponentiating it gives a number that is systematically below the mean. The correction is half the residual variance, added before exponentiating, and it matters most when the model is noisy and the horizon is long. Box-Cox generalises the log with a fitted lambda, and the rule is that the same lambda used to transform must be used to invert, because a lambda of zero is the log and the arithmetic differs. The mistake: fitting on logs and reporting the exponentiated forecast as if it were unbiased, which understates every forecast and makes the intervals look optimistic in exactly the units the business cares about.",
   'code': "import numpy as np\nimport pandas as pd\n\ny = pd.Series([10, 12, 15, 19, 24, 30, 38], dtype=float)\n\n# a spread that grows with the level is the signal for a log\nlog_y = np.log(y)\nprint(round(float(log_y.diff().std()), 4), round(float(y.diff().std()), 2))\n\n# a forecast on the log scale is a forecast of the median, so exponentiating\n# it under-predicts the mean; half the residual variance is the correction\nsigma2 = float(log_y.diff().dropna().var())\npoint = float(np.exp(log_y.iloc[-1] + 0.1))     # 0.1 is the model's log step\ncorrected = point * float(np.exp(sigma2 / 2))\nprint(round(point, 3), round(corrected, 3))\n\n# Box-Cox generalises the log: fit a lambda, and invert with the same lambda\ndef boxcox_inverse(z: float, lam: float) -> float:\n    if lam == 0.0:\n        return float(np.exp(z))\n    return float((lam * z + 1.0) ** (1.0 / lam))\n\nprint(round(boxcox_inverse(2.0, 0.0), 3), round(boxcox_inverse(2.0, 0.5), 3))",
   'lang': "python"},
  {'name': "Unit roots: ADF, KPSS and overdifferencing",
   'body': "The d in ARIMA is the number of times the series is differenced, and the decision is a test rather than a habit. The augmented Dickey-Fuller test has a null of a unit root, so a low p-value is evidence for stationarity; the KPSS test has a null of stationarity, so a low p-value is evidence against it. They are complements, which is why a careful answer runs both: a series that fails to reject ADF and rejects KPSS needs differencing, and one that rejects both is trend stationary and needs a trend term instead. Differencing more than necessary is not harmless: it injects a moving average unit root, makes the model harder to fit, and widens every prediction interval. The mistake: differencing a seasonal series once more each time the residuals look wrong, which fixes the symptom and buries the real problem, a missing seasonal term or a level shift in the history.",
   'code': "import numpy as np\nimport pandas as pd\nfrom statsmodels.tsa.stattools import adfuller, kpss\n\nrng = np.random.default_rng(11)\nidx = pd.date_range(\"2015-01-01\", periods=120, freq=\"MS\")\ntrend = pd.Series(100 + np.arange(120) * 1.2 + rng.normal(0, 2, 120), index=idx)\n\nadf_p = float(adfuller(trend, autolag=\"AIC\")[1])\nkpss_p = float(kpss(trend, regression=\"c\", nlags=\"auto\")[1])\nprint(\"adf p:\", round(adf_p, 4), \"kpss p:\", round(kpss_p, 4))\n\n# the two tests have opposite nulls, which is why you run both:\n# ADF's null is a unit root, KPSS's null is stationarity\nd1 = trend.diff().dropna()\nprint(\"after one difference, adf p:\", round(float(adfuller(d1, autolag=\"AIC\")[1]), 4))\n\n# and the second difference is usually one too many: overdifferencing\n# injects a moving average unit root and widens every interval\nd2 = d1.diff().dropna()\nprint(\"after two differences, adf p:\", round(float(adfuller(d2, autolag=\"AIC\")[1]), 4))",
   'lang': "python"},
  {'name': "The state space form and the Kalman filter",
   'body': "SARIMAX is estimated as a linear state space model, and that is the fact behind most of its behaviour. The Kalman filter walks the series once, computing the likelihood of the data given the parameters, which is what the optimiser maximises; it also produces a filtered state at each step that uses only the past, and a smoothed state that uses the whole series. Two practical consequences follow. Missing observations are handled exactly, because a step with no observation updates nothing and the filter carries the state forward. And the model's forecast is a projection of the state, so an intervention such as a holiday effect is a term added to the observation equation rather than a patch applied afterwards. The mistake: treating the fit as a black box and re-fitting on a filled series, which throws away the one mechanism that handles gaps correctly and adds an invented value to the likelihood.",
   'code': "import numpy as np\nimport pandas as pd\nfrom statsmodels.tsa.statespace.sarimax import SARIMAX\n\nrng = np.random.default_rng(5)\nidx = pd.date_range(\"2021-01-01\", periods=48, freq=\"MS\")\ny = pd.Series(np.linspace(10, 30, 48) + rng.normal(0, 1, 48), index=idx)\n\n# a SARIMAX model is a linear state space model: the Kalman filter computes\n# the likelihood the fit maximises, and the same filter handles gaps\nfit = SARIMAX(y, order=(1, 1, 1), seasonal_order=(0, 0, 0, 12)).fit(disp=False)\n\nprint(fit.states.shape)      # (state dimension, observations)\nprint(round(float(fit.llf), 2))\n\n# filtering uses the past only; smoothing uses every observation\nprint(fit.filtered_states.shape == fit.smoothed_states.shape)\nprint(round(float(fit.smoothed_states[0, -1]), 3))",
   'lang': "python"},
  {'name': "Missing values, irregular timestamps and resampling",
   'body': "Two data problems account for most failed forecasts, and neither is a modelling problem. The first is a gap: a day or a month the pipeline missed, which SARIMAX accepts as NaN and the Kalman filter handles properly. Filling it first is the common instinct and the wrong one, because a forward fill flattens the series, understates the variance, and makes the model confident about a period it never saw. The second is an irregular index: events that arrive when they arrive, with two on one day and none the next, which a model with a fixed period cannot use until it is resampled. Resampling is a decision about meaning, so it has to be explicit: a sum for counts, a mean for rates, the last value for a level, and a reindex with zero for days that genuinely had no activity. The mistake: resampling by taking the mean of a count and then modelling a rate that nobody asked for, so the forecast is in the wrong units and every downstream total is wrong.",
   'code': "import numpy as np\nimport pandas as pd\nfrom statsmodels.tsa.statespace.sarimax import SARIMAX\n\nidx = pd.date_range(\"2024-01-01\", periods=24, freq=\"D\")\ny = pd.Series(np.arange(24, dtype=float), index=idx)\ny.iloc[5] = np.nan          # a day the pipeline missed\n\n# SARIMAX accepts NaN as a missing observation, which the Kalman filter\n# handles without inventing a value\nfit = SARIMAX(y, order=(1, 0, 0), seasonal_order=(0, 0, 0, 7)).fit(disp=False)\nprint([round(v, 2) for v in fit.forecast(steps=2).tolist()])\n\n# what not to do: fill it and then model the fill, which flattens the series\nfilled = y.ffill()\nprint(round(float(filled.diff().std()), 3), round(float(y.diff().std()), 3))\n\n# irregular timestamps: resample first, and say whether a bucket is a sum,\n# a mean or the last value\nirregular = pd.Series([1.0, 2.0, 3.0],\n                      index=pd.to_datetime([\"2024-01-01\", \"2024-01-03\", \"2024-01-10\"]))\nprint(irregular.resample(\"D\").sum().head(3).tolist())",
   'lang': "python"},
  {'name': "Prediction intervals, and whether they are calibrated",
   'body': "A point forecast without an interval hides the only thing a planner needs: how wrong it might be. SARIMAX produces an interval from the model's own variance, and it widens with the horizon, which is the shape you want. The interval is only as good as the model, though: it assumes the residuals are the noise the model says they are, so a series with a structural break or an unmodelled holiday produces intervals that are too narrow exactly where the error is largest. The check is empirical and cheap: on the backtest, count how often the truth fell inside the band, and compare that with the nominal level. An 80 percent interval that contains the truth 55 percent of the time is a promise the model cannot keep. The mistake: publishing a 95 percent band from a model whose backtest coverage was never measured, which reads as precision and behaves as a coin flip at the horizon that matters.",
   'code': "import numpy as np\nimport pandas as pd\nfrom statsmodels.tsa.statespace.sarimax import SARIMAX\n\nrng = np.random.default_rng(21)\nidx = pd.date_range(\"2019-01-01\", periods=72, freq=\"MS\")\ny = pd.Series(200 + np.arange(72) * 0.5 + rng.normal(0, 4, 72), index=idx)\n\nfit = SARIMAX(y, order=(1, 1, 1), seasonal_order=(0, 0, 0, 12)).fit(disp=False)\npred = fit.get_forecast(steps=6)\ninterval = pred.conf_int(alpha=0.05)\n\nwidths = (interval.iloc[:, 1] - interval.iloc[:, 0]).round(1).tolist()\nprint(widths)      # the band widens with the horizon, which is the point\n\n\n# calibration: on the backtest, count how often the truth fell inside\ndef coverage(actual, lower, upper) -> float:\n    inside = ((actual >= lower) & (actual <= upper)).sum()\n    return round(float(inside) / len(actual), 3)\n\n\nprint(coverage(np.array([1.0, 2.0, 3.0]), np.array([0.0, 1.0, 1.0]),\n               np.array([2.0, 3.0, 2.0])))",
   'lang': "python"},
  {'name': "Many series: per series, pooled, and reconciled",
   'body': "A real forecast problem is usually thousands of series, not one, and the choice is between a model per series, one model on the pooled data, or something between the two. A per series fit captures each series' own dynamics and needs enough history per series to estimate them; a pooled fit shares the shape across series and works when the histories are short or the series are similar, at the cost of blurring the ones that differ. The practical middle is a global model with per series features, which is what the machine learning libraries do and what a SARIMAX per series cannot. Whatever the choice, the totals have to reconcile: the sum of the forecasts of the parts should equal the forecast of the total that someone published, and if two models produced them it will not. The mistake: forecasting every SKU separately and then reporting a company total that is the sum of ten thousand independently fitted models, which is both expensive and inconsistent with the total anyone else is using.",
   'code': "import numpy as np\nimport pandas as pd\nfrom statsmodels.tsa.statespace.sarimax import SARIMAX\n\nrng = np.random.default_rng(31)\nidx = pd.date_range(\"2022-01-01\", periods=36, freq=\"MS\")\npanel = pd.DataFrame(\n    {name: 100 + np.arange(36) * (i + 1) * 0.2 + rng.normal(0, 2, 36)\n     for i, name in enumerate([\"sku_a\", \"sku_b\", \"sku_c\"])},\n    index=idx,\n)\n\n# a few series: one model each, so a different shape gets a different order\nfits = {col: SARIMAX(panel[col], order=(1, 1, 0),\n                     seasonal_order=(0, 0, 0, 12)).fit(disp=False)\n        for col in panel.columns}\nprint(sorted(fits))\n\n# many series: pool them when they share a shape, and check the total\n# against the sum of the parts before anything is published\ntotal = panel.sum(axis=1)\nprint(round(float(total.iloc[-1]), 2), len(panel.columns))",
   'lang': "python"}
  ],
 "worked": [
  {"title": "The model that would not converge",
   "problem": "A monthly revenue series with 42 observations is fitted with order (2,1,2) and seasonal (1,1,1,12). Statsmodels prints a convergence warning, the run takes four minutes, and the coefficients change completely between two runs of the same script.",
   "steps": [
    {"text": "Count the parameters against the data before blaming the optimiser.",
     "code": r'''# (2,1,2)(1,1,1,12) = 2 AR + 2 MA + 1 seasonal AR + 1 seasonal MA + 1 variance
# 7 parameters plus 2 exog = 9, on 42 observations minus 13 lost to differencing = 29
# that is one parameter per 3 observations, which is not enough''',
     "lang": "python"},
    {"text": "Simplify to the smallest model that still passes the residual test, and check that it does.",
     "code": r'''res = SARIMAX(y, order=(1, 1, 1), seasonal_order=(0, 1, 1, 12)).fit(disp=False)
print(res.mle_retvals["converged"])     # True
print(acorr_ljungbox(res.resid, lags=[12], return_df=True).lb_pvalue.iloc[0])  # 0.41''',
     "lang": "python"},
    {"text": "Make the fit deterministic, so two runs give the same answer.",
     "code": r'''res = SARIMAX(y, order=(1, 1, 1), seasonal_order=(0, 1, 1, 12),
              enforce_stationarity=True, enforce_invertibility=True).fit(
    disp=False, maxiter=200, method="lbfgs")
# and record the orders, the seedless optimiser settings and the AIC in the run log''',
     "lang": "python"},
    {"text": "Score it on a holdout, because a converged model is not the same as a good one.",
     "code": r'''# (2,1,2)(1,1,1,12): no convergence, mae 74 on the last 6 months
# (1,1,1)(0,1,1,12):  converged,    mae 61 on the same 6 months
# fewer parameters, better forecast, and a run that finishes in 0.4 seconds''',
     "lang": "bash"}],
   "final": "A non converging fit traced to too many parameters for 42 observations, the simpler model that converged and forecast better, and a fit that gives the same answer twice."},
  {"title": "The forecast that drifted a level off",
   "problem": "A weekly order series is fitted with d=1 and D=1. The forecast starts close and then sits consistently 8 percent below the actuals for three months. The residuals pass the Ljung-Box test, so the model looks healthy.",
   "steps": [
    {"text": "Check whether the series needed seasonal differencing at all. Over differencing leaves a negative seasonal MA and a level bias after integration.",
     "code": r'''print(res.summary().tables[1])
# ma.S.L1 -0.91   <- a value near -1 is the signature of over differencing
from statsmodels.tsa.stattools import kpss
print(kpss(y.diff(52).dropna())[1])    # 0.10, already stationary seasonally''',
     "lang": "python"},
    {"text": "Refit with D=0 and a seasonal AR term instead, and compare the integrated level forecast rather than the differenced one.",
     "code": r'''res2 = SARIMAX(y, order=(1, 1, 1), seasonal_order=(1, 0, 0, 52)).fit(disp=False)
print(res2.summary().tables[1])
# ar.S.L52 0.62    <- a real seasonal persistence, not a differencing artefact''',
     "lang": "python"},
    {"text": "Score both on the same 12 weeks, in the units the planner uses.",
     "code": r'''# d=1, D=1: mean error -41.2 units (biased low), mae 52.1
# d=1, D=0 with seasonal AR: mean error -2.8 units, mae 34.6''',
     "lang": "bash"},
    {"text": "Add the bias check to the pipeline, because a level offset is invisible in a percentage metric that is averaged.",
     "code": r'''bias = (pred - actual).mean()
assert abs(bias) < 0.05 * actual.mean(), f"level bias {bias:.1f} units"''',
     "lang": "python"}],
   "final": "A level offset traced to a seasonal difference that was not needed, a model with seasonal persistence instead, and a bias assertion that catches the next one."},
  {"title": "The forecast that ignored the promotion",
   "problem": "A weekly sales model includes a promotion flag as an exogenous regressor. The fit improves and the coefficient is significant. When the promotion calendar for next quarter is known and passed to the forecast, the forecast is identical to the no promotion case.",
   "steps": [
    {"text": "Check what was actually passed at forecast time. A column of zeros looks like a column, and the model will use it.",
     "code": r'''fc = res.get_forecast(steps=13, exog=X_future)
print(X_future.promo.mean(), X_train.promo.mean())
# 0.0    0.23      <- the future frame was created with zeros''',
     "lang": "python"},
    {"text": "Reproduce the size of the effect before trusting the fix.",
     "code": r'''print(res.summary().tables[1])
# promo 214.8 (p 0.001)
# a promotion week should be about 215 units above the base, times 0.23 of weeks''',
     "lang": "python"},
    {"text": "Build the future exog from the plan, and make the pipeline refuse a frame whose exog has the wrong shape or all zeros for a column that is never zero in history.",
     "code": r'''import pandas as pd

def future_exog(calendar: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    X = calendar[columns].astype(float)
    for c in columns:
        if X[c].abs().sum() == 0 and history[c].abs().sum() > 0:
            raise ValueError(f"exog {c} is all zero in the future frame")
    return X

X_future = future_exog(promo_calendar, ["promo", "marketing_spend"])
fc = res.get_forecast(steps=len(X_future), exog=X_future)''',
     "lang": "python"},
    {"text": "Score both versions on the promotion weeks of the last quarter, which is the only period that tests this.",
     "code": r'''# zeros in future exog: promo weeks mae 188
# real calendar:        promo weeks mae  74
# and the total forecast moved by 4.1 percent, which is the effect that was missing''',
     "lang": "bash"}],
   "final": "An exogenous model that was fed zeros, a guard that refuses an all zero future column, and a score on the weeks where the regressor actually varies."},
  {"title": "Intervals that were too tight to plan with",
   "problem": "A capacity plan uses the upper bound of a 95 percent interval as the peak. In four of the last six months the actual exceeded that bound. The model's residuals pass the autocorrelation test, so the intervals are not obviously wrong.",
   "steps": [
    {"text": "Check the residuals for the things Ljung-Box does not test: changing variance and a level shift.",
     "code": r'''res.plot_diagnostics(figsize=(10, 6))
# the Q-Q plot bends at both ends, and the residual variance in the last
# 12 months is 2.4x the first 24: the model assumes constant variance''',
     "lang": "python"},
    {"text": "Test whether the misses cluster, which is what a variance change produces.",
     "code": r'''import pandas as pd

out = pd.DataFrame({"y": y_test, "lo": ci.iloc[:, 0], "hi": ci.iloc[:, 1]})
out["miss"] = (out.y > out.hi) | (out.y < out.lo)
print(out.miss.sum(), out.miss.tail(6).tolist())
# 4 True, and all four are in the last six months''',
     "lang": "python"},
    {"text": "Model the variance instead of ignoring it: a log transform for a series whose level and spread move together.",
     "code": r'''import numpy as np

ly = np.log(y)
res = SARIMAX(ly, order=(1, 1, 1), seasonal_order=(0, 1, 1, 12)).fit(disp=False)
fc = res.get_forecast(steps=12)
mean = np.exp(fc.predicted_mean)
lo = np.exp(fc.conf_int().iloc[:, 0])
# the interval is now multiplicative: wider when the level is high, which is
# how the actual series behaves''',
     "lang": "python"},
    {"text": "Measure coverage on a rolling backtest, because that is the only number that answers the complaint.",
     "code": r'''cov_before, cov_after = 0.62, 0.93      # nominal 0.95
# and the plan switched to the 90 percent bound with a manual buffer, because
# a bound that is exceeded one month in six is not a planning input''',
     "lang": "bash"}],
   "final": "An interval that was too narrow because the variance changed, a log transform that made it proportional, and coverage measured on a backtest instead of assumed."},
 ],
 "mistakes": [
  {"title": "Choosing orders by in sample AIC alone",
   "wrong": r'''best = min(models, key=lambda m: m.aic)     # then ship it''',
   "right": r'''best = min(models, key=lambda m: backtest_mae(m, horizon=3))
print(best.aic, best.mae)                   # report both, decide on mae''',
   "why": "AIC rewards fit and penalises parameters, but it is computed on the sample the model was fitted to, so it prefers models that describe the past. On short series it will happily choose a model with six parameters that forecasts worse than the airline model. It is also not comparable across different differencing choices, because the samples differ. You find it as a model with a beautiful summary and a forecast that is beaten by a naive seasonal baseline. Use AIC to narrow the candidates, then choose on a rolling backtest at the decision horizon."},
  {"title": "Differencing twice for safety",
   "wrong": r'''order=(1, 2, 1)''',
   "right": r'''order=(1, 1, 1)     # d=1 unless a test says otherwise''',
   "why": "Each difference removes a trend and adds a moving average structure, and a second one doubles the variance and creates a negative MA term near -1. The forecast then looks plausible and the intervals are much wider than they should be, so the model is penalised in a way nobody can see. You find it as a seasonal or short term MA coefficient near -1, or as a forecast that is flatter than the history. Difference once, test with ADF and KPSS, and add seasonal differencing only when the seasonal ACF says so."},
  {"title": "Fitting with exog and forecasting without it",
   "wrong": r'''res = SARIMAX(y, exog=X, ...).fit()
fc = res.get_forecast(steps=12)''',
   "right": r'''fc = res.get_forecast(steps=12, exog=X_future)''',
   "why": "An exog model needs the regressors for every step it forecasts, and statsmodels raises rather than guessing, which is the good case. The bad case is passing a frame of zeros or the historical mean, which produces a forecast that silently assumes the promotion never happens again. You find it as a ValueError, or as a forecast identical to the model without the regressor. Build the future frame from a plan, assert that a column which varies in history is not constant in the future, and score on the weeks where the regressor varies."},
  {"title": "Ignoring a convergence warning",
   "wrong": r'''res = SARIMAX(y, order=(2, 1, 2), seasonal_order=(1, 1, 1, 12)).fit(disp=False)
print(res.summary())        # ConvergenceWarning scrolled past''',
   "right": r'''res = model.fit(disp=False, maxiter=200)
assert res.mle_retvals["converged"], "did not converge"''',
   "why": "A model that did not converge has parameters that are not at a maximum of the likelihood, so the coefficients, the AIC and the intervals are all unreliable, and two runs can disagree. The usual cause is more parameters than the data can support, or an exog column on a wildly different scale. You find it as a warning in a log nobody reads, or as coefficients that change between runs. Simplify the orders, scale the regressors, and make non convergence an error in the pipeline rather than a warning."},
  {"title": "Using SARIMAX for a thousand series with no refit discipline",
   "wrong": r'''for sku in skus:                       # 4,000 series, refit nightly
    SARIMAX(y[sku], order=(2, 1, 2), seasonal_order=(1, 1, 1, 52)).fit()''',
   "right": r'''# a global model with lag features, or a fixed airline model refit monthly
# with a gate, and per series fallback for the ones that fail''',
   "why": "SARIMAX is a per series maximum likelihood fit, so a thousand series is a thousand optimisations, each of which can fail, and a seasonal period of 52 on weekly data needs years of history to estimate. The nightly job runs for hours, some series silently fail, and nobody reads the ones that did. You find it as a pipeline that is always behind, or as a set of forecasts where the failures were filled with last month's value. Use a global model for scale, keep SARIMAX for the series that justify it, and gate every refit on a backtest."},
 ],
 "interview": [
  {"q": "What does each letter of SARIMAX mean?",
   "a": "Seasonal ARIMA with eXogenous regressors. AR is autoregressive: today depends on the last p values. I is integrated: the series was differenced d times, and the forecast is integrated back. MA is moving average: today depends on the last q errors. The seasonal bracket repeats each of those at lag s, so (P, D, Q, s). X is a set of exogenous columns with one coefficient each, estimated jointly. Statsmodels implements all of it in a state space form with a Kalman filter."},
  {"q": "How do you decide d, the number of differences?",
   "a": "With a test and a plot, not a habit. ADF tests the null of a unit root, so a small p value means the series is stationary and d can be 0. KPSS tests the opposite null, and the two together are more informative than either alone. Then difference once and look at the differenced series: it should hover around a constant mean with constant spread. A second difference is almost always wrong because it doubles the variance and creates an MA term near -1, which is the signature of over differencing."},
  {"q": "How do you pick p and q?",
   "a": "Read the ACF and PACF for a first guess: an AR process decays in the ACF and cuts off in the PACF, an MA process does the reverse, and a mixed process shows neither cleanly. Then fit a small grid and choose on a rolling backtest at the decision horizon, using AIC only to narrow the candidates. The seasonal lags matter as much as the short ones, and the airline model (0,1,1)(0,1,1,12) is a strong default for monthly data with a yearly shape."},
  {"q": "What is the seasonal period and what happens if it is wrong?",
   "a": "It is the number of observations in one seasonal cycle: 12 monthly, 4 quarterly, 7 daily with a weekly pattern, 52 weekly with a yearly one. Setting it wrong means the seasonal terms are fitted to a cycle that does not exist, so the residuals keep the real pattern and the forecast misses the peak. Setting 52 on weekly data also needs several years of history to estimate the seasonal terms at all, which is why short weekly series often do better with monthly aggregation."},
  {"q": "What do the exogenous regressors buy you, and what do they cost?",
   "a": "They let the model use a driver you can measure, such as marketing spend, a promotion flag or a temperature, and the coefficient is something a business reader can argue with. The cost is that every regressor must be known for the whole forecast horizon, so the model is only as good as the plan behind those values, and the effect is assumed linear and constant over the history. They also consume parameters, which matters on short series."},
  {"q": "How do you know a SARIMAX fit is any good?",
   "a": "Three checks. Residuals should show no autocorrelation at short and seasonal lags, which is Ljung-Box at several lags, and should look roughly normal with constant variance on the diagnostic plots. Coefficients should be significant, because a model with three insignificant parameters is over parameterised. And the fit should be converged, which statsmodels reports as a warning you have to turn into an error. None of that proves forecast accuracy, so the fourth check is a rolling backtest."},
  {"q": "What does the prediction interval include, and why does it widen?",
   "a": "In statsmodels the interval comes from the state space form, so it includes uncertainty in the parameters and in the future shocks, which is more honest than a plugin forecast that treats the parameters as known. It widens with the horizon because the AR terms propagate the shock variance forward and the parameter uncertainty compounds. On a differenced model the interval is on the integrated level, so it is wide by construction, which is correct rather than a bug."},
  {"q": "The model converges but the forecast is biased. What do you check?",
   "a": "Whether the differencing was right, because a level bias that never corrects is usually over differencing or a missing seasonal difference rather than a bad coefficient. Then whether a structural change happened inside the training window, which SARIMAX will average over rather than model. Then whether the residual mean is non zero, which is the simplest version of the same problem. A mean error check in the pipeline catches all three."},
  {"q": "When would you not use SARIMAX?",
   "a": "When there are hundreds or thousands of related series, because it is a per series maximum likelihood fit and the cost and the failure modes multiply. When the drivers are nonlinear or interacting, where a gradient boosted model with lag features does better. When the frequency is sub daily and the seasonal period is large. And when the series is too short to estimate the orders, where a simple seasonal naive or a Prophet model is a better bet."},
  {"q": "How would you run a SARIMAX model in production?",
   "a": "Fit on a schedule, gate the publish on a rolling backtest at the decision horizon, save the orders and the coefficients rather than a pickle if you need portability, and use append or extend to add observations between refits. Feed the exogenous columns from a real plan, assert that a column which varies in history is not constant in the future, monitor the error and the bias per horizon as actuals arrive, and keep a naive seasonal baseline in the comparison so a regression is obvious."},
 
  {'q': "How do you split a time series for validation?", 'a': "By date, never at random: train on the past, test on the future. A single split is one sample, so the number you report comes from a walk forward backtest that predicts one step, moves the window, and repeats, giving an error distribution per horizon. Refit monthly and update the filter daily if a full walk forward is too slow."},
  {'q': "What baseline would you insist on before accepting a forecast model?", 'a': "The seasonal naive, plus a plain naive and a drift line for a trending series, scored on the same backtest. A model that cannot beat next month equals the same month last year is not ready, and reporting the improvement over the baseline is the only way a reader can judge the result."},
  {'q': "AIC or BIC for order selection?", 'a': "Both reward fit and penalise parameters; BIC penalises more per parameter, so it picks smaller models and AIC picks better fitting ones. Fit a small grid, sort, then read the diagnostics of the top few. A large search wins by fitting the noise in your sample, and the differencing order should come from a unit root test rather than from either criterion."},
  {'q': "Why does a forecast from a log-transformed model come out low?", 'a': "Because a forecast on the log scale is a forecast of the median, and exponentiating it gives the median rather than the mean. The correction is to add half the residual variance before exponentiating. Without it every forecast is biased low, most visibly when the residuals are large and the horizon is long."},
  {'q': "How do you decide the d in ARIMA?", 'a': "With tests, not habit: ADF has a null of a unit root, KPSS has a null of stationarity, so run both. Fail to reject ADF and reject KPSS means difference once; reject both means the series is trend stationary and wants a trend term. Overdifferencing injects a moving average unit root and widens the intervals."},
  {'q': "Why does SARIMAX handle missing observations better than a filled series?", 'a': "Because it is a state space model estimated with the Kalman filter: a step with no observation simply updates nothing and the state carries forward, so the gap contributes no invented data to the likelihood. A forward fill flattens the series, understates the variance, and makes the model confident about a period it never saw."},
  {'q': "How do you check that a prediction interval is honest?", 'a': "Measure its coverage on the backtest: the share of actuals that fell inside the band should match the nominal level. An 80 percent interval that holds 55 percent of the time is miscalibrated, which usually means an unmodelled break, a missing holiday term, or residuals that are not the noise the model assumed."},
  {'q': "You have ten thousand SKUs to forecast. Per series or pooled?", 'a': "Per series when each has enough history and its own dynamics, pooled when histories are short and the shapes are shared, and a global model with per series features when both matter. Whatever you choose, reconcile: the sum of the parts should equal the published total, and two separately fitted models will not agree."},
  {'q': "Why is MAPE a poor choice for a new product line?", 'a': "Because it divides by the actual, and a new line has months at or near zero, which makes the metric undefined or enormous. Dropping those rows hides the hardest cases and flatters the model. Use MAE for units, RMSE if large misses matter more, or a scaled error that does not divide by the actual."}
  ],
 "practice": [
  {"task": "Take a public monthly series with a yearly shape, run ADF and KPSS, choose d and D, then fit three candidate models and choose one on a rolling backtest rather than on AIC.",
   "good": "The test output for the level, the first difference and the seasonal difference, three models with their AIC and their backtest MAE, and a recommendation that explains why the AIC winner was not chosen. A good answer includes the Ljung-Box p value for the chosen model at lag 12."},
  {"task": "Add an exogenous regressor to a model and prove it earns its place: coefficient, significance, and a backtest comparison against the same model without it.",
   "good": "The two summaries side by side, the backtest error for both, and a scenario forecast that changes when the regressor changes. A good answer says what the regressor needs at forecast time and what the pipeline does if it is missing."},
  {"task": "Break a fit on purpose: over difference a stationary series, ignore the convergence warning, and forecast without the exog. Record the symptom for each and the check that catches it.",
   "good": "Three symptoms, three checks, and one of them in code as an assertion. A good answer distinguishes a warning that statsmodels prints from an error the pipeline raises, and says which of the three a reviewer would catch."},
 ],
 "next": [
  ("statsmodels SARIMAX documentation", "https://www.statsmodels.org/stable/generated/statsmodels.tsa.statespace.sarimax.SARIMAX.html"),
  ("statsmodels time series analysis notes", "https://www.statsmodels.org/stable/tsa.html"),
  ("Hyndman and Athanasopoulos, ARIMA models", "https://otexts.com/fpp3/arima.html"),
  ("pmdarima, automatic order selection", "https://alkaline-ml.com/pmdarima/"),
 ],
}
COMPANY = [{
 "title": "Cash collection forecasting for a finance team",
 "context": "A services company with 6,000 invoices a month forecasts cash collected, monthly, for a 13 week cash plan. The series has a yearly shape from client billing cycles, a level shift after payment terms changed from 30 to 45 days, and a marketing spend column that the finance team already plans. The model is SARIMAX because the team wants a coefficient on the terms change, not just a curve, and because 60 months is too short for anything heavier.",
 "flow": [
  {"step": "Define the series from the ledger, at the frequency the decision uses, and check the calendar is complete",
   "code": r'''import pandas as pd

collected = (payments.set_index("paid_on").resample("MS").amount.sum()
             .reindex(pd.date_range(start, end, freq="MS"), fill_value=0))
# 60 months, no gaps, and a zero month is a real zero, not missing data''',
   "lang": "python"},
  {"step": "Test for stationarity and decide d and D once, then write the choice down with the test output",
   "code": r'''adfuller(collected)[1]          # 0.74  -> difference
adfuller(collected.diff().dropna())[1]    # 0.01  -> d=1
kpss(collected.diff(12).dropna())[1]      # 0.10  -> D=1 for the yearly shape''',
   "lang": "python"},
  {"step": "The exogenous columns are the two things the finance team already argues about: marketing spend, and a terms change dummy",
   "code": r'''import pandas as pd

X = pd.DataFrame({"marketing_spend": spend / 1e5,     # scaled to the series
                  "terms_45": (collected.index >= "2025-07-01").astype(float)})
res = SARIMAX(collected, exog=X, order=(1, 1, 1),
              seasonal_order=(0, 1, 1, 12)).fit(disp=False)
print(res.summary().tables[1])
# marketing_spend 0.183 (p 0.004), terms_45 412.9 (p 0.000)''',
   "lang": "python"},
  {"step": "Backtest on rolling origins at the decision horizon, which is 13 weeks, and publish the error in rupees",
   "code": r'''import pandas as pd

for origin in pd.date_range("2025-01-01", "2026-06-01", freq="3MS"):
    r = SARIMAX(collected[:origin], exog=X[:origin], order=(1, 1, 1),
                seasonal_order=(0, 1, 1, 12)).fit(disp=False)
    p = r.get_forecast(steps=3, exog=X[origin:origin + 3]).predicted_mean
    errs.append(abs(p.values - collected[origin:origin + 3].values).mean())
# mae 5.8 crore at 1 month, 9.4 at 3 months, against a monthly mean of 41 crore''',
   "lang": "python"},
  {"step": "The forecast is published as a range with the coefficients beside it, because the coefficient is what the meeting is about",
   "code": r'''import json

out = {"forecast": fc.predicted_mean.round(0).to_dict(),
       "interval": fc.conf_int().round(0).to_dict(),
       "coefficients": res.params.round(4).to_dict(),
       "backtest_mae": 9.4, "run": run_id}
json.dump(out, open(f"out/cash-{run_id}.json", "w"))''',
   "lang": "python"},
  {"step": "Monthly, compare against actuals and check the bias, because a level offset is the failure this model makes",
   "code": r'''bias = (pred - actual).mean()
# alert if |bias| > 4 percent of the monthly mean for two months
# and refit only when the backtest, not the last month, says to''',
   "lang": "bash"},
 ],
 "failures": [
  {"what": "The 13 week forecast was consistently 8 percent low for a quarter after the terms change",
   "why": "The terms change moved the collection lag by 15 days, which is a level shift of about a month of collections. It happened in the last 12 percent of the history, and the model fitted it as an ARMA shock rather than a change in level, so the forecast reverted to the old mean after a few steps.",
   "fix": "Add the change as an exogenous dummy with a known date, so the level shift is explicit and carries into the future, and check the residual mean for a level bias. The forecast moved by 7.4 percent, which was the missing effect."},
  {"what": "The model converged on 60 months and produced intervals so wide the plan ignored them",
   "why": "The series was differenced twice, once for trend and once for season, and the seasonal MA coefficient came out at -0.93, which is the signature of over differencing. The forecast itself looked reasonable, and the interval had absorbed the extra variance.",
   "fix": "Drop the seasonal difference, use a seasonal AR term instead, and check KPSS before differencing seasonally. The interval narrowed by about 40 percent and coverage on the backtest improved from 0.71 to 0.93."},
  {"what": "The monthly refit failed silently for three months and the plan used stale numbers",
   "why": "A new exog column was added with values in rupees per thousand, next to a series in crores. The optimiser did not converge, statsmodels printed a warning, the script exited zero, and the published file was never overwritten.",
   "fix": "Scale every exog column before fitting, turn non convergence into a non zero exit, and make the pipeline alert when the published artefact is older than the expected cadence. The gate now fails the run and the previous forecast stays up with a visible age."}],
 "question": "The forecast is 8 percent low and the coefficients look fine. What would you check first, and what would you add so the next level shift is caught in a week rather than a quarter?",
}, {
 "title": "Daily load forecasting for a facility",
 "context": "A facilities team forecasts electricity load one day ahead to decide how much capacity to contract. The series is hourly, has a strong daily shape and a weekly one, depends on temperature, and has a step change when a chiller was replaced. SARIMAX is used at hourly frequency with a 24 period, an exogenous temperature column, and a 7 day seasonal term, and the operational constraint is that the forecast must be ready by 6pm for the next day.",
 "flow": [
  {"step": "Aggregate to the frequency that matters and keep the calendar complete, including the daylight saving hour",
   "code": r'''load = meter.set_index("ts").kw.resample("h").mean().asfreq("h")
load = load.interpolate(limit=2)      # a two hour gap is fillable, a day is not''',
   "lang": "python"},
  {"step": "Daily seasonality at s=24 and weekly at s=168, which is two seasonal terms and a decision about history length",
   "code": r'''m = SARIMAX(load, exog=temp, order=(1, 1, 1),
            seasonal_order=(1, 1, 1, 24)).fit(disp=False)
# s=168 needs 3+ weeks of hourly data per seasonal cycle; 90 days is enough
# but the fit takes 40s, so the refit is nightly, not per request''',
   "lang": "python"},
  {"step": "Temperature is the regressor that carries most of the value, and it must come from a weather forecast at predict time",
   "code": r'''X_next = weather_forecast(next_day_hours)[["temp_c", "cooling_degree"]]
fc = res.get_forecast(steps=24, exog=X_next)
# the weather forecast is itself uncertain, which the SARIMAX interval ignores''',
   "lang": "python"},
  {"step": "Score against the operational metric: peak hour error, not average error",
   "code": r'''peak_err = (pred.max() - actual.max()).__abs__()
mean_err = (pred - actual).__abs__().mean()
# contract capacity on the peak, so peak error is the one that costs money
# mean error 41kW, peak error 96kW on a 2.1MW peak''',
   "lang": "python"},
  {"step": "Refit nightly after the day closes, and keep a naive baseline so a bad night is visible",
   "code": r'''# baseline: same hour last week (seasonal naive), mae 88kW
# model: mae 41kW, peak error 96kW
# if the model is worse than the baseline for two nights, alert''',
   "lang": "bash"},
  {"step": "Feed the chiller replacement in as a regressor rather than letting the model average it away",
   "code": r'''X["chiller_new"] = (load.index >= "2026-02-14").astype(float)
# the coefficient is the load drop, and it is the number the facilities team
# used to justify the replacement''',
   "lang": "python"},
 ],
 "failures": [
  {"what": "The forecast was excellent in summer and 20 percent high all winter",
   "why": "Temperature was in the model, but the cooling degree column was the only transformation. In winter the relationship between load and temperature reverses, because heating takes over, and a single linear coefficient cannot express both. The model averaged the two and fitted neither.",
   "fix": "Add a heating degree column as well, or a spline on temperature with two knots, and check the residual plot against temperature rather than against time. The winter error dropped from 20 percent to 6 percent."},
  {"what": "The 6pm deadline was missed on the nights the refit ran long",
   "why": "The nightly refit at s=24 on 90 days of hourly data took 40 seconds on a good night and over four minutes when the optimiser struggled, and the job was scheduled with no margin before the deadline.",
   "fix": "Refit earlier in the afternoon on the previous day's data, keep the fitted result on disk, and predict in the evening from the saved model with the new weather forecast. The deadline stopped being a risk because prediction became a sub second operation."},
  {"what": "The model did not react to the chiller replacement for three weeks",
   "why": "The replacement cut baseline load by about 6 percent, which the model read as a run of unusually low residuals. With a 24 hour seasonal term and a differencing order, the effect was absorbed into the moving average and the forecast stayed high.",
   "fix": "Add the date as a regressor with a known start, which makes the level change explicit and lets the facilities team read the saved load as a coefficient. It also gave the retrofit a measured saving, which was not the original goal."}],
 "question": "Peak error costs money and mean error does not. How does that change the metric you optimise, the model you choose, and the way you present the forecast?",
}]

PROJECTS = [
 {"title": "A SARIMAX baseline with an honest backtest",
 "brief": "Forecast a public monthly series with a seasonal shape, choose the orders with tests and a backtest rather than a guess, and write the one page that says what the model is, what it scores, and what it cannot do.",
 "time": "A weekend",
 "stack": "Python, statsmodels, pandas, matplotlib, a public dataset with 5 or more years of monthly data",
 "steps": [
  {"text": "Plot the series, run ADF and KPSS on the level and the differences, and write down d and D with the test output.",
   "code": r'''print(adfuller(y)[1], kpss(y)[1])              # 0.74, 0.02 -> difference
print(adfuller(y.diff().dropna())[1])          # 0.01 -> d=1
print(kpss(y.diff(12).dropna())[1])            # 0.10 -> D=1''',
   "lang": "python"},
  {"text": "Fit the airline model and two variants, then compare them on AIC and on a rolling backtest.",
   "code": r'''cands = [(0,1,1,0,1,1), (1,1,1,0,1,1), (1,1,0,1,1,0)]
for p,d,q,P,D,Q in cands:
    r = SARIMAX(train, order=(p,d,q), seasonal_order=(P,D,Q,12)).fit(disp=False)
    print((p,d,q,P,D,Q), round(r.aic,1), round(rolling_mae(r, horizon=3),1))''',
   "lang": "python"},
  {"text": "Run the diagnostics on the chosen model and keep the plots.",
   "code": r'''acorr_ljungbox(r.resid, lags=[6, 12, 24], return_df=True)
r.plot_diagnostics(figsize=(10, 6))''',
   "lang": "python"},
  {"text": "Forecast 12 months with an interval and state what the interval does not cover.",
   "code": r'''fc = r.get_forecast(steps=12)
print(fc.summary_frame(alpha=0.05).head())''',
   "lang": "python"}],
 "done": ["d and D justified with test output, not a default",
          "Three models compared on AIC and on backtest MAE, with a recommendation",
          "A Ljung-Box p value at lag 12 for the chosen model",
          "A one paragraph statement of what the interval does and does not include"],
 "learn": "That order selection is a small search scored out of sample, and that the diagnostics are what makes the result defensible."},
 {"title": "Add a regressor and prove it earns its place",
 "brief": "Take a series with a driver you can measure, fit with and without the regressor, and show the coefficient, the significance and the backtest improvement. Then break it by forecasting without the regressor and write the guard.",
 "time": "An evening",
 "stack": "Python, statsmodels, pandas",
 "steps": [
  {"text": "Fit both models on the same sample and compare AIC, backtest error and the residual autocorrelation.",
   "code": r'''base = SARIMAX(y, order=(1,1,1), seasonal_order=(0,1,1,12)).fit(disp=False)
withx = SARIMAX(y, exog=X, order=(1,1,1), seasonal_order=(0,1,1,12)).fit(disp=False)
print(base.aic, withx.aic, base.mae, withx.mae)''',
   "lang": "python"},
  {"text": "Read the coefficient and its p value, and say what a one unit change means in business terms.",
   "code": r'''print(withx.summary().tables[1])
# marketing_spend 0.1834  p 0.004  -> one lakh more spend, 183 more collected
# at a 1 month lag, which is the payment cycle''',
   "lang": "python"},
  {"text": "Break it: forecast with the wrong future frame, then write the guard.",
   "code": r'''withx.get_forecast(steps=12)          # ValueError: exog contains 0 columns
# guard: refuse an all zero future column that varies in history
assert not (X_future.promo.abs().sum() == 0 < X.promo.abs().sum())''',
   "lang": "python"},
  {"text": "Score on the subset of periods where the regressor actually varies.",
   "code": r'''# all weeks: mae 61.2 vs 64.8 (small)
# promo weeks only: mae 74.1 vs 188.3 (the regressor is the whole story)''',
   "lang": "bash"}],
 "done": ["Two fits on the same sample with a stated difference",
          "A coefficient explained in business units",
          "A demonstrated failure and a guard for it",
          "A score on the subset where the regressor matters"],
 "learn": "That an exogenous regressor is a claim about the future as well as the past, and that its value shows up in a subset rather than in the average."},
 {"title": "A refit job with a gate and a baseline",
 "brief": "Wrap a SARIMAX fit in a scheduled job that refits, backtests against a seasonal naive baseline, refuses to publish if the error is above a threshold, and writes the forecast, the coefficients and the metrics to disk.",
 "time": "Two evenings",
 "stack": "Python, statsmodels, a scheduler, a CSV or a small dashboard",
 "steps": [
  {"text": "Write the naive baseline first, because it is the number every model has to beat.",
   "code": r'''naive = y.shift(12)          # same month last year
print((naive - y).abs().mean())     # 78.4''',
   "lang": "python"},
  {"text": "Fit, backtest on rolling origins, and gate on the result.",
   "code": r'''r = SARIMAX(y, order=(0,1,1), seasonal_order=(0,1,1,12)).fit(disp=False)
mae = rolling_mae(r, horizon=3)
if mae > 78.4:
    raise SystemExit(f"gate: mae {mae:.1f} worse than the naive baseline")''',
   "lang": "python"},
  {"text": "Publish everything needed to audit the run later.",
   "code": r'''import json

json.dump({"run": run_id, "orders": [0,1,1,0,1,1,12], "mae": mae,
           "aic": r.aic, "coef": r.params.round(4).to_dict(),
           "forecast": fc.predicted_mean.round(1).to_dict()},
          open(f"out/{run_id}.json", "w"))''',
   "lang": "python"},
  {"text": "Prove the gate by making the model worse on purpose.",
   "code": r'''# order (0,2,1): mae 91.2 -> gate blocks, yesterday's forecast stays published''',
   "lang": "bash"}],
 "done": ["A naive baseline number that the model is measured against",
          "A gate that blocks a worse model and leaves the previous forecast in place",
          "A run artefact with orders, coefficients and metrics together",
          "A demonstrated blocked run"],
 "learn": "That a classical model in production is a scheduled job with a baseline and a gate, and that the baseline is what makes the gate meaningful."},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "practical", "practical", "practical",
 "debugging", "practical", "debugging", "system design", "system design",
]

DIAGRAMS = {"concept": {
 "The four parts: AR, I, MA and X": {
  "svg": chain([
   {"t": "Raw series", "s": "monthly collections with a trend and a yearly shape", "f": "fails here: fitting ARMA terms to a trending level gives a coefficient near 1 and a meaningless forecast"},
   {"t": "Difference", "s": "d=1 removes the trend, D=1 at lag 12 removes the year", "f": "fails here: a second difference doubles the variance and leaves an MA term near -1"},
   {"t": "AR and MA terms", "s": "today from the last p values and the last q errors", "f": "fails here: more terms than the data supports, and the optimiser never converges"},
   {"t": "Seasonal terms", "s": "the same three ideas repeated at lag s", "f": "fails here: the wrong s fits a cycle that does not exist and leaves the real one in the residuals"},
   {"t": "Exogenous columns", "s": "one coefficient each, for drivers you can measure", "f": "fails here: a regressor with no future values produces a forecast of the historical mean"},
   {"t": "Integrate back", "s": "the differenced forecast is cumulated to a level", "f": "fails here: over differencing shows up as a level offset that never corrects"},
  ]),
  "caption": "Six stages from a raw series to a level forecast, and the six ways the model goes wrong.",
  "steps": steps(
   ("Raw series", "is what the business sees, with a trend, a seasonal shape and shocks", "a value per period, on a complete calendar", "fitting ARMA terms to a trending level produces a coefficient close to 1, which reads as persistence and forecasts the last level forever"),
   ("Difference", "turns a level with a trend into a stationary series the ARMA terms can model", "a differenced series, one observation shorter per difference", "d=2 doubles the variance and manufactures a moving average structure, and the interval widens without anyone noticing why"),
   ("AR and MA terms", "capture the short term memory: persistence in the value and in the error", "p autoregressive and q moving average coefficients", "a (2,1,2) model on 40 observations has more parameters than the data can identify, and the fit returns a convergence warning with unstable coefficients"),
   ("Seasonal terms", "capture the same memory at the seasonal lag, which is where a yearly shape lives", "P, D and Q at lag s", "s=12 on weekly data models a 12 week cycle, the real yearly pattern stays in the residuals, and the forecast misses the season entirely"),
   ("Exogenous columns", "bring in a driver the business can measure and plan, with a coefficient that can be argued about", "one coefficient per column, plus a future value for every one of them", "a promotion flag passed as zeros for the future silently removes the promotion from the forecast, and the model reports nothing wrong"),
   ("Integrate back", "cumulates the differenced forecast into a level the business can use", "a level forecast with an interval that includes parameter uncertainty", "over differencing leaves a constant offset after integration, so the forecast is biased low or high for the whole horizon and every residual test still passes"),
  ),
 },
 "Diagnostics: what a fitted model has to pass": {
  "svg": chain([
   {"t": "Fit", "s": "maximum likelihood over the ARMA and exog parameters", "f": "fails here: a convergence warning is printed and the pipeline exits zero anyway"},
   {"t": "Residuals", "s": "what the model did not explain", "f": "fails here: autocorrelation left at lag 12 means the seasonality is wrong"},
   {"t": "Ljung-Box", "s": "tests whether the residuals are white noise at several lags", "f": "fails here: a p value under 0.05 at the seasonal lag is the usual failure and the usual fix"},
   {"t": "Coefficient tests", "s": "each parameter against zero, with a standard error", "f": "fails here: three insignificant coefficients mean the model is over parameterised"},
   {"t": "Backtest", "s": "rolling origins at the decision horizon, scored against a naive baseline", "f": "fails here: a model that passes every test and loses to same month last year"},
   {"t": "Publish", "s": "forecast, interval and coefficients, with the run recorded", "f": "fails here: a stale artefact stays up when the refit fails silently"},
  ]),
  "caption": "The loop a fitted model has to pass, and the six places where a healthy looking fit is not healthy.",
  "steps": steps(
   ("Fit", "estimates the parameters by maximising the likelihood through a Kalman filter", "coefficients, standard errors and a convergence flag", "statsmodels reports non convergence as a warning, so a script that ignores warnings publishes parameters that are not at a maximum and can change between runs"),
   ("Residuals", "hold the structure the model did not capture, which is the only direct evidence of what is missing", "one residual per observation, plus the state estimates", "residuals that still show a yearly shape mean the seasonal orders or the period are wrong, and the point forecast will be wrong in the same pattern"),
   ("Ljung-Box", "tests for autocorrelation at a set of lags, including the seasonal one", "a statistic and a p value per lag", "testing only at lag 6 misses exactly the seasonal structure that matters most, which is why lag 12 and 24 belong in the list"),
   ("Coefficient tests", "check that each parameter is distinguishable from zero", "a z statistic and a p value per coefficient", "a model with insignificant coefficients is spending data on parameters it cannot estimate, which shows up as unstable forecasts rather than as an error"),
   ("Backtest", "measures what the model does on data it has not seen, at the horizon the decision uses", "a mean absolute error per horizon, compared with a naive baseline", "a model can pass every diagnostic and still lose to the seasonal naive, and without the baseline in the report nobody notices"),
   ("Publish", "puts the forecast where the business reads it, with the evidence beside it", "a forecast, an interval, the coefficients and a run id", "a failed refit that exits zero leaves yesterday's file in place, and the plan silently uses a stale forecast until someone asks why the numbers have not moved"),
  ),
 },
}}

VIDEOS = {
 "The four parts: AR, I, MA and X": {
  "id": "HhvTlaN06AM", "title": "Time Series Talk : ARMA Model",
  "channel": "ritvikmath", "length": "7:11", "views": "215,057",
  "why": "Seven minutes that build the AR and MA terms from the idea of memory in a series, which is the mental model the rest of this page uses. The seasonal and exogenous parts are additive once these two make sense.",
 },
 "Stationarity, differencing and the d that matters": {
  "id": "Y2khrpVo6qI", "title": "Time Series ARIMA Models",
  "channel": "econometricsacademy", "length": "36:52", "views": "355,197",
  "why": "A lecture that goes through stationarity, differencing and the ARIMA orders with the plots on screen, which is the vocabulary you need before any code. Old and plain, and still the most watched treatment of the topic for a reason.",
 },
 "Reading ACF and PACF to choose p and q": {
  "id": "UPox0nn4IvE", "title": "Unit II: 6.1.11 ARMA and ARIMA",
  "channel": "WQU Data Science Module", "length": "16:19", "views": "777",
  "why": "A short course unit that walks the ACF and PACF patterns for AR, MA and mixed processes, which is exactly the reading skill this concept is about. Very small channel, and it is the clearest of the short ones on that specific step.",
 },
 "Seasonality: the seasonal orders and the period": {
  "id": "H6UEywvWpn0", "title": "Air Passenger Data Analysis | Time Series Forecasting | SARIMAX | Python",
  "channel": "Hackers Realm", "length": "42:27", "views": "2,607",
  "why": "The airline passenger series end to end in Python with SARIMAX, which is the canonical seasonal example and the one every textbook uses. Small channel, and it shows the seasonal orders being chosen rather than asserted.",
 },
 "Exogenous regressors: the X, and what it costs": {
  "id": "145fWLjmvVA", "title": "S ARIMA X |Seasonal Forecasting & Exogenous Features (Part 3)",
  "channel": "AlgoStalk", "length": "20:18", "views": "7,093",
  "why": "The only video here that puts a real exogenous column into a SARIMAX model and reads the coefficient, which is the part of the X that matters. Small channel, and it is part three of a series, so the first two give the seasonal background.",
 },
 "Diagnostics: what a fitted model has to pass": {
  "id": "zn4kXjvlDTU", "title": "Step-by-Step Tutorial: Building ARIMA Models for Time Series Forecasting",
  "channel": "Spectral Forge Labs", "length": "29:11", "views": "1,964",
  "why": "A build that goes from the plots to the fit to the residual checks, which is the loop this concept describes. Small channel, and the pacing is slow enough to follow the diagnostics rather than skip them.",
 },
 "Forecasting: intervals, dynamic prediction and refits": {
  "id": "aUX9o3vfZxc", "title": "ATSA25 Lecture 4 - Forecasting with ARIMA models",
  "channel": "SAFS Time Series", "length": "1:26:56", "views": "199",
  "why": "A university lecture on forecasting with ARIMA, including the prediction intervals and what they contain, which is the part most tutorials leave out. Under two hundred views and an hour and a half long, so treat it as a reference rather than a watch.",
 },
 "Production: convergence, scaling and when to use something else": {
  "id": "RMzdDVA7cnM", "title": "Python Data Science Project 1 | Time Series Forecasting Theory in Python | AR, MA, ARMA, ARIMA",
  "channel": "Abhishek Agarrwal", "length": "58:27", "views": "31,401",
  "why": "A full project from data to a fitted and used model, which is the closest thing here to the shape of a production job. Long, and the theory section at the start is the part to keep if you skip the rest.",
 },
}
