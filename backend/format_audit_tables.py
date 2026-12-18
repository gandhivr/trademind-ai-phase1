import json

def format_tables():
    with open("backend/multi_symbol_evaluation_report.json", "r") as f:
        wf_data = json.load(f)
    print("### Multi-Symbol Chronological Walk-Forward Stacking Validation Table\n")
    print("| Symbol | Horizon | Stacking Acc % | Naive Acc % | Macro F1 | Brier Score | ECE % | Stacking DirAcc % | Naive DirAcc % |")
    print("| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |")
    for sym, horizons in wf_data.items():
        for h, data in horizons.items():
            models = data.get("models", {})
            stk = models.get("StackingConsensusModel", {})
            naive = models.get("NaiveBaseline", {})
            
            acc = stk.get("accuracy", 0) * 100
            naive_acc = naive.get("accuracy", 0) * 100
            f1 = stk.get("f1_macro", 0)
            brier = stk.get("brier_score", 0)
            ece = stk.get("expected_calibration_error", 0) * 100
            da = stk.get("directional_accuracy", 0) * 100
            naive_da = naive.get("directional_accuracy", 0) * 100
            print(f"| **{sym}** | `{h}` | {acc:.2f}% | {naive_acc:.2f}% | {f1:.4f} | {brier:.4f} | {ece:.2f}% | {da:.2f}% | {naive_da:.2f}% |")

if __name__ == "__main__":
    format_tables()
