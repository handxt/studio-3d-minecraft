#!/usr/bin/env python3
"""gpu_render.py — Headless GPU rasterizer (ModernGL + 4x MSAA + h264_nvenc)
for Studio 3D Minecraft.

Reads a `.npz` scene dump (produced by `dump_scene.py` or `extract_dump.py`)
and renders on GPU (3x3 PCF shadow map, waving foliage/water, car paint
clearcoat reflection, Fresnel sky/water reflection + ripples, optional distance
fog, Gaussian bloom, ACES tone mapping, native 1080p 4x MSAA) directly into MP4
via ffmpeg `h264_nvenc` (auto-fallback to `libx264` if NVENC is unavailable).

Usage (executed by the USER on GPU, e.g. Google Colab T4):
  !pip install -q moderngl numpy pillow
  !python3 gpu_render.py --dump dump.npz --shader complementary --time afternoon --resx 1920 --resy 1080 --fps 60 --msaa 4 --no-fog --out video.mp4
"""

import argparse
import math
import shutil
import subprocess
import time
from collections import defaultdict

import moderngl
import numpy as np

from shader_loader import (
    TEX_CAR_PAINT,
    TEX_GLASS,
    TEX_LEAVES,
    TEX_NORMAL,
    TEX_PLANT,
    TEX_WATER,
    dir_from_angles,
    load_shader,
    load_time,
)

# ---------------------------------------------------------------- GLSL Shaders
_SKY_COMMON_GLSL = """
uniform vec3 u_sky_zenith;
uniform vec3 u_sky_horizon;
uniform vec3 u_sun_glow;
uniform float u_glow_pow;
uniform float u_glow_int;
uniform float u_sun_disc;
uniform vec3 u_to_sun;

vec3 eval_sky(vec3 dir, float include_disc) {
    float h = clamp(dir.z, 0.0, 1.0);
    float t = pow(h, 0.55);
    vec3 col = mix(u_sky_horizon, u_sky_zenith, t);
    float sdot = dot(dir, u_to_sun);
    if (sdot > 0.0) {
        float g = pow(sdot, u_glow_pow) * u_glow_int;
        if (include_disc > 0.5 && sdot > u_sun_disc) {
            g += 1.4;
        }
        col += u_sun_glow * g;
    }
    return col;
}
"""

_SHADOW_VERT = """
#version 330
in vec3 in_pos;
in vec3 in_nrm;
in vec2 in_uv;
in float in_kind;

uniform mat4 u_model;
uniform mat4 u_light_vp;
uniform int u_wind_enabled;
uniform float u_time;
uniform float u_wind_speed;
uniform float u_foliage_amp;
uniform float u_plant_amp;

out vec2 v_uv;

void main() {
    vec3 wp = (u_model * vec4(in_pos, 1.0)).xyz;
    vec3 wn = (u_model * vec4(in_nrm, 0.0)).xyz;
    if (u_wind_enabled == 1) {
        int k = int(in_kind + 0.5);
        if (k == 1) {
            wp.x += sin(u_time * u_wind_speed + wp.x * 1.4 + wp.z * 1.7) * u_foliage_amp;
            wp.y += cos(u_time * u_wind_speed * 0.83 + wp.y * 1.5 + wp.z * 1.2) * (u_foliage_amp * 0.7);
            wp.z += sin(u_time * u_wind_speed * 1.17 + wp.x + wp.y) * (u_foliage_amp * 0.35);
        } else if (k == 2) {
            float anchor = (abs(wn.z) > 0.5) ? (wn.z > 0.0 ? 1.0 : 0.0) : clamp(in_uv.y, 0.0, 1.0);
            wp.x += sin(u_time * (u_wind_speed * 1.25) + wp.x * 1.8 + wp.y * 1.3) * (u_plant_amp * anchor);
            wp.y += cos(u_time * (u_wind_speed * 1.05) + wp.y * 1.6) * (u_plant_amp * 0.8 * anchor);
        }
    }
    v_uv = in_uv;
    gl_Position = u_light_vp * vec4(wp, 1.0);
}
"""

_SHADOW_FRAG = """
#version 330
in vec2 v_uv;
uniform sampler2D u_tex;
uniform int u_alpha_mode;

void main() {
    if (u_alpha_mode == 1) {
        if (texture(u_tex, v_uv).a < 0.5) discard;
    }
}
"""

_QUAD_VERT = """
#version 330
in vec2 in_pos;
out vec2 v_uv;

void main() {
    v_uv = in_pos * 0.5 + 0.5;
    gl_Position = vec4(in_pos, 0.0, 1.0);
}
"""

_SKY_FRAG = """
#version 330
in vec2 v_uv;
out vec4 frag_color;

uniform mat3 u_cam_rot;
uniform float u_tan_half;
uniform float u_aspect;
uniform int u_use_shader;
uniform vec3 u_flat_sky;
""" + _SKY_COMMON_GLSL + """
void main() {
    if (u_use_shader == 0) {
        frag_color = vec4(u_flat_sky, 1.0);
        return;
    }
    vec2 ndc = v_uv * 2.0 - 1.0;
    vec3 ray_view = normalize(vec3(ndc.x * u_tan_half * u_aspect, ndc.y * u_tan_half, -1.0));
    vec3 ray_world = normalize(u_cam_rot * ray_view);
    frag_color = vec4(eval_sky(ray_world, 1.0), 1.0);
}
"""

_SCENE_VERT = """
#version 330
in vec3 in_pos;
in vec3 in_nrm;
in vec2 in_uv;
in float in_kind;

uniform mat4 u_model;
uniform mat3 u_nrm_mat;
uniform mat4 u_view;
uniform mat4 u_proj;
uniform int u_wind_enabled;
uniform float u_time;
uniform float u_wind_speed;
uniform float u_foliage_amp;
uniform float u_plant_amp;
uniform float u_water_amp;

out vec3 v_world_pos;
out vec3 v_world_nrm;
out vec2 v_uv;
out float v_view_depth;

void main() {
    vec4 wp4 = u_model * vec4(in_pos, 1.0);
    vec3 wp = wp4.xyz;
    vec3 wn = normalize(u_nrm_mat * in_nrm);
    if (u_wind_enabled == 1) {
        int k = int(in_kind + 0.5);
        if (k == 1) {
            wp.x += sin(u_time * u_wind_speed + wp.x * 1.4 + wp.z * 1.7) * u_foliage_amp;
            wp.y += cos(u_time * u_wind_speed * 0.83 + wp.y * 1.5 + wp.z * 1.2) * (u_foliage_amp * 0.7);
            wp.z += sin(u_time * u_wind_speed * 1.17 + wp.x + wp.y) * (u_foliage_amp * 0.35);
        } else if (k == 2) {
            float anchor = (abs(wn.z) > 0.5) ? (wn.z > 0.0 ? 1.0 : 0.0) : clamp(in_uv.y, 0.0, 1.0);
            wp.x += sin(u_time * (u_wind_speed * 1.25) + wp.x * 1.8 + wp.y * 1.3) * (u_plant_amp * anchor);
            wp.y += cos(u_time * (u_wind_speed * 1.05) + wp.y * 1.6) * (u_plant_amp * 0.8 * anchor);
        } else if (k == 3) {
            if (wp.z > 0.05) {
                wp.z += sin(u_time * (u_wind_speed * 1.3) + wp.x * 1.7 + wp.y * 1.5) * u_water_amp - 0.08;
            }
        }
    }
    vec4 vp = u_view * vec4(wp, 1.0);
    v_world_pos = wp;
    v_world_nrm = wn;
    v_uv = in_uv;
    v_view_depth = -vp.z;
    gl_Position = u_proj * vp;
}
"""

_SCENE_FRAG = """
#version 330
in vec3 v_world_pos;
in vec3 v_world_nrm;
in vec2 v_uv;
in float v_view_depth;

out vec4 frag_color;

uniform sampler2D u_tex;
uniform sampler2D u_shadow_tex;
uniform mat4 u_light_vp;

uniform int u_alpha_mode;   // 0 opaque, 1 cutout, 2 blend
uniform int u_tex_kind;     // 0 normal, 1 leaves, 2 plant, 3 water, 4 glass, 5 car_paint
uniform int u_use_shader;
uniform int u_use_shadow;
uniform float u_shadow_texel;
uniform float u_shadow_bias;

uniform vec3 u_cam_pos;
uniform vec3 u_to_fill;
uniform vec3 u_sun_col;
uniform vec3 u_fill_col;
uniform vec3 u_amb;
uniform float u_sun_energy;
uniform float u_fill_energy;
uniform vec3 u_emission;

uniform vec3 u_shadow_tint;
uniform float u_hemi_sky_boost;
uniform float u_em_boost;
uniform vec3 u_em_tint;
uniform float u_time;

uniform vec3 u_water_tint;
uniform float u_water_alpha;
uniform float u_wat_fres_pow;
uniform float u_wat_fres_str;
uniform float u_wat_spec_str;
uniform float u_wat_spec_pow;
uniform float u_wat_rip_scale;
uniform float u_wat_rip_speed;
uniform float u_wat_rip_str;

uniform float u_car_reflectivity;
uniform float u_car_fresnel_pow;
uniform float u_car_spec_str;
uniform float u_car_spec_pow;
uniform vec3 u_car_clearcoat_tint;

uniform float u_fog_start;
uniform float u_fog_span;
uniform float u_fog_density;
""" + _SKY_COMMON_GLSL + """
float sample_shadow(vec3 wpos, vec3 nrm) {
    if (u_use_shadow == 0) return 1.0;
    vec4 sc = u_light_vp * vec4(wpos + nrm * 0.08, 1.0);
    vec3 proj = sc.xyz / sc.w * 0.5 + 0.5;
    if (proj.x < 0.0 || proj.x > 1.0 || proj.y < 0.0 || proj.y > 1.0 || proj.z > 1.0) {
        return 1.0;
    }
    float lit = 0.0;
    for (int oy = -1; oy <= 1; oy++) {
        for (int ox = -1; ox <= 1; ox++) {
            float d = texture(u_shadow_tex, proj.xy + vec2(ox, oy) * u_shadow_texel).r;
            if (proj.z <= d + u_shadow_bias) {
                lit += 1.0;
            }
        }
    }
    return lit * 0.11111111;
}

vec3 apply_fog(vec3 col, float dist) {
    if (u_use_shader == 1 && u_fog_density > 0.0) {
        float ff = clamp((dist - u_fog_start) / u_fog_span, 0.0, 1.0) * u_fog_density;
        col = mix(col, u_sky_horizon, ff);
    }
    return col;
}

void main() {
    vec3 N = normalize(v_world_nrm);
    if (!gl_FrontFacing) N = -N;

    float sun_s = max(dot(N, u_to_sun), 0.0) * (u_sun_energy / 3.14159265);
    float fill_s = max(dot(N, u_to_fill), 0.0) * (u_fill_energy / 3.14159265);

    // ---- Aesthetic Water Pass ----
    if (u_tex_kind == 3 && u_use_shader == 1) {
        vec2 wuv = fract(v_uv + vec2(u_time * 0.04, u_time * 0.025));
        vec4 tcol = texture(u_tex, wuv);

        float p1 = v_world_pos.x * u_wat_rip_scale + u_time * u_wat_rip_speed;
        float p2 = v_world_pos.y * u_wat_rip_scale * 1.23 - u_time * u_wat_rip_speed * 0.85;
        float p3 = (v_world_pos.x + v_world_pos.y) * u_wat_rip_scale * 0.71 + u_time * u_wat_rip_speed * 1.15;
        vec3 wn = normalize(vec3(
            N.x + (cos(p1) + 0.6 * cos(p3)) * u_wat_rip_str,
            N.y + (sin(p2) + 0.6 * sin(p3)) * u_wat_rip_str,
            N.z
        ));
        vec3 V = normalize(u_cam_pos - v_world_pos);
        float ndv = max(dot(wn, V), 0.0);
        float fres = min(pow(1.0 - ndv, u_wat_fres_pow) * u_wat_fres_str, 0.94);

        vec3 R = reflect(-V, wn);
        vec3 refl = eval_sky(vec3(R.x, R.y, max(R.z, 0.02)), 0.0);

        vec3 H = normalize(u_to_sun + V);
        float ndh = max(dot(wn, H), 0.0);
        float spec = pow(ndh, u_wat_spec_pow) * u_wat_spec_str;

        vec3 lr = u_amb + u_sun_col * sun_s + u_fill_col * fill_s;
        float tex_lum = 0.65 + 0.35 * ((tcol.r + tcol.g + tcol.b) * 0.3333333);
        vec3 wbase = u_water_tint * tex_lum * lr;
        vec3 col = mix(wbase, refl, fres) + u_sun_col * spec;
        float out_a = min(u_water_alpha + fres * 0.28, 0.96);
        col = apply_fog(col, v_view_depth);
        frag_color = vec4(col, out_a);
        return;
    }

    vec4 tex_col = texture(u_tex, v_uv);
    if (u_alpha_mode == 1 && tex_col.a < 0.5) discard;
    if (u_alpha_mode == 2 && tex_col.a <= 0.003) discard;

    // ---- Glass / Semi-transparent Blend Pass ----
    if (u_alpha_mode == 2) {
        vec3 lr = u_amb + u_sun_col * sun_s + u_fill_col * fill_s;
        vec3 col = tex_col.rgb * lr + u_emission * u_em_boost * u_em_tint;
        if (u_use_shader == 1 && u_tex_kind == 4) {
            vec3 V = normalize(u_cam_pos - v_world_pos);
            vec3 R = reflect(-V, N);
            float ndv = max(dot(N, V), 0.0);
            float gfres = pow(1.0 - ndv, 3.5) * 0.55;
            vec3 refl = eval_sky(vec3(R.x, R.y, max(R.z, 0.03)), 0.0);
            vec3 H = normalize(u_to_sun + V);
            float gspec = pow(max(dot(N, H), 0.0), 64.0) * 0.75;
            col = mix(col, refl, gfres) + u_sun_col * gspec;
        }
        col = apply_fog(col, v_view_depth);
        frag_color = vec4(col, tex_col.a);
        return;
    }

    // ---- Opaque & Cutout Pass ----
    float sh = (sun_s > 0.0001) ? sample_shadow(v_world_pos, N) : 1.0;
    vec3 ar = u_amb;
    if (u_use_shader == 1) {
        float eff_sh = (sun_s > 0.0001) ? sh : 0.0;
        vec3 st = mix(u_shadow_tint, vec3(1.0), eff_sh);
        float hemi = (0.5 + 0.5 * N.z) * u_hemi_sky_boost;
        ar = (u_amb + u_sky_horizon * hemi) * st;
    }
    vec3 light = ar + u_sun_col * (sun_s * sh) + u_fill_col * fill_s;
    vec3 em = (u_use_shader == 1) ? (u_emission * u_em_boost * u_em_tint) : u_emission;
    vec3 col = tex_col.rgb * light + em;

    // ---- Car Paint Clearcoat & Reflections ----
    if (u_use_shader == 1 && u_tex_kind == 5) {
        vec3 V = normalize(u_cam_pos - v_world_pos);
        vec3 R = reflect(-V, N);
        float ndv = clamp(dot(N, V), 0.0, 1.0);
        float fres = pow(1.0 - ndv, u_car_fresnel_pow);
        vec3 sky_refl = eval_sky(vec3(R.x, R.y, max(R.z, 0.02)), 0.0);
        vec3 H = normalize(u_to_sun + V);
        float ndl = smoothstep(0.0, 0.15, dot(N, u_to_sun));
        float spec = pow(max(dot(N, H), 0.0), u_car_spec_pow) * u_car_spec_str * sh * ndl;
        col = col * (1.0 - fres * u_car_reflectivity * 0.45)
            + sky_refl * (fres * u_car_reflectivity)
            + u_sun_col * u_car_clearcoat_tint * spec;
    }

    col = apply_fog(col, v_view_depth);
    frag_color = vec4(col, 1.0);
}
"""

_BLOOM_EXTRACT_FRAG = """
#version 330
in vec2 v_uv;
out vec4 frag_color;

uniform sampler2D u_hdr_tex;
uniform float u_thresh;
uniform vec2 u_texel_size;

void main() {
    // 4-tap box downsample so bloom never flickers on thin specular highlights
    vec2 d = u_texel_size * 0.25;
    vec3 c = (
        texture(u_hdr_tex, v_uv + vec2(-d.x, -d.y)).rgb +
        texture(u_hdr_tex, v_uv + vec2( d.x, -d.y)).rgb +
        texture(u_hdr_tex, v_uv + vec2(-d.x,  d.y)).rgb +
        texture(u_hdr_tex, v_uv + vec2( d.x,  d.y)).rgb
    ) * 0.25;
    float lum = dot(c, vec3(0.2126, 0.7152, 0.0722));
    if (lum > u_thresh) {
        frag_color = vec4(c * ((lum - u_thresh) / (lum + 1e-5)), 1.0);
    } else {
        frag_color = vec4(0.0, 0.0, 0.0, 1.0);
    }
}
"""

_BLUR_FRAG = """
#version 330
in vec2 v_uv;
out vec4 frag_color;

uniform sampler2D u_tex;
uniform vec2 u_step;

void main() {
    // 9-tap separable Gaussian weights
    float w0 = 0.227027;
    float w1 = 0.1945946;
    float w2 = 0.1216216;
    float w3 = 0.054054;
    float w4 = 0.016216;
    vec3 c = texture(u_tex, v_uv).rgb * w0;
    c += (texture(u_tex, v_uv + u_step * 1.0).rgb + texture(u_tex, v_uv - u_step * 1.0).rgb) * w1;
    c += (texture(u_tex, v_uv + u_step * 2.0).rgb + texture(u_tex, v_uv - u_step * 2.0).rgb) * w2;
    c += (texture(u_tex, v_uv + u_step * 3.0).rgb + texture(u_tex, v_uv - u_step * 3.0).rgb) * w3;
    c += (texture(u_tex, v_uv + u_step * 4.0).rgb + texture(u_tex, v_uv - u_step * 4.0).rgb) * w4;
    frag_color = vec4(c, 1.0);
}
"""

_POST_FRAG = """
#version 330
in vec2 v_uv;
out vec4 frag_color;

uniform sampler2D u_hdr_tex;
uniform sampler2D u_bloom_tex;
uniform int u_use_shader;
uniform float u_bloom_str;
uniform float u_exposure;
uniform float u_saturation;
uniform float u_contrast;
uniform int u_use_aces;
uniform float u_vignette;

vec3 linear_to_srgb(vec3 c) {
    c = clamp(c, 0.0, 1.0);
    vec3 lo = c * 12.92;
    vec3 hi = 1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055;
    return mix(lo, hi, step(vec3(0.0031308), c));
}

void main() {
    // Flip Y here so out_fbo.read() yields top-to-bottom RGB bytes with 0 CPU copy
    vec2 uv = vec2(v_uv.x, 1.0 - v_uv.y);
    vec3 col = texture(u_hdr_tex, uv).rgb;
    if (u_use_shader == 1) {
        if (u_bloom_str > 0.0) {
            col += texture(u_bloom_tex, uv).rgb * u_bloom_str;
        }
        col *= u_exposure;
        if (u_use_aces == 1) {
            col = (col * (2.51 * col + 0.03)) / (col * (2.43 * col + 0.59) + 0.14);
        }
        float lum = dot(col, vec3(0.2126, 0.7152, 0.0722));
        col = vec3(lum) + (col - vec3(lum)) * u_saturation;
        if (u_contrast != 1.0) {
            col = 0.22 + (col - 0.22) * u_contrast;
        }
        if (u_vignette > 0.0) {
            vec2 nuv = v_uv * 2.0 - 1.0;
            float vig = max(1.0 - u_vignette * dot(nuv, nuv) * 0.55, 0.2);
            col *= vig;
        }
    }
    frag_color = vec4(linear_to_srgb(col), 1.0);
}
"""


# --------------------------------------------------------------------- Helpers
def _norm(v):
    v = np.asarray(v, dtype=np.float64)
    n = np.linalg.norm(v)
    return (v / n).astype(np.float32) if n > 0 else v.astype(np.float32)


def _perspective(fov_y: float, aspect: float, near: float = 0.12, far: float = 600.0) -> np.ndarray:
    tan_h = math.tan(fov_y * 0.5)
    m = np.zeros((4, 4), dtype=np.float32)
    m[0, 0] = 1.0 / (tan_h * aspect)
    m[1, 1] = 1.0 / tan_h
    m[2, 2] = -(far + near) / (far - near)
    m[2, 3] = -(2.0 * far * near) / (far - near)
    m[3, 2] = -1.0
    return m


def _mat4_bytes(m: np.ndarray) -> bytes:
    return np.ascontiguousarray(m.T, dtype=np.float32).tobytes()


def _nrm_mat3_bytes(m: np.ndarray) -> bytes:
    m3 = m[:3, :3].astype(np.float64)
    det = float(np.linalg.det(m3))
    if abs(det) < 1e-12:
        nm = np.eye(3, dtype=np.float32)
    else:
        nm = np.linalg.inv(m3).T.astype(np.float32)
    # GLSL mat3 is column-major
    return np.ascontiguousarray(nm.T, dtype=np.float32).tobytes()


def _u_set(prog, name: str, val):
    """Set uniform value if the GLSL compiler kept the uniform active."""
    if name in prog:
        prog[name].value = val


def _u_write(prog, name: str, data: bytes):
    """Write raw matrix/buffer uniform if active in the compiled GLSL program."""
    if name in prog:
        prog[name].write(data)


def _create_headless_context() -> moderngl.Context:
    for kwargs in ({"standalone": True, "backend": "egl"}, {"standalone": True}):
        try:
            ctx = moderngl.create_context(**kwargs)
            renderer = ctx.info.get("GL_RENDERER", "?")
            print(
                f"GPU_GL: {renderer} | "
                f"{ctx.info.get('GL_VENDOR', '?')} | "
                f"{ctx.info.get('GL_VERSION', '?')}",
                flush=True,
            )
            if any(sw in renderer.lower() for sw in ("llvmpipe", "softpipe", "lavapipe")):
                print(
                    "[WARNING] Software CPU OpenGL detected instead of hardware GPU!\n"
                    "On Google Colab, install the NVIDIA EGL ICD before running gpu_render.py:\n"
                    "  mkdir -p /usr/share/glvnd/egl_vendor.d && "
                    "echo '{\"file_format_version\":\"1.0.0\",\"ICD\":{\"library_path\":\"libEGL_nvidia.so.0\"}}' "
                    "> /usr/share/glvnd/egl_vendor.d/10_nvidia.json\n"
                    "  V=$(nvidia-smi --query-gpu=driver_version --format=csv,noheader | head -n1 | cut -d. -f1) "
                    "&& apt-get -qq install -y libnvidia-gl-$V",
                    flush=True,
                )
            return ctx
        except Exception:
            continue
    raise RuntimeError(
        "Failed to create a headless OpenGL context (EGL or default). "
        "Ensure a GPU/driver or EGL runtime is active."
    )


def _detect_encoder(requested: str) -> str:
    if requested != "auto":
        return requested
    if not shutil.which("ffmpeg"):
        return "libx264"
    proc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-encoders"],
        capture_output=True, text=True, check=False,
    )
    if "h264_nvenc" in proc.stdout:
        # Smoke-probe at >=256x256 (NVENC rejects tiny frames like 64x64)
        probe = subprocess.run(
            ["ffmpeg", "-hide_banner", "-loglevel", "error",
             "-f", "lavfi", "-i", "color=c=black:s=256x256:d=0.1",
             "-c:v", "h264_nvenc", "-f", "null", "-"],
            capture_output=True, text=True, check=False,
        )
        if probe.returncode == 0:
            print("GPU_ENC: h264_nvenc (hardware NVENC active)", flush=True)
            return "h264_nvenc"
        print(f"[warn] h264_nvenc probe failed, falling back to libx264: {probe.stderr.strip()}", flush=True)
    return "libx264"


# ------------------------------------------------------------------ GPU Engine
class GPUEngine:
    def __init__(self, dump_path: str, resx: int, resy: int,
                 use_shadow: bool = True, shadow_size: int = 2048,
                 msaa: int = 4, shader_spec: str | None = None,
                 time_spec: str | None = None, no_fog: bool = False):
        self.resx, self.resy = int(resx), int(resy)
        self.use_shadow = bool(use_shadow)
        self.shadow_size = int(shadow_size)
        self.msaa = int(msaa)
        self.no_fog = bool(no_fog)
        self.prof: dict[str, float] = {}

        d = np.load(dump_path)
        self.verts = d["verts"].astype(np.float32)
        self.tris = d["tris"].astype(np.int64)
        self.tri_uv = d["tri_uv"].astype(np.float32)
        self.tri_mat = d["tri_mat"].astype(np.int64)
        self.tri_tex = self.tri_mat
        self.tri_obj = d["tri_obj"].astype(np.int64)
        self.obj_range = d["obj_range"].astype(np.int64)
        self.mats = d["obj_mats"].astype(np.float32)
        self.cam_mats = d["cam_mats"].astype(np.float32)
        self.sky = d["sky"].astype(np.float32)
        self.amb = d["amb"].astype(np.float32)
        self.sun_e = d["sun_energy"].astype(np.float32)
        self.fill_e = d["fill_energy"].astype(np.float32)
        self.black = d["black_frames"].astype(bool)
        self.frame_start = int(d["frame_start"])
        self.fps = int(d["fps"])
        self.fov_y = float(d["fov_y"])
        self.to_sun = _norm(d["sun_dir"])
        self.to_fill = _norm(d["fill_dir"])
        self.sun_col = d["sun_color"].astype(np.float32)
        self.fill_col = d["fill_color"].astype(np.float32)
        tn = int(d["tex_count"])
        self.tex_mode = d["tex_alpha_mode"].astype(np.int64)
        self.emission = d["tex_emission"].astype(np.float32)
        self.tex_kind = (
            d["tex_kind"].astype(np.int64)
            if "tex_kind" in d
            else np.zeros(tn, dtype=np.int64)
        )

        if shader_spec is None and "shader_name" in d:
            sname = str(d["shader_name"].item())
            shader_spec = sname if sname else None
        if time_spec is None and "time_name" in d:
            tname = str(d["time_name"].item())
            time_spec = tname if tname else None

        self.shader = load_shader(shader_spec)
        self.time_cfg = load_time(time_spec)
        self.use_shader = self.shader is not None

        if self.time_cfg is not None:
            s_cfg = self.time_cfg["sun"]
            f_cfg = self.time_cfg["fill"]
            k_cfg = self.time_cfg["sky"]
            self.to_sun = _norm(dir_from_angles(s_cfg["elevation_deg"], s_cfg["azimuth_deg"]))
            self.to_fill = _norm(dir_from_angles(f_cfg["elevation_deg"], f_cfg["azimuth_deg"]))
            self.sun_col = np.asarray(s_cfg.get("color", [1.0, 1.0, 1.0]), dtype=np.float32)
            self.fill_col = np.asarray(f_cfg.get("color", [1.0, 1.0, 1.0]), dtype=np.float32)
            self.sun_e[:] = float(s_cfg.get("energy", 3.0))
            self.fill_e[:] = float(f_cfg.get("energy", 1.2))
            self.sky[:] = np.asarray(k_cfg.get("horizon", [0.3, 0.5, 0.8]), dtype=np.float32)
            self.amb[:] = (
                np.asarray(k_cfg.get("ambient_color", [0.3, 0.5, 0.8]), dtype=np.float32)
                * float(k_cfg.get("ambient_strength", 0.8))
            )

        self._init_shader_params()
        self.ctx = _create_headless_context()
        self._init_programs()
        self._init_framebuffers()
        self._upload_textures(d, tn)
        self._build_batches()
        self._init_shadow_proj()
        if self.use_shadow:
            self._bake_static_shadow()

    def _init_shader_params(self):
        if self.use_shader:
            sh_sky = self.shader.get("sky", {})
            sh_lit = self.shader.get("lighting", {})
            sh_wnd = self.shader.get("wind", {})
            sh_wat = self.shader.get("water", {})
            sh_car = self.shader.get("car_paint", {})
            sh_atm = self.shader.get("atmosphere", {})
            sh_pst = self.shader.get("post", {})

            self.sh_zenith = np.asarray(sh_sky.get("zenith", [0.18, 0.44, 0.86]), dtype=np.float32)
            self.sh_horizon = np.asarray(sh_sky.get("horizon", [0.58, 0.77, 0.94]), dtype=np.float32)
            self.sh_sun_glow = np.asarray(sh_sky.get("sun_glow", [1.0, 0.94, 0.78]), dtype=np.float32)
            self.sh_glow_pow = float(sh_sky.get("sun_glow_power", 20.0))
            self.sh_glow_int = float(sh_sky.get("sun_glow_intensity", 0.4))
            self.sh_sun_disc = float(sh_sky.get("sun_disc", 0.9984))
            if self.time_cfg is not None:
                tk = self.time_cfg.get("sky", {})
                if "zenith" in tk:
                    self.sh_zenith = np.asarray(tk["zenith"], dtype=np.float32)
                if "horizon" in tk:
                    self.sh_horizon = np.asarray(tk["horizon"], dtype=np.float32)
                if "sun_glow" in tk:
                    self.sh_sun_glow = np.asarray(tk["sun_glow"], dtype=np.float32)
                if "sun_glow_power" in tk:
                    self.sh_glow_pow = float(tk["sun_glow_power"])
                if "sun_glow_intensity" in tk:
                    self.sh_glow_int = float(tk["sun_glow_intensity"])

            self.sh_sun_tint = np.asarray(sh_lit.get("sun_tint", [1.0, 1.0, 1.0]), dtype=np.float32)
            self.sh_sun_boost = float(sh_lit.get("sun_boost", 1.0))
            self.sh_shadow_tint = np.asarray(sh_lit.get("shadow_tint", [0.6, 0.7, 0.9]), dtype=np.float32)
            self.sh_amb_boost = float(sh_lit.get("ambient_boost", 1.0))
            self.sh_hemi_boost = float(sh_lit.get("hemi_sky_boost", 0.15))
            self.sh_em_boost = float(sh_lit.get("emissive_boost", 1.2))
            self.sh_em_tint = np.asarray(sh_lit.get("emissive_tint", [1.0, 0.85, 0.6]), dtype=np.float32)

            self.wind_enabled = bool(sh_wnd.get("enabled", True))
            self.wind_speed = float(sh_wnd.get("speed", 2.0))
            self.wind_foliage_amp = float(sh_wnd.get("foliage_amp", 0.035))
            self.wind_plant_amp = float(sh_wnd.get("plant_amp", 0.05))
            self.wind_water_amp = float(sh_wnd.get("water_amp", 0.02))

            self.wat_tint = np.asarray(sh_wat.get("tint", [0.12, 0.48, 0.64]), dtype=np.float32)
            self.wat_alpha = float(sh_wat.get("alpha", 0.72))
            self.wat_fres_pow = float(sh_wat.get("fresnel_power", 3.2))
            self.wat_fres_str = float(sh_wat.get("fresnel_strength", 0.7))
            self.wat_spec_str = float(sh_wat.get("specular_strength", 0.85))
            self.wat_spec_pow = float(sh_wat.get("specular_power", 48.0))
            self.wat_rip_scale = float(sh_wat.get("ripple_scale", 2.4))
            self.wat_rip_speed = float(sh_wat.get("ripple_speed", 2.0))
            self.wat_rip_str = float(sh_wat.get("ripple_strength", 0.14))

            self.car_reflectivity = float(sh_car.get("reflectivity", 0.55))
            self.car_fresnel_pow = float(sh_car.get("fresnel_power", 4.2))
            self.car_spec_str = float(sh_car.get("specular_strength", 1.2))
            self.car_spec_pow = float(sh_car.get("specular_power", 72.0))
            self.car_clearcoat_tint = np.asarray(sh_car.get("clearcoat_tint", [1.0, 0.98, 0.94]), dtype=np.float32)

            self.fog_start = float(sh_atm.get("fog_start", 120.0))
            self.fog_end = float(sh_atm.get("fog_end", 220.0))
            self.fog_span = max(self.fog_end - self.fog_start, 1e-3)
            self.fog_density = 0.0 if self.no_fog else float(sh_atm.get("fog_density", 0.0))

            self.use_aces = sh_pst.get("tone_map", "aces") == "aces"
            self.exposure = float(sh_pst.get("exposure", 1.0))
            self.saturation = float(sh_pst.get("saturation", 1.1))
            self.contrast = float(sh_pst.get("contrast", 1.05))
            self.bloom_thresh = float(sh_pst.get("bloom_threshold", 0.95))
            self.bloom_str = float(sh_pst.get("bloom_strength", 0.2))
            self.bloom_rad = int(sh_pst.get("bloom_radius", 6))
            self.vignette = float(sh_pst.get("vignette", 0.1))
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
            self.wind_speed = 0.0
            self.wind_foliage_amp = 0.0
            self.wind_plant_amp = 0.0
            self.wind_water_amp = 0.0
            self.wat_tint = np.ones(3, dtype=np.float32)
            self.wat_alpha = 0.7
            self.wat_fres_pow = 3.0
            self.wat_fres_str = 0.0
            self.wat_spec_str = 0.0
            self.wat_spec_pow = 32.0
            self.wat_rip_scale = 2.0
            self.wat_rip_speed = 1.0
            self.wat_rip_str = 0.0
            self.car_reflectivity = 0.0
            self.car_fresnel_pow = 4.0
            self.car_spec_str = 0.0
            self.car_spec_pow = 32.0
            self.car_clearcoat_tint = np.ones(3, dtype=np.float32)
            self.fog_start = 100.0
            self.fog_span = 1.0
            self.fog_density = 0.0
            self.use_aces = False
            self.exposure = 1.0
            self.saturation = 1.0
            self.contrast = 1.0
            self.bloom_thresh = 10.0
            self.bloom_str = 0.0
            self.bloom_rad = 1
            self.vignette = 0.0

    def _init_programs(self):
        self.prog_shadow = self.ctx.program(vertex_shader=_SHADOW_VERT, fragment_shader=_SHADOW_FRAG)
        self.prog_sky = self.ctx.program(vertex_shader=_QUAD_VERT, fragment_shader=_SKY_FRAG)
        self.prog_scene = self.ctx.program(vertex_shader=_SCENE_VERT, fragment_shader=_SCENE_FRAG)
        self.prog_bloom_ex = self.ctx.program(vertex_shader=_QUAD_VERT, fragment_shader=_BLOOM_EXTRACT_FRAG)
        self.prog_blur = self.ctx.program(vertex_shader=_QUAD_VERT, fragment_shader=_BLUR_FRAG)
        self.prog_post = self.ctx.program(vertex_shader=_QUAD_VERT, fragment_shader=_POST_FRAG)

        quad_data = np.array([-1.0, -1.0, 1.0, -1.0, -1.0, 1.0, 1.0, 1.0], dtype=np.float32)
        self.quad_vbo = self.ctx.buffer(quad_data.tobytes())
        self.vao_sky = self.ctx.vertex_array(self.prog_sky, [(self.quad_vbo, "2f", "in_pos")])
        self.vao_bloom_ex = self.ctx.vertex_array(self.prog_bloom_ex, [(self.quad_vbo, "2f", "in_pos")])
        self.vao_blur = self.ctx.vertex_array(self.prog_blur, [(self.quad_vbo, "2f", "in_pos")])
        self.vao_post = self.ctx.vertex_array(self.prog_post, [(self.quad_vbo, "2f", "in_pos")])

    def _init_framebuffers(self):
        W, H = self.resx, self.resy
        max_samples = int(self.ctx.info.get("GL_MAX_SAMPLES", 4))
        samples = min(self.msaa, max_samples) if self.msaa > 0 else 0

        # Shadow FBOs (static cached + per-frame composite)
        SW = SH = self.shadow_size
        self.shadow_static_depth = self.ctx.depth_texture((SW, SH))
        self.shadow_static_fbo = self.ctx.framebuffer(depth_attachment=self.shadow_static_depth)
        self.shadow_depth = self.ctx.depth_texture((SW, SH))
        self.shadow_depth.filter = (moderngl.NEAREST, moderngl.NEAREST)
        self.shadow_depth.repeat_x = False
        self.shadow_depth.repeat_y = False
        self.shadow_fbo = self.ctx.framebuffer(depth_attachment=self.shadow_depth)

        # Main MSAA HDR FBO -> Resolved single-sample HDR FBO
        if samples > 1:
            self.msaa_color = self.ctx.renderbuffer((W, H), components=4, samples=samples, dtype="f2")
            self.msaa_depth = self.ctx.depth_renderbuffer((W, H), samples=samples)
            self.msaa_fbo = self.ctx.framebuffer([self.msaa_color], self.msaa_depth)
            self.hdr_tex = self.ctx.texture((W, H), components=4, dtype="f2")
            self.hdr_tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
            self.resolve_fbo = self.ctx.framebuffer([self.hdr_tex])
        else:
            self.hdr_tex = self.ctx.texture((W, H), components=4, dtype="f2")
            self.hdr_tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
            self.hdr_depth = self.ctx.depth_renderbuffer((W, H))
            self.msaa_fbo = self.ctx.framebuffer([self.hdr_tex], self.hdr_depth)
            self.resolve_fbo = self.msaa_fbo

        # Quarter-res Bloom Ping-Pong FBOs
        bw, bh = max(W // 4, 1), max(H // 4, 1)
        self.bw, self.bh = bw, bh
        self.bloom_tex_a = self.ctx.texture((bw, bh), components=4, dtype="f2")
        self.bloom_tex_a.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.bloom_tex_a.repeat_x = False
        self.bloom_tex_a.repeat_y = False
        self.bloom_fbo_a = self.ctx.framebuffer([self.bloom_tex_a])

        self.bloom_tex_b = self.ctx.texture((bw, bh), components=4, dtype="f2")
        self.bloom_tex_b.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.bloom_tex_b.repeat_x = False
        self.bloom_tex_b.repeat_y = False
        self.bloom_fbo_b = self.ctx.framebuffer([self.bloom_tex_b])

        # Final 8-bit sRGB Output FBO
        self.out_rb = self.ctx.renderbuffer((W, H), components=4, dtype="f1")
        self.out_fbo = self.ctx.framebuffer([self.out_rb])
        self.proj_mat = _perspective(self.fov_y, W / H)

    def _upload_textures(self, d, tn: int):
        self.textures = []
        for i in range(tn):
            arr = np.ascontiguousarray(d[f"tex_{i}"].astype(np.float32))
            h, w = arr.shape[0], arr.shape[1]
            tex = self.ctx.texture((w, h), components=4, data=arr.tobytes(), dtype="f4")
            tex.repeat_x = True
            tex.repeat_y = True
            mode = int(self.tex_mode[i])
            if mode == 1:
                tex.filter = (moderngl.NEAREST, moderngl.NEAREST)
            else:
                try:
                    max_lvl = 5 if w >= 256 else 4
                    tex.build_mipmaps(max_level=max_lvl)
                except TypeError:
                    tex.build_mipmaps()
                tex.filter = (moderngl.NEAREST_MIPMAP_LINEAR, moderngl.NEAREST)
                try:
                    tex.anisotropy = 8.0
                except Exception:
                    pass
            self.textures.append(tex)

    def _make_batch_vaos(self, tri_indices: np.ndarray, tri_v0: np.ndarray,
                         tri_v1: np.ndarray, tri_v2: np.ndarray,
                         tri_nrm: np.ndarray):
        """Pack triangles into GPU VBOs grouped by material slot."""
        if tri_indices.size == 0:
            return []
        by_mat = defaultdict(list)
        for ti in tri_indices:
            by_mat[int(self.tri_tex[ti])].append(ti)

        batches = []
        for mid, idxs in by_mat.items():
            ia = np.asarray(idxs, dtype=np.int64)
            n = ia.size
            uv = self.tri_uv[ia]          # (n, 3, 2)
            nrm = np.repeat(tri_nrm[ia][:, None, :], 3, axis=1)  # (n, 3, 3)
            pos = np.stack([tri_v0[ia], tri_v1[ia], tri_v2[ia]], axis=1)  # (n, 3, 3)
            kind = np.full((n, 3, 1), float(self.tex_kind[mid]), dtype=np.float32)
            packed = np.concatenate([pos, nrm, uv, kind], axis=2).reshape(-1, 9).astype(np.float32)
            vbo = self.ctx.buffer(packed.tobytes())
            vao_scene = self.ctx.vertex_array(
                self.prog_scene, [(vbo, "3f 3f 2f 1f", "in_pos", "in_nrm", "in_uv", "in_kind")]
            )
            vao_shadow = self.ctx.vertex_array(
                self.prog_shadow, [(vbo, "3f 3f 2f 1f", "in_pos", "in_nrm", "in_uv", "in_kind")]
            )
            batches.append((mid, vao_scene, vao_shadow, vbo))
        return batches

    def _build_batches(self):
        mflat = self.mats.reshape(self.mats.shape[0], self.mats.shape[1], 16)
        self.obj_dynamic = np.any(np.abs(mflat - mflat[0]) > 1e-6, axis=(0, 2))
        self.tri_dynamic = self.obj_dynamic[self.tri_obj]

        # Local-space triangle vertices & flat normals for dynamic objects
        v0_loc = self.verts[self.tris[:, 0]]
        v1_loc = self.verts[self.tris[:, 1]]
        v2_loc = self.verts[self.tris[:, 2]]
        nrm_loc = np.cross(v1_loc - v0_loc, v2_loc - v0_loc)
        ln = np.linalg.norm(nrm_loc, axis=1, keepdims=True)
        nrm_loc = (nrm_loc / np.where(ln == 0, 1.0, ln)).astype(np.float32)

        # World-space geometry at frame 0 for static objects
        wv0 = np.empty_like(self.verts)
        m0 = self.mats[0]
        for oi in range(self.obj_range.shape[0] - 1):
            a, b = self.obj_range[oi], self.obj_range[oi + 1]
            if a == b:
                continue
            m = m0[oi]
            wv0[a:b] = self.verts[a:b] @ m[:3, :3].T + m[:3, 3]
        sv0 = wv0[self.tris[:, 0]]
        sv1 = wv0[self.tris[:, 1]]
        sv2 = wv0[self.tris[:, 2]]
        snrm = np.cross(sv1 - sv0, sv2 - sv0)
        sln = np.linalg.norm(snrm, axis=1, keepdims=True)
        snrm = (snrm / np.where(sln == 0, 1.0, sln)).astype(np.float32)

        tri_mode = self.tex_mode[self.tri_tex]
        tri_kind = self.tex_kind[self.tri_tex]
        stat = ~self.tri_dynamic

        # Static opaque & cutout
        self.static_opaque = self._make_batch_vaos(
            np.nonzero(stat & (tri_mode != 2))[0], sv0, sv1, sv2, snrm
        )
        # Static shadow casters (skip flat ground triangles at z < 0.02)
        ground_tri = np.maximum(np.maximum(sv0[:, 2], sv1[:, 2]), sv2[:, 2]) < 0.02
        self.static_shadow = self._make_batch_vaos(
            np.nonzero(stat & (tri_mode != 2) & (~ground_tri))[0], sv0, sv1, sv2, snrm
        )
        # Static glass & static water
        self.static_glass = self._make_batch_vaos(
            np.nonzero(stat & (tri_mode == 2) & (tri_kind != TEX_WATER))[0], sv0, sv1, sv2, snrm
        )
        self.static_water = self._make_batch_vaos(
            np.nonzero(stat & (tri_mode == 2) & (tri_kind == TEX_WATER))[0], sv0, sv1, sv2, snrm
        )

        # Dynamic objects per object index
        self.dyn_opaque = []
        self.dyn_glass = []
        self.dyn_water = []
        for oi in np.nonzero(self.obj_dynamic)[0]:
            omask = self.tri_obj == oi
            ob_op = self._make_batch_vaos(np.nonzero(omask & (tri_mode != 2))[0], v0_loc, v1_loc, v2_loc, nrm_loc)
            ob_gl = self._make_batch_vaos(np.nonzero(omask & (tri_mode == 2) & (tri_kind != TEX_WATER))[0], v0_loc, v1_loc, v2_loc, nrm_loc)
            ob_wt = self._make_batch_vaos(np.nonzero(omask & (tri_mode == 2) & (tri_kind == TEX_WATER))[0], v0_loc, v1_loc, v2_loc, nrm_loc)
            if ob_op:
                self.dyn_opaque.append((int(oi), ob_op))
            if ob_gl:
                self.dyn_glass.append((int(oi), ob_gl))
            if ob_wt:
                self.dyn_water.append((int(oi), ob_wt))

    def _init_shadow_proj(self):
        ref = np.array([0.0, 0.0, 1.0], dtype=np.float32)
        if abs(float(np.dot(self.to_sun, ref))) > 0.9:
            ref = np.array([1.0, 0.0, 0.0], dtype=np.float32)
        s_right = _norm(np.cross(ref, self.to_sun))
        s_up = _norm(np.cross(self.to_sun, s_right))

        f_total = self.mats.shape[0]
        us, vs, ds = [], [], []
        m_all_0 = self.mats
        for fi in {0, f_total // 2, f_total - 1}:
            wv = np.empty_like(self.verts)
            for oi in range(self.obj_range.shape[0] - 1):
                a, b = self.obj_range[oi], self.obj_range[oi + 1]
                if a == b:
                    continue
                m = m_all_0[fi, oi]
                wv[a:b] = self.verts[a:b] @ m[:3, :3].T + m[:3, 3]
            p = wv[wv[:, 2] > -10.0]
            us.append(p @ s_right)
            vs.append(p @ s_up)
            ds.append(p @ self.to_sun)
        u = np.concatenate(us)
        v = np.concatenate(vs)
        d = np.concatenate(ds)
        u0, u1 = float(u.min()) - 2.0, float(u.max()) + 2.0
        v0, v1 = float(v.min()) - 2.0, float(v.max()) + 2.0
        d0, d1 = float(d.min()) - 20.0, float(d.max()) + 20.0

        # Ortho matrix mapping world -> light clip space:
        # sd=d1 (closest to sun) -> ndc_z=-1 (depth 0), sd=d0 -> ndc_z=+1 (depth 1)
        L = np.zeros((4, 4), dtype=np.float32)
        L[0, :3] = (2.0 / (u1 - u0)) * s_right
        L[0, 3] = -(u1 + u0) / (u1 - u0)
        L[1, :3] = (2.0 / (v1 - v0)) * s_up
        L[1, 3] = -(v1 + v0) / (v1 - v0)
        L[2, :3] = (-2.0 / (d1 - d0)) * self.to_sun
        L[2, 3] = (d1 + d0) / (d1 - d0)
        L[3, 3] = 1.0
        self.light_vp = L
        self.light_vp_bytes = _mat4_bytes(L)
        self.ident_bytes = _mat4_bytes(np.eye(4, dtype=np.float32))
        self.ident3_bytes = _nrm_mat3_bytes(np.eye(4, dtype=np.float32))

    def _set_wind_uniforms(self, prog, t_sec: float):
        _u_set(prog, "u_wind_enabled", 1 if (self.use_shader and self.wind_enabled) else 0)
        _u_set(prog, "u_time", float(t_sec))
        _u_set(prog, "u_wind_speed", self.wind_speed)
        _u_set(prog, "u_foliage_amp", self.wind_foliage_amp)
        _u_set(prog, "u_plant_amp", self.wind_plant_amp)
        _u_set(prog, "u_water_amp", self.wind_water_amp)

    def _bake_static_shadow(self):
        self.shadow_static_fbo.use()
        self.ctx.viewport = (0, 0, self.shadow_size, self.shadow_size)
        self.ctx.enable(moderngl.DEPTH_TEST)
        self.ctx.disable(moderngl.BLEND)
        self.ctx.disable(moderngl.CULL_FACE)
        self.ctx.depth_mask = True
        self.ctx.clear(depth=1.0)
        _u_write(self.prog_shadow, "u_light_vp", self.light_vp_bytes)
        _u_write(self.prog_shadow, "u_model", self.ident_bytes)
        _u_set(self.prog_shadow, "u_wind_enabled", 0)
        _u_set(self.prog_shadow, "u_tex", 0)
        for mid, _vao_s, vao_sh, _vbo in self.static_shadow:
            self.textures[mid].use(0)
            _u_set(self.prog_shadow, "u_alpha_mode", int(self.tex_mode[mid]))
            vao_sh.render()
        self.ctx.finish()

    def _set_sky_uniforms(self, prog):
        _u_set(prog, "u_sky_zenith", tuple(float(x) for x in self.sh_zenith))
        _u_set(prog, "u_sky_horizon", tuple(float(x) for x in self.sh_horizon))
        _u_set(prog, "u_sun_glow", tuple(float(x) for x in self.sh_sun_glow))
        _u_set(prog, "u_glow_pow", self.sh_glow_pow)
        _u_set(prog, "u_glow_int", self.sh_glow_int)
        _u_set(prog, "u_sun_disc", self.sh_sun_disc)
        _u_set(prog, "u_to_sun", tuple(float(x) for x in self.to_sun))

    def render_frame_bytes(self, frame_no: int) -> bytes:
        W, H = self.resx, self.resy
        fi = frame_no - self.frame_start
        if fi < 0 or fi >= self.mats.shape[0]:
            raise IndexError(f"frame {frame_no} outside dump range")
        if self.black[fi]:
            return bytes(W * H * 3)

        t_sec = float(frame_no - 1) / float(max(self.fps, 1))
        m_all = self.mats[fi]

        # ---- 1. Shadow pass (copy static shadow + draw dynamic casters)
        t0 = time.perf_counter()
        if self.use_shadow:
            self.ctx.copy_framebuffer(self.shadow_fbo, self.shadow_static_fbo)
            self.shadow_fbo.use()
            self.ctx.viewport = (0, 0, self.shadow_size, self.shadow_size)
            self.ctx.enable(moderngl.DEPTH_TEST)
            self.ctx.disable(moderngl.BLEND)
            self.ctx.disable(moderngl.CULL_FACE)
            self.ctx.depth_mask = True
            _u_write(self.prog_shadow, "u_light_vp", self.light_vp_bytes)
            self._set_wind_uniforms(self.prog_shadow, t_sec)
            _u_set(self.prog_shadow, "u_tex", 0)
            for oi, batches in self.dyn_opaque:
                m = m_all[oi]
                if float(m[2, 3]) < -5.0:  # skip parked-underground props
                    continue
                _u_write(self.prog_shadow, "u_model", _mat4_bytes(m))
                for mid, _vao_s, vao_sh, _vbo in batches:
                    self.textures[mid].use(0)
                    _u_set(self.prog_shadow, "u_alpha_mode", int(self.tex_mode[mid]))
                    vao_sh.render()
        self.prof["shadow"] = self.prof.get("shadow", 0.0) + (time.perf_counter() - t0)

        # ---- 2. Main 4x MSAA HDR pass
        t0 = time.perf_counter()
        cam = self.cam_mats[fi]
        crot = cam[:3, :3]
        cpos = cam[:3, 3]
        view = np.eye(4, dtype=np.float32)
        view[:3, :3] = crot.T
        view[:3, 3] = -(crot.T @ cpos)

        self.msaa_fbo.use()
        self.ctx.viewport = (0, 0, W, H)
        self.ctx.clear(0.0, 0.0, 0.0, 1.0, depth=1.0)

        # 2a. Sky background quad
        self.ctx.disable(moderngl.DEPTH_TEST)
        self.ctx.disable(moderngl.BLEND)
        self.ctx.depth_mask = False
        _u_write(self.prog_sky, "u_cam_rot", np.ascontiguousarray(crot.T, dtype=np.float32).tobytes())
        _u_set(self.prog_sky, "u_tan_half", math.tan(self.fov_y * 0.5))
        _u_set(self.prog_sky, "u_aspect", W / H)
        _u_set(self.prog_sky, "u_use_shader", 1 if self.use_shader else 0)
        _u_set(self.prog_sky, "u_flat_sky", tuple(float(x) for x in self.sky[fi]))
        self._set_sky_uniforms(self.prog_sky)
        self.vao_sky.render(moderngl.TRIANGLE_STRIP)

        # Shared scene shader uniforms
        eff_sun_col = self.sun_col * self.sh_sun_tint * self.sh_sun_boost if self.use_shader else self.sun_col
        eff_amb = self.amb[fi] * self.sh_amb_boost if self.use_shader else self.amb[fi]

        p = self.prog_scene
        _u_write(p, "u_view", _mat4_bytes(view))
        _u_write(p, "u_proj", _mat4_bytes(self.proj_mat))
        _u_write(p, "u_light_vp", self.light_vp_bytes)
        _u_set(p, "u_tex", 0)
        _u_set(p, "u_shadow_tex", 1)
        self.shadow_depth.use(1)
        _u_set(p, "u_use_shader", 1 if self.use_shader else 0)
        _u_set(p, "u_use_shadow", 1 if self.use_shadow else 0)
        _u_set(p, "u_shadow_texel", 1.0 / self.shadow_size)
        _u_set(p, "u_shadow_bias", 0.0018)
        _u_set(p, "u_cam_pos", tuple(float(x) for x in cpos))
        _u_set(p, "u_to_fill", tuple(float(x) for x in self.to_fill))
        _u_set(p, "u_sun_col", tuple(float(x) for x in eff_sun_col))
        _u_set(p, "u_fill_col", tuple(float(x) for x in self.fill_col))
        _u_set(p, "u_amb", tuple(float(x) for x in eff_amb))
        _u_set(p, "u_sun_energy", float(self.sun_e[fi]))
        _u_set(p, "u_fill_energy", float(self.fill_e[fi]))
        _u_set(p, "u_shadow_tint", tuple(float(x) for x in self.sh_shadow_tint))
        _u_set(p, "u_hemi_sky_boost", self.sh_hemi_boost)
        _u_set(p, "u_em_boost", self.sh_em_boost)
        _u_set(p, "u_em_tint", tuple(float(x) for x in self.sh_em_tint))
        _u_set(p, "u_water_tint", tuple(float(x) for x in self.wat_tint))
        _u_set(p, "u_water_alpha", self.wat_alpha)
        _u_set(p, "u_wat_fres_pow", self.wat_fres_pow)
        _u_set(p, "u_wat_fres_str", self.wat_fres_str)
        _u_set(p, "u_wat_spec_str", self.wat_spec_str)
        _u_set(p, "u_wat_spec_pow", self.wat_spec_pow)
        _u_set(p, "u_wat_rip_scale", self.wat_rip_scale)
        _u_set(p, "u_wat_rip_speed", self.wat_rip_speed)
        _u_set(p, "u_wat_rip_str", self.wat_rip_str)
        _u_set(p, "u_car_reflectivity", self.car_reflectivity)
        _u_set(p, "u_car_fresnel_pow", self.car_fresnel_pow)
        _u_set(p, "u_car_spec_str", self.car_spec_str)
        _u_set(p, "u_car_spec_pow", self.car_spec_pow)
        _u_set(p, "u_car_clearcoat_tint", tuple(float(x) for x in self.car_clearcoat_tint))
        _u_set(p, "u_fog_start", self.fog_start)
        _u_set(p, "u_fog_span", self.fog_span)
        _u_set(p, "u_fog_density", self.fog_density)
        self._set_sky_uniforms(p)
        self._set_wind_uniforms(p, t_sec)

        def draw_batches(batches):
            for mid, vao_sc, _vao_sh, _vbo in batches:
                self.textures[mid].use(0)
                _u_set(p, "u_alpha_mode", int(self.tex_mode[mid]))
                _u_set(p, "u_tex_kind", int(self.tex_kind[mid]))
                _u_set(p, "u_emission", tuple(float(x) for x in self.emission[mid]))
                vao_sc.render()

        # 2b. Opaque & Cutout pass
        self.ctx.enable(moderngl.DEPTH_TEST)
        self.ctx.depth_func = "<"
        self.ctx.disable(moderngl.BLEND)
        self.ctx.disable(moderngl.CULL_FACE)
        self.ctx.depth_mask = True
        p["u_model"].write(self.ident_bytes)
        p["u_nrm_mat"].write(self.ident3_bytes)
        draw_batches(self.static_opaque)
        for oi, batches in self.dyn_opaque:
            p["u_model"].write(_mat4_bytes(m_all[oi]))
            p["u_nrm_mat"].write(_nrm_mat3_bytes(m_all[oi]))
            draw_batches(batches)

        # 2c. Glass / semi-transparent blend pass (depth write OFF)
        if self.static_glass or self.dyn_glass:
            self.ctx.enable(moderngl.BLEND)
            self.ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA)
            self.ctx.depth_mask = False
            p["u_model"].write(self.ident_bytes)
            p["u_nrm_mat"].write(self.ident3_bytes)
            draw_batches(self.static_glass)
            for oi, batches in self.dyn_glass:
                p["u_model"].write(_mat4_bytes(m_all[oi]))
                p["u_nrm_mat"].write(_nrm_mat3_bytes(m_all[oi]))
                draw_batches(batches)

        # 2d. Aesthetic Water pass: depth pre-pass + color pass with <= depth test
        # Ensures only the frontmost water surface blends once per pixel (no internal grids)
        if self.static_water or self.dyn_water:
            self.ctx.disable(moderngl.BLEND)
            self.ctx.color_mask = (False, False, False, False)
            self.ctx.depth_mask = True
            self.ctx.depth_func = "<"
            p["u_model"].write(self.ident_bytes)
            p["u_nrm_mat"].write(self.ident3_bytes)
            draw_batches(self.static_water)
            for oi, batches in self.dyn_water:
                p["u_model"].write(_mat4_bytes(m_all[oi]))
                p["u_nrm_mat"].write(_nrm_mat3_bytes(m_all[oi]))
                draw_batches(batches)

            self.ctx.color_mask = (True, True, True, True)
            self.ctx.depth_mask = False
            self.ctx.depth_func = "<="
            self.ctx.enable(moderngl.BLEND)
            self.ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA)
            p["u_model"].write(self.ident_bytes)
            p["u_nrm_mat"].write(self.ident3_bytes)
            draw_batches(self.static_water)
            for oi, batches in self.dyn_water:
                p["u_model"].write(_mat4_bytes(m_all[oi]))
                p["u_nrm_mat"].write(_nrm_mat3_bytes(m_all[oi]))
                draw_batches(batches)
            self.ctx.depth_func = "<"

        self.prof["scene"] = self.prof.get("scene", 0.0) + (time.perf_counter() - t0)

        # ---- 3. Resolve MSAA -> HDR texture & run Bloom + ACES Post-Process
        t0 = time.perf_counter()
        if self.resolve_fbo is not self.msaa_fbo:
            self.ctx.copy_framebuffer(self.resolve_fbo, self.msaa_fbo)

        self.ctx.disable(moderngl.DEPTH_TEST)
        self.ctx.disable(moderngl.BLEND)
        self.ctx.depth_mask = False

        if self.use_shader and self.bloom_str > 0.0:
            self.bloom_fbo_a.use()
            self.ctx.viewport = (0, 0, self.bw, self.bh)
            self.hdr_tex.use(0)
            _u_set(self.prog_bloom_ex, "u_hdr_tex", 0)
            _u_set(self.prog_bloom_ex, "u_thresh", self.bloom_thresh)
            _u_set(self.prog_bloom_ex, "u_texel_size", (1.0 / self.bw, 1.0 / self.bh))
            self.vao_bloom_ex.render(moderngl.TRIANGLE_STRIP)

            passes = max(1, (self.bloom_rad + 2) // 4)
            for step_i in range(passes):
                scale = 1.0 + step_i * 0.65
                self.bloom_fbo_b.use()
                self.bloom_tex_a.use(0)
                _u_set(self.prog_blur, "u_tex", 0)
                _u_set(self.prog_blur, "u_step", (scale / self.bw, 0.0))
                self.vao_blur.render(moderngl.TRIANGLE_STRIP)

                self.bloom_fbo_a.use()
                self.bloom_tex_b.use(0)
                _u_set(self.prog_blur, "u_step", (0.0, scale / self.bh))
                self.vao_blur.render(moderngl.TRIANGLE_STRIP)

        self.out_fbo.use()
        self.ctx.viewport = (0, 0, W, H)
        self.hdr_tex.use(0)
        self.bloom_tex_a.use(1)
        _u_set(self.prog_post, "u_hdr_tex", 0)
        _u_set(self.prog_post, "u_bloom_tex", 1)
        _u_set(self.prog_post, "u_use_shader", 1 if self.use_shader else 0)
        _u_set(self.prog_post, "u_bloom_str", self.bloom_str)
        _u_set(self.prog_post, "u_exposure", self.exposure)
        _u_set(self.prog_post, "u_saturation", self.saturation)
        _u_set(self.prog_post, "u_contrast", self.contrast)
        _u_set(self.prog_post, "u_use_aces", 1 if self.use_aces else 0)
        _u_set(self.prog_post, "u_vignette", self.vignette)
        self.vao_post.render(moderngl.TRIANGLE_STRIP)

        raw = self.out_fbo.read(components=3, alignment=1)
        self.prof["post_read"] = self.prof.get("post_read", 0.0) + (time.perf_counter() - t0)
        return raw


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump", required=True)
    ap.add_argument("--out", default="video_only.mp4")
    ap.add_argument("--shader", default=None,
                    help="Shader preset in Shader/ (complementary, bsl_warm, vanilla_plus, night_lantern, or none)")
    ap.add_argument("--time", default=None,
                    help="Time preset in Time/ (dawn, morning, noon, afternoon, sunset, dusk, night, midnight)")
    ap.add_argument("--preview-dir")
    ap.add_argument("--only", help="comma frame list -> PNG previews (implies preview)")
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--end", type=int, default=10 ** 9)
    ap.add_argument("--resx", type=int, default=1920)
    ap.add_argument("--resy", type=int, default=1080)
    ap.add_argument("--fps", type=int, default=0)
    ap.add_argument("--msaa", type=int, default=4, help="MSAA sample count (default 4)")
    ap.add_argument("--no-shadow", action="store_true")
    ap.add_argument("--no-fog", action="store_true", help="Disable distance fog completely")
    ap.add_argument("--shadow-size", type=int, default=2048)
    ap.add_argument("--codec", default="auto", choices=("auto", "h264_nvenc", "libx264"))
    ap.add_argument("--crf", type=int, default=16, help="CQ/CRF quality (default 16)")
    ap.add_argument("--preset", default="medium", help="Encoder preset (NVENC: p1..p7/medium/hq; x264: veryfast..slow)")
    ap.add_argument("--profile", action="store_true")
    args = ap.parse_args()

    eng = GPUEngine(
        args.dump, args.resx, args.resy,
        use_shadow=not args.no_shadow, shadow_size=args.shadow_size,
        msaa=args.msaa, shader_spec=args.shader, time_spec=args.time,
        no_fog=args.no_fog,
    )
    fps = args.fps or eng.fps
    fmin = eng.frame_start
    fmax = eng.frame_start + eng.mats.shape[0] - 1

    if args.only or args.preview_dir:
        import os
        from PIL import Image
        frames = (
            [int(x) for x in args.only.split(",")]
            if args.only
            else list(range(max(args.start, fmin), min(args.end, fmax) + 1))
        )
        odir = args.preview_dir or "prev"
        os.makedirs(odir, exist_ok=True)
        for fn in frames:
            t0 = time.time()
            raw = eng.render_frame_bytes(fn)
            Image.frombytes("RGB", (args.resx, args.resy), raw).save(f"{odir}/f_{fn:04d}.png")
            print(f"FRAME {fn} {time.time() - t0:.3f}s", flush=True)
        if args.profile:
            print("PROFILE cumulative:", {k: round(v, 3) for k, v in eng.prof.items()})
        return

    encoder = _detect_encoder(args.codec)
    start = max(args.start, fmin)
    end = min(args.end, fmax)
    if encoder == "h264_nvenc":
        enc_args = ["-c:v", "h264_nvenc", "-preset", args.preset, "-rc", "vbr",
                    "-cq", str(args.crf), "-b:v", "0", "-pix_fmt", "yuv420p"]
    else:
        x264_preset = "veryfast" if args.preset in ("medium", "hq") else args.preset
        enc_args = ["-c:v", "libx264", "-preset", x264_preset, "-crf", str(args.crf),
                    "-pix_fmt", "yuv420p"]

    cmd = [
        "ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{args.resx}x{args.resy}", "-r", str(fps), "-i", "-",
        *enc_args, args.out,
    ]
    print("RUN:", " ".join(cmd), flush=True)
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t_start = time.time()
    n = 0
    try:
        for fn in range(start, end + 1):
            raw = eng.render_frame_bytes(fn)
            proc.stdin.write(raw)
            n += 1
            if n % 100 == 0:
                el = time.time() - t_start
                print(
                    f"{n} frames {el:.1f}s ({el / n:.3f}s/frame) eta "
                    f"{(end - start + 1 - n) * el / n / 60:.1f}min",
                    flush=True,
                )
    finally:
        if proc.stdin:
            proc.stdin.close()
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"ffmpeg gagal dengan exit code {ret}")
    if args.profile:
        print("PROFILE cumulative:", {k: round(v, 3) for k, v in eng.prof.items()})
    print(f"DONE {n} frames in {time.time() - t_start:.1f}s ({encoder}) -> {args.out}")


if __name__ == "__main__":
    main()
