#!/usr/bin/env python3
"""SOFIA: single, print-sized 3-D view of the nominal 16-module microtest.

Replaces the two small MATLAB screenshots (s1.png, s3.png) used in Fig. 3 of
the Corte 3 manuscript (review R1.1). Geometry, trajectory, inverse kinematics
and R = Rx(q1) Ry(q2) follow motionHexArray_Corte1_corrected.m exactly
(+/-45 deg baseline). Only the rendering changes: one large view, created at
its printed width (one IEEE column, 3.5 in) so that every label is >= 8 pt.

Run in algorithms/:  python plot_array_view_ieee.py  [t_seconds]
Output: ../figures/array_view_t6.pdf (vector) and .png
"""
import sys
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

OUT = Path(__file__).resolve().parent.parent / 'figures'
T_VIEW = float(sys.argv[1]) if len(sys.argv) > 1 else 6.0

# ---- Model (same values as motionHexArray_Corte1_corrected.m) -------------
PITCH = 0.12
VS = PITCH * np.sqrt(3) / 2
POS = np.array([
    [.5*PITCH, VS, 0], [1.5*PITCH, VS, 0], [2.5*PITCH, VS, 0], [3.5*PITCH, VS, 0],
    [0, 2*VS, 0], [PITCH, 2*VS, 0], [2*PITCH, 2*VS, 0], [3*PITCH, 2*VS, 0],
    [.5*PITCH, 3*VS, 0], [1.5*PITCH, 3*VS, 0], [2.5*PITCH, 3*VS, 0], [3.5*PITCH, 3*VS, 0],
    [0, 4*VS, 0], [PITCH, 4*VS, 0], [2*PITCH, 4*VS, 0], [3*PITCH, 4*VS, 0]])
POS -= POS.mean(axis=0)
QLIM = np.radians(45.0)
HEX_R, HEX_H, N_SIDES = 0.06, 0.02, 6

target = np.array([0.15*np.cos(0.3*T_VIEW), 0.15*np.sin(0.3*T_VIEW), 0.40])


def rx(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def ry(b):
    c, s = np.cos(b), np.sin(b)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


q = np.zeros((16, 2))
for i in range(16):
    d = target - POS[i]
    u = d / np.linalg.norm(d)
    q2 = np.arcsin(np.clip(u[0], -1, 1))
    q1 = np.arctan2(-u[1], u[2])
    q[i] = np.clip([q1, q2], -QLIM, QLIM)

# ---- Rendering --------------------------------------------------------------
plt.rcParams.update({'font.size': 8, 'font.family': 'serif',
                     'axes.labelsize': 8, 'xtick.labelsize': 8, 'ytick.labelsize': 8})
fig = plt.figure(figsize=(2.95, 2.35))
ax = fig.add_axes([-0.07, 0.0, 1.03, 1.0], projection='3d')
cmap = plt.get_cmap('viridis')
ang = np.linspace(0, 2*np.pi, N_SIDES+1)
ring = np.stack([HEX_R*np.cos(ang), HEX_R*np.sin(ang), np.zeros_like(ang)])
top = ring + np.array([[0], [0], [HEX_H]])

centers = []
for i in range(16):
    R = rx(q[i, 0]) @ ry(q[i, 1])
    lo = (R @ ring).T + POS[i]
    hi = (R @ top).T + POS[i]
    faces = [[lo[j], lo[j+1], hi[j+1], hi[j]] for j in range(N_SIDES)]
    faces += [list(hi[:-1]), list(lo[:-1])]
    col = cmap(i / 15)
    ax.add_collection3d(Poly3DCollection(faces, facecolor=col, edgecolor='k',
                                         linewidth=0.3, alpha=0.85))
    centers.append(POS[i] + R @ np.array([0, 0, HEX_H]))

# Target and the pointing direction of module 1 (former zoom panel)
ax.scatter(*target, marker='*', s=90, color='red', zorder=12, label='Target $\\mathbf{p}(t)$')
n1 = rx(q[0, 0]) @ ry(q[0, 1]) @ np.array([0, 0, 1])
L = np.linalg.norm(target - POS[0])
seg = np.vstack([POS[0], POS[0] + L*n1])
ax.plot(seg[:, 0], seg[:, 1], seg[:, 2], color='tab:green', lw=1.4,
        label='Module 1 panel normal')

ax.set_xlim(-0.27, 0.27); ax.set_ylim(-0.27, 0.27); ax.set_zlim(-0.05, 0.42)
ax.set_box_aspect((1, 1, 0.8))
ax.set_xlabel('$x$ (m)', labelpad=-2); ax.set_ylabel('$y$ (m)', labelpad=-2)
ax.set_zlabel('$z$ (m)', labelpad=-4)
ax.set_xticks([-0.2, 0, 0.2]); ax.set_yticks([-0.2, 0, 0.2]); ax.set_zticks([0, 0.2, 0.4])
ax.tick_params(pad=-2)
ax.view_init(elev=24, azim=-58)
fig.legend(loc='upper left', bbox_to_anchor=(0.0, 1.0), frameon=True, framealpha=0.9, handlelength=1.2, borderaxespad=0.2)

# Module numbers drawn in 2-D on top of the 3-D scene (avoids occlusion).
from mpl_toolkits.mplot3d import proj3d
fig.canvas.draw()
for i, c in enumerate(centers):
    x2, y2, _ = proj3d.proj_transform(c[0], c[1], c[2], ax.get_proj())
    ax.annotate(f'{i+1}', xy=(x2, y2), xycoords='data', fontsize=8,
                ha='center', va='center', zorder=20,
                bbox=dict(boxstyle='round,pad=0.12', fc='white', ec='none', alpha=0.8))

name = f'array_view_t{T_VIEW:g}'
fig.savefig(OUT / f'{name}.pdf', bbox_inches='tight', pad_inches=0.02)
fig.savefig(OUT / f'{name}.png', dpi=300, bbox_inches='tight', pad_inches=0.02)
print(f't = {T_VIEW:.1f} s; mean q1 = {np.degrees(q[:,0]).mean():.1f} deg, '
      f'mean q2 = {np.degrees(q[:,1]).mean():.1f} deg; module 1: '
      f'q1 = {np.degrees(q[0,0]):.1f}, q2 = {np.degrees(q[0,1]):.1f} deg')
