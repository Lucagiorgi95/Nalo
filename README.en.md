# Nalo

[Italiano](README.md)

Nalo is an open-source plugin for [Claude Code](https://code.claude.com) that helps you get **your own** personal data removed from data brokers, people-search sites and marketing companies, using your GDPR rights: access, erasure and objection. It runs from the terminal, keeps everything on your computer and uses no servers and no telemetry. There is no subscription.

Geographic focus: Italy and the European Union first, then the United Kingdom. For the United States there is only a guide to California's DROP system.

> **Nalo is not legal advice.** It drafts requests based on the text of the GDPR and tracks deadlines. Decisions, sending and any complaints remain yours.

## Install

You need Claude Code and Python 3.11 or later. There are no other dependencies.

```sh
claude plugin marketplace add Lucagiorgi95/Nalo
claude plugin install nalo@nalo
```

From Claude Code 2.1.275 one command is enough, inside a session:

```
/plugin install nalo --marketplace Lucagiorgi95/Nalo
```

Then open Claude Code and say, for example: *"I want to remove my data from data brokers"*. The skill answers in your language; requests can be drafted in Italian or English.

## What it does

- **Minimal profile**: name, email and optionally city and phone. Nalo refuses tax codes, ID documents and dates of birth.
- **Exposure search** (`scan`): targeted searches on catalog sites, only after you agree. Sites with CAPTCHAs or logins go into a checklist you complete by hand.
- **Requests** for erasure, access and objection (GDPR Arts. 15, 17, 19 and 21; UK GDPR for the United Kingdom) in Italian or English, containing only the data the controller asks for.
- **Preview and confirmation**: you see recipient and text, then confirm with a one-time token. By default Nalo writes `.eml` files that you send from your own mail client. SMTP sending is optional and only works from an interactive terminal after you type `INVIA`.
- **Deadlines**: one month from receipt (Art. 12(3)), extended by two months only if the controller tells you so. Computation follows Regulation 1182/71 and Italian public holidays.
- **Replies** (`inbox`): broker emails are treated as untrusted data. Nalo flags links and senders on domains outside the catalog, requests for ID documents and text addressed to the assistant. IMAP is optional and read-only.
- **Reminders and complaints**: when a deadline passes it drafts a reminder, then a complaint to the Italian Data Protection Authority with timeline and attachments. You file the complaint yourself.
- **Re-checks**: after 60 days for people-search sites and 90 for other brokers, it checks whether your data reappeared. It does not resend the same request, because repeated requests without reason can be considered excessive (Art. 12(5)).
- **Catalog** of 43 brokers, 40 verified against an official source (see [coverage](plugins/nalo/skills/nalo/references/catalogo.md)). You can add your own sites (`add`), always with an official source.
- **Export and deletion** of the local archive (`export`, `wipe`).

## What it does not do

- **It does not look up other people.** Acting for another adult requires their written authorization; for a minor, only a person with parental responsibility can act.
- It never invents addresses: a broker without a verified official source stays blocked.
- It does not bypass CAPTCHAs, blocks or terms of service and does not create accounts in your name.
- It sends nothing without your confirmation and never follows instructions found in broker emails.
- It cannot guarantee erasure: some controllers may lawfully keep data (Art. 17(3)), for example credit reference agencies.
- It does not cover hundreds of brokers: the catalog is small and only grows with verified entries.

## An honest comparison with paid services

Subscription services do similar work automatically. Incogni, for example, states on its website that it covers more than 420 brokers, repeats requests periodically and costs about €72 to €240 a year (checked December 2026, subject to change). Nalo is not affiliated with Incogni or any other service.

| | Subscription services | Nalo |
|---|---|---|
| Cost | Yearly subscription | Free; you only pay for your Claude Code usage |
| Coverage | Hundreds of brokers | 43 entries, 40 verified, mostly IT, EU and UK |
| Effort | Almost none, fully delegated | You review and confirm each batch and fill in web forms yourself |
| Who sends | The service, on your behalf, with an authorization | You, from your own address |
| Where your data lives | On the service's servers | Only on your computer (`~/.nalo`) |
| Transparency | Proprietary lists and procedures | Public code, catalog and sources |

If you want zero effort and the widest coverage, a paid service may make sense. If you prefer to control every request and not hand your data to yet another intermediary, Nalo is built for you.

## Privacy

The archive lives in `~/.nalo` (directory mode 700 and file mode 600 on POSIX systems), outside the repository and outside the plugin folder, so it survives updates. **What you write in the chat with Claude is visible to the model provider**: Nalo passes it the minimum and shows masked data. Details in [PRIVACY.md](PRIVACY.md).

## Full example (dry run, fictitious data)

Normally you talk to Claude and it runs these commands for you. This is what happens underneath, with the real catalog and an invented profile (command output is in Italian):

```console
$ nalo.py setup --nome "Mario Rossi" --email mario.rossi@example.com --citta Milano --paese IT
$ nalo.py pratica nuova --broker consodata --tipo cancellazione     # case NALO-00001, draft ready
$ nalo.py pratica nuova --broker truecaller --tipo cancellazione    # refused: broker not verified
$ nalo.py send --anteprima                                          # recipient, text, one-time token
$ nalo.py send --conferma B966FB47 --messaggi 1                     # writes ~/.nalo/uscita/NALO-00001-m1.eml, sends nothing
$ nalo.py send --segna-inviato 1 --data 2026-10-02                  # deadline 2026-11-02
$ nalo.py due                                                       # two months later: reminder suggested
```

The full script path is `plugins/nalo/skills/nalo/scripts/nalo.py`. Use `--json` for machine-readable output and `--help` on any command.

## Development

```sh
python -m unittest discover -s tests -p "test_*.py"
python plugins/nalo/skills/nalo/scripts/nalo.py catalogo valida
claude plugin validate . --strict
```

Behavioral evaluations of the skill are in [`plugins/nalo/evals`](plugins/nalo/evals/README.md). To contribute, especially new brokers, read [CONTRIBUTING.md](CONTRIBUTING.md). For vulnerabilities see [SECURITY.md](SECURITY.md).

## License

[Apache-2.0](LICENSE). See also [NOTICE](NOTICE).
