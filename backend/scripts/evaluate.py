"""Offline live-model evaluation. Only synthetic text, no user's library or key."""
import time

from app.config import settings
from app.services.models import local_model
from app.services.rag import Source, respond


def main():
    settings.LOCAL_PORT = 18947
    evidence = [
        Source(page=1, text="The coastline survey covered 12 bays. The lead was Ana."),
        Source(page=2, text="The river study covered 8 sites. The lead was Mo."),
    ]
    cases = [
        ("Which study covered more locations and how many did each cover?",
         [], ["12", "8", "coastline"], {1, 2}),
        ("Who led it?", [{"question": "Which survey covered more locations?",
                          "answer": "The coastline survey."}], ["Ana"], {1}),
        ("Who led it?", [{"question": "Which study covered fewer sites?",
                          "answer": "The river study."}], ["Mo"], {2}),
        ("How much did the studies cost?", [], ["enough evidence"], set()),
    ]
    passed = 0
    try:
        for question, recent, expected, pages in cases:
            start = time.monotonic()
            reply = respond(question, evidence, "local", recent)
            ok = (
                reply.engine.startswith("Qwen")
                and all(word.casefold() in reply.answer.casefold() for word in expected)
                and {source.page for source in reply.sources} == pages
            )
            passed += int(ok)
            print("PASS" if ok else "FAIL", reply.engine,
                  round(time.monotonic() - start, 2), "seconds", ascii(reply.answer))
    finally:
        local_model.close()
    print(f"{passed}/{len(cases)} synthetic answer checks passed")
    if passed != len(cases):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
