# SPDX-License-Identifier: Apache-2.0
"""Keep the checkout example import working with the packaged renderer.

See cuenima_core/_render.py for the single-call recipe. The host supplies
the loaded model, permission to use the voice and an inference context.
"""
from cuenima_core._render import generate

__all__ = ["generate"]
