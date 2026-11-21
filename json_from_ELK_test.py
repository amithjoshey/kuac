import requests
import json
import os
from dotenv import load_dotenv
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

print(json.dumps(alert, indent=2))

