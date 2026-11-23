import numpy as np
import pandas as pd

from landslide_fusion.weekly import (
    VARS, build_weekly_series, fill_short_gaps, week_dates, week_index, OBS, INTERP, NONE,
)


def test_calendar_209_weeks():
    assert week_index(["2022-01-01"]).iloc[0] == 1
    assert week_index(["2022-01-07"]).iloc[0] == 1
    assert week_index(["2022-01-08"]).iloc[0] == 2
    assert week_index(["2025-12-27"]).iloc[0] == 209
    assert week_index(["2025-12-31"]).iloc[0] == 209  # último intervalo de 5 días
    assert week_dates(n_weeks=209)[-1] == pd.Timestamp("2025-12-27")


def _vals(T, obs_idx, v=1.0):
    x = np.full((T, 2), np.nan)
    observed = np.zeros(T, bool)
    for k, i in enumerate(obs_idx):
        x[i] = [v * (k + 1), 10 * v * (k + 1)]
        observed[i] = True
    return x, observed


def test_gap_of_three_is_filled_linearly_and_four_is_not():
    x, o = _vals(12, [0, 4, 9])  # huecos de 3 y de 4 semanas
    out, interp, prev, nxt = fill_short_gaps(x, o, 3)
    assert interp[1:4].all() and not interp[5:9].any()
    np.testing.assert_allclose(out[1:4, 0], [1.25, 1.5, 1.75])
    assert np.isnan(out[5:9]).all()
    assert (prev[1:4] == 0).all() and (nxt[1:4] == 4).all()


def test_no_extrapolation_at_edges():
    x, o = _vals(10, [3, 5])
    out, interp, *_ = fill_short_gaps(x, o, 3)
    assert np.isnan(out[:3]).all() and np.isnan(out[6:]).all()
    assert interp.sum() == 1


def _obs(rows):
    cols = ["objeto_id", "fecha", *VARS, "cobertura_valida_pct"]
    return pd.DataFrame(rows, columns=cols)


def test_filters_mean_and_quality_labels():
    ok = lambda d, v, c=100.0, id="A": [id, d, v, v, v, v, v, v, c]
    obs = _obs([
        ok("2022-01-02", 0.1),                 # semana 1
        ok("2022-01-04", 0.3),                 # semana 1 -> media 0.2
        ok("2022-01-23", 0.5),                 # semana 4 -> hueco de 2 semanas
        ok("2022-02-20", 0.9, c=79.9),         # cobertura < 80 -> rechazada
        ["A", "2022-03-01", np.nan, 0.1, 0.1, 0.1, 0.1, 0.1, 100.0],  # variable faltante
    ])
    s = build_weekly_series(obs, "X", n_weeks=10)
    s = s.set_index("semana")
    assert s.loc[1, "calidad"] == OBS and s.loc[1, "n_observaciones"] == 2
    assert np.isclose(s.loc[1, "R"], 0.2)
    assert s.loc[2, "calidad"] == INTERP and s.loc[3, "calidad"] == INTERP
    assert np.isclose(s.loc[2, "R"], 0.2 + (0.5 - 0.2) / 3)
    assert s.loc[2, "separacion_extremos_dias"] == 21
    assert (s.loc[5:, "calidad"] == NONE).all()


def test_polygon_without_observations_is_kept_when_ids_given():
    obs = _obs([["A", "2022-01-02"] + [0.1] * 6 + [100.0]])
    s = build_weekly_series(obs, "X", n_weeks=5, objeto_ids=["A", "B"])
    assert set(s["objeto_id"]) == {"A", "B"} and len(s) == 10
    assert (s[s.objeto_id == "B"]["calidad"] == NONE).all()


def test_index_range_and_satellites_column():
    cols = ["objeto_id", "fecha", *VARS, "cobertura_valida_pct", "satelites_fuente"]
    rows = [
        ["A", "2022-01-02", 0.1, 0.1, 0.1, 0.3, 0.5, -0.1, 100.0, "LANDSAT_8"],
        ["A", "2022-01-04", 0.1, 0.1, 0.1, 0.3, 0.7, -0.1, 100.0, "LANDSAT_9"],
        ["A", "2022-01-09", 0.1, 0.1, 0.1, 0.3, 250.0, -0.1, 100.0, "LANDSAT_8"],  # NDVI imposible
    ]
    obs = pd.DataFrame(rows, columns=cols)
    s = build_weekly_series(obs, "X", n_weeks=3, index_range=(-1, 1)).set_index("semana")
    assert s.loc[1, "satelites_fuente"] == "LANDSAT_8|LANDSAT_9" and np.isclose(s.loc[1, "NDVI"], 0.6)
    assert s.loc[2, "calidad"] == NONE            # la obs fuera de rango se rechaza
    s0 = build_weekly_series(obs, "X", n_weeks=3).set_index("semana")
    assert s0.loc[2, "calidad"] == OBS            # sin index_range se conserva (Ficha original)
