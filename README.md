# Zippto Night Owl: are late-night orders making or losing money?

**Losing:** -Rs 21.52 contribution per night order, against +Rs 97.17 per day order (since 28 Sep 2026).

- Live dashboard: ADD_STREAMLIT_LINK_HERE
- Report: [report.pdf](report.pdf)
- CFO memo (1 page): [cfo_memo.pdf](cfo_memo.pdf)
- Answer table with queries: [answers.md](answers.md)

## Files
| File | What it does |
|---|---|
| `01_clean.sql` | Cleaning pipeline (DuckDB) |
| `02_answers.sql` | The 12 questions |
| `03_unit_economics.sql` | Margin by hour band, city, store, week |
| `run.py` | Runs the SQL, checks the results, writes `orders_clean.parquet` |
| `experiment.py` | Experiment readout, pricing scenarios, bonus analyses |
| `verify.py` | Independent pandas re-computation of the 12 answers |
| `app.py` | Streamlit dashboard |
| `build_report.py` | Builds the two PDFs |

The CSV files here are the dataset's small inputs or outputs of the scripts.

## Reproduce
Put `orders.csv` (or a zip of it named `orders*.zip`) from the competition dataset in this folder, then:

```
pip install -r requirements.txt
python run.py && python experiment.py && python verify.py && python build_report.py
streamlit run app.py
```
