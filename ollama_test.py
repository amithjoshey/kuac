import requests

response = requests.post(
    "http://localhost:11434/api/generate",
    json={
        "model": "llama3.2",
        "prompt": "Say hello in one short sentence.",
        "stream": False,
    },
)

answer = response.json()["response"]
print("Ollama said:", answer)
