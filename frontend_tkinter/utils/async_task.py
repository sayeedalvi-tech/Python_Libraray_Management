"""
frontend_tkinter/utils/async_task.py
Thread management utility to prevent Tkinter UI freezes during REST API calls.
Executes work on a worker thread and delivers results back to Tk via root.after().
"""
import threading
from typing import Any, Callable, Optional
import tkinter as tk


def run_async(
    widget: tk.Misc,
    task_func: Callable[[], Any],
    on_success: Callable[[Any], None],
    on_error: Optional[Callable[[Exception], None]] = None,
    on_finally: Optional[Callable[[], None]] = None,
) -> None:
    """
    Run `task_func` in a background thread.
    When complete, invoke `on_success(result)` or `on_error(exception)` on the Tkinter event loop.
    Finally, optionally invoke `on_finally()`.
    """
    def worker():
        try:
            result = task_func()
            try:
                widget.after(0, lambda: on_success(result))
            except Exception:
                pass
        except Exception as exc:
            if on_error:
                try:
                    widget.after(0, lambda: on_error(exc))
                except Exception:
                    pass
            else:
                print(f"[AsyncTask Error] {exc}")
        finally:
            if on_finally:
                try:
                    widget.after(0, on_finally)
                except Exception:
                    pass

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
