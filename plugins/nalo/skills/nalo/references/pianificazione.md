# Pianificazione (solo notifiche)

`due --quiet` stampa le attività in scadenza (solleciti, reclami, ricontrolli, bozze da confermare) e non stampa nulla se non c'è niente da fare. In automatico Nalo si limita a **notificare**: nessun invio parte senza di te.

Negli esempi sostituisci `/percorso/nalo.py` con il percorso reale. Lo trovi con `claude plugin details nalo`, oppure nella cartella del plugin installato, in `skills/nalo/scripts/nalo.py`.

## Linux e macOS: cron

```cron
# ogni giorno alle 9:00; registro in ~/.nalo/due.log
0 9 * * * python3 /percorso/nalo.py due --quiet >> "$HOME/.nalo/due.log" 2>&1
```

Con una notifica desktop su Linux (serve `notify-send`):

```cron
0 9 * * * out=$(python3 /percorso/nalo.py due --quiet) && [ -n "$out" ] && DISPLAY=:0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$(id -u)/bus notify-send "Nalo" "$out"
```

## Linux: systemd timer (utente)

`~/.config/systemd/user/nalo-due.service`:

```ini
[Unit]
Description=Nalo: attività in scadenza

[Service]
Type=oneshot
ExecStart=/bin/sh -c 'out=$(python3 /percorso/nalo.py due --quiet); [ -n "$out" ] && notify-send "Nalo" "$out" || true'
```

`~/.config/systemd/user/nalo-due.timer`:

```ini
[Unit]
Description=Nalo: controllo giornaliero

[Timer]
OnCalendar=*-*-* 09:00:00
Persistent=true

[Install]
WantedBy=timers.target
```

Attivazione: `systemctl --user daemon-reload && systemctl --user enable --now nalo-due.timer`

## macOS: notifica

```sh
out=$(python3 /percorso/nalo.py due --quiet); [ -n "$out" ] && osascript -e "display notification \"$out\" with title \"Nalo\""
```

## Windows: Utilità di pianificazione

Script `%USERPROFILE%\.nalo\due.ps1`:

```powershell
$out = & py -3 "C:\percorso\nalo.py" due --quiet
if ($out) {
    $out | Out-File -Append -Encoding utf8 "$env:USERPROFILE\.nalo\due.log"
    msg $env:USERNAME "Nalo: $($out -join ' | ')"
}
```

Su alcune edizioni Home di Windows `msg` non c'è. In quel caso tieni solo il file di log, o usa un modulo di notifica che hai già installato.

Registrazione dell'attività, ogni giorno alle 9:

```powershell
schtasks /Create /SC DAILY /ST 09:00 /TN "Nalo due" /TR "powershell -NoProfile -ExecutionPolicy Bypass -File %USERPROFILE%\.nalo\due.ps1"
```

Rimozione: `schtasks /Delete /TN "Nalo due" /F`

## Invii non presidiati

Non sono supportati. L'invio SMTP richiede un terminale interattivo e la tua conferma digitata, quindi non può partire da cron, systemd o dall'Utilità di pianificazione. È una scelta voluta: ogni richiesta parte solo dopo che l'hai letta.
