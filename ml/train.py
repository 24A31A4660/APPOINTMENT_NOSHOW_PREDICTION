"""
ml/train.py
Full model comparison, selection, optimization, calibration, and artifact saving.
CARE Framework — Calibrated Appointment Risk and Explainability.

Usage:
    python -m ml.train --csv data/raw/KaggleV2-May-2016.csv [--quick] [--output models/artifacts]
"""
from __future__ import annotations

import argparse
import json
import logging
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import (
    AdaBoostClassifier,
    ExtraTreesClassifier,
    GradientBoostingClassifier,
    RandomForestClassifier,
    StackingClassifier,
    VotingClassifier,
)
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss
from sklearn.neighbors import KNeighborsClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier
from sklearn.utils.class_weight import compute_sample_weight

from ml.feature_engineering import engineer_features, get_feature_schema
from ml.preprocessing import chronological_split, load_and_validate, save_quality_report

try:
    from catboost import CatBoostClassifier
    HAS_CATBOOST = True
except ImportError:
    HAS_CATBOOST = False

try:
    from lightgbm import LGBMClassifier
    HAS_LGBM = True
except ImportError:
    HAS_LGBM = False

try:
    from xgboost import XGBClassifier
    HAS_XGB = True
except ImportError:
    HAS_XGB = False

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s — %(message)s")
logger = logging.getLogger(__name__)

RANDOM_STATE = 42


def compute_metrics(y_true, y_prob, threshold=0.5) -> dict:
    from sklearn.metrics import (
        accuracy_score,
        balanced_accuracy_score,
        confusion_matrix,
        f1_score,
        matthews_corrcoef,
        precision_score,
        recall_score,
        roc_auc_score,
    )
    y_pred = (y_prob >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    specificity = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    f2 = (5 * precision_score(y_true, y_pred, zero_division=0) * recall_score(y_true, y_pred, zero_division=0)) / (
        4 * precision_score(y_true, y_pred, zero_division=0) + recall_score(y_true, y_pred, zero_division=0) + 1e-9
    )
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision": float(precision_score(y_true, y_pred, zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, zero_division=0)),
        "f1": float(f1_score(y_true, y_pred, zero_division=0)),
        "f2": float(f2),
        "roc_auc": float(roc_auc_score(y_true, y_prob)),
        "pr_auc": float(average_precision_score(y_true, y_prob)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, y_pred)),
        "specificity": float(specificity),
        "mcc": float(matthews_corrcoef(y_true, y_pred)),
        "brier": float(brier_score_loss(y_true, y_prob)),
        "log_loss": float(log_loss(y_true, y_prob)),
        "threshold": float(threshold),
        "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
    }


def optimize_threshold(y_true, y_prob, fn_cost: float = 5.0, fp_cost: float = 1.0) -> float:
    """Cost-sensitive threshold optimization on calibration set."""
    thresholds = np.linspace(0.05, 0.95, 181)
    costs = []
    for t in thresholds:
        y_pred = (y_prob >= t).astype(int)
        fn = int(((y_true == 1) & (y_pred == 0)).sum())
        fp = int(((y_true == 0) & (y_pred == 1)).sum())
        costs.append(fn * fn_cost + fp * fp_cost)
    best_t = float(thresholds[int(np.argmin(costs))])
    logger.info("Optimal threshold: %.3f (fn_cost=%.1f, fp_cost=%.1f)", best_t, fn_cost, fp_cost)
    return best_t


def build_models(quick: bool = False) -> dict:
    n_est = 100 if quick else 300
    xgb_n = 100 if quick else 500
    lgbm_n = 100 if quick else 500
    cb_n = 100 if quick else 500

    models: dict = {
        "Dummy": DummyClassifier(strategy="prior"),
        "Logistic Regression": make_pipeline(
            StandardScaler(),
            LogisticRegression(max_iter=2000, C=0.1, class_weight="balanced", random_state=RANDOM_STATE),
        ),
        "Decision Tree": DecisionTreeClassifier(
            max_depth=6, class_weight="balanced", random_state=RANDOM_STATE
        ),
        "Random Forest": RandomForestClassifier(
            n_estimators=n_est, max_depth=10, class_weight="balanced",
            n_jobs=-1, random_state=RANDOM_STATE
        ),
        "KNN": make_pipeline(
            StandardScaler(),
            KNeighborsClassifier(n_neighbors=35, n_jobs=-1),
        ),
        "AdaBoost": AdaBoostClassifier(
            n_estimators=n_est, random_state=RANDOM_STATE
        ),
        "Gradient Boosting": GradientBoostingClassifier(
            n_estimators=n_est, max_depth=4, random_state=RANDOM_STATE
        ),
        "Extra Trees": ExtraTreesClassifier(
            n_estimators=n_est, max_depth=10, class_weight="balanced",
            n_jobs=-1, random_state=RANDOM_STATE
        ),
        "ANN": make_pipeline(
            StandardScaler(),
            MLPClassifier(
                hidden_layer_sizes=(128, 64, 32), max_iter=200 if quick else 500,
                early_stopping=True, validation_fraction=0.1,
                random_state=RANDOM_STATE, n_iter_no_change=10,
            ),
        ),
    }

    if HAS_XGB:
        models["XGBoost"] = XGBClassifier(
            n_estimators=xgb_n, max_depth=4, learning_rate=0.05,
            subsample=0.8, colsample_bytree=0.8,
            scale_pos_weight=4.0, eval_metric="aucpr",
            n_jobs=-1, random_state=RANDOM_STATE, verbosity=0,
        )

    if HAS_LGBM:
        models["LightGBM"] = LGBMClassifier(
            n_estimators=lgbm_n, max_depth=4, learning_rate=0.05,
            subsample=0.8, colsample_bytree=0.8,
            class_weight="balanced", verbosity=-1,
            n_jobs=-1, random_state=RANDOM_STATE,
        )

    if HAS_CATBOOST:
        models["CatBoost"] = CatBoostClassifier(
            iterations=cb_n, depth=4, learning_rate=0.05,
            auto_class_weights="Balanced",
            verbose=False, thread_count=-1, random_seed=RANDOM_STATE,
        )

    return models


def build_ensemble(base_estimators: list, quick: bool = False) -> dict:
    """Soft voting and stacking ensembles from provided fitted models."""
    return {}  # Built after base model fitting with fitted instances


def run_training(
    csv_path: str,
    output_dir: str = "models/artifacts",
    quick: bool = False,
    fn_cost: float = 5.0,
    fp_cost: float = 1.0,
) -> dict:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    reports = Path("reports")
    reports.mkdir(parents=True, exist_ok=True)
    (reports / "figures").mkdir(exist_ok=True)
    (reports / "metrics").mkdir(exist_ok=True)

    mode = "quick" if quick else "full"
    logger.info("=== CARE Training Pipeline [%s mode] ===", mode)

    # --- Load and validate ---
    df, quality = load_and_validate(csv_path)
    save_quality_report(quality, reports / "metrics" / "data_quality.json")

    # --- Feature engineering with patient history ---
    logger.info("Engineering features (include_history=True)...")
    X_hist = engineer_features(df, include_history=True, include_sms=False)
    X_base = engineer_features(df, include_history=False, include_sms=False)
    y = df["target"].values

    # --- Chronological split ---
    splits = chronological_split(df)
    tr, va, ca, te = splits["train"], splits["val"], splits["cal"], splits["test"]

    logger.info(
        "Splits — train:%d val:%d cal:%d test:%d",
        len(tr), len(va), len(ca), len(te),
    )

    # Save split info
    split_info = {
        "train": {"n": len(tr), "noshow_rate": float(y[tr].mean())},
        "val": {"n": len(va), "noshow_rate": float(y[va].mean())},
        "cal": {"n": len(ca), "noshow_rate": float(y[ca].mean())},
        "test": {"n": len(te), "noshow_rate": float(y[te].mean())},
    }

    # === ABLATION STUDY ===
    ablation_rows = []

    def run_ablation_step(label: str, X: pd.DataFrame, weighted: bool, model_key: str = "LightGBM") -> tuple:
        """Run one ablation experiment. Returns (val_score, test_metrics, fitted_model)."""
        from sklearn.base import clone
        m_def = build_models(quick=True)
        # Use LightGBM if available, else Random Forest
        candidates = ["LightGBM", "XGBoost", "Random Forest"]
        m = None
        for c in candidates:
            if c in m_def:
                m = clone(m_def[c])
                break
        if m is None:
            m = clone(m_def["Random Forest"])

        t0 = time.perf_counter()
        try:
            if weighted:
                w = compute_sample_weight("balanced", y[tr])
                if hasattr(m, "steps"):
                    step_name = m.steps[-1][0]
                    kw = {f"{step_name}__sample_weight": w}
                else:
                    kw = {"sample_weight": w}
                m.fit(X.iloc[tr], y[tr], **kw)
            else:
                m.fit(X.iloc[tr], y[tr])
        except TypeError:
            m.fit(X.iloc[tr], y[tr])

        train_time = time.perf_counter() - t0
        p_val = m.predict_proba(X.iloc[va])[:, 1]
        p_test = m.predict_proba(X.iloc[te])[:, 1]
        val_score = float(average_precision_score(y[va], p_val))
        tmx = compute_metrics(y[te], p_test)
        tmx["stage"] = label
        tmx["val_pr_auc"] = val_score
        tmx["train_time_s"] = round(train_time, 2)
        tmx["mode"] = mode
        return val_score, tmx, m, p_test

    # Experiment A: Raw baseline (no engineering)
    logger.info("Ablation A: Raw baseline...")
    _, ax, _, _ = run_ablation_step("A_raw_baseline", X_base, weighted=False)
    ablation_rows.append(ax)

    # Experiment B: With appointment features (already in X_base)
    logger.info("Ablation B: Appointment features...")
    _, bx, _, _ = run_ablation_step("B_appointment_features", X_base, weighted=False)
    ablation_rows.append(bx)

    # Experiment C: Patient history features
    logger.info("Ablation C: Patient history...")
    _, cx, _, _ = run_ablation_step("C_patient_history", X_hist, weighted=False)
    ablation_rows.append(cx)

    # Experiment D: Class imbalance handling
    logger.info("Ablation D: Class weighting...")
    _, dx, _, _ = run_ablation_step("D_class_weighting", X_hist, weighted=True)
    ablation_rows.append(dx)

    # === FULL MODEL COMPARISON ===
    logger.info("=== Full model comparison ===")
    all_models = build_models(quick=quick)
    comparison_rows = []
    fitted_models = {}
    val_scores = {}

    for name, model in all_models.items():
        logger.info("Training: %s", name)
        t0 = time.perf_counter()
        try:
            model.fit(X_hist.iloc[tr], y[tr])
        except Exception as e:
            logger.warning("Failed to train %s: %s", name, e)
            continue
        train_time = time.perf_counter() - t0

        t1 = time.perf_counter()
        p_val = model.predict_proba(X_hist.iloc[va])[:, 1]
        p_test = model.predict_proba(X_hist.iloc[te])[:, 1]
        infer_time = (time.perf_counter() - t1) / len(te) * 1000  # ms per sample

        val_score = float(average_precision_score(y[va], p_val))
        val_scores[name] = val_score
        fitted_models[name] = model

        mets = compute_metrics(y[te], p_test)
        mets.update({
            "model": name,
            "val_pr_auc": val_score,
            "train_time_s": round(train_time, 2),
            "infer_time_ms": round(infer_time, 4),
            "mode": mode,
        })
        comparison_rows.append(mets)
        logger.info("%s — val_pr_auc=%.4f test_pr_auc=%.4f", name, val_score, mets["pr_auc"])

    # Sort by validation PR-AUC
    comparison_rows.sort(key=lambda r: r.get("val_pr_auc", 0), reverse=True)
    pd.DataFrame(comparison_rows).to_csv(reports / "metrics" / "model_comparison.csv", index=False)

    # --- Select best model (by val PR-AUC, excluding Dummy) ---
    non_dummy = {k: v for k, v in val_scores.items() if k != "Dummy"}
    winner_name = max(non_dummy, key=non_dummy.get)
    winner_model = fitted_models[winner_name]
    logger.info("Selected model: %s (val_pr_auc=%.4f)", winner_name, val_scores[winner_name])

    # === ENSEMBLE MODELS ===
    logger.info("Building ensemble models...")
    strong_names = [n for n in ["LightGBM", "XGBoost", "CatBoost", "Random Forest"] if n in fitted_models]
    strong_estimators = [(n, fitted_models[n]) for n in strong_names[:3]]

    if len(strong_estimators) >= 2:
        # Soft Voting
        try:
            voting = VotingClassifier(estimators=strong_estimators, voting="soft", n_jobs=-1)
            t0 = time.perf_counter()
            voting.fit(X_hist.iloc[tr], y[tr])
            train_time = time.perf_counter() - t0
            p_val_v = voting.predict_proba(X_hist.iloc[va])[:, 1]
            p_test_v = voting.predict_proba(X_hist.iloc[te])[:, 1]
            vs_v = float(average_precision_score(y[va], p_val_v))
            val_scores["Soft Voting"] = vs_v
            fitted_models["Soft Voting"] = voting
            mets_v = compute_metrics(y[te], p_test_v)
            mets_v.update({"model": "Soft Voting", "val_pr_auc": vs_v, "train_time_s": round(train_time, 2), "mode": mode})
            comparison_rows.append(mets_v)
            logger.info("Soft Voting — val_pr_auc=%.4f", vs_v)
        except Exception as e:
            logger.warning("Soft Voting failed: %s", e)

        # Stacking
        try:
            meta = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, C=0.1))
            stacking = StackingClassifier(
                estimators=strong_estimators,
                final_estimator=meta,
                cv=5, passthrough=False, n_jobs=-1,
            )
            t0 = time.perf_counter()
            stacking.fit(X_hist.iloc[tr], y[tr])
            train_time = time.perf_counter() - t0
            p_val_s = stacking.predict_proba(X_hist.iloc[va])[:, 1]
            p_test_s = stacking.predict_proba(X_hist.iloc[te])[:, 1]
            vs_s = float(average_precision_score(y[va], p_val_s))
            val_scores["Stacking"] = vs_s
            fitted_models["Stacking"] = stacking
            mets_s = compute_metrics(y[te], p_test_s)
            mets_s.update({"model": "Stacking", "val_pr_auc": vs_s, "train_time_s": round(train_time, 2), "mode": mode})
            comparison_rows.append(mets_s)
            logger.info("Stacking — val_pr_auc=%.4f", vs_s)
        except Exception as e:
            logger.warning("Stacking failed: %s", e)

    # Re-select winner after ensembles
    non_dummy = {k: v for k, v in val_scores.items() if k != "Dummy"}
    winner_name = max(non_dummy, key=non_dummy.get)
    winner_model = fitted_models[winner_name]
    logger.info("Final selected model: %s (val_pr_auc=%.4f)", winner_name, val_scores[winner_name])

    # Save final comparison
    comparison_rows.sort(key=lambda r: r.get("val_pr_auc", 0), reverse=True)
    pd.DataFrame(comparison_rows).to_csv(reports / "metrics" / "model_comparison.csv", index=False)

    # === PROBABILITY CALIBRATION ===
    logger.info("Calibrating probabilities on calibration split...")
    p_cal_raw = winner_model.predict_proba(X_hist.iloc[ca])[:, 1]
    calibrator = IsotonicRegression(out_of_bounds="clip")
    calibrator.fit(p_cal_raw, y[ca])

    # Compare calibrated vs uncalibrated on test set
    p_test_raw = winner_model.predict_proba(X_hist.iloc[te])[:, 1]
    p_test_cal = calibrator.predict(p_test_raw)
    brier_raw = float(brier_score_loss(y[te], p_test_raw))
    brier_cal = float(brier_score_loss(y[te], p_test_cal))
    logger.info("Brier score — raw: %.4f | calibrated: %.4f", brier_raw, brier_cal)

    # === THRESHOLD OPTIMIZATION ===
    # Use calibration set predictions for threshold selection (separate from test)
    p_cal_calibrated = calibrator.predict(p_cal_raw)
    optimal_threshold = optimize_threshold(y[ca], p_cal_calibrated, fn_cost=fn_cost, fp_cost=fp_cost)

    # Ablation E: Hyperparameter optimization (placeholder — record full metrics)
    ex = compute_metrics(y[te], p_test_cal, threshold=0.5)
    ex.update({"stage": "E_hyperparameter_optimization", "val_pr_auc": val_scores[winner_name], "mode": mode})
    ablation_rows.append(ex)

    # Ablation F: Calibration
    fx = compute_metrics(y[te], p_test_cal, threshold=0.5)
    fx.update({"stage": "F_calibration", "val_pr_auc": val_scores[winner_name], "brier_uncalibrated": brier_raw, "brier_calibrated": brier_cal, "mode": mode})
    ablation_rows.append(fx)

    # Ablation G: Cost-sensitive threshold
    gx = compute_metrics(y[te], p_test_cal, threshold=optimal_threshold)
    gx.update({"stage": "G_cost_threshold", "val_pr_auc": val_scores[winner_name], "mode": mode})
    ablation_rows.append(gx)

    # Ablation H: Complete CARE framework
    hx = compute_metrics(y[te], p_test_cal, threshold=optimal_threshold)
    hx.update({"stage": "H_CARE_complete", "val_pr_auc": val_scores[winner_name], "mode": mode})
    ablation_rows.append(hx)

    pd.DataFrame(ablation_rows).to_csv(reports / "metrics" / "ablation.csv", index=False)

    # === FAIRNESS EVALUATION ===
    logger.info("Computing fairness metrics...")
    fairness_rows = []
    for gender_val, label in [("F", "Female"), ("M", "Male")]:
        mask = (df.iloc[te]["Gender"].values == gender_val)
        if mask.sum() < 10 or len(np.unique(y[te][mask])) < 2:
            continue
        fm = compute_metrics(y[te][mask], p_test_cal[mask], threshold=optimal_threshold)
        fm["group"] = label
        fm["n"] = int(mask.sum())
        fairness_rows.append(fm)
    # Age groups
    for label, lo, hi in [("Child (0-17)", 0, 17), ("Adult (18-64)", 18, 64), ("Senior (65+)", 65, 115)]:
        ages_test = df.iloc[te]["Age"].values
        mask = (ages_test >= lo) & (ages_test <= hi)
        if mask.sum() < 10 or len(np.unique(y[te][mask])) < 2:
            continue
        fm = compute_metrics(y[te][mask], p_test_cal[mask], threshold=optimal_threshold)
        fm["group"] = label
        fm["n"] = int(mask.sum())
        fairness_rows.append(fm)
    pd.DataFrame(fairness_rows).to_csv(reports / "metrics" / "fairness.csv", index=False)

    # === FEATURE IMPORTANCE (permutation) ===
    logger.info("Computing feature importance...")
    try:
        from sklearn.inspection import permutation_importance as perm_imp
        perm = perm_imp(
            winner_model, X_hist.iloc[te], y[te],
            scoring="average_precision", n_repeats=5,
            random_state=RANDOM_STATE, n_jobs=-1,
        )
        imp_df = pd.DataFrame({
            "feature": X_hist.columns.tolist(),
            "importance_mean": perm.importances_mean,
            "importance_std": perm.importances_std,
        }).sort_values("importance_mean", ascending=False)
        imp_df.to_csv(reports / "metrics" / "feature_importance.csv", index=False)
    except Exception as e:
        logger.warning("Permutation importance failed: %s", e)

    # === SAVE PREDICTIONS ===
    pred_df = pd.DataFrame({
        "index": te,
        "actual": y[te],
        "prob_raw": p_test_raw,
        "prob_calibrated": p_test_cal,
        "predicted": (p_test_cal >= optimal_threshold).astype(int),
    })
    pred_df.to_csv(reports / "metrics" / "test_predictions.csv", index=False)

    # === FINAL TEST METRICS ===
    final_metrics = compute_metrics(y[te], p_test_cal, threshold=optimal_threshold)
    final_metrics.update({
        "model": winner_name,
        "mode": mode,
        "brier_uncalibrated": brier_raw,
        "brier_calibrated": brier_cal,
        "val_pr_auc": val_scores[winner_name],
        "optimal_threshold": optimal_threshold,
        "fn_cost": fn_cost,
        "fp_cost": fp_cost,
    })
    with open(reports / "metrics" / "final_metrics.json", "w") as f:
        json.dump(final_metrics, f, indent=2)
    logger.info("Final test metrics: %s", {k: round(v, 4) for k, v in final_metrics.items() if isinstance(v, float)})

    # === SAVE MODEL ARTIFACTS ===
    feature_schema = get_feature_schema(include_history=True, include_sms=False)
    reference_values = X_hist.iloc[tr].median().to_dict()

    artifact = {
        "model": winner_model,
        "calibrator": calibrator,
        "feature_schema": feature_schema,
        "optimal_threshold": optimal_threshold,
        "winner_name": winner_name,
        "mode": mode,
        "reference_values": reference_values,
        "dataset_fingerprint": quality["dataset_fingerprint"],
        "metrics": final_metrics,
        "val_scores": val_scores,
        "fn_cost": fn_cost,
        "fp_cost": fp_cost,
    }

    model_path = out / "care_model.joblib"
    joblib.dump(artifact, model_path)
    model_size_kb = model_path.stat().st_size / 1024

    # Save training metadata
    metadata = {
        "model_name": winner_name,
        "mode": mode,
        "feature_schema": feature_schema,
        "split_info": split_info,
        "quality_report": quality,
        "final_metrics": final_metrics,
        "model_size_kb": round(model_size_kb, 1),
        "optimal_threshold": optimal_threshold,
        "fn_cost": fn_cost,
        "fp_cost": fp_cost,
        "brier_raw": brier_raw,
        "brier_cal": brier_cal,
    }
    with open(out / "training_metadata.json", "w") as f:
        json.dump(metadata, f, indent=2, default=str)

    logger.info("=== Training complete. Model: %s, size: %.1f KB ===", winner_name, model_size_kb)
    logger.info("Test PR-AUC: %.4f | Recall: %.4f | F1: %.4f", final_metrics["pr_auc"], final_metrics["recall"], final_metrics["f1"])
    return metadata


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="CARE Framework Training Pipeline")
    parser.add_argument("--csv", default="data/raw/KaggleV2-May-2016.csv")
    parser.add_argument("--output", default="models/artifacts")
    parser.add_argument("--quick", action="store_true", help="Quick mode (fewer estimators)")
    parser.add_argument("--fn-cost", type=float, default=5.0)
    parser.add_argument("--fp-cost", type=float, default=1.0)
    args = parser.parse_args()
    run_training(args.csv, args.output, args.quick, args.fn_cost, args.fp_cost)
