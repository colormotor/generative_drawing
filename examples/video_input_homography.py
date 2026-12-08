#!/usr/bin/env python3
from py5canvas import *
from py5canvas import geom, gfxui
from py5canvas.sketch_params import save_json, load_json
import numpy as np
import cv2
import os

gfxui.cfg.fill_color = "#0066FFcc"
gfxui.cfg.border_color = "#00000077"
gfxui.cfg.active_color = "#ff000077"


class ImageWarper:
    """Warps an initial rectangle to a user specified rectangle"""

    def __init__(self, src_rect_px):
        self.positions = np.array(geom.rect_corners(src_rect_px))
        self.dst_points = np.array(geom.rect_corners(src_rect_px))

    def load(self, path):
        if os.path.isfile(path):
            rec = load_json(path)
            self.positions = np.array(rec["positions"])
            self.dst_points = np.array(rec["dst_points"])

    def save(self, path):
        rec = {"positions": self.positions, "dst_points": self.dst_points}
        save_json(rec, path)

    def reset(self, src_rect_px):
        self.positions = np.array(geom.rect_corners(src_rect_px))
        self.dst_points = np.array(geom.rect_corners(src_rect_px))

    def gui(self, sketch, s=1):
        """Interactively move destination points,
        `sketch` is needed to run the UI when this is defined in an external module
        just call this with `warper.gui(sketch)`
        """

        c = sketch.canvas
        mat = geom.scaling_2d(s)  # * 0.25)
        inv_mat = np.linalg.inv(mat)
        pts = geom.tsm(mat, self.positions)

        gfxui.begin(sketch)
        for i, p in enumerate(pts):
            pts[i] = gfxui.dragger(i, p)
        self.positions = geom.tsm(inv_mat, pts)

        c.stroke(255, 0, 0, 80)
        c.no_fill()
        c.polygon(pts)
        gfxui.end()

    def warped(self, image, barrel_strength=0.0):
        image = simple_barrel_correction(image, barrel_strength)
        self.image = image
        return warp_image_to_rectangle(
            image, self.positions, dst_points=self.dst_points
        )


w, h = 400, 300

vin = VideoInput(3, size=(w, h))
# Initial rect in pixels (here defined proportional to A4 in portrait mode
source_rect = geom.make_rect(20, 20, 210 / 2, 297 / 2)
warper = ImageWarper(source_rect)


def setup():
    create_canvas(w * 2, h)
    warper.load("warper_pts.json")


def exit():
    warper.save("warper_pts.json")


def draw():
    background(0)
    frame = vin.read()
    image(frame)
    warper.gui(sketch)
    translate(w, 0)
    frame = np.array(frame.convert("L")) / 255
    warped = warper.warped(frame)
    image(warped)


def simple_barrel_correction(image, strength=0.0):
    if not isinstance(image, np.ndarray):
        image = np.array(image) / 255
    h, w = image.shape[:2]
    x = np.linspace(-1, 1, w)
    y = np.linspace(-1, 1, h)
    xx, yy = np.meshgrid(x, y)
    r = np.sqrt(xx**2 + yy**2)
    r_corrected = r * (1 + strength * r**2)
    x_corrected = xx * (r_corrected / (r + 1e-8))
    y_corrected = yy * (r_corrected / (r + 1e-8))
    map_x = ((x_corrected + 1) * 0.5 * (w - 1)).astype(np.float32)
    map_y = ((y_corrected + 1) * 0.5 * (h - 1)).astype(np.float32)
    return cv2.remap(image, map_x, map_y, cv2.INTER_LINEAR)


def warp_image_to_rectangle(
    image, src_points, dst_size=None, dst_points=None, flip="none"
):
    if not isinstance(image, np.ndarray):
        image = np.array(image) / 255
    src_points = np.array(src_points, dtype=np.float32)
    if dst_size is None:
        dst_size = image.shape[1], image.shape[0]
    width, height = dst_size
    if dst_points is None:
        dst_points = np.array(
            [[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]],
            dtype=np.float32,
        )
    h_matrix, _ = cv2.findHomography(src_points, dst_points)
    warped = cv2.warpPerspective(image, h_matrix, (width, height))
    if flip == "horizontal":
        warped = cv2.flip(warped, 1)
    elif flip == "vertical":
        warped = cv2.flip(warped, 0)
    elif flip == "both":
        warped = cv2.flip(warped, -1)
    return warped


run()
