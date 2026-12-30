"""Local historical session with an optional masked, in-memory OpenAI key."""
import os
import threading
import time
import webbrowser
from dataclasses import replace

from run import ROOT, build


def connect_openai(app, key):
    from tennis_ai.llm import LLMClient, LLMError
    from tennis_ai.retrieval import KnowledgeIndex

    settings = replace(app.state.provider[0], llm_api_key=key, llm_enabled=True,
                       llm_base_url="https://api.openai.com/v1", embedding_mode="api")
    client = LLMClient(settings)
    index = KnowledgeIndex(settings, client)
    # Verify the corpus before enabling API mode for browser requests.
    index._dense_index()
    if index.search("How does Elo work?")["warning"]:
        raise LLMError("Embedding check failed.")
    check = client.chat([{"role": "user", "content": "Please reply with OK."}])
    if not check.get("content"):
        raise LLMError("No chat response received.")
    app.state.provider = (settings, client, index)


def main():
    import tkinter as tk
    from tkinter import ttk
    import uvicorn

    os.chdir(ROOT)
    os.environ.setdefault("OMP_NUM_THREADS", "2")
    os.environ.update(MATCHPOINT_DATA="local", LLM_ENABLED="false", EMBEDDING_MODE="local")
    app = build()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=8001))
    worker = threading.Thread(target=server.run, daemon=True)
    worker.start()
    while worker.is_alive() and not server.started:
        time.sleep(0.1)
    if not server.started or app.state.data.synthetic:
        raise SystemExit("Check port 8001 and the historical data paths.")

    url = "http://127.0.0.1:8001"
    root = tk.Tk()
    root.title("MatchPoint Analysis | Local session")
    panel = ttk.Frame(root, padding=22)
    panel.pack(fill="both", expand=True)
    ttk.Label(panel, text="MatchPoint Analysis", font=("Segoe UI", 18, "bold")).pack(anchor="w")
    status = tk.StringVar(value="Historical data ready. OpenAI is offline.")
    if app.state.local_chat is not None:
        status.set("Historical data ready. Qwen suggests questions locally. OpenAI is off.")
    ttk.Label(panel, textvariable=status, wraplength=460).pack(anchor="w", pady=10)
    ttk.Label(panel, text="OpenAI API key (optional, held in memory until you stop the app)").pack(anchor="w")
    entry = ttk.Entry(panel, show="*", width=62, exportselection=False)
    entry.pack(fill="x", pady=8)
    ttk.Label(panel, wraplength=455, text=(
        "Connecting sends a test prompt and methodology notes to OpenAI. "
        "Analysis sends recent questions and match evidence. API charges may apply. "
        "Leave blank to keep using the offline model."
    )).pack(anchor="w")

    def enable():
        key = entry.get().strip()
        entry.delete(0, tk.END)
        if not key:
            status.set("Enter a key or choose Open dashboard to stay offline.")
            return
        button.config(state="disabled")
        status.set("Checking chat and embeddings…")
        root.update_idletasks()
        try:
            connect_openai(app, key)
        except Exception as exc:
            from tennis_ai.llm import LLMError
            detail = str(exc) if isinstance(exc, LLMError) else "Connection check failed."
            status.set(detail + " Still offline. You can retry.")
            button.config(state="normal")
            return
        entry.config(state="disabled")
        status.set("OpenAI chat and embeddings connected. Refresh any open dashboard.")
        webbrowser.open(url)

    actions = ttk.Frame(panel)
    actions.pack(fill="x", pady=(16, 0))
    button = ttk.Button(actions, text="Connect and test", command=enable)
    button.pack(side="left")
    ttk.Button(actions, text="Open dashboard", command=lambda: webbrowser.open(url)).pack(side="left", padx=8)
    ttk.Button(actions, text="Stop server", command=root.destroy).pack(side="right")
    entry.focus_set()
    root.mainloop()
    server.should_exit = True
    worker.join(5)


if __name__ == "__main__":
    main()
