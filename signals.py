from dataclasses import dataclass

import pygame as pg

import config

LAMPS = ("yellow", "green", "yellow", "red")
LIT_LAMPS = {"red": (3,), "green": (1,), "yellow": (2,), "double_yellow": (0, 2)}
BEAM_SLICES = 28


@dataclass
class Signal:
    id: int
    track_id: int
    distance: float
    direction: int
    stop: bool = False


def signal_pose(camera, track, signal):
    distance = min(max(signal.distance, 0.0), track.length)
    point = track.geometry.point_at_distance(distance)
    travel = track.geometry.tangent_at_distance(distance) * signal.direction
    left = pg.Vector2(travel.y, -travel.x)
    offset = track.outer_width * camera.zoom / 2 + config.SIGNAL_OFFSET_PX
    return camera.world_to_screen(point) + left * offset, -travel


def draw_round_box(layer, color, center, facing, up, half_width, half_length, radius):
    for width, length in (
        (half_width, half_length - radius),
        (half_width - radius, half_length),
    ):
        corners = [
            center + facing * sx * width + up * sy * length
            for sx, sy in ((1, 1), (1, -1), (-1, -1), (-1, 1))
        ]
        pg.draw.polygon(layer, color, corners)
    for sx in (1, -1):
        for sy in (1, -1):
            corner = (
                center
                + facing * sx * (half_width - radius)
                + up * sy * (half_length - radius)
            )
            pg.draw.circle(layer, color, corner, radius)


def draw_beam(layer, origin, facing, color):
    beam = pg.Surface(layer.get_size(), pg.SRCALPHA)
    side = pg.Vector2(-facing.y, facing.x)
    tint = pg.Color(color)
    length = config.SIGNAL_RAY_LENGTH_PX
    start_half = config.SIGNAL_LAMP_RADIUS_PX
    end_half = start_half * 3.4
    for i in range(BEAM_SLICES):
        near, far = i / BEAM_SLICES, (i + 1) / BEAM_SLICES
        half_near = start_half + (end_half - start_half) * near
        half_far = start_half + (end_half - start_half) * far
        strength = int(config.SIGNAL_BEAM_ALPHA * (1 - near) ** 1.4)
        pg.draw.polygon(
            beam,
            (tint.r, tint.g, tint.b, strength),
            [
                origin + facing * length * near + side * half_near,
                origin + facing * length * far + side * half_far,
                origin + facing * length * far - side * half_far,
                origin + facing * length * near - side * half_near,
            ],
        )
    layer.blit(beam, (0, 0))


def draw_lamp(layer, center, lamp, lit):
    ring = pg.Color(config.SIGNAL_LAMP_COLORS[lamp]["ring"])
    core = pg.Color(config.SIGNAL_LAMP_COLORS[lamp]["core"])
    radius = config.SIGNAL_LAMP_RADIUS_PX
    if lit:
        halo = pg.Surface(layer.get_size(), pg.SRCALPHA)
        tint = pg.Color(config.SIGNAL_BEAM_COLORS[lamp])
        for extra, strength in ((6, 35), (4, 65), (2, 110)):
            pg.draw.circle(halo, (*tint[:3], strength), center, radius + extra)
        layer.blit(halo, (0, 0))
    if not lit:
        body = pg.Color(config.SIGNAL_BODY_COLOR)
        ring = body.lerp(ring, 0.4).lerp((0, 0, 0), 0.2)
        core = body.lerp(ring, 0.15).lerp((0, 0, 0), 0.25)
    pg.draw.circle(layer, ring, center, radius)
    pg.draw.circle(layer, core, center, max(2, radius - 2))


def draw_signal(screen, camera, track, signal, aspect, selected=False, alpha=255):
    base, facing = signal_pose(camera, track, signal)
    reach = config.SIGNAL_RAY_LENGTH_PX + config.SIGNAL_LAMP_SPACING_PX * 4
    width, height = screen.get_size()
    if not (-reach < base.x < width + reach and -reach < base.y < height + reach):
        return
    side = 2 * reach
    layer = pg.Surface((side, side), pg.SRCALPHA)
    center = pg.Vector2(side / 2, side / 2)
    up = pg.Vector2(-facing.y, facing.x)
    spacing = config.SIGNAL_LAMP_SPACING_PX
    lit = LIT_LAMPS[aspect]
    lamp_centers = [center + up * (1.5 - i) * spacing for i in range(4)]

    half_width = config.SIGNAL_BOX_WIDTH_PX / 2
    half_length = spacing * 2 + 3
    outline = config.TRACK_SELECTED_COLOR if selected else config.SIGNAL_OUTLINE_COLOR
    draw_round_box(
        layer, outline, center, facing, up, half_width + 3, half_length + 3, 7
    )
    draw_round_box(
        layer, config.SIGNAL_BODY_COLOR, center, facing, up, half_width, half_length, 5
    )
    for index in lit:
        draw_beam(
            layer, lamp_centers[index], facing, config.SIGNAL_BEAM_COLORS[LAMPS[index]]
        )
    for index, lamp in enumerate(LAMPS):
        draw_lamp(layer, lamp_centers[index], lamp, index in lit)

    if alpha < 255:
        layer.set_alpha(alpha)
    screen.blit(layer, base - center)
