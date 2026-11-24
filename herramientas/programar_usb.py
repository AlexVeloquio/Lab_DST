"""Run with PlatformIO's Python. Backup + verify before optional USB upload.

Requires servo power OFF. Keeps one serial connection throughout the operation.
Does not issue ARM or motion commands.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import site

ROOT = Path(__file__).resolve().parents[1]
PIO = Path.home() / ".platformio"
sys.path.insert(0, str(PIO / "packages" / "tool-esptoolpy"))
contrib = str(PIO / "packages" / "tool-esptoolpy" / "_contrib")
site.addsitedir(contrib)
sys.path.insert(0, contrib)
import esptool


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default="COM7")
    parser.add_argument("--upload", action="store_true")
    args = parser.parse_args()
    from datetime import datetime
    backup = ROOT / "evidencias" / "respaldos" / f"esp32_{datetime.now():%Y%m%d_%H%M%S}.bin"
    backup.parent.mkdir(parents=True, exist_ok=True)
    esp = esptool.detect_chip(port=args.port, baud=115200, connect_attempts=1)
    try:
        if esp.CHIP_NAME != "ESP32":
            raise RuntimeError("La placa no coincide con esp32dev")
        esp = esp.run_stub()
        # Stub already running on this same port: do not upload it a second time.
        base = ["--chip", "esp32", "--port", args.port, "--baud", "115200", "--no-stub"]
        print("Leyendo respaldo completo antes de escribir...", flush=True)
        progress_file = backup.parent / "avance_lectura.json"
        def progress(current, total):
            progress_file.write_text(json.dumps({"bytes": current, "total": total}))
        data = esp.read_flash(0, 4 * 1024 * 1024, progress)
        backup.write_bytes(data)
        if len(data) != 4 * 1024 * 1024:
            raise RuntimeError("Tamano inesperado del respaldo; se cancela la carga")
        if hashlib.md5(data).hexdigest() != esp.flash_md5sum(0, len(data)):
            raise RuntimeError("El respaldo no coincide con la memoria; se cancela la carga")
        print(f"Respaldo verificado: {backup}", flush=True)
        backup.with_suffix(".sha256").write_text(hashlib.sha256(data).hexdigest() + "\n")
        if args.upload:
            build = ROOT / "esp32" / ".pio" / "build" / "esp32dev"
            images = [("0x1000", build / "bootloader.bin"),
                      ("0x8000", build / "partitions.bin"),
                      ("0xe000", PIO / "packages" / "framework-arduinoespressif32" / "tools" / "partitions" / "boot_app0.bin"),
                      ("0x10000", build / "firmware.bin")]
            for _, image in images:
                if not image.is_file():
                    raise FileNotFoundError(image)
            write = base + ["--after", "no_reset_stub", "write_flash", "--flash_size", "4MB", "--flash_mode", "dio", "--flash_freq", "40m"]
            for address, image in images:
                write.extend([address, str(image)])
            esptool.main(write, esp=esp)
            print("Firmware USB cargado y verificado por esptool.", flush=True)
        esp.hard_reset()
    finally:
        esp._port.close()


if __name__ == "__main__":
    main()
