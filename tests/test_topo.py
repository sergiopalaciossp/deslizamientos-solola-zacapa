import numpy as np

from landslide_fusion.topo import hillshade, rasterize_ids, roughness_tpi, slope_aspect, zonal_stats


def _plane(slope_deg, aspect_deg, n=40, res=15.0):
    # plano que desciende hacia 'aspect' (° desde N, horario)
    yy, xx = np.mgrid[0:n, 0:n] * res
    east, north = xx, -yy                       # filas crecen al sur
    ue, un = np.sin(np.radians(aspect_deg)), np.cos(np.radians(aspect_deg))
    return 1000.0 - np.tan(np.radians(slope_deg)) * (east * ue + north * un)


def test_slope_aspect_on_planes():
    for s, a in [(10, 0), (25, 90), (35, 180), (15, 270), (20, 45)]:
        sl, asp = slope_aspect(_plane(s, a), 15.0)
        np.testing.assert_allclose(sl[5:-5, 5:-5], s, atol=1e-6)
        np.testing.assert_allclose(asp[5:-5, 5:-5], a, atol=1e-6)


def test_flat_has_nan_aspect_and_zero_roughness():
    z = np.full((10, 10), 500.0)
    sl, asp = slope_aspect(z, 15.0)
    assert np.isnan(asp).all() and np.allclose(sl, 0)
    r, t = roughness_tpi(z)
    assert np.allclose(r, 0) and np.allclose(t, 0)
    assert np.allclose(hillshade(z, 15.0), 255 * np.sin(np.radians(45)))


def test_rasterize_and_circular_zonal_mean():
    sq = [np.array([[0, 0], [30, 0], [30, -30], [0, -30], [0, 0]], float)]     # 2x2 px en (x0=0,y0=0,res=15)
    lab, order = rasterize_ids([("A", [sq])], (4, 4), 0.0, 0.0, 15.0)
    assert order == ["A"] and (lab == 1).sum() == 4
    asp = np.full((4, 4), np.nan); asp[0, 0], asp[0, 1], asp[1, 0], asp[1, 1] = 350, 10, 350, 10
    z = zonal_stats(lab, {"aspect": asp, "x": np.ones((4, 4))}, 1, circular=("aspect",))
    assert abs(((z["aspect_circ_deg"][0] + 180) % 360) - 180) < 1e-6         # media circular = 0°, no 180°
    assert z["n_pix"][0] == 4 and z["x_mean"][0] == 1


def test_tm_forward_known_values():
    from landslide_fusion.geo import tm_forward
    # UTM (k0=0.9996, lon0=-87): punto sobre el meridiano central a 45°N -> N = 4 982 950.4 m (valor de referencia conocido)
    x, y = tm_forward(-87.0, 45.0, lon0=-87.0, k0=0.9996)
    assert abs(x - 500000.0) < 1e-6 and abs(y - 4982950.4) < 0.1
    x, y = tm_forward(-90.5, 0.0)
    assert abs(x - 500000.0) < 1e-6 and abs(y) < 1e-6
    # simetría este/oeste respecto al meridiano central
    xe, ye = tm_forward(-90.0, 15.0); xw, yw = tm_forward(-91.0, 15.0)
    assert abs((xe - 500000) + (xw - 500000)) < 1e-6 and abs(ye - yw) < 1e-6
