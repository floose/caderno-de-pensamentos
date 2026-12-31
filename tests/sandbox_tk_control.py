"""Controle negativo de memória com Tk e fontes do sistema, sem importar o Caderno."""

import gc
import os
from pathlib import Path
import time
import tkinter as tk
from tkinter import font


def render_text(root, visible):
    """Cria e descarta um editor e fontes comuns para isolar o custo do Tk."""
    frame = tk.Frame(root)
    frame.pack()
    editor = tk.Text(frame, font=("Georgia", 14))
    editor.pack()
    for family, size in (("Arial", 12), ("Georgia", 22), ("Courier New", 12)):
        editor.tag_configure(family, font=(family, size))
        editor.insert("end", "Exemplo sintético.\n", family)
        font.Font(root=root, family=family, size=size).measure("Teste de medição")
    if visible:
        root.deiconify()
    root.update()
    if visible:
        root.withdraw()
    frame.destroy()
    root.update()
    gc.collect()


def main():
    """Aguarda medições externas em três pontos e encerra a janela oculta."""
    if Path.home().parts[-4:] != ("Library", "Containers", "org.caderno.tk-control", "Data"):
        raise SystemExit("Container exclusivo de teste requerido")
    root = tk.Tk()
    root.withdraw()
    root.geometry("280x110")
    try:
        for cycle in range(101):
            if cycle:
                render_text(root, visible=cycle in (1, 10, 100))
            if cycle in (0, 10, 100):
                print(f"cycle={cycle} pid={os.getpid()}", flush=True)
                time.sleep(10)
    finally:
        root.destroy()


if __name__ == "__main__":
    main()
