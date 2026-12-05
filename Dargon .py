import math
import random
import pygame
from pygame import Vector2

pygame.init()
W, H = 1200, 760
screen = pygame.display.set_mode((W, H))
pygame.display.set_caption("Skeleton Serpent - hunts your mouse")
clock = pygame.time.Clock()
font = pygame.font.SysFont("arial", 18, bold=True)
name_font = pygame.font.SysFont("arial", 25, bold=True)

# ---------- settings you can change ----------
N = 80             # body length (number of joints)
SEG = 12           # distance between joints
SCALE = 1     # body thickness
HEAD_SCALE = 1.5  # head size (raised so the bigger name fits)
MAX_SPEED = 5.5  # top chase speed (lower = slower)
ACCEL = 1    # how smoothly it speeds up/slows down
WAVE_AMP = 13      # body sway
WAVE_SPEED = 5.0   # body ripple speed
LEG_L1, LEG_L2 = 56, 64
PAD = 140          # keeps the whole body and legs inside the window
STEP_TIME = 0.25  # seconds a foot takes to lift and plant (higher = slower)
STRIDE_PX = 220    # pixels travelled per gait cycle (higher = slower stepping)
MAX_GAIT = 10    # max gait cycles per second
NAME_TEXT = "@Drago@"
BG = (0, 0, 0)
SHADOW = (14, 14, 14)
BONE = (240, 236, 220)
BONE_DARK = (150, 146, 138)
BAND = (40, 40, 40)
NAME_INK = (20, 20, 20)
HALO = (60, 60, 60)
EYE_GREEN = (200, 25, 40)
VENOM = (200, 100, 80)
SOCKET = (0, 0, 0)
# ---------------------------------------------

canvas = pygame.Surface((W, H))
spine = [Vector2(W / 2 + i * SEG, H / 2) for i in range(N)]
pts = [Vector2(p) for p in spine]
tangents = [Vector2(1, 0) for _ in range(N)]
normals = [Vector2(0, 1) for _ in range(N)]
particles = []
rage = 0.0
velocity = Vector2(0, 0)
wave_phase = 0.0
gait_phase = 0.0
t = 0.0


def body_width(i):
    t_ = i / (N - 1)
    if i < 8:
        w = 14 + i * 1.2
    else:
        w = 28 * (1 - t_) ** 0.6 + 4
    return w * SCALE


def rot(v, ang):
    c, s = math.cos(ang), math.sin(ang)
    return Vector2(v.x * c - v.y * s, v.x * s + v.y * c)


def safe_norm(v, fallback=Vector2(1, 0)):
    return v.normalize() if v.length() > 0 else Vector2(fallback)


class Leg:
    def __init__(self, joint, side, offset):
        self.joint = joint
        self.side = side
        self.offset = offset
        self.foot = Vector2(pts[joint])
        self.start = Vector2(self.foot)
        self.target = Vector2(self.foot)
        self.stepping = False
        self.progress = 0.0
        self.lift = 0.0

    def ideal(self, vel):
        anchor = pts[self.joint]
        fwd = safe_norm(pts[self.joint - 1] - pts[self.joint + 1])
        out = Vector2(-fwd.y, fwd.x) * self.side
        reach = LEG_L1 + LEG_L2
        lead = safe_norm(vel) if vel.length() > 0.3 else fwd
        return anchor + out * reach * 0.6 + lead * 18

    def start_step(self, vel):
        self.stepping = True
        self.progress = 0.0
        self.start = Vector2(self.foot)
        self.target = self.ideal(vel)

    def update(self, dt):
        if self.stepping:
            self.progress += dt / STEP_TIME
            p = min(1.0, self.progress)
            ease = p * p * (3 - 2 * p)
            self.foot = self.start.lerp(self.target, ease)
            self.lift = math.sin(math.pi * p)
            if p >= 1.0:
                self.stepping = False
                self.lift = 0.0
        else:
            self.lift = 0.0

        reach = LEG_L1 + LEG_L2
        d = self.foot - pts[self.joint]
        if d.length() > reach - 1:
            self.foot = pts[self.joint] + d.normalize() * (reach - 1)

    def draw(self, surf, col, w, t):
        anchor = pts[self.joint]
        d = self.foot - anchor
        dist = max(1e-3, min(d.length(), LEG_L1 + LEG_L2 - 0.5))
        base = math.atan2(d.y, d.x)
        cos_a = (LEG_L1 ** 2 + dist ** 2 - LEG_L2 ** 2) / (2 * LEG_L1 * dist)
        a = math.acos(max(-1, min(1, cos_a)))
        knee = anchor + Vector2(math.cos(base - self.side * a),
                                math.sin(base - self.side * a)) * LEG_L1

        dn = safe_norm(d)
        perp = Vector2(-dn.y, dn.x) * self.side
        knee += perp * self.lift * 22

        pygame.draw.lines(surf, col, False, [anchor, knee, self.foot], w)

        for k in (-1, 0, 1):
            toe_dir = rot(dn, k * 0.55 + 0.08 * math.sin(t * 3 + self.joint))
            toe = self.foot + toe_dir * 24
            hook = toe + rot(toe_dir, 0.9 * self.side) * 11
            pygame.draw.line(surf, col, self.foot, toe, max(1, w - 1))
            pygame.draw.line(surf, col, toe, hook, max(1, w - 1))

        pygame.draw.circle(surf, col, knee, w + 2)


# legs run from tail toward head, alternating left and right
joints = list(range(6, N - 12, 6))[::-1]
legs = []
for j in joints:
    legs.append(Leg(j, 1, 0.0))
    legs.append(Leg(j, -1, 0.0))
count = len(legs)
for idx, leg in enumerate(legs):
    leg.offset = idx / count

name_surf = name_font.render(NAME_TEXT, True, NAME_INK)


def draw_shadows(surf):
    for i in range(0, N, 2):
        pygame.draw.circle(surf, SHADOW, pts[i] + Vector2(6, 8), int(body_width(i) * 1.2))
    for leg in legs:
        if not leg.stepping:
            pygame.draw.circle(surf, SHADOW, leg.foot + Vector2(5, 7), 11)


def draw_head(surf, col, w, main, t, rage_amt):
    head = pts[0]
    fwd = safe_norm(pts[0] - pts[1])
    side = Vector2(-fwd.y, fwd.x)
    k = HEAD_SCALE
    skull = head + fwd * 6 * k
    radius = int(34 * k)

    if not main:
        pygame.draw.circle(surf, col, skull, radius, w)
        return

    open_amt = 0.25 + 0.35 * (math.sin(t * 1.6) + 1) / 2 + 0.35 * rage_amt

    # round skull
    pygame.draw.circle(surf, BONE, skull, radius)
    pygame.draw.circle(surf, BAND, skull, radius, 2)

    # angry brow ridges over the eyes
    for s in (-1, 1):
        pygame.draw.line(surf, BAND, skull + fwd * 4 * k + side * s * 6 * k,
                         skull + fwd * 18 * k + side * s * 22 * k, 3)

    # green eyes with dark slit pupils
    for s in (-1, 1):
        eye = skull + fwd * 6 * k + side * s * 14 * k
        pygame.draw.circle(surf, SOCKET, eye, int(7 * k))
        glow = (4.5 + rage_amt * 1.5 + 0.5 * math.sin(t * 2 + s)) * k
        pygame.draw.circle(surf, EYE_GREEN, eye, max(2, int(glow)))
        pygame.draw.line(surf, SOCKET, eye - fwd * glow * 0.8, eye + fwd * glow * 0.8, 2)

    # snout bridge from the skull
    pygame.draw.line(surf, BONE, skull + fwd * 20 * k, head + fwd * 62 * k, w)

    # upper and lower jaws, lower jaw opening wider when angry
    for s in (-1, 1):
        pygame.draw.line(surf, BONE, skull + side * s * 16 * k + fwd * 14 * k,
                         head + fwd * 64 * k + side * s * 4 * k, w)
        hinge = skull + side * s * 18 * k - fwd * 2 * k
        jaw_tip = head + fwd * 62 * k + side * s * (6 + open_amt * 18) * k
        pygame.draw.line(surf, BONE, hinge, jaw_tip, w)

    # teeth along the jaws
    for s in (-1, 1):
        for n_ in range(4):
            base = head + fwd * (38 + n_ * 7) * k + side * s * (12 - n_ * 1.5) * k
            tip_t = base - side * s * 6 * k + fwd * 2 * k
            pygame.draw.line(surf, BONE, base, tip_t, 2)

    # long curved fangs
    for s in (-1, 1):
        base = head + fwd * 46 * k + side * s * 10 * k
        mid = base + fwd * 9 * k - side * s * 2 * k
        tip_f = mid + fwd * 12 * k - side * s * 6 * k
        pygame.draw.lines(surf, BONE, False, [base, mid, tip_f], 2)

    # forked venom-green tongue that flicks out now and then
    if (t * 0.9) % 3.0 < 0.6:
        base = head + fwd * 74 * k
        mid = base + fwd * (16 + 8 * rage_amt) * k
        pygame.draw.line(surf, VENOM, base, mid, 2)
        pygame.draw.line(surf, VENOM, mid, mid + fwd * 8 * k + side * 4 * k, 2)
        pygame.draw.line(surf, VENOM, mid, mid + fwd * 8 * k - side * 4 * k, 2)

    # "Aziza" centred on the skull, turned to follow the head
    theta = math.atan2(fwd.y, fwd.x)
    if math.cos(theta) < 0:
        theta += math.pi
    rotated = pygame.transform.rotate(name_surf, -math.degrees(theta))
    surf.blit(rotated, rotated.get_rect(center=(int(skull.x), int(skull.y))))


def draw_creature(surf, col, w, main, t, rage_amt):
    left, right = [], []
    for i in range(N):
        p = pts[i]
        n = normals[i]
        tg = tangents[i]
        bw = body_width(i) * (1 + 0.04 * math.sin(t * 2 - i * 0.2))
        p1, p2 = p + n * bw, p - n * bw
        left.append(p1)
        right.append(p2)

        if main:
            if 6 < i < N - 4 and i % 7 < 3:
                pygame.draw.line(surf, BAND, p1, p2, max(2, int(bw * 0.7)))

            if i % 3 == 0 and 6 <= i < N - 6:
                pygame.draw.lines(surf, BONE_DARK, False, [p, p1, p1 - tg * 22], 2)
                pygame.draw.lines(surf, BONE_DARK, False, [p, p2, p2 - tg * 22], 2)

        if i > 4 and i % 4 == 0 and i < N - 6:
            flick = 0.92 + 0.08 * math.sin(t * 3 + i)
            height = (14 + 22 * (1 - i / N) + 12 * rage_amt) * flick
            for sign in (1, -1):
                base = p + n * sign * bw * 0.6
                tip = base + n * sign * height - tg * (10 + 3 * rage_amt)
                pygame.draw.line(surf, col, base, tip, max(1, int(w)))

    pygame.draw.lines(surf, col, False, left, w)
    pygame.draw.lines(surf, col, False, right, w)
    pygame.draw.lines(surf, col, False, pts, w)

    for leg in legs:
        leg.draw(surf, col, w, t)

    draw_head(surf, col, w, main, t, rage_amt)


running = True
while running:
    for e in pygame.event.get():
        if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
            running = False

    dt = min(clock.get_time() / 1000, 0.05)
    t += dt

    mouse = Vector2(pygame.mouse.get_pos())
    to_mouse = mouse - spine[0]
    dist = to_mouse.length()

    target_rage = max(0.0, min(1.0, 1 - dist / 320))
    rage += (target_rage - rage) * 0.03

    desired_speed = min(MAX_SPEED * (1 + 0.5 * rage), dist * 0.1)
    desired = safe_norm(to_mouse) * desired_speed if dist > 4 else Vector2(0, 0)
    velocity += (desired - velocity) * ACCEL
    spine[0] += velocity

    for i in range(1, N):
        d = spine[i] - spine[i - 1]
        if d.length() == 0:
            d = Vector2(-1, 0)
        spine[i] = spine[i - 1] + d.normalize() * SEG

    for p in spine:
        p.x = min(max(p.x, PAD), W - PAD)
        p.y = min(max(p.y, PAD), H - PAD)

    wave_phase += dt * WAVE_SPEED * (1 + 0.3 * rage)

    for i in range(N):
        a = spine[i - 1] if i > 0 else spine[0] + (spine[0] - spine[1])
        b = spine[i + 1] if i < N - 1 else spine[i]
        tg = safe_norm(a - b)
        tangents[i] = tg
        normals[i] = Vector2(-tg.y, tg.x)
        amp = WAVE_AMP * min(1.0, i / 12) * (1 + 0.3 * rage)
        wave = math.sin(wave_phase - i * 0.28) * amp
        pts[i] = spine[i] + normals[i] * wave

    speed_px_s = velocity.length() * 60
    gait_rate = min(MAX_GAIT, speed_px_s / STRIDE_PX)
    prev_gait = gait_phase
    gait_phase += gait_rate * dt
    for leg in legs:
        crossed = math.floor(gait_phase - leg.offset) > math.floor(prev_gait - leg.offset)
        if crossed and gait_rate > 0.05 and not leg.stepping:
            leg.start_step(velocity)
        if not leg.stepping and leg.foot.distance_to(leg.ideal(velocity)) > (LEG_L1 + LEG_L2) * 0.8:
            leg.start_step(velocity)

    for leg in legs:
        leg.update(dt)

    if random.random() < 0.1 + 0.3 * rage:
        idx = random.randrange(N)
        start = pts[idx] + Vector2(random.uniform(-30, 30), random.uniform(-30, 30))
        particles.append([start, Vector2(random.uniform(-0.5, 0.5), random.uniform(-1, 0)),
                          random.randint(40, 90)])
    for pa in particles:
        pa[0] += pa[1]
        pa[1] *= 0.98
        pa[2] -= 1
    particles = [pa for pa in particles if pa[2] > 0]

    canvas.fill(BG)
    draw_shadows(canvas)
    for pa in particles:
        pygame.draw.circle(canvas, BONE_DARK, (int(pa[0].x), int(pa[0].y)), 2)

    draw_creature(canvas, HALO, 8, False, t, rage)
    draw_creature(canvas, BONE, int(3 + rage * 2), True, t, rage)

    pygame.draw.circle(canvas, VENOM, mouse, 3)

    shake = Vector2(math.sin(t * 23), math.cos(t * 19)) * (rage * rage * 3)
    screen.fill(BG)
    screen.blit(canvas, (int(shake.x), int(shake.y)))

    hint = font.render("ESC to quit", True, BONE_DARK)
    screen.blit(hint, (16, H - 34))

    pygame.display.flip()
    clock.tick(60)

pygame.quit()