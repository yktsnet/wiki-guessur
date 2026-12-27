import argparse

from . import config


def _seeds(spec: str) -> list[int]:
    """Accept the form "0..9" or "0,3,5"."""
    if ".." in spec:
        a, b = spec.split("..")
        return list(range(int(a), int(b) + 1))
    return [int(s) for s in spec.split(",")]


def main() -> None:
    p = argparse.ArgumentParser(prog="wiki-guessur")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("fetch", help="fetch the Wikipedia dump (idempotent)")

    g = sub.add_parser("generate", help="generate a corpus, deterministic by seed")
    g.add_argument("--seed", type=int, required=True)

    METHODS = ["formula", "gbdt", "random", "mention-min", "mention-max"]

    e = sub.add_parser("eval", help="measure MRR for one configuration and one seed")
    e.add_argument("--method", choices=METHODS, required=True)
    e.add_argument("--seed", type=int, required=True)
    e.add_argument("--k-cap", type=int, help="difficulty knob: upper limit of the number of candidates")
    e.add_argument("--llm", action="store_true", help="add the LLM re-judgment layer (needs GEMINI_API_KEY)")

    c = sub.add_parser("compare", help="run all configurations and seeds in one go")
    c.add_argument("--seeds", type=_seeds, required=True, help='e.g. "0..4" or "0,2,5"')
    c.add_argument("--methods", default="formula,gbdt,random,mention-min,mention-max")

    d = sub.add_parser("diagnose", help="diagnostic statistics of a corpus (mention rate, candidate count distribution, random baseline)")
    d.add_argument("--seeds", type=_seeds, required=True)

    w = sub.add_parser("sweep", help="evaluate while sweeping the difficulty knob (candidate count limit)")
    w.add_argument("--seeds", type=_seeds, required=True)
    w.add_argument("--methods", default="formula,gbdt")
    w.add_argument("--caps", type=_seeds, default=[2, 4, 6, 8, 10], help='e.g. "2,4,6,8,10"')

    sub.add_parser("report", help="aggregate results.jsonl and print the matrix")

    args = p.parse_args()
    cfg = config.load()

    if args.cmd == "fetch":
        from . import fetch
        fetch.run(cfg)
    elif args.cmd == "generate":
        from . import generate
        generate.run(cfg, args.seed)
    elif args.cmd == "eval":
        from . import evaluate
        evaluate.run(cfg, args.seed, args.method, k_cap=args.k_cap, llm=args.llm)
    elif args.cmd == "diagnose":
        from . import diagnose
        for seed in args.seeds:
            diagnose.run(seed)
    elif args.cmd == "sweep":
        from . import evaluate
        for seed in args.seeds:
            ctx = evaluate.load_context(seed)
            for cap in args.caps:
                for m in args.methods.split(","):
                    evaluate.run(cfg, seed, m, k_cap=cap, context=ctx)
        from . import report
        report.run()
    elif args.cmd == "compare":
        from . import evaluate, generate
        for seed in args.seeds:
            generate.run(cfg, seed)
            ctx = evaluate.load_context(seed)
            for m in args.methods.split(","):
                evaluate.run(cfg, seed, m, context=ctx)
        from . import report
        report.run()
    elif args.cmd == "report":
        from . import report
        report.run()
