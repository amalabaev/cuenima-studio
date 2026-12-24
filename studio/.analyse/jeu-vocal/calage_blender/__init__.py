"""Calage de bouches sur un mix global au format Jeu vocal."""


def exporter(timeline, out_dir, fps=24):
    """Load the audio stack only when generating animation frames."""
    from .export import exporter as export_timeline
    return export_timeline(timeline, out_dir, fps)


__all__ = ['exporter']
