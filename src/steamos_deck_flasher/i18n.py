"""English + Spanish strings. Keep both dicts in sync (a unit test enforces key/placeholder parity)."""
import os
from typing import Dict

EULA_URL = "https://store.steampowered.com/steamos/download/?ver=steamdeck"

EN = {
    "chip_archive_intact": "Archive intact: it decompresses completely and its internal checksums are valid",
    "chip_archive_damaged": "Archive DAMAGED or incomplete: do not use it",
    "chip_user_hash_match": "Matches the hash you supplied",
    "chip_user_hash_mismatch": "Does NOT match the hash you supplied",
    "chip_user_hash_invalid": "The hash you supplied is not a valid SHA-256 value",
    "chip_no_valve_hash": "NOT compared against a Valve-published hash (Valve publishes none)",
    "integrity_note": "These checks detect corruption. They cannot prove the file is authentic; "
                      "it is only as trustworthy as the official download host.",
    "excl_system_disk": "holds the running system (never offered)",
    "excl_not_a_disk": "not a physical disk",
    "excl_read_only": "read-only",
    "excl_fixed_disk": "fixed (non-removable) disk; needs --allow-fixed-disk",
    "excl_too_small": "too small (the USB drive must be at least 8 GB and fit the image)",
    "warn_large_disk": "very large drive: make sure it is not a backup or data disk",
    "warn_usb_not_flagged_removable": "USB drive not flagged removable (maybe an external SSD/HDD)",
    "warn_sd_slot": "SD card slot: check that this is the card you mean",
    "need_root_linux": "Writing to a disk needs root. Re-run this command yourself with the privileges "
                       "your system uses (for example under sudo). This tool never asks for or stores a password.",
    "need_admin_windows": "Writing to a disk needs Administrator rights. Close this program and start it "
                          "with 'Run as administrator'. It never elevates by itself.",
    "step_privilege": "Check administrator/root rights for {device}",
    "step_unmount": "Unmount {partition} (mounted at {mountpoint})",
    "step_clear_disk": "Remove the partition table of {device}",
    "step_write": "Write the decompressed image to the whole of {device}",
    "step_sync": "Flush OS buffers",
    "step_verify": "Read {device} back and compare its SHA-256 with what was written",
    "eula_text": "The SteamOS recovery image is Valve's software and is covered by the Steam EULA. "
                 "It cannot be redistributed, so this tool never bundles or mirrors it: it downloads "
                 "it from Valve's official host. Read the EULA at {url} and accept it to continue.",
    "eula_required": "You must read and accept the Steam EULA ({url}); pass --accept-valve-eula to confirm you have.",
    "boot_steps": "To boot the USB on a Steam Deck: shut it down, plug in the USB drive, hold Volume Down, "
                  "press Power, and release both when you hear the chime. Pick the USB drive.",
    "choose_option": "In the recovery menu: 'Re-image Steam Deck' WIPES EVERYTHING (games and data). "
                     "'Repair' / 'Reinstall' tries to keep your games and data.",
    "plan_header": "Plan for {label} ({device}):",
    "sim_notice": "SIMULATION: nothing was written and no device was touched.",
    "dry_run_notice": "This is only the plan. Nothing was done. Add --write to proceed to the confirmation step.",
    "wipe_warning": "ALL DATA on {label} ({device}) will be PERMANENTLY ERASED.",
    "confirm_prompt": "Type the device id ({device}) or '{label}' to confirm: ",
    "not_confirmed": "Not confirmed. Nothing was done.",
    "write_ok": "Written and verified by read-back.",
    "write_failed": "Write failed: {error}",
    "catalog_stale": "Could not read Valve's index ({reason}); showing a pinned fallback that may be stale.",
    "no_devices": "No safe target devices found.",
    "device_refused": "Refused {device}: {reasons}",
    "device_unknown": "Device {device} was not found among the devices on this system.",
    "download_done": "Downloaded to {path}",
    "verify_ok": "Verification finished.",
}

ES = {
    "chip_archive_intact": "Archivo íntegro: se descomprime por completo y sus sumas internas son válidas",
    "chip_archive_damaged": "Archivo DAÑADO o incompleto: no lo uses",
    "chip_user_hash_match": "Coincide con el hash que indicaste",
    "chip_user_hash_mismatch": "NO coincide con el hash que indicaste",
    "chip_user_hash_invalid": "El hash que indicaste no es un valor SHA-256 válido",
    "chip_no_valve_hash": "NO comparado con un hash publicado por Valve (Valve no publica ninguno)",
    "integrity_note": "Estas comprobaciones detectan corrupción. No pueden demostrar que el archivo sea "
                      "auténtico; solo es tan fiable como el servidor oficial de descarga.",
    "excl_system_disk": "contiene el sistema en uso (nunca se ofrece)",
    "excl_not_a_disk": "no es un disco físico",
    "excl_read_only": "solo lectura",
    "excl_fixed_disk": "disco fijo (no extraíble); requiere --allow-fixed-disk",
    "excl_too_small": "demasiado pequeño (el USB debe tener al menos 8 GB y caber la imagen)",
    "warn_large_disk": "unidad muy grande: asegúrate de que no sea un disco de copias o de datos",
    "warn_usb_not_flagged_removable": "USB no marcado como extraíble (quizá un SSD/HDD externo)",
    "warn_sd_slot": "ranura de tarjeta SD: comprueba que es la tarjeta que quieres",
    "need_root_linux": "Escribir en un disco requiere root. Vuelve a ejecutar tú mismo este comando con los "
                       "privilegios que use tu sistema (por ejemplo con sudo). Esta herramienta nunca pide "
                       "ni guarda contraseñas.",
    "need_admin_windows": "Escribir en un disco requiere derechos de Administrador. Cierra este programa e "
                          "inícialo con 'Ejecutar como administrador'. Nunca se eleva por sí mismo.",
    "step_privilege": "Comprobar derechos de administrador/root para {device}",
    "step_unmount": "Desmontar {partition} (montada en {mountpoint})",
    "step_clear_disk": "Eliminar la tabla de particiones de {device}",
    "step_write": "Escribir la imagen descomprimida en todo {device}",
    "step_sync": "Vaciar los búferes del sistema",
    "step_verify": "Leer {device} de vuelta y comparar su SHA-256 con lo escrito",
    "eula_text": "La imagen de recuperación de SteamOS es software de Valve y está sujeta al EULA de Steam. "
                 "No se puede redistribuir, así que esta herramienta nunca la incluye ni la replica: la "
                 "descarga del servidor oficial de Valve. Lee el EULA en {url} y acéptalo para continuar.",
    "eula_required": "Debes leer y aceptar el EULA de Steam ({url}); usa --accept-valve-eula para confirmar que lo hiciste.",
    "boot_steps": "Para arrancar el USB en una Steam Deck: apágala, conecta el USB, mantén Volumen Abajo, "
                  "pulsa Encendido y suelta ambos al oír el sonido. Elige la unidad USB.",
    "choose_option": "En el menú de recuperación: 'Re-image Steam Deck' BORRA TODO (juegos y datos). "
                     "'Repair' / 'Reinstall' intenta conservar tus juegos y datos.",
    "plan_header": "Plan para {label} ({device}):",
    "sim_notice": "SIMULACIÓN: no se escribió nada y no se tocó ningún dispositivo.",
    "dry_run_notice": "Esto es solo el plan. No se hizo nada. Añade --write para pasar a la confirmación.",
    "wipe_warning": "TODOS LOS DATOS de {label} ({device}) se BORRARÁN de forma PERMANENTE.",
    "confirm_prompt": "Escribe el id del dispositivo ({device}) o '{label}' para confirmar: ",
    "not_confirmed": "No confirmado. No se hizo nada.",
    "write_ok": "Escrito y verificado por relectura.",
    "write_failed": "La escritura falló: {error}",
    "catalog_stale": "No se pudo leer el índice de Valve ({reason}); se muestra una opción fija que puede estar obsoleta.",
    "no_devices": "No se encontraron dispositivos de destino seguros.",
    "device_refused": "Rechazado {device}: {reasons}",
    "device_unknown": "No se encontró el dispositivo {device} entre los de este sistema.",
    "download_done": "Descargado en {path}",
    "verify_ok": "Verificación terminada.",
}

STRINGS = {"en": EN, "es": ES}  # type: Dict[str, Dict[str, str]]
LANGS = tuple(STRINGS)


def detect_language(env=None) -> str:
    env = os.environ if env is None else env
    for var in ("STEAMOS_DECK_FLASHER_LANG", "LC_ALL", "LC_MESSAGES", "LANG"):
        v = (env.get(var) or "").lower()
        if v[:2] in STRINGS:
            return v[:2]
    return "en"


def t(key: str, lang: str = "en", **kw) -> str:
    text = STRINGS.get(lang, EN).get(key) or EN.get(key)
    if text is None:
        return key
    return text.format(**kw) if kw else text
