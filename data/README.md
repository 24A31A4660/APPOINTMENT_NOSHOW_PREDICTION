# Dataset Setup

**SlotWise** trains and evaluates on the **Medical Appointment No Shows** dataset (`KaggleV2-May-2016.csv`), which contains 110,527 historical appointment records (April 29, 2016 – June 8, 2016) from Vitória, Espírito Santo, Brazil.

Because the raw file is ~10.2 MB and excluded from version control in `.gitignore`, download it separately before running training or date-filtered dashboard analytics:

1. Download `KaggleV2-May-2016.csv` from Kaggle:  
   https://www.kaggle.com/datasets/joniarroba/noshowappointments
2. Save it to:
   ```text
   data/raw/KaggleV2-May-2016.csv
   ```
3. Run the training pipeline (quick or full mode):
   ```bash
   python -m ml.train --csv data/raw/KaggleV2-May-2016.csv --quick
   ```
4. Regenerate the committed aggregate summary used when the raw CSV is absent (e.g. Render/Vercel deploys):
   ```bash
   python -m scripts.generate_dataset_summary
   ```
   This writes `reports/metrics/dataset_summary.json` (cohort totals, age buckets, condition rates, and weekday counts — **aggregates only, zero patient rows or IDs**). Note that `reports/metrics/test_predictions.csv` is likewise committed only in aggregated histogram + summary form (no per-row identifiers).

## Attribution & License

- **Dataset:** AQUINO, J. I. (2016). Medical Appointment No Shows — Vitória-ES, Brazil.
- **License:** CC0 Public Domain.
- **Database Files:** Local SQLite files (`data/auth.db` and `data/appointments.db`) are created automatically at runtime and ignored by Git. All demo accounts and synthetic test records use fictitious identifiers only and contain zero real patient PII.
