"""Optional local Qwen inference. Only allow supported follow-ups, never generated facts."""
from __future__ import annotations

import hashlib
import logging
import os
from pathlib import Path
from threading import Lock

from .conversation import topic_for


REVISION = "22942cb7d7ba4cc81bb4673549ca4d4614469b5e"
FILES = {
    "tokenizer.json": "a8506e7111b80c6d8635951a02eab0f4e1a8e4e5772da83846579e97b16f61bf",
    "onnx/model_int8.onnx": "41834041ab1b29eff9fc592f1a29a1844133aea35832ea9fa91682be13016100",
}
DIRECTORY = Path(__file__).resolve().parents[1] / "data" / "qwen"
LOG = logging.getLogger(__name__)


def verified(path, digest):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == digest


def choices(run):
    surface = run.surface.lower()
    options = {
        "prediction": f"Who is favored on {surface} and why?",
        "form": "How did they each do in their last five matches?",
        "h2h": f"What's their head-to-head record on {surface}?",
        "ratings": f"How do their {surface} Elo ratings compare?",
        "confidence": "How confident is this forecast?",
        "courts": "Does the favorite change across surfaces?",
        "method": "How does the model avoid data leakage?",
        "status": "How recent is the data?",
    }
    if not run.prediction:
        for topic in ("ratings", "confidence", "prediction", "courts"):
            options.pop(topic)
    elif run.topic in ("h2h", "form", "ratings", "courts", "prediction"):
        # Keep the next step about these players when the fan is comparing them.
        for topic in ("method", "status"):
            options.pop(topic)
        if run.topic in ("h2h", "form"):
            options.pop("confidence")
    recent = {topic_for(q.casefold()) for q in run.history[-2:]}
    return [q for topic, q in options.items() if topic != run.topic and topic not in recent]


class LocalChat:
    def __init__(self):
        for filename, digest in FILES.items():
            if not verified(DIRECTORY / Path(filename).name, digest):
                raise ValueError("Unexpected Qwen model file")
        import onnxruntime as ort
        from tokenizers import Tokenizer
        ort.disable_telemetry_events()
        config = ort.SessionOptions()
        config.intra_op_num_threads = 4
        self.lock = Lock()
        self.model = ort.InferenceSession(str(DIRECTORY / "model_int8.onnx"), config,
                                          providers=["CPUExecutionProvider"])
        self.tokenizer = Tokenizer.from_file(str(DIRECTORY / "tokenizer.json"))

    def followup(self, run, answer):
        import numpy as np
        questions = choices(run)
        if len(questions) < 2:
            return questions[0] if questions else None
        labels = "ABCDEFGH"[:len(questions)]
        candidates = "\n".join(f"{label}. {q}" for label, q in zip(labels, questions))
        context = (run.question[:180] + "\n" + answer[:360]).replace("<|", "")
        prompt = ("<|im_start|>system\nChoose the most useful next question about this tennis "
                  "matchup. Respond with one letter.<|im_end|>\n<|im_start|>user\n"
                  f"{context}\n{candidates}<|im_end|>\n<|im_start|>assistant\n")
        # A single constrained token decides which vetted question to offer. Bound the
        # prompt and serialize CPU inference to cap memory even with concurrent users.
        with self.lock:
            ids = self.tokenizer.encode(prompt).ids[-384:]
            inputs = {"input_ids": np.array([ids], dtype=np.int64),
                      "attention_mask": np.ones((1, len(ids)), dtype=np.int64),
                      "position_ids": np.arange(len(ids), dtype=np.int64)[None]}
            for item in self.model.get_inputs():
                if item.name.startswith("past_key_values."):
                    inputs[item.name] = np.empty((1, 2, 0, 64), dtype=np.float32)
            logits = self.model.run(["logits"], inputs)[0][0, -1]
            tokens = [self.tokenizer.token_to_id(label) for label in labels]
            return questions[int(np.argmax(logits[tokens]))]


def load_local():
    if os.getenv("MATCHPOINT_LOCAL_CHAT") != "1":
        return None
    try:
        return LocalChat()
    except Exception as exc:
        LOG.warning("Local suggestions unavailable (%s). Continuing offline.", type(exc).__name__)
        return None


def install():
    import requests
    from tempfile import TemporaryDirectory
    DIRECTORY.mkdir(parents=True, exist_ok=True)
    base = "https://huggingface.co/onnx-community/Qwen2.5-0.5B-Instruct/resolve/" + REVISION
    with TemporaryDirectory(dir=DIRECTORY) as temp:
        for filename, digest in FILES.items():
            target = DIRECTORY / Path(filename).name
            if target.exists() and verified(target, digest):
                continue
            if target.exists():
                raise ValueError(f"Existing {target.name} has an unexpected checksum")
            download = Path(temp) / target.name
            with requests.get(f"{base}/{filename}", stream=True, timeout=120) as response:
                response.raise_for_status()
                with download.open("wb") as stream:
                    for block in response.iter_content(1024 * 1024):
                        stream.write(block)
            if not verified(download, digest):
                raise ValueError(f"Incorrect checksum for {filename}")
            download.replace(target)
    print("Verified the local Qwen files. Set MATCHPOINT_LOCAL_CHAT=1 to enable suggestions.")


if __name__ == "__main__":
    install()
