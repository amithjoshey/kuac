import requests
import json
import os
from dotenv import load_dotenv
from mailer import send_email
load_dotenv()

ES_URL = "https://localhost:9200"
API_KEY = os.environ["API_KEY"]

headers = {
    "Authorization": "ApiKey " + API_KEY,
    "Content-Type": "application/json",
}

query = {
    "query": {
        "bool": {
            "filter": [
                {"term": {"kibana.alert.workflow_status": "open"}}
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

alert = response.json()["hits"]["hits"][0]["_source"]

# --- pull out the IOCs we care about ---
timestamp = alert["kibana.alert.intended_timestamp"]
rule_name = alert["kibana.alert.rule.name"]
severity  = alert["kibana.alert.severity"]
reason    = alert["kibana.alert.reason"]

process      = alert["process"]["name"]
command_line = alert["process"]["command_line"]
parent       = alert["process"]["parent"]["name"]

user = alert["user"]["name"]
host = alert["host"]["name"]

print("Rule:        ", rule_name)
print("Severity:    ", severity)
print("Process:     ", process)
print("Command line:", command_line)
print("Parent:      ", parent)
print("User:        ", user)
print("Host:        ", host)
print()
print("Reason:      ", reason)
print("time of execution:", timestamp)

# This is where we are gonna give the data to Ollama so that it can be explained in simple terms

#gathering the required information to pass it on to  llama 

facts =  f"""Rule that fired: {rule_name}
Program involved: {process}
command executed by the program involved: {command_line}
started by: {parent}
User: {user}
Computer: {host}
contact: info@ajsecurity.in"""

# building the prompt that gets that explains it in simple terms

prompt = f"""You are a calm, friendly helper writing to a non-technical person whose computer flagged something unusual.

Rules:
- Simple everyday language, no technical jargon.
- Keep each section short.
- Do not add anything outside the three headings include relevant details such as the hostname and username whereever relevant and make sure to explain the exact command that was executed.

Always reply in EXACTLY this format, using these three headings and nothing else:

"
Hello there,

We detected an alert on the endpoint {host} under the username {user}

What happened:
<one or two simple sentences>

How it happened:
<one or two simple sentences>

Why it matters:
<one or two simple sentences, plus what they should do>

In case  of any issues please reach out to info@ajecurity.in"

Here is what was detected:
{facts}
"""

# passing it to ollama

ollama_response = requests.post(
    "http://localhost:11434/api/generate",
    json={
        "model": "llama3.2",
        "prompt": prompt,
        "stream": False,
    },
)

# gettingt the response from ollama

explanation = ollama_response.json()["response"]

print("---- The facts ----")
print(facts)
print()
print("---- Ollama's explanation ----")
print(explanation)

send_email("Kuac " + rule_name, explanation)
print("mail sent")
