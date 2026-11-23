# Líneas base (scikit-learn)

Dataset: `dataset_Zac2Sol_L8L9_r45.npz` · entrenamiento [310, 155] (n, positivos) · prueba [7431, 161] · PCs 4 (92.2% de varianza) · canal de máscara: True

| Entrada | Modelo | Evaluación | Accuracy | Precision | Recall | F1 | Kappa | IoU | Notas |
|---|---|---|---|---|---|---|---|---|---|
| espectral | RF | retención 30 % (sitio de entrenamiento) | 0.699 | 0.667 | 0.783 | 0.72 | 0.399 | 0.562 |  |
| espectral | RF | sitio de prueba COMPLETO (desbalanceado) | 0.889 | 0.051 | 0.236 | 0.084 | 0.05 | 0.044 | AUC-ROC 0.628 · AP 0.040 (base 0.022) |
| espectral | RF | sitio de prueba BALANCEADO (×20) | 0.57 | 0.714 | 0.236 | 0.354 | 0.141 | 0.215 |  |
| espectral | SVM | retención 30 % (sitio de entrenamiento) | 0.796 | 0.787 | 0.804 | 0.796 | 0.591 | 0.661 |  |
| espectral | SVM | sitio de prueba COMPLETO (desbalanceado) | 0.978 | nan | 0.0 | nan | 0.0 | 0.0 | AUC-ROC 0.524 · AP 0.026 (base 0.022) |
| espectral | SVM | sitio de prueba BALANCEADO (×20) | 0.5 | nan | 0.0 | nan | 0.0 | 0.0 |  |
| topografía | RF | retención 30 % (sitio de entrenamiento) | 0.634 | 0.62 | 0.674 | 0.646 | 0.269 | 0.477 |  |
| topografía | RF | sitio de prueba COMPLETO (desbalanceado) | 0.635 | 0.027 | 0.453 | 0.051 | 0.011 | 0.026 | AUC-ROC 0.591 · AP 0.026 (base 0.022) |
| topografía | RF | sitio de prueba BALANCEADO (×20) | 0.547 | 0.56 | 0.453 | 0.501 | 0.095 | 0.334 |  |
| topografía | SVM | retención 30 % (sitio de entrenamiento) | 0.699 | 0.655 | 0.826 | 0.731 | 0.399 | 0.576 |  |
| topografía | SVM | sitio de prueba COMPLETO (desbalanceado) | 0.598 | 0.03 | 0.565 | 0.057 | 0.017 | 0.03 | AUC-ROC 0.612 · AP 0.030 (base 0.022) |
| topografía | SVM | sitio de prueba BALANCEADO (×20) | 0.575 | 0.576 | 0.565 | 0.571 | 0.149 | 0.399 |  |
| fusionado | RF | retención 30 % (sitio de entrenamiento) | 0.656 | 0.635 | 0.717 | 0.673 | 0.313 | 0.508 |  |
| fusionado | RF | sitio de prueba COMPLETO (desbalanceado) | 0.883 | 0.049 | 0.242 | 0.082 | 0.048 | 0.043 | AUC-ROC 0.643 · AP 0.042 (base 0.022) |
| fusionado | RF | sitio de prueba BALANCEADO (×20) | 0.571 | 0.71 | 0.242 | 0.361 | 0.142 | 0.22 |  |
| fusionado | SVM | retención 30 % (sitio de entrenamiento) | 0.806 | 0.818 | 0.783 | 0.8 | 0.613 | 0.667 |  |
| fusionado | SVM | sitio de prueba COMPLETO (desbalanceado) | 0.978 | nan | 0.0 | nan | 0.0 | 0.0 | AUC-ROC 0.558 · AP 0.031 (base 0.022) |
| fusionado | SVM | sitio de prueba BALANCEADO (×20) | 0.5 | nan | 0.0 | nan | 0.0 | 0.0 |  |
