#!/usr/bin/env python3
"""SOFIA Corte 4: summarize the bench measurements requested by the reviewers.

Reads the CSV templates in documents/mediciones_corte4/ and
prints every value reported in the manuscript
(Abstract, Table XI, Table XII, Section IV-B/IV-C, Discussion).

Statistics: mean and SAMPLE standard deviation (ddof = 1) with n.
Run in algorithms/:  python analyze_measurements.py
Output is also written to documents/mediciones_corte4/resultados_para_latex.txt
"""
import csv
import statistics as st
import sys
from pathlib import Path

D = Path(__file__).resolve().parent.parent / 'documents' / 'mediciones_corte4'
out_lines = []


def say(line=''):
    print(line)
    out_lines.append(line)


def rows(name):
    with open(D / name, newline='', encoding='utf-8') as f:
        return [r for r in csv.DictReader(f)]


def nums(values):
    v = [float(x) for x in values if str(x).strip() != '']
    return v


def ms(v, d=1):
    """mean +/- sample SD formatted for LaTeX."""
    if not v:
        return 'FALTAN DATOS'
    if len(v) == 1:
        return f'{v[0]:.{d}f} (n=1)'
    return f'{st.mean(v):.{d}f}$\\pm${st.stdev(v):.{d}f}'


def section(title):
    say('')
    say('=' * 70)
    say(title)
    say('=' * 70)


# ------------------------------------------------------------ general data
gen = {r['key']: r['value'] for r in rows('datos_generales.csv')}
section('Datos generales (texto de Sec. III-C, IV-B, IV-C)')
for k, v in gen.items():
    say(f'{k:24s} -> {v or "FALTA"}')

# ------------------------------------------------------------ calibration
section('Tabla XI: calibracion 0/45/90 grados (S1/S2/S3, n=3)')
cal = rows('calibracion_angulos.csv')
abs_err = []
for nominal in ('0', '45', '90'):
    cells = []
    for s in ('S1', 'S2', 'S3'):
        v = nums(r['measured_deg'] for r in cal if r['servo'] == s and r['nominal_deg'] == nominal)
        cells.append(ms(v))
        abs_err += [abs(x - float(nominal)) for x in v]
    say(f'Angle, {nominal:>2s} deg : ' + ' / '.join(cells))
if abs_err:
    say(f'Calib. error: mean |error| = {st.mean(abs_err):.1f} deg (max {max(abs_err):.1f} deg), '
        f'{len(abs_err)} readings  [tambien va en el Abstract]')

# ------------------------------------------------------------ speed window
section('Tabla XI: endpoint a Ts=20 ms (341/445/600 deg/s, n=3)')
vw = rows('ventana_velocidad.csv')
cells = []
for sp in ('340.91', '444.55', '600'):
    cells.append(ms(nums(r['final_angle_deg'] for r in vw if r['speed_degps'] == sp)))
say('Endpoint: ' + ' / '.join(cells) + ' deg')

# ------------------------------------------------------------ current
section('Tabla XI: corriente (A)')
cu = rows('corriente.csv')
run1 = nums(r['current_A'] for r in cu if r['condition'] == '1_servo_motion')
run2 = nums(r['current_A'] for r in cu if r['condition'] == '2_servo_motion')
stall = nums(r['current_A'] for r in cu if r['condition'] == '1_servo_stall')
say(f'Run current : {ms(run1, 2)} / {ms(run2, 2)} A   [1 servo va en el Abstract]')
say(f'Stall       : {ms(stall, 2)} A')

# ------------------------------------------------------------ watchdog
section('Tabla XI + Sec. IV-B: watchdog (USB desconectado en movimiento)')
wd = rows('watchdog.csv')
t_ms, off, rearm, fps = [], 0, 0, set()
for r in wd:
    if r['frame_unplug'] and r['frame_last_motion'] and r['video_fps']:
        f = float(r['video_fps'])
        fps.add(f)
        t_ms.append((float(r['frame_last_motion']) - float(r['frame_unplug'])) * 1000.0 / f)
        off += int(r['pwm_off_confirmed'] or 0)
        rearm += int(r['rearm_required'] or 0)
if t_ms:
    say(f'Watchdog: {ms(t_ms, 0)} ms (range {min(t_ms):.0f}--{max(t_ms):.0f}), n={len(t_ms)}')
    say(f'Video fps: {", ".join(f"{x:g}" for x in sorted(fps))};  PWM OFF + re-ARM: {min(off, rearm)}/{len(t_ms)}')
    say(f'Resolucion temporal del video: +/-{1000.0 / min(fps):.0f} ms por cuadro')
else:
    say('Watchdog: FALTAN DATOS')

# ------------------------------------------------------------ RS-485
section('Tabla XI + Sec. IV-B: enlace RS-485 del diseno')
for r in rows('rs485_enlace.csv'):
    say(f'Replies: {r["replies_ok"]}/{r["frames_sent"]} intact (bad {r["replies_bad"]}, timeouts {r["timeouts"]}); '
        f'GPIO27 high {r["gpio27_high_V"]} V; cable {r["cable_m"]} m')

# ------------------------------------------------------------ gestures
section('Tabla XI: reconocimiento de gestos (20 intentos por gesto)')
ge = rows('gestos.csv')
cells, tot_ok, tot = [], 0, 0
for g in ('vertical', 'horizontal', 'pulse', 'palm', 'fist'):
    rr = [r for r in ge if r['gesture'] == g and r['result'].strip()]
    ok = sum(r['result'].strip().lower() == 'correct' for r in rr)
    cells.append(f'{ok}')
    tot_ok += ok
    tot += len(rr)
if tot:
    say(f'Gestures (V/H/pulse/palm/fist): {"/".join(cells)} correct of 20 each '
        f'({100.0 * tot_ok / tot:.0f}%)  [porcentaje va en el Abstract]')
else:
    say('Gestures: FALTAN DATOS')
say(f'False events (2 min sin comando): {gen.get("false_events_2min") or "FALTA"}')

# ------------------------------------------------------------ loop time from app.py log
section('Tabla XI: tiempo de lazo (columna latencia_ms del CSV de app.py --metricas)')
log = D / 'metricas_vision.csv'
if log.exists():
    lat = sorted(nums(r.get('latencia_ms', '') for r in rows('metricas_vision.csv')))
    if lat:
        p95 = lat[min(len(lat) - 1, int(round(0.95 * (len(lat) - 1))))]
        say(f'Loop time: median {st.median(lat):.1f} ms, P95 {p95:.1f} ms (n={len(lat)} loops)')
else:
    say('Copia aqui el CSV generado por app.py --metricas como metricas_vision.csv')

# ------------------------------------------------------------ MR1
section('Tabla XII + Abstract: comparacion MR1')
mr = rows('mr1.csv')
for m, label in (('demonstrator', 'Demonstrator'), ('modular', 'Modular base')):
    rr = [r for r in mr if r['method'] == m and r['time_s'].strip()]
    t = [float(r['time_s']) for r in rr]
    if not t:
        say(f'{label}: FALTAN DATOS')
        continue
    ops = nums(r['operations'] for r in rr)
    rep = nums(r['repositioning'] for r in rr)
    adj = nums(r['adjacent_loosened'] for r in rr)
    say(f'{label}: trials = {", ".join(f"{x:.0f}" for x in t)} s; '
        f'median (range) = {st.median(t):.0f} ({min(t):.0f}--{max(t):.0f}) s; '
        f'operations/trial = {st.median(ops):g}; repositioning = {sum(rep):g}; adjacent loosened = {sum(adj):g}')

(D / 'resultados_para_latex.txt').write_text('\n'.join(out_lines) + '\n', encoding='utf-8')
print(f'\nGuardado en {D / "resultados_para_latex.txt"}')
