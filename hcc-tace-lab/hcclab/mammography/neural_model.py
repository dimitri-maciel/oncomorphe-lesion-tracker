"""Lightweight center-heatmap network and box decoding."""
import math

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from .neural_input import INPUT_SIZE, OUTPUT_STRIDE


def block(incoming, outgoing, stride=1):
    return nn.Sequential(nn.Conv2d(incoming, outgoing, 3, stride, 1, bias=False),
                         nn.BatchNorm2d(outgoing), nn.SiLU())


class MassCenterNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.stem = block(1, 12, 2)
        self.p2 = nn.Sequential(block(12, 20, 2), block(20, 20))
        self.p3 = nn.Sequential(block(20, 32, 2), block(32, 32))
        self.p4 = nn.Sequential(block(32, 56, 2), block(56, 56), block(56, 40))
        self.head = nn.Sequential(block(92, 24), nn.Conv2d(24, 5, 1))
        with torch.no_grad():
            self.head[-1].bias[0] = -3.6
            self.head[-1].bias[1:3] = math.log(7)

    def forward(self, x):
        p2 = self.p2(self.stem(x))
        p3 = self.p3(p2)
        p4 = self.p4(p3)
        size = p2.shape[-2:]
        pyramid = torch.cat((p2, F.interpolate(p3, size=size, mode="nearest"),
                            F.interpolate(p4, size=size, mode="nearest")), dim=1)
        return self.head(pyramid)


def targets(boxes):
    length = INPUT_SIZE // OUTPUT_STRIDE
    maps = np.zeros((5, length, length), dtype=np.float32)
    for box in boxes:
        x1, y1, x2, y2 = (v * length for v in box)
        x, y = (x1 + x2) / 2, (y1 + y2) / 2
        ix, iy = int(x), int(y)
        if not (0 <= ix < length and 0 <= iy < length) or min(x2 - x1, y2 - y1) < 1:
            continue
        sigma = max(1., min(x2 - x1, y2 - y1) / 5)
        radius = int(np.ceil(3 * sigma))
        y0, y3 = max(0, iy-radius), min(length, iy+radius+1)
        x0, x3 = max(0, ix-radius), min(length, ix+radius+1)
        dy, dx = np.ogrid[y0-iy:y3-iy, x0-ix:x3-ix]
        gaussian = np.exp(-(dx**2 + dy**2) / (2 * sigma**2))
        heat = maps[0, y0:y3, x0:x3]
        np.maximum(heat, gaussian, out=heat)
        maps[1:, iy, ix] = [np.log(x2 - x1), np.log(y2 - y1), x - ix, y - iy]
    return maps


def loss_value(prediction, target):
    heat = target[:, 0].contiguous()
    pos = heat == 1
    count = pos.sum().clamp(min=1)
    raw = prediction[:, 0].contiguous()
    p = raw.sigmoid()
    loss_pos = -F.logsigmoid(raw) * ((1 - p) ** 2) * pos
    loss_neg = -F.logsigmoid(-raw) * (p ** 2) * ((1 - heat) ** 4) * (~pos)
    box_loss = F.smooth_l1_loss(prediction[:, 1:3].contiguous(), target[:, 1:3].contiguous(), reduction="none")
    offset_loss = F.smooth_l1_loss(prediction[:, 3:5].contiguous().sigmoid(), target[:, 3:5].contiguous(), reduction="none")
    return (loss_pos.sum() + loss_neg.sum() + (.4 * box_loss + .6 * offset_loss).mul(pos[:, None]).sum()) / count
