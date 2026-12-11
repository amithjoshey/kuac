import requests
import os
from dotenv import load_dotenv
from mailer import send_email
load_dotenv()

ES_URL = "https://localhost:9200"
API_KEY = os.environ["API_KEY"]

# Set this to True only after a test run prints sensible results.
# While it's False, the script prints everything but sends no email.
SEND = True

headers = {
    "Authorization": "ApiKey " + API_KEY,
    "Content-Type": "application/json",
}

# ---------------------------------------------------------------
# 1. GET THE NEWEST OPEN POWERSHELL ALERT
# ---------------------------------------------------------------
# Two conditions inside "filter": both must be true.
#  - the alert is still open
#  - the alert came from PowerShell script logs, not Sysmon
query = {
    "query": {
        "bool": {
            "filter": [
                {"term": {"kibana.alert.workflow_status": "open"}},
                {"term": {"kibana.alert.original_data_stream.dataset": "windows.powershell_operational"}},
            ]
        }
    },
    "sort": [{"@timestamp": "desc"}],
    "size": 1,
}

response = requests.get(
    ES_URL + "/.alerts-security.alerts-default/_search",
    headers=headers,
    json=query,
    verify=False,
)

hits = response.json()["hits"]["hits"]

# If there are no matching alerts, stop here instead of crashing.
if len(hits) == 0:
    print("No open PowerShell alerts found.")
    exit()

alert = hits[0]["_source"]

# ---------------------------------------------------------------
# 2. PULL OUT THE DETAILS THAT MATTER FOR A SCRIPT ALERT
# ---------------------------------------------------------------
# .get() returns a default instead of crashing when a field is missing.
# The kibana.* fields are single keys with dots in their names,
# so they're read in one step. The others are nested, so they're
# read one level at a time.
rule_name = alert.get("kibana.alert.rule.name", "Unknown rule")
severity  = alert.get("kibana.alert.severity", "unknown")
timestamp = alert.get("kibana.alert.original_time", "unknown")

user = alert.get("user", {}).get("name", "unknown user")
host = alert.get("host", {}).get("name", "unknown computer")

# Where the script file was. Empty when the code was typed or pasted
# straight into PowerShell, which is suspicious in itself.
script_path = alert.get("file", {}).get("path", "")

powershell  = alert.get("powershell", {})
script_text = powershell.get("file", {}).get("script_block_text", "")
part        = powershell.get("sequence", 1)
total_parts = powershell.get("total", 1)

# ---------------------------------------------------------------
# 3. WORK OUT WHAT THE SCRIPT DOES, IN PYTHON, NOT IN THE AI
# ---------------------------------------------------------------
# Each entry: a plain-English description, and the words that give it away.
# Keywords are lowercase because we compare against a lowercase copy
# of the script, so capital letters don't matter.
CAPABILITIES = {
    "took a picture of the screen": ["copyfromscreen", "system.drawing"],
    "read what was copied to the clipboard": ["get-clipboard", "windows.forms.clipboard"],
    "looked up the computer's public internet address": ["ipify", "ifconfig.me", "icanhazip"],
    "recorded what was typed on the keyboard": ["getasynckeystate", "setwindowshookex"],
    "collected details about the computer and its network": ["get-ciminstance", "get-netadapter", "get-netipaddress"],
}

text = script_text.lower()
found = []

for description, keywords in CAPABILITIES.items():
    for word in keywords:
        if word in text:
            found.append(description)
            break   # one match is enough, move on to the next capability

if script_path == "":
    where = "typed or pasted directly into PowerShell (no script file)"
else:
    where = script_path

# The first 400 characters of the script, for the technical section
# of the email. This is NOT given to the AI (see step 4).
excerpt = script_text[:400]

print("Rule:      ", rule_name)
print("Severity:  ", severity)
print("Time:      ", timestamp)
print("User:      ", user)
print("Host:      ", host)
print("Script:    ", where)
print("Part:      ", part, "of", total_parts)
print("Found:     ", found)
print()

# ---------------------------------------------------------------
# 4. ASK OLLAMA TO EXPLAIN IT
# ---------------------------------------------------------------
# The AI only gets the summary from step 3, never the raw script.
# The script was written by the attacker; if it held instructions
# aimed at the AI, sending it in could change what the email says.
if len(found) == 0:
    actions = "- did something our rules flagged as suspicious"
else:
    actions = ""
    for item in found:
        actions += "- " + item + "\n"

facts = f"""A PowerShell script ran on the computer.
Where it came from: {where}
What it did (checked by our software):
{actions}"""

prompt = f"""You are a calm, friendly helper writing to a non-technical person whose computer flagged something unusual.

Write ONLY these three sections, with these exact headings, and nothing else:

What happened:
<one or two simple sentences>

How it happened:
<one or two simple sentences>

Why it matters:
<one or two simple sentences, plus what they should do>

Rules:
- Simple everyday language, no technical jargon.
- Only describe the actions listed below. Do not invent any others.
- Do not write a greeting or a sign-off.

Here is what was detected:
{facts}
"""

ollama_response = requests.post(
    "http://localhost:11434/api/generate",
    json={
        "model": "llama3.2",
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0},
    },
)

explanation = ollama_response.json()["response"].strip()

# ---------------------------------------------------------------
# 5. BUILD THE EMAIL
# ---------------------------------------------------------------
# The greeting, contact address and technical details are filled in
# by Python, so they're always correct. Only the middle comes from the AI.
email_body = f"""Hello there,

We detected suspicious activity on the computer {host} (user: {user}).

{explanation}

If you need help, contact info@ajsecurity.in

---
Technical details (for your IT contact)
Rule:     {rule_name}
Severity: {severity}
Time:     {timestamp}
Script:   {where}
Part:     {part} of {total_parts}

Start of the script:
{excerpt}
"""

print("---- Email ----")
print(email_body)

if SEND:
    send_email("Kuac: " + rule_name, email_body)
    print("Mail sent")
else:
    print("SEND is False, so no email was sent.")
