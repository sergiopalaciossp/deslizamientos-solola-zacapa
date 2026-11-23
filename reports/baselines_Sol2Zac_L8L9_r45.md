# Líneas base (scikit-learn)

Dataset: `dataset_Sol2Zac_L8L9_r45.npz` · entrenamiento [322, 161] (n, positivos) · prueba [19084, 155] · PCs 4 (94.5% de varianza) · canal de máscara: True

| Entrada | Modelo | Evaluación | Accuracy | Precision | Recall | F1 | Kappa | IoU | Notas |
|---|---|---|---|---|---|---|---|---|---|
| espectral | RF | retención 30 % (sitio de entrenamiento) | 0.814 | 0.841 | 0.771 | 0.804 | 0.629 | 0.673 |  |
| espectral | RF | sitio de prueba COMPLETO (desbalanceado) | 0.556 | 0.01 | 0.574 | 0.021 | 0.005 | 0.01 | AUC-ROC 0.619 · AP 0.013 (base 0.008) |
| espectral | RF | sitio de prueba BALANCEADO (×20) | 0.57 | 0.57 | 0.574 | 0.572 | 0.139 | 0.4 |  |
| espectral | SVM | retención 30 % (sitio de entrenamiento) | 0.794 | 0.818 | 0.75 | 0.783 | 0.587 | 0.643 |  |
| espectral | SVM | sitio de prueba COMPLETO (desbalanceado) | 0.992 | 0.333 | 0.013 | 0.025 | 0.024 | 0.013 | AUC-ROC 0.649 · AP 0.026 (base 0.008) |
| espectral | SVM | sitio de prueba BALANCEADO (×20) | 0.506 | 1.0 | 0.013 | 0.025 | 0.013 | 0.013 |  |
| topografía | RF | retención 30 % (sitio de entrenamiento) | 0.639 | 0.623 | 0.688 | 0.653 | 0.279 | 0.485 |  |
| topografía | RF | sitio de prueba COMPLETO (desbalanceado) | 0.538 | 0.011 | 0.626 | 0.022 | 0.006 | 0.011 | AUC-ROC 0.596 · AP 0.010 (base 0.008) |
| topografía | RF | sitio de prueba BALANCEADO (×20) | 0.583 | 0.577 | 0.626 | 0.6 | 0.166 | 0.429 |  |
| topografía | SVM | retención 30 % (sitio de entrenamiento) | 0.629 | 0.62 | 0.646 | 0.633 | 0.258 | 0.463 |  |
| topografía | SVM | sitio de prueba COMPLETO (desbalanceado) | 0.539 | 0.012 | 0.697 | 0.024 | 0.008 | 0.012 | AUC-ROC 0.625 · AP 0.011 (base 0.008) |
| topografía | SVM | sitio de prueba BALANCEADO (×20) | 0.611 | 0.595 | 0.697 | 0.642 | 0.222 | 0.473 |  |
| fusionado | RF | retención 30 % (sitio de entrenamiento) | 0.784 | 0.8 | 0.75 | 0.774 | 0.567 | 0.632 |  |
| fusionado | RF | sitio de prueba COMPLETO (desbalanceado) | 0.435 | 0.01 | 0.697 | 0.02 | 0.004 | 0.01 | AUC-ROC 0.638 · AP 0.014 (base 0.008) |
| fusionado | RF | sitio de prueba BALANCEADO (×20) | 0.574 | 0.56 | 0.697 | 0.621 | 0.148 | 0.45 |  |
| fusionado | SVM | retención 30 % (sitio de entrenamiento) | 0.763 | 0.821 | 0.667 | 0.736 | 0.525 | 0.582 |  |
| fusionado | SVM | sitio de prueba COMPLETO (desbalanceado) | 0.991 | 0.077 | 0.013 | 0.022 | 0.02 | 0.011 | AUC-ROC 0.669 · AP 0.021 (base 0.008) |
| fusionado | SVM | sitio de prueba BALANCEADO (×20) | 0.505 | 0.933 | 0.013 | 0.025 | 0.012 | 0.013 |  |
