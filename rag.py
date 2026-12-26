"""Split the handbooks by heading, embed each section and search with pgvector."""

import re

from functools import cache
from pathlib import Path

import ctranslate2
import numpy as np
import onnxruntime as ort
import psycopg
from pgvector.psycopg import register_vector
from tokenizers import Tokenizer


@cache
def load_model():
    tokenizer = Tokenizer.from_file("models/minilm/tokenizer.json")
    tokenizer.no_padding()
    tokenizer.enable_truncation(max_length=256)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    model = ort.InferenceSession("models/minilm/model_quantized.onnx", options)
    return tokenizer, model


def embed(text):
    tokenizer, model = load_model()
    tokens = tokenizer.encode(text)
    inputs = {
        "input_ids": np.array([tokens.ids]),
        "attention_mask": np.array([tokens.attention_mask]),
        "token_type_ids": np.array([tokens.type_ids]),
    }
    # One sentence vector is the mean of its token vectors (no padding).
    return model.run(None, inputs)[0][0].mean(axis=0)


def index_policies():
    with psycopg.connect() as db:
        register_vector(db)
        db.execute("DELETE FROM policies")
        for path in sorted(Path("policies").glob("*.md")):
            for section in path.read_text().split("\n## ")[1:]:
                title, body = section.strip().split("\n", 1)
                source = f"{path.stem.upper()} handbook · {title}"
                db.execute("INSERT INTO policies VALUES (%s, %s, %s)",
                           (source, body, embed(title + ". " + body)))


def search(question):
    query = re.sub(r"\b(mfa|2fa)\b", "two-factor authentication", question, flags=re.I)
    query = re.sub(r"\b(pto|vacation|time off)\b", "annual leave", query, flags=re.I)
    query = re.sub(r"\bwfh\b", "work from home", query, flags=re.I)
    query = re.sub(r"(?i)(?:my email is |email me at |call me at )?\[(email|number|name|ID)\]", "", query)
    query = re.sub(r"(?i)password length", "password reset length", query)

    with psycopg.connect() as db:
        register_vector(db)
        matches = db.execute(
            """SELECT source, content, 1 - (embedding <=> %s) AS similarity
               FROM policies ORDER BY similarity DESC LIMIT 3""",
            (embed(query),),
        ).fetchall()

    # Similarity alone can confuse a different kind of leave with annual leave.
    if re.search(r"\b(maternity|parental|paternity|bereavement|marriage|unpaid|sabbatical|"
                 r"stipend|reimbursement|bonus|insurance|dental|salary|timeout|expiry|expire|"
                 r"replacement|replace|new laptop|buy|purchase)\b", query, re.I):
        return None
    for source, body, score in matches:
        if score < 0.40:
            break
        if "Carrying" in source and not re.search(r"carry|roll|unused|forward", query, re.I):
            continue
        if "Lost or stolen" in source and not re.search(r"lost|stolen|missing|lose|theft", query, re.I):
            continue
        return source, body
    return None


@cache
def load_generator():
    tokenizer = Tokenizer.from_file("models/flan/tokenizer.json")
    model = ctranslate2.Translator("models/flan", device="cpu", compute_type="int8", intra_threads=2)
    return tokenizer, model


def generate(question, passage):
    """Use the generated short answer to select supporting text from the policy."""
    tokenizer, model = load_generator()
    prompt = f"Context: {passage}\nQuestion: {question}\nAnswer:"
    tokens = tokenizer.encode(prompt).tokens
    output = model.translate_batch([tokens], beam_size=2, max_decoding_length=60)[0]
    answer = tokenizer.decode([tokenizer.token_to_id(t) for t in output.hypotheses[0]])

    # Keep every step for instructions. For short factual answers like "20 days",
    # return the complete sentence from the handbook to preserve units and context.
    fact = answer.strip(" .").lower()
    if fact and re.search(r"\b(how many|how much|who|when|how long|how often)\b", question, re.I):
        for sentence in passage.split(". "):
            if re.search(r"\b" + re.escape(fact) + r"\b", sentence.lower()):
                return sentence.rstrip(".") + "."
    return passage
