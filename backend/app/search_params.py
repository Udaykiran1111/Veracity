def parse_types(raw):
    allowed = {"equity", "etf", "index"}
    return [t for t in str(raw or "equity,etf").lower().split(",") if t in allowed]
