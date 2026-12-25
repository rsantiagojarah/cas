"""Progreso por stderr; no forma parte del reporte ni de los resultados estructurales."""
import sys


def show_progress(event):
    stage = event["stage"]
    if event["phase"] == "start":
        text = f"[CAS] {stage}: iniciando"
    elif event["phase"] == "done":
        text = f"[CAS] {stage}: {event['seconds']:.2f} s"
    else:
        text = f"[CAS] {stage}: {event['completed']}/{event['total']}"
    print(text, file=sys.stderr, flush=True)
