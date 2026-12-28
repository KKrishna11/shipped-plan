# -*- coding: utf-8 -*-
"""Deep page: pandas."""

from diagrams import chain, steps

PAGE = {
 "title": "Pandas",
 "standfirst": "pandas is the table library Python data work runs on: read a file, clean it, group it, join it, write it out. The API is small and forgiving, which is why the same five mistakes cause most of the wrong numbers people ship.",
 "what": {
  "plain": "pandas gives you two objects. A Series is a labelled one dimensional array. A DataFrame is a labelled two dimensional table, built out of Series that share an index. Both sit on NumPy arrays, so column operations are fast when they are vectorised and slow when they are not. You use it to load CSV, Parquet, Excel or JSON into a DataFrame, filter and reshape it, aggregate it, join it with other tables, and write the result back out. It is in memory by default, single machine, and single process.",
  "picture": "A revenue report is off by a factor of two for one region. The query was fine and the source data was fine. A merge on a region column joined one row to two rows, because the lookup table had a duplicate key, and the join silently doubled the numbers.",
  "aside": "pandas is the right tool up to a few gigabytes on one machine. Beyond that the answer is a database, Polars, or chunked processing, not a bigger box.",
 },
 "why": {
  "problem": "Every analysis, report and model starts with messy data in files. Before pandas, that meant loops, dictionaries and a lot of code that only one person understood. pandas made the table the unit of work, with named columns and an index, and made the common operations one line each: filter, group, join, pivot.",
  "before": "The alternative was SQL, which is excellent when the data is already in a database, or hand written loops over CSV rows, which are slow to write and slower to run. pandas brought SQL shaped thinking into Python, which is why it spread into notebooks, pipelines and, eventually, production code where it was never designed to be. That history explains most of the friction people meet when a notebook becomes a nightly job.",
  "aside": "The honest limit: pandas is an analysis tool that people run in production. That is fine when the data fits in memory and the job finishes in seconds, and it is a problem when neither is true. The practical test is simple: if the job's data fits comfortably in memory on the machine that runs it and finishes in seconds, pandas is the right tool and nothing needs to change.",
 },
 "concepts": [
  {"name": "Series, DataFrame, and the index",
   "body": "A Series is a labelled array: values plus an index. A DataFrame is a collection of Series that share one index, so each column has a name and each row has a label. The index is the part people ignore and then get bitten by. It is not a row number: it is a label used for alignment, and pandas aligns on labels whenever you combine two objects. That means adding two Series with different indexes produces the union of labels with missing values where they do not overlap, which is either exactly what you want or a silent source of NaNs. It also means a filtered DataFrame keeps its original index, with gaps, and writing it out with the index produces a column nobody asked for. Treat the index as a deliberate decision: a meaningful key when you need one, a reset range when you do not. A quick way to feel the difference: build a frame, filter it, then add it to another frame, and watch what the labels do. Once that behaviour is familiar, the index stops being invisible machinery and becomes a tool you choose, which is also when the reset_index calls in other people's code start making sense.",
   "code": r"""import pandas as pd

s = pd.Series([10, 20, 30], index=['a', 'b', 'c'])
df = pd.DataFrame({
    'region': ['north', 'south', 'north'],
    'revenue': [120, 90, 150],
})

# the index is a label, and combining aligns on it
s2 = pd.Series([1, 2], index=['b', 'c'])
s + s2          # a: NaN, b: 21, c: 32   (label alignment, not position)

# a filtered frame keeps its old labels
north = df[df['region'] == 'north']      # index 0 and 2
north.reset_index(drop=True, inplace=True)

# write without the index unless it means something
df.to_csv('out.csv', index=False)""",
   "lang": "py"},
  {"name": "Loading: dtypes, dates and missing values at the door",
   "body": "The first read is where most of the downstream pain is created. pandas infers column types from the file, and its inference is reasonable rather than correct: a column of ids becomes an integer and loses leading zeros, a date stays a string until you ask for it, an empty cell becomes NaN and turns an integer column into a float, and a column with one stray value becomes an object column and loses every vectorised operation. So the first block of any real script is an explicit read: name the columns you want, declare the dtypes, parse the date columns, and list the values that mean missing, such as an empty string, a dash or the word null. Parquet carries its own schema and is worth preferring when you control the write side, because it removes the inference step entirely. A useful habit is to write the read block once, save it as a small function, and use it in every notebook and job that touches the same file. When a column's type changes upstream, that one function is the place to notice, instead of five analyses quietly disagreeing about whether an id is a number or a string.",
   "code": r"""import pandas as pd

df = pd.read_csv(
    'orders.csv',
    usecols=['order_id', 'customer_id', 'created_at', 'amount', 'status'],
    dtype={'order_id': 'string', 'customer_id': 'string', 'amount': 'float64'},
    parse_dates=['created_at'],
    na_values=['', '-', 'NULL', 'null'],
    keep_default_na=True,
)

df.dtypes
df['status'] = df['status'].astype('category')     # small set of values

# parquet keeps the schema, so nothing is inferred twice
df.to_parquet('orders.parquet', index=False)
fast = pd.read_parquet('orders.parquet')""",
   "lang": "py"},
  {"name": "Selection: loc, iloc, and the copy you did not ask for",
   "body": "There are two accessors and they are not interchangeable. loc selects by label, iloc by position, and mixing them up is a bug that only shows when the index is not a clean range. Chained indexing, df[df.a > 1]['b'] = 0, is the other trap: pandas may hand back a copy rather than a view, so the assignment lands on a temporary object and the original frame is unchanged, which pandas warns about with SettingWithCopyWarning and which people silence instead of fixing. The warning is not noise: it is pandas telling you it cannot prove where the assignment lands, and silencing it with a filter keeps the bug and removes the only evidence of it. The rule that removes the whole class of problem is one step of selection with loc and a single assignment: df.loc[mask, 'b'] = 0. When you genuinely want a separate object, say so with .copy() rather than relying on what pandas happens to do.",
   "code": r"""# by label and by position
df.loc[df['amount'] > 100, ['order_id', 'amount']]
df.iloc[0:10, 0:3]

# chained indexing: the assignment may hit a copy
df[df['status'] == 'open']['amount'] = 0        # SettingWithCopyWarning, no effect

# one step, one assignment, no ambiguity
df.loc[df['status'] == 'open', 'amount'] = 0

# an explicit copy when you want a separate frame
open_orders = df.loc[df['status'] == 'open'].copy()

# setting a value on a slice of a copy is still a mistake: go back to the parent
open_orders.loc[:, 'flag'] = True               # fine, it is a real frame""",
   "lang": "py"},
  {"name": "Missing data, nullable types and the NaN that is not equal to itself",
   "body": "Missing data in pandas has three flavours and they behave differently. NaN is a float, so a column with one missing integer becomes float and prints 1.0 instead of 1. pd.NA is the newer scalar for nullable dtypes, where an integer column can hold a real missing value without becoming float. None is Python's own and gets converted on the way in. The comparisons are the part that breaks code: NaN is not equal to anything, including itself, so df[df.a == np.nan] returns nothing and should be df.a.isna(). Aggregations skip missing values by default, which is usually right and occasionally catastrophic when the denominator silently shrinks. The nullable dtypes, Int64, boolean and string, exist for exactly this reason: they carry a real missing value and keep the column's meaning. One practical consequence is that a nullable integer column still needs a decision when you write it to CSV, because the file format has no way to say missing and integer at the same time. Parquet does, which is one more reason to prefer it for anything another program will read.",
   "code": r"""import numpy as np, pandas as pd

df['amount'].isna().sum()             # count missing
df['amount'].fillna(0)                # replace
df['amount'].dropna()                 # drop rows

# NaN never equals itself: use isna, not ==
df[df['amount'] == np.nan]            # empty, always
df[df['amount'].isna()]               # what you meant

# nullable dtypes keep integers as integers
df['count'] = df['count'].astype('Int64')      # capital I: nullable
df['name'] = df['name'].astype('string')       # nullable string

# aggregation skips missing values: check the denominator
df.groupby('region')['amount'].agg(['sum', 'count', 'mean'])""",
   "lang": "py"},

  {"name": "GroupBy: split, apply, combine",
   "body": "A groupby is three steps: split the rows by key, apply an aggregation to each group, combine the results. The aggregation is where the choice matters. agg with a function or a list gives one row per group and the columns you name. transform gives back a frame the same shape as the input, which is how you add a group mean as a column without a join. apply gives you full control and is the slowest of the three, because pandas cannot vectorise what you wrote. Two defaults surprise people: groupby drops keys that are missing unless you pass dropna=False, and it sorts the keys unless you pass sort=False, which on a large frame is work you did not ask for. Naming the aggregation output explicitly, with named aggregation, keeps the result readable and stops the columns arriving as a MultiIndex. It is also worth knowing that groupby is lazy in the sense that nothing is computed until an aggregation is applied, which is why an expensive chain of filters is cheap to write and only costs when the result is materialised. For a large frame, sorting the keys is real work, so pass sort=False when the order does not matter to the reader.",
   "code": r"""# one row per group, named columns
summary = df.groupby('region', dropna=False).agg(
    orders=('order_id', 'count'),
    revenue=('amount', 'sum'),
    avg_order=('amount', 'mean'),
).reset_index()

# same shape as the input: add a group statistic as a column
df['region_mean'] = df.groupby('region')['amount'].transform('mean')
df['share'] = df['amount'] / df['region_mean']

# multiple keys, multiple functions
df.groupby(['region', 'status'])['amount'].agg(['sum', 'mean', 'count'])

# apply: flexible and slow, reach for it last
df.groupby('region').apply(lambda g: g.nlargest(3, 'amount'))""",
   "lang": "py"},
  {"name": "Joins, and the duplicate key that doubles your numbers",
   "body": "merge is SQL's join with a friendlier signature. The join key is on, how decides inner, left, right or outer, and validate tells pandas to raise if the keys are not unique on the side you expected. That validate argument is the most underused feature in the library: without it, a lookup table with a duplicated key silently multiplies rows, and every sum downstream is wrong while the code runs clean. Indicator adds a column saying where each row came from, which turns a mystery of missing rows into a count you can read. After a join, check the row count before and after, and check for nulls in the columns the join was supposed to fill. Reshaping is the other half: pivot_table turns long data into a grid, melt turns a grid back into long data, and long data is what most plotting and grouping wants. The habit that keeps joins honest is to write down the grain of each table before touching merge: one row per order, one row per account per month, one row per region. When the grain of the output differs from the grain of the left table, that is a decision you should be able to explain, not something discovered later by someone reconciling a total.",
   "code": r"""# validate is the guard that stops a silent fan out
merged = orders.merge(
    regions[['region_id', 'region_name']],
    on='region_id', how='left', validate='many_to_one', indicator=True,
)

len(orders), len(merged)          # compare before and after
merged['_merge'].value_counts()   # both, left_only, right_only

# duplicate keys on the right side: this is the bug, not the fix
regions.duplicated(subset='region_id').sum()   # should be 0

# reshape: long to wide, and back
wide = df.pivot_table(index='region', columns='month', values='amount', aggfunc='sum')
long = wide.reset_index().melt(id_vars='region', var_name='month', value_name='amount')""",
   "lang": "py"},
  {"name": "Speed and memory: vectorise, or move the work",
   "body": "pandas is fast when the work happens in NumPy and slow when it happens one row at a time. iterrows is the classic mistake: it builds a Series per row, so a million row frame becomes a million objects. Vectorised column arithmetic, np.where, and built in string and datetime accessors do the same work in C. Memory is the other half: object columns for repeated strings are pointers plus text, and converting to category can cut a frame by more than half; float64 where float32 would do, or int64 ids that would fit in int32, are the rest. When the data stops fitting, the options are chunked reads with a fixed chunk size, processing per group and concatenating, or moving to a columnar engine or a database. Adding RAM is the option that fails again next quarter. It also helps to know where the time actually goes: profiling a slow pipeline usually shows one or two operations, often a merge on an object column or a groupby over millions of rows, and fixing those two beats rewriting everything. Measure first, then optimise the part that shows up in the profile rather than the part that looks complicated.",
   "code": r"""# slow: one Series per row
for i, row in df.iterrows():
    df.at[i, 'total'] = row['price'] * row['qty']

# fast: one vectorised operation
df['total'] = df['price'] * df['qty']

# conditionals without a loop
import numpy as np
df['tier'] = np.where(df['total'] > 1000, 'gold', 'standard')

# memory: repeated strings become codes
df['region'] = df['region'].astype('category')
df.memory_usage(deep=True).sum() / 1e6      # megabytes, before and after

# too big for memory: chunk it
for chunk in pd.read_csv('big.csv', chunksize=500_000):
    process(chunk)""",
   "lang": "py"},
  {"name": "Writing results out, and making the numbers reproducible",
   "body": "The last step decides whether anyone can trust the result next month. Parquet keeps types and compresses well, CSV is portable and lossy, and both need a decision about the index. Float precision is worth a thought: sums of float64 columns accumulate tiny errors, and a report that shows 0.30000000000000004 teaches the reader to distrust every other number. Round at the point of display, not in the data, and state the unit. The reproducibility habits are cheap: pin the pandas version, keep the input files immutable and name the transformation in the output, and record the row counts at each stage so a doubled join is caught by a diff rather than by a client. A short script that reads, transforms and writes with a logged row count at every step is worth more than a notebook nobody reruns. That script is also the artefact that survives a team change: the next analyst can read the transformations in order, see the row counts they produce, and run the same thing against next month's file without reverse engineering a notebook's cell history. Reproducibility here is not bureaucracy, it is the difference between a number and an anecdote.",
   "code": r"""# out: parquet for pipelines, csv for people
out.to_parquet('report.parquet', index=False)
out.to_csv('report.csv', index=False, float_format='%.2f')

# row counts at each stage: the cheapest correctness check there is
print('raw', len(raw), 'filtered', len(filtered), 'joined', len(joined))

# types survive parquet, not csv
joined.dtypes.to_dict()

# pin the version in the environment file, and say which one produced the file
import pandas as pd
print(pd.__version__)""",
   "lang": "py"},
 ],
 "worked": [
  {"title": "The merge that doubled a region's revenue",
   "problem": "A monthly revenue report is exactly double for one region and correct for the rest. The source rows are right, the aggregation is right, and the code has not changed.",
   "steps": [
    {"text": "Compare the row count before and after the join. A fan out is visible immediately as a larger frame.",
     "code": r"""len(orders)        # 12,400
len(merged)        # 12,900
merged[merged.duplicated(subset='order_id')].head()"""},
    {"text": "Check the right hand table for duplicate keys. A lookup table edited by hand is where they come from.",
     "code": r"""regions['region_id'].duplicated().sum()      # 1
regions[regions['region_id'].duplicated(keep=False)]"""},
    {"text": "Add validate to the merge so the same bug fails loudly next time, and deduplicate the lookup deliberately rather than by luck.",
     "code": r"""merged = orders.merge(regions, on='region_id', how='left',
                      validate='many_to_one')   # raises on a duplicate key
regions = regions.drop_duplicates(subset='region_id', keep='last')"""},
    {"text": "Re-run and assert the counts, so the check is in the code rather than in someone's head.",
     "code": r"""assert len(merged) == len(orders), 'join changed the row count'
assert merged['region_name'].notna().all(), 'unmatched region'"""},
   ],
   "final": "One duplicated key in a hand edited lookup table doubled one region. validate plus a row count assertion turns that from a quiet wrong number into a failed run, which is the only kind of bug worth having. The same three checks, row count, key uniqueness and a null check on the joined column, cost a few lines and cover the joins that go wrong in practice, including the ones where the duplicate was introduced by someone editing a spreadsheet the day before the run."},
  {"title": "The column that never updated",
   "problem": "A cleaning step sets a flag on open orders. The code runs, no exception is raised, and the column is still all False in the output.",
   "steps": [
    {"text": "Look for chained indexing: two bracket operations in one assignment, which is what pandas warns about.",
     "code": r"""df[df['status'] == 'open']['flag'] = True     # writes to a temporary copy
# SettingWithCopyWarning: a value is trying to be set on a copy of a slice"""},
    {"text": "Replace it with a single loc assignment, which writes to the original frame.",
     "code": r"""df.loc[df['status'] == 'open', 'flag'] = True"""},
    {"text": "Check whether the frame is itself a slice of another frame, in which case even loc writes into a copy and the parent stays unchanged.",
     "code": r"""open_orders = df[df['status'] == 'open'].copy()   # be explicit
open_orders.loc[:, 'flag'] = True
df.loc[open_orders.index, 'flag'] = True         # or write back deliberately"""},
    {"text": "Prove it with an assertion rather than by eye, and turn the warning into an error in CI so the pattern cannot come back.",
     "code": r"""assert df.loc[df['status'] == 'open', 'flag'].all()

# in a test or a script's entry point
import warnings, pandas as pd
warnings.simplefilter('error', pd.errors.SettingWithCopyWarning)"""},
   ],
   "final": "Chained indexing wrote to a copy. One loc assignment fixed it, and raising the warning as an error in CI keeps the next person from reintroducing it. It is worth saying out loud in review: if a line assigns into a selection, it is either a loc assignment or a bug, and there is no third case worth defending."},
  {"title": "The groupby that dropped a fifth of the rows",
  "problem": "A per region summary totals less than the overall total. The difference is about twenty percent, and nothing in the output looks wrong.",
   "steps": [
    {"text": "Count the missing keys in the grouping column. groupby drops rows with a null key by default, so they vanish without an error.",
     "code": r"""df['region'].isna().sum()            # 2,480 rows
df['region'].value_counts(dropna=False).head()"""},
    {"text": "Decide what a missing key means, then make it explicit: keep it as its own group, or fill it before grouping.",
     "code": r"""summary = df.groupby('region', dropna=False)['amount'].sum().reset_index()
# or: df['region'] = df['region'].fillna('unknown')"""},
    {"text": "Reconcile the totals as a check in the code, not in your head.",
     "code": r"""assert abs(summary['amount'].sum() - df['amount'].sum()) < 0.01, 'groupby lost rows'"""},
    {"text": "Look for the same class of loss elsewhere: a filter before the group, a join that dropped unmatched rows, or a mean whose denominator shrank because of nulls.",
     "code": r"""df.groupby('region', dropna=False).agg(rows=('amount', 'size'),
                                      present=('amount', 'count'))"""},
   ],
   "final": "Rows with a null region were dropped by default. dropna=False plus a total reconciliation check turns a quiet twenty percent loss into a failing assertion. The general shape of the check is to reconcile a total from the output against the same total from the input, because that one number catches nulls dropped, filters applied asymmetrically, and joins that lost rows."},
  {"title": "The 8 GB CSV that killed the machine",
  "problem": "A nightly job reads a 8 GB CSV with read_csv and dies with a memory error on a 16 GB box. Reducing the file is not an option; the job has to run nightly.",
   "steps": [
    {"text": "Read a sample and look at the dtypes and the memory each column uses. Most of the time two or three columns are the whole problem.",
     "code": r"""sample = pd.read_csv('events.csv', nrows=100_000)
sample.dtypes
sample.memory_usage(deep=True) / 1e6      # MB per column"""},
    {"text": "Cut at read time: only the columns the job needs, explicit dtypes, and categoricals for repeated strings.",
     "code": r"""cols = ['event_id', 'user_id', 'event', 'ts', 'value']
dtypes = {'event_id': 'int64', 'user_id': 'int64', 'event': 'category',
          'value': 'float32'}
df = pd.read_csv('events.csv', usecols=cols, dtype=dtypes, parse_dates=['ts'])"""},
    {"text": "If it still does not fit, process in chunks and aggregate as you go, so memory stays flat.",
     "code": r"""parts = []
for chunk in pd.read_csv('events.csv', usecols=cols, dtype=dtypes,
                         parse_dates=['ts'], chunksize=1_000_000):
    parts.append(chunk.groupby('event', observed=True)['value'].agg(['sum', 'count']))
result = pd.concat(parts).groupby(level=0).sum()"""},
    {"text": "Write the intermediate as Parquet and read that next time. The schema is kept, the file is smaller, and the nightly job stops re-parsing text.",
     "code": r"""df.to_parquet('events.parquet', index=False)
# next run reads columns without parsing, and only what it needs
pd.read_parquet('events.parquet', columns=['event', 'value'])"""},
   ],
   "final": "Column selection, dtypes and chunking took the job from a crash to a few hundred megabytes of working set, and Parquet removed the text parsing entirely. The size of the file was never the real number; the size of the frame was. The same reasoning applies to any pandas job that grows: the working set, not the file, is what has to fit in memory, and dtype choices are usually the cheapest way to shrink it."},
 ],
 "mistakes": [
  {"title": "Looping over rows with iterrows",
   "wrong": r"""for i, row in df.iterrows():
    df.at[i, 'total'] = row['price'] * row['qty']""",
   "right": r"""df['total'] = df['price'] * df['qty']""",
   "why": "iterrows builds a Series for every row, so a million row frame allocates a million objects and runs the multiplication in Python. It is often a hundred times slower than the vectorised version and it also loses dtypes, because a Series holding mixed types widens them. If a loop is genuinely needed, vectorise the arithmetic and keep the loop for orchestration. If a row by row step genuinely needs Python, the next best option is to build a list of results and construct a frame once, rather than assigning into the frame row by row, which is slow twice over."},
  {"title": "Chained indexing on an assignment",
   "wrong": r"""df[df['status'] == 'open']['flag'] = True""",
   "right": r"""df.loc[df['status'] == 'open', 'flag'] = True""",
   "why": "The first form selects, then assigns into whatever the selection returned, which may be a copy. Nothing raises, the frame is unchanged, and the bug survives review because the line looks right. One loc assignment writes into the original, and raising SettingWithCopyWarning as an error in CI stops the pattern coming back."},
  {"title": "Comparing to NaN with ==",
   "wrong": r"""df[df['amount'] == np.nan]        # always empty""",
   "right": r"""df[df['amount'].isna()]""",
   "why": "NaN is not equal to anything, including itself, so an equality test against it is always false and the filter returns nothing. The result is a silent empty frame rather than an error, which reads as no bad rows instead of no rows found. isna and notna are the comparisons that work, and they are also faster."},
  {"title": "Leaving repeated strings as object columns",
   "wrong": r"""df['region'].dtype        # object, a pointer and a string per row""",
   "right": r"""df['region'] = df['region'].astype('category')
df.memory_usage(deep=True).sum() / 1e6""",
   "why": "An object column stores a Python string per row plus pointers, so a column with eight distinct values in a million rows costs tens of megabytes and slows every groupby and sort. Categorical stores the distinct values once and an integer code per row. The cost is that new values need to be declared, which is a feature: it catches typos in the data. The conversion is worth doing early, right after the read, because it also tells you how many distinct values a column really has, which is often the first sign that a free text field has been used as a category."},
  {"title": "Joining without validating the keys",
   "wrong": r"""merged = orders.merge(regions, on='region_id', how='left')""",
   "right": r"""merged = orders.merge(regions, on='region_id', how='left',
                      validate='many_to_one', indicator=True)
assert len(merged) == len(orders)""",
   "why": "A duplicated key on the right hand side multiplies rows, and every sum and count downstream is wrong while the code runs clean. validate raises on the shape you did not expect, indicator shows where rows came from, and the length assertion catches the case where a join changed the grain of the table."},
 ],
 "interview": [
  {"q": "What is the difference between a Series and a DataFrame?",
   "a": "A Series is a labelled one dimensional array: values plus an index. A DataFrame is a set of Series sharing one index, so it is a labelled table with named columns. Both sit on NumPy arrays, which is why column operations are fast and row by row Python loops are not. In practice that means the fast path is always a column operation, and the slow path is always a function you wrote yourself, which is worth remembering when a pipeline is slow for no obvious reason."},
  {"q": "Why does the index matter, and when do you reset it?",
   "a": "The index is a label, not a row number, and pandas aligns on labels whenever objects are combined. Two Series with different indexes add into the union of labels with missing values, and a filtered frame keeps its original labels with gaps. Reset it when the labels mean nothing, keep it when they are a key, and pass index=False when writing unless the index is meaningful."},
  {"q": "Explain SettingWithCopyWarning and how you avoid it.",
   "a": "It means an assignment is being made on something that may be a copy of a slice, so the write may not reach the frame you think it does. The fix is a single loc assignment, df.loc[mask, col] = value, or an explicit .copy() when you want a separate frame. Raising the warning as an error in CI is the way to stop it recurring. It is also worth knowing that the warning is a heuristic: it appears when pandas cannot prove the object is a view, so its absence does not prove the assignment was safe."},
  {"q": "loc versus iloc?",
   "a": "loc selects by label, iloc by integer position. They only agree when the index is a clean range, which is why mixing them works in a notebook and breaks on real data. Use loc when the labels mean something, iloc when you mean the nth row, and never both in one expression."},
  {"q": "How does pandas represent missing values, and what goes wrong?",
   "a": "NaN for floats, pd.NA for nullable dtypes, None converted on the way in. A column with one NaN becomes float, so integer ids print with decimals. NaN is not equal to itself so equality filters return nothing. Aggregations skip missing values by default, which shrinks denominators silently. Nullable dtypes such as Int64, boolean and string exist to keep the column's meaning while carrying a real missing value. Switching a column to Int64 is usually a one line change and it removes a whole class of reporting bugs where ids print as decimals."},
  {"q": "When would you use transform instead of agg?",
   "a": "agg returns one row per group, which is what a summary needs. transform returns an object the same shape as the input, with the group statistic broadcast to every row, which is how you add a group mean as a column without a join. apply is the general fallback and the slowest, because pandas cannot vectorise the function you passed."},
  {"q": "How do you know a merge did not change your numbers?",
   "a": "Validate the key shape with validate, check the row count before and after, use indicator to see matched and unmatched rows, and assert the counts in the code. A duplicated key on either side changes the grain of the table, and every aggregate downstream is wrong without raising an error. The three checks together take a few lines and cover nearly every join problem that reaches a report."},
  {"q": "What makes a pandas operation slow, and what do you do about it?",
   "a": "Row by row Python, apply with a lambda, object columns, and repeated concatenation. The fixes are vectorised arithmetic, built in string and datetime accessors, categoricals for repeated values, smaller dtypes where the range allows, and building a list of frames then concatenating once rather than in a loop."},
  {"q": "A file does not fit in memory. What are your options?",
   "a": "Cut at read time with usecols and dtypes, process in chunks and aggregate as you go, convert the source to Parquet so later reads are columnar, or move the work to a database or a larger-than-memory engine. Adding RAM is the option that works once and fails again at the next data volume. Choosing between them is mostly a question of how often the job runs and how much of the data it actually needs."},
  {"q": "What do you check before shipping a pandas result to someone?",
   "a": "Row counts at each stage, a reconciliation of totals between the source and the output, the dtypes of the columns being written, and whether the index and float precision make sense in the format. Then a note of the pandas version and the input file, because a result nobody can reproduce is a rumour rather than a number."},
 ],
 "practice": [
  {"task": "Load a messy CSV with dates, missing values and a repeated string column. Declare dtypes and dates at read time, convert the string column to a category, and record the memory before and after.",
   "good": "No column is object unless it holds free text, dates are datetime, the memory number dropped and you can say by how much, and the read block is explicit enough that the next person does not have to guess what the file contains."},
  {"task": "Join two tables, deliberately introduce a duplicate key on the right, and watch the row count change. Then add validate and an assertion, and make the failure loud.",
   "good": "The fan out is visible as a count, validate raises with a clear message, and the assertion stops a run rather than shipping a doubled total."},
  {"task": "Take a groupby that drops null keys and a filter that loses unmatched rows. Reconcile the totals in code and show the assertion failing before the fix and passing after.",
   "good": "The output total matches the input total, dropna is an explicit decision, and the reconciliation is a line in the script rather than a check someone remembers to do."},
 ],
 "next": [
  ["Matplotlib", "matplotlib"],
  ["Tkinter", "tkinter"],
  ["Chart.js", "chartjs"],
 ],
}

COMPANY = [
 {"title": "A subscription analytics team's nightly reporting job",
  "context": "A team of four analysts runs a nightly job that reads billing and product events, builds a per account revenue and usage table, and writes it to a warehouse table that the dashboard reads.",
  "flow": [
   "The job reads only the columns it needs, with explicit dtypes and parsed dates",
   "It aggregates events per account and joins the account dimension with a validated key",
   "A reconciliation step compares row counts and totals against the source",
   "The result is written as Parquet and the dashboard queries the table"],
  "failures": [
   {"what": "One month's revenue came out roughly double for a set of accounts.",
    "why": "The account dimension table had duplicate rows for accounts that had changed plan, and the join multiplied their events.",
    "fix": "Added validate many_to_one to the merge, deduplicated the dimension to the latest row per account, and asserted the row count after the join."},
   {"what": "The job started failing with memory errors as event volume grew.",
    "why": "read_csv pulled every column into an object heavy frame, and the whole month was materialised before aggregation.",
    "fix": "Selected the needed columns, set dtypes and categoricals, processed in chunks and aggregated per chunk, and moved the intermediate to Parquet."},
   {"what": "A region disappeared from the report and nobody noticed for a week.",
    "why": "groupby dropped rows with a null region, and nothing compared the summary total against the input total.",
    "fix": "Grouped with dropna=False, mapped nulls to an explicit unknown bucket, and added a total reconciliation assertion that fails the job."},
  ],
  "question": "If this report is wrong, what in the job would tell us before a customer does?"},
 {"title": "A pricing team's ad hoc analysis that became a decision",
  "context": "A pricing analyst builds a churn and discount analysis in pandas, which is then used to set a discount policy, so the same code has to run again next quarter on new data.",
  "flow": [
   "The analyst pulls transactions and account attributes into two frames",
   "Cleaning is explicit: dtypes, dates, and the definition of an active account",
   "Cohorts are built with groupby and transform, and the effect is measured against a control group",
   "The output is written to a file with the row counts and the pandas version logged"],
  "failures": [
   {"what": "The analysis could not be reproduced a quarter later and the numbers differed.",
    "why": "The notebook had been edited in place, the input file had been overwritten, and nothing recorded which pandas version produced the result.",
    "fix": "Moved the analysis into a script with the input path as an argument, wrote a versioned output, and logged row counts and the pandas version at each stage."},
   {"what": "The discount effect looked strong until someone checked the control group.",
    "why": "The cohorts had been built after filtering out inactive accounts, which removed a different share of each group.",
    "fix": "Defined the population before any filtering, applied the same filter to both groups, and reported the row counts of each cohort alongside the effect."},
   {"what": "A column of numbers arrived as text and the sums silently came out as concatenated strings.",
    "why": "One stray value in the source made the column object dtype, and the aggregation did not raise.",
    "fix": "Coerced the column with pd.to_numeric(errors='coerce'), counted the coerced nulls, and added a dtype assertion before the aggregation."},
  ],
  "question": "What would a reviewer need in order to recompute this number from the raw files without asking you?"},
]

PROJECTS = [
 {"title": "A clean read and a memory report",
  "brief": "Load a messy CSV with explicit dtypes and dates, convert repeated strings to categories, and print the memory before and after with a short note on what changed.",
  "time": "",
  "stack": "read_csv, dtypes, categoricals, memory_usage",
  "steps": ["Inspect a sample with nrows and record the dtypes",
            "Reread with usecols, dtype, parse_dates and na_values",
            "Convert repeated string columns to category",
            "Measure memory before and after and write both numbers down"],
  "done": ["No unintended object columns",
           "Dates are datetime and ids are strings where they must be",
           "The memory saving is measured, not assumed"],
  "learn": ""},
 {"title": "A join with a guard rail",
  "brief": "Join orders to a dimension table, introduce a duplicate key on purpose, watch the row count change, then add validate and an assertion so the failure is loud.",
  "time": "",
  "stack": "merge, validate, indicator, assertions",
  "steps": ["Join without validation and compare row counts",
            "Find the duplicated key with duplicated(keep=False)",
            "Deduplicate deliberately and add validate many_to_one",
            "Assert the row count and the absence of unmatched rows"],
  "done": ["The fan out is visible as a number",
           "A duplicate key now raises instead of multiplying",
           "The assertion runs as part of the script"],
  "learn": ""},
 {"title": "A groupby that reconciles",
  "brief": "Build a per region summary from data with null keys, reconcile the total against the input, and make the check fail before the fix and pass after.",
  "time": "",
  "stack": "groupby, dropna, named aggregation, transform",
  "steps": ["Group by region with the default and compare totals",
            "Switch to dropna=False and name the aggregation outputs",
            "Add a total reconciliation assertion",
            "Add a per group row count next to the sum"],
  "done": ["Output total equals input total",
           "Null keys appear as their own group",
           "The reconciliation is a line in the code, not a habit"],
  "learn": ""},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "debugging", "fundamentals", "practical",
 "practical", "debugging", "practical", "practical", "system design",
]

DIAGRAMS = {
 "concept": {
  "Selection: loc, iloc, and the copy you did not ask for": {
   "svg": chain([
    {"t": "Frame", "s": "labels and values", "f": "index assumed to be a row number"},
    {"t": "Selection", "s": "loc by label, iloc by position", "f": "two bracket steps, a copy in between"},
    {"t": "Assignment", "s": "one step, one target", "f": "chained index writes to a temporary"},
    {"t": "Result", "s": "the frame you meant", "f": "unchanged frame, no error, silent bug"},
   ]),
   "caption": "One selection, one assignment. Two steps is where the copy appears.",
   "steps": steps(
    ("Start from the frame", "owns the data", "a frame with labels", "labels treated as positions"),
    ("Select once", "loc or iloc, not both", "a mask and a column", "chained brackets, copy returned"),
    ("Assign once", "writes into the original", "the value in the frame", "warning suppressed, nothing changed"),
    ("Verify", "assert the result", "a passing check", "eyeballed output that hides it"),
   ),
  },
  "Joins, and the duplicate key that doubles your numbers": {
   "svg": chain([
    {"t": "Left table", "s": "orders, one row each", "f": "grain already wrong before the join"},
    {"t": "Key", "s": "on, how, validate", "f": "duplicate key on the right side"},
    {"t": "Merge", "s": "fan out or match", "f": "row count grows, no error raised"},
    {"t": "Aggregate", "s": "sums and counts", "f": "doubled totals shipped as truth"},
   ]),
   "caption": "A join can change the grain of the table, and every number after it inherits that.",
   "steps": steps(
    ("Know the grain", "one row per what", "a stated key", "orders with two rows per id"),
    ("Check the keys", "uniqueness on each side", "a validated key", "duplicate region id in a lookup"),
    ("Join with a guard", "validate and indicator", "a frame of the expected length", "silent multiplication"),
    ("Reconcile", "counts before and after", "an assertion that passes", "totals that are wrong and plausible"),
   ),
  },
 },
 "company": {},
}

VIDEOS = {
 "Series, DataFrame, and the index": {
  "id": "KHoEbRH46Zk",
  "title": "NumPy vs Pandas",
  "channel": "IBM Technology",
  "length": "5:55",
  "views": "319K",
  "why": "Six minutes on what each library is for and why pandas sits on top of NumPy, which is the mental model this section assumes. Short, current enough, and it does not try to teach the API.",
 },
 "Loading: dtypes, dates and missing values at the door": {
  "id": "DkjCaAMBGWM",
  "title": "Learning Pandas for Data Analysis? Start Here.",
  "channel": "Rob Mulla",
  "length": "22:49",
  "views": "281K",
  "why": "A working analyst's take on how to start a real dataset: read it, look at dtypes, and check what is missing before doing anything else. Practical and current, from someone who uses pandas daily.",
 },
 "Selection: loc, iloc, and the copy you did not ask for": {
  "id": "EXIgjIBu4EU",
  "title": "Learn Pandas in 30 Minutes - Python Pandas Tutorial",
  "channel": "Tech With Tim",
  "length": "30:36",
  "views": "436K",
  "why": "Covers loc and iloc side by side, which is the fastest way to stop mixing them. It does not dwell on SettingWithCopy, so pair it with the section's notes on chained assignment.",
 },
 "Missing data, nullable types and the NaN that is not equal to itself": {
  "id": "2uvysYbKdjM",
  "title": "Complete Python Pandas Data Science Tutorial (2025 Updated Edition)",
  "channel": "Keith Galli",
  "length": "1:34:11",
  "views": "847K",
  "why": "A long, thorough cleaning walkthrough: nulls, types, dates and the decisions each one forces. The 2025 update means the API in it is current, and the length is the point if you want one reference.",
 },
 "GroupBy: split, apply, combine": {
  "id": "txMdrV1Ut64",
  "title": "Python Pandas Tutorial (Part 8): Grouping and Aggregating",
  "channel": "Corey Schafer",
  "length": "49:05",
  "views": "490K",
  "why": "The clearest explanation of split-apply-combine in the pool, including agg versus transform and why apply is slow. Older than the rest, and the mechanics have not changed.",
 },
 "Joins, and the duplicate key that doubles your numbers": {
  "id": "TPivN7tpdwc",
  "title": "Merging DataFrames in Pandas",
  "channel": "Alex The Analyst",
  "length": "22:09",
  "views": "209K",
  "why": "Walks through inner, left, right and outer merges with small examples you can follow. It does not cover validate or the fan out problem, so the guard rails in this section come from the docs rather than the video.",
 },
 "Speed and memory: vectorise, or move the work": {
  "id": "VXtjG_GzO7Q",
  "title": "Learn Pandas in 1 hour",
  "channel": "Bro Code",
  "length": "1:00:00",
  "views": "664K",
  "why": "A full hour of the API, useful for seeing the breadth of what exists. It is not a performance video, and nothing in this pool is, so the vectorisation and memory material here comes from measurement rather than from a tutorial.",
 },
 "Writing results out, and making the numbers reproducible": {
  "id": "VRmXto2YA2I",
  "title": "Group By and Aggregate Functions in Pandas",
  "channel": "Alex The Analyst",
  "length": "11:05",
  "views": "177K",
  "why": "Short and focused on producing a summary table, which is the step just before writing results out. Honest gap: no video here covers Parquet, dtypes on write, or reproducibility, so that part is documentation reading.",
 },
}

# the samples that used orders, regions or df now build them first
_SETUP = {
 0: "import pandas as pd\n\ns = pd.Series([10, 20, 30], index=['a', 'b', 'c'])\ndf = pd.DataFrame({\n    'region': ['north', 'south', 'north'],\n    'revenue': [120, 90, 150],\n})\n\n# the index is a label, and combining aligns on it\ns2 = pd.Series([1, 2], index=['b', 'c'])\ns + s2          # a: NaN, b: 21, c: 32   (label alignment, not position)\n\n# a filtered frame keeps its old labels\nnorth = df[df['region'] == 'north']      # index 0 and 2\nnorth.reset_index(drop=True, inplace=True)\n\n# write without the index unless it means something\ndf.to_csv('out.csv', index=False)",
 1: 'import numpy as np\nimport pandas as pd\n\nrng = np.random.default_rng(0)\norders = pd.DataFrame({\n    "order_id": np.arange(1, 1001),\n    "customer": rng.choice(["c1", "c2", "c3", "c4"], 1000),\n    "region": rng.choice(["west", "north", "south"], 1000),\n    "amount": rng.gamma(2, 500, 1000).round(2),\n    "placed_at": pd.date_range("2026-01-01", periods=1000, freq="6h"),\n})\nregions = pd.DataFrame({"region": ["west", "north", "south"],\n                        "manager": ["Asha", "Ravi", "Meera"]})\ndf = orders.copy()\n\ndef process(frame):\n    return frame.assign(month=frame["placed_at"].dt.to_period("M"))\n\nimport pandas as pd\n\ndf = pd.read_csv(\n    \'orders.csv\',\n    usecols=[\'order_id\', \'customer_id\', \'created_at\', \'amount\', \'status\'],\n    dtype={\'order_id\': \'string\', \'customer_id\': \'string\', \'amount\': \'float64\'},\n    parse_dates=[\'created_at\'],\n    na_values=[\'\', \'-\', \'NULL\', \'null\'],\n    keep_default_na=True,\n)\n\ndf.dtypes\ndf[\'status\'] = df[\'status\'].astype(\'category\')     # small set of values\n\n# parquet keeps the schema, so nothing is inferred twice\ndf.to_parquet(\'orders.parquet\', index=False)\nfast = pd.read_parquet(\'orders.parquet\')',
 2: 'import numpy as np\nimport pandas as pd\n\nrng = np.random.default_rng(0)\norders = pd.DataFrame({\n    "order_id": np.arange(1, 1001),\n    "customer": rng.choice(["c1", "c2", "c3", "c4"], 1000),\n    "region": rng.choice(["west", "north", "south"], 1000),\n    "amount": rng.gamma(2, 500, 1000).round(2),\n    "placed_at": pd.date_range("2026-01-01", periods=1000, freq="6h"),\n})\nregions = pd.DataFrame({"region": ["west", "north", "south"],\n                        "manager": ["Asha", "Ravi", "Meera"]})\ndf = orders.copy()\n\ndef process(frame):\n    return frame.assign(month=frame["placed_at"].dt.to_period("M"))\n\n# by label and by position\ndf.loc[df[\'amount\'] > 100, [\'order_id\', \'amount\']]\ndf.iloc[0:10, 0:3]\n\n# chained indexing: the assignment may hit a copy\ndf[df[\'status\'] == \'open\'][\'amount\'] = 0        # SettingWithCopyWarning, no effect\n\n# one step, one assignment, no ambiguity\ndf.loc[df[\'status\'] == \'open\', \'amount\'] = 0\n\n# an explicit copy when you want a separate frame\nopen_orders = df.loc[df[\'status\'] == \'open\'].copy()\n\n# setting a value on a slice of a copy is still a mistake: go back to the parent\nopen_orders.loc[:, \'flag\'] = True               # fine, it is a real frame',
 3: "import numpy as np, pandas as pd\n\ndf['amount'].isna().sum()             # count missing\ndf['amount'].fillna(0)                # replace\ndf['amount'].dropna()                 # drop rows\n\n# NaN never equals itself: use isna, not ==\ndf[df['amount'] == np.nan]            # empty, always\ndf[df['amount'].isna()]               # what you meant\n\n# nullable dtypes keep integers as integers\ndf['count'] = df['count'].astype('Int64')      # capital I: nullable\ndf['name'] = df['name'].astype('string')       # nullable string\n\n# aggregation skips missing values: check the denominator\ndf.groupby('region')['amount'].agg(['sum', 'count', 'mean'])",
 4: 'import numpy as np\nimport pandas as pd\n\nrng = np.random.default_rng(0)\norders = pd.DataFrame({\n    "order_id": np.arange(1, 1001),\n    "customer": rng.choice(["c1", "c2", "c3", "c4"], 1000),\n    "region": rng.choice(["west", "north", "south"], 1000),\n    "amount": rng.gamma(2, 500, 1000).round(2),\n    "placed_at": pd.date_range("2026-01-01", periods=1000, freq="6h"),\n})\nregions = pd.DataFrame({"region": ["west", "north", "south"],\n                        "manager": ["Asha", "Ravi", "Meera"]})\ndf = orders.copy()\n\ndef process(frame):\n    return frame.assign(month=frame["placed_at"].dt.to_period("M"))\n\n# one row per group, named columns\nsummary = df.groupby(\'region\', dropna=False).agg(\n    orders=(\'order_id\', \'count\'),\n    revenue=(\'amount\', \'sum\'),\n    avg_order=(\'amount\', \'mean\'),\n).reset_index()\n\n# same shape as the input: add a group statistic as a column\ndf[\'region_mean\'] = df.groupby(\'region\')[\'amount\'].transform(\'mean\')\ndf[\'share\'] = df[\'amount\'] / df[\'region_mean\']\n\n# multiple keys, multiple functions\ndf.groupby([\'region\', \'status\'])[\'amount\'].agg([\'sum\', \'mean\', \'count\'])\n\n# apply: flexible and slow, reach for it last\ndf.groupby(\'region\').apply(lambda g: g.nlargest(3, \'amount\'))',
 5: 'import numpy as np\nimport pandas as pd\n\nrng = np.random.default_rng(0)\norders = pd.DataFrame({\n    "order_id": np.arange(1, 1001),\n    "customer": rng.choice(["c1", "c2", "c3", "c4"], 1000),\n    "region": rng.choice(["west", "north", "south"], 1000),\n    "amount": rng.gamma(2, 500, 1000).round(2),\n    "placed_at": pd.date_range("2026-01-01", periods=1000, freq="6h"),\n})\nregions = pd.DataFrame({"region": ["west", "north", "south"],\n                        "manager": ["Asha", "Ravi", "Meera"]})\ndf = orders.copy()\n\ndef process(frame):\n    return frame.assign(month=frame["placed_at"].dt.to_period("M"))\n\n# validate is the guard that stops a silent fan out\nmerged = orders.merge(\n    regions[[\'region_id\', \'region_name\']],\n    on=\'region_id\', how=\'left\', validate=\'many_to_one\', indicator=True,\n)\n\nlen(orders), len(merged)          # compare before and after\nmerged[\'_merge\'].value_counts()   # both, left_only, right_only\n\n# duplicate keys on the right side: this is the bug, not the fix\nregions.duplicated(subset=\'region_id\').sum()   # should be 0\n\n# reshape: long to wide, and back\nwide = df.pivot_table(index=\'region\', columns=\'month\', values=\'amount\', aggfunc=\'sum\')\nlong = wide.reset_index().melt(id_vars=\'region\', var_name=\'month\', value_name=\'amount\')',
 6: 'import numpy as np\nimport pandas as pd\n\nrng = np.random.default_rng(0)\norders = pd.DataFrame({\n    "order_id": np.arange(1, 1001),\n    "customer": rng.choice(["c1", "c2", "c3", "c4"], 1000),\n    "region": rng.choice(["west", "north", "south"], 1000),\n    "amount": rng.gamma(2, 500, 1000).round(2),\n    "placed_at": pd.date_range("2026-01-01", periods=1000, freq="6h"),\n})\nregions = pd.DataFrame({"region": ["west", "north", "south"],\n                        "manager": ["Asha", "Ravi", "Meera"]})\ndf = orders.copy()\n\ndef process(frame):\n    return frame.assign(month=frame["placed_at"].dt.to_period("M"))\n\n# slow: one Series per row\nfor i, row in df.iterrows():\n    df.at[i, \'total\'] = row[\'price\'] * row[\'qty\']\n\n# fast: one vectorised operation\ndf[\'total\'] = df[\'price\'] * df[\'qty\']\n\n# conditionals without a loop\nimport numpy as np\ndf[\'tier\'] = np.where(df[\'total\'] > 1000, \'gold\', \'standard\')\n\n# memory: repeated strings become codes\ndf[\'region\'] = df[\'region\'].astype(\'category\')\ndf.memory_usage(deep=True).sum() / 1e6      # megabytes, before and after\n\n# too big for memory: chunk it\nfor chunk in pd.read_csv(\'big.csv\', chunksize=500_000):\n    process(chunk)',
 7: "# out: parquet for pipelines, csv for people\nout.to_parquet('report.parquet', index=False)\nout.to_csv('report.csv', index=False, float_format='%.2f')\n\n# row counts at each stage: the cheapest correctness check there is\nprint('raw', len(raw), 'filtered', len(filtered), 'joined', len(joined))\n\n# types survive parquet, not csv\njoined.dtypes.to_dict()\n\n# pin the version in the environment file, and say which one produced the file\nimport pandas as pd\nprint(pd.__version__)",
}
for _i, _code in _SETUP.items():
    PAGE["concepts"][_i]["code"] = _code

# One shared frame for every sample on this page: it carries the columns each block
# needs (status, price, region_id) so the code runs without a file on disk.
_SETUP = '''import numpy as np
import pandas as pd

rng = np.random.default_rng(0)
n = 1000
orders = pd.DataFrame({
    "order_id": np.arange(1, n + 1),
    "customer": rng.choice(["c1", "c2", "c3", "c4"], n),
    "region_id": rng.integers(1, 4, n),
    "status": rng.choice(["paid", "shipped", "refunded"], n, p=[0.6, 0.3, 0.1]),
    "amount": rng.gamma(2, 500, n).round(2),
    "price": rng.gamma(2, 400, n).round(2),
    "qty": rng.integers(1, 5, n),
    "placed_at": pd.date_range("2026-01-01", periods=n, freq="6h"),
})
regions = pd.DataFrame({"region_id": [1, 2, 3],
                        "region_name": ["west", "north", "south"],
                        "manager": ["Asha", "Ravi", "Meera"]})
df = orders.copy()
out = orders.groupby("region_id", as_index=False)["amount"].sum()

def process(frame):
    return frame.assign(month=frame["placed_at"].dt.to_period("M"))
'''

for _c in PAGE["concepts"]:
    _code = _c["code"]
    # drop the file read and the bespoke frames; the shared setup supplies them
    _code = _code.replace('df = pd.read_csv("orders.csv", parse_dates=["placed_at"])',
                          'df = orders.copy()')
    _code = _code.replace('orders = pd.read_csv("orders.csv")', 'orders = orders.copy()')
    if "rng = np.random.default_rng(0)" not in _code:
        _code = _SETUP + "\n" + _code
    _c["code"] = _code

_NEW_SETUP = '''import numpy as np
import pandas as pd

rng = np.random.default_rng(0)
n = 1000
orders = pd.DataFrame({
    "order_id": np.arange(1, n + 1),
    "customer": rng.choice(["c1", "c2", "c3", "c4"], n),
    "region_id": rng.integers(1, 4, n),
    "status": rng.choice(["paid", "shipped", "refunded"], n, p=[0.6, 0.3, 0.1]),
    "amount": rng.gamma(2, 500, n).round(2),
    "price": rng.gamma(2, 400, n).round(2),
    "qty": rng.integers(1, 5, n),
    "count": rng.integers(1, 5, n),
    "placed_at": pd.date_range("2026-01-01", periods=n, freq="6h"),
})
regions = pd.DataFrame({"region_id": [1, 2, 3],
                        "region_name": ["west", "north", "south"],
                        "manager": ["Asha", "Ravi", "Meera"]})
df = orders.copy()
out = orders.groupby("region_id", as_index=False)["amount"].sum()

def process(frame):
    return frame.assign(month=frame["placed_at"].dt.to_period("M"))
'''

_OLD_END = '    return frame.assign(month=frame["placed_at"].dt.to_period("M"))\n'

for _c in PAGE["concepts"]:
    _code = _c["code"]
    if _OLD_END in _code:
        _code = _code.split(_OLD_END, 1)[1]
    _code = _code.replace('df = pd.read_csv("orders.csv", parse_dates=["placed_at"])', 'df = orders.copy()')
    _code = _code.replace('orders = pd.read_csv("orders.csv")', 'orders = orders.copy()')
    _c["code"] = _NEW_SETUP + _code

# concept 1 loads a file; it now works on the frame in memory
PAGE["concepts"][1]["code"] = PAGE["concepts"][1]["code"].replace(
    'pd.read_csv("orders.csv", parse_dates=["placed_at"])', 'orders.copy()')

# concept 7 wrote parquet, which needs an optional dependency; csv is enough to show the point
PAGE["concepts"][7]["code"] = PAGE["concepts"][7]["code"].replace('to_parquet("out.parquet")', 'to_csv("out.csv", index=False)')
PAGE["concepts"][7]["code"] = PAGE["concepts"][7]["code"].replace('read_parquet("out.parquet")', 'read_csv("out.csv")')

# widen the shared frame: some samples use region names and a customer name column
_NEW_SETUP = _NEW_SETUP.replace(
    '    "region_id": rng.integers(1, 4, n),',
    '    "region_id": rng.integers(1, 4, n),\n    "region": rng.choice(["west", "north", "south"], n),\n    "name": rng.choice(["Asha", "Ravi", "Meera", "Dev"], n),')

for _c in PAGE["concepts"]:
    _code = _c["code"]
    if _OLD_END in _code:
        _code = _code.split(_OLD_END, 1)[1]
    _c["code"] = _NEW_SETUP + _code

# concept 1: read the frame instead of a file, and use csv for the round trip
_c1 = PAGE["concepts"][1]["code"]
_c1 = _c1.replace("df = pd.read_csv(\n    'orders.csv',", "df = orders.copy()\n_unused = (")
_c1 = _c1.replace("df.to_parquet('orders.parquet', index=False)", "df.to_csv('orders.csv', index=False)")
_c1 = _c1.replace("fast = pd.read_parquet('orders.parquet')", "fast = pd.read_csv('orders.csv', parse_dates=['placed_at'])")
PAGE["concepts"][1]["code"] = _c1

# concept 7: csv only, so the sample does not need an optional parquet engine
_c7 = PAGE["concepts"][7]["code"]
_c7 = _c7.replace("out.to_parquet('report.parquet', index=False)\n", "")
_c7 = _c7.replace("# out: parquet for pipelines, csv for people", "# out: csv for people, parquet for pipelines when the engine is installed")
PAGE["concepts"][7]["code"] = _c7

_NEW_SETUP = _NEW_SETUP.replace(
    '    "status": rng.choice(["paid", "shipped", "refunded"], n, p=[0.6, 0.3, 0.1]),',
    '    "status": rng.choice(["paid", "open", "refunded"], n, p=[0.6, 0.3, 0.1]),')
_NEW_SETUP = _NEW_SETUP.replace(
    'df = orders.copy()',
    'df = process(orders)\nraw = orders.copy()') if 'def process' not in _NEW_SETUP else _NEW_SETUP
_NEW_SETUP = _NEW_SETUP + "\ndf = process(orders)\nraw = orders.copy()\n"

for _c in PAGE["concepts"]:
    _code = _c["code"]
    if _OLD_END in _code:
        _code = _code.split(_OLD_END, 1)[1]
    _c["code"] = _NEW_SETUP + _code

# concept 1: drop the leftover read_csv argument block and read the frame instead
_c1 = PAGE["concepts"][1]["code"]
_start = _c1.find("_unused = (")
if _start >= 0:
    _end = _c1.find(")\n", _start) + 2
    _c1 = _c1[:_start] + _c1[_end:]
_c1 = _c1.replace("import pandas as pd\n\ndf = orders.copy()", "df = orders.copy()")
PAGE["concepts"][1]["code"] = _c1

# concept 6: chunk the frame in memory instead of a file that does not exist
_c6 = PAGE["concepts"][6]["code"]
_c6 = _c6.replace("for chunk in pd.read_csv('big.csv', chunksize=500_000):",
                  "for chunk in (orders.iloc[i:i + 250] for i in range(0, len(orders), 250)):")
PAGE["concepts"][6]["code"] = _c6

_c7 = PAGE["concepts"][7]["code"]
if "filtered = " not in _c7:
    _c7 = _c7.replace("raw = orders.copy()", "raw = orders.copy()\nfiltered = raw[raw['status'] == 'paid'].copy()")
PAGE["concepts"][7]["code"] = _c7

_c7 = PAGE["concepts"][7]["code"]
_c7 = _c7.replace("filtered = raw[raw['status'] == 'paid'].copy()",
                  "filtered = raw[raw['status'] == 'paid'].copy()\njoined = filtered.merge(regions, on='region_id', how='left')")
PAGE["concepts"][7]["code"] = _c7
