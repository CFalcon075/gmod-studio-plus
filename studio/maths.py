"""Positions and angles the way the Source engine counts them.

Axes: x = forward, y = LEFT, z = up. A matrix is 12 numbers: three rows of (forward, left, up, position).

Parts use the numbers of the SWEP Construction Kit: position is (forward, RIGHT, up), and the angle (p, y, r)
turns around Up by y, then around Right by p, then around Forward by r. See place().
"""

import math

IDENTITY = (1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0)
MIRROR_LEFT_RIGHT = (1.0, 0.0, 0.0, 0.0, 0.0, -1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0)


def multiply(a, b):
    out = []
    for r in (0, 4, 8):
        for c in range(4):
            out.append(a[r] * b[c] + a[r + 1] * b[c + 4] + a[r + 2] * b[c + 8] + (a[r + 3] if c == 3 else 0.0))
    return tuple(out)


def invert(m):
    """Inverse of a matrix that only turns and moves (no size)."""
    x, y, z = m[3], m[7], m[11]
    return (m[0], m[4], m[8], -(m[0] * x + m[4] * y + m[8] * z),
            m[1], m[5], m[9], -(m[1] * x + m[5] * y + m[9] * z),
            m[2], m[6], m[10], -(m[2] * x + m[6] * y + m[10] * z))


def transform(m, p):
    x, y, z = p
    return (m[0] * x + m[1] * y + m[2] * z + m[3], m[4] * x + m[5] * y + m[6] * z + m[7], m[8] * x + m[9] * y + m[10] * z + m[11])


def scale(m, size):
    """The same place, with the model itself made bigger or smaller."""
    sx, sy, sz = size
    return (m[0] * sx, m[1] * sy, m[2] * sz, m[3], m[4] * sx, m[5] * sy, m[6] * sz, m[7], m[8] * sx, m[9] * sy, m[10] * sz, m[11])


def from_angles(pitch, yaw, roll, pos=(0.0, 0.0, 0.0)):
    """Matrix of a game Angle( pitch, yaw, roll )."""
    sp, cp = math.sin(math.radians(pitch)), math.cos(math.radians(pitch))
    sy, cy = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
    sr, cr = math.sin(math.radians(roll)), math.cos(math.radians(roll))
    return (cp * cy, sr * sp * cy - cr * sy, cr * sp * cy + sr * sy, pos[0],
            cp * sy, sr * sp * sy + cr * cy, cr * sp * sy - sr * cy, pos[1],
            -sp, sr * cp, cr * cp, pos[2])


def to_angles(m):
    """(pitch, yaw, roll) as the game reads them out of a matrix."""
    flat = math.hypot(m[0], m[4])
    if flat > 0.001:
        return (math.degrees(math.atan2(-m[8], flat)), math.degrees(math.atan2(m[4], m[0])), math.degrees(math.atan2(m[9], m[10])))
    return (math.degrees(math.atan2(-m[8], flat)), math.degrees(math.atan2(-m[1], m[5])), 0.0)


def place(frame, pos, angle):
    """Where a part ends up: `frame` is the bone or part it sits on. Same steps as place() in templates/look.lua."""
    forward, right, up = pos
    p, y, r = angle
    return multiply(frame, from_angles(-p, y, r, (forward, -right, up)))


def unplace(frame, matrix):
    """The reverse of place(): (pos, angle) of `matrix` seen from `frame`."""
    m = multiply(invert(frame), matrix)
    pitch, yaw, roll = to_angles(m)
    return (m[3], -m[7], m[11]), (-pitch, yaw, roll)


def from_quaternion(q, pos):
    x, y, z, w = q
    return (1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y), pos[0],
            2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x), pos[1],
            2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y), pos[2])


def euler_to_quaternion(roll, pitch, yaw):
    """From the three radians that model files store."""
    sr, cr = math.sin(roll / 2), math.cos(roll / 2)
    sp, cp = math.sin(pitch / 2), math.cos(pitch / 2)
    sy, cy = math.sin(yaw / 2), math.cos(yaw / 2)
    return (sr * cp * cy - cr * sp * sy, cr * sp * cy + sr * cp * sy, cr * cp * sy - sr * sp * cy, cr * cp * cy + sr * sp * sy)
