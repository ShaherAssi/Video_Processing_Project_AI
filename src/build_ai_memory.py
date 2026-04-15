import os, json, pandas as pd

CATALOG_PATH = os.path.join("..", "data", "catalog.csv")
MEM_PATH = os.path.join("..", "config", "ai_memory.json")

def norm(s):
    return str(s).strip().lower()

def main():
    if not os.path.exists(CATALOG_PATH):
        raise FileNotFoundError(f"Catalog not found at {CATALOG_PATH}")

    df = pd.read_csv(CATALOG_PATH)

    def pick(colnames):
        for c in colnames:
            if c in df.columns:
                return sorted({norm(x) for x in df[c].dropna() if str(x).strip()})
        return []

    actions = pick(["action"])
    devices = pick(["device", "location"])   # fallback if old catalogs used 'location'
    tools   = pick(["tool", "tool_pref"])
    hands   = pick(["hands", "hands_pref"])

    os.makedirs(os.path.dirname(MEM_PATH), exist_ok=True)
    with open(MEM_PATH, "w", encoding="utf-8") as f:
        json.dump(
            {
                "actions": actions[:400],   # cap to keep prompts compact
                "devices": devices[:400],
                "tools": tools[:400],
                "hands": hands[:50],
            },
            f,
            ensure_ascii=False, indent=2
        )

    print(f"✅ Wrote memory to {MEM_PATH}")
    print(f"  actions={len(actions)} devices={len(devices)} tools={len(tools)} hands={len(hands)}")

if __name__ == "__main__":
    main()
