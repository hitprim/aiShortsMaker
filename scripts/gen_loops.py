"""Генератор бесшовных фоновых петель для LoopLibraryProvider.

Зачем: старые петли (ffmpeg-фильтры mandelbrot/plasma/life) - пересвеченная мешанина.
Тут делаем красивые, залипательные, математически-аккуратные петли в духе 3blue1brown:
тёмные палитры, контролируемая яркость (без пересвета), мягкая виньетка под субтитры.

Главный трюк бесшовности: ВСЯ зависимость от времени идёт через фазу
    theta = 2*pi * i / N
а пространственные функции периодичны (sin/cos). Сдвиг делаем как `k*x + m*theta`,
где m - целое: за один оборот theta фаза проматывается на 2*pi*m -> кадр N == кадр 0.
Никаких линейных "уезжающих" движений, которые рвут стык.

Запуск (из корня репозитория, в .venv):
    .venv/Scripts/python scripts/gen_loops.py

Пишет mp4 в assets/backgrounds/loops/ и не трогает manifest.json (правим руками).
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np

# Рендерим сразу в целевой холст Shorts - провайдер потом всё равно прогонит через
# VERTICAL_VF (scale+crop), но при 9:16 кропа не будет и картинка не пострадает.
WIDTH = 1080
HEIGHT = 1920
FPS = 30
DURATION_SEC = 8  # 8 с * 30 fps = 240 кадров; петля не успевает примелькаться
N_FRAMES = DURATION_SEC * FPS

OUT_DIR = Path("assets/backgrounds/loops")


# --- палитры (тёмные, без пересвета: пики держим ниже ~190/255) ----------------
# Палитра - список (позиция 0..1, (r,g,b) 0..1). Линейная интерполяция между точками.
Palette = list[tuple[float, tuple[float, float, float]]]


def _ramp(v: np.ndarray, palette: Palette) -> np.ndarray:
    """Map скаляр v в [0,1] -> RGB float[...,3] по палитре."""
    v = np.clip(v, 0.0, 1.0)
    stops = np.array([p for p, _ in palette], dtype=np.float32)
    cols = np.array([c for _, c in palette], dtype=np.float32)  # (K,3)
    out = np.empty(v.shape + (3,), dtype=np.float32)
    for ch in range(3):
        out[..., ch] = np.interp(v, stops, cols[:, ch])
    return out


PAL_AURORA: Palette = [
    (0.00, (0.02, 0.03, 0.08)),  # почти чёрный сине-фиолетовый
    (0.35, (0.04, 0.12, 0.20)),  # глубокая бирюза
    (0.65, (0.10, 0.40, 0.45)),  # тил
    (0.85, (0.25, 0.62, 0.55)),  # мягкий зелёно-циан
    (1.00, (0.55, 0.78, 0.66)),  # светлый мятный блик (приглушённый)
]

PAL_INTERFERENCE: Palette = [
    (0.00, (0.01, 0.01, 0.04)),
    (0.40, (0.08, 0.04, 0.22)),  # индиго
    (0.70, (0.28, 0.10, 0.42)),  # фиолет
    (0.88, (0.50, 0.18, 0.55)),  # приглушённая маджента
    (1.00, (0.66, 0.40, 0.70)),
]

PAL_PLASMA: Palette = [
    (0.00, (0.02, 0.02, 0.07)),
    (0.35, (0.07, 0.06, 0.26)),  # тёмно-синий
    (0.60, (0.30, 0.12, 0.40)),  # пурпур
    (0.80, (0.62, 0.26, 0.30)),  # тёплый ember
    (1.00, (0.78, 0.50, 0.24)),  # янтарь (контролируемый)
]

PAL_SPIRAL: Palette = [
    (0.00, (0.02, 0.01, 0.02)),
    (0.45, (0.22, 0.04, 0.06)),  # глубокий бордовый
    (0.72, (0.50, 0.13, 0.06)),  # терракота
    (0.90, (0.74, 0.35, 0.10)),  # янтарь
    (1.00, (0.85, 0.58, 0.22)),  # тёплый блик
]


def _grids() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Нормированные координаты. x,y в [-aspect..aspect] и [-1..1]; r,ang - полярные."""
    aspect = WIDTH / HEIGHT
    xs = np.linspace(-aspect, aspect, WIDTH, dtype=np.float32)
    ys = np.linspace(-1.0, 1.0, HEIGHT, dtype=np.float32)
    x, y = np.meshgrid(xs, ys)  # (H,W)
    r = np.sqrt(x * x + y * y)
    ang = np.arctan2(y, x)
    return x, y, r, ang


def _vignette(r: np.ndarray) -> np.ndarray:
    """Мягкое затемнение к краям - кинематографично и не мешает субтитрам по центру."""
    return np.clip(1.0 - 0.35 * (r / r.max()) ** 2.2, 0.0, 1.0).astype(np.float32)


X, Y, R, ANG = _grids()
VIGN = _vignette(R)[..., None]  # (H,W,1)


# --- генераторы полей: каждый возвращает скаляр v(H,W) в [0,1] для кадра ----------
def field_aurora(theta: float) -> np.ndarray:
    """Текущие "северные сияния": домен-варп бегущих волн. Сдвиг через целые m*theta."""
    warp = 0.35 * np.sin(2.3 * Y + 1.0 * theta) + 0.30 * np.cos(1.7 * X - 1.0 * theta)
    band = (
        np.sin(3.0 * X + 4.0 * (Y + warp) + 1.0 * theta)
        + 0.6 * np.sin(5.0 * (Y + warp) - 2.0 * theta)
        + 0.4 * np.cos(2.0 * X - 3.0 * (Y + warp) + 1.0 * theta)
    )
    v = 0.5 + 0.5 * (band / 2.0)
    # лёгкий вертикальный градиент - сияние гуще снизу
    v = v * (0.55 + 0.45 * (0.5 - 0.5 * Y))
    return v


def field_interference(theta: float) -> np.ndarray:
    """Стоячие волны от движущихся по кругу источников - чистая 3b1b-геометрия."""
    v = np.zeros_like(X)
    n_src = 5
    for k in range(n_src):
        psi = 2 * np.pi * k / n_src
        # источник едет по маленькой окружности -> картина дышит, но стык цел
        sx = 0.6 * np.cos(theta + psi)
        sy = 0.6 * np.sin(theta + psi)
        d = np.sqrt((X - sx) ** 2 + (Y - sy) ** 2)
        v += np.sin(14.0 * d - 2.0 * theta + psi)
    v = 0.5 + 0.5 * (v / n_src)
    return v


def field_plasma(theta: float) -> np.ndarray:
    """Гладкая плазма: сумма синусов с круговой фазой. Тёплая палитра, без кислоты."""
    v = (
        np.sin(3.0 * X + np.cos(theta))
        + np.sin(3.0 * (X * np.sin(theta) + Y * np.cos(theta)))
        + np.sin(4.0 * Y + 1.0 * theta)
        + np.sin(np.sqrt((X * 4) ** 2 + (Y * 4) ** 2) + 2.0 * theta)
    )
    v = 0.5 + 0.5 * (v / 4.0)
    return v


def field_spiral(theta: float) -> np.ndarray:
    """Гипнотическая спираль (логарифмическая фаза) + медленное вращение. Залипалка."""
    spiral = np.sin(6.0 * ANG + 9.0 * np.log(R + 0.18) - 2.0 * theta)
    pulse = 0.5 + 0.5 * np.sin(5.0 * R - 2.0 * theta)
    v = 0.5 + 0.5 * spiral
    v = 0.35 * v + 0.65 * (v * pulse)
    return v


def render(name: str, field_fn, palette: Palette, gamma: float = 1.0) -> None:
    out_path = OUT_DIR / name
    print(f"[gen] {name}: {N_FRAMES} кадров {WIDTH}x{HEIGHT} ...", flush=True)
    proc = subprocess.Popen(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{WIDTH}x{HEIGHT}",
            "-r",
            str(FPS),
            "-i",
            "-",
            "-an",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-preset",
            "slow",
            "-crf",
            "20",
            str(out_path),
        ],
        stdin=subprocess.PIPE,
    )
    assert proc.stdin is not None
    for i in range(N_FRAMES):
        theta = 2.0 * np.pi * i / N_FRAMES
        v = field_fn(theta)
        if gamma != 1.0:
            v = np.clip(v, 0.0, 1.0) ** gamma
        rgb = _ramp(v, palette) * VIGN  # (H,W,3) float 0..1
        frame = (np.clip(rgb, 0.0, 1.0) * 255.0).astype(np.uint8)
        proc.stdin.write(frame.tobytes())
    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise SystemExit(f"ffmpeg вернул {rc} на {name}")
    print(f"[ok ] {out_path} ({out_path.stat().st_size // 1024} KB)", flush=True)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    render("aurora_calm.mp4", field_aurora, PAL_AURORA, gamma=1.1)
    render("interference_mystery.mp4", field_interference, PAL_INTERFERENCE, gamma=1.2)
    render("plasma_dynamic.mp4", field_plasma, PAL_PLASMA, gamma=1.0)
    render("spiral_tension.mp4", field_spiral, PAL_SPIRAL, gamma=1.15)
    print("[done] все петли готовы. Не забудь обновить manifest.json", flush=True)


if __name__ == "__main__":
    main()
