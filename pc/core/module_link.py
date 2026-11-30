"""Single serial owner for SOFIA_TRACK1. No automatic ARM or motion on recovery."""
from __future__ import annotations

import csv
import math
from datetime import datetime
from pathlib import Path
import threading
import time
import tempfile
from collections import deque
from .centers import Centers, validate_pair

# Amplitudes de prueba del módulo 1. El firmware compensa la holgura de Q1.
Q1_GESTURE = 2
Q2_GESTURE = 10
PATTERNS = {
    "PUNO": [(0, 0)],
    "PAZ": [(Q1_GESTURE, -Q2_GESTURE), (-Q1_GESTURE, Q2_GESTURE), (0, 0)],
    "SALUDO": [(Q1_GESTURE, 0), (-Q1_GESTURE, 0), (Q1_GESTURE, 0), (0, 0)],
    "PULSO": [(Q1_GESTURE, Q2_GESTURE), (0, 0), (Q1_GESTURE, Q2_GESTURE), (0, 0)],
    "GIRO": [(Q1_GESTURE, Q2_GESTURE), (-Q1_GESTURE, -Q2_GESTURE), (0, 0)],
}


class Cancelled(Exception):
    pass


class ModuleLink:
    def __init__(self, port, log=None, serial_factory=None, reconnect_delay=3, startup_delay=2, centers_path=None):
        self.port = port
        self.log = log or (lambda text, level="info": None)
        self.factory = serial_factory
        self.reconnect_delay = reconnect_delay
        self.startup_delay = startup_delay
        self.connected = False
        self.enabled = False
        self.status = {}
        self.centers = Centers(centers_path)
        self.center = (0.0, 0.0)
        self.center_saved = False
        self.identity = None
        self._executing = False
        self._serial = None
        self._quit = threading.Event()
        self._cancel = threading.Event()
        self._wake = threading.Event()
        self._lock = threading.Lock()
        self._pending = None
        self._control = None
        self._status_requested = False
        out = Path(__file__).resolve().parents[2] / "evidencias" / "resultados"
        self.evidence = out / f"modulo_{datetime.now():%Y%m%d_%H%M%S_%f}.csv"
        self._local_evidence = Path(tempfile.gettempdir()) / "sofia_evidencias" / self.evidence.name
        self._record_buffer = deque(maxlen=10000)
        self._record_lock = threading.Lock()
        self._record_warning = False
        self._record("SESSION_PORT", self.port)
        self._thread = threading.Thread(target=self._run, daemon=True)

    def start(self):
        self._thread.start()

    def _record(self, event, value):
        # Evidence failure must never invalidate an acknowledged hardware command.
        with self._record_lock:
            self._record_buffer.append([datetime.now().astimezone().isoformat(), event, value])
            candidates = [self.evidence]
            if self.evidence != self._local_evidence:
                candidates.append(self._local_evidence)
            for path in candidates:
                try:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    with path.open("a", newline="", encoding="utf-8") as f:
                        csv.writer(f).writerows(self._record_buffer)
                except OSError:
                    continue
                self._record_buffer.clear()
                if path != self.evidence:
                    self.evidence = path
                    self.log(f"CSV bloqueado. Continuamos por USB; registro alternativo: {path}", "warn")
                self._record_warning = False
                return
            if not self._record_warning:
                self.log("No se puede escribir el registro. Se conserva temporalmente en memoria (hasta 10000 eventos); USB sigue activo.", "warn")
                self._record_warning = True

    def command(self, text):
        """Called only by the worker; STATUS is read-only, ARM is explicit."""
        self._serial.reset_input_buffer()
        self._serial.write((text + "\n").encode("ascii"))
        self._record("TX", text)
        deadline = time.monotonic() + 1.2
        while time.monotonic() < deadline:
            raw = self._serial.readline()
            reply = raw.decode("ascii", "replace").strip()
            if reply:
                self._record("RX", reply)
            if reply.startswith(("OK", "ERR")):
                return reply
        raise TimeoutError(f"Sin respuesta a {text}")

    def _status(self):
        reply = self.command("STATUS")
        if not reply.startswith("OK") or "proto=SOFIA_TRACK1" not in reply:
            raise ValueError("El firmware no identifica SOFIA_TRACK1")
        state = dict(part.split("=", 1) for part in reply.split() if "=" in part)
        if not {"health", "armed", "busy", "stream"} <= state.keys():
            raise ValueError("STATUS incompleto")
        self.status = state
        if self._status_requested:
            self._status_requested = False
            self.log("STATUS: " + reply, "ok")
        return state

    def gesture(self, name, extra=1):
        if name not in PATTERNS or not self.connected or not self.enabled:
            return False
        self._targets(PATTERNS[name], extra if name == "GIRO" else 1)
        with self._lock:
            self._pending = (name, extra, None)
            self._cancel.set()
        self._wake.set()
        return True

    def move(self, q1, q2):
        """Offsets from saved reference, restricted to +/-5 degrees."""
        a, b = float(q1), float(q2)
        if not all(math.isfinite(v) and abs(v) <= 5 for v in (a, b)):
            raise ValueError("Prueba manual: cada eje debe estar entre -5 y +5 grados")
        if not self.connected or not self.enabled:
            return False
        self._targets([(a, b)])
        with self._lock:
            self._pending = ("MANUAL", 1, [(a, b)])
            self._cancel.set()
        self._wake.set()
        return True

    def _targets(self, points, direction=1):
        sign = -1 if direction < 0 else 1
        return [validate_pair((self.center[0] + sign * a, self.center[1] + b))
                for a, b in points]

    def save_center(self):
        # Never interrupt an ongoing move to silently save its partial position.
        with self._lock:
            if not self.connected or not self.enabled or self._executing or self._pending or self._control:
                return False
            self._control = "SAVE_CENTER"
        self._wake.set()
        return True

    def _save_center(self):
        state = self._status()
        if state["health"] != "1" or state["armed"] != "1" or state["busy"] != "0" or state["stream"] != "0":
            raise ValueError("Guardar centro requiere modulo habilitado, sano y detenido")
        pair = validate_pair((state["q1"], state["q2"]))
        try:
            saved = self.centers.save(self.identity, pair)
        except OSError as exc:
            self.log(f"Centro NO guardado: {exc}. La referencia anterior sigue activa.", "error")
            self._record("CENTER_SAVE_FAILED", str(exc))
            return
        self.center = saved
        self.center_saved = True
        self._record("CENTER_SAVED", str(pair))
        self.log(f"Centro guardado: q1={pair[0]:.2f}, q2={pair[1]:.2f}. No se envio movimiento.", "ok")

    def _usb_identity(self):
        if self.factory is not None:
            return "SIMULATED:" + self.port
        from serial.tools import list_ports
        info = next((p for p in list_ports.comports() if p.device.upper() == self.port.upper()), None)
        if info is None or info.vid is None or info.pid is None:
            raise ValueError("Selecciona un puerto USB presente, no un COM Bluetooth")
        if not info.serial_number:
            raise ValueError("USB sin identificador: no se puede asociar un centro de forma persistente")
        return f"USB:{info.vid:04X}:{info.pid:04X}:{info.serial_number}"

    def control(self, command):
        if command not in ("ARM", "STOP", "OFF", "STATUS"):
            raise ValueError(command)
        if not self.connected:
            self.log("Conecta el modulo primero", "warn")
            return
        if command == "STATUS":
            self._status_requested = True
            self._wake.set()
            return
        if command == "ARM" and self.enabled:
            self.log("Ya habilitado. Para regresar usa Volver al centro.", "info")
            return
        with self._lock:
            self._pending = None
            self._control = command
            if command != "STATUS":
                self.enabled = False
            self._cancel.set()
        self._wake.set()

    def close(self):
        self.enabled = False
        self._cancel.set()
        self._quit.set()
        self._wake.set()
        # No blocking join in Tk. Worker sends STOP and closes its own port.

    def _check_cancel(self):
        if self._cancel.is_set() or self._quit.is_set():
            raise Cancelled()

    def _wait_idle(self):
        deadline = time.monotonic() + 12
        while time.monotonic() < deadline:
            self._check_cancel()
            state = self._status()
            if state["health"] != "1" or state["armed"] != "1":
                self.enabled = False
                raise ValueError("Modulo sin habilitar o con error I2C")
            if state["stream"] != "0":
                raise ValueError("STREAM activo: envia STOP")
            if state["busy"] == "0":
                return
            self._cancel.wait(0.12)
        raise TimeoutError("Movimiento no termino en 12 segundos")

    def _perform(self, name, extra, points=None):
        self.log(f"Iniciando {name}", "ok")
        self._record("GESTURE_START", name)
        # Validate whole route before transmitting any motion.
        targets = self._targets(PATTERNS[name] if points is None else points,
                                extra if name == "GIRO" else 1)
        reply = self.command("STOP")
        if not reply.startswith("OK"):
            raise ValueError(reply)
        for a, b in targets:
            self._check_cancel()
            self._wait_idle()
            reply = self.command(f"MOVE {a:.2f} {b:.2f}")
            if not reply.startswith("OK"):
                raise ValueError(reply)
            self.log(f"{name}: destino ({a:+.2f}, {b:+.2f}) aceptado", "info")
            self._wait_idle()
        self._record("GESTURE_DONE_REPORTED", name)
        self.log(f"{name}: firmware reporta fin; comprobar movimiento fisico", "ok")

    def _run(self):
        while not self._quit.is_set():
            try:
                identity = self._usb_identity()
                if self.identity is not None and identity != self.identity:
                    raise ValueError("Cambio de placa USB: desconecta y selecciona el modulo correcto")
                self.identity = identity
                saved = self.centers.load(identity)
                self.center = saved if saved is not None else (0.0, 0.0)
                self.center_saved = saved is not None
                if self.factory is None:
                    import serial
                    factory = serial.Serial
                else:
                    factory = self.factory
                self._serial = factory(self.port, 115200, timeout=0.15, write_timeout=1)
                # Covers USB startup as well; only STATUS until explicit ARM.
                if self._quit.wait(self.startup_delay):
                    break
                self._status()
                self.connected = True
                self.enabled = False
                self.log(f"{self.port}: SOFIA_TRACK1 conectado. Requiere ARM manual.", "ok")
                while not self._quit.is_set():
                    with self._lock:
                        control, self._control = self._control, None
                        pending, self._pending = self._pending, None
                        self._executing = pending is not None
                        self._cancel.clear()
                    try:
                        if control == "SAVE_CENTER":
                            self._save_center()
                        elif control:
                            reply = self.command(control)
                            self.log(f"{control}: {reply}", "ok" if reply.startswith("OK") else "error")
                            if control == "ARM":
                                state = self._status()
                                self.enabled = reply.startswith("OK") and state["health"] == "1" and state["armed"] == "1"
                        elif pending and self.enabled:
                            self._perform(*pending)
                        else:
                            state = self._status()
                            if state["health"] != "1" or state["armed"] != "1":
                                self.enabled = False
                    except Cancelled:
                        self._record("CANCELLED", "Cambio de orden o cierre")
                        self.command("STOP")
                    except ValueError as exc:
                        self.log(str(exc), "error")
                        self._record("REJECTED", str(exc))
                        self.enabled = False
                        self.command("STOP")
                    finally:
                        with self._lock:
                            self._executing = False
                    self._wake.wait(0.5)
                    self._wake.clear()
            except Exception as exc:
                self.log(f"Modulo: {exc}. Reintentando conexion; ARM manual al recuperar.", "error")
            finally:
                self.connected = False
                self.enabled = False
                with self._lock:
                    self._pending = self._control = None
                if self._serial is not None:
                    try:
                        self.command("STOP")
                    except Exception:
                        pass
                    try:
                        self._serial.close()
                    except Exception:
                        pass
                    self._serial = None
            if not self._quit.is_set():
                self._quit.wait(self.reconnect_delay)
