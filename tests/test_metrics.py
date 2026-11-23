"""Las métricas deben reproducir la Tabla 1 del artículo (conteos TP/TN/FP/FN)."""
import math

from landslide_fusion.metrics import confusion_metrics


def _close(a, b, tol=6e-5):
    return math.isclose(a, b, abs_tol=tol)


def test_table1_test_set():
    m = confusion_metrics(tp=4179, tn=4092, fp=343, fn=419)
    assert _close(m["accuracy"], 0.9156)
    assert _close(m["precision"], 0.9241)
    assert _close(m["recall"], 0.9089)
    assert _close(m["f1"], 0.9164)
    assert _close(m["kappa"], 0.8313)


def test_table1_train_set():
    m = confusion_metrics(tp=9510, tn=9859, fp=706, fn=1002)
    assert _close(m["accuracy"], 0.9190)
    assert _close(m["precision"], 0.9309)
    assert _close(m["recall"], 0.9047)
    assert _close(m["f1"], 0.9176)
    assert _close(m["kappa"], 0.8379)


def test_paper_swapped_definitions_are_swapped():
    std = confusion_metrics(10, 10, 2, 5)
    sw = confusion_metrics(10, 10, 2, 5, paper_swapped=True)
    assert math.isclose(std["commission"], 1 - 10 / 12)   # 1 - precisión
    assert math.isclose(std["omission"], 1 - 10 / 15)     # 1 - recall
    assert math.isclose(sw["commission"], std["omission"])
    assert math.isclose(sw["omission"], std["commission"])
