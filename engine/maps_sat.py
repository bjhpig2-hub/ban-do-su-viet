"""Satellite-style map textures (Blue Marble colour + crisp Natural Earth coast + relief shading).
python3 maps_sat.py  -> data/tex_{A,B}_sat.png (masks reuse data/mask_{A,B}.png)"""
import os, numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage
import maps
Image.MAX_IMAGE_PIXELS = None
D = maps.DATA

def sample(img, lon, lat):
    H, W = img.shape[:2]
    x = (lon + 180) / 360 * W - 0.5; y = (90 - lat) / 180 * H - 0.5
    return np.stack([ndimage.map_coordinates(img[..., c], [y, x], order=3, mode="nearest") for c in range(img.shape[2])], -1)

def build(name):
    lon0, lon1, lat0, lat1, S = maps.TEX[name]
    m = np.asarray(Image.open(f"{D}/mask_{name}.png").convert("L")).astype(np.float32) / 255
    th, tw = m.shape
    ys, xs = np.mgrid[0:th, 0:tw].astype(np.float32)
    lon = lon0 + xs / (maps.C * S); lat = lat1 - ys / S
    bm = np.asarray(Image.open(f"{D}/bm4k.jpg").convert("RGB")).astype(np.float32)
    topo = np.asarray(Image.open(f"{D}/topo2k.png").convert("L")).astype(np.float32)[..., None]
    col = sample(bm, lon, lat)
    el = sample(ndimage.gaussian_filter(topo, (1.2, 1.2, 0)), lon, lat)[..., 0] / 255.0
    rs = np.random.RandomState(3)
    def fbm(scale, oct_):
        acc = np.zeros((th, tw), np.float32); amp = 1; tot = 0
        for o in range(oct_):
            sh = (max(2, int(th / scale * 2 ** o)), max(2, int(tw / scale * 2 ** o)))
            n = rs.rand(*sh).astype(np.float32)
            acc += np.asarray(Image.fromarray((n * 255).astype(np.uint8)).resize((tw, th), Image.BICUBIC)).astype(np.float32) / 255 * amp
            tot += amp; amp *= 0.5
        return acc / tot
    # ridged detail where the land is high -> mountain texture
    r = 1 - np.abs(fbm(S * 0.35, 6) * 2 - 1)
    hgt = el * 1.0 + (r ** 2.0) * (0.03 + 0.4 * np.clip(el * 3, 0, 1)) * 0.22
    gy, gx = np.gradient(ndimage.gaussian_filter(hgt, 1.0))
    k = S * 1.6
    shade = np.clip(1.0 + (-gx * 0.7 + gy * 0.7) * k * 0.8, 0.6, 1.4)
    idx = ndimage.distance_transform_edt(m < 0.5, return_distances=False, return_indices=True) if False else None
    inner = ndimage.binary_erosion(m > 0.5, iterations=int(S * 0.06) + 1)
    _, (iy, ix) = ndimage.distance_transform_edt(~inner, return_indices=True)
    land = col[iy, ix]
    # colour grade: richer greens / earth tones, slight contrast
    land = (land - land.mean(axis=(0, 1), keepdims=True)) * 1.25 + land.mean(axis=(0, 1), keepdims=True)
    land = land * shade[..., None] * 0.95
    land = land * (0.94 + 0.12 * fbm(S * 0.05, 3)[..., None])
    lum = col.mean(-1, keepdims=True)
    sea = np.array([8, 22, 44], np.float32) + (lum - lum.mean()) * np.array([0.15, 0.25, 0.4])
    dsea = ndimage.distance_transform_edt(m < 0.5) / S
    sea = sea + np.exp(-dsea * 3.0)[..., None] * np.array([10, 34, 48])
    out = sea * (1 - m[..., None]) + land * m[..., None]
    # coast highlight
    e = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.FIND_EDGES).filter(ImageFilter.GaussianBlur(0.8))).astype(np.float32) / 255
    out = out * (1 - e[..., None] * 0.5) + np.array([210, 225, 230]) * e[..., None] * 0.5
    Image.fromarray(out.clip(0, 255).astype(np.uint8)).save(f"{D}/tex_{name}_sat.png")

if __name__ == "__main__":
    for k in maps.TEX: build(k); print("built", k)
