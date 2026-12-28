"""Draws the barn as a wall-mounted CCTV camera would see it, and works out which birds show."""

import cv2
import numpy as np

from simulation.farm import (
    DRINKER_RADIUS,
    DRINKERS,
    FEEDER_RADIUS,
    FEEDERS,
    HEIGHT,
    LENGTH,
    WIDTH,
    Farm,
)

W, H = 1280, 720
CAMERA_HEIGHT, PITCH, FOCAL = 3.4, np.radians(31), 763.0
COS, SIN = np.cos(PITCH), np.sin(PITCH)
SHIFT = 4  # sub-pixel bits, so slow birds glide instead of jumping pixel to pixel
MIN_VISIBLE = 0.25  # a bird counts as visible when at least this share of it shows
CIRCLE = np.array([(np.cos(a), np.sin(a)) for a in np.linspace(0, 2 * np.pi, 20, endpoint=False)])

# (shadow, base, highlight) in BGR
PLUMAGE = [
    ((150, 168, 178), (205, 218, 224), (236, 243, 246)),
    ((28, 52, 98), (44, 82, 146), (72, 118, 184)),
    ((22, 24, 28), (42, 44, 50), (74, 76, 84)),
]


def project(points):
    """World (x, y, z) to image (u, v), plus pixels per metre at that depth."""
    x, y, z = np.asarray(points, float).T
    z = z - CAMERA_HEIGHT
    scale = FOCAL / np.maximum(y * COS - z * SIN, 0.05)
    return np.column_stack([W / 2 + x * scale, H / 2 - (y * SIN + z * COS) * scale]), scale


def hull(centers, radii):
    """Smooth outline around several circles."""
    points = np.concatenate([c + CIRCLE * r for c, r in zip(centers, radii, strict=True)])
    return cv2.convexHull(points.astype(np.float32))[:, 0]


def fill(canvas, polygon, color, offset=(0, 0), line=cv2.LINE_AA):
    points = np.round((polygon - np.asarray(offset)) * (1 << SHIFT)).astype(np.int32)
    cv2.fillConvexPoly(canvas, points, color, line, SHIFT)


def noise(size, octaves, rng):
    """Tileable-enough cloudy noise around 0."""
    total = np.zeros((size, size), np.float32)
    for cells, weight in octaves:
        grid = rng.normal(0, 1, (cells, cells)).astype(np.float32)
        total += weight * cv2.resize(grid, (size, size), interpolation=cv2.INTER_CUBIC)
    return total


def background(seed: int):
    """Cast one ray per pixel onto the floor, walls or roof and colour what it hits."""
    rng = np.random.default_rng(seed)
    u, v = np.meshgrid(np.arange(W), np.arange(H))
    a, b = (u - W / 2) / FOCAL, (H / 2 - v) / FOCAL
    ray = np.stack([a, COS + b * SIN, -SIN + b * COS], -1)
    with np.errstate(divide="ignore", invalid="ignore"):
        hits = np.stack(
            [
                np.where(ray[..., 2] < 0, -CAMERA_HEIGHT / ray[..., 2], np.inf),
                np.where(a != 0, WIDTH / 2 / np.abs(a), np.inf),
                np.where(ray[..., 1] > 0, LENGTH / ray[..., 1], np.inf),
                np.where(ray[..., 2] > 0, (HEIGHT - CAMERA_HEIGHT) / ray[..., 2], np.inf),
            ]
        )
    surface, depth = hits.argmin(0), hits.min(0)
    x, y, z = ray[..., 0] * depth, ray[..., 1] * depth, CAMERA_HEIGHT + ray[..., 2] * depth

    def sample(texture, p, q):
        scale = texture.shape[0] / 16
        return cv2.remap(
            texture,
            ((p + 1) * scale).astype(np.float32),
            ((q + 1) * scale).astype(np.float32),
            cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_REFLECT,
        )

    # Wood-shaving litter: large damp patches, clumps, then fine flecks.
    litter = sample(noise(2048, [(10, 0.07), (60, 0.05), (400, 0.07), (1500, 0.10)], rng), x + 4, y)
    floor = np.array([82, 122, 158]) * (1 + litter)[..., None]

    along = np.where(surface == 1, y, x)
    ribs = 0.93 + 0.07 * np.sin(along * 2 * np.pi / 0.25)
    metal = np.array([158, 164, 162]) * ribs[..., None]
    concrete = (
        np.array([112, 118, 122])
        * (1 + sample(noise(1024, [(90, 0.05)], rng), along + 4, z))[..., None]
    )
    wall = np.where((z < 0.6)[..., None], concrete, metal)
    window = (
        (surface == 1) & (z > 1.5) & (z < 2.4) & (np.mod(y, 3.5) > 1.1) & (np.mod(y, 3.5) < 2.7)
    )
    wall[window] = (232, 238, 236)
    door = (surface == 2) & (np.abs(x) < 1.1) & (z < 2.3)
    wall[door] = np.array([98, 92, 78]) * (0.94 + 0.06 * np.sign(np.sin(z[door] * 20)))[:, None]
    roof = np.array([120, 124, 124]) * (0.9 + 0.1 * (np.mod(y, 2) > 0.15))[..., None]

    image = np.where(
        (surface == 0)[..., None], floor, np.where((surface == 3)[..., None], roof, wall)
    )
    # Soft daylight pools below the windows, dark corners, and falloff with distance.
    pool = np.exp(-(((np.mod(y, 3.5) - 1.9) / 0.8) ** 2)) * np.exp(
        -(((np.abs(x) - 2.9) / 0.9) ** 2)
    )
    light = 1 + 0.22 * pool * (surface == 0)
    corner = np.minimum(WIDTH / 2 - np.abs(x), LENGTH - y)
    light -= 0.35 * np.exp(-corner / 0.18) * (surface == 0)
    light *= 1.06 - 0.018 * y
    return np.clip(image * light[..., None], 0, 255).astype(np.uint8)


class Camera:
    def __init__(self, seed: int = 0) -> None:
        self.background = background(seed)
        self.rng = np.random.default_rng(seed)
        self.grain = self.rng.normal(0, 3, (H + 64, W + 64, 1)).astype(np.int16)
        yy, xx = np.mgrid[0:H, 0:W]
        radius = np.hypot((xx - W / 2) / W, (yy - H / 2) / H)
        self.vignette = np.repeat((1.05 - 0.55 * radius**2)[..., None], 3, 2).astype(np.float32)

    def _bird(self, farm: Farm, i: int):
        """Polygons for one bird, back to front, as (outline, colour)."""
        size, sit, down = farm.size[i], farm.crouch[i], farm.head_down[i]
        cos, sin = np.cos(farm.heading[i]), np.sin(farm.heading[i])
        swing = np.sin(farm.gait[i])
        moving = min(1, farm.speed[i] / 0.2)
        lift = -0.11 * sit + 0.008 * abs(swing) * moving

        def place(parts):
            """(forward, sideways, up, radius) on the bird to image circles."""
            f, s, z, r = np.array(parts, float).T * size
            x = farm.pos[i, 0] + f * cos - s * sin
            y = farm.pos[i, 1] + f * sin + s * cos
            centers, scale = project(np.column_stack([x, y, z.clip(0.005)]))
            return centers, r * scale

        shadow, base, light = PLUMAGE[farm.color[i]]
        shapes = []
        if sit < 0.6:
            for side in (-1, 1):
                step = 0.06 * swing * side * moving
                leg = [(0, side * 0.045, 0.15, 0.012), (step, side * 0.045, 0.01, 0.010)]
                toes = [(step, side * 0.045, 0.01, 0.012), (step + 0.05, side * 0.045, 0.01, 0.008)]
                shapes += [
                    (hull(*place(leg)), (40, 130, 190)),
                    (hull(*place(toes)), (40, 130, 190)),
                ]

        body = np.array(
            [(-0.08, 0, 0.23, 0.095), (0.0, 0, 0.21, 0.115), (0.08, 0, 0.225, 0.095)]
        ) + [0, 0, lift, 0]
        tail = np.array([(-0.12, 0, 0.26, 0.06), (-0.21, 0, 0.35, 0.03)]) + [0, 0, lift, 0]
        bob = 0.018 * np.sin(2 * farm.gait[i]) * moving
        up_head = np.array([0.165 + bob, 0, 0.42 + lift])
        down_head = np.array([0.27, 0, 0.06])
        head = up_head + (down_head - up_head) * down
        chest = np.array([0.10, 0, 0.27 + lift])
        middle = (head + chest) / 2 + [0.02, 0, 0.01]
        neck = [(*chest, 0.07), (*middle, 0.05), (*head, 0.036)]

        def feathers(parts):
            centers, radii = place(parts)
            up = np.array([0, -1]) * radii[:, None]  # light comes from above
            return [
                (hull(centers, radii), shadow),
                (hull(centers + up * 0.14, radii * 0.85), base),
                (hull(centers + up * 0.38, radii * 0.45), light),
            ]

        beak_tilt = np.array([0.045, 0, -0.005]) * (1 - down) + np.array([0.012, 0, -0.045]) * down
        crown = np.array([-0.005, 0, 0.042]) * (1 - down) + np.array([0.035, 0, 0.02]) * down
        head_parts = [
            (
                hull(*place([(*(head + beak_tilt * 0.6), 0.016), (*(head + beak_tilt), 0.006)])),
                (50, 150, 215),
            ),
            (
                hull(
                    *place(
                        [(*(head + crown), 0.017), (*(head + crown * 0.8 + [-0.03, 0, 0]), 0.013)]
                    )
                ),
                (45, 40, 195),
            ),
            (hull(*place([(*(head + beak_tilt * 0.5 + [0, 0, -0.03]), 0.013)])), (45, 40, 185)),
        ]
        near = -1 if cos > 0 else 1  # the side facing the camera
        wing = [(-0.10, near * 0.085, 0.225 + lift, 0.035), (0.03, near * 0.095, 0.23 + lift, 0.06)]
        centers, radii = place(wing)
        wing_shapes = [
            (hull(centers, radii), shadow),
            (hull(centers - np.array([0, 1]) * radii[:, None] * 0.18, radii * 0.85), base),
        ]
        eye = (hull(*place([(*(head + [0.012, near * 0.03, 0.008]), 0.007)])), (15, 15, 20))
        front = feathers(neck) + head_parts
        back = feathers(tail)
        middle_shapes = feathers(body) + (wing_shapes if abs(cos) > 0.35 else [])
        if sin > 0:  # walking away: the head is on the far side
            return shapes + head_parts + feathers(neck) + middle_shapes + back
        return shapes + back + middle_shapes + front + ([eye] if abs(cos) > 0.2 else [])

    @staticmethod
    def _equipment(x, y, feeder: bool):
        def ring(z, r):
            points = np.column_stack([x + CIRCLE[:, 0] * r, y + CIRCLE[:, 1] * r, np.full(20, z)])
            return project(points)[0]

        def solid(low, r_low, high, r_high):
            return cv2.convexHull(
                np.vstack([ring(low, r_low), ring(high, r_high)]).astype(np.float32)
            )[:, 0]

        cord = solid(0.4, 0.006, HEIGHT, 0.006)
        if feeder:
            r = FEEDER_RADIUS
            return [
                (cord, (70, 74, 76)),
                (solid(0.04, r * 0.85, 0.12, r), (35, 35, 165)),
                (ring(0.12, r), (50, 50, 205)),
                (ring(0.11, r * 0.86), (70, 135, 180)),
                (solid(0.12, 0.09, 0.45, 0.13), (150, 158, 160)),
                (ring(0.45, 0.13), (100, 150, 185)),
            ]
        r = DRINKER_RADIUS
        return [
            (cord, (70, 74, 76)),
            (solid(0.05, r * 0.9, 0.11, r), (150, 85, 30)),
            (ring(0.11, r), (205, 190, 165)),
            (solid(0.11, r * 0.75, 0.36, 0.05), (190, 110, 40)),
        ]

    def render(self, farm: Farm):
        """Return the frame and a dict of bird index to visible (x1, y1, x2, y2) box."""
        items = [(farm.pos[i, 1], i, self._bird(farm, i)) for i in range(farm.n)]
        items += [(y, -1, self._equipment(x, y, True)) for x, y in FEEDERS]
        items += [(y, -1, self._equipment(x, y, False)) for x, y in DRINKERS]
        items.sort(key=lambda item: -item[0])

        shade = np.zeros((H, W), np.uint8)
        spots = [(*p, 0.15 * s) for p, s in zip(farm.pos, farm.size, strict=True)]
        spots += [(x, y, FEEDER_RADIUS) for x, y in FEEDERS]
        spots += [(x, y, DRINKER_RADIUS) for x, y in DRINKERS]
        for x, y, r in spots:
            ring = np.column_stack(
                [x + 0.03 + CIRCLE[:, 0] * r, y + CIRCLE[:, 1] * r, np.zeros(20)]
            )
            fill(shade, project(ring)[0], 120)
        shade = cv2.cvtColor(255 - cv2.GaussianBlur(shade, (0, 0), 4), cv2.COLOR_GRAY2BGR)
        frame = cv2.multiply(self.background, shade, scale=1 / 255)

        # owner holds, for every pixel, which bird is in front there (0 = none).
        owner = np.zeros((H, W), np.uint16)
        area = {}
        for _, i, shapes in items:
            points = np.vstack([outline for outline, _ in shapes])
            low = np.floor(points.min(0)).astype(int) - 1
            high = np.ceil(points.max(0)).astype(int) + 2
            x1, y1 = np.maximum(low, 0)
            x2, y2 = np.minimum(high, (W, H))
            if x1 >= x2 or y1 >= y2:
                continue
            mask = np.zeros((high - low)[::-1], np.uint8)
            for outline, color in shapes:
                fill(frame, outline, color)
                fill(mask, outline, 1, low, cv2.LINE_8)
            if i >= 0:
                area[i] = cv2.countNonZero(mask)
            part = mask[y1 - low[1] : y2 - low[1], x1 - low[0] : x2 - low[0]]
            owner[y1:y2, x1:x2][part > 0] = i + 1

        boxes = {}
        shown = np.bincount(owner.ravel(), minlength=farm.n + 1)
        for i, full in area.items():
            if full and shown[i + 1] / full >= MIN_VISIBLE:
                x, y, w, h = cv2.boundingRect((owner == i + 1).astype(np.uint8))
                boxes[i] = (x, y, x + w, y + h)

        frame = cv2.GaussianBlur(frame, (3, 3), 0)
        dx, dy = self.rng.integers(0, 64, 2)
        frame = cv2.multiply(frame, self.vignette, dtype=cv2.CV_16S)
        frame = np.clip(frame + self.grain[dy : dy + H, dx : dx + W], 0, 255).astype(np.uint8)
        clock = f"CAM 01  {8 + int(farm.time // 3600):02d}:{int(farm.time // 60) % 60:02d}:{int(farm.time) % 60:02d}"
        for color, thickness in (((0, 0, 0), 4), ((255, 255, 255), 1)):
            cv2.putText(
                frame, clock, (20, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, thickness, cv2.LINE_AA
            )
        return frame, boxes
