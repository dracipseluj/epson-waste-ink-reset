**English** · [Français](README.fr.md) · [Evidence and limitations](docs/validation.md) · [Changelog](CHANGELOG.md)

# Waste Ink Reset for Epson ET-2800

**4.0.0-rc.2 · Windows x64 · USB · Experimental release candidate**

Read the three waste ink counters, save a private backup and compare readings after maintenance. Only the main waste pad counter has a reset option.

> **Start with the demo.** You can also inspect the counters without changing them. A reset cannot remove ink. If you have not replaced the main tray and its pads, use the read-only options only. Saturated pads can leak ink. An interrupted write can leave the printer in a state this tool cannot restore.

For E-11, see [Epson Canada’s ET-2800 status codes](https://epson.ca/faq/SPT_C11CJ66202~faq-00007f1-et2800_2803?faq_cat=faq-8796127406156). Epson directs users to support. This is an independent project without Epson endorsement.

The hardware evidence comes from one ET-2800 running V3.9 after an earlier partial reset. V4 has been tested with simulated devices. The direct E-11 path and targeted recovery still need physical validation.

## Free software access and paid repairs

Waste Ink Reset — Dracip Seluj. The [project licence](LICENSE) permits use, modification and free redistribution of the covered material. Resale, paid keys and subscriptions to access the software are prohibited. Third-party rights remain separate.

**Repair providers** — Before using the software for each paid job, inform the customer orally or in writing in a language they understand. Use this notice or a clear equivalent.

> Waste Ink Reset is free of charge. You are not charged for the software, its licence or its activation. Any charges cover services performed and parts supplied.

You may charge for diagnostics, travel, labour and parts. If you list the software on an estimate or invoice, use a line such as “Waste Ink Reset — free of charge ($0.00)”. Showing the reminder only to the technician does not fulfil the customer notice requirement.

Menu option `A` displays the notice and `C` displays the licence and third-party terms. The following commands also work without a printer, Python or any downloads.

```powershell
.\Epson-ET2800-E11.ps1 -Language en -CustomerNotice
.\Epson-ET2800-E11.ps1 -License
```

## Try it without a printer

Use Windows PowerShell 5.1 or PowerShell 7 on Windows x64. Open PowerShell in the appropriate folder.

- **Prepared archive** — Extract the ZIP and enter `dist`. Its `Epson-ET2800-E11.ps1` contains the whole program.
- **Standalone download** — Adjust the filename below if your file has a version suffix.
- **Source checkout** — Keep `Epson-ET2800-E11.ps1`, `entretien.py`, `LICENSE` and `THIRD_PARTY.md` together at the root. [Build instructions](CONTRIBUTING.md) explain how to generate `dist`.

Compare the standalone script digest with the release checksum. The digest in `dist/SHA256SUMS` applies only to the standalone script. The source launcher has a different digest.

```powershell
Get-FileHash .\Epson-ET2800-E11.ps1 -Algorithm SHA256
.\Epson-ET2800-E11.ps1 -Language en -Demo
```

The demo uses synthetic readings and never opens USB. If needed, the launcher asks before downloading portable Python 3.13.14 from python.org and, for USB actions, epson-usb 0.1.2 from PyPI. Together they use about 11 MB. Archives are cached under `%LOCALAPPDATA%\Entretien-ET2800\Modules-v2` and checked against pinned SHA-256 digests on each use. The launcher requires no administrator privileges or driver replacement. If Windows blocks the script, follow your device’s execution policy.

## Read the counters and make a backup

Connect **one ET-2800** directly by USB. Close Epson utilities and let print jobs finish. Keep the power and USB cables connected. Wi-Fi and other models, including ET-2803, are unsupported.

```powershell
.\Epson-ET2800-E11.ps1 -Language en
```

| Choice | Action |
| --- | --- |
| `A` / `C` | Display the customer notice or the licence and sources |
| `D` | Simulate readings without USB |
| `7` | Test EPSON Utility connection and release without reading counters |
| `5` | Read all three counters and the estimated cumulative value |
| `1` | Save 2,048 bytes after two matching reads |
| `2` | Compare a selected backup with two fresh reads |
| `6` | Open private records in File Explorer |
| `9` | Preview a main pad reset and request confirmation |
| `4` | Preview a targeted restore and request confirmation |
| `L` / `0` | Switch language or quit |

1. Select `5`. If your printer already works normally after servicing, skip further resets when trying V4.
2. Select `1` and note the folder name. Each double read can take several minutes. Do not print or clean during maintenance.
3. Select `2` and choose that same folder. List numbers can change as the set of eligible backups changes. Before a reset, look for an exact match with 2,048 bytes compared and zero differences.

## After replacing the main tray and pads

Option `9` previews the current values, targets and proposed byte changes. Press Enter at confirmation to cancel. Proceed only when the display shows E-11 or you observed a rebound after a prior partial reset and a power cycle. The tool also applies [strict technical checks](docs/validation.md) and may decline to write.

After confirmation, the tool reconnects, reads all 2,048 bytes again and checks every write. It opens a third session for independent verification. If the immediate result matches, restart the printer using its power button. Before printing, run `2` with the same folder. Check the printer display, the main reading and both other counters. V4 cannot detect a power cycle.

**If anything is interrupted or uncertain**, keep the entire folder. Do not repeat the write. Wait for the printer to become idle, reconnect and use `2`. For a blocked connection close competing utilities and try `7`. If E-11 persists or readings are inconsistent, stop and contact support.

Option `4` can restore only main pad bytes with matching journal entries. Printer activity, a firmware change or missing files can prevent recovery. Restoring previous values may bring back E-11.

## Privacy and scope

Safeguard the entire `%LOCALAPPDATA%\Entretien-ET2800\Backups-v4` folder. The files contain the device serial number and other printer-specific data in clear text. **Never include them in an issue.** V2 and V3 backups remain separate. The snapshot covers one 2,048-byte memory region. It cannot restore the whole printer or undo previous printing.

[Report a problem](CONTRIBUTING.md) · [Components and sources](THIRD_PARTY.md)

Experimental candidate. The [licensing review](docs/licensing-review.md) describes open questions about third-party rights relating to the ET-2800 device profile.
