#!/usr/bin/env python3
"""SOFIA: numerical replay of the original 16-module, 63-frame trajectory.

Source model: motionHexArray_Corte1_corrected.m
Limits: SOFIA_Trapezoidal_Corregido.ino (Q_LIMIT, CENTER_US, US_PER_DEG,
 MIN_US and MAX_US, SIGN). The replay is not a hardware measurement.

Run in algorithms/: python microtest_firmware_limits.py
"""
import csv
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt

OUT=Path(__file__).resolve().parent.parent / 'figures'
PITCH=0.12
VS=PITCH*np.sqrt(3)/2
POS=np.asarray([
 [.5*PITCH,VS,0],[1.5*PITCH,VS,0],[2.5*PITCH,VS,0],[3.5*PITCH,VS,0],
 [0,2*VS,0],[PITCH,2*VS,0],[2*PITCH,2*VS,0],[3*PITCH,2*VS,0],
 [.5*PITCH,3*VS,0],[1.5*PITCH,3*VS,0],[2.5*PITCH,3*VS,0],[3.5*PITCH,3*VS,0],
 [0,4*VS,0],[PITCH,4*VS,0],[2*PITCH,4*VS,0],[3*PITCH,4*VS,0]
], dtype=float)
POS-=POS.mean(axis=0)
T=np.arange(0,63)*0.4
TARGET=np.stack((.15*np.cos(.3*T), .15*np.sin(.3*T),np.full_like(T,.4)),axis=1)
V=TARGET[None,:,:]-POS[:,None,:]
U=V/np.linalg.norm(V,axis=2,keepdims=True)
Q1=np.degrees(np.arctan2(-U[:,:,1],U[:,:,2]))
Q2=np.degrees(np.arcsin(np.clip(U[:,:,0],-1,1)))
# Original MATLAB retains the previous commanded q1 only for singular directions;
# the circular trajectory contains no such cases.
assert not np.any(np.hypot(U[:,:,1],U[:,:,2]) < 1e-9)
Q_LIMIT=20.0
CENTER_US=np.array([1675.0,1780.0]); US_PER_DEG=np.array([11.6667,11.6667])
MIN_US=np.array([800.0,800.0]); MAX_US=np.array([2000.0,2000.0])
LO=np.maximum(-Q_LIMIT,(MIN_US-CENTER_US)/US_PER_DEG)
HI=np.minimum(+Q_LIMIT,(MAX_US-CENTER_US)/US_PER_DEG)
S1=(Q1<LO[0])|(Q1>HI[0]); S2=(Q2<LO[1])|(Q2>HI[1]); ANY=S1|S2
B1=np.clip(Q1,LO[0],HI[0]); B2=np.clip(Q2,LO[1],HI[1])
a,b=np.radians(B1),np.radians(B2)
RECON=np.stack((np.sin(b),-np.cos(b)*np.sin(a),np.cos(a)*np.cos(b)),axis=2)
ERR=np.degrees(np.arccos(np.clip(np.sum(RECON*U,axis=2),-1,1)))

out_csv = OUT/'firmware_limited_microtest.csv'
with open(out_csv,'w',newline='',encoding='utf-8') as f:
 w=csv.writer(f)
 w.writerow(['module','frame','t_s','q1_raw_deg','q2_raw_deg','q1_applied_deg','q2_applied_deg','sat_q1','sat_q2','angular_error_deg'])
 for i in range(16):
  for j,t in enumerate(T):
   w.writerow([i+1,j+1,f'{t:.1f}',f'{Q1[i,j]:.10f}',f'{Q2[i,j]:.10f}',f'{B1[i,j]:.10f}',f'{B2[i,j]:.10f}',int(S1[i,j]),int(S2[i,j]),f'{ERR[i,j]:.10f}'])

# IEEE-friendly graphic sized for print (R1.1, Corte 3 review): the figure is
# created at its final printed width (0.47 textwidth = 3.37 in) so that all
# text is >= 8 pt on paper. Vector PDF is used by the manuscript.
plt.rcParams.update({'font.size':8,'axes.labelsize':8,'xtick.labelsize':8,
                     'ytick.labelsize':8,'legend.fontsize':8,'font.family':'serif'})
fig,ax=plt.subplots(figsize=(3.37,1.6),layout="constrained")
ax.plot(T,np.mean(ERR,axis=0),label='Mean across 16 modules',linewidth=1.2)
ax.plot(T,np.max(ERR,axis=0),label='Maximum across 16 modules',linewidth=1.2)
ax.set(xlabel='Simulation time (s)',ylabel='Pointing error (deg)',xlim=(0,T[-1]),ylim=(0,25))
ax.grid(alpha=.3,linewidth=.5);ax.legend(loc='center right',framealpha=.9)
fig.savefig(OUT/'angular_error_firmware_limits.pdf')
fig.savefig(OUT/'angular_error_firmware_limits.png',dpi=300)
plt.close(fig)

peak = np.unravel_index(np.argmax(ERR),ERR.shape)
summary=(
 f'Source trajectory: 16 modules x 63 frames = {ERR.size} states.\n'
 f'Firmware-accepted q1: [{LO[0]:.5f}, {HI[0]:.5f}] deg.\n'
 f'Firmware-accepted q2: [{LO[1]:.5f}, {HI[1]:.5f}] deg.\n'
 f'Saturation states: {ANY.sum()} / {ANY.size} ({100*ANY.mean():.5f}%).\n'
 f'q1 saturation: {S1.sum()}; q2 saturation: {S2.sum()}.\n'
 f'Frames with >= 1 saturated module: {np.any(ANY,axis=0).sum()} / {len(T)}.\n'
 f'Average angular error: {np.mean(ERR):.6f} deg.\n'
 f'Max angular error: {np.max(ERR):.6f} deg (module {peak[0]+1}, frame {peak[1]+1}, t={T[peak[1]]:.1f} s).\n'
 f'RMS angular error: {np.sqrt(np.mean(ERR**2)):.6f} deg.\n'
 f'This is a NUMERICAL replay, not measured servo performance.\n'
)
(OUT/'firmware_microtest_summary.txt').write_text(summary,encoding='utf-8')
print(summary)
