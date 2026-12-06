## Usage of process.py
    
convert Natural Gas price data to a data package resource
    
### Reqirements

Data preperation requires Python 3.

### Processing

Run the following script from this directory to download and process the data:

```bash
make
```

The processed data is output to ../data

New rows are merged onto the existing CSVs, so a date is never dropped because EIA's file left it out (EIA sometimes serves a daily file with years missing). Before committing, the workflow runs `python3 scripts/validate.py`, which fails if any committed date has disappeared, the row count drops, or the files don't match `datapackage.json`.
