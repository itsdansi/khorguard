"""The simulated barn: where things are and how the chickens move. Units are metres and seconds."""

import numpy as np

WIDTH, LENGTH, HEIGHT = 8.0, 14.0, 3.8  # x is centred on 0, y runs away from the camera
FEEDERS = np.array([(x, y) for x in (-2.0, 2.0) for y in (4.5, 7.5, 10.5)])
DRINKERS = np.array([(0.0, y) for y in (4.0, 7.0, 10.0, 12.5)])
FEEDER_RADIUS, DRINKER_RADIUS = 0.24, 0.17

WALK, STAND, PECK, EAT, DRINK, REST = range(6)
# How long each activity lasts (min, max). Walking ends on arrival, or at this time limit.
DURATION = {
    WALK: (10, 20),
    STAND: (1, 4),
    PECK: (2, 7),
    EAT: (5, 15),
    DRINK: (3, 8),
    REST: (10, 30),
}
OBSTACLES = np.vstack([FEEDERS, DRINKERS])
OBSTACLE_RADII = np.r_[
    np.full(len(FEEDERS), FEEDER_RADIUS + 0.17), np.full(len(DRINKERS), DRINKER_RADIUS + 0.17)
]


def wrap(angle):
    return (angle + np.pi) % (2 * np.pi) - np.pi


class Farm:
    """A flock of fixed size. The same seed always gives the same movement."""

    def __init__(self, birds: int, seed: int = 0) -> None:
        self.rng = rng = np.random.default_rng(seed)
        self.n = birds
        self.time = 0.0
        self.pos = np.column_stack(
            [
                rng.uniform(-WIDTH / 2 + 0.3, WIDTH / 2 - 0.3, birds),
                rng.uniform(0.4, LENGTH - 0.4, birds),
            ]
        )
        self.heading = rng.uniform(-np.pi, np.pi, birds)
        self.speed = np.zeros(birds)
        self.gait = rng.uniform(0, 2 * np.pi, birds)  # leg swing phase
        self.size = rng.normal(1.0, 0.07, birds).clip(0.82, 1.18)
        self.pace = rng.uniform(0.25, 0.6, birds)
        self.color = rng.choice(3, birds, p=[0.6, 0.33, 0.07])  # white, brown, black
        self.crouch = np.zeros(birds)  # 0 standing, 1 sitting
        self.head_down = np.zeros(birds)  # 0 upright, 1 at the ground
        self.state = rng.choice([STAND, PECK, REST], birds)
        self.timer = rng.uniform(0, 8, birds)
        self.target = self.pos.copy()
        self.next_state = np.full(birds, STAND)

    def _choose(self, i: int) -> None:
        """Pick the next activity for bird i, walking to it first if needed."""
        rng = self.rng
        action = rng.choice([STAND, PECK, EAT, DRINK, REST], p=[0.2, 0.35, 0.22, 0.13, 0.1])
        if action in (EAT, DRINK):
            spots, radius = (
                (FEEDERS, FEEDER_RADIUS) if action == EAT else (DRINKERS, DRINKER_RADIUS)
            )
            # Usually one of the two nearest, approached from a random side.
            spot = spots[rng.choice(np.argsort(np.linalg.norm(spots - self.pos[i], axis=1))[:2])]
            side = rng.uniform(-np.pi, np.pi)
            target = spot + (radius + 0.2) * np.array([np.cos(side), np.sin(side)])
        elif rng.random() < 0.65:
            target = self.pos[i] + rng.normal(0, 1.8, 2)
        else:
            self._start(i, action)
            return
        limit = np.array([WIDTH / 2 - 0.3, LENGTH - 0.3])
        self.target[i] = np.clip(target, [-limit[0], 0.3], limit)
        self.next_state[i] = action
        self._start(i, WALK)

    def _start(self, i: int, state: int) -> None:
        self.state[i] = state
        self.timer[i] = self.rng.uniform(*DURATION[state])

    def step(self, dt: float) -> None:
        self.time += dt
        self.timer -= dt
        to_target = self.target - self.pos
        arrived = (self.state == WALK) & (np.linalg.norm(to_target, axis=1) < 0.12)
        for i in np.flatnonzero(arrived):
            self._start(i, self.next_state[i])
        for i in np.flatnonzero(self.timer <= 0):
            self._choose(i)

        # Push away from birds that are too close, and out of feeders and drinkers.
        gap = self.pos[:, None] - self.pos[None]
        dist = np.linalg.norm(gap, axis=2) + np.eye(self.n) * 9 + 1e-6
        push = (gap / dist[..., None] * (0.30 - dist).clip(0)[..., None]).sum(1) * 2.5
        gap = self.pos[:, None] - OBSTACLES[None]
        dist = np.linalg.norm(gap, axis=2) + 1e-6
        push += (gap / dist[..., None] * (OBSTACLE_RADII - dist).clip(0)[..., None]).sum(1) * 6

        # Turn towards the target, or towards the food or water being used.
        walking = self.state == WALK
        want = np.arctan2(*(self.target - self.pos + push * 2).T[::-1])
        for state, spots in ((EAT, FEEDERS), (DRINK, DRINKERS)):
            for i in np.flatnonzero(self.state == state):
                spot = spots[np.argmin(np.linalg.norm(spots - self.pos[i], axis=1))]
                want[i] = np.arctan2(*(spot - self.pos[i])[::-1])
        turning = walking | (self.state == EAT) | (self.state == DRINK)
        error = np.where(turning, wrap(want - self.heading), 0)
        self.heading = wrap(self.heading + np.clip(error * 4, -3.5, 3.5) * dt)

        goal = np.where(walking, self.pace * np.cos(error).clip(0.1), 0)
        self.speed += (goal - self.speed) * min(1, 5 * dt)
        direction = np.column_stack([np.cos(self.heading), np.sin(self.heading)])
        before = self.pos.copy()
        self.pos += (direction * self.speed[:, None] + push) * dt
        self.pos[:, 0] = self.pos[:, 0].clip(-WIDTH / 2 + 0.2, WIDTH / 2 - 0.2)
        self.pos[:, 1] = self.pos[:, 1].clip(0.2, LENGTH - 0.2)
        self.gait += np.linalg.norm(self.pos - before, axis=1) * 28

        beat = np.sin(self.time * 7 + np.arange(self.n) * 1.7)
        down = np.select(
            [self.state == PECK, self.state == EAT, self.state == DRINK],
            [0.55 + 0.45 * beat, 0.6 + 0.25 * beat, 0.35 + 0.15 * beat],
            0.0,
        )
        self.head_down += (down - self.head_down) * min(1, 12 * dt)
        self.crouch += ((self.state == REST) - self.crouch) * min(1, 3 * dt)
