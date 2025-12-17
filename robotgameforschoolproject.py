import pygame
import random
import sys
import time

# Optional sound generation: try to import numpy to synthesize simple tones.
# If numpy isn't available the game will still run but without synthesized sounds.
try:
    import numpy as np
    NUMPY_AVAILABLE = True
except Exception:
    NUMPY_AVAILABLE = False

pygame.init()
pygame.font.init()
try:
    pygame.mixer.init(frequency=44100, size=-16, channels=2)
except Exception:
    pass

# ---------------------------- SETTINGS ----------------------------
SCREEN_WIDTH = 1500
SCREEN_HEIGHT = 1000
FPS = 60

# Colors
WHITE = (255, 255, 255)
GRAY = (100, 100, 100)
ORANGE = (255, 165, 0)
BLUE = (0, 0, 255)
RED = (200, 0, 0)
BLACK = (0, 0, 0)
YELLOW = (255, 255, 0)
GOLD = (220, 190, 60)
PURPLE = (130, 40, 160)
GREEN = (60, 220, 120)
DOOM_DARK = (30, 10, 18)
DOOM_CRIMSON = (140, 10, 40)

# Fonts
UI_FONT = pygame.font.SysFont("Arial", 36, True)
BIG_FONT = pygame.font.SysFont("Arial", 72, True)

# ---------------------------- RHYTHM MODE (HARD) ----------------------------
GAME_MODE = "Rhythm of Life (Character Collision, Fast Physics)"
HIT_ZONE_Y = SCREEN_HEIGHT - 150


# Life bar (0.0 - 1.0)
life_energy = 1.0
LIFE_DRAIN_RATE = 0.0570            # faster drain (per second)
LIFE_RESTORE_ON_LIFE_NOTE = 0.14  # +14% on collision
LIFE_DAMAGE_ON_MALICE_HIT = 0.08  # -8% on collision
LIFE_MISS_PENALTY = 0.06          # missing a Life note reduces this much

# Note spawn
NOTE_SPAWN_INTERVAL = 0.45        # average seconds between notes
NOTE_SPEED_RANGE = (240, 460)     # falling speed
LIFE_NOTE_CHANCE = 0.50
DOOM_CHANCE = 0.10                # chance a spawned note is Doom

# Visual feedback durations (seconds)
FLASH_DURATION = 0.22

# ---------------------------- PLAYER PHYSICS (fast & snappy) ----------------------------
PLAYER_RADIUS = 36
PLAYER_MAX_SPEED = 850.0       # fast top speed
PLAYER_ACCEL = 4200.0          # acceleration (pixels / s^2)
PLAYER_DRAG = 8.0              # linear drag coefficient
PLAYER_DASH_MULT = 1.8         # dash multiplies max speed
DASH_TIME = 0.18               # seconds
DASH_COOLDOWN = 0.9            # seconds between dash uses

# ---------------------------- BACKGROUND & UTILS ----------------------------
def draw_city_background(surface):
    surface.fill((10, 10, 25))  # night sky
    # layered buildings (parallax-like simple)
    for i in range(28):
        x = i * 60 + random.randint(-18, 18)
        w = 52
        h = random.randint(180, 520)
        y = SCREEN_HEIGHT - h
        shade = 28 + (i % 3) * 8
        pygame.draw.rect(surface, (shade, shade, shade+10), (x, y, w, h))
    # windows scatter
    for i in range(160):
        if random.random() < 0.06:
            x = random.randint(0, SCREEN_WIDTH)
            y = random.randint(SCREEN_HEIGHT - 520, SCREEN_HEIGHT - 50)
            pygame.draw.rect(surface, (255, 215, 120), (x, y, 4, 6))

def clamp(v, a, b):
    return max(a, min(b, v))

# Sound helpers
def make_tone(freq=440, duration=0.12, volume=0.2):
    if not NUMPY_AVAILABLE:
        return None
    sample_rate = 44100
    t = np.linspace(0, duration, int(sample_rate * duration), False)
    wave = 0.5 * np.sin(2 * np.pi * freq * t)
    stereo = np.column_stack((wave, wave))
    audio = np.int16(stereo * (2**15 - 1) * volume)
    try:
        sound = pygame.sndarray.make_sound(audio)
        return sound
    except Exception:
        return None

SOUND_LIFE = make_tone(880, 0.12, 0.18)
SOUND_MALICE = make_tone(300, 0.12, 0.18)
SOUND_MISS = make_tone(320, 0.08, 0.12)
SOUND_DOOM = make_tone(120, 0.20, 0.28)

# ---------------------------- CLASSES ----------------------------
class Player:
    def __init__(self):
        self.radius = PLAYER_RADIUS
        self.pos = pygame.Vector2(SCREEN_WIDTH//2, SCREEN_HEIGHT - 120)
        self.vel = pygame.Vector2(0, 0)
        self.speed = PLAYER_MAX_SPEED
        self.dashing = False
        self.dash_timer = 0.0
        self.dash_cooldown = 0.0
        
        

    def update(self, dt, keys):
        # Input acceleration left/right
        accel = pygame.Vector2(0, 0)
        left = keys[pygame.K_a] or keys[pygame.K_LEFT]
        right = keys[pygame.K_d] or keys[pygame.K_RIGHT]
        if left and not right:
            accel.x = -PLAYER_ACCEL
        elif right and not left:
            accel.x = PLAYER_ACCEL
        else:
            accel.x = 0

        up = keys[pygame.K_w] or keys[pygame.K_UP]
        down = keys[pygame.K_s] or keys[pygame.K_DOWN]
        if up and not down:
            accel.y = -PLAYER_ACCEL
        elif down and not up:
            accel.y = PLAYER_ACCEL
        else:
            accel.y = 0

        # Dash (Shift) - short speed burst with cooldown
        if (keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]) and self.dash_cooldown <= 0 and (left or right):
            self.dashing = True
            self.dash_timer = DASH_TIME
            self.dash_cooldown = DASH_COOLDOWN
            # boost velocity in current direction
            direction = -1 if left else 1
            self.vel.x += direction * self.speed * 0.8

        # Apply dash state
        if self.dashing:
            self.dash_timer -= dt
            if self.dash_timer <= 0:
                self.dashing = False

        # Basic physics integration
        # Velocity change by accel
        self.vel += accel * dt

        # Apply drag: F_drag = -k * v
        drag_factor = 1.0 - min(1.0, PLAYER_DRAG * dt)
        self.vel *= drag_factor

        # Clamp speed (account for dash multipliers)
        current_max = self.speed * (PLAYER_DASH_MULT if self.dashing else 1.0)
        if self.vel.length() > current_max:
            self.vel = self.vel.normalize() * current_max

        # Update position
        self.pos += self.vel * dt

        # Keep inside screen horizontally and vertically
        self.pos.x = clamp(self.pos.x, self.radius, SCREEN_WIDTH - self.radius)
        self.pos.y = clamp(self.pos.y, self.radius, SCREEN_HEIGHT - self.radius)

        # Reduce dash cooldown
        if self.dash_cooldown > 0:
            self.dash_cooldown -= dt

    def draw(self, surface):
        # Body
        color = (245, 245, 255)
        pygame.draw.circle(surface, color, (int(self.pos.x), int(self.pos.y)), self.radius)
        # soft ring
        pygame.draw.circle(surface, (200,200,200), (int(self.pos.x), int(self.pos.y)), self.radius, 3)
        # small velocity indicator
        vel_bar = int(clamp(self.vel.x / (self.speed * 1.5) * 30, -30, 30))
        pygame.draw.line(surface, ORANGE, (self.pos.x, self.pos.y + self.radius + 8),
                         (self.pos.x + vel_bar, self.pos.y + self.radius + 8), 4)

class Note:
    def __init__(self, note_type="life"):
        self.type = note_type   # "life", "malice", "doom"
        self.radius = random.randint(24, 40)
        self.pos = pygame.Vector2(random.randint(self.radius, SCREEN_WIDTH - self.radius), -self.radius - random.randint(0,100))
        self.speed = random.uniform(NOTE_SPEED_RANGE[0], NOTE_SPEED_RANGE[1])
        self.hit = False
        self.spawn_time = time.time()

    def update(self, dt):
        self.pos.y += self.speed * dt

    def draw(self, surface):
        if self.type == "life":
            color = GOLD
            outline = GREEN
        elif self.type == "malice":
            color = PURPLE
            outline = RED
        else:
            color = DOOM_DARK
            outline = DOOM_CRIMSON

        # Outer glow ring for life notes
        if self.type == "life":
            glow_surf = pygame.Surface((self.radius*3, self.radius*3), pygame.SRCALPHA)
            pygame.draw.circle(glow_surf, (220,200,80,40), (self.radius*3//2, self.radius*3//2), self.radius+10)
            surface.blit(glow_surf, (self.pos.x - glow_surf.get_width()//2, self.pos.y - glow_surf.get_height()//2))

        pygame.draw.circle(surface, color, (int(self.pos.x), int(self.pos.y)), self.radius)
        pygame.draw.circle(surface, outline, (int(self.pos.x), int(self.pos.y)), self.radius, 4)

    def off_screen(self):
        return self.pos.y > SCREEN_HEIGHT + self.radius

class Star:
    def __init__(self):
        self.pos = pygame.Vector2(random.randint(0, SCREEN_WIDTH), random.randint(0, SCREEN_HEIGHT))
        self.speed = random.uniform(20, 120)
        self.size = random.randint(1, 3)
    def update(self, dt):
        self.pos.y += self.speed * dt
        if self.pos.y > SCREEN_HEIGHT:
            self.pos.y = 0
            self.pos.x = random.randint(0, SCREEN_WIDTH)
    def draw(self, surface):
        pygame.draw.circle(surface, YELLOW, (int(self.pos.x), int(self.pos.y)), self.size)

# ---------------------------- GAME INITIALIZATION ----------------------------
screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
pygame.display.set_caption("Rhythm of Life - Character Collision (Fast Physics)")
clock = pygame.time.Clock()

player = Player()
notes = []
note_spawn_timer = 0.0
stars = [Star() for _ in range(140)]

lives = 3
score = 0

#global life_energy
life_energy = 1.0
flash_color = None
flash_timer = 0.0
start_time = time.time()
game_over = False
survival_time = 0.0

# ---------------------------- HELPERS ----------------------------
def spawn_note():
    r = random.random()
    if r < DOOM_CHANCE:
        t = "doom"
    else:
        t = "life" if random.random() < LIFE_NOTE_CHANCE else "malice"
    notes.append(Note(note_type=t))

def draw_life_bar(surface, x, y, w, h, life_fraction):
    pygame.draw.rect(surface, (40,40,40), (x, y, w, h), border_radius=8)
    fill_w = int(w * clamp(life_fraction, 0.0, 1.0))
    if life_fraction > 0.6:
        fill_color = GREEN
    elif life_fraction > 0.25:
        fill_color = GOLD
    else:
        fill_color = RED
    pygame.draw.rect(surface, fill_color, (x+3, y+3, max(fill_w-6, 0), h-6), border_radius=8)
    label = UI_FONT.render("Life Energy", True, WHITE)
    perc = UI_FONT.render(f"{int(life_fraction*100)}%", True, WHITE)
    surface.blit(label, (x, y - 36))
    surface.blit(perc, (x + w - perc.get_width() - 6, y + (h - perc.get_height())//2))
    pygame.draw.rect(surface, (120,120,120), (x, y, w, h), 2, border_radius=8)

def apply_note_collision(note):
    global life_energy, flash_timer, flash_color, score
    if note.type == "life":
        life_energy = clamp(life_energy + LIFE_RESTORE_ON_LIFE_NOTE, 0.0, 1.0)
        flash_color = (30, 220, 100, 140)
        flash_timer = FLASH_DURATION
        if SOUND_LIFE:
            try: SOUND_LIFE.play()
            except Exception: pass
        score += 200
    elif note.type == "malice":
        life_energy = clamp(life_energy - LIFE_DAMAGE_ON_MALICE_HIT, 0.0, 1.0)
        flash_color = (220, 40, 40, 160)
        flash_timer = FLASH_DURATION
        if SOUND_MALICE:
            try: SOUND_MALICE.play()
            except Exception: pass
        score = max(0, score - 80)
    else:  # doom
        life_energy = clamp(life_energy * 0.5, 0.0, 1.0)
        flash_color = (140, 10, 40, 220)
        flash_timer = FLASH_DURATION * 1.5
        if SOUND_DOOM:
            try: SOUND_DOOM.play()
            except Exception: pass
        score = max(0, score - 400)

# ---------------------------- GAME LOOP ----------------------------
running = True
while running:
    dt = clock.tick(FPS) / 1000.0

    # --- EVENTS ---
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                running = False
            if event.key == pygame.K_r and game_over:
                # restart everything
                notes.clear()
                life_energy = 1.0
                score = 0
                start_time = time.time()
                game_over = False
                flash_color = None
                flash_timer = 0.0
                player.pos = pygame.Vector2(SCREEN_WIDTH//2, SCREEN_HEIGHT - 120)
                player.vel = pygame.Vector2(0, 0)
                player.dash_cooldown = 0.0

    keys = pygame.key.get_pressed()

    # --- PLAYER UPDATE (physics-based) ---
    player.update(dt, keys)

    # --- SPAWNING ---
    note_spawn_timer += dt
    if note_spawn_timer >= NOTE_SPAWN_INTERVAL * (0.60 + random.random() * 0.8):
        note_spawn_timer = 0.0
        spawn_note()

    # --- UPDATE NOTES & STARS ---
    for note in notes:
        note.update(dt)
    for star in stars:
        star.update(dt)

    # --- COLLISION: player circle with notes ---
    for note in notes[:]:
        dist = (player.pos - note.pos).length()
        if dist <= (player.radius + note.radius):
            # collision!
            apply_note_collision(note)
            try:
                notes.remove(note)
            except ValueError:
                pass

    # --- OFF-SCREEN NOTES & MISS PENALTIES ---
    remaining = []
    for note in notes:
        if note.off_screen():
            if note.type == "life":
                life_energy = clamp(life_energy - LIFE_MISS_PENALTY, 0.0, 1.0)
                flash_color = (200, 70, 70, 140)
                flash_timer = FLASH_DURATION
                if SOUND_MISS:
                    try: SOUND_MISS.play()
                    except Exception: pass
            # malice/doom notes falling off are ok (player avoided them)
            continue
        remaining.append(note)
    notes = remaining

    # --- DRAIN LIFE OVER TIME ---
    if not game_over:
        life_energy = clamp(life_energy - LIFE_DRAIN_RATE * dt, 0.0, 1.0)

    # --- FLASH TIMER UPDATE ---
    if flash_timer > 0:
        flash_timer -= dt
        if flash_timer <= 0:
            flash_color = None

    # --- CHECK GAME OVER ---
    if life_energy <= 0 and not game_over:
        game_over = True
        survival_time = time.time() - start_time

    # --- DRAW ---
    draw_city_background(screen)
    for star in stars:
        star.draw(screen)

    # Hit zone indicator (visual only)
   # pygame.draw.line(screen, (255,255,255), (0, HIT_ZONE_Y), (SCREEN_WIDTH, HIT_ZONE_Y), 2)
    #hz_label = UI_FONT.render("HIT ZONE (touch notes) — move to collect life, dodge malice & doom", True, (200,200,200))
   # screen.blit(hz_label, (SCREEN_WIDTH//2 - hz_label.get_width()//2, HIT_ZONE_Y + 10))

    # Draw notes
    for note in notes:
        note.draw(screen)

    # Draw player
    player.draw(screen)

    # Life bar
    bar_w = 520
    bar_h = 44
    bar_x = SCREEN_WIDTH//2 - bar_w//2
    bar_y = 36
    draw_life_bar(screen, bar_x, bar_y, bar_w, bar_h, life_energy)

    # UI: mode, score, time
    mode_surf = UI_FONT.render(GAME_MODE, True, WHITE)
    screen.blit(mode_surf, (18, 18))
    score_surf = UI_FONT.render(f"SCORE: {score}", True, WHITE)
    screen.blit(score_surf, (18, 64))
    time_surf = UI_FONT.render(f"TIME: {int(time.time() - start_time)}s", True, WHITE)
    screen.blit(time_surf, (SCREEN_WIDTH - 260, 18))

    # Legends
    life_legend = UI_FONT.render("Life Note (touch) → +Life", True, GREEN)
    malice_legend = UI_FONT.render("Malice Note (touch) → -Life", True, RED)
    doom_legend = UI_FONT.render("Doom Note (touch) → Halves your Life", True, DOOM_CRIMSON)
    screen.blit(life_legend, (18, SCREEN_HEIGHT - 170))
    screen.blit(malice_legend, (18, SCREEN_HEIGHT - 125))
    screen.blit(doom_legend, (18, SCREEN_HEIGHT - 80))

    # Flash overlay
    if flash_color and flash_timer > 0:
        s = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        r,g,b,a = flash_color
        alpha = int(255 * (flash_timer / FLASH_DURATION))
        s.fill((r, g, b, clamp(alpha, 0, 220)))
        screen.blit(s, (0,0))

    pygame.display.flip()

    # --- GAME OVER SCREEN (blocking until restart/quit) ---
    if game_over:
        game_over_running = True
        while game_over_running:
            for evt in pygame.event.get():
                if evt.type == pygame.QUIT:
                    game_over_running = False
                    running = False
                if evt.type == pygame.KEYDOWN:
                    if evt.key == pygame.K_ESCAPE:
                        game_over_running = False
                        running = False
                    if evt.key == pygame.K_r:
                        notes.clear()
                        life_energy = 1.0
                        score = 0
                        start_time = time.time()
                        game_over = False
                        flash_color = None
                        flash_timer = 0.0
                        player.pos = pygame.Vector2(SCREEN_WIDTH//2, SCREEN_HEIGHT - 120)
                        player.vel = pygame.Vector2(0, 0)
                        player.dash_cooldown = 0.0
                        game_over_running = False
                        break

            screen.fill((8, 8, 12))
            go_text = BIG_FONT.render("GAME OVER", True, RED)
            go_sub = UI_FONT.render(f"You survived {int(survival_time)} seconds", True, WHITE)
            go_instr = UI_FONT.render("Press R to Restart or ESC to Quit", True, (200,200,200))
            screen.blit(go_text, (SCREEN_WIDTH//2 - go_text.get_width()//2, SCREEN_HEIGHT//2 - 120))
            screen.blit(go_sub, (SCREEN_WIDTH//2 - go_sub.get_width()//2, SCREEN_HEIGHT//2 - 20))
            screen.blit(go_instr, (SCREEN_WIDTH//2 - go_instr.get_width()//2, SCREEN_HEIGHT//2 + 50))
            pygame.display.flip()
            clock.tick(30)

pygame.quit()
sys.exit()
