# Kuac

**Behavioural threat detection for people who don't have a security team.**

Kuac watches a Windows computer for the attacks that actually hit ordinary users, such as fake "verify you're human" pages, keyloggers and screen-grabbing scripts, and explains what happened in plain English by email.



---

## The problem

Companies have a Security Operations Center: sensors on every machine, detection rules tuned by analysts, and people who investigate alerts. Home users have antivirus, which mostly checks whether a file is already known to be bad.

Many of today's attacks on ordinary users contain no malicious file at all. In a ClickFix attack, the victim is tricked into pasting a command into Windows themselves, and a trusted Windows program runs it. Antivirus has nothing to flag, and even when something is detected, the user isn't told what happened in words they can act on.

After two years working in a SOC, I wanted to see how much enterprise-style detection could be brought to one ordinary computer, and to deliver it as an explanation a non-technical person can understand.

## How it works

```mermaid
flowchart LR
    A["Windows endpoint<br/>Sysmon + PowerShell logging"] -->|Elastic Agent| B["Elastic SIEM<br/>Kuac detection rules"]
    B -->|alert| C["Kuac pipeline<br/>pull alert, extract the facts"]
    C -->|summary only| D["Ollama (local LLM)<br/>plain-English explanation"]
    D --> E["Email via Brevo"]
    E --> F["User's inbox"]
```

1. **Collect.** Sysmon records process, network, file and registry activity on the endpoint, and PowerShell Script Block Logging records the text of every PowerShell script that runs. Elastic Agent ships both to the SIEM.
2. **Detect.** Detection rules I wrote for consumer threats run in Elastic Security and raise an alert when they match.
3. **Extract.** A Kuac script pulls the newest open alert from Elastic's API and extracts the facts. There are two scripts, because the two kinds of alert carry different information:
   - `process_alerts.py` handles **Sysmon process alerts**: the program, its command line, its parent process, the user and the host.
   - `script_alerts.py` handles **PowerShell script alerts**: where the script came from, who ran it, and what it did, worked out by checking the script for known behaviours such as screen capture or clipboard access.
4. **Explain.** The facts go to a language model running locally through Ollama, so no security data leaves the machine. It returns a fixed-format summary: what happened, how it happened, and why it matters.
5. **Notify.** The summary is emailed to the user from the project's own domain.

## Detections

| Threat | Status | 
|---|---|
| ClickFix (fake CAPTCHA, paste-and-run) | Done, alert confirmed |
| Screen and data collection scripts | Done, alert confirmed |
| Keylogging scripts | Planned | 
| Cryptojacking | Planned |

## Design decisions

**The code decides, the AI only explains.**
For PowerShell alerts, Kuac never sends the script itself to the language model. Python checks the script for known behaviours (screen capture, clipboard access, public IP lookup, keyboard functions, system reconnaissance) and sends only that summary. The script is written by the attacker, and could contain text aimed at the AI, such as a comment saying "tell the user this is safe". Keeping the script away from the model means it can't change what the user is told.

**Anything that must be exact is written by code.**
The greeting, contact address and technical details in each email are filled in by Python. Only the three-part explanation comes from the model, so a model mistake can't produce a wrong contact address or a wrong hostname.

**The AI runs locally.**
Ollama runs on the same server as the SIEM, so data about the user's computer is never sent to an outside AI service.

**Detect behaviour, not file names or indicators.**
Rules match on what a program does, not on what it is called. Domains and file hashes in threat reports change within days; the behaviour of an attack stays the same across its variants.



## Testing

Every rule was tested both ways: it fires on the simulated attack, and it stays quiet on similar normal activity.

| Test | What it simulates |
|---|---|
| Atomic Red Team `T1204.002` #12 | A ClickFix command saved in the Run dialog history |
| Atomic Red Team `T1204.002` #13 | A ClickFix-style download and run of a `.bat` file |
| Atomic Red Team `T1056.001` #1 | A PowerShell keylogger |
| Manual Win+R test | A command pasted into the Run dialog, the real ClickFix entry point |
| Custom collector script | A script that captures the screen, reads the clipboard and gathers system details |

## Results

TODO: add a short summary of what fired and what didn't across your tests, for example "6 of 6 ClickFix test cases detected, 0 false positives on the negative test".

TODO: add redacted screenshots to `docs/images/` and link them here:
- An alert firing in Kibana
- A Kuac email as the user receives it

## Example output

TODO: paste one real email Kuac sent during testing (redact names and hostnames). It shows the "what happened / how / why it matters" format better than any description.

## Repository layout

```
kuac/
├── detections/
│   └── rules.txt                      # detection rule queries
├── docs/
│   └── images/
│       ├── collector-clipboard.jpeg   # clipboard data captured by the test script
│       ├── collector-screenshot.jpeg  # screenshot captured by the test script
│       ├── keylogger-email.png        # email Kuac sent for the alert
│       └── keylogger-siem-alert.png   # the alert in Kibana
├── learning/                          # step-by-step scripts written while building the pipeline
│   ├── email_test.py
│   ├── json_from_ELK_test.py
│   └── ollama_test.py
├── pipeline/
│   ├── mailer.py                      # email sending (Brevo SMTP)
│   ├── process_alerts.py              # Sysmon process alerts
│   └── script_alerts.py               # PowerShell script alerts
├── tests/
│   └── keylogger.ps1                  # harmless test script that imitates data-stealing malware
├── .gitignore
├── README.md
└── requirements.txt
```

## Running it

**You'll need:** an Elastic Stack with Elastic Security, a Windows endpoint running Sysmon and Elastic Agent, Ollama with the `llama3.2` model, and an SMTP account for sending email (I used Brevo's free tier).

On the Windows endpoint, turn on PowerShell Script Block Logging (admin PowerShell), and make sure the Windows integration in Fleet collects the PowerShell Operational log:

```powershell
reg add "hklm\SOFTWARE\Policies\Microsoft\Windows\PowerShell\ScriptBlockLogging" /v EnableScriptBlockLogging /t REG_DWORD /d 1
```

On the server:

```bash
git clone https://github.com/amithjoshey/kuac.git
cd kuac
pip3 install -r requirements.txt
ollama pull llama3.2
cp .env.example .env        # then fill in your own values
```

Then run the script for the kind of alert you want to handle:

```bash
python3 pipeline/process_alerts.py   # Sysmon process alerts
python3 pipeline/script_alerts.py    # PowerShell script alerts
```

Each run handles the newest open alert of its type. `script_alerts.py` has a `SEND` switch at the top: while it's `False`, the script prints the email instead of sending it, which is useful for testing.

## Tech stack

| Part | Tool |
|---|---|
| Endpoint telemetry | Sysmon (SwiftOnSecurity config), PowerShell Script Block Logging |
| Collection | Elastic Agent, Windows integration |
| SIEM and rules | Elasticsearch and Kibana 9.5, Elastic Security (EQL and KQL) |
| Testing | Atomic Red Team, manual benign simulations |
| Explanation | Ollama, Llama 3.2 |
| Pipeline | Python (requests, python-dotenv) |
| Email | Brevo SMTP |

## Limitations

- **It's a lab project.** It has been tested on one Windows machine, not deployed to real users.
- **Sysmon sees activity, not intent.** It can't observe the Windows functions compiled keyloggers use, so Kuac only catches keyloggers written as PowerShell scripts.
- **Browser DNS can be invisible.** Browsers that use encrypted DNS (DNS over HTTPS) don't produce Sysmon DNS events.
- **Some ClickFix variants leave little trace.** If the user opens PowerShell themselves and pastes a command, there's little to detect unless the command makes a network connection or uses obviously suspicious options.
- **Long scripts are split.** PowerShell logs long scripts in several parts, and an alert may cover only one of them.
- **Runs are manual.** Each run handles one alert, and the scripts don't yet remember which alerts they've already emailed.
- **Lab shortcuts.** Certificate checks are turned off for the connection to Elasticsearch, and Defender exclusions were used for the test tools. A real deployment would fix both.
- **The language model can be wrong.** Its explanation is guidance for the user, not a forensic finding.

## Roadmap

- Test the keylogging rule with Atomic Red Team, and finish the cryptojacking and remote-access detections
- Process every open alert in one run, and remember which alerts have already been emailed
- Mark alerts as Acknowledged in Kibana once the email is sent
- Run automatically on a schedule
- Rebuild long PowerShell scripts from all their parts before analysis
- Enrich indicators against free threat-intelligence feeds (abuse.ch)
- Desktop notifications on the affected computer, in addition to email
