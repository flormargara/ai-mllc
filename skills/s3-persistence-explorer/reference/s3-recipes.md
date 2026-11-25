# Reference: aws s3 recipes

Read-only recipes. Only `aws s3 ls` and `aws s3 cp s3://... <local>` (download) are ever
used. Never `cp` to an `s3://` destination, never `mv`, `rm`, or `sync` into a bucket.

Buckets: `prod` = `pr-ueno-prod-sagemaker`, `dev` = `pr-ueno-exp-sagemaker`. Base prefix
`ml-projects/<project>/`. Set once to keep commands short:

```
BK=s3://pr-ueno-prod-sagemaker/ml-projects   # use pr-ueno-exp-sagemaker for dev
P=pr-income-inbank
```

## Map a project

```
aws s3 ls $BK/$P/                       # top level: persistencia/ artifacts/ pipelines/ *_pipeline/
aws s3 ls $BK/$P/persistencia/          # run folders (+ vX.Y/ if versioned)
```

Match what you see against `persistence-layouts.md`: `<counter>-<YYYYMMDDHHMM>` (framework
run; `m...` = monitoring), `vX.Y/<date>` (versioned), or `<name>/<date>/` (ad-hoc).

## List projects

```
aws s3 ls $BK/ | awk '{print $2}' | sed 's:/$::' | sort
aws s3 ls $BK/ | grep -i income
```

## List / inspect runs

```
aws s3 ls $BK/$P/persistencia/               # runs sort lexically -> chronologically
aws s3 ls $BK/$P/persistencia/v2.0/          # drill into a version folder
aws s3 ls $BK/$P/persistencia/<run>/ --recursive --human-readable --summarize
```

`--summarize` gives object count + total size; the recursive keys reveal flat (all files
at the run root) vs nested-by-concern (`datasets/ models/ tests/ predictions/`).

Compare a last-good vs first-bad run:

```
aws s3 ls $BK/$P/persistencia/v2.0/20260605/ --recursive --human-readable
aws s3 ls $BK/$P/persistencia/v2.0/20260701/ --recursive --human-readable
```

## Production baseline (what monitoring compares against)

```
aws s3 ls $BK/$P/artifacts/ --recursive --human-readable
```

Look for `model.tar.gz`, `training_data/`, and any `production/.../training_data/`.

## Find data by name (grep)

```
aws s3 ls $BK/$P/persistencia/ --recursive | grep -i predictions
aws s3 ls $BK/$P/persistencia/ --recursive | grep -i inference-out   # ad-hoc *-hist/
```

## Resolve config paths (repo vs deployed)

The deployed config lives in S3; the repo config is in the working tree. Read both and
compare -- a config still naming `v1.0/{}` while runs land in `v2.0/<date>/` is real drift.

```
aws s3 cp $BK/$P/pipelines/config.yml -            # print deployed config to stdout
cat pipelines/config.yml                            # repo config
```

The `{}` placeholder in `S3_*` paths is replaced by the run_id at execution time. To see a
concrete path, substitute by hand, e.g. `.../persistencia/v1.0/{}/datasets/` with run_id
`20260701` -> `.../persistencia/v1.0/20260701/datasets/`. Pull just the S3 lines with:

```
aws s3 cp $BK/$P/pipelines/config.yml - | grep -nE 's3://|VERSION|_PATH'
```

## Download a file to inspect locally

```
aws s3 cp $BK/$P/persistencia/v2.0/20260701/tests/metrics_performance.csv /tmp/inspect/
aws s3 cp $BK/$P/persistencia/<run>/ /tmp/inspect/<run>/ --recursive   # a whole run
```

Download only. The destination is always local; the source is always `s3://`.
