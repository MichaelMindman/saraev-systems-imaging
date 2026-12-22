import cv2
import numpy as np

from core.registry import register_lab, ParamSpec


def _ssr(image: np.ndarray, sigma: float, alfa: float,
         betta: float, coef: float) -> np.ndarray:
    """Single-Scale Retinex (векторизованный вариант лабораторной)."""
    img_f = image.astype(np.float32) + 1.0
    gauss_f = cv2.GaussianBlur(image, (0, 0), float(sigma)).astype(np.float32) + 1.0
    retinex = betta * (np.log10(alfa * img_f) - np.log10(gauss_f))
    result = np.power(10.0, retinex) * coef
    return np.clip(result, 0, 255).astype(np.uint8)


@register_lab(
    name="Retinex SSR",
    category="Retinex",
    live=True,
    params=[
        ParamSpec("sigma", "Сигма размытия", kind="float",
                  minimum=1.0, maximum=150.0, default=30.0, step=1.0),
        ParamSpec("alfa", "Альфа (лог)", kind="float",
                  minimum=1.0, maximum=3.0, default=1.0, step=0.1),
        ParamSpec("betta", "Бета (коэф.)", kind="float",
                  minimum=0.0, maximum=2.0, default=1.0, step=0.1),
        ParamSpec("coef", "Коэф. результата", kind="float",
                  minimum=1.0, maximum=255.0, default=100.0, step=1.0),
    ],
)
def retinex_ssr(image, sigma=30.0, alfa=1.0, betta=1.0, coef=100.0):
    return _ssr(image, sigma, alfa, betta, coef)


@register_lab(
    name="Retinex MSR",
    category="Retinex",
    live=False,
    params=[
        ParamSpec("sigma_1", "Сигма 1 (крупный масштаб)", kind="float",
                  minimum=1.0, maximum=150.0, default=170.0, step=1.0),
        ParamSpec("sigma_2", "Сигма 2 (средний масштаб)", kind="float",
                  minimum=1.0, maximum=150.0, default=90.0, step=1.0),
        ParamSpec("sigma_3", "Сигма 3 (мелкий масштаб)", kind="float",
                  minimum=1.0, maximum=150.0, default=30.0, step=1.0),
        ParamSpec("alfa_1", "Альфа 1", kind="float",
                  minimum=1.0, maximum=3.0, default=1.0, step=0.1),
        ParamSpec("alfa_2", "Альфа 2", kind="float",
                  minimum=1.0, maximum=3.0, default=1.5, step=0.1),
        ParamSpec("alfa_3", "Альфа 3", kind="float",
                  minimum=1.0, maximum=3.0, default=1.7, step=0.1),
        ParamSpec("betta_1", "Бета 1", kind="float",
                  minimum=0.0, maximum=2.0, default=2.0, step=0.1),
        ParamSpec("betta_2", "Бета 2", kind="float",
                  minimum=0.0, maximum=2.0, default=1.0, step=0.1),
        ParamSpec("betta_3", "Бета 3", kind="float",
                  minimum=0.0, maximum=2.0, default=1.0, step=0.1),
        ParamSpec("coef", "Коэф. результата", kind="float",
                  minimum=1.0, maximum=255.0, default=100.0, step=1.0),
    ],
)
def retinex_msr(image, sigma_1=170.0, sigma_2=90.0, sigma_3=30.0,
                alfa_1=1.0, alfa_2=1.5, alfa_3=1.7,
                betta_1=2.0, betta_2=1.0, betta_3=1.0, coef=100.0):
    sigmas = [sigma_1, sigma_2, sigma_3]
    alfas = [alfa_1, alfa_2, alfa_3]
    bettas = [betta_1, betta_2, betta_3]
    weights = [1.0 / 3.0] * 3        # wieghts в лабораторной: [1/3, 1/3, 1/3]

    acc = np.zeros(image.shape, dtype=np.float32)
    for s, a, b, w in zip(sigmas, alfas, bettas, weights):
        res = _ssr(image, s, a, b, coef).astype(np.float32)   # SSR клипится в uint8, потом усредняется
        acc += w * res
    return np.clip(acc, 0, 255).astype(np.uint8)