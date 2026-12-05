
from kivy.config import Config

# Вертикальная ориентация
Config.set("graphics", "orientation", "portrait")
Config.set("graphics", "fullscreen", "auto")

import os
import math
import time
import wave
import struct
import tempfile

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.core.audio import SoundLoader
from kivy.uix.widget import Widget
from kivy.graphics import Color, Ellipse
from kivy.metrics import dp


Window.clearcolor = (0, 0, 0, 1)


# Генерация приятного электронного звука
def create_sound(path, frequency):
    rate = 22050
    duration = 0.19
    frames = []

    for i in range(int(rate * duration)):
        t = i / rate

        envelope = math.exp(-t * 19)
        envelope *= min(1, t / 0.004)

        sample = (
            math.sin(2 * math.pi * frequency * t)
            + 0.22 * math.sin(2 * math.pi * frequency * 2 * t)
        )

        sample *= envelope * 0.24

        frames.append(
            struct.pack("<h", int(sample * 32767))
        )

    with wave.open(path, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(b"".join(frames))


class DotField(Widget):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.particles = []
        self.touch_points = {}

        self.sounds = []
        self.sound_index = 0
        self.last_sound_time = 0

        self.repel_radius = dp(300)

        # Цветовая палитра
        self.colors = [
            (1.00, 0.25, 0.35, 1),
            (1.00, 0.56, 0.22, 1),
            (1.00, 0.85, 0.28, 1),
            (0.32, 0.95, 0.53, 1),
            (0.20, 0.78, 1.00, 1),
            (0.43, 0.53, 1.00, 1),
            (0.76, 0.43, 1.00, 1),
            (1.00, 0.42, 0.76, 1),
        ]

        self.load_sounds()

        self.bind(size=self.rebuild_grid)

        Clock.schedule_once(self.rebuild_grid, 0)
        Clock.schedule_interval(self.update, 1 / 60)

    # Создание звуков
    def load_sounds(self):
        frequencies = [523, 659, 784, 880, 698]

        for i, freq in enumerate(frequencies):
            try:
                path = os.path.join(
                    tempfile.gettempdir(),
                    f"dot_sound_{i}.wav"
                )

                create_sound(path, freq)

                sound = SoundLoader.load(path)

                if sound:
                    sound.volume = 0.28
                    self.sounds.append(sound)

            except Exception as e:
                print("Ошибка звука:", e)

    # Проигрывание звука
    def play_sound(self):
        now = time.monotonic()

        if now - self.last_sound_time < 0.12:
            return False

        self.last_sound_time = now

        if self.sounds:
            sound = self.sounds[
                self.sound_index % len(self.sounds)
            ]

            self.sound_index += 1
            sound.play()

        return True

    # Построение ровной сетки
    def rebuild_grid(self, *args):
        if self.width < 10 or self.height < 10:
            return

        self.canvas.clear()
        self.particles.clear()
        self.touch_points.clear()

        cols = max(6, min(12, int(self.width / dp(40))))

        step_x = self.width / (cols + 1)

        rows = max(1, round(self.height / step_x))
        step_y = self.height / (rows + 1)

        # Все кружочки одинакового размера
        radius = min(step_x, step_y) * 0.35

        with self.canvas:
            for row in range(rows):
                for col in range(cols):

                    x = (col + 1) * step_x
                    y = (row + 1) * step_y

                    color = self.colors[
                        (col + row * 2) % len(self.colors)
                    ]

                    Color(*color)

                    circle = Ellipse(
                        pos=(x - radius, y - radius),
                        size=(radius * 2, radius * 2)
                    )

                    self.particles.append({
                        "x": x,
                        "y": y,

                        "home_x": x,
                        "home_y": y,

                        "vx": 0.0,
                        "vy": 0.0,

                        "circle": circle,
                    })

    # Касание экрана
    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return super().on_touch_down(touch)

        x, y = self.to_widget(*touch.pos)

        self.touch_points[touch.uid] = [
            x, y, x, y
        ]

        touch.grab(self)

        self.play_sound()

        return True

    # Проведение пальцем
    def on_touch_move(self, touch):
        if touch.uid in self.touch_points:

            x, y = self.to_widget(*touch.pos)

            data = self.touch_points[touch.uid]

            last_sound_x = data[2]
            last_sound_y = data[3]

            distance = math.hypot(
                x - last_sound_x,
                y - last_sound_y
            )

            if distance > dp(32):
                if self.play_sound():
                    data[2] = x
                    data[3] = y

            data[0] = x
            data[1] = y

            return True

        return super().on_touch_move(touch)

    # Отпускание пальца
    def on_touch_up(self, touch):
        if touch.uid in self.touch_points:
            del self.touch_points[touch.uid]

            if touch.grab_current is self:
                touch.ungrab(self)

            return True

        return super().on_touch_up(touch)

    # Физика кружочков
    def update(self, dt):
        dt = min(dt, 1 / 30)

        radius = self.repel_radius
        radius_sq = radius * radius

        for index, p in enumerate(self.particles):

            # Возвращающая сила — тянет к исходной позиции
            ax = (p["home_x"] - p["x"]) * 19
            ay = (p["home_y"] - p["y"]) * 19

            # Отталкивание от каждого пальца
            for data in self.touch_points.values():

                tx, ty = data[0], data[1]

                dx = p["x"] - tx
                dy = p["y"] - ty

                dist_sq = dx * dx + dy * dy

                if dist_sq < radius_sq:

                    dist = math.sqrt(dist_sq)

                    if dist < 1:
                        angle = index * 2.399
                        dx = math.cos(angle)
                        dy = math.sin(angle)
                        dist = 1

                    # Чем ближе палец, тем сильнее отталкивание
                    power = 1 - dist / radius
                    force = 6500 * power * power

                    ax += dx / dist * force
                    ay += dy / dist * force

            # Движение
            p["vx"] += ax * dt
            p["vy"] += ay * dt

            # Плавное затухание скорости
            damping = max(0, 1 - 5.2 * dt)

            p["vx"] *= damping
            p["vy"] *= damping

            # Ограничение максимальной скорости
            speed = math.hypot(p["vx"], p["vy"])

            if speed > 1450:
                scale = 1450 / speed
                p["vx"] *= scale
                p["vy"] *= scale

            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt

            # Обновление положения кружочка
            r = p["circle"].size[0] / 2

            p["circle"].pos = (
                p["x"] - r,
                p["y"] - r
            )


class DotApp(App):

    def build(self):
        self.title = "Color Dots"
        return DotField()


if __name__ == "__main__":
    DotApp().run()
