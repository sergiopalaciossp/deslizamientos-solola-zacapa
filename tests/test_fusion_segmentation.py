import numpy as np
import pytest

from landslide_fusion.fusion import (
    ChannelScaler, TopoPCA, circular_mean_deg, fill_missing, fuse, repeat_pad, sanitize_indices,
)
from landslide_fusion.segmentation import constrain_to_units, segment_image
from landslide_fusion.inventory import decode_coord


def test_decode_coord_matches_conred_format():
    assert decode_coord("-8.981.167") == pytest.approx(-89.81167)
    assert decode_coord("1.560.667") == pytest.approx(15.60667)
    assert decode_coord("-8.983.601.111") == pytest.approx(-89.83601111)
    assert np.isnan(decode_coord(None)) and np.isnan(decode_coord("0"))


def test_circular_mean_of_aspect():
    assert circular_mean_deg(np.array([350.0, 10.0])) == pytest.approx(0.0, abs=1e-9) or \
        circular_mean_deg(np.array([350.0, 10.0])) == pytest.approx(360.0, abs=1e-9)
    assert circular_mean_deg(np.array([90.0, 90.0])) == pytest.approx(90.0)


def test_repeat_pad_layouts():
    pcs = np.arange(12.0).reshape(2, 6)
    a = repeat_pad(pcs, 209)
    assert a.shape == (2, 1, 209) and list(a[0, 0, :8]) == [0, 1, 2, 3, 4, 5, 0, 1]
    b = repeat_pad(pcs, 209, "per_pc_channel")
    assert b.shape == (2, 6, 209) and (b[1, 2] == 8).all()


def test_fill_and_fuse_shapes_and_no_nan():
    rng = np.random.default_rng(0)
    x = rng.normal(size=(5, 6, 209))
    x[:, :, :10] = np.nan                    # sin dato al inicio
    x[:, :, 50:90] = np.nan                  # hueco largo
    x[:, :, 200:] = np.nan                   # sin dato al final
    x[4] = np.nan
    x[4, :, 100] = 1.0                       # polígono con una sola semana
    from landslide_fusion.fusion import observed_mask
    obs = observed_mask(x)
    f = fill_missing(x)
    assert not np.isnan(f).any()
    assert np.allclose(f[0, :, 49], f[0, :, 60]) and np.allclose(f[0, :, 0], f[0, :, 10])
    assert np.allclose(f[0, :, 199], f[0, :, 208])
    pcs = rng.normal(size=(5, 6))
    assert fuse(f, pcs).shape == (5, 7, 209)
    assert fuse(f, pcs, "per_pc_channel").shape == (5, 12, 209)
    m = fuse(f, pcs, mask=obs)
    assert m.shape == (5, 8, 209) and m[0, 7, 0] == 0 and m[0, 7, 20] == 1


def test_sanitize_indices_clips_only_indices():
    x = np.zeros((1, 6, 3)); x[0, 4] = [9.7, -4.0, 0.5]; x[0, 5] = [21.0, 0.0, -2.0]; x[0, 2] = [-0.05, 0, 0]
    y = sanitize_indices(x)
    assert list(y[0, 4]) == [1.0, -1.0, 0.5] and list(y[0, 5]) == [1.0, 0.0, -1.0] and y[0, 2, 0] == -0.05


def test_pca_fit_on_train_only_reaches_variance_target():
    rng = np.random.default_rng(1)
    base = rng.normal(size=(500, 3))
    topo = np.hstack([base, base @ rng.normal(size=(3, 5)) + 0.05 * rng.normal(size=(500, 5))])
    p = TopoPCA(0.90).fit(topo)
    assert p.explained_variance_ratio_.sum() >= 0.90 and p.n_components_ <= 4
    assert p.transform(topo[:10]).shape == (10, p.n_components_)


def test_channel_scaler_ignores_nan():
    x = np.random.default_rng(2).normal(5, 2, size=(20, 6, 30)); x[0, 0, :5] = np.nan
    z = ChannelScaler().fit(x).transform(x)
    assert abs(np.nanmean(z[:, 1])) < 1e-9


def test_constrained_segments_never_cross_units():
    H = W = 60
    rng = np.random.default_rng(3)
    img = rng.random((H, W, 3))
    units = np.zeros((H, W), int)
    units[:, :30] = 1; units[:30, 30:] = 2; units[30:, 30:] = 3
    units[:, 58:] = 0                                   # franja fuera
    seg = segment_image(img, scale=20, min_size=3)
    out = constrain_to_units(seg, units, min_pixels=11)
    assert (out[units == 0] == 0).all() and (out[units > 0] > 0).all()
    for k in np.unique(out[out > 0]):
        assert len(np.unique(units[out == k])) == 1     # un segmento = una sola unidad
    sizes = np.bincount(out.ravel())[1:]
    assert (sizes >= 11).mean() > 0.95                  # casi todos cumplen el mínimo
