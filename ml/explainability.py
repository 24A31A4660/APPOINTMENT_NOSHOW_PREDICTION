"""
ml/explainability.py
SHAP-based explainability for the CARE framework.
"""
from __future__ import annotations

import logging
from typing import Any

import pandas as pd

logger = logging.getLogger(__name__)


def explain_prediction(X: pd.DataFrame, model: Any, feature_names: list[str]) -> dict:
    """
    Compute SHAP values for a prediction. Returns top positive/negative contributors.
    """
    try:
        import shap

        # Choose appropriate explainer
        model_type = type(model).__name__
        try:
            if hasattr(model, "steps"):
                # Pipeline — extract last step
                inner = model.steps[-1][1]
                explainer = shap.Explainer(inner, X)
            elif "Forest" in model_type or "Trees" in model_type or "Boosting" in model_type:
                explainer = shap.TreeExplainer(model)
            elif model_type in {"XGBClassifier", "LGBMClassifier", "CatBoostClassifier"}:
                explainer = shap.TreeExplainer(model)
            else:
                explainer = shap.Explainer(model, X)

            sv = explainer(X)
            shap_vals = sv.values
            if shap_vals.ndim == 3:
                shap_vals = shap_vals[:, :, 1]

            row_shap = shap_vals[0]
            pairs = sorted(zip(feature_names, row_shap, strict=False), key=lambda x: abs(x[1]), reverse=True)
            top_positive = [{"feature": f, "value": round(v, 5)} for f, v in pairs if v > 0][:6]
            top_negative = [{"feature": f, "value": round(v, 5)} for f, v in pairs if v < 0][:6]

            return {
                "method": "SHAP",
                "top_positive": top_positive,
                "top_negative": top_negative,
                "all_shap": {f: round(v, 5) for f, v in zip(feature_names, row_shap, strict=False)},
            }
        except Exception as inner_e:
            logger.warning("SHAP inner error: %s", inner_e)
            raise

    except ImportError:
        pass
    except Exception as e:
        logger.warning("SHAP explanation failed: %s. Using permutation fallback.", e)

    # Permutation-based fallback
    return _permutation_sensitivity(X, model, feature_names)


def _permutation_sensitivity(X: pd.DataFrame, model: Any, feature_names: list[str]) -> dict:
    """One-at-a-time feature sensitivity as SHAP fallback."""
    base_prob = float(model.predict_proba(X)[:, 1][0])
    changes = {}
    for col in feature_names:
        X_mod = X.copy()
        X_mod[col] = 0.0
        p = float(model.predict_proba(X_mod)[:, 1][0])
        changes[col] = round(base_prob - p, 5)

    pairs = sorted(changes.items(), key=lambda x: abs(x[1]), reverse=True)
    top_positive = [{"feature": f, "value": v} for f, v in pairs if v > 0][:6]
    top_negative = [{"feature": f, "value": v} for f, v in pairs if v < 0][:6]

    return {
        "method": "PermutationSensitivity",
        "note": "Approximate importance (feature set to 0 baseline, not causal)",
        "top_positive": top_positive,
        "top_negative": top_negative,
        "all_shap": changes,
    }
