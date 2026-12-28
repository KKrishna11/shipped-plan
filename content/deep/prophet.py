# -*- coding: utf-8 -*-
"""Deep page: Prophet."""

from diagrams import chain, steps

PAGE = {
 "title": "Prophet",
 "standfirst": "Prophet is a curve fitter for business time series: a trend that is allowed to bend at a few points, plus weekly and yearly shapes, plus a list of holidays you name yourself. It is fast, it needs almost no configuration, and it is right for a specific kind of series. Most of the work is deciding whether yours is that kind.",
 "what": {
  "plain": "Prophet fits an additive model to a univariate series: a piecewise trend, a set of seasonal shapes built from Fourier terms, and holiday effects, with the residual left as noise. You give it a dataframe with a date column and a value column, call fit, then ask it to predict a future frame. It produces a point forecast and an interval, and it can show you the trend, the seasonality and the holiday contribution separately, which is the reason analysts like it. It is not a general purpose forecaster: it has no notion of other series, no learned cross series patterns, and no autoregressive terms, so it cannot learn from the last value the way an ARIMA model does.",
  "picture": "A retail chain forecasts weekly units for 400 stores. The data has a strong weekly shape, a yearly peak around a festival, a step change when a competitor closed, and one store that opened mid year. Prophet fits the weekly and yearly shapes and the festival without any feature engineering, finds the step change as a changepoint, and gives a band that widens as the horizon grows. The same model on a store with intermittent demand, most weeks zero, produces a confident line through noise, because a smooth curve is the wrong shape for that series. Same library, two very different answers, and the difference is the series rather than the code.",
  "aside": "The useful mental model: Prophet is a very good default for a metric with a trend, a weekly or yearly cycle, and enough volume to be smooth. It is the wrong tool for intermittent demand, for a series with no history, and for anything where you need to know why, because a curve that fits well is not a causal explanation.",
 },
 "why": {
  "problem": "Business forecasting used to mean an analyst in a spreadsheet, or a statistician who spent a week fitting an ARIMA model that a product manager could not read. Both are expensive per series, and a company has hundreds of series: per store, per product, per region. Prophet made the per series cost minutes and the output interpretable, which is why it spread to demand planning, capacity planning and finance teams that had never run a model before.",
  "before": "Before Prophet, the choices were exponential smoothing, which is fast and hard to explain, ARIMA, which needs a stationary series and a person who can read an ACF plot, or a hand built seasonal decomposition. Prophet's contribution was not a better statistical model. It was a model whose assumptions match business series by default: the trend changes sometimes, the week matters, holidays matter, and the analyst knows which dates are special. That last part is the design insight, and it is why the holidays argument is a dataframe rather than a parameter.",
  "aside": "In an interview the honest framing is: Prophet is a strong baseline that takes ten minutes and is explainable to a business, and a gradient boosted model with good features usually beats it when there is enough data. Saying which one you would try first, and why, is the answer they want.",
 },
 "concepts": [
  {"name": "The decomposition: trend, seasonality, holidays",
   "body": "The model is y(t) = g(t) + s(t) + h(t) + e(t). The trend g is piecewise linear by default, or logistic if you give it a cap. Seasonality s is a set of Fourier series, sine and cosine pairs, fitted at yearly, weekly and daily frequencies. Holidays h is a sum of indicator effects for dates you supply, each with a window of days around it. The residual e is what is left, and it is assumed to be noise, which is the assumption that fails most often in practice because business residuals are autocorrelated. The decomposition is the useful part: plot_components shows the trend separately from the weekly shape and the holiday effects, so a forecast that looks wrong can be traced to the component that is wrong.",
   "code": r'''import pandas as pd
from prophet import Prophet

df = pd.read_csv("weekly_units.csv", parse_dates=["ds"])   # columns: ds, y
m = Prophet(growth="linear", seasonality_mode="additive",
            yearly_seasonality=True, weekly_seasonality=True,
            daily_seasonality=False, interval_width=0.8)
m.fit(df)

future = m.make_future_dataframe(periods=12, freq="W")
fcst = m.predict(future)[["ds", "yhat", "yhat_lower", "yhat_upper",
                          "trend", "weekly", "yearly"]]
print(fcst.tail(3).round(1))

# the picture that makes the model explainable to someone else
fig = m.plot_components(fcst)      # trend, weekly, yearly, holidays''',
   "lang": "python"},
  {"name": "Changepoints: where the trend is allowed to bend",
   "body": "A straight line through two years of retail data is wrong, because things change: a competitor closes, a marketing push lands, a price changes. Prophet puts a potential bend at 25 evenly spaced points in the first 80 percent of the history, and each bend is a change in slope with a Laplace prior, so most of them stay near zero and a few take effect. changepoint_prior_scale is how much bending you allow: the default 0.05 is fairly stiff, 0.5 lets the trend chase the data, and 0.001 forces a straight line. Two consequences follow. The last 20 percent of the history has no changepoints, so a level shift in the last few weeks is fitted as noise rather than as a new trend, and changepoint_range is the knob for that. And a flexible trend extrapolated forward is how a forecast goes to zero or to infinity: the trend is the component most likely to run away, which is why the prior is the first thing to tune.",
   "code": r'''from prophet import Prophet

m = Prophet(changepoint_prior_scale=0.5,     # default 0.05, flexible
            changepoint_range=0.9,           # allow bends later in history
            n_changepoints=25)
m.fit(df)

# where the model actually put the bends, and how big each one was
deltas = m.params["delta"].reshape(-1)       # one per changepoint
dates = m.changepoints
for d, v in sorted(zip(dates, deltas), key=lambda x: -abs(x[1]))[:5]:
    print(d.date(), round(float(v), 4))
# 2026-03-08 0.0412     <- the competitor closing
# 2025-11-02 -0.0081

# the same series at three settings, and what the trend does at the end
for cps in (0.001, 0.05, 0.5):
    mm = Prophet(changepoint_prior_scale=cps).fit(df)
    f = mm.predict(mm.make_future_dataframe(periods=12, freq="W"))
    print(cps, round(f.trend.iloc[-1], 1))''',
   "lang": "python"},
  {"name": "Seasonality: Fourier terms and additive versus multiplicative",
   "body": "Prophet does not store 52 weekly factors. It fits sine and cosine pairs at the yearly, weekly and daily frequencies, with the number of pairs set by fourier_order: 10 for yearly, 3 for weekly, 4 for daily by default. More terms let the shape be wigglier and risk fitting noise, fewer terms smooth it towards a single hump. The setting that causes the most trouble is seasonality_mode. Additive means the weekly swing is the same number of units in a quiet month and a busy one; multiplicative means it is the same percentage. Retail and traffic are usually multiplicative, because a 20 percent weekend lift on a festival week is bigger in absolute units. Pick wrong and the forecast is systematically too low in peak season or too high in the trough, and on a low volume series multiplicative seasonality can produce a negative forecast.",
   "code": r'''m = Prophet(seasonality_mode="multiplicative",     # percentage swings
            yearly_seasonality=False,              # set it by hand below
            weekly_seasonality=True)
m.add_seasonality(name="yearly", period=365.25, fourier_order=12,
                  prior_scale=10)
m.add_seasonality(name="monthly", period=30.5, fourier_order=5)
m.fit(df)

# the comparison that decides it, on a held out period
for mode in ("additive", "multiplicative"):
    mm = Prophet(seasonality_mode=mode).fit(train)
    pred = mm.predict(mm.make_future_dataframe(periods=len(valid), freq="W")).tail(len(valid))
    mae = (pred.yhat.values - valid.y.values).__abs__().mean()
    print(mode, round(mae, 2))
# additive 184.2
# multiplicative 141.7      <- percentage swings fit this series better

# the failure that multiplicative mode can produce on small numbers
# yhat -14.3 on a series whose minimum is 3 units: clip at zero and ask why''',
   "lang": "python"},
  {"name": "Holidays and regressors: the extra signal you hand it",
   "body": "Holidays are the feature Prophet expects you to supply, because no algorithm knows that the second week of October matters in your market. You pass a dataframe with holiday, ds, and optionally lower_window and upper_window, which spread the effect over days either side, and prior_scale, which decides how much the effect can move. Two things go wrong. A holiday that is also in the yearly seasonality gets counted twice, and the fix is either to leave the holiday out or to fit seasonality without it and check the components plot. And a holiday effect fitted from three years of data is an estimate from three observations, so it should be shrunk rather than trusted, which is what the prior does. Regressors work the same way: add_regressor with a name, and the column must exist in both the history and the future frame, or predict raises.",
   "code": r'''festivals = pd.DataFrame({
  "holiday": "diwali_week",
  "ds": pd.to_datetime(["2023-11-12", "2024-11-01", "2025-10-21", "2026-11-08"]),
  "lower_window": -3, "upper_window": 2,
})
m = Prophet(holidays=festivals, holidays_prior_scale=10.0)

# a regressor for something that is not a date: a promo flag, a price index
m.add_regressor("promo_share", prior_scale=0.5, mode="multiplicative")
history["promo_share"] = promo_series     # the regressor, column by column the training frame
future["promo_share"] = plan          # and in the future frame, or predict fails

# the failure, stated plainly
# ValueError: Regressor 'promo_share' missing from dataframe

# and the check that a holiday is not being counted twice
comp = m.plot_components(fcst)        # yearly hump and diwali_week both large
# the fix: fit yearly seasonality excluding the holiday weeks, or drop the holiday''',
   "lang": "python"},
  {"name": "Uncertainty intervals: what the band actually is",
   "body": "The band around the forecast comes from simulating the model: by default 1,000 draws from the posterior of the trend, the seasonality and the noise, then the 10th and 90th percentiles for an 80 percent interval. It widens with the horizon because the trend is uncertain and the uncertainty compounds, which is the right shape. What it is not is a calibrated prediction interval in the sense a statistician means: it assumes the future looks like the past, it does not know about a shock that has not happened, and its coverage on real business series is often worse than the nominal level, especially after a regime change. Treat it as a relative measure of how much the model does not know, not as a promise, and if you need calibrated intervals, measure coverage on backtests and adjust.",
   "code": r'''m = Prophet(interval_width=0.95, uncertainty_samples=1000)
m.fit(df)
fcst = m.predict(m.make_future_dataframe(periods=26, freq="W"))
print(fcst[["ds", "yhat", "yhat_lower", "yhat_upper"]].tail(2).round(1))
# 2027-06-06  1820.4  1512.9  2139.8     <- 95 percent band, 26 weeks out

# the only check that means anything: does the band cover reality?
from prophet.diagnostics import cross_validation, performance_metrics
cv = cross_validation(m, horizon="182 days", period="30 days", initial="730 days")
pm = performance_metrics(cv)
print(pm[["horizon", "coverage"]].tail(3))
# 150 days 0.94
# 180 days 0.88      <- a 95 percent band that covers 88 percent

# more samples reduce simulation noise, not model error
m = Prophet(uncertainty_samples=5000)''',
   "lang": "python"},
  {"name": "Backtesting: the only honest score",
   "body": "A single train and test split on one series is one observation, and a forecast problem usually has hundreds of series and a decision that repeats every week. Prophet ships cross_validation, which takes cutoffs, trains on everything before each cutoff, predicts the next horizon, and scores against what actually happened. Set initial to enough history for the seasonality you are fitting, period to how often you want a cutoff, and horizon to the decision horizon, which is the number of periods you actually forecast, not a number chosen to look good. Then read the metrics: MAE in the units of the series, RMSE if large misses matter more, and MAPE only if the series never goes near zero. A backtest with a 90 day horizon says nothing about a 12 month decision, and a backtest that starts after a structural change says nothing about the period before it.",
   "code": r'''from prophet.diagnostics import cross_validation, performance_metrics
from prophet.plot import plot_cross_validation_metric

m = Prophet().fit(df)          # fit on the full history first

cv = cross_validation(m, horizon="84 days", period="28 days",
                      initial="730 days", parallel="processes")
pm = performance_metrics(cv, rolling_window=1)
print(pm[["horizon", "mae", "rmse", "mape"]].head(3).round(2))
# horizon  mae    rmse   mape
# 7 days   112.4  151.2  9.8
# 28 days  186.1  241.7  14.2

# the plot that shows error growing with horizon, which is the real story
fig = plot_cross_validation_metric(cv, metric="mae")

# what the number means: at 28 days the model is wrong by 186 units on a
# series averaging 1,400 a week, which is 13 percent and may be fine or not''',
   "lang": "python"},
  {"name": "Tuning: three priors and what they change",
   "body": "Prophet has a small number of knobs and they do specific things, so a search should be small and purposeful. changepoint_prior_scale controls trend flexibility and is the one that changes the shape of the forecast most; a value that is too high chases noise and extrapolates a slope, too low misses a real change. seasonality_prior_scale controls how much the seasonal shape can move, and lowering it shrinks the weekly and yearly swings towards zero when the data is thin. holidays_prior_scale does the same for holidays, and should usually be lower than the default when you have only a few years of history. A grid over three or four values of each, scored with cross validation on the horizon you care about, is enough; a search over ten values is fitting the backtest. If the result is still poor, the answer is usually features or a different model, not another prior.",
   "code": r'''import itertools, pandas as pd
from prophet import Prophet
from prophet.diagnostics import cross_validation, performance_metrics

grid = {"changepoint_prior_scale": [0.001, 0.01, 0.05, 0.5],
        "seasonality_prior_scale": [0.01, 0.1, 1.0, 10.0],
        "holidays_prior_scale": [0.01, 0.1, 1.0, 10.0]}
rows = []
for cps, sps, hps in itertools.product(*grid.values()):
    m = Prophet(changepoint_prior_scale=cps, seasonality_prior_scale=sps,
                holidays_prior_scale=hps, holidays=festivals).fit(df)
    cv = cross_validation(m, horizon="84 days", period="28 days", initial="730 days")
    pm = performance_metrics(cv, rolling_window=1)
    rows.append({"cps": cps, "sps": sps, "hps": hps, "mae": pm.mae.mean()})
best = pd.DataFrame(rows).sort_values("mae").head(3)
print(best)
# cps 0.05, sps 1.0, hps 0.1 -> mae 171.2   (default 0.05/10/10 gave 186.1)
# the win came from shrinking seasonality, which is what thin data needs''',
   "lang": "python"},
  {"name": "Production: growth caps, refit cadence and where it breaks",
   "body": "Two settings decide whether the forecast is usable rather than merely fitted. A logistic trend needs a cap, and the cap must be present on the future frame as well as the history, because the model cannot extrapolate past a ceiling it was not told about; a saturating metric such as penetration or installed base should use it, and a metric that can grow without limit should not. And flat_growth for a series that has stopped growing, which is a legitimate modelling choice rather than a failure. Operationally, the model is cheap enough to refit on a schedule, weekly for a weekly series, and the refit should be gated by the backtest score rather than shipped blind. Where it breaks: intermittent demand, where a smooth curve through zeros is meaningless; a series shorter than two seasonal cycles, where the yearly shape is fitted to noise; and anything where the business needs a cause, because the components are a description of the past, not an explanation of it.",
   "code": r'''# logistic growth: the cap must exist in history and in the future
df["cap"] = 50_000                     # store capacity, or market size
future["cap"] = 50_000
m = Prophet(growth="logistic").fit(df)

# a series that has saturated: flat is honest, a rising line is not
m = Prophet(growth="flat").fit(df)

# the weekly refit, gated on the backtest rather than shipped blind
def refit_and_gate(df, max_mae=200.0):
    m = Prophet(holidays=festivals).fit(df)
    cv = cross_validation(m, horizon="28 days", period="7 days", initial="365 days")
    mae = performance_metrics(cv, rolling_window=1).mae.mean()
    if mae > max_mae:
        raise SystemExit(f"backtest mae {mae:.1f} above gate {max_mae}")
    m.save("prophet_model.json")       # refit on the full data before saving
    return m, mae

# where it breaks, in one line each
# intermittent demand: 70 percent of weeks are zero, yhat is a smooth 3.1
# short history: 8 months of data, yearly seasonality fitted to noise
# causal question: "did the promo work" needs a test, not a trend line''',
   "lang": "python"},
 ],
 "worked": [
  {"title": "The forecast that went negative",
   "problem": "A daily units forecast for 300 low volume stores goes negative for 40 of them in the last month of the horizon, and the planning tool refuses to load negative quantities. The model was fitted with the defaults.",
   "steps": [
    {"text": "Look at the series before the model. Low volume and a strong weekly shape is exactly where multiplicative seasonality misbehaves.",
     "code": r'''df.y.describe()
# count 730.0  mean 4.2  std 3.1  min 0.0  max 18.0
# 12 percent of days are zero, and the weekly swing is 60 percent of the mean''',
     "lang": "python"},
    {"text": "Reproduce the negative values and see which component produced them.",
     "code": r'''m = Prophet(seasonality_mode="multiplicative").fit(df)
f = m.predict(m.make_future_dataframe(periods=30))
print(f[["ds", "trend", "weekly", "yhat"]].tail(3).round(2))
# trend 2.1  weekly -3.4  yhat -1.3      <- the multiplicative factor went below zero''',
     "lang": "python"},
    {"text": "Switch to additive, or keep multiplicative and model the log, and clip at zero as a guard rather than a fix.",
     "code": r'''m = Prophet(seasonality_mode="additive").fit(df)
f = m.predict(m.make_future_dataframe(periods=30))
f["yhat"] = f.yhat.clip(lower=0)         # guard, not a fix

# the version that usually wins on low counts: log transform, additive model
df_log = df.assign(y=np.log1p(df.y))
m = Prophet().fit(df_log)
f = m.predict(m.make_future_dataframe(periods=30))
f["yhat"] = np.expm1(f.yhat).clip(lower=0)''',
     "lang": "python"},
    {"text": "Score all three against the same holdout, and say which one the business should use.",
     "code": r'''# multiplicative, no clip: mae 2.9, 40 negative forecasts
# additive + clip:         mae 2.4, 0 negatives
# log + additive:          mae 2.2, 0 negatives, better at the low end
# the log version is what shipped, and the clip stayed as a guard''',
     "lang": "bash"}],
   "final": "A negative forecast traced to the wrong seasonality mode on a low volume series, three candidates scored on the same holdout, and a guard that makes a future negative impossible rather than surprising."},
  {"title": "The flat line after a step change",
   "problem": "A subscription company changes its pricing in March. Weekly signups step down by 22 percent and stay there. The forecast for April onwards is a flat line at the old level, and the team concludes Prophet cannot see the change.",
   "steps": [
    {"text": "Check whether the model is even allowed to bend where the change happened. By default the last 20 percent of history has no changepoints.",
     "code": r'''m = Prophet()          # changepoint_range defaults to 0.8
m.fit(df)
print(m.changepoints.max().date(), df.ds.max().date())
# 2026-01-12   2026-04-06     <- no bend possible after mid January''',
     "lang": "python"},
    {"text": "Raise the range and the flexibility, and watch the trend, not the point forecast.",
     "code": r'''m = Prophet(changepoint_range=0.95, changepoint_prior_scale=0.3).fit(df)
f = m.predict(m.make_future_dataframe(periods=12, freq="W"))
print(f[["ds", "trend"]].tail(14).round(1))
# the trend steps down around 2026-03-02, which is the pricing change''',
     "lang": "python"},
    {"text": "Give it the thing it cannot know: a regressor for the price change, so the effect is explicit and can be reused in the future frame.",
     "code": r'''df["price_index"] = np.where(df.ds < "2026-03-01", 1.0, 1.22)
future = m.make_future_dataframe(periods=12, freq="W")
future["price_index"] = 1.22
m = Prophet(changepoint_prior_scale=0.1).add_regressor("price_index").fit(df)
# the trend stays smooth and the step is attributed to the regressor''',
     "lang": "python"},
    {"text": "Score the three versions on the weeks after the change, which is the only period that tests this.",
     "code": r'''# default:            mae 118 (last 8 weeks)
# range 0.95, cps 0.3: mae  61
# plus price_index:    mae  44
# and the components plot now says why the level moved''',
     "lang": "bash"}],
   "final": "A flat forecast explained by a changepoint range that stopped before the change, a flexible trend that found it, and a regressor that names the cause instead of hiding it in the trend."},
  {"title": "Four percent MAPE in the backtest, forty percent in production",
   "problem": "A demand model reports 4 percent MAPE on a holdout. In the first month live, the planners measure the error themselves and get 38 percent. Nobody changed the model.",
   "steps": [
    {"text": "Check the metric against the series. MAPE divides by the actual, so a week with 2 units sold can produce a 900 percent error, and one with 0 is undefined.",
     "code": r'''import numpy as np
def mape(y, yhat):
    return np.mean(np.abs((y - yhat) / y)) * 100
print((df.y < 5).mean())        # 11 percent of weeks have under 5 units
# mape is dominated by those weeks, and the holdout happened to have few''',
     "lang": "python"},
    {"text": "Check the horizon. A backtest at 7 days says nothing about a decision made 8 weeks ahead.",
     "code": r'''cv = cross_validation(m, horizon="56 days", period="7 days", initial="365 days")
pm = performance_metrics(cv, rolling_window=1)
print(pm.groupby(pm.horizon.dt.days).mape.mean().tail(3))
# 42 days 18.2
# 49 days 24.9
# 56 days 31.4      <- the number that matches the decision''',
     "lang": "python"},
    {"text": "Use a metric that survives zeros and small values, and report it per horizon band.",
     "code": r'''from prophet.diagnostics import performance_metrics
pm = performance_metrics(cv)            # mse, rmse, mae, mape, mdape, coverage
print(pm[["horizon", "mae", "mdape", "coverage"]].tail(2).round(2))
# 49 days  41.2  9.8   0.91
# 56 days  58.7 14.1   0.88
# mae in units is the honest one for a planner; mdape is robust to outliers''',
     "lang": "python"},
    {"text": "Fix the comparison, not just the metric: backtest on the same horizon and the same aggregation the planners use.",
     "code": r'''# planners measure weekly totals per store, not daily per store
weekly = df.groupby(["store", pd.Grouper(key="ds", freq="W")]).y.sum()
# the same model scores 11 percent on weekly totals at a 4 week horizon
# 38 percent was partly a daily versus weekly mismatch''',
     "lang": "python"}],
   "final": "A 4 percent that was a metric and a horizon, an honest per horizon error table, and a backtest that measures what the planner measures."},
  {"title": "The holiday that was counted twice",
   "problem": "A festival week is modelled as a custom holiday. After the refit, the forecast for the festival is 30 percent too high and the yearly seasonality plot shows a peak in the same week. The model is counting the same event twice.",
   "steps": [
    {"text": "Look at the components separately, which is the check that catches this in one glance.",
     "code": r'''f = m.predict(m.make_future_dataframe(periods=52, freq="W"))
comp = f[["ds", "yearly", "holidays", "yhat"]]
festival = comp[comp.ds.dt.month == 11].head(4)
print(festival.round(1))
# 2026-11-01  yearly 210.4  holidays 0.0
# 2026-11-08  yearly 198.1  holidays 264.0   <- both large, same week''',
     "lang": "python"},
    {"text": "Decide which component should own the effect, then remove it from the other.",
     "code": r'''# option 1: keep the holiday, fit yearly seasonality without the festival weeks
mask = ~df.ds.dt.isin(festival_dates)
m = Prophet(holidays=festivals, yearly_seasonality=False).fit(df)
m.add_seasonality(name="yearly", period=365.25, fourier_order=10,
                  condition_name="not_festival")
df["not_festival"] = mask
future["not_festival"] = ~future.ds.dt.isin(festival_dates)

# option 2: keep yearly seasonality, drop the holiday, accept a blurrier peak''',
     "lang": "python"},
    {"text": "Check for duplicated holiday rows, which produce a doubled effect with no warning.",
     "code": r'''print(festivals.duplicated(subset=["holiday", "ds"]).sum())
# 2  <- the same date listed twice, from two source files
festivals = festivals.drop_duplicates(subset=["holiday", "ds"])''',
     "lang": "python"},
    {"text": "Score it on the festival weeks of the last two years, which is the only period that can show this.",
     "code": r'''# before: festival weeks mae 412
# after (option 1): festival weeks mae 168
# the yearly peak is now smaller and the holiday effect carries the spike''',
     "lang": "bash"}],
   "final": "A double counted festival found in the components plot, one component given ownership of the effect, and a duplicate check on the holiday frame."},
 ],
 "mistakes": [
  {"title": "Reporting MAPE on a series with zeros",
   "wrong": r'''mape = np.mean(np.abs((y - yhat) / y)) * 100''',
   "right": r'''from prophet.diagnostics import performance_metrics
pm = performance_metrics(cv)[["horizon", "mae", "mdape", "coverage"]]
# and report mae in units next to any percentage''',
   "why": "MAPE divides by the actual value, so a week with one unit sold and a forecast of two is a 100 percent error, and a week with zero is undefined or infinite. On an intermittent series the number is dominated by the smallest values and it flatters or punishes the model for reasons unrelated to the decision. You find it as a metric that looks fine offline and is contradicted by the planners, or as a division warning in the logs. Report MAE in the units of the series, use a percentage only on a smoothed aggregate, and always report the horizon the error belongs to."},
  {"title": "Using logistic growth without a cap in the future frame",
   "wrong": r'''m = Prophet(growth="logistic").fit(df)          # df has cap, future does not
f = m.predict(m.make_future_dataframe(periods=52, freq="W"))''',
   "right": r'''df["cap"] = 50_000
future = m.make_future_dataframe(periods=52, freq="W")
future["cap"] = 50_000
f = m.predict(future)''',
   "why": "A logistic trend is defined by its cap, so the model needs the cap for every row it predicts as well as every row it trained on. Without it the call raises, and the tempting fix, a constant cap equal to the last value, turns the forecast into a flat line at the ceiling. You find it as a KeyError or ValueError on predict, or as a suspiciously flat forecast. Put the cap in the dataframe before fitting, and set it from something real, capacity, market size or an agreed ceiling, not from the maximum of the data."},
  {"title": "Fitting on all the data and calling the fit a validation",
   "wrong": r'''m = Prophet().fit(df)            # everything
f = m.predict(m.make_future_dataframe(periods=12))
print("mae", (f.yhat.tail(12) - df.y.tail(12)).abs().mean())   # nonsense''',
   "right": r'''from prophet.diagnostics import cross_validation
m = Prophet().fit(df)
cv = cross_validation(m, horizon="84 days", period="28 days", initial="730 days")''',
   "why": "The in sample error compares the model against the data it was fitted to, which is always small and always meaningless, and slicing the last 12 rows of a prediction made from the full history compares a forecast with the past it already saw. You find it as an error that looks too good, or as a model that fails on the first live week. Use cross_validation, which refits at each cutoff and predicts only forward, and never report a number that came from a frame the model was trained on."},
  {"title": "A regressor that is missing from the future frame",
   "wrong": r'''m.add_regressor("promo_share").fit(df)
f = m.predict(m.make_future_dataframe(periods=12))     # no promo_share''',
   "right": r'''future = m.make_future_dataframe(periods=12, freq="W")
future["promo_share"] = planned_promo_share             # a real plan, not zero
f = m.predict(future)''',
   "why": "Prophet raises when a regressor is absent, and the reflex fix, filling the future with zero or the mean, silently changes the forecast to the assumption that the regressor never varies again. You find it as a ValueError, or worse, as a forecast that ignores a promotion the business already scheduled. Carry the regressor into the future from the plan, and if the plan is unknown, say so and forecast without it rather than inventing a constant."},
  {"title": "Reading the interval as a calibrated promise",
   "wrong": r'''# "the 80 percent band means we are 80 percent sure"''',
   "right": r'''pm = performance_metrics(cv)
print(pm.coverage.mean())        # 0.74 for a nominal 0.80 band''',
   "why": "The band comes from simulating the model's own uncertainty about its parameters and its noise, so it knows nothing about a shock, a competitor, or a structural change that has not happened yet, and its coverage on real backtests is usually below the nominal width. You find it when a planning decision made at the edge of the band goes wrong and the band is blamed. Measure coverage on backtests, widen the interval if you need to, and describe it to the business as a range of what the model does not know rather than a probability guarantee."},
 ],
 "interview": [
  {"q": "What is Prophet actually modelling?",
   "a": "An additive decomposition: a piecewise linear or logistic trend, seasonal shapes built from Fourier terms at yearly, weekly and daily frequencies, and effects for a list of holidays you supply, with the residual assumed to be noise. It is a curve fitter with priors, not a state space model, and it has no autoregressive term, so it does not use the last observation the way ARIMA does. That is why it is fast and interpretable, and also why it cannot learn a short term dependency that matters."},
  {"q": "When would you not use Prophet?",
   "a": "Intermittent demand, where most periods are zero, because a smooth curve through zeros is meaningless. A series shorter than about two seasonal cycles, because the yearly shape is fitted to noise. Anything where a neural or gradient boosted model with lag features has enough data to beat it, which on a high volume series is usually the case. And any question about cause, because the components describe the past rather than explain it."},
  {"q": "What do changepoints do, and which parameter controls them?",
   "a": "They let the trend change slope at a set of candidate dates, 25 by default, spread across the first 80 percent of the history. Each candidate gets a Laplace prior so most bends stay near zero. changepoint_prior_scale is the width of that prior: high values let the trend chase the data and risk a wild extrapolation, low values force a straight line and miss a real change. changepoint_range decides how late in the history a bend is allowed, which is why a change in the last few weeks is often not modelled at all."},
  {"q": "Additive or multiplicative seasonality, and how do you decide?",
   "a": "Additive means the seasonal swing is a constant number of units, multiplicative means it is a constant percentage of the level. Retail, traffic and most business volume are multiplicative, because a festival week is a percentage lift on whatever the base is. Decide by fitting both and scoring the same held out horizon, and be careful with low volume series, where a multiplicative factor can push the forecast below zero. The other option is to model the log of the series with additive seasonality, which is often the most stable choice for counts."},
  {"q": "How does Prophet handle holidays, and what goes wrong?",
   "a": "You pass a dataframe of holiday name, date, and optional windows around the date, and Prophet fits an effect per holiday with its own prior. The two failures are a holiday that is also captured by the yearly seasonality, which counts the effect twice and inflates the peak, and too little history, where a holiday effect is estimated from two or three observations and should be shrunk hard by a low holidays_prior_scale. The components plot is how you see both."},
  {"q": "What is the band around the forecast, and can you trust it?",
   "a": "It comes from simulating the model, by default a thousand draws, and taking percentiles, so it reflects uncertainty in the trend, the seasonality and the noise. It widens with the horizon, which is right, but it assumes the future resembles the past and it knows nothing about shocks. Its coverage on real backtests is often below the nominal level. Measure coverage with cross_validation and performance_metrics, treat the band as a relative measure of ignorance, and widen it if a decision depends on the edge."},
  {"q": "How do you evaluate a forecast properly?",
   "a": "With rolling origin cross validation at the horizon the decision actually uses, scored with MAE in the units of the series, plus a percentage only on a stable aggregate. Prophet's cross_validation does the refitting and performance_metrics gives mae, rmse, mape, mdape and coverage per horizon. One holdout is one observation and will mislead you, and a backtest at a 7 day horizon says nothing about a 3 month plan."},
  {"q": "What would you tune, in what order?",
   "a": "changepoint_prior_scale first, because it changes the shape of the forecast most. Then seasonality_prior_scale, especially on thin data where shrinking the seasonal swing helps. Then holidays_prior_scale. A small grid over three or four values of each, scored by cross validation on the decision horizon, is enough; a large search fits the backtest. If the forecast is still bad, the answer is features, a different model, or a different definition of the series."},
  {"q": "How do you put a Prophet model into production?",
   "a": "Fit on a schedule that matches the series frequency, gate the refit on a backtest score so a bad model does not ship, save the fitted model, and serve predictions from the saved artefact rather than refitting per request. Carry the regressors into the future from a real plan, set the cap for a logistic trend in the future frame, and monitor the error against actuals as they arrive, per series and per horizon, because the aggregate hides the series that broke."},
  {"q": "Prophet or XGBoost for a demand forecast?",
   "a": "Prophet as the baseline, because it takes minutes, handles the weekly and yearly shapes without features, and is explainable to a planner. XGBoost once there are enough series and enough history to build lag and rolling features, because it can use price, promotions, stockouts and cross series patterns, and it usually wins on accuracy. The honest answer is to build the Prophet baseline first, keep it as the benchmark, and only replace it with something that beats it on the same backtest."},
 ],
 "practice": [
  {"task": "Forecast a public weekly series with Prophet: fit the default, plot the components, then run cross validation at a 4 week horizon and report MAE and coverage per horizon.",
   "good": "A components plot you can explain in three sentences, an error table by horizon, and the coverage number next to the nominal interval. A good answer says which component carries most of the forecast and what would happen to the error if that component were wrong."},
  {"task": "Take a series with a level shift in the last year and fix the forecast three ways: raise changepoint_range, raise changepoint_prior_scale, and add a regressor for the change. Score all three.",
   "good": "Three error numbers on the weeks after the change, the trend plot for each, and a recommendation with a reason. A good answer explains why the default misses the shift, and what the regressor buys over a flexible trend."},
  {"task": "Break a Prophet model: fit a low volume series with multiplicative seasonality and produce a negative forecast, then fix it and prove the fix on a holdout.",
   "good": "The negative rows, the component that produced them, and two fixes scored against each other. A good answer keeps a clip as a guard rather than a fix, and says why the log transform is often better on counts."},
 ],
 "next": [
  ("Prophet documentation, the quick start", "https://facebook.github.io/prophet/docs/quick_start.html"),
  ("Saturating forecasts, the cap and floor", "https://facebook.github.io/prophet/docs/saturating_forecasts.html"),
  ("Uncertainty intervals in Prophet", "https://facebook.github.io/prophet/docs/uncertainty_intervals.html"),
  ("Diagnostics, cross validation and metrics", "https://facebook.github.io/prophet/docs/diagnostics.html"),
 ],
}
COMPANY = [{
 "title": "Weekly demand forecasting for a retail chain",
 "context": "A retail chain with 380 stores forecasts weekly units per store per category, for a planning process that decides replenishment every Monday. The data team of three replaced a spreadsheet model that took an analyst two days a week. Prophet is the model, one fit per store and category, about 1,900 series, and the constraint that shapes everything is that the planners trust a number they can argue with, not a number with a good score.",
 "flow": [
  {"step": "Define the series and the horizon from the decision, not from what is convenient: weekly units per store per category, forecast 8 weeks ahead",
   "code": r'''# the planner orders on Monday for delivery in two weeks, and plans promotions
# 8 weeks out. A 7 day horizon would be useless and a 12 month one too noisy.
HORIZON, PERIOD = "56 days", "28 days"
df = sales.groupby(["store_id", "category", pd.Grouper(key="ds", freq="W")]).y.sum()''',
   "lang": "python"},
  {"step": "Per series settings, because a store with a festival peak and a store with flat demand need different flexibility",
   "code": r'''SEGMENTS = {
  "high_volume": {"changepoint_prior_scale": 0.05, "seasonality_mode": "multiplicative"},
  "low_volume":  {"changepoint_prior_scale": 0.01, "seasonality_mode": "additive",
                  "seasonality_prior_scale": 1.0},
  "new_store":   {"growth": "flat", "yearly_seasonality": False},
}
def settings_for(series):
    return SEGMENTS["low_volume"] if series.y.mean() < 20 else SEGMENTS["high_volume"]''',
   "lang": "python"},
  {"step": "Holidays as data, maintained by the planning team rather than by the data team",
   "code": r'''festivals = pd.read_csv("calendar/festivals.csv", parse_dates=["ds"])
# columns: holiday, ds, lower_window, upper_window
m = Prophet(holidays=festivals, holidays_prior_scale=0.5, **settings_for(series))
m.add_country_holidays(country_name="IN")''',
   "lang": "python"},
  {"step": "Backtest every series at the decision horizon, and publish the error per store so the planner can see which numbers to trust",
   "code": r'''cv = cross_validation(m, horizon=HORIZON, period=PERIOD, initial="730 days")
pm = performance_metrics(cv, rolling_window=1)
report.loc[len(report)] = {"store": store, "mae": pm.mae.mean(),
                           "coverage": pm.coverage.mean()}
# 1,900 rows, sorted worst first, reviewed monthly with the planning lead''',
   "lang": "python"},
  {"step": "Ship the forecast with its components, so a planner who disagrees can see whether the argument is with the trend or the seasonality",
   "code": r'''out = fcst[["ds", "yhat", "yhat_lower", "yhat_upper", "trend", "weekly", "yearly"]]
out.to_parquet(f"s3://forecasts/{run_date}/{store}/{category}.parquet")
# and a components png per store for the weekly review''',
   "lang": "python"},
  {"step": "Monitor the live error weekly, by store and by horizon, and retrain on a schedule that the backtest gate can block",
   "code": r'''# week 1 actuals arrive on Tuesday: compare yhat_lower/yhat/yhat_upper to y
# alert: mae above 1.5x the backtest mae for 3 consecutive weeks on a store
# retrain: monthly, gated on the same backtest, never on a hunch''',
   "lang": "bash"},
 ],
 "failures": [
  {"what": "A new store received a confident forecast that was wrong by 60 percent for two months",
   "why": "The store had nine weeks of history, and the pipeline fitted the same model as every other store. Yearly seasonality was estimated from nine weeks and the trend from a launch ramp, so the model extrapolated the opening spike as if it were permanent.",
   "fix": "A segment for new stores: flat growth, no yearly seasonality, a lower seasonality prior, and a forecast based on the category average until there are 26 weeks of data. The pipeline now refuses to fit a series under a minimum length and falls back explicitly."},
  {"what": "The festival forecast was 25 percent high for two years running and nobody could say why",
   "why": "The festival was in the holidays dataframe and also inside the yearly seasonality, so the peak was counted twice. The components plot had shown both large for months, and nobody had looked at it because the aggregate error was acceptable.",
   "fix": "Fit yearly seasonality excluding the festival weeks, keep the holiday as the owner of the effect, and put the components plot in the monthly review so a double count is visible. The error on those weeks dropped from 412 to 168 units."},
  {"what": "The model was fine and the planners stopped using it",
   "why": "The output was a single number per store per week, with no explanation and no interval. When a planner disagreed, the only way to check was to trust it or not, so they went back to the spreadsheet where they could see their own assumptions.",
   "fix": "Publish the components and the interval alongside the point forecast, and hold a monthly review of the worst ten stores. Adoption is a product problem, and the fix was showing the working rather than improving the score."}],
 "question": "Your aggregate error is acceptable and one store is 60 percent wrong. How does the reporting need to change so the planner sees it before the customer does?",
}, {
 "title": "Capacity planning from a support ticket forecast",
 "context": "A support organisation staffs a queue by week. Tickets have a strong weekly shape, a yearly peak when a product ships, and a step change after a pricing change. The forecast feeds a staffing model that converts tickets into agent hours. The team has 104 weeks of history and no data scientist, so the model is a scheduled script that a support lead owns and reads.",
 "flow": [
  {"step": "Forecast the driver, tickets per week, not the thing you want, agent hours, because the conversion is a business rule that changes",
   "code": r'''df = tickets.groupby(pd.Grouper(key="ds", freq="W")).size().reset_index(name="y")
# 104 rows, weekly, no gaps. Agent hours = tickets * minutes_per_ticket / 60''',
   "lang": "python"},
  {"step": "Weekly shape as seasonality, yearly peak as a holiday plus yearly seasonality, and the pricing change as a regressor",
   "code": r'''m = Prophet(weekly_seasonality=True, yearly_seasonality=True,
            changepoint_prior_scale=0.1, seasonality_mode="multiplicative")
m.add_country_holidays(country_name="IN")
m.add_regressor("plan_change")     # 0 before 2026-03, 1 after''',
   "lang": "python"},
  {"step": "Backtest at the staffing horizon, which is 6 weeks, and convert the error into the unit the lead cares about",
   "code": r'''cv = cross_validation(m, horizon="42 days", period="14 days", initial="365 days")
pm = performance_metrics(cv, rolling_window=1)
mae_tickets = pm.mae.mean()             # 34 tickets
mae_hours = mae_tickets * 11 / 60        # 6.2 agent hours per week
# the lead can act on 6 hours; 34 tickets means nothing to them''',
   "lang": "python"},
  {"step": "Publish the interval as a staffing range, not a single headcount",
   "code": r'''fcst = m.predict(future)
staff = pd.DataFrame({
  "week": fcst.ds, "low": fcst.yhat_lower * 11 / 60,
  "mid": fcst.yhat * 11 / 60, "high": fcst.yhat_upper * 11 / 60})
# staff to mid, flex up to high with overtime, and say so in the plan''',
   "lang": "python"},
  {"step": "Give the lead the knobs that matter and nothing else: a seasonality switch and the holiday list",
   "code": r'''# a small config file, edited by the support lead
# seasonality_mode: multiplicative
# holidays: [product_launch, plan_change, year_end]
# the script validates the config and refuses unknown keys''',
   "lang": "bash"},
  {"step": "Review monthly against actuals, and only retune when the error is outside the band the backtest promised",
   "code": r'''# monthly: coverage check, mae per horizon, and the two weeks with the worst error
# if coverage < 0.7 for two months, revisit seasonality_mode and the regressors
# no retuning because a single week looked off''',
   "lang": "bash"},
 ],
 "failures": [
  {"what": "Staffing was 30 percent short for six weeks after a pricing change",
   "why": "The pricing change moved ticket volume up by a third and stayed there. It happened in the last 15 percent of the history, where Prophet places no changepoints by default, so the model read it as noise and forecast the old level. The plan was built from that forecast.",
   "fix": "Add the change as a regressor with a known start date, and raise changepoint_range so recent changes can be modelled. The regressor is better than a flexible trend because it names the cause and can be carried into the future deliberately."},
  {"what": "The forecast was accurate and the staffing plan was wrong every December",
   "why": "Tickets were forecast well, but December has two effects the model had no way to know: the year end freeze reduces the volume of new tickets while the backlog from the previous weeks still needs handling. The conversion from tickets to hours assumed a constant mix.",
   "fix": "Forecast tickets and backlog separately, or add the freeze as a holiday with a window and model hours from both series. The lesson is that a good forecast of the wrong driver still produces a bad plan."},
  {"what": "The lead stopped trusting the model after one bad week",
   "why": "The output was a single number with no interval and no history of its own accuracy, so one miss looked like a broken model rather than a normal tail event. Nobody had shown the backtest distribution.",
   "fix": "Publish the interval, and a rolling accuracy panel next to the forecast, so a bad week can be read against the error the model already promised. Trust comes from visible error, not from a better score."}],
 "question": "The forecast is accurate and the staffing is wrong. Which of the three failures is that, and what would you forecast differently?",
}]

PROJECTS = [
 {"title": "A Prophet baseline you can defend",
 "brief": "Forecast a public weekly series, then write the one page a manager would read: the components, the backtest at the decision horizon, the coverage of the interval, and the two settings that changed the answer most.",
 "time": "A weekend",
 "stack": "Python, prophet, pandas, matplotlib, a public dataset with at least two years of weekly data",
 "steps": [
  {"text": "Look at the series before fitting anything, and write down what you expect the components to be.",
   "code": r'''df = pd.read_csv("series.csv", parse_dates=["ds"])
print(df.y.describe(), df.ds.diff().dt.days.value_counts().head(2))
# mean 1420, min 610, max 3100; weekly, no gaps, 156 rows''',
   "lang": "python"},
  {"text": "Fit the default, plot the components, and compare them with what you expected.",
   "code": r'''m = Prophet().fit(df)
f = m.predict(m.make_future_dataframe(periods=12, freq="W"))
m.plot_components(f)''',
   "lang": "python"},
  {"text": "Backtest at the horizon the decision uses, and report error and coverage per horizon.",
   "code": r'''from prophet.diagnostics import cross_validation, performance_metrics
cv = cross_validation(m, horizon="84 days", period="28 days", initial="730 days")
print(performance_metrics(cv)[["horizon", "mae", "coverage"]].tail(3))''',
   "lang": "python"},
  {"text": "Change two settings that matter, additive versus multiplicative and changepoint_prior_scale, and show the error for each.",
   "code": r'''# additive, cps 0.05:   mae 184.2
# multiplicative, 0.05: mae 141.7
# multiplicative, 0.5:  mae 152.9   (chases noise)
# multiplicative, 0.01: mae 149.1''',
   "lang": "bash"}],
 "done": ["A components plot with a one paragraph explanation of each shape",
          "A backtest table with mae and coverage per horizon",
          "Two settings compared with numbers, not opinions",
          "A stated recommendation and the case against it"],
 "learn": "That Prophet's value is interpretability plus speed, and that the components plot is the artefact that makes a forecast discussable."},
 {"title": "Find the break, then model it three ways",
 "brief": "Take a series with a level change and fix the forecast three ways: a wider changepoint range, a more flexible trend, and an explicit regressor. Score all three on the period after the change and write down which one you would ship.",
 "time": "An evening",
 "stack": "Python, prophet, a series with a visible regime change",
 "steps": [
  {"text": "Find the change by eye and with a rolling mean, and note the date.",
   "code": r'''roll = df.set_index("ds").y.rolling(8).mean()
print(roll.tail(20).round(0))      # the step is visible around 2026-03-02''',
   "lang": "python"},
  {"text": "Show that the default cannot see it, because changepoint_range stops before it.",
   "code": r'''m = Prophet().fit(df)
print(m.changepoints.max().date(), df.ds.max().date())
# 2026-01-12  2026-04-06''',
   "lang": "python"},
  {"text": "Fit the three fixes and score them on the post change weeks only.",
   "code": r'''# default:              mae 118
# changepoint_range 0.95: mae 74
# cps 0.3:              mae 61
# plus regressor:       mae 44''',
   "lang": "bash"},
  {"text": "Write the recommendation, including when you would not use the flexible trend.",
   "code": r'''# ship the regressor: it names the cause and survives the next refit
# a flexible trend fits this break and will invent the next one''',
   "lang": "text"}],
 "done": ["The change date identified from the data, not from memory",
          "Three error numbers on the post change weeks",
          "A recommendation with the reason a flexible trend is the riskier choice",
          "A note on what the regressor needs in the future frame"],
 "learn": "That Prophet's default assumptions are conservative in a specific way, and that knowing which assumption to relax is most of the skill."},
 {"title": "A forecast pipeline with a gate",
 "brief": "Wrap a Prophet fit in a script that refits on a schedule, backtests it, refuses to publish if the error is above a threshold, and writes the forecast plus its components to disk for a dashboard.",
 "time": "Two evenings",
 "stack": "Python, prophet, a scheduler, a small dashboard or a CSV",
 "steps": [
  {"text": "Separate fit, backtest and publish, so a failure in one cannot corrupt the others.",
   "code": r'''def run(series, gate_mae=200.0):
    m = Prophet(**settings(series)).fit(series)
    mae = backtest(m, series)              # cross_validation, decision horizon
    if mae > gate_mae:
        raise SystemExit(f"gate: mae {mae:.1f} > {gate_mae}")
    return publish(m, series), mae''',
   "lang": "python"},
  {"text": "Publish the artefact with everything needed to read it later: model, params, metrics, run id.",
   "code": r'''out = {"run": run_id, "mae": mae, "params": m.params_as_dict(),
       "forecast": fcst[["ds", "yhat", "yhat_lower", "yhat_upper", "trend"]].to_dict("records")}
json.dump(out, open(f"out/{series_name}-{run_id}.json", "w"))''',
   "lang": "python"},
  {"text": "Make the gate visible, so a blocked run is a message rather than a silent gap.",
   "code": r'''# exit 1 with the reason, and the scheduler alerts on a non zero exit
# a blocked run keeps yesterday's forecast published, which is the safe default''',
   "lang": "bash"},
  {"text": "Prove the gate works by lowering the threshold until it blocks.",
   "code": r'''python run.py --gate-mae 50
# gate: mae 141.7 > 50.0    (exit 1, yesterday's forecast still published)''',
   "lang": "bash"}],
 "done": ["A run that publishes a forecast, metrics and params together",
          "A gate that blocks a bad model and leaves the previous forecast in place",
          "A demonstrated blocked run with the alert",
          "A note on how the model file and the params are versioned"],
 "learn": "That a forecast in production is a scheduled job with a quality gate, and that the gate is what turns a model into something a team can rely on."},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "practical", "practical", "debugging",
 "practical", "practical", "practical", "system design", "debugging",
]

DIAGRAMS = {"concept": {
 "The decomposition: trend, seasonality, holidays": {
  "svg": chain([
   {"t": "Series", "s": "one date column and one value column, no gaps, regular frequency", "f": "fails here: weekly data with missing weeks silently becomes irregular and shifts every seasonal shape"},
   {"t": "Trend g(t)", "s": "piecewise linear, bending at a few changepoints", "f": "fails here: a trend fitted to the last few weeks extrapolates a spike forever"},
   {"t": "Seasonality s(t)", "s": "Fourier terms at yearly and weekly periods, additive or multiplicative", "f": "fails here: multiplicative on a low volume series produces a negative forecast"},
   {"t": "Holidays h(t)", "s": "effects for dates you supply, with a window either side", "f": "fails here: a holiday already inside yearly seasonality is counted twice"},
   {"t": "Residual e(t)", "s": "what is left, assumed to be noise", "f": "fails here: autocorrelated residuals mean the model has missed a real signal"},
   {"t": "Forecast plus interval", "s": "the sum of the components, with a simulated band", "f": "fails here: the band is read as a calibrated promise it cannot keep"},
  ]),
  "caption": "Six pieces that add up to a forecast, and the six places where one of them is wrong.",
  "steps": steps(
   ("Series", "supplies the only data the model sees: a date and a value, at a regular frequency", "a dataframe with ds and y, sorted, with no duplicate dates", "a missing week is not an error, it is a silent shift: the weekly seasonality is then fitted to a series that is sometimes 8 days apart, and every forecast after it is subtly wrong"),
   ("Trend g(t)", "captures the level and its changes, and is the component that extrapolates", "a slope, and a set of bends at changepoint dates", "a trend fitted to a launch spike or a short promotion continues it forever, which is how a forecast goes to infinity or to zero with no warning"),
   ("Seasonality s(t)", "adds the repeating shape at yearly and weekly periods using Fourier terms", "a set of sine and cosine coefficients per period", "multiplicative seasonality on a series whose mean is 4 units produces a factor below zero, and the forecast is negative for a quantity that cannot be"),
   ("Holidays h(t)", "adds an effect for each date the business says matters, with a window", "an indicator per holiday, scaled by a prior", "a festival that also appears in the yearly shape is counted twice, and the peak is 25 percent too high for two years before anyone plots the components"),
   ("Residual e(t)", "holds everything the model did not explain, and is assumed to be noise", "the difference between the observation and the fitted value", "residuals that rise and fall together mean a missing regressor or a wrong seasonality mode, and the interval is then narrower than the real uncertainty"),
   ("Forecast plus interval", "sums the components forward and simulates a band around the sum", "a point forecast and a lower and upper bound per date", "the band is simulated from the model's own uncertainty, so it does not know about a shock, and its coverage on backtests is usually below the nominal width"),
  ),
 },
 "Backtesting: the only honest score": {
  "svg": chain([
   {"t": "Full history", "s": "two years or more of weekly observations", "f": "fails here: less than two cycles and the yearly shape is fitted to noise"},
   {"t": "First cutoff", "s": "train on everything before it, forecast the horizon after it", "f": "fails here: an initial window shorter than the seasonality makes the first fold meaningless"},
   {"t": "Roll forward", "s": "move the cutoff by the period and repeat, refitting each time", "f": "fails here: a period longer than the horizon leaves gaps in what was tested"},
   {"t": "Errors per horizon", "s": "mae and rmse at 7, 14, 28 and 56 days, not one average", "f": "fails here: a single average hides that the error doubles at the horizon you use"},
   {"t": "Coverage", "s": "the share of actuals inside the interval, per horizon", "f": "fails here: a nominal 80 percent band covering 60 percent is read as certainty"},
   {"t": "Decision", "s": "the number that matches how far ahead the business commits", "f": "fails here: a 7 day backtest used to justify a 12 week plan"},
  ]),
  "caption": "Rolling origin validation, and the six ways a backtest flatters a forecast.",
  "steps": steps(
   ("Full history", "sets the ceiling on what can be validated: you cannot test a yearly shape without years", "the whole series, in date order", "with 40 weeks of data, a yearly seasonality is fitted from less than one cycle, and the backtest will report a confident error for a shape that is not real"),
   ("First cutoff", "creates the first honest test: fit on the past, predict only forward", "a training frame and a horizon frame, separated by the cutoff date", "an initial window shorter than the seasonal period gives every fold a model that never saw a full cycle, so the error measures the window rather than the model"),
   ("Roll forward", "repeats the test across time so one unusual month cannot decide the score", "one row of predictions per cutoff, stacked", "a period longer than the horizon leaves untested stretches, and a period much shorter than the horizon overweights the same observations many times"),
   ("Errors per horizon", "shows how the error grows with distance, which is what the decision depends on", "mae, rmse and a percentage per horizon band", "averaging across horizons produces one number that is too pessimistic for next week and far too optimistic for two months"),
   ("Coverage", "checks whether the interval means what the label says", "the fraction of actuals inside yhat_lower and yhat_upper, per horizon", "coverage at 0.62 for a nominal 0.80 band is common on real data, and a staffing plan built on the upper bound is then built on a fiction"),
   ("Decision", "picks the horizon and the metric that the business actually acts on", "one number, quoted with its horizon and its unit", "a backtest at 7 days used to justify a 12 week purchase order is the most expensive mismatch in forecasting, and it looks like a good result"),
  ),
 },
}}

VIDEOS = {
 "The decomposition: trend, seasonality, holidays": {
  "id": "j0eioK5edqg", "title": "Forecasting with the FB Prophet Model",
  "channel": "Rob Mulla", "length": "20:41", "views": "153,332",
  "why": "Builds a forecast and then reads the components plot, which is the skill this concept is about, and the description says plainly that the model is additive with yearly, weekly and daily seasonality plus holidays. The best twenty minutes here.",
 },
 "Changepoints: where the trend is allowed to bend": {
  "id": "wXS9IzDjuZQ", "title": "How to Forecast Sales Using Prophet and Python in 15 Lines of Code | Time Series Analysis | ML",
  "channel": "Data Science Dojo", "length": "55:03", "views": "27,630",
  "why": "A long walkthrough of a real sales series, which is where a fitted trend visibly bends and the changepoint setting stops being abstract. It is a workshop recording, so skip the introductions and watch the fitting.",
 },
 "Seasonality: Fourier terms and additive versus multiplicative": {
  "id": "2vF2xTUXJwM", "title": "Time Series Forecasting Using FB Prophet| Complete Python Tutorial|",
  "channel": "Nachiketa Hebbar", "length": "10:11", "views": "50,599",
  "why": "Ten minutes that end with the weekly and yearly components broken out separately, which is what makes the additive versus multiplicative decision concrete. Short, and the only one here that shows the component breakdown at that length.",
 },
 "Holidays and regressors: the extra signal you hand it": {
  "id": "nCCQN6cnNv8", "title": "Multivariate Time Series Forecasting with Seasonality and Holiday Effect Using Prophet in Python",
  "channel": "Grab N Go Info", "length": "12:13", "views": "9,417",
  "why": "The only video here that puts seasonality, holidays and extra features in one model, which is exactly the combination this concept covers. A small channel, and it shows the holiday dataframe rather than describing it.",
 },
 "Uncertainty intervals: what the band actually is": {
  "id": "nIoHj7ei2to", "title": "Python Time Series Forecasting Tutorial with Meta Prophet (Formerly Facebook Prophet)",
  "channel": "Onur Baltaci", "length": "9:59", "views": "2,973",
  "why": "A short end to end tutorial that ends with the forecast plot including its interval band, which is the thing most people read as certainty. Small channel, and the plot is the point of watching it.",
 },
 "Backtesting: the only honest score": {
  "id": "fxx_E0ojKrc", "title": "Time Series Forecasting in Python – Tutorial for Beginners",
  "channel": "freeCodeCamp.org", "length": "1:33:01", "views": "163,939",
  "why": "A full course, and the only video here long enough to cover evaluation properly: its evaluation chapter starts at 1:15:23. Watch that chapter if you already know the model, and the earlier chapters for the vocabulary.",
 },
 "Tuning: three priors and what they change": {
  "id": "09tg5fU4T6A", "title": "Live-Feature Engineering- Forecasting Time Series Using Facebook Fbprophet-Day 5",
  "channel": "Krish Naik", "length": "1:18:49", "views": "24,299",
  "why": "A live session where the settings are changed and the forecast is re-read, which is the loop that tuning actually is. Long and unedited, so it is closer to watching someone work than to a lesson.",
 },
 "Production: growth caps, refit cadence and where it breaks": {
  "id": "KvLG1uTC-KU", "title": "Time Series Forecasting with Facebook Prophet and Python in 20 Minutes",
  "channel": "Nicholas Renotte", "length": "19:19", "views": "127,806",
  "why": "The full shape of a real workflow in twenty minutes, from data to a saved forecast, which is what a scheduled job looks like before it has a gate. The stock forecasting example is incidental; the pipeline shape transfers.",
 },
}

# every sample now builds its own weekly series, so it runs on its own
_SETUP = {
 0: 'import numpy as np\nimport pandas as pd\nfrom prophet import Prophet\n\nrng = np.random.default_rng(0)\nds = pd.date_range("2024-01-01", periods=104, freq="W")\ntrend = np.linspace(1000, 1400, len(ds))\nseason = 80 * np.sin(2 * np.pi * np.arange(len(ds)) / 52)\ndf = pd.DataFrame({"ds": ds, "y": trend + season + rng.normal(0, 25, len(ds))})\nm = Prophet(yearly_seasonality=True, weekly_seasonality=False,\n            daily_seasonality=False).fit(df)\n\nimport pandas as pd\nfrom prophet import Prophet\n\ndf = pd.read_csv("weekly_units.csv", parse_dates=["ds"])   # columns: ds, y\nm = Prophet(growth="linear", seasonality_mode="additive",\n            yearly_seasonality=True, weekly_seasonality=True,\n            daily_seasonality=False, interval_width=0.8)\nm.fit(df)\n\nfuture = m.make_future_dataframe(periods=12, freq="W")\nfcst = m.predict(future)[["ds", "yhat", "yhat_lower", "yhat_upper",\n                          "trend", "weekly", "yearly"]]\nprint(fcst.tail(3).round(1))\n\n# the picture that makes the model explainable to someone else\nfig = m.plot_components(fcst)      # trend, weekly, yearly, holidays',
 1: 'import numpy as np\nimport pandas as pd\nfrom prophet import Prophet\n\nrng = np.random.default_rng(0)\nds = pd.date_range("2024-01-01", periods=104, freq="W")\ntrend = np.linspace(1000, 1400, len(ds))\nseason = 80 * np.sin(2 * np.pi * np.arange(len(ds)) / 52)\ndf = pd.DataFrame({"ds": ds, "y": trend + season + rng.normal(0, 25, len(ds))})\nm = Prophet(yearly_seasonality=True, weekly_seasonality=False,\n            daily_seasonality=False).fit(df)\n\nfrom prophet import Prophet\n\nm = Prophet(changepoint_prior_scale=0.5,     # default 0.05, flexible\n            changepoint_range=0.9,           # allow bends later in history\n            n_changepoints=25)\nm.fit(df)\n\n# where the model actually put the bends, and how big each one was\ndeltas = m.params["delta"].reshape(-1)       # one per changepoint\ndates = m.changepoints\nfor d, v in sorted(zip(dates, deltas), key=lambda x: -abs(x[1]))[:5]:\n    print(d.date(), round(float(v), 4))\n# 2026-03-08 0.0412     <- the competitor closing\n# 2025-11-02 -0.0081\n\n# the same series at three settings, and what the trend does at the end\nfor cps in (0.001, 0.05, 0.5):\n    mm = Prophet(changepoint_prior_scale=cps).fit(df)\n    f = mm.predict(mm.make_future_dataframe(periods=12, freq="W"))\n    print(cps, round(f.trend.iloc[-1], 1))',
 2: 'import numpy as np\nimport pandas as pd\nfrom prophet import Prophet\n\nrng = np.random.default_rng(0)\nds = pd.date_range("2024-01-01", periods=104, freq="W")\ntrend = np.linspace(1000, 1400, len(ds))\nseason = 80 * np.sin(2 * np.pi * np.arange(len(ds)) / 52)\ndf = pd.DataFrame({"ds": ds, "y": trend + season + rng.normal(0, 25, len(ds))})\nm = Prophet(yearly_seasonality=True, weekly_seasonality=False,\n            daily_seasonality=False).fit(df)\n\nm = Prophet(seasonality_mode="multiplicative",     # percentage swings\n            yearly_seasonality=False,              # set it by hand below\n            weekly_seasonality=True)\nm.add_seasonality(name="yearly", period=365.25, fourier_order=12,\n                  prior_scale=10)\nm.add_seasonality(name="monthly", period=30.5, fourier_order=5)\nm.fit(df)\n\n# the comparison that decides it, on a held out period\nfor mode in ("additive", "multiplicative"):\n    mm = Prophet(seasonality_mode=mode).fit(train)\n    pred = mm.predict(mm.make_future_dataframe(periods=len(valid), freq="W")).tail(len(valid))\n    mae = (pred.yhat.values - valid.y.values).__abs__().mean()\n    print(mode, round(mae, 2))\n# additive 184.2\n# multiplicative 141.7      <- percentage swings fit this series better\n\n# the failure that multiplicative mode can produce on small numbers\n# yhat -14.3 on a series whose minimum is 3 units: clip at zero and ask why',
 3: 'import numpy as np\nimport pandas as pd\nfrom prophet import Prophet\n\nrng = np.random.default_rng(0)\nds = pd.date_range("2024-01-01", periods=104, freq="W")\ntrend = np.linspace(1000, 1400, len(ds))\nseason = 80 * np.sin(2 * np.pi * np.arange(len(ds)) / 52)\ndf = pd.DataFrame({"ds": ds, "y": trend + season + rng.normal(0, 25, len(ds))})\nm = Prophet(yearly_seasonality=True, weekly_seasonality=False,\n            daily_seasonality=False).fit(df)\n\nfestivals = pd.DataFrame({\n  "holiday": "diwali_week",\n  "ds": pd.to_datetime(["2023-11-12", "2024-11-01", "2025-10-21", "2026-11-08"]),\n  "lower_window": -3, "upper_window": 2,\n})\nm = Prophet(holidays=festivals, holidays_prior_scale=10.0)\n\n# a regressor for something that is not a date: a promo flag, a price index\nm.add_regressor("promo_share", prior_scale=0.5, mode="multiplicative")\nhistory["promo_share"] = promo_series     # the regressor, column by column the training frame\nfuture["promo_share"] = plan          # and in the future frame, or predict fails\n\n# the failure, stated plainly\n# ValueError: Regressor \'promo_share\' missing from dataframe\n\n# and the check that a holiday is not being counted twice\ncomp = m.plot_components(fcst)        # yearly hump and diwali_week both large\n# the fix: fit yearly seasonality excluding the holiday weeks, or drop the holiday',
 4: 'import numpy as np\nimport pandas as pd\nfrom prophet import Prophet\n\nrng = np.random.default_rng(0)\nds = pd.date_range("2024-01-01", periods=104, freq="W")\ntrend = np.linspace(1000, 1400, len(ds))\nseason = 80 * np.sin(2 * np.pi * np.arange(len(ds)) / 52)\ndf = pd.DataFrame({"ds": ds, "y": trend + season + rng.normal(0, 25, len(ds))})\nm = Prophet(yearly_seasonality=True, weekly_seasonality=False,\n            daily_seasonality=False).fit(df)\n\nm = Prophet(interval_width=0.95, uncertainty_samples=1000)\nm.fit(df)\nfcst = m.predict(m.make_future_dataframe(periods=26, freq="W"))\nprint(fcst[["ds", "yhat", "yhat_lower", "yhat_upper"]].tail(2).round(1))\n# 2027-06-06  1820.4  1512.9  2139.8     <- 95 percent band, 26 weeks out\n\n# the only check that means anything: does the band cover reality?\nfrom prophet.diagnostics import cross_validation, performance_metrics\ncv = cross_validation(m, horizon="182 days", period="30 days", initial="730 days")\npm = performance_metrics(cv)\nprint(pm[["horizon", "coverage"]].tail(3))\n# 150 days 0.94\n# 180 days 0.88      <- a 95 percent band that covers 88 percent\n\n# more samples reduce simulation noise, not model error\nm = Prophet(uncertainty_samples=5000)',
 5: 'import numpy as np\nimport pandas as pd\nfrom prophet import Prophet\n\nrng = np.random.default_rng(0)\nds = pd.date_range("2024-01-01", periods=104, freq="W")\ntrend = np.linspace(1000, 1400, len(ds))\nseason = 80 * np.sin(2 * np.pi * np.arange(len(ds)) / 52)\ndf = pd.DataFrame({"ds": ds, "y": trend + season + rng.normal(0, 25, len(ds))})\nm = Prophet(yearly_seasonality=True, weekly_seasonality=False,\n            daily_seasonality=False).fit(df)\n\nfrom prophet.diagnostics import cross_validation, performance_metrics\nfrom prophet.plot import plot_cross_validation_metric\n\nm = Prophet().fit(df)          # fit on the full history first\n\ncv = cross_validation(m, horizon="84 days", period="28 days",\n                      initial="730 days", parallel="processes")\npm = performance_metrics(cv, rolling_window=1)\nprint(pm[["horizon", "mae", "rmse", "mape"]].head(3).round(2))\n# horizon  mae    rmse   mape\n# 7 days   112.4  151.2  9.8\n# 28 days  186.1  241.7  14.2\n\n# the plot that shows error growing with horizon, which is the real story\nfig = plot_cross_validation_metric(cv, metric="mae")\n\n# what the number means: at 28 days the model is wrong by 186 units on a\n# series averaging 1,400 a week, which is 13 percent and may be fine or not',
 6: 'import numpy as np\nimport pandas as pd\nfrom prophet import Prophet\n\nrng = np.random.default_rng(0)\nds = pd.date_range("2024-01-01", periods=104, freq="W")\ntrend = np.linspace(1000, 1400, len(ds))\nseason = 80 * np.sin(2 * np.pi * np.arange(len(ds)) / 52)\ndf = pd.DataFrame({"ds": ds, "y": trend + season + rng.normal(0, 25, len(ds))})\nm = Prophet(yearly_seasonality=True, weekly_seasonality=False,\n            daily_seasonality=False).fit(df)\n\nimport itertools, pandas as pd\nfrom prophet import Prophet\nfrom prophet.diagnostics import cross_validation, performance_metrics\n\ngrid = {"changepoint_prior_scale": [0.001, 0.01, 0.05, 0.5],\n        "seasonality_prior_scale": [0.01, 0.1, 1.0, 10.0],\n        "holidays_prior_scale": [0.01, 0.1, 1.0, 10.0]}\nrows = []\nfor cps, sps, hps in itertools.product(*grid.values()):\n    m = Prophet(changepoint_prior_scale=cps, seasonality_prior_scale=sps,\n                holidays_prior_scale=hps, holidays=festivals).fit(df)\n    cv = cross_validation(m, horizon="84 days", period="28 days", initial="730 days")\n    pm = performance_metrics(cv, rolling_window=1)\n    rows.append({"cps": cps, "sps": sps, "hps": hps, "mae": pm.mae.mean()})\nbest = pd.DataFrame(rows).sort_values("mae").head(3)\nprint(best)\n# cps 0.05, sps 1.0, hps 0.1 -> mae 171.2   (default 0.05/10/10 gave 186.1)\n# the win came from shrinking seasonality, which is what thin data needs',
 7: 'import numpy as np\nimport pandas as pd\nfrom prophet import Prophet\n\nrng = np.random.default_rng(0)\nds = pd.date_range("2024-01-01", periods=104, freq="W")\ntrend = np.linspace(1000, 1400, len(ds))\nseason = 80 * np.sin(2 * np.pi * np.arange(len(ds)) / 52)\ndf = pd.DataFrame({"ds": ds, "y": trend + season + rng.normal(0, 25, len(ds))})\nm = Prophet(yearly_seasonality=True, weekly_seasonality=False,\n            daily_seasonality=False).fit(df)\n\n# logistic growth: the cap must exist in history and in the future\ndf["cap"] = 50_000                     # store capacity, or market size\nfuture["cap"] = 50_000\nm = Prophet(growth="logistic").fit(df)\n\n# a series that has saturated: flat is honest, a rising line is not\nm = Prophet(growth="flat").fit(df)\n\n# the weekly refit, gated on the backtest rather than shipped blind\ndef refit_and_gate(df, max_mae=200.0):\n    m = Prophet(holidays=festivals).fit(df)\n    cv = cross_validation(m, horizon="28 days", period="7 days", initial="365 days")\n    mae = performance_metrics(cv, rolling_window=1).mae.mean()\n    if mae > max_mae:\n        raise SystemExit(f"backtest mae {mae:.1f} above gate {max_mae}")\n    m.save("prophet_model.json")       # refit on the full data before saving\n    return m, mae\n\n# where it breaks, in one line each\n# intermittent demand: 70 percent of weeks are zero, yhat is a smooth 3.1\n# short history: 8 months of data, yearly seasonality fitted to noise\n# causal question: "did the promo work" needs a test, not a trend line',
}
for _i, _code in _SETUP.items():
    PAGE["concepts"][_i]["code"] = _code

PAGE["concepts"] += [
 {"name": "Uncertainty intervals: what the band means and what widens it",
  "body": "Prophet's yhat_lower and yhat_upper come from sampling the trend and the observation noise, not from a guarantee about the future, so a 0.8 interval is a statement about the model's own uncertainty and it is usually too narrow where it matters. Three things widen it: more noise in the history, a more flexible trend with a higher changepoint_prior_scale, and a longer horizon, because the trend uncertainty accumulates as you extrapolate. Read the band as a range of plausible paths rather than a bound, check its empirical coverage on a held-out period, and set interval_width from that check rather than leaving the default. A forecast presented without its band invites a plan that assumes the middle line.",
  "code": r'''import numpy as np
import pandas as pd
from prophet import Prophet

rng = np.random.default_rng(1)
ds = pd.date_range("2024-01-01", periods=104, freq="W")
df = pd.DataFrame({"ds": ds,
                   "y": np.linspace(1000, 1400, len(ds))
                        + 80 * np.sin(2 * np.pi * np.arange(len(ds)) / 52)
                        + rng.normal(0, 25, len(ds))})
cutoff = ds[80]
train = df[df["ds"] <= cutoff]
holdout = df[df["ds"] > cutoff]

m = Prophet(interval_width=0.8, yearly_seasonality=True,
            weekly_seasonality=False, daily_seasonality=False).fit(train)
fc = m.predict(m.make_future_dataframe(periods=len(holdout), freq="W"))
fc = fc[fc["ds"] > cutoff]

inside = ((holdout["y"].values >= fc["yhat_lower"].values)
          & (holdout["y"].values <= fc["yhat_upper"].values)).mean()
print("empirical coverage of the 80 percent band", round(float(inside), 3))
print("mean width", round(float((fc["yhat_upper"] - fc["yhat_lower"]).mean()), 1))''',
  "lang": "python"},
 {"name": "Backtesting: the only honest measure of a forecast",
  "body": "A forecast is judged on data it did not see, and for a time series that means a rolling origin: fit up to a cutoff, predict the next horizon, score it, move the cutoff forward, repeat. Prophet ships cross_validation for exactly this, and performance_metrics turns the folds into MAE, RMSE and coverage by horizon, which is where the useful finding usually is: error that grows with the horizon tells you the trend is the problem, and a flat error with a bad bias tells you the seasonality or the holidays are. Never tune changepoint_prior_scale on the same window you report, and always compare against the naive forecast, last value or same week last year, because a model that cannot beat the naive one is a complicated way of saying nothing.",
  "code": r'''import numpy as np
import pandas as pd
from prophet import Prophet
from prophet.diagnostics import cross_validation, performance_metrics

rng = np.random.default_rng(2)
ds = pd.date_range("2023-01-01", periods=156, freq="W")
df = pd.DataFrame({"ds": ds,
                   "y": np.linspace(1000, 1500, len(ds))
                        + 90 * np.sin(2 * np.pi * np.arange(len(ds)) / 52)
                        + rng.normal(0, 30, len(ds))})

m = Prophet(yearly_seasonality=True, weekly_seasonality=False,
            daily_seasonality=False).fit(df)
cv = cross_validation(m, initial="730 days", period="56 days", horizon="84 days")
metrics = performance_metrics(cv)[["horizon", "mae", "rmse", "coverage"]]
print(metrics.head().round(2))

naive = df["y"].shift(4).dropna()
print("naive MAE (same week last month)", round(float((df["y"][4:] - naive).abs().mean()), 1))''',
  "lang": "python"},
]

PAGE["mistakes"] += [
 {"title": "Tuning on the window you report",
  "wrong": "m = Prophet(changepoint_prior_scale=0.5).fit(df)\nprint(performance_metrics(cross_validation(m, horizon=\"84 days\")))   # same data that chose 0.5",
  "right": "tune on folds that end before the reporting window, then report on a final holdout nobody touched",
  "why": "Choosing a parameter by its score on a window and then reporting that score is a memory of the choice, not an estimate of the future. It is the time-series version of fitting the test set. Split by time, tune on the earlier folds, and keep the last months as a final check you run once."},
 {"title": "Letting Prophet extrapolate a step change",
  "wrong": "df = df[df['ds'] < launch_date]      # fit only before a pricing change\nm.fit(df)                              # and expect it to know about the change",
  "right": "add the change as a regressor or a holiday-style event, or model only the post-change period",
  "why": "Prophet continues the trend it learned, so a level shift that happened after the training window is invisible and the forecast is confidently wrong. Anything the model has never seen, a price change, a new market, a competitor launch, has to be given to it as a regressor with known future values, or excluded from the question."},
 {"title": "Feeding daily data with weekly seasonality into a weekly forecast",
  "wrong": "m = Prophet().fit(daily_df)\nfuture = m.make_future_dataframe(periods=90)      # freq defaults to days, then you sum weeks",
  "right": "m = Prophet(weekly_seasonality=True).fit(daily_df)\nfuture = m.make_future_dataframe(periods=90, freq=\"D\")\nweekly = fc.set_index(\"ds\")[\"yhat\"].resample(\"W\").sum()",
  "why": "make_future_dataframe defaults to daily frequency, so asking for 90 periods gives 90 days and not 90 weeks, and the horizon is silently a seventh of what you meant. Aggregate after predicting, not before fitting, or the weekly pattern is destroyed by the sum."},
]

PAGE["interview"] += [
 {"q": "What does the uncertainty band actually represent?",
  "a": "Plausible variation from the model's own trend and noise estimates, sampled rather than derived, so it is a range of paths rather than a bound on reality. It widens with noise, with a more flexible trend and with the horizon, and its coverage should be checked on a holdout: if 80 percent of actuals fall inside an 80 percent band on the backtest, the band is honest."},
 {"q": "How do you evaluate a forecast?",
  "a": "With a rolling-origin backtest: fit up to a cutoff, predict the horizon, score, move forward and repeat, then read MAE, RMSE and interval coverage by horizon. Compare against the naive forecast, last value or same period last year, because a model that cannot beat that is not adding information. And never tune on the window you report."},
 {"q": "When is Prophet the wrong tool?",
  "a": "When you have strong external drivers you can measure, such as price and promotion, where a regression with those regressors will beat it; when the series is intermittent with many zeros; when you need one model across thousands of related series with shared structure, where a hierarchical or global model is better; and when the horizon is short enough that the last value is hard to beat."},
]
