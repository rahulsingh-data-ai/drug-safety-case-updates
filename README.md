# Drug safety case updates

A follow-up arrives after a case has already been closed. Its version identifies it as an earlier update. This local pipeline keeps the late version in the case history while the current case still shows the closure.

## Run the sample

Use Python 3.9 or later from this directory. Python and SQLite handle the full example. The input contains invented case IDs and administrative workflow states.

```sh
python3 load_cases.py --db cases.sqlite
python3 load_cases.py --db cases.sqlite
python3 -m unittest -v
```

On the first run against a new database, five delivered rows produce four distinct versions and one replay. On the second run, all five rows are replays. The command prints the current cases and ordered version history as JSON.

| Case | Version history | Current status |
| --- | --- | --- |
| DEMO-01 | 1 open, 2 in_review, 3 closed | closed |
| DEMO-02 | 1 open | open |

## How updates are resolved

- The fictional source assigns a positive version number to each full case snapshot. The greatest version is current, even when deliveries arrive out of sequence.
- A repeated case ID and version with the same status counts as a replay. The history retains the earliest observed receipt timestamp.
- Two statuses for the same case and version are ambiguous. The loader rejects the whole delivery and preserves the previously committed history.

Inspect [the schema and current-state view](schema.sql) or load another file with `--input path/to/delivery.csv`. This portfolio example models version handling with synthetic records and makes no clinical decisions.
