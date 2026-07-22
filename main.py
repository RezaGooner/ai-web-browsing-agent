import tkinter as tk
from tkinter import messagebox

from web_agent_gui import WebAgentGUI


def main() -> None:
    try:
        root = tk.Tk()
        WebAgentGUI(root)
        root.mainloop()

    except Exception as error:
        try:
            messagebox.showerror(
                "خطای اجرای برنامه",
                f"{type(error).__name__}: {error}",
            )
        except Exception:
            print(
                f"{type(error).__name__}: {error}"
            )


if __name__ == "__main__":
    main()
