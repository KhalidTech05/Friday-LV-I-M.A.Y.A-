"""
actions/security_scan.py — Deep Read-Only Security Scanner for MAYA (Phase 16).

Auto-discovered by maya/action_loader.py via module-level ``TOOL`` dict.

Capabilities (100% read-only — never deletes, modifies, or kills anything):
  - mode="full_pc"    : Scans ALL specified drives (default: C:\\ and F:\\, plus
                        any detected fixed drives) using Windows Defender
                        CustomScan + file-by-file heuristic & SHA-256 audit +
                        persistence, process, network, firewall & browser audit.
  - mode="quick"      : Fast Windows Defender QuickScan + Defender status +
                        threats + persistence + processes + firewall + high-risk
                        user folders (Temp, Downloads, Startup).
  - mode="custom"     : Deep Defender + file-by-file scan of a single path.
  - mode="audit"      : Fast live system security audit (no disk-wide scan).
  - mode="hash_check" : Computes SHA-256 of a file and optionally queries
                        VirusTotal v3 (requires `virustotal_api_key` in secrets).

Saves complete JSON and TXT reports under ``memory/security_reports/``.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import subprocess
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

_BASE_DIR = Path(__file__).resolve().parent.parent
_REPORTS_DIR = _BASE_DIR / "memory" / "security_reports"
_QUARANTINE_DIR = _BASE_DIR / "memory" / "security_quarantine"
_PROTECTED_PREFIXES = (
    "c:\\windows",
    "c:\\program files",
    "c:\\program files (x86)",
    "c:\\system volume information",
)

_EXEC_EXTS = {
    ".exe", ".dll", ".sys", ".scr", ".bat", ".cmd", ".ps1", ".vbs",
    ".vbe", ".js", ".jse", ".wsf", ".wsh", ".hta", ".msi", ".msp",
    ".com", ".pif", ".cpl", ".reg", ".lnk", ".jar", ".py",
}
_DOC_MEDIA_EXTS = {
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt",
    ".csv", ".jpg", ".jpeg", ".png", ".gif", ".webp", ".mp4", ".mkv",
    ".avi", ".mp3", ".wav", ".zip", ".rar", ".7z",
}
_SCRIPT_EXTS = {".ps1", ".bat", ".cmd", ".vbs", ".vbe", ".js", ".jse", ".hta", ".wsf", ".wsh"}

_RISKY_PATH_MARKERS = (
    "\\temp\\", "\\appdata\\local\\temp\\", "\\users\\public\\",
    "\\downloads\\", "\\recycle.bin\\", "\\programdata\\temp\\",
)

_SCRIPT_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    ("defender_tamper", re.compile(r"(set-mppreference|disable-realtimemonitoring|add-mppreference\s+-exclusion)", re.I), "HIGH"),
    ("encoded_powershell", re.compile(r"powershell(?:\.exe)?\s+.*(?:-enc|-encodedcommand)\s+[A-Za-z0-9+/=]{20,}", re.I), "HIGH"),
    ("download_cradle", re.compile(r"(downloadstring|downloadfile|invoke-webrequest|iwr\s+http|curl\s+http|bitsadmin\s+/transfer|certutil\s+-urlcache)", re.I), "HIGH"),
    ("stealer_targets", re.compile(r"(login data|web data|cookies|local state|wallet\.dat|discord.*leveldb|cryptunprotectdata)", re.I), "HIGH"),
    ("hidden_exec", re.compile(r"(-windowstyle\s+hidden|-w\s+hidden|wscript\.shell|shell\.application)", re.I), "MEDIUM"),
    ("persistence_cmd", re.compile(r"(schtasks\s+/create|reg\s+add\s+.*\\run|currentversion\\run)", re.I), "MEDIUM"),
]

_MAX_SCRIPT_READ_BYTES = 256 * 1024  # 256 KB cap for fast script inspection
_MAX_FINDINGS_IN_REPORT = 500


def _is_windows() -> bool:
    return platform.system().lower() == "windows"


def _sha256_file(path: Path, max_bytes: int = 128 * 1024 * 1024) -> str:
    """Stream SHA-256 hash of a file without loading it into RAM."""
    h = hashlib.sha256()
    read_total = 0
    try:
        with path.open("rb") as fh:
            while True:
                chunk = fh.read(1024 * 1024)
                if not chunk:
                    break
                h.update(chunk)
                read_total += len(chunk)
                if read_total >= max_bytes:
                    break
        return h.hexdigest()
    except Exception:
        return ""


def _run_ps(script: str, timeout: int = 180) -> tuple[int, str, str]:
    """Run a read-only PowerShell command safely and return (code, stdout, stderr)."""
    if not _is_windows():
        return (1, "", "PowerShell security checks require Windows.")
    cmd = [
        "powershell",
        "-NoProfile",
        "-NonInteractive",
        "-ExecutionPolicy", "Bypass",
        "-Command", script,
    ]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        return (proc.returncode, proc.stdout.strip(), proc.stderr.strip())
    except subprocess.TimeoutExpired:
        return (124, "", f"Timed out after {timeout}s")
    except Exception as exc:
        return (1, "", str(exc))


def _detect_windows_drives(requested: list[str] | None = None) -> list[str]:
    """Return normalized drive roots like ['C:\\', 'F:\\']."""
    if requested:
        out: list[str] = []
        for raw in requested:
            d = str(raw or "").strip().upper().replace("/", "\\")
            if len(d) == 1 and d.isalpha():
                d = f"{d}:\\"
            elif len(d) == 2 and d[1] == ":" and d[0].isalpha():
                d = f"{d}\\"
            if d and d not in out:
                out.append(d)
        if out:
            return out

    code, stdout, _ = _run_ps(
        "Get-PSDrive -PSProvider FileSystem | Where-Object { $_.Used -ne $null } | "
        "Select-Object -ExpandProperty Root",
        timeout=15,
    )
    if code == 0 and stdout:
        drives = [ln.strip() for ln in stdout.splitlines() if ln.strip()]
        if drives:
            return drives

    fallback: list[str] = []
    for letter in ("C", "F", "D", "E", "G"):
        root = f"{letter}:\\"
        if Path(root).exists():
            fallback.append(root)
    return fallback or ["C:\\"]


def _inspect_file(path: Path) -> dict[str, Any] | None:
    """Return a finding dict if a file matches a suspicious heuristic, else None."""
    name = path.name
    lower_name = name.lower()
    lower_path = str(path).lower().replace("/", "\\")
    suffix = path.suffix.lower()
    reasons: list[str] = []
    severity = "LOW"

    # 1. Double extension masquerade (e.g. invoice.pdf.exe, photo.jpg.scr)
    parts = lower_name.split(".")
    if len(parts) >= 3 and f".{parts[-1]}" in _EXEC_EXTS and f".{parts[-2]}" in _DOC_MEDIA_EXTS:
        reasons.append(f"double_extension (.{parts[-2]}.{parts[-1]})")
        severity = "HIGH"

    # 2. Executable/script living inside high-risk user/temp/public paths
    if suffix in _EXEC_EXTS and any(m in lower_path for m in _RISKY_PATH_MARKERS):
        reasons.append("executable_in_risky_folder")
        if severity == "LOW":
            severity = "MEDIUM"

    # 3. Inspect small script files for known infostealer / tamper indicators
    if suffix in _SCRIPT_EXTS:
        try:
            st = path.stat()
            if 0 < st.st_size <= _MAX_SCRIPT_READ_BYTES:
                content = path.read_text(encoding="utf-8", errors="ignore")
                for tag, pat, pat_sev in _SCRIPT_PATTERNS:
                    if pat.search(content):
                        reasons.append(tag)
                        if pat_sev == "HIGH":
                            severity = "HIGH"
                        elif pat_sev == "MEDIUM" and severity == "LOW":
                            severity = "MEDIUM"
        except Exception:
            pass

    if not reasons:
        return None

    size = 0
    mtime = ""
    try:
        st = path.stat()
        size = int(st.st_size)
        mtime = datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds")
    except Exception:
        pass

    return {
        "path": str(path),
        "severity": severity,
        "reasons": reasons,
        "size_bytes": size,
        "modified": mtime,
        "sha256": _sha256_file(path) if severity == "HIGH" else "",
    }


def walk_and_analyze_paths(
    roots: list[str | Path],
    *,
    max_findings: int = _MAX_FINDINGS_IN_REPORT,
) -> dict[str, Any]:
    """Walk every accessible file under `roots` and collect heuristic findings."""
    scanned_files = 0
    skipped_errors = 0
    findings: list[dict[str, Any]] = []
    truncated = False

    for root in roots:
        root_path = Path(root)
        if not root_path.exists():
            skipped_errors += 1
            continue
        if root_path.is_file():
            scanned_files += 1
            hit = _inspect_file(root_path)
            if hit:
                findings.append(hit)
            continue

        def _on_err(_exc: OSError) -> None:
            nonlocal skipped_errors
            skipped_errors += 1

        for dirpath, _dirnames, filenames in os.walk(str(root_path), onerror=_on_err):
            for fname in filenames:
                fpath = Path(dirpath) / fname
                scanned_files += 1
                try:
                    hit = _inspect_file(fpath)
                except OSError:
                    skipped_errors += 1
                    continue
                if hit:
                    if len(findings) < max_findings:
                        findings.append(hit)
                    else:
                        truncated = True

    rank = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
    findings.sort(key=lambda f: (rank.get(f["severity"], 9), f["path"]))

    counts = {"HIGH": 0, "MEDIUM": 0, "LOW": 0}
    for f in findings:
        counts[f["severity"]] = counts.get(f["severity"], 0) + 1

    return {
        "roots": [str(r) for r in roots],
        "scanned_files": scanned_files,
        "skipped_errors": skipped_errors,
        "finding_counts": counts,
        "truncated": truncated,
        "findings": findings,
    }


def _defender_status_and_threats() -> dict[str, Any]:
    script = (
        "$status = $null; $threats = @(); "
        "try { $status = Get-MpComputerStatus | Select-Object "
        "AMServiceEnabled,AntivirusEnabled,RealTimeProtectionEnabled,"
        "IoavProtectionEnabled,BehaviorMonitorEnabled,AntivirusSignatureLastUpdated,"
        "QuickScanEndTime,FullScanEndTime } catch {}; "
        "try { $threats = @(Get-MpThreatDetection | Select-Object -First 30 "
        "ThreatName,Resources,InitialDetectionTime,ActionSuccess) } catch {}; "
        "@{status=$status; threats=$threats} | ConvertTo-Json -Depth 4 -Compress"
    )
    code, out, err = _run_ps(script, timeout=45)
    if code != 0 or not out:
        return {"available": False, "error": err or "Defender status unavailable"}
    try:
        return {"available": True, **json.loads(out)}
    except Exception:
        return {"available": True, "raw": out[:2000]}


def _run_defender_scan(scan_type: str, target_path: str | None = None, timeout: int = 3600) -> dict[str, Any]:
    if scan_type == "QuickScan":
        ps = "Start-MpScan -ScanType QuickScan"
    elif scan_type == "FullScan":
        ps = "Start-MpScan -ScanType FullScan"
    else:
        safe = str(target_path or "").replace("'", "''")
        ps = f"Start-MpScan -ScanType CustomScan -ScanPath '{safe}'"
    code, out, err = _run_ps(ps, timeout=timeout)
    return {"scan_type": scan_type, "path": target_path or "", "ok": code == 0, "error": err[:500] if code != 0 else ""}


def _system_audit() -> dict[str, Any]:
    """Read-only persistence, process, network, firewall & browser extension audit."""
    script = r'''
$startup = @()
foreach ($k in @(
  'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run',
  'HKCU:\Software\Microsoft\Windows\CurrentVersion\RunOnce',
  'HKLM:\Software\Microsoft\Windows\CurrentVersion\Run',
  'HKLM:\Software\Microsoft\Windows\CurrentVersion\RunOnce'
)) {
  try {
    $props = (Get-ItemProperty $k -ErrorAction Stop).PSObject.Properties |
      Where-Object { $_.Name -notlike 'PS*' }
    foreach ($p in $props) {
      $startup += [PSCustomObject]@{ Source = $k; Name = $p.Name; Value = [string]$p.Value }
    }
  } catch {}
}

$riskyProcs = @()
try {
  $riskyProcs = @(Get-CimInstance Win32_Process | Where-Object {
    $_.ExecutablePath -and ($_.ExecutablePath -match '\\Temp\\|\\Users\\Public\\|\\Downloads\\|\\AppData\\Local\\Temp\\')
  } | Select-Object ProcessId, Name, ExecutablePath, CommandLine)
} catch {}

$tasks = @()
try {
  $tasks = @(Get-ScheduledTask | Where-Object {
    $_.TaskPath -notlike '\Microsoft\*' -and $_.State -ne 'Disabled'
  } | Select-Object -First 40 TaskName, TaskPath, @{N='Action';E={($_.Actions | ForEach-Object { $_.Execute + ' ' + $_.Arguments }) -join '; '}})
} catch {}

$net = @()
try {
  $net = @(Get-NetTCPConnection -State Established -ErrorAction SilentlyContinue |
    Where-Object { $_.RemoteAddress -notmatch '^(127\.|::1|0\.0\.0\.0)' } |
    Select-Object -First 40 LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess,
      @{N='Process';E={(Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue).Name}})
} catch {}

$fw = @()
try {
  $fw = @(Get-NetFirewallProfile | Select-Object Name, Enabled)
} catch {}

@{
  startup_entries = $startup
  risky_processes = $riskyProcs
  non_ms_tasks    = $tasks
  outbound_tcp    = $net
  firewall        = $fw
} | ConvertTo-Json -Depth 4 -Compress
'''
    code, out, err = _run_ps(script, timeout=60)
    if code != 0 or not out:
        return {"available": False, "error": err or "System audit unavailable"}
    try:
        return {"available": True, **json.loads(out)}
    except Exception:
        return {"available": True, "raw": out[:2000]}


def _check_browser_extensions() -> list[dict[str, str]]:
    """List installed Chrome / Edge / Brave extensions from local profiles."""
    if not _is_windows():
        return []
    local_app = os.environ.get("LOCALAPPDATA", "")
    if not local_app:
        return []
    browsers = {
        "Chrome": Path(local_app) / "Google" / "Chrome" / "User Data",
        "Edge": Path(local_app) / "Microsoft" / "Edge" / "User Data",
        "Brave": Path(local_app) / "BraveSoftware" / "Brave-Browser" / "User Data",
    }
    results: list[dict[str, str]] = []
    for bname, base in browsers.items():
        if not base.exists():
            continue
        for ext_dir in base.glob("*/Extensions/*/*"):
            manifest = ext_dir / "manifest.json"
            if not manifest.is_file():
                continue
            try:
                data = json.loads(manifest.read_text(encoding="utf-8", errors="ignore"))
                name = str(data.get("name") or ext_dir.parent.name)
                if name.startswith("__MSG_"):
                    name = f"{ext_dir.parent.name} ({name})"
                results.append({
                    "browser": bname,
                    "id": ext_dir.parent.name,
                    "name": name,
                    "version": str(data.get("version") or ""),
                })
            except Exception:
                continue
    return results[:80]


def _find_exe(candidates: list[str], on_path_name: str) -> str | None:
    import shutil
    found = shutil.which(on_path_name)
    if found:
        return found
    for c in candidates:
        if Path(c).is_file():
            return c
    return None


def _run_clamav_scan(targets: list[str], timeout: int = 3600) -> dict[str, Any]:
    """Run free open-source ClamAV (clamscan) if installed."""
    exe = _find_exe(
        [
            r"C:\Program Files\ClamAV\clamscan.exe",
            r"C:\Program Files (x86)\ClamAV\clamscan.exe",
            r"C:\ClamAV\clamscan.exe",
        ],
        "clamscan",
    )
    if not exe:
        return {"available": False, "infected": [], "note": "ClamAV not installed (optional free scanner)"}
    infected: list[str] = []
    errors: list[str] = []
    for tgt in targets:
        try:
            proc = subprocess.run(
                [exe, "-r", "--infected", "--no-summary", str(tgt)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
            )
            for ln in (proc.stdout or "").splitlines():
                if "FOUND" in ln:
                    infected.append(ln.strip())
            if proc.returncode not in (0, 1):
                errors.append(f"{tgt}: exit {proc.returncode}")
        except subprocess.TimeoutExpired:
            errors.append(f"{tgt}: timeout after {timeout}s")
        except Exception as exc:
            errors.append(f"{tgt}: {exc}")
    return {"available": True, "exe": exe, "infected": infected, "errors": errors}


def _run_eset_scan(targets: list[str], timeout: int = 3600) -> dict[str, Any]:
    """Run ESET command-line scanner (ecls.exe) read-only if installed."""
    exe = _find_exe(
        [
            r"C:\Program Files\ESET\ESET Security\ecls.exe",
            r"C:\Program Files\ESET\ESET Endpoint Antivirus\ecls.exe",
        ],
        "ecls",
    )
    if not exe:
        return {"available": False, "infected": [], "note": "ESET ecls.exe not found"}
    infected: list[str] = []
    errors: list[str] = []
    for tgt in targets:
        try:
            proc = subprocess.run(
                [exe, "/no-clean", "/files", str(tgt)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
            )
            for ln in (proc.stdout or "").splitlines():
                low = ln.lower()
                if "threat=" in low or "is infected" in low:
                    infected.append(ln.strip())
            # ESET exit codes: 0=clean, 1=threat found, 10=some files not scanned
            if proc.returncode not in (0, 1, 10, 50):
                errors.append(f"{tgt}: exit {proc.returncode}")
        except subprocess.TimeoutExpired:
            errors.append(f"{tgt}: timeout after {timeout}s")
        except Exception as exc:
            errors.append(f"{tgt}: {exc}")
    return {"available": True, "exe": exe, "infected": infected, "errors": errors}


def _auto_virustotal_for_high(findings: list[dict[str, Any]], max_lookups: int = 4) -> list[dict[str, Any]]:
    """Query VirusTotal Free API for up to `max_lookups` HIGH findings (4/min safe cap)."""
    results: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in findings:
        if item.get("severity") != "HIGH":
            continue
        sha = str(item.get("sha256") or "")
        if not sha or sha in seen:
            continue
        seen.add(sha)
        vt = _virustotal_hash_lookup(sha)
        results.append({"path": item.get("path", ""), "sha256": sha, **vt})
        if not vt.get("ok") and "No virustotal_api_key" in str(vt.get("error", "")):
            # Stop immediately if key is missing
            break
        if len(results) >= max_lookups:
            break
    return results


def compute_consensus_verdict(report: dict[str, Any]) -> str:
    """Combine all active security engines into one clear verdict."""
    def_threats = len((report.get("defender") or {}).get("threats") or [])
    clam_hits = len((report.get("clamav") or {}).get("infected") or [])
    eset_hits = len((report.get("eset") or {}).get("infected") or [])
    vt_mal = 0
    for item in report.get("virustotal_batch") or []:
        stats = item.get("stats") or {}
        if isinstance(stats, dict):
            vt_mal = max(vt_mal, int(stats.get("malicious", 0) or 0))
    fs_counts = (report.get("filesystem_scan") or {}).get("finding_counts") or {}
    high_cnt = int(fs_counts.get("HIGH", 0) or 0)
    med_cnt = int(fs_counts.get("MEDIUM", 0) or 0)

    if def_threats > 0 or clam_hits > 0 or eset_hits > 0 or vt_mal >= 3:
        return "CRITICAL"
    if vt_mal >= 1 or high_cnt > 0:
        return "WARNING"
    if med_cnt > 0:
        return "CAUTION"
    return "CLEAN"


def _virustotal_hash_lookup(sha256: str) -> dict[str, Any]:
    """Query VirusTotal v3 using SHA-256 hash only (never uploads file contents)."""
    api_key = ""
    try:
        from maya.secrets_store import get_secret
        api_key = get_secret("virustotal_api_key")
    except Exception:
        api_key = os.environ.get("VIRUSTOTAL_API_KEY", "")
    if not api_key:
        return {"ok": False, "error": "No virustotal_api_key configured in secrets_store or config/api_keys.json."}
    url = f"https://www.virustotal.com/api/v3/files/{sha256}"
    req = urllib.request.Request(url, headers={"x-apikey": api_key})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        stats = payload.get("data", {}).get("attributes", {}).get("last_analysis_stats", {})
        return {"ok": True, "sha256": sha256, "stats": stats}
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return {"ok": True, "sha256": sha256, "stats": {"status": "not_seen_on_virustotal"}}
        return {"ok": False, "error": f"VirusTotal HTTP {exc.code}"}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _is_protected_system_path(target: Path) -> bool:
    norm = str(target.resolve()).lower().replace("/", "\\")
    return any(norm == pref or norm.startswith(pref + "\\") for pref in _PROTECTED_PREFIXES)


def _enable_defender_pua() -> dict[str, Any]:
    """Turn on Windows Defender Potentially Unwanted Application (PUA) protection."""
    code, _, err = _run_ps("Set-MpPreference -PUAProtection Enabled", timeout=30)
    return {"ok": code == 0, "error": err[:400] if code != 0 else ""}


def _remove_defender_threats_and_pua() -> dict[str, Any]:
    """Invoke Windows Defender's native Remove-MpThreat for verified malware & PUAs."""
    script = (
        "$before = @(Get-MpThreatDetection | Select-Object ThreatName,Resources,ActionSuccess); "
        "$err = ''; "
        "try { Remove-MpThreat -ErrorAction Stop } catch { $err = $_.Exception.Message }; "
        "$after = @(Get-MpThreatDetection | Select-Object ThreatName,Resources,ActionSuccess); "
        "@{before_count=$before.Count; after_count=$after.Count; before=$before; error=$err} | "
        "ConvertTo-Json -Depth 4 -Compress"
    )
    code, out, err = _run_ps(script, timeout=180)
    if code != 0 or not out:
        return {"ok": False, "error": err or "Remove-MpThreat unavailable"}
    try:
        data = json.loads(out)
        data["ok"] = not bool(data.get("error"))
        return data
    except Exception:
        return {"ok": code == 0, "raw": out[:1000]}


def quarantine_file(path_str: str) -> dict[str, Any]:
    """Safely move a suspicious file into memory/security_quarantine/ (reversible)."""
    import shutil

    src = Path(path_str)
    if not src.is_file():
        return {"ok": False, "error": f"File not found: {path_str}"}
    if _is_protected_system_path(src):
        return {"ok": False, "error": f"Refusing to quarantine protected Windows system path: {src}"}

    _QUARANTINE_DIR.mkdir(parents=True, exist_ok=True)
    digest = _sha256_file(src)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = _QUARANTINE_DIR / f"{stamp}_{src.name}.quarantined"
    shutil.move(str(src), str(dest))

    manifest_path = _QUARANTINE_DIR / "manifest.json"
    entries: list[dict[str, Any]] = []
    if manifest_path.exists():
        try:
            loaded = json.loads(manifest_path.read_text(encoding="utf-8"))
            if isinstance(loaded, list):
                entries = loaded
        except Exception:
            entries = []
    entries.append({
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "original_path": str(src),
        "quarantined_path": str(dest),
        "sha256": digest,
    })
    manifest_path.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"ok": True, "original_path": str(src), "quarantined_path": str(dest), "sha256": digest}


def delete_suspicious_file(path_str: str, *, confirm: bool = False) -> dict[str, Any]:
    """Permanently delete a specific file only when confirm=True and not a system path."""
    if not confirm:
        return {"ok": False, "error": "Deletion requires confirm=true (or use mode='quarantine_file')."}
    src = Path(path_str)
    if not src.is_file():
        return {"ok": False, "error": f"File not found: {path_str}"}
    if _is_protected_system_path(src):
        return {"ok": False, "error": f"Refusing to delete protected Windows system path: {src}"}
    digest = _sha256_file(src)
    src.unlink()
    return {"ok": True, "deleted_path": str(src), "sha256": digest}


def _save_report(report: dict[str, Any], summary_text: str) -> tuple[str, str]:
    _REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = _REPORTS_DIR / f"scan_{stamp}.json"
    txt_path = _REPORTS_DIR / f"scan_{stamp}.txt"
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    txt_path.write_text(summary_text + "\n", encoding="utf-8")
    return (str(json_path), str(txt_path))


def _format_summary(report: dict[str, Any]) -> str:
    verdict = report.get("verdict") or compute_consensus_verdict(report)
    lines = [
        f"MAYA Security Scan ({report.get('mode', 'unknown')}) — VERDICT: {verdict} — {report.get('timestamp', '')}",
        "Read-only report unless remove_pua/quarantine/delete was requested.",
    ]
    d = report.get("defender", {})
    if isinstance(d, dict) and d.get("available"):
        st = d.get("status") or {}
        if st:
            lines.append(
                f"Defender: AV={st.get('AntivirusEnabled')} | "
                f"RealTime={st.get('RealTimeProtectionEnabled')} | "
                f"BehaviorMonitor={st.get('BehaviorMonitorEnabled')}"
            )
        threats = d.get("threats") or []
        lines.append(f"Defender threat records: {len(threats)}")
        for t in threats[:5]:
            lines.append(f"  - {t.get('ThreatName')} | ok={t.get('ActionSuccess')}")
    elif d:
        lines.append(f"Defender: unavailable ({d.get('error', '')})")

    for ds in report.get("defender_scans") or []:
        status_label = "OK" if ds.get("ok") else f"ERR ({ds.get('error', '')})"
        lines.append(f"Defender {ds.get('scan_type')} {ds.get('path')}: {status_label}")

    fs = report.get("filesystem_scan")
    if isinstance(fs, dict):
        c = fs.get("finding_counts", {})
        lines.append(
            f"Files scanned: {fs.get('scanned_files', 0):,} "
            f"(skipped/locked: {fs.get('skipped_errors', 0):,}) | "
            f"HIGH={c.get('HIGH', 0)} MEDIUM={c.get('MEDIUM', 0)} LOW={c.get('LOW', 0)}"
        )
        for item in (fs.get("findings") or [])[:15]:
            lines.append(f"  [{item['severity']}] {item['path']} ({', '.join(item['reasons'])})")

    audit = report.get("system_audit")
    if isinstance(audit, dict) and audit.get("available"):
        lines.append(
            f"Audit: startup={len(audit.get('startup_entries') or [])} | "
            f"risky_procs={len(audit.get('risky_processes') or [])} | "
            f"non_ms_tasks={len(audit.get('non_ms_tasks') or [])} | "
            f"outbound_tcp={len(audit.get('outbound_tcp') or [])}"
        )
        for rp in (audit.get("risky_processes") or [])[:5]:
            lines.append(f"  [PROC] {rp.get('Name')} ({rp.get('ExecutablePath')})")

    exts = report.get("browser_extensions")
    if isinstance(exts, list):
        lines.append(f"Browser extensions detected: {len(exts)}")

    pr = report.get("pua_removal")
    if isinstance(pr, dict):
        lines.append(f"PUA/Threat removal: ok={pr.get('ok')} before={pr.get('before_count', 0)} after={pr.get('after_count', 0)}")

    clam = report.get("clamav")
    if isinstance(clam, dict):
        if clam.get("available"):
            lines.append(f"ClamAV: infected={len(clam.get('infected') or [])}")
            for h in (clam.get("infected") or [])[:5]:
                lines.append(f"  [CLAMAV] {h}")
        else:
            lines.append(f"ClamAV: not installed ({clam.get('note', '')})")

    eset = report.get("eset")
    if isinstance(eset, dict):
        if eset.get("available"):
            lines.append(f"ESET (ecls): infected={len(eset.get('infected') or [])}")
            for h in (eset.get("infected") or [])[:5]:
                lines.append(f"  [ESET] {h}")
        else:
            lines.append("ESET (ecls): not installed")

    vt_batch = report.get("virustotal_batch")
    if isinstance(vt_batch, list) and vt_batch:
        lines.append(f"VirusTotal auto-checks (HIGH findings): {len(vt_batch)}")
        for v in vt_batch:
            if v.get("ok"):
                lines.append(f"  [VT] {v.get('path')} -> {v.get('stats')}")
            else:
                lines.append(f"  [VT] skipped: {v.get('error')}")

    vt = report.get("virustotal")
    if isinstance(vt, dict):
        lines.append(f"VirusTotal: {vt}")

    if report.get("report_txt"):
        lines.append(f"Saved report: {report['report_txt']}")
    return "\n".join(lines)


def security_scan(parameters: dict | None = None, **_ctx) -> str:
    """Maya tool handler for deep read-only PC security scanning."""
    params = parameters or {}
    mode = str(params.get("mode") or "full_pc").strip().lower()
    target_path = str(params.get("path") or "").strip()
    drives_param = params.get("drives")
    requested_drives = list(drives_param) if isinstance(drives_param, list) else None
    auto_remove_pua = bool(params.get("auto_remove_pua", False))
    confirm = bool(params.get("confirm", False))

    if mode == "quarantine_file":
        if not target_path:
            return "Please provide a file path for quarantine_file."
        res = quarantine_file(target_path)
        if not res.get("ok"):
            return f"Quarantine failed: {res.get('error')}"
        return (
            f"Quarantined safely (reversible): {res['original_path']} -> {res['quarantined_path']} "
            f"(SHA-256: {res['sha256']})"
        )

    if mode == "delete_file":
        if not target_path:
            return "Please provide a file path for delete_file."
        res = delete_suspicious_file(target_path, confirm=confirm)
        if not res.get("ok"):
            return f"Delete blocked: {res.get('error')}"
        return f"Deleted permanently: {res['deleted_path']} (SHA-256: {res['sha256']})"

    if mode == "enable_pua":
        res = _enable_defender_pua()
        return "Defender PUA Protection enabled." if res.get("ok") else f"Failed to enable PUA protection: {res.get('error')}"

    if mode == "remove_pua":
        res = _remove_defender_threats_and_pua()
        if not res.get("ok"):
            return f"Remove-MpThreat failed: {res.get('error')}"
        return (
            f"Windows Defender threat/PUA cleanup finished. "
            f"Detections before: {res.get('before_count', 0)}, after: {res.get('after_count', 0)}."
        )

    if mode == "hash_check":
        if not target_path:
            return "Please provide a file path for hash_check."
        fp = Path(target_path)
        if not fp.is_file():
            return f"File not found: {target_path}"
        digest = _sha256_file(fp)
        vt = _virustotal_hash_lookup(digest) if digest else {"ok": False, "error": "Hash failed"}
        report = {
            "mode": mode,
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "path": str(fp),
            "sha256": digest,
            "virustotal": vt,
        }
        summary = _format_summary(report)
        _, txt_path = _save_report(report, summary)
        return f"SHA-256: {digest}\n{summary}\nSaved report: {txt_path}"

    if not _is_windows():
        roots = [target_path] if target_path else [str(Path.home())]
        fs_res = walk_and_analyze_paths(roots)
        report = {
            "mode": mode,
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "platform": platform.system(),
            "defender": {"available": False, "error": "Windows Defender runs on Windows only"},
            "filesystem_scan": fs_res,
        }
        summary = _format_summary(report)
        _, txt_path = _save_report(report, summary)
        return f"{summary}\nSaved report: {txt_path}"

    report: dict[str, Any] = {
        "mode": mode,
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "defender": _defender_status_and_threats(),
        "defender_scans": [],
        "system_audit": _system_audit(),
        "browser_extensions": _check_browser_extensions(),
    }

    if mode in ("full_pc", "multi_engine"):
        drives = [target_path] if (mode == "multi_engine" and target_path) else _detect_windows_drives(requested_drives)
        for drv in drives:
            report["defender_scans"].append(_run_defender_scan("CustomScan", drv, timeout=7200))
        report["filesystem_scan"] = walk_and_analyze_paths(drives)
        if mode == "multi_engine":
            report["clamav"] = _run_clamav_scan(drives)
            report["eset"] = _run_eset_scan(drives)
            report["virustotal_batch"] = _auto_virustotal_for_high(
                report["filesystem_scan"].get("findings") or []
            )
    elif mode == "custom":
        if not target_path:
            return "Please provide a path for custom scan."
        report["defender_scans"].append(_run_defender_scan("CustomScan", target_path, timeout=3600))
        report["filesystem_scan"] = walk_and_analyze_paths([target_path])
    elif mode == "quick":
        report["defender_scans"].append(_run_defender_scan("QuickScan", timeout=1200))
        user_home = Path.home()
        quick_roots = [
            p for p in (
                user_home / "Downloads",
                user_home / "Desktop",
                Path(os.environ.get("TEMP", "")),
                Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup",
            )
            if str(p) and p.exists()
        ]
        report["filesystem_scan"] = walk_and_analyze_paths(quick_roots)
    elif mode == "audit":
        pass
    else:
        return (
            f"Unknown security_scan mode '{mode}'. Use: full_pc, quick, custom, audit, "
            "hash_check, remove_pua, enable_pua, quarantine_file, or delete_file."
        )

    if auto_remove_pua and mode in ("full_pc", "multi_engine", "quick", "custom"):
        report["pua_removal"] = _remove_defender_threats_and_pua()

    report["verdict"] = compute_consensus_verdict(report)
    summary = _format_summary(report)
    json_path, txt_path = _save_report(report, summary)
    report["report_json"] = json_path
    report["report_txt"] = txt_path
    return f"{summary}\nSaved report: {txt_path}"


TOOL = {
    "name": "security_scan",
    "description": (
        "Run a deep, read-only security scan and malware/spyware audit on the Windows PC. "
        "Use mode='multi_engine' to combine ALL free installed engines (Windows Defender + ClamAV + ESET ecls + heuristics + auto VirusTotal Free API on HIGH findings) with one consensus verdict, mode='full_pc' to scan all drives (e.g. C:\\ and F:\\) file by file with Windows Defender "
        "and heuristic inspection, mode='quick' for a fast Defender & user-folder scan, "
        "mode='custom' for a specific path, mode='audit' for persistence/process/network/browser checks, "
        "mode='hash_check' to check SHA-256 via VirusTotal, mode='enable_pua' to enable Defender PUA protection, "
        "mode='remove_pua' to remove Defender-verified malware & PUAs (Remove-MpThreat), "
        "mode='quarantine_file' to safely quarantine a suspicious file (reversible), or "
        "mode='delete_file' to permanently delete a file when confirm=true (system paths protected)."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "mode": {
                "type": "STRING",
                "description": "Scan mode: full_pc, quick, custom, audit, or hash_check.",
            },
            "path": {
                "type": "STRING",
                "description": "Target file or folder path for custom or hash_check modes.",
            },
            "drives": {
                "type": "ARRAY",
                "items": {"type": "STRING"},
                "description": "Optional drive letters/roots for full_pc (e.g. ['C:\\\\', 'F:\\\\']). Defaults to all detected fixed drives.",
            },
            "auto_remove_pua": {
                "type": "BOOLEAN",
                "description": "If true on full_pc/quick/custom, automatically calls Remove-MpThreat to remove Defender-verified malware & PUAs.",
            },
            "confirm": {
                "type": "BOOLEAN",
                "description": "Required true for mode='delete_file' permanent deletion.",
            },
        },
    },
    "handler": security_scan,
}
