"""ET-2800 main pad maintenance. This module never opens USB on import."""

import datetime as dt
import hashlib
import json
import os
import re
import sys
import uuid
from pathlib import Path
from typing import NamedTuple


MODEL = "ET-2800"
PROFILE = "ET-2800/main-pad/4.0"
VERSION = 4
BANK = tuple(range(2048))
SERIAL = tuple(range(1604, 1614))
# Addresses are decimal. Only these four can be passed to write_eeprom.
MAIN4 = (52, 53, 48, 49)
PROTECTED = (28, 47, 50, 51, 54, 55, 252, 253, 254, 255)
TRACK = (89, 90, 91, 128, 130, 131, 132, 133, 752, 753, 754, 755,
         773, 774, 775, 776, 1840, 1841, 1842, 1843)
STAMP = MAIN4 + PROTECTED + TRACK
WHEEL = "dc2ab3743c7ac8bd067a2757d172804b989a9772104d1c345ae98404f1946f9b"
IDENT = re.compile(r"[0-9]{8}-[0-9]{6}-[a-f0-9]{12}")
LANG = "fr"


def tr(fr, en):
    return fr if LANG == "fr" else en


def set_language(lang):
    global LANG, DEFAULT_DRIVER
    if lang not in ("en", "fr"):
        raise ValueError("fr / en")
    LANG = lang
    DEFAULT_DRIVER = tr("Vérifie le câble et le pilote Epson ET-2800 pour USB.",
                        "Check the USB cable and the Epson ET-2800 USB driver.")


set_language(LANG)


class Stop(Exception):
    """A failed check. Never skip it or automatically retry a write."""


def require(ok, message):
    if not ok:
        raise Stop(message)


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def token():
    return dt.datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:12]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def validbyte(n):
    return type(n) is int and 0 <= n <= 255


def checked_sn(s):
    require(isinstance(s, str) and re.fullmatch(r"[A-Z0-9]{10}", s) and
            len(set(s)) >= 3 and s not in ("1234567890", "0123456789", "XXXXXXXXXX"),
            tr("Numéro de série absent ou générique.", "Missing or generic serial number."))
    return s


def device_identity(raw):
    # La réponse à « di » peut commencer par @EJL ID ou @BDC PS.
    # Repérer l'en-tête réel évite de perdre la première lettre de MFG.
    if not isinstance(raw, (bytes, bytearray)):
        raw = b""
    size = len(raw)
    data = bytes(raw)
    header = "sans en-tête"
    def ieee_length(b):
        return len(b) >= 4 and int.from_bytes(b[:2],"big") in (len(b),len(b)-2)
    if ieee_length(data):
        data = data[2:]
        header = "longueur IEEE 1284"
    data = data.lstrip(b"\x00 \t\r\n")
    envelope = re.match(rb"^(@EJL ID|@BDC PS|@BDC DI)[ \t\r\n]+",data)
    if envelope:
        header = envelope[1].decode("ascii")
        data = data[envelope.end():]
        if ieee_length(data):
            data = data[2:]
    elif data.startswith(b"@"):
        header = "en-tête inconnu"
    data = data.strip(b"\x00 \t\r\n\x0c")
    if data.startswith(b"di:00:"):
        data = data[6:]
        header += " + di"
    if data in (b"di:NA;", b"di:NA"):
        header = "identification indisponible"
    fields = {"MFG":[], "MDL":[]}
    aliases = {"MFG":"MFG", "MANUFACTURER":"MFG", "MDL":"MDL", "MODEL":"MDL"}
    valid = bool(data) and header != "en-tête inconnu" and b"\x0c" not in data and b"\x00" not in data
    for field in data.split(b";"):
        if not field.strip():
            continue
        key, sep, value = field.partition(b":")
        key = key.decode("latin-1").strip(" \t\r\n")
        if not sep or not key.isascii() or not re.fullmatch(r"[\x21-\x7e][\x20-\x7e]*",key):
            valid = False
            continue
        kind = aliases.get(key.upper())
        if kind:
            field_text = value.decode("latin-1").strip(" \t\r\n")
            fields[kind].append(re.sub(r"[ \t]+"," ",field_text.upper()) if field_text.isascii() else "?")
    manufacturer = set(fields["MFG"])
    model = set(fields["MDL"])
    good_mfg = manufacturer == {"EPSON"}
    good_mdl = bool(model) and all(re.fullmatch(r"(?:EPSON )?ET-2800(?: SERIES)?",v) for v in model)
    # Aucune donnée brute, description, adresse ou valeur libre dans le diagnostic.
    mfg_text = "EPSON" if good_mfg else ("absent" if not manufacturer else "autre ou contradictoire")
    if not model:
        mdl_text = "absent"
    elif good_mdl:
        mdl_text = MODEL
    elif len(model)>1:
        mdl_text = "contradictoire"
    else:
        value = next(iter(model))
        mdl_text = value if re.fullmatch(r"(?:EPSON )?(?:ET-|L|XP-|WF-)[0-9]{3,5}[A-Z]?(?: SERIES)?",value) else "format inconnu"
    details = f"Identification USB — {size} octets, {header}, MFG = {mfg_text}, MDL = {mdl_text}"
    if not valid:
        details += " (réponse vide ou mal formée)"
    if LANG == "en":
        for fr, en in [("sans en-tête","no header"), ("longueur IEEE","IEEE length"),
                       ("en-tête inconnu","unknown header"), ("identification indisponible","ID unavailable"),
                       ("autre ou contradictoire","other or inconsistent"), ("contradictoire","inconsistent"),
                       ("format inconnu","unknown format"), ("octets","bytes"),
                       ("réponse vide ou mal formée","empty or malformed reply")]:
            details = details.replace(fr, en)
    return valid and good_mfg and good_mdl, details

def identify(p, diagnostic=False):
    from epson_usb.epson_ctrl import device_id_frame
    ok, details = device_identity(p.request(device_id_frame()))
    if diagnostic or not ok:
        print(details,flush=True)
    require(ok, tr("Fabricant et modèle ET-2800 non confirmés ensemble. Arrêt avant lecture du numéro de série.",
                   "Manufacturer and ET-2800 model not confirmed. Stopped before serial number lookup."))
    return checked_sn(p.get_serial_number(SERIAL))


def device_status(p, sn):
    st = p.get_printer_status()
    require(isinstance(st, dict) and not st.get("error") and
            isinstance(st.get("elements"), dict) and type(st.get("status")) is int,
            tr("État de l'imprimante illisible.", "Unable to read printer state."))
    ref = st.get("serial_number_info")
    if ref:
        require(ref.strip("\x00 ") == sn, tr("N° de série contradictoires.", "Serial numbers differ."))
    error = st["elements"].get(2, b"")
    if st["status"] == 4 and not error:
        return "ready"
    if st["status"] == 0 and error == b"\x10":
        return "overflow"
    return "other"


def firmware(p):
    version = p.get_firmware_version()
    require(isinstance(version, str) and version.isprintable() and 0 < len(version) < 90,
            tr("Micrologiciel non identifié.", "Could not identify firmware."))
    return version


def read_cell(p, addr):
    value = p.read_cell(addr)
    require(validbyte(value), tr(f"Lecture incomplète à l'octet {addr}.",
                                 f"Missing or invalid reply for byte {addr}."))
    return value


def read_cells(p, keys):
    return {a: read_cell(p, a) for a in keys}


def stable(p, sn, bank):
    require(identify(p) == sn, tr("Imprimante différente.", "Printer changed."))
    require(all(read_cell(p, a) == bank[a] for a in STAMP),
            tr("Les compteurs ou l'activité ont changé.", "Counters or activity changed."))


def points(bank):
    return (bank[48] + 256*bank[49] + 65536*bank[47],
            bank[50] + 256*bank[51] + 65536*bank[47],
            bank[252] + 256*bank[253] + 65536*bank[254])


def cumulative(bank):
    # Working hypothesis, not a documented Epson field.
    return bank[52] + 256*bank[53]


def levels(bank):
    return tuple(n / factor for n, factor in zip(points(bank), (63.46, 34.16, 13.0)))


def show(bank, label):
    print(label)
    names = tr(("Bac principal", "Sans bordure", "Troisième compteur"),
               ("Main pad", "Borderless", "Third counter"))
    for name, pct in zip(names, levels(bank)):
        number = f"{pct:.2f}"
        print(f"  {name:<24} {tr(number.replace('.', ','), number):>8} %")
    print(tr("  Cumul présumé", "  Estimated cumulative value"), cumulative(bank))


def eligibility(bank, status):
    """Return an evidence category, never a guessed model or a user-specific preset."""
    main, borderless, third = points(bank)
    total = cumulative(bank)
    require(bank[47] == 0 and borderless < 3416 and third < 1300,
            tr("Octet partagé non nul ou autre compteur à sa limite.",
               "Shared byte in use or another counter is at its limit."))
    require(0 < main <= total, tr("Cumul absent ou incohérent.", "Missing or inconsistent cumulative value."))
    if status == "overflow" and main >= 6346:
        return "overflow"
    # A hypothesis seen after a two-byte reset. Equality alone is insufficient:
    # the operator also confirms physical service and the previous partial reset.
    if status == "ready" and total >= 6346 and main < 6346 and main == (total * 51) // 100:
        return "rebound"
    raise Stop(tr("Lecture possible. Aucun scénario de remise à zéro reconnu.",
                  "Readings available. No supported reset scenario matched."))


def encode(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False)
            + "\n").encode("utf-8")


def unique_keys(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), tr("Clé JSON en double.", "Duplicate JSON key."))
    return result


def create(path, data):
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    require(path.read_bytes() == data, tr("Échec de relecture locale.", "Local file check failed."))


def save_record(path, obj):
    data = encode(obj)
    create(path, data)
    create(path.with_suffix(".sha256"), (digest(data) + "\n").encode("ascii"))
    return load_record(path)[1]


def link(path):
    return path.is_symlink() or path.is_junction()


def load_record(path):
    sig = path.with_suffix(".sha256")
    for f, limit in ((path, 4*1024*1024), (sig, 70)):
        require(f.is_file() and not link(f) and 0 < f.stat().st_size <= limit,
                tr("Fichier privé manquant ou invalide.", "Missing or invalid private file."))
    data = path.read_bytes()
    checksum = digest(data)
    require(sig.read_text(encoding="ascii").strip() == checksum,
            tr("Empreinte incorrecte.", "Checksum mismatch."))
    return json.loads(data.decode("utf-8"), object_pairs_hook=unique_keys), checksum


class Snapshot(NamedTuple):
    bank: bytes
    fw: str
    status: str
    sha: str


def snapshot(folder, path, sn, kind):
    obj, sha = load_record(path)
    binary = path.with_suffix(".bin")
    require(not link(folder) and IDENT.fullmatch(folder.name) and not link(path.parent)
            and binary.is_file() and not link(binary) and binary.stat().st_size == len(BANK),
            tr("Copie binaire ou dossier invalide.", "Invalid backup file or directory."))
    bank = binary.read_bytes()
    require(isinstance(obj, dict) and obj.get("version") == VERSION and obj.get("profile") == PROFILE
            and obj.get("model") == MODEL and obj.get("serial") == checked_sn(sn)
            and obj.get("session") == folder.name and obj.get("type") == kind
            and obj.get("complete") is True and obj.get("pass_sha256") == [digest(bank)]*2
            and bytes(bank[i] for i in SERIAL) == sn.encode("ascii")
            and isinstance(obj.get("firmware"), str) and obj["firmware"].strip()
            and obj.get("status") in ("ready", "overflow", "other"),
            tr("Sauvegarde V4 incompatible ou altérée.", "Incompatible or modified V4 backup."))
    return Snapshot(bank, obj["firmware"], obj["status"], sha)


def original(folder, sn):
    return snapshot(folder, folder/"initial.json", sn, "initial")


def capture(p, sn, folder, path, kind):
    """Two complete independent passes. A partial read cannot become a backup."""
    require(identify(p) == sn, tr("Imprimante différente.", "Printer changed."))
    fw = firmware(p)
    status = device_status(p, sn)
    data = dict(version=VERSION, profile=PROFILE, model=MODEL, serial=sn, session=folder.name,
                type=kind, utc=now(), firmware=fw, status=status)
    passes = [bytearray(), bytearray()]
    try:
        for n, buf in enumerate(passes, 1):
            print(tr(f"Lecture {n}/2", f"Read {n}/2"), flush=True)
            for addr in BANK:
                buf.append(read_cell(p, addr))
                if len(buf) % 512 == 0:
                    print(f"  {len(buf):4d} / 2048", flush=True)
            require(identify(p) == sn and bytes(buf[i] for i in SERIAL) == sn.encode("ascii"),
                    tr("Identité différente pendant la lecture.", "Identity changed during read."))
        require(passes[0] == passes[1], tr("Les deux lectures diffèrent.", "The two reads differ."))
        require(firmware(p) == fw and device_status(p, sn) == status,
                tr("Changement d'état pendant la lecture.", "Printer state changed during read."))
    except (Exception, KeyboardInterrupt) as exc:
        save_record(path.with_name(path.stem+"-partial.json"),
                    dict(**data, complete=False, error=type(exc).__name__,
                         lengths=[len(b) for b in passes], passes=[list(b) for b in passes]))
        raise
    create(path.with_suffix(".bin"), passes[0])
    save_record(path, dict(**data, complete=True, pass_sha256=[digest(v) for v in passes]))
    return snapshot(folder, path, sn, kind)


def session_dir(folder, prefix):
    path = folder/(prefix+"-"+token())
    path.mkdir()
    return path


def backup(p, sn, base):
    folder = base/token()
    folder.mkdir()
    ref = capture(p, sn, folder, folder/"initial.json", "initial")
    show(ref.bank, tr("Sauvegarde V4 validée. Aucun compteur modifié.",
                      "V4 backup verified. No counters changed."))
    print(tr("Dossier privé", "Private folder"), folder.name)
    print(tr("Conserve ce dossier complet. Compare avec le choix 2.", "Keep this entire folder. Compare with option 2."))
    return folder


def report(path, before, after, changes=None):
    different = [a for a in BANK if before[a] != after[a]]
    expected = bytearray(before)
    for addr, value in (changes or {}).items():
        expected[addr] = value
    unexpected = [a for a in BANK if expected[a] != after[a]]
    save_record(path, dict(utc=now(), compared=len(BANK), modified=len(different),
                           differences=different, unexpected=unexpected,
                           before=digest(before), after=digest(after)))
    print(tr(f"2048/2048 octets comparés, {len(different)} différents.",
             f"2048/2048 bytes compared, {len(different)} different."))
    return not unexpected


def changes_for(bank):
    return {a: 0 for a in MAIN4 if bank[a]}


def receipt(ref, path):
    return dict(profile=PROFILE, backup=ref.sha, session=path.name, action="main4",
                changes={str(a): v for a, v in changes_for(ref.bank).items()})


def check_receipt(folder, ref):
    stored, _ = load_record(folder/"reset.json")
    require(encode(stored) == encode(receipt(ref, folder)),
            tr("Journal incohérent.", "Operation record mismatch."))


def intent(ref, addr):
    return dict(backup=ref.sha, address=addr, before=ref.bank[addr], target=0)


def restore_plan(folder, ref, current):
    check_receipt(folder, ref)
    require(not (folder/"restored.json").exists(),
            tr("Session déjà restaurée.", "Session already restored."))
    require(all(current[a] == ref.bank[a] for a in PROTECTED+TRACK),
            tr("Activité ou autre compteur modifié. Restauration bloquée.",
               "Activity or another counter changed. Restore blocked."))
    changes = {}
    for addr in reversed(MAIN4):
        if current[addr] == ref.bank[addr]:
            continue
        require(current[addr] == 0 and ref.bank[addr] != 0,
                tr("Valeur inattendue. Restauration bloquée.", "Unexpected value. Restore blocked."))
        prior, _ = load_record(folder/f"intent-{addr}.json")
        require(encode(prior) == encode(intent(ref, addr)),
                tr("Aucune trace de cette écriture.", "No matching write record."))
        changes[addr] = ref.bank[addr]
    return changes


def plan(folder, ref, current, mode):
    require(current.fw == ref.fw, tr("Micrologiciel différent.", "Firmware changed."))
    reason = eligibility(ref.bank, ref.status)
    if mode == "restore":
        require(current.status in ("overflow", "ready"),
                tr("Imprimante occupée ou autre erreur.", "Printer busy or reporting another error."))
        changes = restore_plan(folder, ref, current.bank)
    else:
        require(mode == "main4" and not (folder/"reset.json").exists(),
                tr("Copie déjà utilisée. Vérifie avec 2.", "Backup already used. Check with 2."))
        require(current.bank == ref.bank and current.status == ref.status,
                tr("Écart avec la sauvegarde. Arrêt avant écriture.", "Backup differs. Stopped before writing."))
        changes = changes_for(ref.bank)
    target = bytearray(current.bank)
    for addr, value in changes.items():
        require(type(addr) is int and addr in MAIN4 and validbyte(value),
                tr("Plan hors profil.", "Out-of-profile plan."))
        target[addr] = value
    require(all(target[a] == (ref.bank[a] if mode == "restore" else 0) for a in MAIN4)
            and points(target)[1:] == points(current.bank)[1:] and target[47] == 0,
            tr("Plan incompatible avec le bac principal.", "Inconsistent main pad plan."))
    return reason, changes, bytes(target)


def choose(base, sn, mode):
    choices = []
    for folder in sorted(base.iterdir(), reverse=True):
        if not IDENT.fullmatch(folder.name) or link(folder) or not folder.is_dir():
            continue
        try:
            ref = original(folder, sn)
            used = (folder/"reset.json").exists()
            restored = (folder/"restored.json").exists()
            if mode == "restore" and (not used or restored):
                continue
            if mode == "main4" and used:
                continue
            if mode in ("restore", "main4"):
                eligibility(ref.bank, ref.status)
        except (Stop, ValueError, TypeError, OSError, KeyError):
            continue
        choices.append(folder)
        state = (tr("restauré", "restored") if restored else
                 tr("intervention", "operation") if used else tr("original", "original"))
        print(f"  {len(choices)}   {folder.name}   {levels(ref.bank)[0]:.2f} %   {state}")
    require(choices, tr("Aucune sauvegarde V4 admissible. Utilise 1 ou vérifie une intervention avec 2.",
                        "No eligible V4 backup. Use 1 or check an earlier operation with 2."))
    answer = input(tr("Numéro du dossier (Entrée annule) > ", "Folder number (Enter cancels) > ")).strip()
    require(answer.isascii() and answer.isdigit() and 1 <= int(answer) <= len(choices),
            tr("Sélection annulée.", "Selection cancelled."))
    return choices[int(answer)-1]


def verify(p, folder, sn):
    ref = original(folder, sn)
    out = session_dir(folder, "controle")
    cur = capture(p, sn, folder, out/"actuel.json", "verify")
    same = report(out/"report.json", ref.bank, cur.bank)
    show(ref.bank, tr("Sauvegarde", "Backup"))
    show(cur.bank, tr("Lecture actuelle", "Current reading"))
    if not (folder/"reset.json").exists():
        if same and ref.fw == cur.fw and ref.status == cur.status:
            print(tr("Copie identique.", "Exact match."))
        else:
            print(tr("Les données, le micrologiciel ou l'état ont changé.",
                     "Data, firmware or printer status has changed."))
        return
    check_receipt(folder, ref)
    unchanged = all(cur.bank[a] == ref.bank[a] for a in PROTECTED)
    activity = any(cur.bank[a] != ref.bank[a] for a in TRACK)
    zero = not any(cur.bank[a] for a in MAIN4)
    restored = (folder/"restored.json").exists()
    recoverable = False
    if not restored and cur.fw == ref.fw:
        try:
            recoverable = bool(restore_plan(folder, ref, cur.bank))
        except (Stop, OSError, ValueError, TypeError):
            pass
    save_record(out/"check.json", dict(backup=ref.sha, observed_zero=zero, protected_unchanged=unchanged,
                matching_firmware=cur.fw == ref.fw, activity_changed=activity, reboot_detected=None,
                restore_candidate=recoverable, status=cur.status))
    if not unchanged or ref.fw != cur.fw:
        print(tr("Autre valeur protégée ou micrologiciel modifié. Ne poursuis pas.",
                 "Protected field or firmware changed. Stop here."))
    elif restored and all(cur.bank[a] == ref.bank[a] for a in MAIN4):
        print(tr("Retour aux valeurs du bac confirmé.", "Original main pad values confirmed."))
    elif zero and not restored:
        print(tr("Quatre octets à zéro. Les deux autres compteurs sont inchangés.",
                 "Four zero bytes. Both other counters are unchanged."))
        print(tr("Seule une lecture après redémarrage permet de vérifier la persistance.",
                 "Only a reading after a power cycle checks persistence."))
    else:
        print(tr("Le zéro n'est pas confirmé. Ne répète pas la remise à zéro.",
                 "Zero not confirmed. Do not repeat the reset."))
    if cur.status != "ready":
        print(tr("L'imprimante n'est pas prête. Vérifie l'écran.", "Printer is not ready. Check its display."))
    if recoverable:
        print(tr("Retour conditionnel possible avec 4.", "Restore may be possible with 4."))
    elif not restored:
        print(tr("Restauration indisponible ou inutile.", "Restore unavailable or unnecessary."))


class Job(NamedTuple):
    folder: Path
    sn: str
    mode: str
    ref: Snapshot
    before: Snapshot
    op: Path
    reason: str
    changes: dict
    target: bytes


def prepare(p, folder, sn, mode):
    ref = original(folder, sn)
    op = session_dir(folder, "operation")
    before = capture(p, sn, folder, op/"before.json", "before-"+mode)
    report(op/"original-comparison.json", ref.bank, before.bank)
    reason, changes, target = plan(folder, ref, before, mode)
    require(changes, tr("Déjà à la cible. Aucune écriture.", "Already at target. No write."))
    show(before.bank, tr("Avant", "Before"))
    show(target, tr("Objectif immédiat", "Immediate target"))
    for a, v in changes.items():
        print(f"  {a:3d}  (0x{a:04X})    {before.bank[a]:3d} -> {v:3d}")
    return Job(folder, sn, mode, ref, before, op, reason, changes, target)


def confirmed(job):
    if job.mode == "restore":
        phrase = "RESTORE ET-2800"
        print(tr("La restauration peut rétablir E-11. Seuls les octets modifiés et journalisés sont visés.",
                 "Restore may bring back E-11. Only logged, changed bytes will be restored."))
    else:
        phrase = "MAIN ET-2800"
        if job.reason == "overflow":
            print(tr("Confirme uniquement si E-11 est affiché. Ce parcours direct reste expérimental.",
                     "Confirm only if the screen shows E-11. This direct route is experimental."))
        else:
            print(tr("Vérifie que le compteur est remonté après une remise à zéro partielle et un redémarrage.",
                     "Confirm only if the counter rebounded after a partial reset and power cycle."))
        print(tr("Les octets 52 et 53 sont un cumul présumé. La persistance n'est pas garantie.",
                 "Bytes 52 and 53 are a suspected cumulative value. Persistence is unproven."))
        print(tr("Un tampon saturé peut laisser fuir de l'encre. Le bac principal et ses tampons ont-ils été remplacés ?",
                 "A saturated pad can leak. Have the main tray and its pads been replaced?"))
        word = tr("OUI", "YES")
        if input(tr(f"Tape {word} pour confirmer le remplacement > ",
                    f"Type {word} to confirm replacement > ")) != word:
            return False
    print(tr("Une coupure peut empêcher la restauration. Ne débranche rien. Entrée seule annule.",
             "Power loss may prevent recovery. Keep USB and power connected. Enter alone cancels."))
    return input(tr(f"Tape {phrase} pour confirmer > ", f"Type {phrase} to confirm > ")) == phrase


def execute(p, job):
    folder, sn, mode, ref, before, op, reason, changes, target = job
    require(mode in ("restore", "main4") and identify(p, True) == sn and firmware(p) == before.fw,
            tr("Appareil ou micrologiciel différent.", "Device or firmware changed."))
    require(original(folder, sn) == ref and snapshot(folder, op/"before.json", sn, "before-"+mode) == before,
            tr("Sauvegarde modifiée.", "Backup changed."))
    print(tr("Dernier contrôle des 2 048 octets avant écriture.", "Final 2,048-byte check before writing."), flush=True)
    last = bytes(read_cell(p, a) for a in BANK)
    if last != before.bank:
        report(op/"changed-during-confirmation.json", before.bank, last)
        raise Stop(tr("État modifié pendant la confirmation.", "State changed during confirmation."))
    stable(p, sn, last)
    require(device_status(p, sn) == before.status and firmware(p) == ref.fw and
            plan(folder, ref, before, mode) == (reason, changes, target),
            tr("Plan ou état différent.", "Plan or status changed."))
    save_record(op/"plan.json", dict(when=now(), action=mode, backup=ref.sha, before=before.sha,
                                    changes={str(a): v for a, v in changes.items()}))
    if mode == "main4":
        save_record(folder/"reset.json", receipt(ref, folder))
    check_receipt(folder, ref)
    expected = bytearray(last)
    for addr, value in changes.items():
        require(type(addr) is int and addr in MAIN4 and validbyte(value) and
                value == (0 if mode == "main4" else ref.bank[addr]) and
                all(expected[a] == ref.bank[a] for a in PROTECTED),
                tr("Écriture hors profil interdite.", "Out-of-profile write blocked."))
        stable(p, sn, expected)
        if mode == "main4":
            save_record(folder/f"intent-{addr}.json", intent(ref, addr))
        save_record(op/f"start-{addr}.json", dict(when=now(), address=addr, target=value))
        require(read_cell(p, addr) == expected[addr], tr("Valeur modifiée.", "Value changed."))
        p._write_attempted = True
        require(p.write_eeprom(addr, value) is True and read_cell(p, addr) == value,
                tr(f"Écriture {addr} non confirmée.", f"Write {addr} not confirmed."))
        expected[addr] = value
        save_record(op/f"readback-{addr}.json", dict(when=now(), address=addr, verified=value))
        print(tr(f"  Octet {addr} vérifié", f"  Byte {addr} verified"), flush=True)
    stable(p, sn, expected)


def complete(p, job):
    require(p.dry_run and p.write_key is None and identify(p) == job.sn and firmware(p) == job.ref.fw,
            tr("Contrôle final indisponible.", "Final check unavailable."))
    check_receipt(job.folder, job.ref)
    after = capture(p, job.sn, job.folder, job.op/"after.json", "after-"+job.mode)
    matches = report(job.op/"report.json", job.before.bank, after.bank, job.changes)
    show(after.bank, tr("Relecture indépendante", "Independent readback"))
    require(matches and after.bank == job.target and after.fw == job.ref.fw,
            tr("Écart imprévu. Utilise 2 sans réessayer.", "Unexpected changes. Use 2 without retrying."))
    name = "restored.json" if job.mode == "restore" else "reset-confirmed.json"
    save_record(job.folder/name, dict(operation=job.op.name, backup=job.ref.sha, after=after.sha,
                                     verified=list(job.changes), when=now()))
    print(tr("Résultat immédiat conforme. Les deux autres compteurs sont inchangés.",
             "Immediate result matches. The two other counters are unchanged."))


# USB direct de l'ET-2800 sur le pilote WinUSB déjà fourni par Windows.
# Les fonctions du système sont chargées depuis System32. Aucun remplacement de pilote.
import ctypes as C
import time
from contextlib import contextmanager

UTILITY_GUID = "b1ceb704-c9ba-4369-82b7-af7ee754099f"
B, U16, D, H = C.c_ubyte, C.c_uint16, C.c_uint32, C.c_void_p

# The local name tr denotes the USB transport in the D4 routines.
def _usb_text(fr, en, **fields):
    message = tr(fr, en)
    return message.format(**fields) if fields else message

def api(lib, name, result, *args):
    f=getattr(lib,name)
    f.argtypes=list(args)
    f.restype=result
    return f

def windows_lib(name):
    return C.WinDLL(name,use_last_error=True,winmode=0x800)

def utility_paths():
    # Uniquement les interfaces présentes. Le registre peut aussi lister d'anciens appareils.
    cfg=windows_lib("cfgmgr32.dll")
    size=api(cfg,"CM_Get_Device_Interface_List_SizeW",D,C.POINTER(D),H,C.c_wchar_p,D)
    fetch=api(cfg,"CM_Get_Device_Interface_ListW",D,H,C.c_wchar_p,H,D,D)
    cls=(B*16).from_buffer_copy(uuid.UUID(UTILITY_GUID).bytes_le)
    for _ in range(2):
        n=D()
        if size(C.byref(n),cls,None,0) or n.value>1048576: break
        if n.value<2: return []
        buf=C.create_unicode_buffer(n.value)
        if fetch(cls,None,buf,n.value,0)==0:
            return sorted({s.lower() for s in buf[:].split("\0") if
                           re.search(r"#vid_04b8&pid_1187&mi_02#",s,re.I)})
    raise OSError(_usb_text("Énumération WinUSB indisponible.", "Could not list WinUSB devices."))

def file_api():
    dll=windows_lib("kernel32.dll")
    return (api(dll,"CreateFileW",H,C.c_wchar_p,D,D,H,D,D,H),
            api(dll,"CloseHandle",C.c_int,H))

def print_protocol(path):
    # Lecture seule IOCTL_USBPRINT_GET_PROTOCOL. Ne jamais changer le mode de Windows.
    open_dev,close_dev=file_api()
    h=open_dev(path,0,3,None,3,0,None)
    if h in (None,H(-1).value): return None
    try:
        query=api(windows_lib("kernel32.dll"),"DeviceIoControl",C.c_int,H,D,H,D,H,D,H,H)
        protocol,returned=D(),D()
        if query(h,0x220044,None,0,C.byref(protocol),4,C.byref(returned),None) and returned.value==4:
            return protocol.value
        return None
    finally:
        close_dev(h)

class PipeInfo(C.Structure):
    _fields_=[("kind",D),("pipe",B),("max_packet",U16),("interval",B)]

def make_utility(path):
    from epson_usb.backends.base import DeviceInfo,Transport
    from epson_usb.errors import TransportError
    class Utility(Transport):
        name="epson-utility"
        def __init__(self):
            super().__init__()
            self._info=DeviceInfo(backend=self.name,path=path,vendor_id=0x04B8,product_id=0x1187,interface=2)
            self.file=None
            self.usb=H()
            self.timeouts={}
            self.open_dev,self.close_dev=file_api()
            win=windows_lib("winusb.dll")
            def bind(fn,*args): return api(win,"WinUsb_"+fn,C.c_int,*args)
            self.init=bind("Initialize",H,C.POINTER(H))
            self.free=bind("Free",H)
            self.setting=bind("QueryInterfaceSettings",H,B,H)
            self.pipe=bind("QueryPipe",H,B,B,C.POINTER(PipeInfo))
            self.policy=bind("SetPipePolicy",H,B,D,D,H)
            self.rd=bind("ReadPipe",H,B,H,D,C.POINTER(D),H)
            self.wr=bind("WritePipe",H,B,H,D,C.POINTER(D),H)
        def checked(self,ok,stage):
            if not ok: raise TransportError(_usb_text(
                "{stage} : erreur Windows {code}",
                "{stage} failed with Windows error {code}",
                stage=stage, code=C.get_last_error()))
        def open(self):
            if self._opened: return
            h=self.open_dev(path,0xC0000000,3,None,3,0x40000000,None)
            self.checked(h not in (None,H(-1).value),_usb_text(
                "Ouverture EPSON Utility",
                "Opening EPSON Utility"))
            self.file=h
            self.released=False
            try:
                self.checked(self.init(h,C.byref(self.usb)),_usb_text(
                    "Initialisation WinUSB",
                    "Initializing WinUSB"))
                iface=(B*9)()
                self.checked(self.setting(self.usb,0,iface),_usb_text(
                    "Description USB",
                    "Reading the USB descriptor"))
                if iface[2]!=2 or iface[5]!=0xff:
                    raise TransportError(_usb_text(
                        "L'interface USB n'est pas celle de l'utilitaire Epson.",
                        "The USB interface does not belong to EPSON Utility."))
                ports=[]
                for i in range(iface[4]):
                    info=PipeInfo()
                    self.checked(self.pipe(self.usb,0,i,C.byref(info)),_usb_text(
                        "Canaux USB",
                        "Reading USB endpoints"))
                    if info.kind==2 and info.max_packet: ports.append(info.pipe)
                rx=[n for n in ports if n&128]
                tx=[n for n in ports if not n&128]
                if len(rx)!=1 or len(tx)!=1:
                    raise TransportError(_usb_text(
                        "Paire de canaux USB absente ou ambiguë.",
                        "Could not identify a unique pair of USB endpoints."))
                self.rx,self.tx=rx[0],tx[0]
                self._opened=True
            except BaseException:
                self.close()
                raise
        def close(self):
            # Invalider les références avant l'appel pour éviter une double fermeture.
            usb,file=self.usb,self.file
            self.usb,self.file=H(),None
            self._opened=False
            self.timeouts.clear()
            if not usb.value and file is None: return
            failed=[]
            def release(fn,arg,label):
                try:
                    if not fn(arg):
                        failed.append(f"{label} (Windows {C.get_last_error()})")
                except (Exception,KeyboardInterrupt):
                    failed.append(label)
            try:
                if usb.value: release(self.free,usb,"WinUsb_Free")
            finally:
                if file is not None: release(self.close_dev,file,"CloseHandle")
            self.released=not failed
            if failed:
                print(_usb_text("  Libération USB non confirmée :", "  USB release unconfirmed:"),
                      ", ".join(failed),flush=True)
            else:
                print(_usb_text(
                    "  Ressources USB de ce script libérées.",
                    "  This script released its USB resources."),flush=True)
        def timeout(self,pipe,ms):
            if not self._opened: raise TransportError(_usb_text(
                "Session WinUSB fermée.",
                "The WinUSB session is closed."))
            ms=max(1,int(ms))
            if self.timeouts.get(pipe)!=ms:
                value=D(ms)
                self.checked(self.policy(self.usb,pipe,3,4,C.byref(value)),_usb_text(
                    "Délai USB",
                    "Setting the USB timeout"))
                self.timeouts[pipe]=ms
        def read(self,maxlen=1024,timeout_ms=2000):
            # Pendant une conversation, un transfert vide ne consomme pas
            # toute l'attente. Aucun renvoi de la commande qui l'a précédé.
            self.rx_zeros=0
            until=time.monotonic()+max(1,timeout_ms)/1000
            remain=max(1,int(timeout_ms))
            while True:
                data=self.read_once(maxlen,remain)
                if data or self.rx_result!="empty": return data
                self.rx_zeros+=1
                if self.rx_zeros>=3:
                    time.sleep(min(0.010,max(0,until-time.monotonic())))
                remain=int(1000*(until-time.monotonic()))
                if remain<1 or self.rx_zeros>=1024:
                    self.rx_result=_usb_text(
                        "attente terminée sur des transferts USB vides",
                        "timed out while receiving empty USB transfers")
                    return b""
        def read_once(self,maxlen=1024,timeout_ms=2000):
            self.timeout(self.rx,timeout_ms)
            buf=(B*maxlen)()
            n=D()
            if not self.rd(self.usb,self.rx,buf,maxlen,C.byref(n),None):
                err=C.get_last_error()
                if err in (121,1460):
                    self.rx_result=_usb_text("délai Windows {err}", "Windows timeout {err}", err=err)
                    return b""
                self.checked(False,_usb_text("Lecture WinUSB", "WinUSB read"))
            self.rx_result="data" if n.value else "empty"
            return bytes(buf[:n.value])
        def write(self,data,timeout_ms=3000):
            self.timeout(self.tx,timeout_ms)
            buf=(B*len(data)).from_buffer_copy(data)
            n=D()
            self.checked(self.wr(self.usb,self.tx,buf,len(data),C.byref(n),None),_usb_text(
                "Envoi WinUSB",
                "WinUSB write"))
            if n.value!=len(data): raise TransportError(_usb_text(
                "Transmission USB partielle.",
                "Incomplete USB transfer."))
            return n.value
    return Utility()

def trace_d4(direction,event):
    if direction=="enter":
        if event is None:
            status=_usb_text("sans réponse", "no response")
        elif event.psid==event.ssid==0 and event.payload==b"\xc5\x00":
            status=_usb_text("accusé C5 00 confirmé", "C5 00 acknowledgement received")
        elif event.psid==event.ssid==0 and not event.payload:
            status=_usb_text(
                "trame vide, en attente de confirmation par Init",
                "empty frame, awaiting Init confirmation")
        else:
            status=_usb_text("réponse non reconnue", "unrecognized response")
        print(_usb_text("  Entrée D4 :", "  D4 Enter:"),status,flush=True)
    elif direction=="init":
        rev,data=event
        if not data:
            status=_usb_text("sans réponse exploitable", "no usable response")
        elif len(data)>=3 and data[0]==128:
            if data[1]==0 and data[2]==rev:
                status=_usb_text("acceptée", "accepted")
            elif data[1]==2:
                status=_usb_text(
                    "révision proposée 0x{revision:02X}",
                    "suggested revision 0x{revision:02X}",
                    revision=data[2])
            else:
                status=_usb_text("réponse inattendue", "unexpected response")
        else:
            status=_usb_text("réponse inattendue", "unexpected response")
        print(_usb_text(
            "  Initialisation D4 0x{rev:02X} : {status}",
            "  D4 Init 0x{rev:02X}: {status}",
            rev=rev, status=status),flush=True)

def get_path(devices):
    paths={d.path.lower() for d in devices if re.search(
        r"#vid_04b8&pid_1187&mi_01#",d.path,re.I)}
    require(len(paths)==1,_usb_text(
        "Il faut une seule ET-2800 compatible sur USB (VID 04B8, PID 1187). ",
        "Connect exactly one compatible ET-2800 over USB (VID 04B8, PID 1187). ")+DEFAULT_DRIVER)
    return paths.pop()

def d4_control(s, code, ms):
    # Un paquet vide ou une autre réponse en retard ne confirme jamais la commande.
    from time import monotonic
    end=monotonic()+ms/1000
    for _ in range(4):
        remaining=int(1000*(end-monotonic()))
        if remaining<1: break
        reply=s.recv(remaining)
        if reply is None: break
        if reply.psid==reply.ssid==0 and reply.payload[:1]==bytes([code]):
            return reply.payload
    return b""

def open_utility(pr,tr,observe,again):
    """Négociation bornée sur MI_02 uniquement. Aucune commande EPSON-CTRL ici."""
    from epson_usb import Timeouts
    from epson_usb.d4 import D4_ENTER_SEQUENCE, EpsonCtrlSession, parse_packet
    from epson_usb.errors import D4Error
    require(pr.session is None and (not again or (pr.dry_run and pr.write_key is None)),
            _usb_text(
                "Seule l'ouverture d'une nouvelle session de lecture peut être réessayée.",
                "Only a new read-only session can retry the handshake."))
    t=Timeouts(drain_ms=450 if again else 250,enter_ms=4500,
               init_ms=6500 if again else 5000,open_ms=5000,enter_pause_s=0)
    class Session(EpsonCtrlSession):
        # Pendant la négociation seulement, assembler les fragments USB et
        # reconnaître les réponses sur 0/0. Le reste utilise la roue inchangée.
        waiting=None
        def recv(self,timeout_ms=None):
            if self.waiting is None:
                return super().recv(timeout_ms)
            phase={0xc5:_usb_text("Entrée", "Enter"),
                   0x80:"Init",
                   0x81:_usb_text("Ouverture", "OpenChannel")}[self.waiting]
            start=time.monotonic()
            deadline=start+timeout_ms/1000
            zero=empty=late=0
            reason=_usb_text("limite de lectures atteinte", "read limit reached")
            for _ in range(16):
                if self._buf.startswith(b"HTTP/"):
                    raise Stop(_usb_text(
                        "Réponse HTTP sur MI_02. Négociation D4 arrêtée.",
                        "Received HTTP data on MI_02. D4 handshake stopped."))
                if self._buf==b"\x15":
                    raise Stop(_usb_text(
                        "{phase} D4 : réponse négative USB (15).",
                        "D4 {phase}: negative USB response (15).",
                        phase=phase))
                if len(self._buf)>=6:
                    length=int.from_bytes(self._buf[2:4],"big")
                    require(6<=length<=1024,_usb_text(
                        "{phase} D4 : longueur de paquet invalide.",
                        "D4 {phase}: invalid packet length.",
                        phase=phase))
                    decoded=parse_packet(self._buf)
                    if decoded is not None:
                        obj,self._buf=decoded
                        if obj.psid!=0 or obj.ssid!=0:
                            raise Stop(_usb_text(
                                "{phase} D4 : autre canal actif. Ferme les autres utilitaires.",
                                "D4 {phase}: another channel is active. Close the other utilities.",
                                phase=phase))
                        b=obj.payload
                        if not b:
                            if self.waiting==0xc5:
                                # Certains pilotes donnent une trame de contrôle vide.
                                # Elle autorise uniquement la demande de révision.
                                return obj
                            empty+=1
                            continue
                        if b[0]==0x7f and len(b)==4:
                            raise Stop(_usb_text(
                                "{phase} D4 : erreur de protocole 0x{error:02X}.",
                                "D4 {phase}: protocol error 0x{error:02X}.",
                                phase=phase, error=b[3]))
                        if b[0]==0xc5 and b!=b"\xc5\x00":
                            raise Stop(_usb_text(
                                "{phase} D4 : accusé d'entrée refusé ou incomplet.",
                                "D4 {phase}: Enter acknowledgement rejected or incomplete.",
                                phase=phase))
                        if b[0]==self.waiting:
                            if zero or empty or late:
                                print(_usb_text(
                                    "  {phase} D4 récupérée (USB vides {zero}, trames vides {empty}, "
                                    "tardives {late}).",
                                    "  D4 {phase} recovered (empty USB transfers {zero}, empty frames "
                                    "{empty}, late frames {late}).",
                                    phase=phase, zero=zero, empty=empty, late=late))
                            return obj
                        if b in (b"\xc5\x00",b"\x88\x00",b"\x82\x00\x02\x02"):
                            late+=1
                            continue
                        raise Stop(_usb_text(
                            "{phase} D4 : réponse de contrôle inattendue ({size} octets).",
                            "D4 {phase}: unexpected control response ({size} bytes).",
                            phase=phase, size=len(b)))
                remaining=int(1000*(deadline-time.monotonic()))
                if remaining<=0:
                    reason=_usb_text("délai écoulé", "timeout")
                    break
                chunk=tr.read(t.read_max,remaining)
                zero+=tr.rx_zeros
                if chunk:
                    self._buf+=chunk
                else:
                    reason=tr.rx_result
                    break
            elapsed=round(1000*(time.monotonic()-start))
            print(_usb_text(
                "  Diagnostic {phase} D4 : {reason}, {elapsed} ms, USB vides {zero}, trames vides {empty}, "
                "tardives {late}, fragment {size} octet(s).",
                "  D4 {phase} diagnostics: {reason}, {elapsed} ms, empty USB transfers {zero}, empty frames "
                "{empty}, late frames {late}, fragment size {size} bytes.",
                phase=phase, reason=reason, elapsed=elapsed, zero=zero, empty=empty, late=late,
                size=len(self._buf)),flush=True)
            if self._buf:
                raise Stop(_usb_text(
                    "{phase} D4 : réponse partielle. Aucun contenu USB affiché.",
                    "D4 {phase}: partial response. USB contents withheld.",
                    phase=phase))
            return None
    s=Session(tr,read_key=pr.read_key,write_key=pr.write_key,timeouts=t,trace=observe)
    initialized=False
    try:
        print(_usb_text(
            "  Canaux WinUSB : sortie 0x{tx:02X}, entrée 0x{rx:02X}.",
            "  WinUSB endpoints: OUT 0x{tx:02X}, IN 0x{rx:02X}.",
            tx=tr.tx, rx=tr.rx),flush=True)
        check_input(tr,t)
        tr.write(D4_ENTER_SEQUENCE,t.write_ms)
        s.waiting=0xc5
        entry=s.recv(t.enter_ms)
        if entry is None:
            observe("enter",None)
            raise D4Error(_usb_text("Aucune trame d'entrée.", "No Enter frame received."))
        # Pas de pause ni d'affichage bloquant entre la réponse et l'Init.
        rev=0x10 if again else 0x20
        for step in range(2):
            s.waiting=0x80
            s.send(0,0,bytes((0x00,rev)),credit=1)
            if step==0: observe("enter",entry)
            packet=s.recv(t.init_ms)
            answer=packet.payload if packet is not None else b""
            if answer==bytes([0x80,0,rev]):
                s.rev=rev
                initialized=True
            observe("init",(rev,answer))
            if not answer: raise D4Error(_usb_text(
                "Pas de réponse d'initialisation.",
                "No Init response received."))
            require(len(answer)==3,_usb_text(
                "Init D4 : réponse de longueur inattendue.",
                "D4 Init: unexpected response length."))
            if answer[1]==0 and answer[2]==rev:
                break
            if step==0 and rev==0x20 and answer==b"\x80\x02\x10":
                rev=0x10
                continue
            if answer[1] in (0x01,0x0b):
                raise Stop(_usb_text(
                    "Init D4 : appareil occupé (0x{result:02X}). Attends la fin des opérations.",
                    "D4 Init: device busy (0x{result:02X}). Wait until current operations finish.",
                    result=answer[1]))
            raise Stop(_usb_text(
                "Init D4 : révision non validée (résultat 0x{result:02X}).",
                "D4 Init: revision rejected (result 0x{result:02X}).",
                result=answer[1]))
        else: raise D4Error(_usb_text("Révision non confirmée.", "Revision unconfirmed."))
        s.rev=rev
        s.waiting=0x81
        # Utiliser le format OpenChannel de la version 0.1.2 vérifiée.
        s._open_channel()
        s.waiting=None
        s.connected=True
        pr.session=s
        pr.revision=rev
    except BaseException:
        try:
            if initialized:
                finish_d4(s,s.connected)
        finally:
            s.close()
        raise


def finish_d4(s,channel_open,allow_exit=True):
    """Appelé exclusivement après un Init confirmé par notre propre session."""
    if getattr(s,"_closing_d4",False): return False
    s._closing_d4=True
    if hasattr(s,"waiting"): s.waiting=None
    def end_command(cmd, expected):
        try:
            s.send(0,0,cmd,credit=1)
            return d4_control(s,expected[0],1500)==expected
        except (Exception,KeyboardInterrupt):
            # Une fermeture manquée ne doit pas masquer l'erreur de l'opération.
            return False
    channel_ok=not channel_open
    if channel_open:
        close=b"\x02\x02\x02"+(b"\x00" if s.rev==0x10 else b"")
        channel_ok=end_command(close,b"\x82\x00\x02\x02")
    s._channel_ack=channel_ok
    # IEEE 1284.4 §5.3.2 : Exit termine la conversation, même s'il reste un
    # canal ouvert. Pas de sortie forcée sur une écriture non confirmée.
    exited=False
    if channel_ok or allow_exit:
        exited=end_command(b"\x08",b"\x88\x00")
    if channel_open:
        print(_usb_text("  Fermeture EPSON-CTRL (CloseChannel) :", "  Closing EPSON-CTRL (CloseChannel):"),
              _usb_text("confirmée.", "confirmed.") if channel_ok else _usb_text("non confirmée.", "unconfirmed."))
    else:
        print(_usb_text(
            "  Ouverture du canal non confirmée. Sortie de la session initialisée.",
            "  Channel opening unconfirmed. Exiting the initialized session."))
    if exited:
        print(_usb_text("  Fin de session D4 confirmée. (Exit)", "  D4 session closed. (Exit)"),flush=True)
    elif channel_ok or allow_exit:
        print(_usb_text(
            "  Fermeture D4 non confirmée (Exit). Aucune relance de l'opération.",
            "  D4 closure unconfirmed (Exit). The operation will not be retried."),flush=True)
    else:
        print(_usb_text(
            "  Fermeture D4 non confirmée. Pas de sortie forcée après une tentative d'écriture dont le "
            "résultat reste incertain.",
            "  D4 closure unconfirmed. Skipping forced exit because the write outcome is uncertain."),flush=True)
    return exited

def check_input(tr,t):
    # Avant Enter, un transfert de zéro octet suffit à établir que la lecture
    # n'a livré aucune donnée. Ne jamais envoyer Exit dans cette phase.
    total=0
    start=time.monotonic()
    for n in range(64):
        ms=int(1000*(1.0-(time.monotonic()-start)))
        if ms<1: break
        data=tr.read_once(t.read_max,min(ms,t.drain_ms))
        if not data:
            end=_usb_text("lecture de 0 octet", "zero-byte read") if tr.rx_result=="empty" else _usb_text(
                "aucune donnée dans le délai",
                "no data before the timeout")
            print(_usb_text(
                "  Avant D4 : {n} transfert(s) non vide(s), {total} octet(s), {end}.",
                "  Before D4: {n} non-empty transfers, {total} bytes, {end}.",
                n=n, total=total, end=end),flush=True)
            return
        total+=len(data)
    raise Stop(_usb_text(
        "Avant D4 : {count} transfert(s) non vide(s), {total} octet(s). Aucune pause observée dans le "
        "trafic. Aucune commande D4 envoyée. Ferme les utilitaires d'impression et de numérisation avant un "
        "autre essai.",
        "Before D4: {count} non-empty transfers, {total} bytes. Traffic did not stop. No D4 command was "
        "sent. Close printing and scanning utilities before trying again.",
        count=n+1 if ms>=1 else n, total=total))

def usb_endpoints():
    from epson_usb import find_devices
    try:
        utility=utility_paths()
    except OSError:
        utility=[]
        print(_usb_text("Liste EPSON Utility non disponible.", "Could not list EPSON Utility devices."))
    printers=[d for d in find_devices(backends=["usbprint"]) if re.search(
        r"#vid_04b8&pid_1187&mi_01#",d.path,re.I)]
    require(len(utility)<=1 and len({p.path.lower() for p in printers})<=1,
            _usb_text(
                "Plusieurs ET-2800 répondent. Laisse uniquement l'imprimante concernée branchée.",
                "Multiple ET-2800 devices responded. Leave only the target printer connected."))
    require(utility or printers,_usb_text(
        "Aucune ET-2800 détectée sur USB. ",
        "No ET-2800 detected over USB. ")+DEFAULT_DRIVER)
    return utility,printers

@contextmanager
def session_usb(writable, test_only=False, *, preparing=False, strict_close=False):
    from epson_usb import EpsonUsbPrinter,Timeouts
    from epson_usb.errors import D4Error,EpsonUsbError
    require(not (preparing and (writable or test_only)),_usb_text(
        "Mode de préparation invalide.",
        "Invalid preparation mode."))
    utility,printers=usb_endpoints()
    if test_only:
        require(not writable and utility,_usb_text(
            "Le test du canal est limité à EPSON Utility (MI_02) en lecture seule.",
            "Channel testing requires EPSON Utility (MI_02) in read-only mode."))
    retry=False
    answered=False
    def observe(direction,event):
        nonlocal retry,answered
        if direction=="enter":
            answered=answered or event is not None
            retry=event is None
        if direction=="init": retry=not event[1]
        if direction=="open": retry=False
        trace_d4(direction,event)
    for attempt in ("direct","retry","print"):
        direct=attempt!="print"
        if direct and not utility: continue
        if attempt=="retry":
            if writable or preparing or not retry: continue
            print(_usb_text(
                "  Nouvel essai en lecture seule dans 3 secondes sur EPSON Utility (MI_02).",
                "  Retrying in read-only mode in 3 seconds on EPSON Utility (MI_02)."),flush=True)
            time.sleep(3)
            fresh,newprinters=usb_endpoints()
            require(fresh==utility,_usb_text(
                "Interface USB différente. Rebranche la même imprimante, puis relance le contrôle.",
                "The USB interface changed. Reconnect the same printer and repeat the check."))
            printers=newprinters
        if not direct:
            if test_only: break
            if not printers: continue
            if answered:
                print(_usb_text(
                    "  Trafic reçu sur EPSON Utility. Aucun envoi sur le port d'impression.",
                    "  EPSON Utility responded. No data sent to the print port."))
                break
        tr=pr=None
        name="EPSON Utility (MI_02)" if direct else _usb_text("USB impression (MI_01)", "USB printing (MI_01)")
        print(_usb_text("Connexion par", "Connecting via"),name,flush=True)
        try:
            if direct:
                tr=make_utility(utility[0])
                tr.open()
                args={"transport":tr}
            else:
                path=get_path(printers)
                protocol=print_protocol(path)
                if protocol!=2:
                    print(_usb_text(
                        "  Mode USB non confirmé comme bidirectionnel. Aucun message D4 envoyé à ce port.",
                        "  Could not confirm bidirectional USB mode. No D4 message sent to this port."))
                    continue
                print(_usb_text("  Mode USB bidirectionnel confirmé.", "  Bidirectional USB mode confirmed."))
                args={"device":path,"backend":"usbprint"}
            pr=EpsonUsbPrinter(**args,read_key=(0x4A,0x36),
                               write_key=b"Nbsjcbzb" if writable else None,
                               dry_run=not writable,auto_open=False,trace=observe,
                               timeouts=Timeouts(enter_ms=4500,init_ms=5000,open_ms=5000,enter_pause_s=0.4))
            if direct:
                open_utility(pr,tr,observe,attempt=="retry")
            else:
                pr.open()
        except (EpsonUsbError,OSError) as exc:
            if pr is not None: pr.close()
            if tr is not None: tr.close()
            retry=attempt=="direct" and retry and isinstance(exc,D4Error)
            cause=type(exc).__name__
            if isinstance(exc,OSError): cause+=f" (Windows {getattr(exc,'winerror',None)})"
            elif _usb_text("erreur Windows", "Windows error") in str(exc): cause+=" "+str(exc)[:80]
            print(_usb_text("  Liaison non établie :", "  Connection failed:"),cause)
            if tr is not None and getattr(tr,"released",True) is False:
                raise Stop(_usb_text(
                    "Libération locale non confirmée. Aucun nouvel essai automatique.",
                    "Could not confirm release of local resources. Automatic retry disabled."))
            if (writable or preparing) and direct and pr is not None:
                # Pas de deuxième négociation après une tentative D4 en mode écriture.
                break
            continue
        except BaseException:
            if pr is not None: pr.close()
            if tr is not None: tr.close()
            raise
        # Le traitement est hors du bloc d'essai. Aucune reprise après ce point.
        completed=False
        exited=False
        closed=False
        try:
            print(_usb_text("  Liaison D4 établie.", "  D4 connection established."),flush=True)
            pr._write_attempted=False
            yield pr
            completed=True
        finally:
            try:
                s=pr.session
                if s is not None and s.connected and s.rev in (0x10,0x20):
                    exited=finish_d4(s,True,allow_exit=completed or not getattr(pr,"_write_attempted",True))
                    closed=getattr(s,"_channel_ack",False)
            finally:
                # WinUsb_Free et CloseHandle après la tentative de sortie D4.
                try:
                    pr.close()
                finally:
                    if tr is not None: tr.close()
        if strict_close:
            require(closed and exited and (tr is None or tr.released),
                    _usb_text(
                        "Fermeture USB ou D4 non confirmée. Utilise le choix 2. Ne répète pas l'intervention.",
                        "Could not confirm USB or D4 closure. Use option 2. Do not repeat the operation."))
        if preparing:
            require(closed and exited and (tr is None or tr.released),
                    _usb_text(
                        "Fermeture de la session de lecture non confirmée. Arrêt avant la confirmation. "
                        "Utilise le choix 7.",
                        "Could not confirm closure of the read-only session. Stopped before confirmation. "
                        "Use option 7."))
        if test_only:
            require(closed and exited and tr is not None and tr.released,
                    _usb_text(
                        "Test de fermeture incomplet. Aucune commande de compteur envoyée.",
                        "Closure test incomplete. No counter command sent."))
            print(_usb_text(
                "Test de liaison terminé. Sortie D4 et libération USB confirmées.",
                "Connection test complete. D4 exit and USB release confirmed."))
        return
    if strict_close:
        raise Stop(_usb_text(
            "Nouvelle liaison D4 indisponible. Conserve le dossier. Vérifie avec le choix 2 sans répéter "
            "l'intervention.",
            "Could not reconnect to D4. Keep the entire folder. Verify with option 2 without repeating the "
            "operation."))
    raise Stop(_usb_text(
        "Liaison D4 indisponible. Aucune lecture ni modification des compteurs. Conserve la sauvegarde. Note "
        "les lignes Entrée, Diagnostic et Initialisation D4. Ne lance pas de remise à zéro.",
        "D4 unavailable. No counters were read or changed. Keep the backup. Note the D4 Enter, diagnostics "
        "and Init messages. Do not attempt a reset."))


def demo():
    # Entirely synthetic. No USB, no snapshot and no maintenance command.
    data = bytearray(len(BANK))
    data[48:50] = (4080).to_bytes(2, "little")
    data[52:54] = (8000).to_bytes(2, "little")
    data[50], data[252] = 32, 42
    show(data, tr("DÉMO • Données fictives. Aucun accès à une imprimante.",
                  "DEMO • Synthetic data. No printer access."))
    print(tr("Exemple de remontée. Le choix 2 compare une sauvegarde aux valeurs de l'imprimante.",
             "Example of a rebound. Option 2 compares a backup with the printer's readings."))
    for addr in changes_for(data):
        data[addr] = 0
    show(data, tr("Objectif simulé. Le micrologiciel peut réagir autrement.",
                  "Simulated target. Actual firmware behavior can differ."))


def run(wheel, base, mode):
    import msvcrt
    require(mode in ("backup", "verify", "main4", "restore", "diagnostic", "channel"),
            tr("Action inconnue.", "Unknown action."))
    require(digest(wheel.read_bytes()) == WHEEL, tr("Module USB invalide.", "Invalid USB package."))
    sys.path.insert(0, str(wheel))
    from epson_usb import __version__
    require(__version__ == "0.1.2", tr("Version USB différente.", "Unexpected USB package version."))
    base.parent.mkdir(parents=True, exist_ok=True)
    if mode != "channel":
        base.mkdir(exist_ok=True)
    require(not link(base) and not link(base.parent), tr("Dossier redirigé.", "Redirected backup directory."))
    # Same local lock as V3. No parallel sessions under this Windows account.
    with (base.parent/"session.lock").open("a+b") as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise Stop(tr("Autre session en cours ou dossier bloqué.", "Session or folder locked."))
        if mode == "channel":
            with session_usb(False, test_only=True):
                print(tr("Test du canal D4 uniquement.", "Testing D4 channel only."))
            return
        changing = mode in ("main4", "restore")
        writer = None
        try:
            with session_usb(False, preparing=changing) as p:
                sn = identify(p, diagnostic=True)
                if mode == "diagnostic":
                    values = read_cells(p, STAMP)
                    stable(p, sn, values)
                    show(values, tr("Lecture seule", "Read only"))
                    try:
                        scenario = eligibility(values, device_status(p, sn))
                    except Stop as exc:
                        print(str(exc))
                    else:
                        print(tr("Scénario possible", "Possible scenario"),
                              tr("E-11", "E-11") if scenario == "overflow" else tr("remontée", "rebound"))
                    return
                if mode == "backup":
                    backup(p, sn, base)
                    return
                folder = choose(base, sn, mode)
                if mode == "verify":
                    verify(p, folder, sn)
                    return
                job = prepare(p, folder, sn, mode)
            if not confirmed(job):
                print(tr("Annulé sans écriture.", "Cancelled without writing."))
                return
            with session_usb(True, strict_close=True) as writer:
                execute(writer, job)
            print(tr("Contrôle indépendant en lecture seule.", "Independent read-only check."))
            with session_usb(False, strict_close=True) as reader:
                complete(reader, job)
            print(tr("Redémarre avec le bouton, puis choisis 2 et le même dossier avant d'imprimer.",
                     "Use the power button to restart, then choose 2 and the same folder before printing."))
        except (Exception, KeyboardInterrupt):
            if changing and writer is not None and getattr(writer, "_write_attempted", True):
                print(tr("Écriture tentée. Ne répète pas l'opération. Conserve le dossier et utilise 2.",
                         "Write attempted. Do not repeat. Keep the folder and use 2."))
            else:
                print(tr("Aucune commande d'écriture envoyée.", "No counter write command sent."))
            raise


def main(args):
    if len(args) != 4:
        return 2
    wheel, base, mode, language = args
    set_language(language)
    if mode != "demo":
        print(tr("Waste Ink Reset — Dracip Seluj · Avant toute intervention payante, informe le client que le logiciel est gratuit. Seuls les services et les pièces peuvent être facturés.",
                 "Waste Ink Reset — Dracip Seluj · Before paid work, tell the customer the software is free of charge. Only services and parts may be billed."), flush=True)
    try:
        if mode == "demo":
            demo()
        else:
            run(Path(wheel), Path(base), mode)
    except (EOFError, KeyboardInterrupt):
        print(tr("Opération interrompue.", "Operation interrupted."))
        return 2
    except Stop as exc:
        print(tr("Arrêt.", "Stopped."), str(exc))
        return 2
    except Exception as exc:
        print(tr("Opération non confirmée.", "Operation not confirmed."), type(exc).__name__)
        print(DEFAULT_DRIVER)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
