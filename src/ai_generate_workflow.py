import os, csv, json, difflib
from openai import OpenAI

# --- API key from file ---
KEY_PATH = os.path.join("..", "config", "openai_key.txt")
with open(KEY_PATH, "r", encoding="utf-8") as f:
    api_key = f.read().strip()
client = OpenAI(api_key=api_key)

# --- Load AI memory (vocabulary) ---
MEM_PATH = os.path.join("..", "config", "ai_memory.json")
with open(MEM_PATH, "r", encoding="utf-8") as f:
    MEM = json.load(f)

ACTIONS = MEM.get("actions", [])
DEVICES = MEM.get("devices", [])
TOOLS   = MEM.get("tools", [])
HANDS   = MEM.get("hands", ["one","two"])

def nearest(allowed, val):
    val = (val or "").strip().lower()
    if not allowed:
        return val
    if val in allowed:
        return val
    m = difflib.get_close_matches(val, allowed, n=1, cutoff=0.6)
    return m[0] if m else (allowed[0] if allowed else val)

def system_prompt():
    def join(xs, cap):
        xs = list(dict.fromkeys([x for x in xs if x]))[:cap]  # dedupe + cap
        return ", ".join(xs) if xs else "(none)"

    return f"""You convert a natural-language request into a short CSV workflow for a video synthesizer.
Use ONLY the following exact vocab values when possible; if unsure, pick the closest:

Allowed actions: {join(ACTIONS, 300)}
Allowed devices: {join(DEVICES, 300)}
Allowed tools: {join(TOOLS, 300)}
Allowed hands: {join(HANDS, 10)}

CSV columns (include header): step,action,device,tool_pref,hands_pref,notes
Rules:
- Keep steps short (3–8 total).
- step must be 1..N.
- Only use allowed values for action/device/tool_pref/hands_pref. If none fits, choose the closest allowed value.
- notes is free text (short).
- No extra columns, no code fences.
Example:
step,action,device,tool_pref,hands_pref,notes
1,open,pc_case,screwdriver,two,remove side panel
2,inspect,motherboard,gloves,one,visual check for loose cables
3,close,pc_case,screwdriver,two,secure panel
"""

def generate_workflow_csv(prompt, output_csv=os.path.join("..","data","scripts","ai_generated_workflow.csv")):
    print("🔁 Sending prompt to GPT...")
    resp = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": system_prompt()},
            {"role": "user", "content": prompt}
        ],
        temperature=0.3
    )
    reply = resp.choices[0].message.content.strip()
    print("\n📋 GPT Response:\n", reply)

    # Parse rows
    lines = [ln.strip() for ln in reply.splitlines() if ln.strip()]
    # Ensure header exists
    if not lines or not lines[0].lower().startswith("step,"):
        lines.insert(0, "step,action,device,tool_pref,hands_pref,notes")
    rows = [line.split(",") for line in lines]

    # Normalize + validate each data row
    hdr = [h.strip().lower() for h in rows[0]]
    def idx(name): return hdr.index(name)
    for i in range(1, len(rows)):
        # pad/truncate to 6 columns
        row = rows[i] + [""] * (6 - len(rows[i]))
        row = row[:6]
        # normalize slot values
        row[idx("action")]    = nearest(ACTIONS, row[idx("action")])
        row[idx("device")]    = nearest(DEVICES, row[idx("device")])
        row[idx("tool_pref")] = nearest(TOOLS,   row[idx("tool_pref")])
        row[idx("hands_pref")] = nearest(HANDS,  row[idx("hands_pref")])
        # step reindex to 1..N
        row[idx("step")] = str(i)
        rows[i] = row

    os.makedirs(os.path.dirname(output_csv), exist_ok=True)
    with open(output_csv, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(rows)

    print(f"\n✅ Saved {len(rows)-1} steps to {output_csv}")

if __name__ == "__main__":
    user_input = input("💬 Describe the task (e.g. 'install the front panel'): ")
    generate_workflow_csv(user_input)
