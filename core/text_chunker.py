from config.settings import SIZE, OVERLAP, AppError


def chunks(page, doc_id, model, size=SIZE, overlap=OVERLAP):
    name, number, text = page
    tokenizer = model.tokenizer
    limit = min(size, model.max_seq_length - tokenizer.num_special_tokens_to_add(pair=False))
    if not 0 <= overlap < limit:
        raise AppError(f"Choose a nonnegative overlap below {limit} tokens.")
    offsets = tokenizer(text, add_special_tokens=False, truncation=False,
                        return_offsets_mapping=True, verbose=False)["offset_mapping"]
    start = 0
    while start < len(offsets):
        end = min(start + limit, len(offsets))
        # Re-tokenizing a substring starting inside a word can add tokens.
        while end > start:
            part = text[offsets[start][0]:offsets[end - 1][1]]
            if len(tokenizer.encode(part, add_special_tokens=False)) <= limit:
                break
            end -= 1
        if end == start:
            raise AppError("Unable to split this page. Check your chunk size.")
        key = f"{doc_id}:{number}:{start}"
        yield part, dict(filename=name, page=number, chunk_id=key, document_id=doc_id)
        if end == len(offsets):
            break
        start = max(start + 1, end - overlap)
