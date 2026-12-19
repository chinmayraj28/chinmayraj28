"""Colour of the sky from physics. Standard library only.

Sunlight is followed through a round atmosphere: air (Rayleigh), haze (Mie) and ozone,
with an isotropic estimate of light scattered more than once. Radiance is in units where
the sun's illuminance above the atmosphere is 1 (about 128,000 lux).
"""
import math

R, TOP = 6360e3, 6460e3
RAY = (5.8e-6, 13.5e-6, 33.1e-6)                      # per metre at sea level, for red, green, blue
OZONE = (0.65e-6, 1.88e-6, 0.085e-6)
HAZE_TINT = (.76, 1.0, 1.34)                          # haze scatters blue a little more than red
LUMA = (.2126, .7152, .0722)
RGB = range(3)


class Sky:
    def __init__(self, sun_alt, aod):
        self.haze = [max(.02, aod) / 1200 * k for k in HAZE_TINT]
        a = math.radians(sun_alt)
        self.sun_alt, self.sin_s, self.cos_s = sun_alt, math.sin(a), math.cos(a)
        self.heights = [0, 1500, 4000, 8000, 15000, 30000, 60000, 100000]
        self.multi = [self._multi(h) for h in self.heights]

    def _air(self, h):
        r, m = math.exp(-h / 8000), math.exp(-h / 1200)
        o = max(0, 1 - abs(h - 25000) / 15000)
        ray = [RAY[k] * r for k in RGB]
        mie = [self.haze[k] * m for k in RGB]
        return ray, mie, [ray[k] + 1.1 * mie[k] + OZONE[k] * o for k in RGB]

    def sunlight(self, h, mu=None, n=16):
        """Fraction of sunlight, per colour, that reaches height h. Zero inside the Earth's shadow."""
        mu = self.sin_s if mu is None else mu
        r = R + h
        if mu < 0:
            low = r * math.sqrt(max(0, 1 - mu * mu)) - R
            if low < -2000: return (0, 0, 0)
            edge = min(1, (low + 2000) / 4000)        # the sun is a disc, so the shadow edge is soft
        else: edge = 1
        far = -r * mu + math.sqrt(max(0, r * r * (mu * mu - 1) + TOP * TOP))
        depth, t0 = [0, 0, 0], 0
        # even steps along grazing paths, short steps first on the way up
        power = 1 if mu < 0 else 2
        for i in range(n if mu >= .1 else n * 2):
            t1 = far * ((i + 1) / (n if mu >= .1 else n * 2)) ** power
            t = (t0 + t1) / 2
            ext = self._air(max(0, math.sqrt(r * r + t * t + 2 * r * t * mu) - R))[2]
            for k in RGB: depth[k] += ext[k] * (t1 - t0)
            t0 = t1
        return tuple(edge * math.exp(-d) for d in depth)

    def _march(self, h0, sin_v, cos_v, cos_az, steps, gather):
        r0 = R + h0
        disc = r0 * r0 * (sin_v * sin_v - 1) + R * R
        ground = sin_v < 0 and disc > 0
        far = -r0 * sin_v - math.sqrt(disc) if ground else -r0 * sin_v + math.sqrt(max(0, r0 * r0 * (sin_v * sin_v - 1) + TOP * TOP))
        through, t0 = [1, 1, 1], 0
        for i in range(steps):
            t1 = far * ((i + 1) / steps) ** 2
            t, dt = (t0 + t1) / 2, t1 - t0
            z, x = r0 + t * sin_v, t * cos_v
            r = math.sqrt(z * z + x * x)
            ray, mie, ext = self._air(max(0, r - R))
            mu = (z * self.sin_s + x * cos_az * self.cos_s) / r
            step = [math.exp(-e * dt) for e in ext]
            gather(max(0, r - R), mu, ray, mie, [through[k] * (1 - step[k]) / max(ext[k], 1e-12) for k in RGB])
            for k in RGB: through[k] *= step[k]
            t0 = t1

    def _multi(self, h):
        once, again = [0, 0, 0], [0, 0, 0]
        dirs = [(s, a) for s in (-.8, -.35, -.05, .05, .35, .8) for a in (0, 60, 120, 180)]
        def gather(hh, mu, ray, mie, w):
            sun = self.sunlight(hh, mu, 10)
            for k in RGB:
                s = (ray[k] + mie[k]) * w[k]
                once[k] += s * sun[k] / (4 * math.pi)
                again[k] += s
        for s, a in dirs:
            self._march(h + 10, s, math.sqrt(1 - s * s), math.cos(math.radians(a)), 10, gather)
        n = len(dirs)
        return [once[k] / n / (1 - min(.9, again[k] / n)) for k in RGB]

    def _psi(self, h):
        for i in range(len(self.heights) - 1):
            a, b = self.heights[i], self.heights[i + 1]
            if h <= b:
                f = (h - a) / (b - a)
                return [x + (y - x) * f for x, y in zip(self.multi[i], self.multi[i + 1])]
        return self.multi[-1]

    def radiance(self, alt, from_sun):
        """Clear-sky radiance looking alt degrees up and from_sun degrees of compass away from the sun."""
        a = math.radians(max(.4, alt))
        sin_v, cos_v, cos_az = math.sin(a), math.cos(a), math.cos(math.radians(from_sun))
        c = sin_v * self.sin_s + cos_v * cos_az * self.cos_s
        p_ray = 3 / (16 * math.pi) * (1 + c * c)
        g = .76
        p_mie = 3 / (8 * math.pi) * (1 - g * g) * (1 + c * c) / ((2 + g * g) * (1 + g * g - 2 * g * c) ** 1.5)
        out = [0, 0, 0]
        def gather(h, mu, ray, mie, w):
            sun, psi = self.sunlight(h, mu, 12), self._psi(h)
            for k in RGB:
                out[k] += w[k] * (sun[k] * (ray[k] * p_ray + mie[k] * p_mie) + (ray[k] + mie[k]) * psi[k])
        self._march(50, sin_v, cos_v, cos_az, 30, gather)
        return out


def luma(c):
    return sum(x * y for x, y in zip(c, LUMA))


def exposure(level):
    """How bright the scene should look on screen: eyes adapt, but dusk still reads as dusk."""
    marks = [(-7.2, .020), (-6.3, .030), (-4.6, .085), (-2.9, .30), (-2.0, .50), (-1.3, .52)]
    x = math.log10(max(level, 1e-9))
    if x <= marks[0][0]: t = marks[0][1]
    elif x >= marks[-1][0]: t = marks[-1][1]
    else:
        for (x0, t0), (x1, t1) in zip(marks, marks[1:]):
            if x <= x1:
                t = math.exp(math.log(t0) + (math.log(t1) - math.log(t0)) * (x - x0) / (x1 - x0)); break
    return -math.log(1 - t) / max(level, 1e-9)


def screen(c, gain):
    """Radiance to an sRGB hex colour."""
    out = "#"
    for v in c:
        v = 1 - math.exp(-max(0, v) * gain)
        v = 12.92 * v if v <= .0031308 else 1.055 * v ** (1 / 2.4) - .055
        out += f"{round(255 * min(1, v)):02x}"
    return out
