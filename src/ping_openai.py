from pathlib import Path
from openai import OpenAI

key = (Path(__file__).parent.parent / "config" / "openai_key.txt").read_text(encoding="utf-8").strip()
client = OpenAI(api_key=key)

models = client.models.list()
print([m.id for m in models.data[:3]])
