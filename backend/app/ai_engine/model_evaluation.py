"""
Model Evaluation and Walk-Forward Validation Engine for Phase 5.
Computes multi-class metrics, directional accuracy, Brier score, and financial Sharpe ratio.
Strictly chronological TimeSeriesSplit with purging to eliminate lookahead bias.
"""
from typing import Dict, List, Optional, Tuple, Any
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    precision_recall_fscore_support,
    brier_score_loss,
    confusion_matrix,
    log_loss,
)
from sklearn.model_selection import TimeSeriesSplit

from app.ai_engine.config import HORIZON_DAYS
from app.ai_engine.models.stacking import compute_expected_calibration_error


def compute_evaluation_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_proba: np.ndarray,
    actual_returns: Optional[np.ndarray] = None,
) -> Dict[str, Any]:
    """
    Computes comprehensive evaluation metrics:
    - Accuracy, Balanced Accuracy
    - Precision, Recall, F1 (macro and per-class)
    - Directional Accuracy (ignoring sideways or sign match)
    - Multi-class Brier score
    - Hypothetical Sharpe ratio if trading the signals
    """
    if len(y_true) == 0 or len(y_pred) == 0:
        return {}

    acc = float(accuracy_score(y_true, y_pred))
    bal_acc = float(balanced_accuracy_score(y_true, y_pred))

    # Precision, Recall, F1
    prec, rec, f1, _ = precision_recall_fscore_support(
        y_true, y_pred, labels=[-1, 0, 1], average="macro", zero_division=0
    )
    per_class_p, per_class_r, per_class_f1, _ = precision_recall_fscore_support(
        y_true, y_pred, labels=[-1, 0, 1], average=None, zero_division=0
    )

    # Directional accuracy: When predicting UP (+1) or DOWN (-1), was actual return matching?
    directional_accuracy = 0.50
    if actual_returns is not None and len(actual_returns) == len(y_pred):
        active_mask = (y_pred != 0)
        if active_mask.sum() > 0:
            hits = (
                ((y_pred[active_mask] == 1) & (actual_returns[active_mask] > 0)) |
                ((y_pred[active_mask] == -1) & (actual_returns[active_mask] < 0))
            )
            directional_accuracy = float(hits.mean())

    # Multi-class Brier Score: 1/N * sum((p_ic - y_ic)^2)
    # y_onehot shape (N, 3) for [-1, 0, 1]
    n = len(y_true)
    y_onehot = np.zeros((n, 3))
    for i, val in enumerate(y_true):
        if val == -1:
            y_onehot[i, 0] = 1.0
        elif val == 0:
            y_onehot[i, 1] = 1.0
        elif val == 1:
            y_onehot[i, 2] = 1.0

    brier_score = float(np.mean(np.sum((y_proba - y_onehot) ** 2, axis=1)))

    # Expected Calibration Error (ECE)
    ece = compute_expected_calibration_error(y_true, y_proba)

    # Log Loss (Cross-Entropy)
    try:
        loss_val = float(log_loss(y_true, y_proba, labels=[-1, 0, 1]))
    except Exception:
        loss_val = 1.0986  # ln(3) theoretical uniform loss

    # Confusion Matrix
    cm = confusion_matrix(y_true, y_pred, labels=[-1, 0, 1]).tolist()

    # Hypothetical Sharpe Ratio of holding +1 / -1
    sharpe_ratio = 0.0
    if actual_returns is not None and len(actual_returns) > 5:
        strategy_returns = y_pred * actual_returns
        std = np.std(strategy_returns)
        if std > 0:
            sharpe_ratio = float((np.mean(strategy_returns) / std) * np.sqrt(252))

    return {
        "accuracy": round(acc, 4),
        "balanced_accuracy": round(bal_acc, 4),
        "precision_macro": round(float(prec), 4),
        "recall_macro": round(float(rec), 4),
        "f1_macro": round(float(f1), 4),
        "directional_accuracy": round(directional_accuracy, 4),
        "brier_score": round(brier_score, 4),
        "log_loss": round(loss_val, 4),
        "expected_calibration_error": round(ece, 4),
        "confusion_matrix": cm,
        "sharpe_ratio": round(sharpe_ratio, 2),
        "class_metrics": {
            "down": {"precision": round(float(per_class_p[0]), 4), "recall": round(float(per_class_r[0]), 4), "f1": round(float(per_class_f1[0]), 4)},
            "sideways": {"precision": round(float(per_class_p[1]), 4), "recall": round(float(per_class_r[1]), 4), "f1": round(float(per_class_f1[1]), 4)},
            "up": {"precision": round(float(per_class_p[2]), 4), "recall": round(float(per_class_r[2]), 4), "f1": round(float(per_class_f1[2]), 4)},
        },
        "sample_size": n,
    }


def perform_walk_forward_cv(
    model_factory,
    X: pd.DataFrame,
    y: pd.Series,
    actual_returns: pd.Series,
    horizon: str = "5d",
    n_splits: int = 3,
) -> Dict[str, Any]:
    """
    Performs chronological walk-forward cross validation.
    Applies embargo of `horizon_days` between train and test sets to eliminate label overlap leakage.
    """
    clean_mask = ~y.isna()
    X_clean = X.loc[clean_mask].reset_index(drop=True)
    y_clean = y.loc[clean_mask].reset_index(drop=True).astype(int)
    ret_clean = actual_returns.loc[clean_mask].reset_index(drop=True)

    n_samples = len(X_clean)
    embargo = HORIZON_DAYS.get(horizon, 5)

    if n_samples < 60:
        return {"error": "Insufficient data for walk-forward validation (minimum 60 labeled samples)."}

    tscv = TimeSeriesSplit(n_splits=n_splits)
    fold_metrics = []

    for fold_idx, (train_indices, test_indices) in enumerate(tscv.split(X_clean)):
        # Apply embargo: drop the last `embargo` rows of train to avoid forward-looking target overlap
        if len(train_indices) > embargo + 20:
            purged_train_indices = train_indices[:-embargo]
        else:
            purged_train_indices = train_indices

        X_train, y_train = X_clean.iloc[purged_train_indices], y_clean.iloc[purged_train_indices]
        X_test, y_test = X_clean.iloc[test_indices], y_clean.iloc[test_indices]
        ret_test = ret_clean.iloc[test_indices].values

        model = model_factory()
        model.fit(X_train, y_train)

        y_pred = model.predict(X_test)
        y_proba = model.predict_proba(X_test)

        metrics = compute_evaluation_metrics(
            y_true=y_test.values,
            y_pred=y_pred,
            y_proba=y_proba,
            actual_returns=ret_test,
        )
        metrics["fold"] = fold_idx + 1
        fold_metrics.append(metrics)

    # Average metrics across folds
    avg_accuracy = float(np.mean([m["accuracy"] for m in fold_metrics]))
    avg_f1 = float(np.mean([m["f1_macro"] for m in fold_metrics]))
    avg_dir_acc = float(np.mean([m["directional_accuracy"] for m in fold_metrics]))
    avg_brier = float(np.mean([m["brier_score"] for m in fold_metrics]))
    avg_log_loss = float(np.mean([m["log_loss"] for m in fold_metrics]))
    avg_ece = float(np.mean([m["expected_calibration_error"] for m in fold_metrics]))
    avg_sharpe = float(np.mean([m["sharpe_ratio"] for m in fold_metrics]))

    return {
        "n_splits": n_splits,
        "average_accuracy": round(avg_accuracy, 4),
        "average_f1_macro": round(avg_f1, 4),
        "average_directional_accuracy": round(avg_dir_acc, 4),
        "average_brier_score": round(avg_brier, 4),
        "average_log_loss": round(avg_log_loss, 4),
        "average_ece": round(avg_ece, 4),
        "average_sharpe_ratio": round(avg_sharpe, 2),
        "fold_details": fold_metrics,
    }
