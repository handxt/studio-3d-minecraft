#!/usr/bin/env python3
"""fast_render.py — custom fast rasterizer for Studio 3D Minecraft.

Reads a geometry/animation dump produced by dump_scene.py (for scene.json) or
extract_dump.py (for Blender scene.py), then rasterizes every frame with tiled
numba kernels: textured triangles with mip levels, per-face lambert + sun shadow
map, alpha cutout, alpha blend, plus optional Java-style aesthetic shaders
(Shader/*.json: sky gradient, waving foliage, Fresnel reflective water with
procedural wave normals, distance fog, bloom, ACES tone mapping).

Usage:
  python fast_render.py --dump dump.npz --out video_only.mp4 --shader complementary
  python fast_render.py --dump dump.npz --only 1,150,240 --preview-dir prev --shader bsl_warm
"""
import argparse
import math
import subprocess
import time

import numpy as np
import numba

from shader_loader import (
    TEX_GLASS,
    TEX_LEAVES,
    TEX_NORMAL,
    TEX_PLANT,
    TEX_WATER,
    dir_from_angles,
    load_shader,
    load_time,
)

TILE = 16
MAX_MIP = 6


# --------------------------------------------------------------------- kernels
@numba.njit(parallel=True, fastmath=True)
def render_sky_kernel(crot, fov_y, to_sun,
                      zenith, horizon, sun_glow, glow_pow, glow_int, sun_disc,
                      color, img_w, img_h):
    f = (img_h * 0.5) / np.tan(fov_y * 0.5)
    hw = img_w * 0.5
    hh = img_h * 0.5
    for y in numba.prange(img_h):
        vy = (hh - (y + 0.5)) / f
        for x in range(img_w):
            vx = ((x + 0.5) - hw) / f
            vz = -1.0
            inv = 1.0 / np.sqrt(vx * vx + vy * vy + vz * vz)
            lx = vx * inv
            ly = vy * inv
            lz = vz * inv
            rx = crot[0, 0] * lx + crot[0, 1] * ly + crot[0, 2] * lz
            ry = crot[1, 0] * lx + crot[1, 1] * ly + crot[1, 2] * lz
            rz = crot[2, 0] * lx + crot[2, 1] * ly + crot[2, 2] * lz
            h = rz if rz > 0.0 else 0.0
            if h > 1.0:
                h = 1.0
            t = h ** 0.55
            sr = horizon[0] + (zenith[0] - horizon[0]) * t
            sg = horizon[1] + (zenith[1] - horizon[1]) * t
            sb = horizon[2] + (zenith[2] - horizon[2]) * t
            sdot = rx * to_sun[0] + ry * to_sun[1] + rz * to_sun[2]
            if sdot > 0.0:
                g = (sdot ** glow_pow) * glow_int
                if sdot > sun_disc:
                    g += 1.4
                sr += sun_glow[0] * g
                sg += sun_glow[1] * g
                sb += sun_glow[2] * g
            color[y, x, 0] = sr
            color[y, x, 1] = sg
            color[y, x, 2] = sb


@numba.njit(parallel=True, fastmath=True)
def raster_opaque(sxy, w, uv, tex_id, trip_mip, sun_s, fill_s, nrm, wpos,
                  atlas, tex_y0l, tex_wl, tex_hl, tex_mode, emission,
                  color, depth,
                  amb, sun_col, fill_col,
                  shadow, use_shadow, s_right, s_up, s_tosun,
                  sh_min_u, sh_size_u, sh_min_v, sh_size_v, sh_w, sh_h, sh_bias,
                  img_w, img_h, tex_levels,
                  use_shader, shadow_tint, hemi_sky_boost,
                  em_boost, em_tint, sky_horizon, fog_start, fog_span, fog_density):
    n_strips = 32
    for strip in numba.prange(n_strips):
        ry0 = strip * img_h // n_strips
        ry1 = (strip + 1) * img_h // n_strips
        for ti in range(sxy.shape[0]):
            ax = sxy[ti, 0, 0]
            ay = sxy[ti, 0, 1]
            bx = sxy[ti, 1, 0]
            by = sxy[ti, 1, 1]
            cx = sxy[ti, 2, 0]
            cy = sxy[ti, 2, 1]
            mn_y = ay
            if by < mn_y:
                mn_y = by
            if cy < mn_y:
                mn_y = cy
            mx_y = ay
            if by > mx_y:
                mx_y = by
            if cy > mx_y:
                mx_y = cy
            if mx_y < ry0 or mn_y >= ry1:
                continue
            den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if den == 0.0:
                continue
            x0 = int(min(ax, min(bx, cx)))
            x1 = int(max(ax, max(bx, cx))) + 1
            y0 = int(mn_y)
            y1 = int(mx_y) + 1
            if x0 < 0:
                x0 = 0
            if y0 < ry0:
                y0 = ry0
            if x1 > img_w:
                x1 = img_w
            if y1 > ry1:
                y1 = ry1
            mid = tex_id[ti]
            mode = tex_mode[mid]
            iwa = 1.0 / w[ti, 0]
            iwb = 1.0 / w[ti, 1]
            iwc = 1.0 / w[ti, 2]
            u0 = uv[ti, 0, 0] * iwa
            v0 = uv[ti, 0, 1] * iwa
            u1 = uv[ti, 1, 0] * iwb
            v1 = uv[ti, 1, 1] * iwb
            u2 = uv[ti, 2, 0] * iwc
            v2 = uv[ti, 2, 1] * iwc
            wx0 = wpos[ti, 0, 0] * iwa
            wy0 = wpos[ti, 0, 1] * iwa
            wz0 = wpos[ti, 0, 2] * iwa
            wx1 = wpos[ti, 1, 0] * iwb
            wy1 = wpos[ti, 1, 1] * iwb
            wz1 = wpos[ti, 1, 2] * iwb
            wx2 = wpos[ti, 2, 0] * iwc
            wy2 = wpos[ti, 2, 1] * iwc
            wz2 = wpos[ti, 2, 2] * iwc
            emr = emission[mid, 0] * em_boost * em_tint[0]
            emg = emission[mid, 1] * em_boost * em_tint[1]
            emb = emission[mid, 2] * em_boost * em_tint[2]
            tw0 = tex_wl[mid, 0]
            th0 = tex_hl[mid, 0]
            max_lvl = tex_levels[mid] - 1
            dx10 = bx - ax
            dy10 = by - ay
            dx20 = cx - ax
            dy20 = cy - ay
            detg = dx10 * dy20 - dx20 * dy10
            if detg == 0.0:
                detg = 1e-9
            gAu_dx = ((u1 - u0) * dy20 - (u2 - u0) * dy10) / detg
            gAu_dy = (dx10 * (u2 - u0) - dx20 * (u1 - u0)) / detg
            gAv_dx = ((v1 - v0) * dy20 - (v2 - v0) * dy10) / detg
            gAv_dy = (dx10 * (v2 - v0) - dx20 * (v1 - v0)) / detg
            gB_dx = ((iwb - iwa) * dy20 - (iwc - iwa) * dy10) / detg
            gB_dy = (dx10 * (iwc - iwa) - dx20 * (iwb - iwa)) / detg
            sunv = sun_s[ti]
            fillv = fill_s[ti]
            hemi = (0.5 + 0.5 * nrm[ti, 2]) * hemi_sky_boost if use_shader else 0.0
            for y in range(y0, y1):
                py = y + 0.5
                for x in range(x0, x1):
                    px = x + 0.5
                    l0 = ((by - cy) * (px - cx) + (cx - bx) * (py - cy)) / den
                    l1 = ((cy - ay) * (px - cx) + (ax - cx) * (py - cy)) / den
                    l2 = 1.0 - l0 - l1
                    if l0 < -0.001 or l1 < -0.001 or l2 < -0.001:
                        continue
                    iw_s = l0 * iwa + l1 * iwb + l2 * iwc
                    if iw_s <= 0.0:
                        continue
                    cand = 1.0 / iw_s
                    if cand >= depth[y, x]:
                        continue
                    uu = (l0 * u0 + l1 * u1 + l2 * u2) / iw_s
                    vv = (l0 * v0 + l1 * v1 + l2 * v2) / iw_s
                    if mode == 1:
                        lvl = 0
                    else:
                        dudx = (gAu_dx - uu * gB_dx) / iw_s * tw0
                        dvdx = (gAv_dx - vv * gB_dx) / iw_s * th0
                        dudy = (gAu_dy - uu * gB_dy) / iw_s * tw0
                        dvdy = (gAv_dy - vv * gB_dy) / iw_s * th0
                        rhox = np.sqrt(dudx * dudx + dvdx * dvdx)
                        rhoy = np.sqrt(dudy * dudy + dvdy * dvdy)
                        rho = rhox if rhox > rhoy else rhoy
                        if rho <= 1.0:
                            lvl = 0
                        else:
                            lvl = int(np.log2(rho))
                            if lvl > max_lvl:
                                lvl = max_lvl
                            if lvl < 0:
                                lvl = 0
                    tw = tex_wl[mid, lvl]
                    th = tex_hl[mid, lvl]
                    txp = int(uu * tw)
                    typ = int(vv * th)
                    if txp < 0:
                        txp = 0
                    elif txp >= tw:
                        txp = tw - 1
                    if typ < 0:
                        typ = 0
                    elif typ >= th:
                        typ = th - 1
                    ay0 = tex_y0l[mid, lvl] + typ
                    if mode == 1 and atlas[ay0, txp, 3] < 0.5:
                        continue
                    sh = 1.0
                    if use_shadow and sunv > 0.0001:
                        wx = (l0 * wx0 + l1 * wx1 + l2 * wx2) / iw_s + nrm[ti, 0] * 0.15
                        wy = (l0 * wy0 + l1 * wy1 + l2 * wy2) / iw_s + nrm[ti, 1] * 0.15
                        wz = (l0 * wz0 + l1 * wz1 + l2 * wz2) / iw_s + nrm[ti, 2] * 0.15
                        su = wx * s_right[0] + wy * s_right[1] + wz * s_right[2]
                        sv = wx * s_up[0] + wy * s_up[1] + wz * s_up[2]
                        sd = wx * s_tosun[0] + wy * s_tosun[1] + wz * s_tosun[2]
                        si = int((su - sh_min_u) / sh_size_u * sh_w)
                        sj = int((sv - sh_min_v) / sh_size_v * sh_h)
                        if 0 <= si < sh_w and 0 <= sj < sh_h:
                            lit = 0.0
                            for oy in range(-1, 2):
                                for ox in range(-1, 2):
                                    ci = si + ox
                                    cj = sj + oy
                                    if ci < 0:
                                        ci = 0
                                    elif ci >= sh_w:
                                        ci = sh_w - 1
                                    if cj < 0:
                                        cj = 0
                                    elif cj >= sh_h:
                                        cj = sh_h - 1
                                    if shadow[cj, ci] <= sd + sh_bias:
                                        lit += 1.0
                            sh = lit * 0.1111111111111111
                    if use_shader:
                        eff_sh = sh if sunv > 0.0001 else 0.0
                        str_r = shadow_tint[0] + (1.0 - shadow_tint[0]) * eff_sh
                        str_g = shadow_tint[1] + (1.0 - shadow_tint[1]) * eff_sh
                        str_b = shadow_tint[2] + (1.0 - shadow_tint[2]) * eff_sh
                        ar = (amb[0] + sky_horizon[0] * hemi) * str_r
                        ag = (amb[1] + sky_horizon[1] * hemi) * str_g
                        ab = (amb[2] + sky_horizon[2] * hemi) * str_b
                    else:
                        ar, ag, ab = amb[0], amb[1], amb[2]
                    lr = ar + sun_col[0] * sunv * sh + fill_col[0] * fillv
                    lg = ag + sun_col[1] * sunv * sh + fill_col[1] * fillv
                    lb = ab + sun_col[2] * sunv * sh + fill_col[2] * fillv
                    cr = atlas[ay0, txp, 0] * lr + emr
                    cg = atlas[ay0, txp, 1] * lg + emg
                    cb = atlas[ay0, txp, 2] * lb + emb
                    if use_shader and fog_density > 0.0:
                        ff = (cand - fog_start) / fog_span
                        if ff > 0.0:
                            if ff > 1.0:
                                ff = 1.0
                            ff *= fog_density
                            invf = 1.0 - ff
                            cr = cr * invf + sky_horizon[0] * ff
                            cg = cg * invf + sky_horizon[1] * ff
                            cb = cb * invf + sky_horizon[2] * ff
                    color[y, x, 0] = cr
                    color[y, x, 1] = cg
                    color[y, x, 2] = cb
                    depth[y, x] = cand


@numba.njit(fastmath=True)
def raster_blend(sxy, w, uv, tex_id, trip_mip, sun_s, fill_s, nrm, wpos,
                 atlas, tex_y0l, tex_wl, tex_hl, emission, tex_kind,
                 color, depth, water_depth, amb, sun_col, fill_col, img_w, img_h,
                 use_shader, cpos, to_sun, t_sec,
                 sky_zenith, sky_horizon, sun_glow, glow_pow, glow_int,
                 water_tint, water_alpha, fresnel_pow, fresnel_str,
                 spec_str, spec_pow, ripple_scale, ripple_speed, ripple_str,
                 fog_start, fog_span, fog_density):
    for ti in range(sxy.shape[0]):
        ax = sxy[ti, 0, 0]
        ay = sxy[ti, 0, 1]
        bx = sxy[ti, 1, 0]
        by = sxy[ti, 1, 1]
        cx = sxy[ti, 2, 0]
        cy = sxy[ti, 2, 1]
        den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if den == 0.0:
            continue
        x0 = int(min(ax, min(bx, cx)))
        x1 = int(max(ax, max(bx, cx))) + 1
        y0 = int(min(ay, min(by, cy)))
        y1 = int(max(ay, max(by, cy))) + 1
        if x0 < 0:
            x0 = 0
        if y0 < 0:
            y0 = 0
        if x1 > img_w:
            x1 = img_w
        if y1 > img_h:
            y1 = img_h
        mid = tex_id[ti]
        kind = tex_kind[mid]
        lvl = trip_mip[ti]
        iwa = 1.0 / w[ti, 0]
        iwb = 1.0 / w[ti, 1]
        iwc = 1.0 / w[ti, 2]
        u0 = uv[ti, 0, 0] * iwa
        v0 = uv[ti, 0, 1] * iwa
        u1 = uv[ti, 1, 0] * iwb
        v1 = uv[ti, 1, 1] * iwb
        u2 = uv[ti, 2, 0] * iwc
        v2 = uv[ti, 2, 1] * iwc
        wx0 = wpos[ti, 0, 0] * iwa
        wy0 = wpos[ti, 0, 1] * iwa
        wz0 = wpos[ti, 0, 2] * iwa
        wx1 = wpos[ti, 1, 0] * iwb
        wy1 = wpos[ti, 1, 1] * iwb
        wz1 = wpos[ti, 1, 2] * iwb
        wx2 = wpos[ti, 2, 0] * iwc
        wy2 = wpos[ti, 2, 1] * iwc
        wz2 = wpos[ti, 2, 2] * iwc
        fnx = nrm[ti, 0]
        fny = nrm[ti, 1]
        fnz = nrm[ti, 2]
        lr = amb[0] + sun_col[0] * sun_s[ti] + fill_col[0] * fill_s[ti]
        lg = amb[1] + sun_col[1] * sun_s[ti] + fill_col[1] * fill_s[ti]
        lb = amb[2] + sun_col[2] * sun_s[ti] + fill_col[2] * fill_s[ti]
        tw = tex_wl[mid, lvl]
        th = tex_hl[mid, lvl]
        y0l = tex_y0l[mid, lvl]
        is_water = use_shader and kind == 3
        for y in range(y0, y1):
            py = y + 0.5
            for x in range(x0, x1):
                px = x + 0.5
                l0 = ((by - cy) * (px - cx) + (cx - bx) * (py - cy)) / den
                l1 = ((cy - ay) * (px - cx) + (ax - cx) * (py - cy)) / den
                l2 = 1.0 - l0 - l1
                if l0 < -0.001 or l1 < -0.001 or l2 < -0.001:
                    continue
                iw_s = l0 * iwa + l1 * iwb + l2 * iwc
                if iw_s <= 0.0:
                    continue
                cand = 1.0 / iw_s
                if cand >= depth[y, x]:
                    continue
                if is_water and cand >= water_depth[y, x]:
                    continue
                uu = (l0 * u0 + l1 * u1 + l2 * u2) / iw_s
                vv = (l0 * v0 + l1 * v1 + l2 * v2) / iw_s
                if is_water:
                    wx = (l0 * wx0 + l1 * wx1 + l2 * wx2) / iw_s
                    wy = (l0 * wy0 + l1 * wy1 + l2 * wy2) / iw_s
                    wz = (l0 * wz0 + l1 * wz1 + l2 * wz2) / iw_s
                    # Scroll water texture subtly with time
                    uu = (uu + t_sec * 0.04) % 1.0
                    vv = (vv + t_sec * 0.025) % 1.0
                txp = int(uu * tw)
                typ = int(vv * th)
                if txp < 0:
                    txp = 0
                elif txp >= tw:
                    txp = tw - 1
                if typ < 0:
                    typ = 0
                elif typ >= th:
                    typ = th - 1
                ay0 = y0l + typ
                a = atlas[ay0, txp, 3]
                if a <= 0.003 and not is_water:
                    continue
                if is_water:
                    # Procedural multi-wave surface normal
                    p1 = wx * ripple_scale + t_sec * ripple_speed
                    p2 = wy * ripple_scale * 1.23 - t_sec * ripple_speed * 0.85
                    p3 = (wx + wy) * ripple_scale * 0.71 + t_sec * ripple_speed * 1.15
                    nx = fnx + (np.cos(p1) + 0.6 * np.cos(p3)) * ripple_str
                    ny = fny + (np.sin(p2) + 0.6 * np.sin(p3)) * ripple_str
                    nz = fnz
                    nlen = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
                    nx *= nlen
                    ny *= nlen
                    nz *= nlen
                    vx = cpos[0] - wx
                    vy = cpos[1] - wy
                    vz = cpos[2] - wz
                    vlen = 1.0 / np.sqrt(vx * vx + vy * vy + vz * vz + 1e-9)
                    vx *= vlen
                    vy *= vlen
                    vz *= vlen
                    ndv = nx * vx + ny * vy + nz * vz
                    if ndv < 0.0:
                        ndv = 0.0
                    fres = ((1.0 - ndv) ** fresnel_pow) * fresnel_str
                    if fres > 0.94:
                        fres = 0.94
                    # Reflected ray into procedural sky gradient
                    rx = 2.0 * ndv * nx - vx
                    ry = 2.0 * ndv * ny - vy
                    rz = 2.0 * ndv * nz - vz
                    rh = rz if rz > 0.0 else 0.0
                    if rh > 1.0:
                        rh = 1.0
                    rt = rh ** 0.55
                    refl_r = sky_horizon[0] + (sky_zenith[0] - sky_horizon[0]) * rt
                    refl_g = sky_horizon[1] + (sky_zenith[1] - sky_horizon[1]) * rt
                    refl_b = sky_horizon[2] + (sky_zenith[2] - sky_horizon[2]) * rt
                    rdot = rx * to_sun[0] + ry * to_sun[1] + rz * to_sun[2]
                    if rdot > 0.0:
                        rglow = (rdot ** glow_pow) * glow_int
                        refl_r += sun_glow[0] * rglow
                        refl_g += sun_glow[1] * rglow
                        refl_b += sun_glow[2] * rglow
                    # Blinn-Phong sun sparkle on water ripples
                    hx = to_sun[0] + vx
                    hy = to_sun[1] + vy
                    hz = to_sun[2] + vz
                    hlen = 1.0 / np.sqrt(hx * hx + hy * hy + hz * hz + 1e-9)
                    ndh = nx * (hx * hlen) + ny * (hy * hlen) + nz * (hz * hlen)
                    spec = (ndh ** spec_pow) * spec_str if ndh > 0.0 else 0.0
                    # Water base color + reflection + caustic sparkle
                    tex_lum = 0.65 + 0.35 * (atlas[ay0, txp, 0] + atlas[ay0, txp, 1] + atlas[ay0, txp, 2]) * 0.3333
                    wr = water_tint[0] * tex_lum * lr
                    wg = water_tint[1] * tex_lum * lg
                    wb = water_tint[2] * tex_lum * lb
                    sr = wr * (1.0 - fres) + refl_r * fres + sun_col[0] * spec
                    sg = wg * (1.0 - fres) + refl_g * fres + sun_col[1] * spec
                    sb = wb * (1.0 - fres) + refl_b * fres + sun_col[2] * spec
                    out_a = water_alpha + fres * 0.28
                    if out_a > 0.96:
                        out_a = 0.96
                    water_depth[y, x] = cand
                else:
                    sr = atlas[ay0, txp, 0] * lr + emission[mid, 0]
                    sg = atlas[ay0, txp, 1] * lg + emission[mid, 1]
                    sb = atlas[ay0, txp, 2] * lb + emission[mid, 2]
                    out_a = a
                if use_shader and fog_density > 0.0:
                    ff = (cand - fog_start) / fog_span
                    if ff > 0.0:
                        if ff > 1.0:
                            ff = 1.0
                        ff *= fog_density
                        invf = 1.0 - ff
                        sr = sr * invf + sky_horizon[0] * ff
                        sg = sg * invf + sky_horizon[1] * ff
                        sb = sb * invf + sky_horizon[2] * ff
                ia = 1.0 - out_a
                color[y, x, 0] = sr * out_a + color[y, x, 0] * ia
                color[y, x, 1] = sg * out_a + color[y, x, 1] * ia
                color[y, x, 2] = sb * out_a + color[y, x, 2] * ia


@numba.njit(parallel=True, fastmath=True)
def raster_shadow(sxy, sdep, uv, tex_id,
                  atlas, tex_y0, tex_w, tex_h, tex_mode,
                  shadow, img_w, img_h):
    n_strips = 32
    for strip in numba.prange(n_strips):
        ry0 = strip * img_h // n_strips
        ry1 = (strip + 1) * img_h // n_strips
        for ti in range(sxy.shape[0]):
            ax = sxy[ti, 0, 0]
            ay = sxy[ti, 0, 1]
            bx = sxy[ti, 1, 0]
            by = sxy[ti, 1, 1]
            cx = sxy[ti, 2, 0]
            cy = sxy[ti, 2, 1]
            mn_y = ay
            if by < mn_y:
                mn_y = by
            if cy < mn_y:
                mn_y = cy
            mx_y = ay
            if by > mx_y:
                mx_y = by
            if cy > mx_y:
                mx_y = cy
            if mx_y < ry0 or mn_y >= ry1:
                continue
            den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if den == 0.0:
                continue
            x0 = int(min(ax, min(bx, cx)))
            x1 = int(max(ax, max(bx, cx))) + 1
            y0 = int(mn_y)
            y1 = int(mx_y) + 1
            if x0 < 0:
                x0 = 0
            if y0 < ry0:
                y0 = ry0
            if x1 > img_w:
                x1 = img_w
            if y1 > ry1:
                y1 = ry1
            mid = tex_id[ti]
            mode = tex_mode[mid]
            tw = tex_w[mid]
            th = tex_h[mid]
            y0a = tex_y0[mid]
            for y in range(y0, y1):
                py = y + 0.5
                for x in range(x0, x1):
                    px = x + 0.5
                    l0 = ((by - cy) * (px - cx) + (cx - bx) * (py - cy)) / den
                    l1 = ((cy - ay) * (px - cx) + (ax - cx) * (py - cy)) / den
                    l2 = 1.0 - l0 - l1
                    if l0 < -0.001 or l1 < -0.001 or l2 < -0.001:
                        continue
                    cand = l0 * sdep[ti, 0] + l1 * sdep[ti, 1] + l2 * sdep[ti, 2]
                    if cand <= shadow[y, x]:
                        continue
                    if mode == 1:
                        uu = l0 * uv[ti, 0, 0] + l1 * uv[ti, 1, 0] + l2 * uv[ti, 2, 0]
                        vv = l0 * uv[ti, 0, 1] + l1 * uv[ti, 1, 1] + l2 * uv[ti, 2, 1]
                        txp = int(uu * tw)
                        typ = int(vv * th)
                        if txp < 0:
                            txp = 0
                        elif txp >= tw:
                            txp = tw - 1
                        if typ < 0:
                            typ = 0
                        elif typ >= th:
                            typ = th - 1
                        if atlas[y0a + typ, txp, 3] < 0.5:
                            continue
                    shadow[y, x] = cand


@numba.njit(parallel=True, fastmath=True)
def bloom_extract_kernel(color, thresh, bw, bh, out_buf):
    for y in numba.prange(bh):
        sy = y * 4
        for x in range(bw):
            sx = x * 4
            r = color[sy, sx, 0]
            g = color[sy, sx, 1]
            b = color[sy, sx, 2]
            lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
            if lum > thresh:
                scale = (lum - thresh) / (lum + 1e-5)
                out_buf[y, x, 0] = r * scale
                out_buf[y, x, 1] = g * scale
                out_buf[y, x, 2] = b * scale
            else:
                out_buf[y, x, 0] = 0.0
                out_buf[y, x, 1] = 0.0
                out_buf[y, x, 2] = 0.0


@numba.njit(parallel=True, fastmath=True)
def box_blur_h(src, dst, rad, w, h):
    for y in numba.prange(h):
        for x in range(w):
            r = g = b = 0.0
            cnt = 0
            x0 = x - rad if x - rad > 0 else 0
            x1 = x + rad if x + rad < w - 1 else w - 1
            for k in range(x0, x1 + 1):
                r += src[y, k, 0]
                g += src[y, k, 1]
                b += src[y, k, 2]
                cnt += 1
            inv = 1.0 / cnt
            dst[y, x, 0] = r * inv
            dst[y, x, 1] = g * inv
            dst[y, x, 2] = b * inv


@numba.njit(parallel=True, fastmath=True)
def box_blur_v(src, dst, rad, w, h):
    for y in numba.prange(h):
        y0 = y - rad if y - rad > 0 else 0
        y1 = y + rad if y + rad < h - 1 else h - 1
        inv = 1.0 / (y1 - y0 + 1)
        for x in range(w):
            r = g = b = 0.0
            for k in range(y0, y1 + 1):
                r += src[k, x, 0]
                g += src[k, x, 1]
                b += src[k, x, 2]
            dst[y, x, 0] = r * inv
            dst[y, x, 1] = g * inv
            dst[y, x, 2] = b * inv


@numba.njit(parallel=True, fastmath=True)
def post_process_kernel(color, bloom_buf, bloom_str, exposure, saturation,
                        contrast, use_aces, vignette, lut, out):
    h = color.shape[0]
    w = color.shape[1]
    bh = bloom_buf.shape[0]
    bw = bloom_buf.shape[1]
    hw = w * 0.5
    hh = h * 0.5
    for y in numba.prange(h):
        ny = (y + 0.5 - hh) / hh
        by_f = y * 0.25
        by0 = int(by_f)
        by1 = by0 + 1 if by0 + 1 < bh else bh - 1
        fy = by_f - by0
        for x in range(w):
            nx = (x + 0.5 - hw) / hw
            r = color[y, x, 0]
            g = color[y, x, 1]
            b = color[y, x, 2]
            if bloom_str > 0.0:
                bx_f = x * 0.25
                bx0 = int(bx_f)
                bx1 = bx0 + 1 if bx0 + 1 < bw else bw - 1
                fx = bx_f - bx0
                w00 = (1.0 - fx) * (1.0 - fy)
                w10 = fx * (1.0 - fy)
                w01 = (1.0 - fx) * fy
                w11 = fx * fy
                r += bloom_str * (bloom_buf[by0, bx0, 0] * w00 + bloom_buf[by0, bx1, 0] * w10 + bloom_buf[by1, bx0, 0] * w01 + bloom_buf[by1, bx1, 0] * w11)
                g += bloom_str * (bloom_buf[by0, bx0, 1] * w00 + bloom_buf[by0, bx1, 1] * w10 + bloom_buf[by1, bx0, 1] * w01 + bloom_buf[by1, bx1, 1] * w11)
                b += bloom_str * (bloom_buf[by0, bx0, 2] * w00 + bloom_buf[by0, bx1, 2] * w10 + bloom_buf[by1, bx0, 2] * w01 + bloom_buf[by1, bx1, 2] * w11)
            r *= exposure
            g *= exposure
            b *= exposure
            if use_aces:
                r = (r * (2.51 * r + 0.03)) / (r * (2.43 * r + 0.59) + 0.14)
                g = (g * (2.51 * g + 0.03)) / (g * (2.43 * g + 0.59) + 0.14)
                b = (b * (2.51 * b + 0.03)) / (b * (2.43 * b + 0.59) + 0.14)
            # Saturation
            lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
            r = lum + (r - lum) * saturation
            g = lum + (g - lum) * saturation
            b = lum + (b - lum) * saturation
            # Contrast around 0.5 linear-ish midpoint (0.22 in linear)
            if contrast != 1.0:
                r = 0.22 + (r - 0.22) * contrast
                g = 0.22 + (g - 0.22) * contrast
                b = 0.22 + (b - 0.22) * contrast
            # Vignette
            if vignette > 0.0:
                v = 1.0 - vignette * (nx * nx + ny * ny) * 0.55
                if v < 0.2:
                    v = 0.2
                r *= v
                g *= v
                b *= v
            for c_idx, val in ((0, r), (1, g), (2, b)):
                if val < 0.0:
                    val = 0.0
                elif val > 1.0:
                    val = 1.0
                out[y, x, c_idx] = lut[int(val * 4095.0 + 0.5)]


@numba.njit(parallel=True, fastmath=True)
def encode_kernel(color, lut, out):
    for y in numba.prange(color.shape[0]):
        for x in range(color.shape[1]):
            for c in range(3):
                v = color[y, x, c]
                if v < 0.0:
                    v = 0.0
                elif v > 1.0:
                    v = 1.0
                out[y, x, c] = lut[int(v * 4095.0 + 0.5)]


_LUT_N = 4096
_x = np.arange(_LUT_N, dtype=np.float64) / (_LUT_N - 1)
_SRGB_LUT = (np.clip(np.where(_x <= 0.0031308, _x * 12.92,
                              1.055 * np.power(_x, 1.0 / 2.4) - 0.055), 0, 1) * 255 + 0.5).astype(np.uint8)


def norm(v):
    v = np.asarray(v, dtype=np.float64)
    n = np.linalg.norm(v)
    return (v / n).astype(np.float32) if n > 0 else v.astype(np.float32)


def down2(a):
    h, w = a.shape[0], a.shape[1]
    h2, w2 = h // 2, w // 2
    if h2 == 0 or w2 == 0:
        return None
    return a[:h2 * 2, :w2 * 2].reshape(h2, 2, w2, 2, 4).mean(axis=(1, 3)).astype(np.float32)


# --------------------------------------------------------------------- engine
class Engine:
    def __init__(self, dump_path, resx, resy, use_shadow=True, shadow_size=2048,
                 shader_spec=None, time_spec=None):
        d = np.load(dump_path)
        self.verts = d['verts'].astype(np.float32)
        self.tris = d['tris'].astype(np.int64)
        self.tri_uv = d['tri_uv'].astype(np.float32)
        self.tri_mat = d['tri_mat'].astype(np.int64)
        self.obj_range = d['obj_range'].astype(np.int64)
        self.mats = d['obj_mats'].astype(np.float32)
        self.cam_mats = d['cam_mats'].astype(np.float32)
        self.sky = d['sky'].astype(np.float32)
        self.amb = d['amb'].astype(np.float32)
        self.sun_e = d['sun_energy'].astype(np.float32)
        self.fill_e = d['fill_energy'].astype(np.float32)
        self.black = d['black_frames'].astype(bool)
        self.frame_start = int(d['frame_start'])
        self.fps = int(d['fps'])
        self.fov_y = float(d['fov_y'])
        self.to_sun = norm(d['sun_dir'])
        self.to_fill = norm(d['fill_dir'])
        self.sun_col = d['sun_color'].astype(np.float32)
        self.fill_col = d['fill_color'].astype(np.float32)
        self.use_shadow = use_shadow
        self.shadow_size = shadow_size
        tn = int(d['tex_count'])
        self.tex_mode = d['tex_alpha_mode'].astype(np.int64)
        self.emission = d['tex_emission'].astype(np.float32)
        self.tri_tex = d['tri_mat'].astype(np.int64)
        if 'tex_kind' in d:
            self.tex_kind = d['tex_kind'].astype(np.int64)
        else:
            self.tex_kind = np.zeros(tn, dtype=np.int64)

        if shader_spec is None and 'shader_name' in d:
            sname = str(d['shader_name'].item())
            shader_spec = sname if sname else None
        if time_spec is None and 'time_name' in d:
            tname = str(d['time_name'].item())
            time_spec = tname if tname else None
        self.shader = load_shader(shader_spec)
        self.time_cfg = load_time(time_spec)
        self.use_shader = self.shader is not None

        if self.time_cfg is not None:
            s_cfg = self.time_cfg['sun']
            f_cfg = self.time_cfg['fill']
            k_cfg = self.time_cfg['sky']
            self.to_sun = norm(dir_from_angles(s_cfg['elevation_deg'], s_cfg['azimuth_deg']))
            self.to_fill = norm(dir_from_angles(f_cfg['elevation_deg'], f_cfg['azimuth_deg']))
            self.sun_col = np.asarray(s_cfg.get('color', [1.0, 1.0, 1.0]), dtype=np.float32)
            self.fill_col = np.asarray(f_cfg.get('color', [1.0, 1.0, 1.0]), dtype=np.float32)
            self.sun_e[:] = float(s_cfg.get('energy', 3.0))
            self.fill_e[:] = float(f_cfg.get('energy', 1.2))
            self.sky[:] = np.asarray(k_cfg.get('horizon', [0.3, 0.5, 0.8]), dtype=np.float32)
            amb_rgb = np.asarray(k_cfg.get('ambient_color', [0.3, 0.5, 0.8]), dtype=np.float32) * float(k_cfg.get('ambient_strength', 0.8))
            self.amb[:] = amb_rgb

        # Precompute per-vertex wind kind (leaves=1, plant=2, water=3)
        self.vert_wind = np.zeros(self.verts.shape[0], dtype=np.int8)
        tri_k = self.tex_kind[self.tri_tex]
        for kind_val in (TEX_LEAVES, TEX_PLANT, TEX_WATER):
            mask = tri_k == kind_val
            if np.any(mask):
                self.vert_wind[self.tris[mask].ravel()] = kind_val
        self.leaves_vidx = np.nonzero(self.vert_wind == TEX_LEAVES)[0]
        self.plant_vidx = np.nonzero(self.vert_wind == TEX_PLANT)[0]
        self.water_vidx = np.nonzero(self.vert_wind == TEX_WATER)[0]

        # Precompute shader numpy vectors for Numba kernels
        if self.use_shader:
            sh_sky = self.shader.get('sky', {})
            sh_lit = self.shader.get('lighting', {})
            sh_wnd = self.shader.get('wind', {})
            sh_wat = self.shader.get('water', {})
            sh_atm = self.shader.get('atmosphere', {})
            sh_pst = self.shader.get('post', {})

            self.sh_zenith = np.asarray(sh_sky.get('zenith', [0.18, 0.44, 0.86]), dtype=np.float32)
            self.sh_horizon = np.asarray(sh_sky.get('horizon', [0.58, 0.77, 0.94]), dtype=np.float32)
            self.sh_sun_glow = np.asarray(sh_sky.get('sun_glow', [1.0, 0.94, 0.78]), dtype=np.float32)
            self.sh_glow_pow = float(sh_sky.get('sun_glow_power', 20.0))
            self.sh_glow_int = float(sh_sky.get('sun_glow_intensity', 0.4))
            self.sh_sun_disc = float(sh_sky.get('sun_disc', 0.9984))
            if self.time_cfg is not None:
                tk = self.time_cfg.get('sky', {})
                if 'zenith' in tk:
                    self.sh_zenith = np.asarray(tk['zenith'], dtype=np.float32)
                if 'horizon' in tk:
                    self.sh_horizon = np.asarray(tk['horizon'], dtype=np.float32)
                if 'sun_glow' in tk:
                    self.sh_sun_glow = np.asarray(tk['sun_glow'], dtype=np.float32)
                if 'sun_glow_power' in tk:
                    self.sh_glow_pow = float(tk['sun_glow_power'])
                if 'sun_glow_intensity' in tk:
                    self.sh_glow_int = float(tk['sun_glow_intensity'])

            self.sh_sun_tint = np.asarray(sh_lit.get('sun_tint', [1.0, 1.0, 1.0]), dtype=np.float32)
            self.sh_sun_boost = float(sh_lit.get('sun_boost', 1.0))
            self.sh_shadow_tint = np.asarray(sh_lit.get('shadow_tint', [0.6, 0.7, 0.9]), dtype=np.float32)
            self.sh_amb_boost = float(sh_lit.get('ambient_boost', 1.0))
            self.sh_hemi_boost = float(sh_lit.get('hemi_sky_boost', 0.15))
            self.sh_em_boost = float(sh_lit.get('emissive_boost', 1.2))
            self.sh_em_tint = np.asarray(sh_lit.get('emissive_tint', [1.0, 0.85, 0.6]), dtype=np.float32)

            self.wind_enabled = bool(sh_wnd.get('enabled', True))
            self.wind_speed = float(sh_wnd.get('speed', 2.0))
            self.wind_foliage_amp = float(sh_wnd.get('foliage_amp', 0.035))
            self.wind_plant_amp = float(sh_wnd.get('plant_amp', 0.05))
            self.wind_water_amp = float(sh_wnd.get('water_amp', 0.02))

            self.wat_tint = np.asarray(sh_wat.get('tint', [0.12, 0.48, 0.64]), dtype=np.float32)
            self.wat_alpha = float(sh_wat.get('alpha', 0.72))
            self.wat_fres_pow = float(sh_wat.get('fresnel_power', 3.2))
            self.wat_fres_str = float(sh_wat.get('fresnel_strength', 0.7))
            self.wat_spec_str = float(sh_wat.get('specular_strength', 0.85))
            self.wat_spec_pow = float(sh_wat.get('specular_power', 48.0))
            self.wat_rip_scale = float(sh_wat.get('ripple_scale', 2.4))
            self.wat_rip_speed = float(sh_wat.get('ripple_speed', 2.0))
            self.wat_rip_str = float(sh_wat.get('ripple_strength', 0.14))

            self.fog_start = float(sh_atm.get('fog_start', 18.0))
            self.fog_end = float(sh_atm.get('fog_end', 75.0))
            self.fog_span = max(self.fog_end - self.fog_start, 1e-3)
            self.fog_density = float(sh_atm.get('fog_density', 0.5))

            self.use_aces = sh_pst.get('tone_map', 'aces') == 'aces'
            self.exposure = float(sh_pst.get('exposure', 1.0))
            self.saturation = float(sh_pst.get('saturation', 1.1))
            self.contrast = float(sh_pst.get('contrast', 1.05))
            self.bloom_thresh = float(sh_pst.get('bloom_threshold', 0.95))
            self.bloom_str = float(sh_pst.get('bloom_strength', 0.2))
            self.bloom_rad = int(sh_pst.get('bloom_radius', 6))
            self.vignette = float(sh_pst.get('vignette', 0.1))
        else:
            self.sh_zenith = np.zeros(3, dtype=np.float32)
            self.sh_horizon = np.zeros(3, dtype=np.float32)
            self.sh_sun_glow = np.zeros(3, dtype=np.float32)
            self.sh_glow_pow = 1.0
            self.sh_glow_int = 0.0
            self.sh_sun_disc = 1.0
            self.sh_sun_tint = np.ones(3, dtype=np.float32)
            self.sh_sun_boost = 1.0
            self.sh_shadow_tint = np.ones(3, dtype=np.float32)
            self.sh_amb_boost = 1.0
            self.sh_hemi_boost = 0.0
            self.sh_em_boost = 1.0
            self.sh_em_tint = np.ones(3, dtype=np.float32)
            self.wind_enabled = False
            self.wat_tint = np.ones(3, dtype=np.float32)
            self.wat_alpha = 0.7
            self.wat_fres_pow = 3.0
            self.wat_fres_str = 0.0
            self.wat_spec_str = 0.0
            self.wat_spec_pow = 32.0
            self.wat_rip_scale = 2.0
            self.wat_rip_speed = 1.0
            self.wat_rip_str = 0.0
            self.fog_start = 100.0
            self.fog_span = 1.0
            self.fog_density = 0.0

        # Atlas with mip chains
        texs = [d[f'tex_{i}'].astype(np.float32) for i in range(tn)]
        self.tex_levels = np.zeros(tn, dtype=np.int64)
        chains = []
        atlas_blocks = []
        for i, t in enumerate(texs):
            lvl_arrs = [t]
            cur = t
            for _ in range(MAX_MIP):
                nxt = down2(cur)
                if nxt is None:
                    break
                lvl_arrs.append(nxt)
                cur = nxt
            chains.append(lvl_arrs)
            self.tex_levels[i] = len(lvl_arrs)
            atlas_blocks.extend(lvl_arrs)
        self.tex_y0l = np.zeros((tn, MAX_MIP + 1), dtype=np.int64)
        self.tex_wl = np.zeros((tn, MAX_MIP + 1), dtype=np.int64)
        self.tex_hl = np.zeros((tn, MAX_MIP + 1), dtype=np.int64)
        atlas_w = max(t.shape[1] for t in atlas_blocks)
        atlas_h = sum(t.shape[0] for t in atlas_blocks)
        atlas = np.zeros((atlas_h, atlas_w, 4), dtype=np.float32)
        y0 = 0
        for i, lvl_arrs in enumerate(chains):
            for li, t in enumerate(lvl_arrs):
                self.tex_y0l[i, li] = y0
                self.tex_wl[i, li] = t.shape[1]
                self.tex_hl[i, li] = t.shape[0]
                atlas[y0:y0 + t.shape[0], :t.shape[1]] = t
                y0 += t.shape[0]
            for li in range(len(lvl_arrs), MAX_MIP + 1):
                self.tex_y0l[i, li] = self.tex_y0l[i, len(lvl_arrs) - 1]
                self.tex_wl[i, li] = self.tex_wl[i, len(lvl_arrs) - 1]
                self.tex_hl[i, li] = self.tex_hl[i, len(lvl_arrs) - 1]
        self.atlas = np.ascontiguousarray(atlas)
        self.tex_y0_0 = np.ascontiguousarray(self.tex_y0l[:, 0])
        self.tex_w_0 = np.ascontiguousarray(self.tex_wl[:, 0])
        self.tex_h_0 = np.ascontiguousarray(self.tex_hl[:, 0])
        self.tex_w = self.tex_w_0.copy()
        self.tex_h = self.tex_h_0.copy()
        self.resx, self.resy = resx, resy
        self.prof = {}
        ref = np.array([0.0, 0.0, 1.0], dtype=np.float32)
        if abs(float(np.dot(self.to_sun, ref))) > 0.9:
            ref = np.array([1.0, 0.0, 0.0], dtype=np.float32)
        self.s_right = norm(np.cross(ref, self.to_sun))
        self.s_up = norm(np.cross(self.to_sun, self.s_right))
        self._shadow_bounds()
        self._tu = (self.tri_uv[:, :, 0].max(axis=1) - self.tri_uv[:, :, 0].min(axis=1)) * self.tex_w[self.tri_tex]
        self._tv = (self.tri_uv[:, :, 1].max(axis=1) - self.tri_uv[:, :, 1].min(axis=1)) * self.tex_h[self.tri_tex]
        self.tri_obj = d['tri_obj'].astype(np.int64)
        mflat = self.mats.reshape(self.mats.shape[0], self.mats.shape[1], 16)
        self.obj_dynamic = np.any(np.abs(mflat - mflat[0]) > 1e-6, axis=(0, 2))
        self.tri_dynamic = self.obj_dynamic[self.tri_obj]
        self.dyn_tri_idx = np.nonzero(self.tri_dynamic)[0]
        dyn_ranges = [np.arange(self.obj_range[oi], self.obj_range[oi + 1])
                      for oi in np.nonzero(self.obj_dynamic)[0]]
        self.dyn_vert_idx = (np.concatenate(dyn_ranges) if dyn_ranges
                             else np.zeros(0, dtype=np.int64))
        vpos = np.full(self.verts.shape[0], -1, dtype=np.int64)
        vpos[self.dyn_vert_idx] = np.arange(self.dyn_vert_idx.shape[0])
        self.tris_dyn_local = vpos[self.tris[self.dyn_tri_idx]]
        self.shadow_static = None
        if self.use_shadow:
            self._build_static_shadow()

    def _prof_add(self, key, t0):
        self.prof[key] = self.prof.get(key, 0.0) + (time.perf_counter() - t0)

    def _world_verts(self, fi):
        wv = np.empty_like(self.verts)
        m_all = self.mats[fi]
        for oi in range(self.obj_range.shape[0] - 1):
            a, b = self.obj_range[oi], self.obj_range[oi + 1]
            if a == b:
                continue
            m = m_all[oi]
            wv[a:b] = self.verts[a:b] @ m[:3, :3].T + m[:3, 3]
        return wv

    def _apply_wind(self, wv, t_sec):
        if not (self.use_shader and self.wind_enabled):
            return wv
        spd = self.wind_speed
        if self.leaves_vidx.size:
            idx = self.leaves_vidx
            p = wv[idx]
            amp = self.wind_foliage_amp
            wv[idx, 0] += np.sin(t_sec * spd + p[:, 0] * 1.4 + p[:, 2] * 1.7) * amp
            wv[idx, 1] += np.cos(t_sec * spd * 0.83 + p[:, 1] * 1.5 + p[:, 2] * 1.2) * (amp * 0.7)
            wv[idx, 2] += np.sin(t_sec * spd * 1.17 + p[:, 0] + p[:, 1]) * (amp * 0.35)
        if self.plant_vidx.size:
            idx = self.plant_vidx
            p = wv[idx]
            amp = self.wind_plant_amp
            anchor = np.clip(p[:, 2] - np.floor(p[:, 2] + 1e-4), 0.0, 1.0)
            wv[idx, 0] += np.sin(t_sec * (spd * 1.25) + p[:, 0] * 1.8 + p[:, 1] * 1.3) * (amp * anchor)
            wv[idx, 1] += np.cos(t_sec * (spd * 1.05) + p[:, 1] * 1.6) * (amp * 0.8 * anchor)
        if self.water_vidx.size:
            idx = self.water_vidx
            p = wv[idx]
            amp = self.wind_water_amp
            # Only wave top surfaces (z > 0.05) so bottom contact stays sealed
            top = p[:, 2] > 0.05
            if np.any(top):
                ti = idx[top]
                pt = p[top]
                wv[ti, 2] += np.sin(t_sec * (spd * 1.3) + pt[:, 0] * 1.7 + pt[:, 1] * 1.5) * amp - 0.08
        return wv

    def _sun_screen(self, wv):
        SW = SH = self.shadow_size
        su = wv @ self.s_right
        sv = wv @ self.s_up
        sd = wv @ self.to_sun
        sxy_s = np.stack([(su - self.sh_min_u) / (self.sh_max_u - self.sh_min_u) * SW,
                          (sv - self.sh_min_v) / (self.sh_max_v - self.sh_min_v) * SH],
                         axis=1).astype(np.float32)
        return sxy_s, sd[self.tris].astype(np.float32), sxy_s[self.tris]

    def _build_static_shadow(self):
        SW = SH = self.shadow_size
        shadow = np.full((SH, SW), -1e9, dtype=np.float32)
        wv = self._world_verts(0)
        sxy_s, tri_sd, tri_sxy_s = self._sun_screen(wv)
        tri_mode = self.tex_mode[self.tri_tex]
        tri_wp = wv[self.tris]
        ground_tri = (tri_wp[:, :, 2].max(axis=1) < 0.02)
        smnx = tri_sxy_s[:, :, 0].min(axis=1)
        smxx = tri_sxy_s[:, :, 0].max(axis=1)
        smny = tri_sxy_s[:, :, 1].min(axis=1)
        smxy = tri_sxy_s[:, :, 1].max(axis=1)
        svis = (smxx >= 0) & (smnx < SW) & (smxy >= 0) & (smny < SH) & (tri_mode != 2) \
            & (~ground_tri) & (~self.tri_dynamic)
        sidx = np.nonzero(svis)[0]
        if sidx.size:
            raster_shadow(np.ascontiguousarray(tri_sxy_s[sidx]),
                          np.ascontiguousarray(tri_sd[sidx]),
                          np.ascontiguousarray(self.tri_uv[sidx]),
                          np.ascontiguousarray(self.tri_tex[sidx]),
                          self.atlas, self.tex_y0_0, self.tex_w_0, self.tex_h_0, self.tex_mode,
                          shadow, SW, SH)
        self.shadow_static = shadow

    def _shadow_bounds(self):
        f_total = self.mats.shape[0]
        us, vs = [], []
        for fi in {0, f_total // 2, f_total - 1}:
            wv = self._world_verts(fi)
            ok = wv[:, 2] > -10.0
            p = wv[ok]
            us.append(p @ self.s_right)
            vs.append(p @ self.s_up)
        u = np.concatenate(us)
        v = np.concatenate(vs)
        self.sh_min_u = float(u.min()) - 2.0
        self.sh_max_u = float(u.max()) + 2.0
        self.sh_min_v = float(v.min()) - 2.0
        self.sh_max_v = float(v.max()) + 2.0

    def render_frame(self, frame_no):
        W, H = self.resx, self.resy
        fi = frame_no - self.frame_start
        if fi < 0 or fi >= self.mats.shape[0]:
            raise IndexError(f'frame {frame_no} outside dump range')
        out = np.zeros((H, W, 3), dtype=np.uint8)
        if self.black[fi]:
            return out
        t0 = time.perf_counter()
        t_sec = float(frame_no - 1) / float(max(self.fps, 1))
        wv = self._apply_wind(self._world_verts(fi), t_sec)
        cam = self.cam_mats[fi]
        crot = cam[:3, :3]
        cpos = cam[:3, 3]
        view = (wv - cpos) @ crot
        w = -view[:, 2]
        f = (H * 0.5) / np.tan(self.fov_y * 0.5)
        with np.errstate(divide='ignore', invalid='ignore'):
            sx = W * 0.5 + f * (view[:, 0] / w)
            sy = H * 0.5 - f * (view[:, 1] / w)
        sxy_all = np.stack([sx, sy], axis=1).astype(np.float32)
        tri_sxy = sxy_all[self.tris]
        tri_w = w[self.tris].astype(np.float32)
        tri_wp = wv[self.tris]
        e1 = tri_wp[:, 1] - tri_wp[:, 0]
        e2 = tri_wp[:, 2] - tri_wp[:, 0]
        nrm = np.cross(e1, e2)
        ln = np.linalg.norm(nrm, axis=1, keepdims=True)
        nrm = (nrm / np.where(ln == 0, 1, ln)).astype(np.float32)
        tri_ctr = tri_wp.mean(axis=1)
        to_cam = cpos - tri_ctr
        flip = np.einsum('ij,ij->i', nrm, to_cam) < 0
        nrm[flip] *= -1.0

        eff_sun_col = self.sun_col * self.sh_sun_tint * self.sh_sun_boost if self.use_shader else self.sun_col
        eff_amb = self.amb[fi] * self.sh_amb_boost if self.use_shader else self.amb[fi]
        sun_s_all = (np.clip(nrm @ self.to_sun, 0.0, None) * (float(self.sun_e[fi]) / np.pi)).astype(np.float32)
        fill_s_all = (np.clip(nrm @ self.to_fill, 0.0, None) * (float(self.fill_e[fi]) / np.pi)).astype(np.float32)
        tri_mode = self.tex_mode[self.tri_tex]
        mnx = tri_sxy[:, :, 0].min(axis=1)
        mxx = tri_sxy[:, :, 0].max(axis=1)
        mny = tri_sxy[:, :, 1].min(axis=1)
        mxy = tri_sxy[:, :, 1].max(axis=1)
        # Clip triangles straddling the near plane (w = 0.12) so large ground/road quads never vanish near camera
        NEAR_W = 0.12
        w_min = tri_w.min(axis=1)
        w_max = tri_w.max(axis=1)
        vis = (w_min > NEAR_W) & (mxx >= 0) & (mnx < W) & (mxy >= 0) & (mny < H)

        cross_idx = np.nonzero((w_min <= NEAR_W) & (w_max > NEAR_W))[0]
        c_sxy_list, c_w_list, c_uv_list, c_tex_list = [], [], [], []
        c_mip_list, c_sun_list, c_fill_list, c_nrm_list, c_wp_list, c_mode_list = [], [], [], [], [], []
        if cross_idx.size:
            tri_view = view[self.tris[cross_idx]]
            for ci, ti in enumerate(cross_idx):
                vw = tri_w[ti]
                vp = tri_view[ci]
                wp_t = tri_wp[ti]
                uv_t = self.tri_uv[ti]
                poly_v, poly_wp, poly_uv, poly_w = [], [], [], []
                for k in range(3):
                    kn = (k + 1) % 3
                    wk, wkn = float(vw[k]), float(vw[kn])
                    ink, inkn = wk > NEAR_W, wkn > NEAR_W
                    if ink:
                        poly_v.append(vp[k]); poly_wp.append(wp_t[k]); poly_uv.append(uv_t[k]); poly_w.append(wk)
                    if ink != inkn:
                        t_c = (NEAR_W - wk) / (wkn - wk)
                        poly_v.append(vp[k] + (vp[kn] - vp[k]) * t_c)
                        poly_wp.append(wp_t[k] + (wp_t[kn] - wp_t[k]) * t_c)
                        poly_uv.append(uv_t[k] + (uv_t[kn] - uv_t[k]) * t_c)
                        poly_w.append(NEAR_W)
                for j in range(1, len(poly_v) - 1):
                    sub_v = np.stack([poly_v[0], poly_v[j], poly_v[j + 1]], axis=0)
                    sub_w = np.array([poly_w[0], poly_w[j], poly_w[j + 1]], dtype=np.float32)
                    sub_sx = W * 0.5 + f * (sub_v[:, 0] / sub_w)
                    sub_sy = H * 0.5 - f * (sub_v[:, 1] / sub_w)
                    if sub_sx.max() < 0 or sub_sx.min() >= W or sub_sy.max() < 0 or sub_sy.min() >= H:
                        continue
                    c_sxy_list.append(np.stack([sub_sx, sub_sy], axis=1).astype(np.float32))
                    c_w_list.append(sub_w)
                    c_uv_list.append(np.stack([poly_uv[0], poly_uv[j], poly_uv[j + 1]], axis=0).astype(np.float32))
                    c_tex_list.append(int(self.tri_tex[ti]))
                    c_mip_list.append(0)
                    c_sun_list.append(float(sun_s_all[ti]))
                    c_fill_list.append(float(fill_s_all[ti]))
                    c_nrm_list.append(nrm[ti])
                    c_wp_list.append(np.stack([poly_wp[0], poly_wp[j], poly_wp[j + 1]], axis=0).astype(np.float32))
                    c_mode_list.append(int(tri_mode[ti]))

        tu = self._tu
        tv = self._tv
        density = np.maximum(tu / np.maximum(mxx - mnx, 1e-6),
                             tv / np.maximum(mxy - mny, 1e-6))
        trip_mip = np.clip(np.floor(np.log2(np.maximum(density, 1.0))), 0, MAX_MIP).astype(np.int64)
        trip_mip = np.minimum(trip_mip, self.tex_levels[self.tri_tex] - 1)
        trip_mip[tri_mode == 1] = 0
        color = np.empty((H, W, 3), dtype=np.float32)
        if self.use_shader:
            render_sky_kernel(np.ascontiguousarray(crot), float(self.fov_y), self.to_sun,
                            self.sh_zenith, self.sh_horizon, self.sh_sun_glow,
                            self.sh_glow_pow, self.sh_glow_int, self.sh_sun_disc,
                            color, W, H)
        else:
            color[:] = self.sky[fi]
        depth = np.full((H, W), np.inf, dtype=np.float32)
        self._prof_add('prep', t0)

        # ---- shadow map
        if self.use_shadow:
            t0 = time.perf_counter()
            SW = SH = self.shadow_size
            shadow = self.shadow_static
            if self.dyn_tri_idx.size:
                dv = wv[self.dyn_vert_idx]
                su = dv @ self.s_right
                sv = dv @ self.s_up
                sd = dv @ self.to_sun
                sxy_s = np.stack([(su - self.sh_min_u) / (self.sh_max_u - self.sh_min_u) * SW,
                                  (sv - self.sh_min_v) / (self.sh_max_v - self.sh_min_v) * SH],
                                 axis=1).astype(np.float32)
                tri_sxy_s = sxy_s[self.tris_dyn_local]
                tri_sd = sd[self.tris_dyn_local].astype(np.float32)
                smnx = tri_sxy_s[:, :, 0].min(axis=1)
                smxx = tri_sxy_s[:, :, 0].max(axis=1)
                smny = tri_sxy_s[:, :, 1].min(axis=1)
                smxy = tri_sxy_s[:, :, 1].max(axis=1)
                wp_dyn = wv[self.tris[self.dyn_tri_idx]]
                above = wp_dyn[:, :, 2].mean(axis=1) > -5.0
                dmode = tri_mode[self.dyn_tri_idx]
                svis = (smxx >= 0) & (smnx < SW) & (smxy >= 0) & (smny < SH) \
                    & (dmode != 2) & above
                spos = np.nonzero(svis)[0]
                if spos.size:
                    gidx = self.dyn_tri_idx[spos]
                    dyn = np.full((SH, SW), -1e9, dtype=np.float32)
                    raster_shadow(np.ascontiguousarray(tri_sxy_s[spos]),
                                  np.ascontiguousarray(tri_sd[spos]),
                                  np.ascontiguousarray(self.tri_uv[gidx]),
                                  np.ascontiguousarray(self.tri_tex[gidx]),
                                  self.atlas, self.tex_y0_0, self.tex_w_0, self.tex_h_0, self.tex_mode,
                                  dyn, SW, SH)
                    shadow = np.maximum(self.shadow_static, dyn)
            self._prof_add('shadow', t0)
        else:
            shadow = np.zeros((1, 1), dtype=np.float32)
            SW = SH = 1

        # ---- opaque + cutout
        t0 = time.perf_counter()
        oidx = np.nonzero(vis & (tri_mode != 2))[0]
        c_modes = np.asarray(c_mode_list, dtype=np.int64) if c_mode_list else np.zeros(0, dtype=np.int64)
        c_oidx = np.nonzero(c_modes != 2)[0]
        if oidx.size or c_oidx.size:
            o_sxy = tri_sxy[oidx]
            o_w = tri_w[oidx]
            o_uv = self.tri_uv[oidx]
            o_tex = self.tri_tex[oidx]
            o_mip = trip_mip[oidx]
            o_sun = sun_s_all[oidx]
            o_fill = fill_s_all[oidx]
            o_nrm = nrm[oidx]
            o_wp = tri_wp[oidx]
            if c_oidx.size:
                o_sxy = np.concatenate([o_sxy, np.asarray([c_sxy_list[k] for k in c_oidx], dtype=np.float32)])
                o_w = np.concatenate([o_w, np.asarray([c_w_list[k] for k in c_oidx], dtype=np.float32)])
                o_uv = np.concatenate([o_uv, np.asarray([c_uv_list[k] for k in c_oidx], dtype=np.float32)])
                o_tex = np.concatenate([o_tex, np.asarray([c_tex_list[k] for k in c_oidx], dtype=np.int64)])
                o_mip = np.concatenate([o_mip, np.asarray([c_mip_list[k] for k in c_oidx], dtype=np.int64)])
                o_sun = np.concatenate([o_sun, np.asarray([c_sun_list[k] for k in c_oidx], dtype=np.float32)])
                o_fill = np.concatenate([o_fill, np.asarray([c_fill_list[k] for k in c_oidx], dtype=np.float32)])
                o_nrm = np.concatenate([o_nrm, np.asarray([c_nrm_list[k] for k in c_oidx], dtype=np.float32)])
                o_wp = np.concatenate([o_wp, np.asarray([c_wp_list[k] for k in c_oidx], dtype=np.float32)])
            raster_opaque(np.ascontiguousarray(o_sxy),
                          np.ascontiguousarray(o_w),
                          np.ascontiguousarray(o_uv),
                          np.ascontiguousarray(o_tex),
                          np.ascontiguousarray(o_mip),
                          np.ascontiguousarray(o_sun),
                          np.ascontiguousarray(o_fill),
                          np.ascontiguousarray(o_nrm),
                          np.ascontiguousarray(o_wp),
                          self.atlas, self.tex_y0l, self.tex_wl, self.tex_hl, self.tex_mode,
                          self.emission, color, depth,
                          eff_amb, eff_sun_col, self.fill_col,
                          shadow, bool(self.use_shadow), self.s_right, self.s_up, self.to_sun,
                          np.float32(self.sh_min_u), np.float32(self.sh_max_u - self.sh_min_u),
                          np.float32(self.sh_min_v), np.float32(self.sh_max_v - self.sh_min_v),
                          SW, SH, np.float32(0.08), W, H, self.tex_levels,
                          bool(self.use_shader), self.sh_shadow_tint, np.float32(self.sh_hemi_boost),
                          np.float32(self.sh_em_boost), self.sh_em_tint, self.sh_horizon,
                          np.float32(self.fog_start), np.float32(self.fog_span), np.float32(self.fog_density))
        self._prof_add('opaque', t0)

        # ---- blend (water near->far with water_depth + glass far->near)
        t0 = time.perf_counter()
        bidx = np.nonzero(vis & (tri_mode == 2))[0]
        c_bidx = np.nonzero(c_modes == 2)[0]
        if bidx.size or c_bidx.size:
            b_sxy = tri_sxy[bidx]
            b_w = tri_w[bidx]
            b_uv = self.tri_uv[bidx]
            b_tex = self.tri_tex[bidx]
            b_mip = trip_mip[bidx]
            b_sun = sun_s_all[bidx]
            b_fill = fill_s_all[bidx]
            b_nrm = nrm[bidx]
            b_wp = tri_wp[bidx]
            if c_bidx.size:
                b_sxy = np.concatenate([b_sxy, np.asarray([c_sxy_list[k] for k in c_bidx], dtype=np.float32)])
                b_w = np.concatenate([b_w, np.asarray([c_w_list[k] for k in c_bidx], dtype=np.float32)])
                b_uv = np.concatenate([b_uv, np.asarray([c_uv_list[k] for k in c_bidx], dtype=np.float32)])
                b_tex = np.concatenate([b_tex, np.asarray([c_tex_list[k] for k in c_bidx], dtype=np.int64)])
                b_mip = np.concatenate([b_mip, np.asarray([c_mip_list[k] for k in c_bidx], dtype=np.int64)])
                b_sun = np.concatenate([b_sun, np.asarray([c_sun_list[k] for k in c_bidx], dtype=np.float32)])
                b_fill = np.concatenate([b_fill, np.asarray([c_fill_list[k] for k in c_bidx], dtype=np.float32)])
                b_nrm = np.concatenate([b_nrm, np.asarray([c_nrm_list[k] for k in c_bidx], dtype=np.float32)])
                b_wp = np.concatenate([b_wp, np.asarray([c_wp_list[k] for k in c_bidx], dtype=np.float32)])
            b_kind = self.tex_kind[b_tex]
            g_loc = np.nonzero(b_kind != TEX_WATER)[0]
            w_loc = np.nonzero(b_kind == TEX_WATER)[0]
            parts = []
            if g_loc.size:
                parts.append(g_loc[np.argsort(-b_w[g_loc].mean(axis=1))])
            if w_loc.size:
                parts.append(w_loc[np.argsort(b_w[w_loc].mean(axis=1))])
            order = np.concatenate(parts)
            water_depth = np.full((H, W), np.inf, dtype=np.float32)
            raster_blend(np.ascontiguousarray(b_sxy[order]),
                         np.ascontiguousarray(b_w[order]),
                         np.ascontiguousarray(b_uv[order]),
                         np.ascontiguousarray(b_tex[order]),
                         np.ascontiguousarray(b_mip[order]),
                         np.ascontiguousarray(b_sun[order]),
                         np.ascontiguousarray(b_fill[order]),
                         np.ascontiguousarray(b_nrm[order]),
                         np.ascontiguousarray(b_wp[order]),
                         self.atlas, self.tex_y0l, self.tex_wl, self.tex_hl,
                         self.emission, self.tex_kind,
                         color, depth, water_depth, eff_amb, eff_sun_col, self.fill_col, W, H,
                         bool(self.use_shader), np.ascontiguousarray(cpos), self.to_sun, np.float32(t_sec),
                         self.sh_zenith, self.sh_horizon, self.sh_sun_glow,
                         np.float32(self.sh_glow_pow), np.float32(self.sh_glow_int),
                         self.wat_tint, np.float32(self.wat_alpha),
                         np.float32(self.wat_fres_pow), np.float32(self.wat_fres_str),
                         np.float32(self.wat_spec_str), np.float32(self.wat_spec_pow),
                         np.float32(self.wat_rip_scale), np.float32(self.wat_rip_speed), np.float32(self.wat_rip_str),
                         np.float32(self.fog_start), np.float32(self.fog_span), np.float32(self.fog_density))
        self._prof_add('blend', t0)

        # ---- post-processing (bloom + tone mapping + sRGB encode)
        t0 = time.perf_counter()
        enc = np.empty((H, W, 3), dtype=np.uint8)
        if self.use_shader:
            bw, bh = max(W // 4, 1), max(H // 4, 1)
            b_buf = np.zeros((bh, bw, 3), dtype=np.float32)
            if self.bloom_str > 0.0:
                b_tmp = np.empty_like(b_buf)
                bloom_extract_kernel(color, np.float32(self.bloom_thresh), bw, bh, b_buf)
                rad = max(self.bloom_rad // 2, 1)
                box_blur_h(b_buf, b_tmp, rad, bw, bh)
                box_blur_v(b_tmp, b_buf, rad, bw, bh)
            post_process_kernel(color, b_buf, np.float32(self.bloom_str),
                                np.float32(self.exposure), np.float32(self.saturation),
                                np.float32(self.contrast), bool(self.use_aces),
                                np.float32(self.vignette), _SRGB_LUT, enc)
        else:
            encode_kernel(color, _SRGB_LUT, enc)
        self._prof_add('encode', t0)
        return enc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dump', required=True)
    ap.add_argument('--out', default='video_only.mp4')
    ap.add_argument('--shader', default=None,
                    help='Preset shader di Shader/ (misal complementary, bsl_warm, vanilla_plus, night_lantern, atau none)')
    ap.add_argument('--time', default=None,
                    help='Preset waktu di Time/ (dawn, morning, noon, afternoon, sunset, dusk, night, midnight)')
    ap.add_argument('--preview-dir')
    ap.add_argument('--only', help='comma frame list -> PNG previews (implies preview)')
    ap.add_argument('--start', type=int, default=1)
    ap.add_argument('--end', type=int, default=10 ** 9)
    ap.add_argument('--resx', type=int, default=1920)
    ap.add_argument('--resy', type=int, default=1080)
    ap.add_argument('--fps', type=int, default=0)
    ap.add_argument('--no-shadow', action='store_true')
    ap.add_argument('--shadow-size', type=int, default=2048)
    ap.add_argument('--crf', type=int, default=14)
    ap.add_argument('--preset', default='veryfast')
    ap.add_argument('--profile', action='store_true')
    args = ap.parse_args()

    eng = Engine(args.dump, args.resx, args.resy,
                 use_shadow=not args.no_shadow, shadow_size=args.shadow_size,
                 shader_spec=args.shader, time_spec=args.time)
    fps = args.fps or eng.fps
    fmin = eng.frame_start
    fmax = eng.frame_start + eng.mats.shape[0] - 1

    if args.only or args.preview_dir:
        from PIL import Image
        import os
        frames = ([int(x) for x in args.only.split(',')] if args.only
                  else list(range(max(args.start, fmin), min(args.end, fmax) + 1)))
        odir = args.preview_dir or 'prev'
        os.makedirs(odir, exist_ok=True)
        for fn in frames:
            t0 = time.time()
            img = eng.render_frame(fn)
            Image.fromarray(img).save(f'{odir}/f_{fn:04d}.png')
            print(f'FRAME {fn} {time.time() - t0:.2f}s', flush=True)
        if args.profile:
            print('PROFILE cumulative:', {k: round(v, 3) for k, v in eng.prof.items()})
        return

    start = max(args.start, fmin)
    end = min(args.end, fmax)
    cmd = ['ffmpeg', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
           '-s', f'{args.resx}x{args.resy}', '-r', str(fps), '-i', '-',
           '-c:v', 'libx264', '-preset', args.preset, '-crf', str(args.crf),
           '-pix_fmt', 'yuv420p', args.out]
    print('RUN:', ' '.join(cmd), flush=True)
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t_start = time.time()
    n = 0
    try:
        for fn in range(start, end + 1):
            img = eng.render_frame(fn)
            proc.stdin.write(img.tobytes())
            n += 1
            if n % 100 == 0:
                el = time.time() - t_start
                print(f'{n} frames {el:.1f}s ({el / n:.3f}s/frame) eta '
                      f'{(end - start + 1 - n) * el / n / 60:.1f}min', flush=True)
    finally:
        if proc.stdin:
            proc.stdin.close()
    proc.wait()
    if args.profile:
        print('PROFILE cumulative:', {k: round(v, 3) for k, v in eng.prof.items()})
    print(f'DONE {n} frames in {time.time() - t_start:.1f}s -> {args.out}')


if __name__ == '__main__':
    main()
