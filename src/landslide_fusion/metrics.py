"""Métricas de evaluación (Wen & Teo 2025, sección 2.5, Ec. 2-9).

OJO: las Ec. (7) y (8) del artículo escriben Commission = 1 - Recall y
Omission = 1 - Precision, que es lo contrario de la definición estándar
(comisión = FP/(TP+FP) = 1 - precisión; omisión = FN/(TP+FN) = 1 - recall).
Aquí se usa la definición ESTÁNDAR; ``paper_swapped=True`` devuelve las del
artículo por si se quiere comparar número a número. Ver docs/03_decisiones.md.
"""
from __future__ import annotations


def confusion_metrics(tp: float, tn: float, fp: float, fn: float, paper_swapped: bool = False) -> dict:
    total = tp + tn + fp + fn
    precision = tp / (tp + fp) if (tp + fp) else float("nan")
    recall = tp / (tp + fn) if (tp + fn) else float("nan")
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else float("nan")
    den = (tp + fp) * (fp + tn) + (tp + fn) * (fn + tn)
    kappa = 2 * (tp * tn - fn * fp) / den if den else float("nan")
    commission, omission = 1 - precision, 1 - recall
    if paper_swapped:
        commission, omission = 1 - recall, 1 - precision
    return {
        "accuracy": (tp + tn) / total, "precision": precision, "recall": recall,
        "f1": f1, "kappa": kappa, "commission": commission, "omission": omission,
    }


def iou(intersection: float, union: float) -> float:
    return intersection / union if union else float("nan")
