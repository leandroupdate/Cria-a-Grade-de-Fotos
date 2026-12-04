# É necessário instalar a biblioteca ttkbootstrap para a nova interface
# Execute no seu terminal: pip install ttkbootstrap Pillow reportlab
import os
import re
import math
import tkinter as tk
import ttkbootstrap as ttk
from ttkbootstrap.constants import *
from tkinter import filedialog, messagebox, colorchooser, simpledialog
from PIL import Image, ImageTk, ImageOps, ImageChops, ImageDraw, ImageFont
import webbrowser
from tkinter import font as tkfont
from pathlib import Path

try:
    from direct2d_renderer import Direct2DRenderer
except Exception:
    Direct2DRenderer = None
import hashlib
import json
import sys
import tempfile
import shutil
import zipfile
from collections import OrderedDict
import threading
import queue
import io
import time
from concurrent.futures import ThreadPoolExecutor

# Cache das fontes já incorporadas no PDF (evita varrer a pasta de fontes a cada página).
_PDF_FONT_CACHE = {}


class RoundedCard(ttk.Frame):
    """Container com borda arredondada para agrupar controles da interface."""

    def __init__(self, master, text="", padding=8, **kwargs):
        super().__init__(master, padding=0, **kwargs)
        root = self.winfo_toplevel()
        self._background = root.style.colors.get("bg")
        self._border_color = root.style.colors.get("info")
        self._border_canvas = tk.Canvas(
            self, highlightthickness=0, bd=0, bg=self._background
        )
        self._border_canvas.place(x=0, y=0, relwidth=1, relheight=1)
        self._border_canvas.tk.call("lower", self._border_canvas._w)

        self.body = ttk.Frame(self, padding=padding)
        self.body.pack(
            fill=BOTH, expand=True, padx=8,
            pady=(16 if text else 8, 8)
        )

        if text:
            ttk.Label(
                self,
                text=text,
                background=self._background,
                foreground=self._border_color,
                font=("Segoe UI", 9, "bold"),
            ).place(x=16, y=0)

        self.bind("<Configure>", self._draw_border)

    def _draw_border(self, event):
        width, height = event.width, event.height
        if width < 2 or height < 2:
            return

        radius = min(12, width / 4, height / 4)
        corners = (
            (radius, radius, 180, 270),
            (width - radius, radius, 270, 360),
            (width - radius, height - radius, 0, 90),
            (radius, height - radius, 90, 180),
        )
        points = []
        for center_x, center_y, start, end in corners:
            for angle in range(start, end + 1, 15):
                radians = math.radians(angle)
                points.extend((
                    center_x + radius * math.cos(radians),
                    center_y + radius * math.sin(radians),
                ))
        points.extend(points[:2])
        self._border_canvas.delete("card-border")
        self._border_canvas.create_line(
            *points, fill=self._border_color, width=1, tags="card-border"
        )


class RoundedButton(tk.Canvas):
    """Botão desenhado em canvas para permitir cantos arredondados."""

    def __init__(self, master, text="", command=None, bootstyle="info", state=NORMAL, **kwargs):
        self._app_root = master.winfo_toplevel()
        self._text = text
        self._command = command
        self._state = state
        self._set_bootstyle(bootstyle)
        self._hovered = False
        self._pressed = False
        self._font = tkfont.Font(family="Segoe UI", size=9, weight="bold")
        requested_width = max(90, self._font.measure(text) + 32)
        super().__init__(
            master,
            width=requested_width,
            height=36,
            highlightthickness=0,
            bd=0,
            bg=self._app_root.style.colors.get("bg"),
            cursor="hand2" if state != DISABLED else "",
            takefocus=True,
            **kwargs,
        )
        self.bind("<Configure>", self._draw_button)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<Return>", self._on_key_activate)
        self.bind("<space>", self._on_key_activate)
        self.bind("<FocusIn>", self._draw_button)
        self.bind("<FocusOut>", self._draw_button)
        self._draw_button()

    def _set_bootstyle(self, bootstyle):
        tokens = set(str(bootstyle).lower().replace("-", " ").split())
        self._outline_style = "outline" in tokens
        self._button_color_name = next(
            (name for name in ("primary", "secondary", "success", "info", "warning", "danger", "light", "dark", "purple") if name in tokens),
            "info",
        )

    def _on_enter(self, _event):
        self._hovered = True
        self._draw_button()

    def _on_leave(self, _event):
        self._hovered = False
        self._pressed = False
        self._draw_button()

    def _on_press(self, _event):
        if self._state != DISABLED:
            self.focus_set()
            self._pressed = True
            self._draw_button()

    def _on_release(self, event):
        should_invoke = (
            self._pressed and self._state != DISABLED
            and 0 <= event.x <= self.winfo_width()
            and 0 <= event.y <= self.winfo_height()
        )
        self._pressed = False
        self._draw_button()
        if should_invoke:
            self.invoke()

    def _on_key_activate(self, _event):
        self.invoke()
        return "break"

    def _draw_button(self, _event=None):
        width, height = self.winfo_width(), self.winfo_height()
        if width < 2 or height < 2:
            return

        colors = self._app_root.style.colors
        disabled = self._state == DISABLED
        hovered = self._hovered or self._pressed
        button_color = (
            "#4b1f72" if self._button_color_name == "purple"
            else colors.get(self._button_color_name)
        )
        fill = colors.get("bg") if self._outline_style else button_color
        foreground = button_color if self._outline_style else "#ffffff"
        outline = button_color
        if hovered:
            fill = button_color
            foreground = "#ffffff"
            outline = "#ffffff"
        if disabled:
            fill = colors.get("bg")
            foreground = "#9ca3af"
            outline = colors.get("border")

        radius = min(16, height / 2, width / 4)
        corners = (
            (radius, radius, 180, 270),
            (width - radius, radius, 270, 360),
            (width - radius, height - radius, 0, 90),
            (radius, height - radius, 90, 180),
        )
        points = []
        for center_x, center_y, start, end in corners:
            for angle in range(start, end + 1, 15):
                radians = math.radians(angle)
                points.extend((
                    center_x + radius * math.cos(radians),
                    center_y + radius * math.sin(radians),
                ))
        points.extend(points[:2])

        self.delete("button")
        self.create_polygon(
            *points, fill=fill, outline=outline, width=1, tags="button"
        )
        self.create_text(
            width / 2, height / 2, text=self._text, fill=foreground,
            font=self._font, tags="button"
        )

    def invoke(self):
        if self._state != DISABLED and self._command is not None:
            return self._command()
        return None

    def configure(self, cnf=None, **kwargs):
        if cnf:
            kwargs.update(cnf)
        if not kwargs:
            return super().configure()

        redraw = False
        if "text" in kwargs:
            self._text = kwargs.pop("text")
            redraw = True
        if "command" in kwargs:
            self._command = kwargs.pop("command")
        if "state" in kwargs:
            self._state = kwargs.pop("state")
            self.configure(cursor="hand2" if self._state != DISABLED else "")
            redraw = True
        if "bootstyle" in kwargs:
            self._set_bootstyle(kwargs.pop("bootstyle"))
            redraw = True
        result = super().configure(**kwargs) if kwargs else None
        if redraw:
            self._draw_button()
        return result

    config = configure


class GridMakerApp:
    """
    Uma aplicação de desktop para criar grades de fotos otimizadas, com
    traçado em volta das fotos, exportação em lote e recorte automático
    ou ajuste manual da última grade por tamanho.
    """
    def __init__(self, root):
        self.root = root
        self.root.title("Gerador Profissional de Grades de Fotos")
        self.root.geometry("1480x880")
        self.root.minsize(1100, 700)
        self._configure_app_icon()
        self._app_data_dir = Path(
            os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))
        ) / "CriadorDeGrade"
        self._custom_presets_file = self._app_data_dir / "presets_personalizados.json"
        self._folder_history_file = self._app_data_dir / "ultimas_pastas.json"
        try:
            with self._folder_history_file.open("r", encoding="utf-8") as history_file:
                folder_history = json.load(history_file)
        except (OSError, ValueError, TypeError):
            folder_history = {}
        saved_source_folder = str(folder_history.get("source", "") or "")
        saved_destination_folder = str(folder_history.get("destination", "") or "")
        self._last_source_folder = saved_source_folder if os.path.isdir(saved_source_folder) else ""
        self._last_destination_folder = saved_destination_folder if os.path.isdir(saved_destination_folder) else ""
        self._legacy_custom_presets_file = Path(__file__).resolve().with_name("presets_personalizados.json")
        self.custom_presets = self._load_custom_presets()
        self._custom_preset_selection_initialized = False
        self.gdrive_folder_id_var = tk.StringVar(value="")
        self.gdrive_folder_preset_var = tk.StringVar(value="")
        self.gdrive_folder_name_var = tk.StringVar(value="")
        # ID ativo do preset selecionado; permanece interno, sem preencher os campos visíveis.
        self._selected_drive_folder_id = ""
        self.gdrive_last_link = ""
        self._drive_folder_presets_file = self._app_data_dir / "presets_pastas_google_drive.json"
        self.drive_folder_presets = self._load_drive_folder_presets()
        self.wireframe_show_photos_var = tk.BooleanVar(value=False)
        self._wireframe_thumbnail_cache = OrderedDict()
        self._wireframe_thumbnail_cache_pixels = 0
        self._wireframe_photo_refs = []
        self._wireframe_thumbnail_view_pixels = 0
        self._wireframe_thumbnail_view_count = 0
        self._d2d_renderer = None
        self._d2d_scene = None
        self._d2d_after_id = None
        self._wireframe_scroll_after_id = None
        self._wireframe_scroll_render_after_id = None
        self._wireframe_last_scroll_origin = None
        # O HwndRenderTarget desenhado no HWND do Canvas pode ser apagado
        # pelo repintado do Tk durante a rolagem. Use o Canvas nativo, que
        # mantém o wireframe integrado ao sistema de rolagem do próprio Tk.
        self._d2d_disabled = True
        
        self.vertical_files = []
        self.horizontal_files = []
        self.final_image_high_res = None # Para salvar em alta resolução
        self.final_image_preview = None  # Para exibir na tela em baixa resolução
        self.final_image_dpi = None      # DPI da última grade gerada
        self.final_pdf_layout = None     # Configurações e fotos da pré-visualização
        self._pdf_saving = False         # True enquanto o PDF é gravado em segundo plano
        self.photo_image_tk = None       # Referência para a imagem do Tkinter
        self.destination_folder_path = tk.StringVar(value=self._last_destination_folder)
        self.source_folder_path = self._last_source_folder
        self.CM_TO_INCH = 1 / 2.54
        # Guardar o limite original de píxeis da Pillow para restaurá-lo mais tarde
        self.ORIGINAL_MAX_IMAGE_PIXELS = Image.MAX_IMAGE_PIXELS
        
        # Variáveis para as opções de texto
        self.text_align_var = tk.StringVar(value="Esquerda")
        self.text_position_var = tk.StringVar(value="Na Margem")
        self.text_enabled_var = tk.BooleanVar(value=True)
        self.show_path_var = tk.BooleanVar(value=True)
        self.show_count_var = tk.BooleanVar(value=True)
        self.show_index_var = tk.BooleanVar(value=True)
        self.show_filename_var = tk.BooleanVar(value=True)
        self.font_size_var = tk.StringVar(value="25")
        self.path_depth_var = tk.StringVar(value="3")
        self.font_family_var = tk.StringVar(value="Arial")
        self.text_color_var = tk.StringVar(value="black")
        # Dicionário com o ajuste individual de altura da última grade (V e H) e união (True/False) por tamanho
        self.individual_last_heights = {
            size_key: {"V": "", "H": "", "merge_v": False, "merge_h": False, "merge_vh": False}
            for size_key in ("Todos", "40x60", "60x80", "60x90", "50x75")
        }
        self._syncing_last_height_ui = False

        # Variáveis ativas ligadas aos campos da barra superior de pré-visualização
        self.last_page_height_v_var = tk.StringVar(value="")
        self.last_page_height_h_var = tk.StringVar(value="")
        self.merge_v_var = tk.BooleanVar(value=False)
        self.merge_h_var = tk.BooleanVar(value=False)
        self.merge_vh_var = tk.BooleanVar(value=False)
        # Uniões globais das últimas grades de presets diferentes.
        self.merge_presets_v_var = tk.BooleanVar(value=False)
        self.merge_presets_h_var = tk.BooleanVar(value=False)
        self.merge_presets_vh_var = tk.BooleanVar(value=False)
        self.preview_size_var = tk.StringVar(value="")
        self.preview_orientation_var = tk.StringVar(value="V")
        self.preview_grade_target_var = tk.StringVar(value="first")

        # Edição leve pelo wireframe: ajustes individuais por arquivo, com encaixe magnético entre vizinhos.
        # dx/dy são deslocamentos em centímetros; angle gira a foto/célula em passos de 90°.
        self._photo_layout_edits = {}
        self._wireframe_items = []
        self._wireframe_context = None
        self._wireframe_drag_data = None
        self._selected_photo_path = None
        self._wireframe_scale = 1.0
        self._wireframe_origin = (0.0, 0.0)
        self._wireframe_zoom = 1.0
        self._wireframe_zoom_after_id = None
        # Mantém escala/origem estáveis quando a página cresce para baixo ou recebe zoom.
        self._wireframe_expanded_view = None

        self._create_app_header()

        # --- Layout Principal com PanedWindow refinado para responsividade ---
        self.paned_window = ttk.Panedwindow(self.root, orient=HORIZONTAL)
        self.paned_window.pack(fill=BOTH, expand=True, padx=16, pady=(0, 12))

        # Frame para os controles do painel esquerdo.
        self.control_container = ttk.Frame(self.paned_window)
        self.paned_window.add(self.control_container, weight=2)
        self.control_frame_parent = ttk.Frame(self.control_container, padding=8)
        self.control_frame_parent.pack(fill=BOTH, expand=True)

        # Frame para a pré-visualização (painel direito do PanedWindow)
        self.preview_frame = ttk.Frame(self.paned_window, padding=8)
        self.paned_window.add(self.preview_frame, weight=5)

        self.create_control_widgets(self.control_frame_parent)
        self.create_preview_widgets(self.preview_frame)
        self._create_status_bar()
        if self._last_source_folder:
            self.source_folder_button.configure(bootstyle="success")
        if self._last_destination_folder:
            self.destination_folder_button.configure(bootstyle="success")
            self.dest_folder_label.config(text=self._last_destination_folder)

        self._add_trace_listeners() # Adiciona os "listeners" após a criação dos widgets
        self.root.bind('<Configure>', self._on_resize)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _configure_app_icon(self):
        """Aplica o ícone à janela Tk e prepara os ícones nativos do Windows."""
        base_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
        ico_path = base_dir / "Icone.ico"
        png_path = base_dir / "Icone.png"
        self._app_icon_images = []
        self._win32_icon_handles = []
        self._win32_user32 = None
        self._app_icon_path = str(ico_path) if ico_path.is_file() else None

        try:
            if ico_path.is_file():
                self.root.iconbitmap(default=str(ico_path))
                self.root.iconbitmap(str(ico_path))

            if png_path.is_file():
                with Image.open(png_path) as source:
                    icon = source.convert("RGBA")
                    for size in (32, 48, 64):
                        image = icon.resize((size, size), Image.Resampling.LANCZOS)
                        self._app_icon_images.append(ImageTk.PhotoImage(image))
                if self._app_icon_images:
                    self.root.iconphoto(True, *self._app_icon_images)
        except (OSError, tk.TclError) as error:
            print(f"Não foi possível aplicar o ícone pelo Tkinter: {error}")

        # O Tkinter nem sempre entrega o WM_SETICON ao HWND que o Explorer
        # consulta para desenhar o botão da barra de tarefas. Aplicamos também
        # os ícones grande e pequeno diretamente na janela nativa do Windows.
        if os.name == "nt" and ico_path.is_file():
            try:
                import ctypes

                user32 = ctypes.WinDLL("user32", use_last_error=True)
                user32.LoadImageW.argtypes = [
                    ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint,
                    ctypes.c_int, ctypes.c_int, ctypes.c_uint
                ]
                user32.LoadImageW.restype = ctypes.c_void_p

                image_icon = 1
                load_from_file = 0x0010
                small_icon = user32.LoadImageW(
                    None, str(ico_path), image_icon, 16, 16, load_from_file
                )
                large_icon = user32.LoadImageW(
                    None, str(ico_path), image_icon, 32, 32, load_from_file
                )
                self._win32_icon_handles = [
                    int(handle) for handle in (small_icon, large_icon) if handle
                ]
                self._win32_user32 = user32
                if not self._win32_icon_handles:
                    raise OSError(ctypes.get_last_error(), "LoadImageW não carregou Icone.ico")

                self.root.after(150, self._apply_win32_app_icons)
                self.root.after(900, self._apply_win32_app_icons)
            except Exception as error:
                print(f"Não foi possível preparar o ícone nativo do Windows: {error}")

    def _apply_win32_app_icons(self):
        """Define WM_SETICON no HWND principal e no ícone de classe do Windows."""
        try:
            if not self._win32_user32 or not self._win32_icon_handles:
                return
            import ctypes

            user32 = self._win32_user32
            user32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
            user32.GetAncestor.restype = ctypes.c_void_p
            user32.SendMessageW.argtypes = [
                ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t
            ]
            user32.SendMessageW.restype = ctypes.c_ssize_t

            hwnd = ctypes.c_void_p(int(self.root.winfo_id()))
            root_hwnd = user32.GetAncestor(hwnd, 2) or hwnd
            small_icon, large_icon = self._win32_icon_handles[0], self._win32_icon_handles[-1]

            # WM_SETICON: 0 = ICON_SMALL; 1 = ICON_BIG.
            user32.SendMessageW(root_hwnd, 0x0080, 0, large_icon)
            user32.SendMessageW(root_hwnd, 0x0080, 1, large_icon)
            user32.SendMessageW(root_hwnd, 0x0080, 0, small_icon)

            # Também define os ícones da classe da janela, como fallback.
            set_class_icon = getattr(user32, "SetClassLongPtrW", None)
            if set_class_icon:
                set_class_icon.argtypes = [
                    ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t
                ]
                set_class_icon.restype = ctypes.c_size_t
                set_class_icon(root_hwnd, -14, large_icon)  # GCLP_HICON
                set_class_icon(root_hwnd, -34, small_icon)  # GCLP_HICONSM
        except Exception as error:
            print(f"Não foi possível aplicar o ícone à barra de tarefas: {error}")

    def _load_custom_presets(self):
        """Carrega os presets do AppData e migra automaticamente o JSON antigo."""
        for candidate in (self._custom_presets_file, self._legacy_custom_presets_file):
            try:
                if not candidate.is_file():
                    continue
                data = json.loads(candidate.read_text(encoding="utf-8-sig"))
                if isinstance(data, dict):
                    presets = {
                        str(name): values for name, values in data.items()
                        if isinstance(values, dict)
                    }
                    if candidate != self._custom_presets_file and presets:
                        self.custom_presets = presets
                        self._persist_custom_presets()
                    return presets
            except (OSError, ValueError, TypeError) as error:
                print(f"Não foi possível carregar {candidate}: {error}")
        return {}

    def _persist_custom_presets(self):
        """Grava em AppData, criando a pasta e substituindo o JSON atomicamente."""
        self._app_data_dir.mkdir(parents=True, exist_ok=True)
        temporary = self._custom_presets_file.with_suffix(".json.tmp")
        temporary.write_text(
            json.dumps(self.custom_presets, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        os.replace(temporary, self._custom_presets_file)
        # Espelha também na pasta do aplicativo para facilitar backup/OneDrive.
        # A cópia secundária nunca impede o salvamento principal em AppData.
        try:
            if self._legacy_custom_presets_file != self._custom_presets_file:
                legacy_temp = self._legacy_custom_presets_file.with_suffix(".json.tmp")
                legacy_temp.write_text(
                    json.dumps(self.custom_presets, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
                os.replace(legacy_temp, self._legacy_custom_presets_file)
        except OSError as error:
            print(f"Backup do JSON na pasta do programa não atualizado: {error}")

    def _load_drive_folder_presets(self):
        """Carrega atalhos de pastas do Google Drive salvos localmente."""
        try:
            if self._drive_folder_presets_file.is_file():
                data = json.loads(self._drive_folder_presets_file.read_text(encoding="utf-8-sig"))
                if isinstance(data, dict):
                    return {str(k): str(v).strip() for k, v in data.items()
                            if str(k).strip() and str(v).strip()}
        except (OSError, ValueError, TypeError) as error:
            print(f"Não foi possível carregar presets de pastas do Drive: {error}")
        return {}

    def _persist_drive_folder_presets(self):
        self._app_data_dir.mkdir(parents=True, exist_ok=True)
        temporary = self._drive_folder_presets_file.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(self.drive_folder_presets, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temporary, self._drive_folder_presets_file)

    @staticmethod
    def _normalize_drive_folder_id(value):
        """Aceita ID puro ou URL completa de uma pasta do Google Drive."""
        value = str(value or "").strip()
        if not value:
            return ""
        match = re.search(r"/folders/([A-Za-z0-9_-]+)", value)
        if not match:
            match = re.search(r"[?&]id=([A-Za-z0-9_-]+)", value)
        if match:
            return match.group(1)
        if re.fullmatch(r"[A-Za-z0-9_-]+", value):
            return value
        return ""

    def _toggle_drive_preset_form(self):
        if self.drive_preset_form.winfo_manager():
            self.drive_preset_form.pack_forget()
            self.drive_new_preset_button.configure(text="➕ Criar novo preset")
        else:
            self.drive_preset_form.pack(fill=X, pady=(5, 6))
            self.drive_new_preset_button.configure(text="✖ Fechar criação de preset")

    def _refresh_drive_folder_combo(self, selected=None):
        if not hasattr(self, "gdrive_folder_combo"):
            return
        self.gdrive_folder_combo.configure(values=sorted(self.drive_folder_presets, key=str.casefold))
        if selected in self.drive_folder_presets:
            self.gdrive_folder_preset_var.set(selected)
        elif self.gdrive_folder_preset_var.get() not in self.drive_folder_presets:
            self.gdrive_folder_preset_var.set("")

    def _on_drive_folder_preset_selected(self, event=None):
        name = self.gdrive_folder_preset_var.get()
        folder_id = self.drive_folder_presets.get(name, "")
        if folder_id:
            # Os dados ficam no preset selecionado, sem repetir nome/ID nos campos.
            self.gdrive_folder_name_var.set("")
            self.gdrive_folder_id_var.set("")
            self._selected_drive_folder_id = folder_id
            self._set_app_status(f"Pasta do Google Drive selecionada: {name}")

    def _require_drive_folder_preset(self):
        """Impede qualquer exportação para o Drive sem um preset de pasta selecionado."""
        name = self.gdrive_folder_preset_var.get().strip()
        folder_id = self.drive_folder_presets.get(name, "") if name else ""
        if not name or not folder_id or folder_id != self._selected_drive_folder_id:
            messagebox.showwarning(
                "Selecione uma pasta do Google Drive",
                "Para exportar ao Google Drive, selecione primeiro um preset de pasta na lista. "
                "Se ainda não tiver um, clique em 'Criar novo preset' e salve a pasta.",
                parent=self.root,
            )
            return False
        return True

    def _save_drive_folder_preset(self):
        folder_input = self.gdrive_folder_id_var.get().strip()
        folder_id = self._normalize_drive_folder_id(folder_input)
        if not folder_id:
            messagebox.showwarning(
                "ID ou link inválido",
                "Cole o ID da pasta ou o link completo de uma pasta do Google Drive.",
                parent=self.root,
            )
            return
        name = self.gdrive_folder_name_var.get().strip()
        if not name or len(name) > 50:
            messagebox.showwarning("Nome inválido", "Use um nome de 1 a 50 caracteres.", parent=self.root)
            return
        if name in self.drive_folder_presets and not messagebox.askyesno(
            "Substituir preset", f'O preset "{name}" já existe. Atualizar o ID?', parent=self.root
        ):
            return
        self.drive_folder_presets[name] = folder_id
        try:
            self._persist_drive_folder_presets()
        except OSError as error:
            messagebox.showerror("Erro ao salvar", str(error), parent=self.root)
            return
        self._refresh_drive_folder_combo(name)
        self._selected_drive_folder_id = folder_id
        self.gdrive_folder_id_var.set("")
        self.gdrive_folder_name_var.set("")
        if hasattr(self, "drive_preset_form"):
            self.drive_preset_form.pack_forget()
            self.drive_new_preset_button.configure(text="➕ Criar novo preset")
        self._set_app_status(f'Preset de pasta "{name}" salvo.')

    def _remove_drive_folder_preset(self):
        name = self.gdrive_folder_preset_var.get()
        if name not in self.drive_folder_presets:
            messagebox.showinfo("Excluir preset", "Selecione uma pasta salva na lista.", parent=self.root)
            return
        if not messagebox.askyesno("Excluir preset", f'Excluir o atalho "{name}"? A pasta no Drive não será apagada.', parent=self.root):
            return
        removed_folder_id = self.drive_folder_presets.pop(name, None)
        try:
            self._persist_drive_folder_presets()
        except OSError as error:
            messagebox.showerror("Erro ao excluir", str(error), parent=self.root)
            return
        self.gdrive_folder_preset_var.set("")
        self.gdrive_folder_name_var.set("")
        self.gdrive_folder_id_var.set("")
        if self._selected_drive_folder_id == removed_folder_id:
            self._selected_drive_folder_id = ""
        self._refresh_drive_folder_combo()
        self._set_app_status(f'Preset de pasta "{name}" excluído.')

    def _copy_last_drive_link(self):
        if not self.gdrive_last_link:
            messagebox.showinfo("Link do Google Drive", "Ainda não há ZIP enviado nesta sessão.", parent=self.root)
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(self.gdrive_last_link)
        self._set_app_status("Link do último ZIP copiado.")
        messagebox.showinfo("Link copiado", "O link do ZIP foi copiado para a área de transferência.", parent=self.root)

    def _capture_custom_preset(self):
        """Captura as configurações atuais da página, fotos, filtros e texto."""
        photo_w_h = self.photo_width_h_var.get().strip()
        photo_h_h = self.photo_height_h_var.get().strip()
        active_size = self._get_active_size_key()
        return {
            "page_w": float(self.page_width_var.get()),
            "page_h": float(self.page_height_var.get()),
            "dpi": int(self.dpi_var.get()),
            "margin_cm": float(self.margin_var.get() or 0),
            "photo_w_v": float(self.photo_width_var.get()),
            "photo_h_v": float(self.photo_height_var.get()),
            "photo_w_h": float(photo_w_h) if photo_w_h else None,
            "photo_h_h": float(photo_h_h) if photo_h_h else None,
            "folder_filter": self.folder_filter_var.get().strip(),
            "last_page_h_v": self._get_saved_last_height(active_size, "V") or "",
            "last_page_h_h": self._get_saved_last_height(active_size, "H") or "",
            "merge_v": self._get_saved_merge_flag(active_size, "V"),
            "merge_h": self._get_saved_merge_flag(active_size, "H"),
            "merge_vh": self._get_saved_merge_vh_flag(active_size),
            "show_margin_lines": self.show_margin_lines_var.get(),
            "text_enabled": self.text_enabled_var.get(),
            "font_size": int(self.font_size_var.get()),
            "path_depth": int(self.path_depth_var.get()),
            "text_position": "Na Margem",
            "text_align": self.text_align_var.get(),
            "show_path": self.show_path_var.get(),
            "show_count": self.show_count_var.get(),
            "show_index": self.show_index_var.get(),
            "show_filename": self.show_filename_var.get(),
            "text_color": self.text_color_var.get(),
            "font_family": self.font_family_var.get(),
        }

    def _refresh_custom_preset_widgets(self):
        """Atualiza as caixas dos presets definidos pelo usuário."""
        if not hasattr(self, "custom_preset_container"):
            return
        for child in self.custom_preset_container.winfo_children():
            child.destroy()
        for name in list(self.preset_vars):
            if name not in ("40x60", "60x80", "60x90", "50x75"):
                self.preset_vars.pop(name, None)
        for name in sorted(self.custom_presets, key=str.casefold):
            variable = self.preset_vars.get(name)
            if variable is None:
                variable = tk.BooleanVar(value=False)
                self.preset_vars[name] = variable
            ttk.Checkbutton(
                self.custom_preset_container,
                text=name,
                variable=variable,
                command=self._on_preset_selection,
                bootstyle="success",
            ).pack(side=LEFT, padx=4, pady=2)

        # Na primeira abertura, conserva o preset padrão 40x60 já marcado
        # na criação dos controles. Presets personalizados começam desmarcados.
        if not self._custom_preset_selection_initialized:
            for name, preset_var in self.preset_vars.items():
                if name in self.custom_presets:
                    preset_var.set(False)
            self._custom_preset_selection_initialized = True

    def _save_custom_preset(self):
        """Salva as configurações atuais em um preset nomeado e selecionável."""
        try:
            values = self._capture_custom_preset()
        except (ValueError, tk.TclError):
            messagebox.showerror(
                "Configurações inválidas",
                "Revise as dimensões, DPI, margem e tamanho da fonte antes de salvar.",
            )
            return
        name = simpledialog.askstring(
            "Salvar preset personalizado",
            "Nome do preset:",
            parent=self.root,
        )
        if name is None:
            return
        name = name.strip()
        if not name or len(name) > 40:
            messagebox.showwarning("Nome inválido", "Use um nome de 1 a 40 caracteres.")
            return
        if name in ("Todos", "40x60", "60x80", "60x90", "50x75"):
            messagebox.showwarning("Nome reservado", "Escolha um nome diferente dos presets padrão.")
            return
        if name in self.custom_presets and not messagebox.askyesno(
            "Substituir preset", f'O preset "{name}" já existe. Deseja substituí-lo?'
        ):
            return
        self.custom_presets[name] = values
        try:
            self._persist_custom_presets()
        except OSError as error:
            messagebox.showerror("Erro ao salvar", f"Não foi possível gravar o preset.\n{error}")
            return
        self._refresh_custom_preset_widgets()
        for variable in self.preset_vars.values():
            variable.set(False)
        self.preset_vars[name].set(True)
        self._on_preset_selection()
        self._set_app_status(f'Preset "{name}" salvo.')

    def _remove_custom_preset(self):
        """Remove somente um preset personalizado selecionado."""
        selected = [
            name for name, variable in self.preset_vars.items()
            if name in self.custom_presets and variable.get()
        ]
        if not selected:
            messagebox.showinfo(
                "Remover preset", "Marque um dos seus presets personalizados para removê-lo."
            )
            return
        if len(selected) > 1:
            messagebox.showwarning(
                "Selecione apenas um", "Marque somente um preset personalizado por vez."
            )
            return
        name = selected[0]
        if not messagebox.askyesno(
            "Confirmar remoção", f'Deseja remover permanentemente o preset "{name}"?'
        ):
            return
        self.custom_presets.pop(name, None)
        try:
            self._persist_custom_presets()
        except OSError as error:
            messagebox.showerror("Erro ao remover", f"Não foi possível atualizar o arquivo de presets.\n{error}")
            return
        self.preset_vars.pop(name, None)
        self._refresh_custom_preset_widgets()
        self._on_preset_selection()
        self._set_app_status(f'Preset "{name}" removido.')

    def _apply_preset_values(self, preset, preset_name=None):
        """Aplica integralmente os campos gravados em um preset personalizado."""
        if preset_name:
            saved = self.individual_last_heights.setdefault(
                preset_name,
                {"V": "", "H": "", "merge_v": False, "merge_h": False, "merge_vh": False},
            )
            saved["V"] = str(preset.get("last_page_h_v") or "")
            saved["H"] = str(preset.get("last_page_h_h") or "")
            saved["merge_v"] = bool(preset.get("merge_v", False))
            saved["merge_h"] = bool(preset.get("merge_h", False))
            saved["merge_vh"] = bool(preset.get("merge_vh", False))
        mapping = {
            "page_w": self.page_width_var,
            "page_h": self.page_height_var,
            "dpi": self.dpi_var,
            "margin_cm": self.margin_var,
            "photo_w_v": self.photo_width_var,
            "photo_h_v": self.photo_height_var,
            "font_size": self.font_size_var,
            "path_depth": self.path_depth_var,
        }
        for key, variable in mapping.items():
            if key in preset and preset[key] is not None:
                variable.set(str(preset[key]))
        self.photo_width_h_var.set(
            "" if preset.get("photo_w_h") is None else str(preset["photo_w_h"])
        )
        self.photo_height_h_var.set(
            "" if preset.get("photo_h_h") is None else str(preset["photo_h_h"])
        )
        self.folder_filter_var.set(str(preset.get("folder_filter", "")))
        bool_mapping = {
            "show_margin_lines": getattr(self, "show_margin_lines_var", None),
            "text_enabled": self.text_enabled_var,
            "show_path": self.show_path_var,
            "show_count": self.show_count_var,
            "show_index": self.show_index_var,
            "show_filename": self.show_filename_var,
        }
        for key, variable in bool_mapping.items():
            if variable is not None and key in preset:
                variable.set(bool(preset[key]))
        string_mapping = {
            "text_align": self.text_align_var,
            "text_color": self.text_color_var,
            "font_family": self.font_family_var,
        }
        for key, variable in string_mapping.items():
            if key in preset:
                variable.set(str(preset[key]))
        if hasattr(self, "color_preview_label"):
            self.color_preview_label.config(background=self.text_color_var.get())
        self._schedule_wireframe_update()

    def _on_wireframe_photo_toggle(self):
        """Ativa/desativa as miniaturas sem alterar o restante do wireframe."""
        self._wireframe_photo_refs = []
        self._wireframe_thumbnail_view_pixels = 0
        self._wireframe_thumbnail_view_count = 0
        self._schedule_wireframe_update()

    def _get_wireframe_thumbnail(self, item, width, height, angle):
        """Retorna miniatura estável, independente do nível de zoom, com cache LRU."""
        if not self.wireframe_show_photos_var.get():
            return None
        photo = item.get("photo", {})
        filepath = photo.get("filepath", "")
        if not filepath or str(filepath).startswith("__wireframe_preview_"):
            return None

        width, height = max(1, int(width)), max(1, int(height))
        if width < 12 or height < 12:
            return None

        try:
            stat = os.stat(filepath)
            rotation = int(angle) % 360
            # Usa a proporção física da área da foto, não a razão dos pixels
            # arredondados na tela. Assim, o zoom não cria chaves duplicadas.
            photo_w_cm = float(item.get("photo_w_cm", width) or width)
            photo_h_cm = float(item.get("photo_h_cm", height) or height)
            if rotation % 180:
                photo_w_cm, photo_h_cm = photo_h_cm, photo_w_cm
            ratio = round(photo_w_cm / max(0.0001, photo_h_cm), 3)
            # A miniatura acompanha o tamanho real que a foto ocupa na tela.
            # 256 px é o mínimo; amplia progressivamente até 1280 px no zoom.
            max_side = min(
                1280,
                max(256, int(math.ceil(max(width, height) / 128.0) * 128)),
            )
            key = (
                os.path.normcase(os.path.abspath(filepath)),
                stat.st_mtime_ns,
                bool(item.get("rotated")),
                rotation,
                ratio,
                max_side,
            )
            cached = self._wireframe_thumbnail_cache.get(key)
            if cached is not None:
                self._wireframe_thumbnail_cache.move_to_end(key)
                base_image, bgra_data, thumb_w, thumb_h, cached_area = cached
            else:
                # Abre a foto já na resolução necessária para a prévia.
                if ratio >= 1:
                    thumb_w = max_side
                    thumb_h = max(1, int(round(max_side / ratio)))
                else:
                    thumb_h = max_side
                    thumb_w = max(1, int(round(max_side * ratio)))

                with Image.open(filepath) as source:
                    try:
                        source.draft("RGB", (thumb_w, thumb_h))
                    except Exception:
                        pass
                    image = ImageOps.exif_transpose(source).convert("RGB")
                if item.get("rotated"):
                    image = image.rotate(90, expand=True, resample=Image.Resampling.BICUBIC)
                if rotation:
                    image = image.rotate(rotation, expand=True, resample=Image.Resampling.BICUBIC)
                base_image = ImageOps.fit(
                    image, (thumb_w, thumb_h),
                    method=Image.Resampling.LANCZOS,
                    centering=(0.5, 0.5),
                )
                bgra_data = base_image.convert("RGBA").tobytes("raw", "BGRA")
                cached_area = thumb_w * thumb_h
                self._wireframe_thumbnail_cache[key] = (
                    base_image, bgra_data, thumb_w, thumb_h, cached_area
                )
                self._wireframe_thumbnail_cache_pixels += cached_area

                while (
                    len(self._wireframe_thumbnail_cache) > 192
                    or self._wireframe_thumbnail_cache_pixels > 24_000_000
                ):
                    _, cached_entry = self._wireframe_thumbnail_cache.popitem(last=False)
                    self._wireframe_thumbnail_cache_pixels -= cached_entry[4]

            # Direct2D é a saída principal. O Tk só cria PhotoImage se o
            # renderizador nativo não estiver disponível, como fallback.
            fallback_image = None
            if self._d2d_disabled:
                display = base_image
                if display.size != (width, height):
                    display = display.resize((width, height), Image.Resampling.BILINEAR)
                fallback_image = ImageTk.PhotoImage(display, master=self.root)
            return fallback_image, bgra_data, thumb_w, thumb_h, key
        except (OSError, ValueError, TypeError, tk.TclError) as error:
            print(f"Miniatura ignorada ({filepath}): {error}")
            return None

    def _schedule_direct2d_render(self, *_args):
        if self._d2d_disabled or self._d2d_scene is None:
            return
        if self._d2d_after_id is not None:
            return

        def render_once():
            self._d2d_after_id = None
            self._render_wireframe_direct2d()

        try:
            self._d2d_after_id = self.root.after_idle(render_once)
        except tk.TclError:
            self._d2d_after_id = None

    def _render_wireframe_direct2d(self):
        """Apresenta a prévia pelo Direct2D; o Canvas Tk permanece como fallback."""
        if self._d2d_disabled or self._d2d_scene is None:
            return
        try:
            if self._d2d_renderer is None:
                self._d2d_renderer = Direct2DRenderer(self.canvas.winfo_id())
                self._set_app_status("Renderização acelerada Direct2D ativa.")
            self._d2d_renderer.render(
                self._d2d_scene,
                self.canvas.winfo_width(),
                self.canvas.winfo_height(),
                self.canvas.canvasx(0),
                self.canvas.canvasy(0),
            )
        except Exception as error:
            self._d2d_disabled = True
            if self._d2d_renderer is not None:
                try:
                    self._d2d_renderer.close()
                except Exception:
                    pass
                self._d2d_renderer = None
            print(f"Direct2D indisponível; usando Canvas Tk: {error}")
            self._set_app_status("Pré-visualização em modo compatível (Direct2D indisponível).")
            # Recria o wireframe pelo Tk apenas se o renderizador nativo falhar.
            if self._wireframe_context:
                try:
                    self.root.after_idle(self._redraw_active_wireframe)
                except tk.TclError:
                    pass

    def _schedule_wireframe_scroll_refresh(self):
        if not self._wireframe_context:
            self._schedule_direct2d_render()
            return
        origin = (
            round(self.canvas.canvasx(0)), round(self.canvas.canvasy(0))
        )
        if origin == self._wireframe_last_scroll_origin:
            return
        self._wireframe_last_scroll_origin = origin
        # Renderiza com debounce curto: evita que o Direct2D repinte a cada
        # evento de arraste enquanto o Tk ainda está processando a rolagem.
        if self._wireframe_scroll_render_after_id is not None:
            try:
                self.root.after_cancel(self._wireframe_scroll_render_after_id)
            except (tk.TclError, ValueError):
                pass
        try:
            self._wireframe_scroll_render_after_id = self.root.after(
                45, self._render_after_wireframe_scroll
            )
        except tk.TclError:
            self._wireframe_scroll_render_after_id = None
        if self._wireframe_scroll_after_id is not None:
            try:
                self.root.after_cancel(self._wireframe_scroll_after_id)
            except (tk.TclError, ValueError):
                pass
        try:
            self._wireframe_scroll_after_id = self.root.after(
                140, self._refresh_visible_wireframe_photos
            )
        except tk.TclError:
            self._wireframe_scroll_after_id = None

    def _render_after_wireframe_scroll(self):
        self._wireframe_scroll_render_after_id = None
        self._schedule_direct2d_render()

    def _refresh_visible_wireframe_photos(self):
        """Atualiza somente miniaturas que entraram na viewport; não recria o canvas."""
        self._wireframe_scroll_after_id = None
        if not self._wireframe_context or not self._wireframe_items:
            return
        canvas = self.canvas
        view_left = canvas.canvasx(0) - 96
        view_top = canvas.canvasy(0) - 96
        view_right = canvas.canvasx(canvas.winfo_width()) + 96
        view_bottom = canvas.canvasy(canvas.winfo_height()) + 96
        scene_items = self._d2d_scene.get("items", []) if self._d2d_scene else []
        fallback_refs = []
        for index, item in enumerate(self._wireframe_items):
            if index >= len(scene_items):
                break
            scene_item = scene_items[index]
            if scene_item.get("thumbnail_bgra"):
                continue
            photo_w_cm = float(item.get("photo_w_cm", item.get("slot_w_cm", 0)))
            photo_h_cm = float(item.get("photo_h_cm", item.get("slot_h_cm", 0)))
            edit = self._photo_edit_for(item["photo"])
            angle = int(edit.get("angle", 0)) % 360
            if angle % 180:
                photo_w_cm, photo_h_cm = photo_h_cm, photo_w_cm
            cx = (item["raw_x0"] + item["raw_x1"]) / 2
            cy = (item["raw_y0"] + item["raw_y1"]) / 2
            px0 = max(item["x0"], round(cx - photo_w_cm * self._wireframe_scale / 2))
            py0 = max(item["y0"], round(cy - photo_h_cm * self._wireframe_scale / 2))
            px1 = min(item["x1"], round(cx + photo_w_cm * self._wireframe_scale / 2))
            py1 = min(item["y1"], round(cy + photo_h_cm * self._wireframe_scale / 2))
            if px1 <= px0 or py1 <= py0:
                continue
            if not (px1 > view_left and px0 < view_right and py1 > view_top and py0 < view_bottom):
                continue
            thumb = self._get_wireframe_thumbnail(item, px1 - px0, py1 - py0, angle)
            if thumb is None:
                continue
            image, bgra, thumb_w, thumb_h, thumb_key = thumb
            thumb_rect = (px0, py0, px1, py1)
            for target in (item, scene_item):
                target["thumbnail_bgra"] = bgra
                target["thumbnail_width"] = thumb_w
                target["thumbnail_height"] = thumb_h
                target["thumbnail_rect"] = thumb_rect
                target["thumbnail_key"] = thumb_key
            if image is not None:
                canvas.create_image(px0, py0, anchor=tk.NW, image=image, tags=("wireframe-photo",))
                fallback_refs.append(image)
        if fallback_refs:
            self._wireframe_photo_refs.extend(fallback_refs)
        # O Direct2D redesenha a cena existente com o novo deslocamento, sem
        # apagar e reconstruir os elementos do Canvas durante a rolagem.
        self._schedule_direct2d_render()

    def _on_canvas_scroll_x(self, *args):
        self.canvas_scrollbar_x.set(*args)
        self._schedule_wireframe_scroll_refresh()

    def _on_canvas_scroll_y(self, *args):
        self.canvas_scrollbar_y.set(*args)
        self._schedule_wireframe_scroll_refresh()

    def _on_close(self):
        """Evita fechar o programa no meio da gravação do PDF."""
        if self._pdf_saving and not messagebox.askyesno(
                "PDF em andamento", "O PDF ainda está sendo salvo. Deseja fechar mesmo assim?"):
            return
        if self._d2d_after_id is not None:
            try:
                self.root.after_cancel(self._d2d_after_id)
            except tk.TclError:
                pass
            self._d2d_after_id = None
        if self._wireframe_scroll_after_id is not None:
            try:
                self.root.after_cancel(self._wireframe_scroll_after_id)
            except (tk.TclError, ValueError):
                pass
            self._wireframe_scroll_after_id = None
        if self._wireframe_scroll_render_after_id is not None:
            try:
                self.root.after_cancel(self._wireframe_scroll_render_after_id)
            except (tk.TclError, ValueError):
                pass
            self._wireframe_scroll_render_after_id = None
        if self._d2d_renderer is not None:
            try:
                self._d2d_renderer.close()
            except Exception:
                pass
            self._d2d_renderer = None
        self.root.destroy()

    def _create_app_header(self):
        """Cria um cabeçalho moderno e limpo."""
        header = ttk.Frame(self.root, padding=(20, 14, 20, 10))
        header.pack(fill=X)

        title_lbl = ttk.Label(header, text="Gerador de Grades e Banners", font=("Segoe UI", 16, "bold"), bootstyle="primary")
        title_lbl.pack(side=LEFT, anchor=W)

        self.app_status_var = tk.StringVar(value="Pronto para configurar e gerar grades.")
        ttk.Label(
            header,
            textvariable=self.app_status_var,
            bootstyle="inverse-info",
            padding=(12, 6),
            font=("Segoe UI", 9)
        ).pack(side=RIGHT, anchor=E)

    def _create_status_bar(self):
        """Adiciona uma barra de status discreta e informativa."""
        status_bar = ttk.Frame(self.root, padding=(20, 4, 20, 8))
        status_bar.pack(fill=X, side=BOTTOM)
        ttk.Separator(status_bar).pack(fill=X, pady=(0, 4))
        status_content = ttk.Frame(status_bar)
        status_content.pack(fill=X)
        ttk.Label(
            status_content,
            text="Dica: Selecione o Tamanho na barra superior para definir a Altura da Última Grade individualmente.",
            foreground="#d1d5db",
            font=("Segoe UI", 9, "italic")
        ).pack(side=LEFT, anchor=W)

        credit_frame = ttk.Frame(status_content)
        credit_frame.place(relx=0.5, rely=0.5, anchor="center")
        ttk.Label(
            credit_frame, text="© 2025 • Criado por ",
            font=("Segoe UI", 9),
        ).pack(side=LEFT)
        instagram_link = ttk.Label(
            credit_frame, text="leandro.update", bootstyle="info",
            cursor="hand2", font=("Segoe UI", 9, "underline"),
        )
        instagram_link.pack(side=LEFT)

        def open_instagram(_event=None):
            webbrowser.open_new_tab("https://www.instagram.com/leandro.update/")

        instagram_link.bind("<Button-1>", open_instagram)

    def _set_app_status(self, text):
        """Atualiza a mensagem curta exibida no cabeçalho."""
        self.app_status_var.set(text)

    def _set_preview_export_state(self, enabled):
        """Habilita ou desabilita os botões de exportação de pré-visualização."""
        state = NORMAL if enabled else DISABLED
        if hasattr(self, 'save_preview_button'):
            self.save_preview_button.config(state=state)

    def _add_trace_listeners(self):
        """Adiciona 'trace' a todas as variáveis que devem acionar a atualização do wireframe."""
        self.last_page_height_v_var.trace_add("write", self._on_last_height_input_change)
        self.last_page_height_h_var.trace_add("write", self._on_last_height_input_change)
        self.merge_v_var.trace_add("write", self._on_merge_input_change)
        self.merge_h_var.trace_add("write", self._on_merge_input_change)
        self.merge_vh_var.trace_add("write", self._on_merge_input_change)

        vars_to_trace = [
            'page_width_var', 'page_height_var', 'photo_width_var', 'photo_height_var',
            'photo_width_h_var', 'photo_height_h_var', 'margin_var'
        ]
        for var_name in vars_to_trace:
            getattr(self, var_name).trace_add("write", self._schedule_wireframe_update)

    def _get_active_size_key(self):
        """Retorna a chave dos ajustes da grade atualmente ativos."""
        if getattr(self, "all_photos_preset_var", None) is not None and self.all_photos_preset_var.get():
            return "Todos"
        return self.preview_size_var.get() or "Todos"

    def _on_last_height_input_change(self, *args):
        """Salva o ajuste de altura especificamente para o Tamanho ativo no preview."""
        if self._syncing_last_height_ui:
            return
        size_key = self._get_active_size_key()
        if size_key not in self.individual_last_heights:
            self.individual_last_heights[size_key] = {"V": "", "H": "", "merge_v": False, "merge_h": False, "merge_vh": False}
        self.individual_last_heights[size_key]["V"] = self.last_page_height_v_var.get()
        self.individual_last_heights[size_key]["H"] = self.last_page_height_h_var.get()
        self._schedule_wireframe_update()

    def _on_merge_input_change(self, *args):
        """Salva a opção de união e atualiza o wireframe instantaneamente."""
        if self._syncing_last_height_ui:
            return
        size_key = self._get_active_size_key()
        if size_key not in self.individual_last_heights:
            self.individual_last_heights[size_key] = {"V": "", "H": "", "merge_v": False, "merge_h": False, "merge_vh": False}
        self.individual_last_heights[size_key]["merge_v"] = self.merge_v_var.get()
        self.individual_last_heights[size_key]["merge_h"] = self.merge_h_var.get()
        self.individual_last_heights[size_key]["merge_vh"] = self.merge_vh_var.get()
        
        is_v = (self.preview_orientation_var.get() == "V")
        active_merge = self.merge_vh_var.get() or (self.merge_v_var.get() if is_v else self.merge_h_var.get())
        
        if active_merge:
            self.preview_grade_target_var.set("last")
        
        # A pré-visualização deve ser estritamente o wireframe (sem carregar imagens reais)
        self.final_image_preview = None
        status_text = "Wireframe (Unido)" if active_merge else "Wireframe ativo"
        self.preview_status_label.config(text=status_text)
        self._update_wireframe_preview()

    def _load_individual_last_heights_to_ui(self):
        """Carrega os valores salvos de altura e união da última grade para o Tamanho selecionado no preview."""
        size_key = self._get_active_size_key()
        saved = self.individual_last_heights.get(size_key, {"V": "", "H": "", "merge_v": False, "merge_h": False, "merge_vh": False})
        self._syncing_last_height_ui = True
        try:
            self.last_page_height_v_var.set(saved.get("V", ""))
            self.last_page_height_h_var.set(saved.get("H", ""))
            self.merge_v_var.set(saved.get("merge_v", False))
            self.merge_h_var.set(saved.get("merge_h", False))
            self.merge_vh_var.set(saved.get("merge_vh", False))
        finally:
            self._syncing_last_height_ui = False

    def _get_saved_merge_flag(self, size_key, orientation):
        """Retorna se a união está ativa para o tamanho e orientação informados."""
        entry = self.individual_last_heights.get(size_key, {})
        key = "merge_v" if orientation == "V" else "merge_h"
        if key in entry and entry[key]:
            return True
        if size_key != "Todos":
            return self.individual_last_heights.get("Todos", {}).get(key, False)
        return False

    def _get_saved_merge_vh_flag(self, size_key):
        """Retorna se a união das últimas grades V+H está ativa para o tamanho."""
        entry = self.individual_last_heights.get(size_key, {})
        if entry.get("merge_vh", False):
            return True
        if size_key != "Todos":
            return self.individual_last_heights.get("Todos", {}).get("merge_vh", False)
        return False

    def _get_saved_last_height(self, size_key, orientation):
        """Retorna a altura da última grade configurada para o tamanho e orientação informados."""
        entry = self.individual_last_heights.get(size_key, {})
        # Presets antigos podem ter gravado null/None para altura não configurada.
        val_str = str(entry.get(orientation) or "").strip()
        if not val_str and size_key != "Todos":
            val_str = str(
                self.individual_last_heights.get("Todos", {}).get(orientation) or ""
            ).strip()
        if not val_str:
            return None
        try:
            val = float(val_str)
            return val if val > 0 else None
        except ValueError:
            return None

    def create_control_widgets(self, parent):
        """Cria os widgets de controlo no painel esquerdo com um design refinado em cartões."""
        
        self.main_controls_frame = ttk.Frame(parent)
        self.main_controls_frame.pack(fill=BOTH, expand=True)
        
        self.left_col = ttk.Frame(self.main_controls_frame)
        self.right_col = ttk.Frame(self.main_controls_frame)

        left_col = self.left_col

        # --- SEÇÃO 1: PRESETS ---
        presets_frame = RoundedCard(left_col, text=" ⚡ Opções Rápidas (Presets) ", padding="12")
        presets_frame.pack(fill=X, pady=(0, 10), padx=2)

        self.preset_vars = {}
        self.all_photos_preset_var = tk.BooleanVar(value=False)
        preset_container = ttk.Frame(presets_frame.body)
        preset_container.pack(fill=X)
        for preset_name in ("40x60", "60x80", "60x90", "50x75"):
            preset_var = tk.BooleanVar(value=preset_name == "40x60")
            self.preset_vars[preset_name] = preset_var
            ttk.Checkbutton(
                preset_container,
                text=preset_name,
                variable=preset_var,
                command=self._on_preset_selection,
                bootstyle="info",
            ).pack(side=LEFT, padx=4, expand=True)

        ttk.Label(
            presets_frame.body, text="Meus presets personalizados:",
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w", pady=(10, 2))
        self.custom_preset_container = ttk.Frame(presets_frame.body)
        self.custom_preset_container.pack(fill=X)
        custom_actions = ttk.Frame(presets_frame.body)
        custom_actions.pack(fill=X, pady=(6, 0))
        RoundedButton(
            custom_actions, text="Salvar preset atual",
            command=self._save_custom_preset, bootstyle="success",
        ).pack(side=LEFT, fill=X, expand=True, padx=(0, 3))
        RoundedButton(
            custom_actions, text="Remover selecionado",
            command=self._remove_custom_preset, bootstyle="danger",
        ).pack(side=LEFT, fill=X, expand=True, padx=(3, 0))
        self._refresh_custom_preset_widgets()

        ttk.Checkbutton(
            presets_frame.body,
            text="Todas as fotos (sem filtro de tamanho/pasta)",
            variable=self.all_photos_preset_var,
            command=self._on_all_photos_preset_selection,
            bootstyle="info",
        ).pack(anchor="w", pady=(8, 0))

        ttk.Label(
            presets_frame.body,
            text="Unir últimas grades de presets diferentes (prévia e exportação):",
            font=("Segoe UI", 8, "bold"),
        ).pack(anchor="w", pady=(9, 2))
        cross_preset_merge_frame = ttk.Frame(presets_frame.body)
        cross_preset_merge_frame.pack(fill=X)
        ttk.Checkbutton(
            cross_preset_merge_frame,
            text="Unir V",
            variable=self.merge_presets_v_var,
            command=self._schedule_wireframe_update,
            bootstyle="info",
        ).pack(side=LEFT, padx=(2, 12))
        ttk.Checkbutton(
            cross_preset_merge_frame,
            text="Unir H",
            variable=self.merge_presets_h_var,
            command=self._schedule_wireframe_update,
            bootstyle="info",
        ).pack(side=LEFT, padx=2)
        ttk.Checkbutton(
            cross_preset_merge_frame,
            text="Unir V+H",
            variable=self.merge_presets_vh_var,
            command=self._schedule_wireframe_update,
            bootstyle="info",
        ).pack(side=LEFT, padx=(12, 2))

        self.root.after(100, self._apply_preset)
        
        # --- SEÇÃO 2: CONFIGURAÇÕES DE PÁGINA ---
        page_settings_frame = RoundedCard(left_col, text=" 📄 Configurações da Página ", padding="12")
        page_settings_frame.pack(fill=X, pady=(0, 10), padx=2)
        
        page_settings_frame.body.columnconfigure(1, weight=1)
        ttk.Label(page_settings_frame.body, text="Largura (cm):").grid(row=0, column=0, sticky="w", padx=5, pady=4)
        self.page_width_var = tk.StringVar(value="155")
        ttk.Entry(page_settings_frame.body, textvariable=self.page_width_var, width=10).grid(row=0, column=1, sticky="ew", padx=5, pady=4)
        
        ttk.Label(page_settings_frame.body, text="Altura (cm):").grid(row=1, column=0, sticky="w", padx=5, pady=4)
        self.page_height_var = tk.StringVar(value="376")
        ttk.Entry(page_settings_frame.body, textvariable=self.page_height_var, width=10).grid(row=1, column=1, sticky="ew", padx=5, pady=4)
        
        ttk.Label(page_settings_frame.body, text="Resolução (DPI):").grid(row=2, column=0, sticky="w", padx=5, pady=4)
        self.dpi_var = tk.StringVar(value="150")
        ttk.Entry(page_settings_frame.body, textvariable=self.dpi_var, width=10).grid(row=2, column=1, sticky="ew", padx=5, pady=4)
        
        ttk.Label(page_settings_frame.body, text="Margem Sup/Inf (cm):").grid(row=3, column=0, sticky="w", padx=5, pady=4)
        self.margin_var = tk.StringVar(value="7")
        ttk.Entry(page_settings_frame.body, textvariable=self.margin_var, width=10).grid(row=3, column=1, sticky="ew", padx=5, pady=4)
        
        self.show_margin_lines_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(page_settings_frame.body, text="Mostrar Linhas de Margem", variable=self.show_margin_lines_var, bootstyle="info").grid(row=4, column=0, columnspan=2, sticky="w", pady=(8,2), padx=5)

        # --- SEÇÃO 3: DIMENSÕES ---
        photo_dims_frame = RoundedCard(left_col, text=" 📐 Dimensões Foto Principal (cm) ", padding="12")
        photo_dims_frame.pack(fill=X, pady=(0, 10), padx=2)
        photo_dims_frame.body.columnconfigure(1, weight=1)
        
        ttk.Label(photo_dims_frame.body, text="Largura:").grid(row=0, column=0, sticky="w", padx=5, pady=4)
        self.photo_width_var = tk.StringVar(value="60")
        ttk.Entry(photo_dims_frame.body, textvariable=self.photo_width_var, width=10).grid(row=0, column=1, sticky="ew", padx=5, pady=4)
        
        ttk.Label(photo_dims_frame.body, text="Altura:").grid(row=1, column=0, sticky="w", padx=5, pady=4)
        self.photo_height_var = tk.StringVar(value="94")
        ttk.Entry(photo_dims_frame.body, textvariable=self.photo_height_var, width=10).grid(row=1, column=1, sticky="ew", padx=5, pady=4)

        photo_dims_h_frame = RoundedCard(left_col, text=" 📐 Dimensões Foto Horizontal (Opcional) ", padding="12")
        photo_dims_h_frame.pack(fill=X, pady=(0, 10), padx=2)
        photo_dims_h_frame.body.columnconfigure(1, weight=1)
        
        ttk.Label(photo_dims_h_frame.body, text="Largura:").grid(row=0, column=0, sticky="w", padx=5, pady=4)
        self.photo_width_h_var = tk.StringVar(value="")
        ttk.Entry(photo_dims_h_frame.body, textvariable=self.photo_width_h_var, width=10).grid(row=0, column=1, sticky="ew", padx=5, pady=4)
        
        ttk.Label(photo_dims_h_frame.body, text="Altura:").grid(row=1, column=0, sticky="w", padx=5, pady=4)
        self.photo_height_h_var = tk.StringVar(value="")
        ttk.Entry(photo_dims_h_frame.body, textvariable=self.photo_height_h_var, width=10).grid(row=1, column=1, sticky="ew", padx=5, pady=4)

        # --- SEÇÃO 4: AÇÕES PRINCIPAIS ---
        action_frame = RoundedCard(left_col, text=" 🚀 Geração e Exportação ", padding=12)
        action_frame.pack(fill=X, pady=(0, 10), padx=2)
        
        ttk.Label(
            action_frame.body,
            text="Opções de Salvamento:",
            foreground="#e5e7eb",
            font=("Segoe UI", 9, "bold")
        ).pack(anchor=W, pady=(4, 4))
        
        self.save_combined_pdf_button = RoundedButton(
            action_frame.body,
            text="Salvar PDF combinado",
            command=lambda: self.save_all_grids_as_pdf(mode="combined"),
            bootstyle="danger",
        )
        self.save_combined_pdf_button.pack(fill=X, pady=(0, 4), ipady=4)

        self.save_individual_pdfs_button = RoundedButton(
            action_frame.body,
            text="Salvar PDFs individuais",
            command=lambda: self.save_all_grids_as_pdf(mode="individual"),
            bootstyle="danger",
        )
        self.save_individual_pdfs_button.pack(fill=X, pady=(0, 4), ipady=4)

        RoundedButton(
            action_frame.body,
            text="Salvar Todas as Grades (JPG)",
            command=self.export_all_grids_safe,
            bootstyle="danger",
        ).pack(fill=X, pady=(4, 0), ipady=5)
        RoundedButton(
            action_frame.body,
            text="Exportar JPG compactado em ZIP",
            command=self.save_all_grids_zip,
            bootstyle="success",
        ).pack(fill=X, pady=(5, 0), ipady=5)
        # Configurações e envio para o Google Drive ficam na coluna direita,
        # logo abaixo do cartão de destino.

        # O crédito foi movido para a barra inferior fixa da janela, para não
        # desaparecer quando a coluna de controles for reorganizada/rolada.

        # --- COLUNA DA DIREITA ---
        right_col = self.right_col

        load_frame = RoundedCard(right_col, text=" 📂 Carregar Fotos ", padding="12")
        load_frame.pack(fill=X, pady=(0, 10), padx=2)
        
        self.source_folder_button = RoundedButton(load_frame.body, text="Selecionar Pasta de Fotos", command=self.select_folder, bootstyle="danger")
        self.source_folder_button.pack(fill=X, pady=4, ipady=5)

        # O resumo das fotos fica imediatamente abaixo do botão de seleção.
        self.file_status_label = ttk.Label(load_frame.body, text="Nenhuma foto carregada.", wraplength=320, foreground="#e5e7eb")
        self.file_status_label.pack(fill=X, pady=(2, 2))
        self.banner_count_label = ttk.Label(
            load_frame.body, text="", wraplength=320,
            foreground="#a7f3d0", justify=tk.LEFT,
        )
        self.banner_count_label.pack(fill=X, pady=(0, 6))

        ttk.Label(load_frame.body, text="Filtrar por nome de pasta (opcional):", font=("Segoe UI", 9)).pack(fill=X, anchor="w", pady=(8, 2))
        self.folder_filter_var = tk.StringVar()
        ttk.Entry(load_frame.body, textvariable=self.folder_filter_var).pack(fill=X, pady=(0, 6))
        
        self.include_subfolders_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(load_frame.body, text="Incluir subpastas", variable=self.include_subfolders_var, bootstyle="info").pack(anchor="w", pady=(0, 6))

        preview_buttons_frame = ttk.Frame(load_frame.body)
        preview_buttons_frame.pack(fill=X, pady=6)
        RoundedButton(preview_buttons_frame, text="👁 Ver Verticais", command=lambda: self._show_photo_viewer('V'), bootstyle="info").pack(side=LEFT, expand=True, fill=X, padx=(0, 3), ipady=3)
        RoundedButton(preview_buttons_frame, text="👁 Ver Horizontais", command=lambda: self._show_photo_viewer('H'), bootstyle="info").pack(side=LEFT, expand=True, fill=X, padx=(3, 0), ipady=3)

        # --- Botão expansível de Opções de Texto ---
        self.text_options_button = RoundedButton(right_col, text="⚙️ Configurações do Texto  ▼", command=self._toggle_text_options, bootstyle="info")
        self.text_options_button.pack(fill=X, pady=(4, 10), padx=2, ipady=5)

        # Frame que contém as opções de texto (inicialmente escondido)
        self.text_options_frame = ttk.Frame(right_col)

        self.dest_frame = RoundedCard(right_col, text=" 💾 Pasta de Destino ", padding="12")
        self.dest_frame.pack(fill=X, pady=(0, 10), padx=2)
        
        self.destination_folder_button = RoundedButton(self.dest_frame.body, text="Selecionar Pasta de Destino", command=self.select_destination_folder, bootstyle="danger")
        self.destination_folder_button.pack(fill=X, pady=4, ipady=5)
        self.dest_folder_label = ttk.Label(self.dest_frame.body, text="Nenhuma pasta de destino selecionada.", wraplength=320, foreground="#e5e7eb")
        self.dest_folder_label.pack(fill=X, pady=(6, 2))

        # --- GOOGLE DRIVE: colocado logo após a seleção da pasta de destino ---
        self.gdrive_frame = RoundedCard(right_col, text=" ☁️ Google Drive ", padding="12")
        self.gdrive_frame.pack(fill=X, pady=(0, 10), padx=2)

        ttk.Label(
            self.gdrive_frame.body,
            text="Pasta de destino salva:",
            font=("Segoe UI", 8),
        ).pack(anchor=W, pady=(2, 2))
        self.gdrive_folder_combo = ttk.Combobox(
            self.gdrive_frame.body,
            textvariable=self.gdrive_folder_preset_var,
            values=sorted(self.drive_folder_presets, key=str.casefold),
            state="readonly",
        )
        self.gdrive_folder_combo.pack(fill=X, pady=(0, 5))
        self.gdrive_folder_combo.bind(
            "<<ComboboxSelected>>",
            self._on_drive_folder_preset_selected,
        )

        drive_preset_buttons = ttk.Frame(self.gdrive_frame.body)
        drive_preset_buttons.pack(fill=X, pady=(0, 5))
        self.drive_new_preset_button = RoundedButton(
            drive_preset_buttons,
            text="➕ Criar novo preset",
            command=self._toggle_drive_preset_form,
            bootstyle="info",
        )
        self.drive_new_preset_button.pack(side=LEFT, fill=X, expand=True, padx=(0, 2), ipady=3)
        RoundedButton(
            drive_preset_buttons,
            text="Excluir preset",
            command=self._remove_drive_folder_preset,
            bootstyle="secondary",
        ).pack(side=LEFT, fill=X, expand=True, padx=(2, 0), ipady=3)

        # Formulário de criação fica oculto até o usuário clicar no botão.
        self.drive_preset_form = ttk.Frame(self.gdrive_frame.body)
        ttk.Label(
            self.drive_preset_form,
            text="Link da Pasta do Google Driver",
            font=("Segoe UI", 8),
        ).pack(anchor=W, pady=(2, 2))
        ttk.Entry(
            self.drive_preset_form,
            textvariable=self.gdrive_folder_id_var,
        ).pack(fill=X, pady=(0, 5))
        ttk.Label(
            self.drive_preset_form,
            text="Nome para identificar este preset:",
            font=("Segoe UI", 8),
        ).pack(anchor=W, pady=(2, 2))
        ttk.Entry(
            self.drive_preset_form,
            textvariable=self.gdrive_folder_name_var,
        ).pack(fill=X, pady=(0, 5))
        RoundedButton(
            self.drive_preset_form,
            text="Salvar novo preset",
            command=self._save_drive_folder_preset,
            bootstyle="success",
        ).pack(fill=X, pady=(2, 4), ipady=3)

        RoundedButton(
            self.gdrive_frame.body,
            text="Google Drive JPEG em ZIP",
            command=self.save_all_grids_to_google_drive,
            bootstyle="success",
        ).pack(fill=X, pady=(2, 0), ipady=5)
        RoundedButton(
            self.gdrive_frame.body,
            text="Google Drive PDF em ZIP",
            command=lambda: self.save_all_grids_as_pdf(mode="individual", upload_to_drive=True),
            bootstyle="success",
        ).pack(fill=X, pady=(4, 0), ipady=5)
        RoundedButton(
            self.gdrive_frame.body,
            text="Copiar link do último ZIP enviado",
            command=self._copy_last_drive_link,
            bootstyle="info",
        ).pack(fill=X, pady=(4, 0), ipady=4)

        # --- Conteúdo das Configurações do Texto ---
        text_frame_inner = RoundedCard(self.text_options_frame, text=" ✍️ Personalização do Texto ", padding="12")
        text_frame_inner.pack(fill=X, pady=(0, 10), padx=2)
        
        ttk.Checkbutton(text_frame_inner.body, text="Aticionar Texto nas Fotos", variable=self.text_enabled_var, bootstyle="info").pack(anchor=W, padx=2, pady=4)
        
        info_frame = RoundedCard(text_frame_inner.body, text=" Informações Exibidas ", padding="8")
        info_frame.pack(fill=X, padx=2, pady=(6,8))
        
        info_frame_content = ttk.Frame(info_frame.body)
        info_frame_content.pack(fill=X, expand=True)
        info_frame_content.columnconfigure(0, weight=1)
        info_frame_content.columnconfigure(1, weight=1)

        ttk.Checkbutton(info_frame_content, text="Caminho", variable=self.show_path_var, bootstyle="info").grid(row=0, column=0, sticky=W, padx=4, pady=3)
        ttk.Checkbutton(info_frame_content, text="Contagem", variable=self.show_count_var, bootstyle="info").grid(row=0, column=1, sticky=W, padx=4, pady=3)
        ttk.Checkbutton(info_frame_content, text="Índice", variable=self.show_index_var, bootstyle="info").grid(row=1, column=0, sticky=W, padx=4, pady=3)
        ttk.Checkbutton(info_frame_content, text="Nome Ficheiro", variable=self.show_filename_var, bootstyle="info").grid(row=1, column=1, sticky=W, padx=4, pady=3)

        preview_text_frame = RoundedCard(text_frame_inner.body, text=" Pré-visualização ", padding="8")
        preview_text_frame.pack(fill=X, padx=2, pady=6)
        self.text_preview_label = ttk.Label(preview_text_frame.body, text="", wraplength=300, background="#f3f4f6", foreground="#111827", padding=6, anchor="w", justify=tk.LEFT)
        self.text_preview_label.pack(fill=X)

        font_size_frame = ttk.Frame(text_frame_inner.body)
        font_size_frame.pack(fill=X, padx=2, pady=4)
        ttk.Label(font_size_frame, text="Tamanho Fonte:").pack(side=LEFT, padx=4)
        ttk.Entry(font_size_frame, textvariable=self.font_size_var, width=12).pack(side=LEFT, fill=X, expand=True, padx=4)

        path_depth_frame = ttk.Frame(text_frame_inner.body)
        path_depth_frame.pack(fill=X, padx=2, pady=4)
        ttk.Label(path_depth_frame, text="Profundidade Caminho:").pack(side=LEFT, padx=4)
        ttk.Entry(path_depth_frame, textvariable=self.path_depth_var, width=12).pack(side=LEFT, fill=X, expand=True, padx=4)

        font_color_frame = ttk.Frame(text_frame_inner.body)
        font_color_frame.pack(fill=X, padx=2, pady=4)
        ttk.Label(font_color_frame, text="Cor da Fonte:").pack(side=LEFT, padx=4)
        self.color_preview_label = ttk.Label(font_color_frame, text="    ", background=self.text_color_var.get())
        self.color_preview_label.pack(side=LEFT, padx=4)
        RoundedButton(font_color_frame, text="Selecionar", command=self._choose_color, bootstyle="info").pack(side=LEFT, expand=True, fill=X, padx=4)

        font_family_frame = ttk.Frame(text_frame_inner.body)
        font_family_frame.pack(fill=X, padx=2, pady=4)
        ttk.Label(font_family_frame, text="Fonte:").pack(side=LEFT, padx=4)
        
        available_fonts = sorted([f for f in tkfont.families() if not f.startswith('@')])
        self.font_family_combo = ttk.Combobox(font_family_frame, textvariable=self.font_family_var, values=available_fonts, state="readonly")
        self.font_family_combo.pack(side=LEFT, fill=X, expand=True, padx=4)
        
        ttk.Label(text_frame_inner.body, text="Alinhamento Horizontal:").pack(anchor=W, padx=2, pady=(6,2))
        align_frame = ttk.Frame(text_frame_inner.body)
        align_frame.pack(fill=X, padx=2, pady=4)
        ttk.Radiobutton(align_frame, text="Esquerda", variable=self.text_align_var, value="Esquerda", bootstyle="info-toolbutton").pack(side=LEFT, expand=True, padx=2)
        ttk.Radiobutton(align_frame, text="Centro", variable=self.text_align_var, value="Centro", bootstyle="info-toolbutton").pack(side=LEFT, expand=True, padx=2)
        ttk.Radiobutton(align_frame, text="Direita", variable=self.text_align_var, value="Direita", bootstyle="info-toolbutton").pack(side=LEFT, expand=True, padx=2)
        
        self.text_enabled_var.trace_add("write", self._update_text_preview)
        self.show_path_var.trace_add("write", self._update_text_preview)
        self.show_count_var.trace_add("write", self._update_text_preview)
        self.show_index_var.trace_add("write", self._update_text_preview)
        self.show_filename_var.trace_add("write", self._update_text_preview)
        self.path_depth_var.trace_add("write", self._update_text_preview)
        self.font_family_var.trace_add("write", self._update_text_preview)
        self.text_color_var.trace_add("write", self._update_text_preview)
        # Reposiciona imediatamente o texto da margem quando o alinhamento muda.
        self.text_align_var.trace_add("write", self._schedule_wireframe_update)
        self.show_margin_lines_var.trace_add("write", self._schedule_wireframe_update)
        self._update_text_preview()

        # Sumário e Barra de Progresso no fim da coluna direita
        summary_frame = ttk.Frame(right_col, padding=(2,4))
        summary_frame.pack(fill=X, pady=6, padx=2)
        self.summary_label = ttk.Label(summary_frame, text="", wraplength=340, justify=tk.LEFT, font=("Segoe UI", 9))
        self.summary_label.pack(fill=X, pady=(0, 6))
        self.progress_bar = ttk.Progressbar(summary_frame, orient='horizontal', mode='determinate', bootstyle="info-striped")
        self.progress_bar.pack(fill=X, expand=True)

        self._reorganize_controls()

    def _toggle_text_options(self):
        """Mostra ou esconde o frame de opções de texto de forma fluida."""
        if self.text_options_frame.winfo_ismapped():
            self.text_options_frame.pack_forget()
            self.text_options_button.config(text="⚙️ Configurações do Texto  ▼")
        else:
            self.text_options_frame.pack(fill=X, padx=0, pady=0, before=self.dest_frame)
            self.text_options_button.config(text="⚙️ Configurações do Texto  ▲")
        self.root.update_idletasks()

    def _choose_color(self):
        """Abre o seletor de cores e atualiza a variável e a pré-visualização."""
        color_code = colorchooser.askcolor(title="Escolha uma cor para o texto", initialcolor=self.text_color_var.get())
        if color_code and color_code[1]:
            self.text_color_var.set(color_code[1])
            self.color_preview_label.config(background=color_code[1])
            self._update_text_preview()

    def _update_text_preview(self, *args):
        """Atualiza a label de pré-visualização do texto com base nas configurações atuais."""
        if not self.text_enabled_var.get():
            self.text_preview_label.config(text="Texto desativado.")
            return

        try:
            path_depth = int(self.path_depth_var.get())
        except (ValueError, tk.TclError):
            path_depth = 3 

        if self.vertical_files:
            photo_info = self.vertical_files[0]
        elif self.horizontal_files:
            photo_info = self.horizontal_files[0]
        else:
            self.text_preview_label.config(text="Selecione uma pasta de fotos para visualizar.")
            return

        text_parts = []
        if self.show_path_var.get():
            path_parts = os.path.normpath(photo_info["folder"]).split(os.sep)
            path_display = ' / '.join(path_parts[-path_depth:])
            text_parts.append(path_display)
        if self.show_count_var.get():
            text_parts.append(f"{photo_info['folder_photo_count']} fotos")
        if self.show_index_var.get():
            text_parts.append(f"Foto-{photo_info['folder_photo_index']:02d}")
        if self.show_filename_var.get():
            text_parts.append(photo_info['filename_no_ext'])
        
        preview_text = " / ".join(text_parts)
        if not preview_text:
            preview_text = "Nenhuma informação selecionada."
            
        font_family = self.font_family_var.get()
        text_color = self.text_color_var.get()
        
        self.text_preview_label.config(text=preview_text, font=(font_family, 9), foreground=text_color)

    def _apply_preset(self):
        """Aplica as configurações predefinidas com base na opção rápida selecionada."""
        if hasattr(self, "preset_vars"):
            selected = self._get_selected_presets()
            preset = selected[0] if selected else ""
        else:
            preset = "40x60"
        if preset in self.custom_presets:
            self._apply_preset_values(self.custom_presets[preset], preset)
        elif preset == "40x60":
            self.page_width_var.set("160")
            self.page_height_var.set("222")
            self.photo_width_var.set("40")
            self.photo_height_var.set("60")
            self.photo_width_h_var.set("60")
            self.photo_height_h_var.set("40")
            self.folder_filter_var.set("P,40x60,60x40")
            self.dpi_var.set("150")
        elif preset == "60x80":
            self.page_width_var.set("160")
            self.page_height_var.set("376")
            self.photo_width_var.set("60")
            self.photo_height_var.set("80")
            self.photo_width_h_var.set("80")
            self.photo_height_h_var.set("60")
            self.folder_filter_var.set("G,60x80,80x60")
            self.dpi_var.set("150")
        elif preset == "60x90":
            self.page_width_var.set("180")
            self.page_height_var.set("312")
            self.photo_width_var.set("60")
            self.photo_height_var.set("90")
            self.photo_width_h_var.set("90")
            self.photo_height_h_var.set("60")
            self.folder_filter_var.set("60x90,90x60")
            self.dpi_var.set("150")
        elif preset == "50x75":
            self.page_width_var.set("150")
            self.page_height_var.set("267")
            self.photo_width_var.set("50")
            self.photo_height_var.set("75")
            self.photo_width_h_var.set("75")
            self.photo_height_h_var.set("50")
            self.folder_filter_var.set("50x75,75x50")
            self.dpi_var.set("150")

        self._schedule_wireframe_update()

    def _get_selected_presets(self):
        """Retorna os presets padrão e personalizados marcados para exportação."""
        if not hasattr(self, "preset_vars"):
            return []
        ordered = ["40x60", "60x80", "60x90", "50x75"]
        ordered.extend(name for name in self.custom_presets if name not in ordered)
        return [name for name in ordered
                if name in self.preset_vars and self.preset_vars[name].get()]

    def _on_all_photos_preset_selection(self):
        """Ativa/desativa o preset que carrega todas as fotos sem filtro."""
        if self.all_photos_preset_var.get():
            for preset_var in self.preset_vars.values():
                preset_var.set(False)
            self.folder_filter_var.set("")
            if hasattr(self, "preview_size_combo"):
                self._update_preview_size_options()
            if self.source_folder_path and os.path.isdir(self.source_folder_path):
                self._load_photos_from_folder(
                    self.source_folder_path,
                    filter_override="",
                )
            else:
                self._schedule_wireframe_update()
            return

        if hasattr(self, "preview_size_combo"):
            self._update_preview_size_options()
        self._schedule_wireframe_update()

    def _on_preset_selection(self):
        """Aplica os filtros dos tamanhos marcados nas Opções Rápidas."""
        selected = self._get_selected_presets()
        if not selected:
            if hasattr(self, "preview_size_combo"):
                self._update_preview_size_options()
            self._schedule_wireframe_update()
            return

        # Marcar qualquer tamanho desativa o preset de todas as fotos.
        self.all_photos_preset_var.set(False)
        preset_filters = {
            "40x60": "P,40x60,60x40",
            "60x80": "G,60x80,80x60",
            "60x90": "60x90,90x60",
            "50x75": "50x75,75x50",
        }
        combined_filters = []
        for preset_name in selected:
            if preset_name in self.custom_presets:
                preset_filter = str(self.custom_presets[preset_name].get("folder_filter", ""))
            else:
                preset_filter = preset_filters[preset_name]
            if not preset_filter.strip():
                combined_filters = []
                break
            for keyword in preset_filter.split(","):
                keyword = keyword.strip()
                if keyword and keyword not in combined_filters:
                    combined_filters.append(keyword)

        self._apply_preset()
        self.folder_filter_var.set(",".join(combined_filters))
        if hasattr(self, "preview_size_combo"):
            self._update_preview_size_options()
        if self.source_folder_path and os.path.isdir(self.source_folder_path):
            self._load_photos_from_folder(self.source_folder_path)

    def _get_export_presets(self):
        """Retorna os tamanhos para exportação ou o preset especial sem filtro."""
        if self.all_photos_preset_var.get():
            return ["Todos"]
        return self._get_selected_presets()

    def _update_preview_size_options(self):
        """Mostra somente os tamanhos marcados nas Opções Rápidas."""
        selected = self._get_selected_presets()
        options = list(selected)
        self.preview_size_combo["values"] = options

        # Mantém o tamanho atual se ainda estiver marcado; caso contrário,
        # seleciona o primeiro marcado. Sem marcações, deixa o campo vazio.
        if self.preview_size_var.get() not in options:
            self.preview_size_var.set(selected[0] if selected else "")
        self._load_individual_last_heights_to_ui()

    def _on_preview_size_changed(self):
        """Carrega os ajustes individuais da última grade ao trocar de tamanho na barra superior."""
        self._load_individual_last_heights_to_ui()
        self._on_preview_selector_change()

    def _get_preview_context(self, inputs=None):
        """Retorna as dimensões da página/fotos e a lista filtrada conforme o Tamanho selecionado no preview."""
        size_filter = self.preview_size_var.get()
        if size_filter != "Todos" and (
            size_filter in ("40x60", "60x80", "60x90", "50x75")
            or size_filter in self.custom_presets
        ):
            preset = self._get_preset_config(size_filter)
            keywords = {kw.strip().lower() for kw in preset["folder_filter"].split(",") if kw.strip()}
            
            # Filtro robusto para abranger nomes de pastas exatos ou parciais correspondentes ao preset
            def matches_preset(folder_path):
                folder_base = os.path.basename(os.path.normpath(folder_path)).strip().lower()
                for kw in keywords:
                    if kw in folder_base or folder_base == kw:
                        return True
                return False

            v_files = (
                [p for p in self.vertical_files if matches_preset(p["folder"])]
                if keywords else list(self.vertical_files)
            )
            h_files = (
                [p for p in self.horizontal_files if matches_preset(p["folder"])]
                if keywords else list(self.horizontal_files)
            )
            
            ctx = dict(inputs) if inputs else {}
            ctx.update({
                "page_w": preset["page_w"],
                "page_h": preset["page_h"],
                "photo_w_v": preset["photo_w_v"],
                "photo_h_v": preset["photo_h_v"],
                "photo_w_h": preset["photo_w_h"],
                "photo_h_h": preset["photo_h_h"],
                "last_page_h_v": self._get_saved_last_height(size_filter, "V"),
                "last_page_h_h": self._get_saved_last_height(size_filter, "H"),
                "merge_v": self._get_saved_merge_flag(size_filter, "V"),
                "merge_h": self._get_saved_merge_flag(size_filter, "H"),
                "merge_vh": self._get_saved_merge_vh_flag(size_filter),
            })
            return ctx, v_files, h_files

        if inputs is not None:
            ctx = dict(inputs)
            ctx["merge_v"] = self._get_saved_merge_flag("Todos", "V")
            ctx["merge_h"] = self._get_saved_merge_flag("Todos", "H")
            ctx["merge_vh"] = self._get_saved_merge_vh_flag("Todos")
            return ctx, self.vertical_files, self.horizontal_files

        try:
            ctx = {
                "page_w": float(self.page_width_var.get()),
                "page_h": float(self.page_height_var.get()),
                "photo_w_v": float(self.photo_width_var.get()),
                "photo_h_v": float(self.photo_height_var.get()),
                "photo_w_h": float(self.photo_width_h_var.get()) if self.photo_width_h_var.get() else None,
                "photo_h_h": float(self.photo_height_h_var.get()) if self.photo_height_h_var.get() else None,
                "last_page_h_v": self._get_saved_last_height("Todos", "V"),
                "last_page_h_h": self._get_saved_last_height("Todos", "H"),
                "merge_v": self._get_saved_merge_flag("Todos", "V"),
                "merge_h": self._get_saved_merge_flag("Todos", "H"),
                "merge_vh": self._get_saved_merge_vh_flag("Todos"),
            }
            return ctx, self.vertical_files, self.horizontal_files
        except (ValueError, tk.TclError):
            return None, [], []

    def _get_preset_config(self, preset_name):
        """Retorna as configurações independentes de cada tamanho selecionado."""
        if preset_name in self.custom_presets:
            preset = dict(self.custom_presets[preset_name])
            preset.setdefault("folder_filter", "")
            preset.setdefault("dpi", 150)
            preset.setdefault("photo_w_h", None)
            preset.setdefault("photo_h_h", None)
            preset.setdefault("last_page_h_v", self._get_saved_last_height(preset_name, "V"))
            preset.setdefault("last_page_h_h", self._get_saved_last_height(preset_name, "H"))
            preset.setdefault("merge_v", self._get_saved_merge_flag(preset_name, "V"))
            preset.setdefault("merge_h", self._get_saved_merge_flag(preset_name, "H"))
            preset.setdefault("merge_vh", self._get_saved_merge_vh_flag(preset_name))
            return preset
        if preset_name == "Todos":
            try:
                photo_w_h = float(self.photo_width_h_var.get()) if self.photo_width_h_var.get().strip() else None
                photo_h_h = float(self.photo_height_h_var.get()) if self.photo_height_h_var.get().strip() else None
                return {
                    "page_w": float(self.page_width_var.get()),
                    "page_h": float(self.page_height_var.get()),
                    "photo_w_v": float(self.photo_width_var.get()),
                    "photo_h_v": float(self.photo_height_var.get()),
                    "photo_w_h": photo_w_h,
                    "photo_h_h": photo_h_h,
                    "folder_filter": "",
                    "dpi": int(self.dpi_var.get()),
                    "last_page_h_v": self._get_saved_last_height("Todos", "V"),
                    "last_page_h_h": self._get_saved_last_height("Todos", "H"),
                    "merge_v": self._get_saved_merge_flag("Todos", "V"),
                    "merge_h": self._get_saved_merge_flag("Todos", "H"),
                    "merge_vh": self._get_saved_merge_vh_flag("Todos"),
                }
            except (ValueError, tk.TclError):
                raise ValueError("Verifique as dimensões manuais antes de usar o preset Todas as fotos.")

        configs = {
            "40x60": ("160", "222", "40", "60", "60", "40", "P,40x60,60x40"),
            "60x80": ("160", "376", "60", "80", "80", "60", "G,60x80,80x60"),
            "60x90": ("180", "312", "60", "90", "90", "60", "60x90,90x60"),
            "50x75": ("150", "267", "50", "75", "75", "50", "50x75,75x50"),
        }
        _, page_h, photo_w, photo_h, photo_w_h, photo_h_h, folder_filter = configs[preset_name]
        return {
            "page_w": float(self.page_width_var.get()),
            "page_h": float(page_h),
            "photo_w_v": float(photo_w),
            "photo_h_v": float(photo_h),
            "photo_w_h": float(photo_w_h),
            "photo_h_h": float(photo_h_h),
            "folder_filter": folder_filter,
            "dpi": 150,
            "last_page_h_v": self._get_saved_last_height(preset_name, "V"),
            "last_page_h_h": self._get_saved_last_height(preset_name, "H"),
            "merge_v": self._get_saved_merge_flag(preset_name, "V"),
            "merge_h": self._get_saved_merge_flag(preset_name, "H"),
            "merge_vh": self._get_saved_merge_vh_flag(preset_name),
        }

    def _plan_grid_batches(self, files, page_w, page_h, photo_w, photo_h, custom_last_h=None, merge_enabled=False):
        """Planeja as grades e, quando solicitado, une as duas últimas sem perder fotos."""
        if not files or photo_w is None or photo_h is None:
            return []

        std_scenario = self._calculate_best_layout(page_w, page_h, photo_w, photo_h)
        cap = std_scenario["totalPhotos"]
        if cap <= 0:
            return []

        chunks = [files[i:i + cap] for i in range(0, len(files), cap)]
        merged_last = bool(merge_enabled and len(chunks) >= 2)

        if merged_last:
            # A penúltima e a última grade passam a ser um único lote.
            chunks = chunks[:-2] + [chunks[-2] + chunks[-1]]

        batches = []
        for idx, chunk in enumerate(chunks):
            is_last = (idx == len(chunks) - 1)

            if is_last and merged_last:
                # A altura manual é respeitada como ponto de partida. Se não couberem
                # todas as fotos unidas, aumenta-se somente o necessário para não perdê-las.
                if custom_last_h:
                    eff_h = float(custom_last_h)
                else:
                    rows_ratio = (len(chunk) + cap - 1) / cap
                    eff_h = round(page_h * rows_ratio, 2)

                eff_h = max(eff_h, 0.01)
                scen = self._calculate_best_layout(page_w, eff_h, photo_w, photo_h)

                if scen["totalPhotos"] < len(chunk):
                    low = eff_h
                    high = max(eff_h, float(page_h), 1.0)
                    high_scen = self._calculate_best_layout(page_w, high, photo_w, photo_h)

                    # Encontra um limite superior que comporte o lote inteiro.
                    while high_scen["totalPhotos"] < len(chunk) and high < 100000:
                        high *= 2
                        high_scen = self._calculate_best_layout(page_w, high, photo_w, photo_h)

                    if high_scen["totalPhotos"] < len(chunk):
                        # Proteção para dimensões impossíveis ou entradas extremas.
                        return []

                    # Busca a menor altura que comporte todas as fotos da união.
                    for _ in range(40):
                        mid = (low + high) / 2
                        mid_scen = self._calculate_best_layout(page_w, mid, photo_w, photo_h)
                        if mid_scen["totalPhotos"] >= len(chunk):
                            high = mid
                            high_scen = mid_scen
                        else:
                            low = mid

                    eff_h = round(high, 2)
                    scen = self._calculate_best_layout(page_w, eff_h, photo_w, photo_h)
                    while scen["totalPhotos"] < len(chunk):
                        eff_h = round(eff_h + 0.1, 2)
                        scen = self._calculate_best_layout(page_w, eff_h, photo_w, photo_h)

                batches.append((scen, chunk, eff_h))

            elif is_last and custom_last_h:
                # Sem união, a altura manual continua sendo aplicada exatamente como antes.
                eff_h = float(custom_last_h)
                scen = self._calculate_best_layout(page_w, eff_h, photo_w, photo_h)
                batches.append((scen, chunk, eff_h))
            else:
                batches.append((std_scenario, chunk, page_h))

        return batches

    def _scenario_extent_cm(self, scenario, photo_count, margin_cm):
        """Calcula a área realmente ocupada por fotos, mantendo a estrutura do cenário."""
        config = scenario.get("config", {})
        photo_count = max(0, int(photo_count))
        if photo_count == 0:
            return 0.0, 0.0

        if scenario["type"] == "grid":
            cols = max(1, int(config.get("cols", 0)))
            rows_cap = max(1, int(config.get("rows", 0)))
            rotated = bool(config.get("rotated", False))
            slot_w = float(config["photoW"]) + (2 * margin_cm if rotated else 0)
            slot_h = float(config["photoH"]) + (0 if rotated else 2 * margin_cm)
            used_cols = min(cols, photo_count)
            used_rows = min(rows_cap, (photo_count + cols - 1) // cols)
            return used_cols * slot_w, used_rows * slot_h

        if scenario["type"] == "mixed_vh":
            # Estas medidas reproduzem exatamente as posições usadas em
            # _draw_wireframe_child: coluna V à esquerda e colunas H à direita.
            v_rows_cap = max(0, int(config.get("v_col_rows", 0)))
            v_count = min(photo_count, v_rows_cap)
            v_w = float(config["v_photoW"])
            v_slot_h = float(config["v_photoH"]) + 2 * margin_cm
            v_height = v_count * v_slot_h
            remaining = max(0, photo_count - v_rows_cap)
            h_cols_cap = max(0, int(config.get("h_grid_cols", 0)))
            h_rows_cap = max(0, int(config.get("h_grid_rows", 0)))
            if remaining and h_cols_cap > 0 and h_rows_cap > 0:
                h_cols = min(h_cols_cap, remaining)
                h_rows = min(h_rows_cap, (remaining + h_cols_cap - 1) // h_cols_cap)
                h_slot_w = float(config["h_photoW"]) + 2 * margin_cm
                h_slot_h = float(config["h_photoH"])
                # A grelha H começa sempre em x=v_photoW, tal como no desenho.
                width = v_w + h_cols * h_slot_w
                height = max(v_height, h_rows * h_slot_h)
                return width, height
            return v_w, v_height

        if scenario["type"] == "mixed_hv":
            # Suporte também para cenários mistos H+V antigos, mantendo a mesma
            # geometria usada no wireframe e na renderização da grade.
            h_rows_cap = max(0, int(config.get("h_col_rows", 0)))
            h_count = min(photo_count, h_rows_cap)
            h_w = float(config["h_photoW"]) + 2 * margin_cm
            h_height = h_count * float(config["h_photoH"])
            remaining = max(0, photo_count - h_rows_cap)
            v_cols_cap = max(0, int(config.get("v_grid_cols", 0)))
            v_rows_cap = max(0, int(config.get("v_grid_rows", 0)))
            if remaining and v_cols_cap > 0 and v_rows_cap > 0:
                v_cols = min(v_cols_cap, remaining)
                v_rows = min(v_rows_cap, (remaining + v_cols_cap - 1) // v_cols_cap)
                v_w = float(config["v_photoW"])
                v_h = float(config["v_photoH"]) + 2 * margin_cm
                return h_w + v_cols * v_w, max(h_height, v_rows * v_h)
            return h_w, h_height

        if scenario.get("type") == "stacked_pdf_grids":
            return (
                float(scenario.get("output_width_cm", 0)),
                float(scenario.get("output_height_cm", 0)),
            )

        # Cenário desconhecido: usa as dimensões declaradas no próprio cenário.
        return float(scenario.get("output_width_cm", config.get("page_w", 0))), float(scenario.get("output_height_cm", config.get("page_h", 0)))

    @staticmethod
    def _combined_preset_filename(scenario):
        """Nome do arquivo da união, com quantidade por preset e total de fotos."""
        children = scenario.get("children", []) if isinstance(scenario, dict) else []
        parts = [
            f"{child.get('preset_name', 'Preset')} - {len(child.get('photos', []))}"
            for child in children
        ]
        total_photos = sum(len(child.get("photos", [])) for child in children)
        if parts:
            return " + ".join(parts) + f" Total- {total_photos} Fotos"
        return str(scenario.get("label", "Grades unidas"))

    def _combine_last_batches_across_presets(self, entries, orientation, base_inputs):
        """Une as últimas grades V, H ou V+H de presets diferentes."""
        if len(entries) < 2:
            return None
        if orientation == "VH" and len({entry[0] for entry in entries}) < 2:
            return None

        margin_cm = float(base_inputs.get("margin_cm", 0) or 0)
        children = []
        all_photos = []
        max_width = 0.0
        max_height = 0.0
        sum_width = 0.0
        sum_height = 0.0

        for preset_name, child_inputs, batch in entries:
            scenario, photos, _effective_height = batch
            if not photos:
                continue
            child_width, child_height = self._scenario_extent_cm(
                scenario, len(photos), margin_cm
            )
            child_width = max(0.1, float(child_width))
            child_height = max(0.1, float(child_height))
            children.append({
                "preset_name": str(preset_name),
                "scenario": scenario,
                "photos": list(photos),
                "width_cm": child_width,
                "height_cm": child_height,
                "inputs": dict(
                    child_inputs,
                    page_w=child_width,
                    page_h=child_height,
                ),
            })
            all_photos.extend(photos)
            max_width = max(max_width, child_width)
            max_height = max(max_height, child_height)
            sum_width += child_width
            sum_height += child_height

        if len(children) < 2:
            return None

        # Tenta uma única fileira quando cabe na largura do preset base e
        # ocupa menos área; caso contrário, empilha e centraliza cada grade.
        base_width = float(base_inputs.get("page_w", sum_width) or sum_width)
        side_by_side = (
            sum_width <= base_width
            and sum_width * max_height <= max_width * sum_height
        )
        if side_by_side:
            output_width = sum_width
            output_height = max_height
            cursor_x = 0.0
            for child in children:
                child["offset_x_cm"] = cursor_x
                child["offset_y_cm"] = (output_height - child["height_cm"]) / 2.0
                cursor_x += child["width_cm"]
            arrangement = "lado a lado"
        else:
            output_width = max_width
            output_height = sum_height
            cursor_y = 0.0
            for child in children:
                child["offset_x_cm"] = (output_width - child["width_cm"]) / 2.0
                child["offset_y_cm"] = cursor_y
                cursor_y += child["height_cm"]
            arrangement = "empilhadas"

        orientation_label = (
            "verticais + horizontais" if orientation == "VH"
            else ("verticais" if orientation == "V" else "horizontais")
        )
        scenario = {
            "type": "stacked_pdf_grids",
            "label": f"Últimas grades {orientation_label} de presets diferentes",
            "description": f"{arrangement}: " + " + ".join(
                child["preset_name"] for child in children
            ),
            "totalPhotos": len(all_photos),
            "output_width_cm": output_width,
            "output_height_cm": max(0.1, output_height),
            "children": children,
        }
        return scenario, all_photos, max(0.1, output_height)

    def _combine_last_vh_batches(self, batches_v, batches_h, inputs):
        """Une a última grade V e a última H, escolhendo a montagem mais compacta."""
        if not inputs.get("merge_vh") or not batches_v or not batches_h:
            return list(batches_v or []) + list(batches_h or [])

        margin_cm = float(inputs.get("margin_cm", 0) or 0)
        page_w = float(inputs["page_w"])
        v_scenario, v_photos, v_h = batches_v[-1]
        h_scenario, h_photos, h_h = batches_h[-1]
        v_w_cm, v_used_h_cm = self._scenario_extent_cm(v_scenario, len(v_photos), margin_cm)
        h_w_cm, h_used_h_cm = self._scenario_extent_cm(h_scenario, len(h_photos), margin_cm)

        # Duas possibilidades: lado a lado (se couber na largura) ou empilhadas.
        side_w = v_w_cm + h_w_cm
        side_h = max(v_used_h_cm, h_used_h_cm)
        stack_w = max(v_w_cm, h_w_cm)
        stack_h = v_used_h_cm + h_used_h_cm
        if side_w <= page_w and side_w * side_h <= stack_w * stack_h:
            arrangement = "side_by_side"
            out_w, out_h = side_w, side_h
            v_offset, h_offset = (0.0, 0.0), (v_w_cm, 0.0)
        else:
            arrangement = "stacked"
            out_w, out_h = stack_w, stack_h
            v_offset, h_offset = (0.0, 0.0), (0.0, v_used_h_cm)

        scenario = {
            "type": "joined_vh",
            "label": "Últimas grades V+H unidas",
            "description": f"V + H ({arrangement})",
            "totalPhotos": len(v_photos) + len(h_photos),
            "output_width_cm": page_w,
            "output_height_cm": max(0.1, out_h),
            "config": {
                "base_page_w_cm": page_w,
                "arrangement": arrangement,
                "v_scenario": v_scenario,
                "v_count": len(v_photos),
                "v_height_cm": v_used_h_cm,
                "v_width_cm": v_w_cm,
                "v_offset_cm": v_offset,
                "h_scenario": h_scenario,
                "h_count": len(h_photos),
                "h_height_cm": h_used_h_cm,
                "h_width_cm": h_w_cm,
                "h_offset_cm": h_offset,
            },
        }
        combined = list(batches_v[:-1]) + list(batches_h[:-1])
        combined.append((scenario, list(v_photos) + list(h_photos), out_h))
        return combined

    def create_preview_widgets(self, parent):
        """Cria a área de pré-visualização com controles de tamanho, orientação, grade, altura e união."""
        preview_header = ttk.Frame(parent, padding=(4, 0, 4, 8))
        preview_header.pack(fill=X)
        ttk.Label(
            preview_header,
            text="🖼️ Pré-visualização da Grade",
            font=("Segoe UI", 13, "bold"),
            bootstyle="primary",
        ).pack(side=LEFT)
        self.preview_status_label = ttk.Label(
            preview_header,
            text="Wireframe ativo",
            bootstyle="inverse-secondary",
            padding=(8, 2),
            font=("Segoe UI", 8, "bold")
        )
        self.preview_status_label.pack(side=RIGHT)
        ttk.Checkbutton(
            preview_header,
            text="Mostrar fotos (miniaturas leves)",
            variable=self.wireframe_show_photos_var,
            command=self._on_wireframe_photo_toggle,
            bootstyle="info",
        ).pack(side=RIGHT, padx=(8, 12))

        # Barra superior principal: Tamanho, Orientação e Grade
        preview_controls = ttk.Frame(parent, padding=(4, 0, 4, 4))
        preview_controls.pack(fill=X)

        ttk.Label(preview_controls, text="Tamanho:", font=("Segoe UI", 9, "bold")).pack(side=LEFT, padx=(0, 4))
        self.preview_size_combo = ttk.Combobox(
            preview_controls,
            textvariable=self.preview_size_var,
            values=["Todos", "40x60", "60x80", "60x90", "50x75"],
            state="readonly",
            width=14,
        )
        self.preview_size_combo.pack(side=LEFT, padx=(0, 8))
        self.preview_size_combo.bind("<<ComboboxSelected>>", lambda e: self._on_preview_size_changed())
        self._update_preview_size_options()

        ttk.Label(preview_controls, text="Orientação:", font=("Segoe UI", 9, "bold")).pack(side=LEFT, padx=(0, 4))
        ttk.Radiobutton(
            preview_controls, text="V", variable=self.preview_orientation_var,
            value="V", command=self._on_preview_selector_change, bootstyle="info-toolbutton"
        ).pack(side=LEFT, padx=1)
        ttk.Radiobutton(
            preview_controls, text="H", variable=self.preview_orientation_var,
            value="H", command=self._on_preview_selector_change, bootstyle="info-toolbutton"
        ).pack(side=LEFT, padx=(1, 8))

        ttk.Label(preview_controls, text="Grade:", font=("Segoe UI", 9, "bold")).pack(side=LEFT, padx=(0, 4))
        ttk.Radiobutton(
            preview_controls, text="1ª", variable=self.preview_grade_target_var,
            value="first", command=self._on_preview_selector_change, bootstyle="info-toolbutton"
        ).pack(side=LEFT, padx=1)
        ttk.Radiobutton(
            preview_controls, text="Última", variable=self.preview_grade_target_var,
            value="last", command=self._on_preview_selector_change, bootstyle="info-toolbutton"
        ).pack(side=LEFT, padx=1)

        self.remaining_info_label = ttk.Label(
            preview_controls,
            text="",
            foreground=self.root.style.colors.get("info"),
            font=("Segoe UI", 8, "bold")
        )
        self.remaining_info_label.pack(side=RIGHT, padx=(4, 0))

        # Segunda linha da barra superior: Altura da última grade e botões de união independentes para V e H
        preview_controls_row2 = ttk.Frame(parent, padding=(4, 2, 4, 8))
        preview_controls_row2.pack(fill=X)

        ttk.Label(preview_controls_row2, text="Alt. Última V:", font=("Segoe UI", 8)).pack(side=LEFT, padx=(0, 2))
        ttk.Entry(preview_controls_row2, textvariable=self.last_page_height_v_var, width=5).pack(side=LEFT, padx=(0, 6))
        ttk.Checkbutton(
            preview_controls_row2, text="Unir V", variable=self.merge_v_var, bootstyle="info"
        ).pack(side=LEFT, padx=(0, 10))

        ttk.Label(preview_controls_row2, text="Alt. Última H:", font=("Segoe UI", 8)).pack(side=LEFT, padx=(0, 2))
        ttk.Entry(preview_controls_row2, textvariable=self.last_page_height_h_var, width=5).pack(side=LEFT, padx=(0, 6))
        ttk.Checkbutton(
            preview_controls_row2, text="Unir H", variable=self.merge_h_var, bootstyle="info"
        ).pack(side=LEFT, padx=(0, 8))
        ttk.Checkbutton(
            preview_controls_row2, text="Unir últimas V+H", variable=self.merge_vh_var,
            bootstyle="info"
        ).pack(side=LEFT, padx=(0, 4))
        self.rotate_joined_h_button = RoundedButton(
            preview_controls_row2, text="Girar foto 90°", command=self._rotate_selected_photo,
            bootstyle="info", state="disabled"
        )
        self.rotate_joined_h_button.pack(side=LEFT, padx=(6, 0))
        self.selected_photo_label = ttk.Label(preview_controls_row2, text="Clique em uma foto para selecioná-la")
        self.selected_photo_label.pack(side=LEFT, padx=(8, 0))
        self.orientation_legend_label = ttk.Label(
            preview_controls_row2, text="▲ azul = topo original da foto",
            font=("Segoe UI", 8, "bold"), foreground=self.root.style.colors.get("info")
        )
        self.orientation_legend_label.pack(side=LEFT, padx=(10, 0))
        self.zoom_hint_label = ttk.Label(
            preview_controls_row2, text="Alt + rolagem = zoom",
            font=("Segoe UI", 8), foreground="#64748b"
        )
        self.zoom_hint_label.pack(side=LEFT, padx=(10, 0))

        # Canvas envolto por um LabelFrame estilizado para dar destaque de container
        canvas_card = RoundedCard(parent, padding=4)
        canvas_card.pack(fill=BOTH, expand=True)

        self.canvas = tk.Canvas(canvas_card.body, bg="#121212", highlightthickness=0)
        self.canvas_scrollbar_y = ttk.Scrollbar(
            canvas_card.body, orient="vertical", command=self.canvas.yview
        )
        self.canvas_scrollbar_x = ttk.Scrollbar(
            canvas_card.body, orient="horizontal", command=self.canvas.xview
        )
        self.canvas.configure(
            yscrollcommand=self._on_canvas_scroll_y,
            xscrollcommand=self._on_canvas_scroll_x,
        )
        self.canvas_scrollbar_y.pack(side=RIGHT, fill=Y)
        self.canvas_scrollbar_x.pack(side=BOTTOM, fill=X)
        self.canvas.pack(side=LEFT, fill=BOTH, expand=True)
        self.canvas.bind("<MouseWheel>", self._wireframe_canvas_mousewheel)
        self.canvas.bind("<Alt-MouseWheel>", self._wireframe_zoom_mousewheel)
        self.canvas.bind("<Button-4>", lambda event: self._wireframe_canvas_mousewheel(event, -1))
        self.canvas.bind("<Button-5>", lambda event: self._wireframe_canvas_mousewheel(event, 1))
        self.canvas.bind("<Alt-Button-4>", lambda event: self._wireframe_zoom_mousewheel(event, 1))
        self.canvas.bind("<Alt-Button-5>", lambda event: self._wireframe_zoom_mousewheel(event, -1))
        self.canvas.bind("<ButtonPress-1>", self._wireframe_photo_press)
        self.canvas.bind("<B1-Motion>", self._wireframe_photo_drag)
        self.canvas.bind("<ButtonRelease-1>", self._wireframe_photo_release)
        self.canvas.bind("<KeyPress-r>", lambda _event: self._rotate_selected_photo())
        self.canvas.bind("<KeyPress-R>", lambda _event: self._rotate_selected_photo())
        self.canvas.bind("<Expose>", self._schedule_direct2d_render, add="+")
        self.canvas.bind("<Configure>", self._schedule_direct2d_render, add="+")
        self.root.after(100, self._update_wireframe_preview)

    def _on_preview_selector_change(self):
        """Atualiza o wireframe (sem imagens) ao alternar entre V/H ou 1ª/Última grade."""
        self.final_image_preview = None
        self._schedule_wireframe_update()

    def _on_resize(self, event):
        """Reorganiza os painéis e redesenha somente o wireframe ao redimensionar."""
        self._reorganize_controls()
        self._schedule_wireframe_update()

    def _reorganize_controls(self):
        """Reorganiza as colunas de controle dinamicamente com base na largura."""
        threshold_width = 1250
        current_width = self.root.winfo_width()

        self.left_col.pack_forget()
        self.right_col.pack_forget()

        if current_width < threshold_width:
            self.left_col.pack(side=TOP, fill=X, expand=False, anchor=N, pady=(0, 8))
            self.right_col.pack(side=TOP, fill=X, expand=False, anchor=N)
        else:
            self.left_col.pack(side=LEFT, fill=Y, expand=True, anchor=N, padx=(0, 6))
            self.right_col.pack(side=LEFT, fill=Y, expand=True, anchor=N, padx=(6, 0))

    def _is_file_hidden(self, filepath):
        if os.path.basename(filepath).startswith('.'): return True
        if os.name == 'nt':
            try:
                import ctypes
                attrs = ctypes.windll.kernel32.GetFileAttributesW(str(filepath))
                if attrs != -1 and attrs & 2: return True
            except (AttributeError, AssertionError, ImportError): pass
        return False

    def _save_folder_history(self):
        """Persiste imediatamente as últimas pastas de origem e destino usadas."""
        try:
            self._app_data_dir.mkdir(parents=True, exist_ok=True)
            history = {
                "source": self.source_folder_path if self.source_folder_path and os.path.isdir(self.source_folder_path) else self._last_source_folder,
                "destination": self.destination_folder_path.get() if self.destination_folder_path.get() and os.path.isdir(self.destination_folder_path.get()) else self._last_destination_folder,
            }
            temporary_file = self._folder_history_file.with_suffix(".tmp")
            with temporary_file.open("w", encoding="utf-8") as history_file:
                json.dump(history, history_file, ensure_ascii=False, indent=2)
            temporary_file.replace(self._folder_history_file)
        except (OSError, TypeError, ValueError):
            pass

    def select_folder(self):
        initial_dir = self._last_source_folder if self._last_source_folder and os.path.isdir(self._last_source_folder) else str(Path.home())
        folder_path = filedialog.askdirectory(parent=self.root, initialdir=initial_dir)
        if not folder_path:
            return
        self.source_folder_path = folder_path
        self._last_source_folder = folder_path
        self._save_folder_history()
        self.source_folder_button.configure(bootstyle="success")
        self._load_photos_from_folder(folder_path)

    def _load_photos_from_folder(self, folder_path, filter_override=None):
        """Carrega fotos da pasta usando o filtro atual ou todas as pastas."""
        self.file_status_label.config(text="Processando e organizando fotos...")
        self.root.update_idletasks()

        if filter_override is not None:
            filter_string = filter_override.strip()
        elif self.all_photos_preset_var.get():
            filter_string = ""
        else:
            filter_string = self.folder_filter_var.get().strip()

        filter_keywords = [kw.strip().lower() for kw in filter_string.split(',') if kw.strip()]
        include_subfolders = self.include_subfolders_var.get()
        image_extensions = ('.png', '.jpg', '.jpeg', '.bmp', '.gif', '.tiff')

        folder_contents = {}
        matching_filter_folders = []
        for dirpath, dirnames, filenames in os.walk(folder_path):
            current_folder_name = os.path.basename(dirpath).strip().lower()
            if not include_subfolders:
                dirnames[:] = []

            # Com filtro ativo, só considera diretórios cujo nome corresponda
            # a pelo menos um dos filtros selecionados.
            is_source_root = (
                os.path.normcase(os.path.abspath(dirpath))
                == os.path.normcase(os.path.abspath(folder_path))
            )
            # Cada diretório (inclusive subpastas) precisa conter um dos
            # filtros como termo separado. Evita, por exemplo, que o filtro
            # "P" aceite indevidamente "Projeto", "Paisagens" ou "Fotos".
            folder_matches = (
                not filter_keywords
                or (
                    not is_source_root
                    and any(
                        re.search(
                            r"(?<![a-z0-9])" + re.escape(keyword) + r"(?![a-z0-9])",
                            current_folder_name,
                        )
                        for keyword in filter_keywords
                    )
                )
            )
            if filter_keywords and folder_matches:
                matching_filter_folders.append(dirpath)

            if folder_matches:
                for filename in filenames:
                    filepath = os.path.join(dirpath, filename)
                    if filename.lower().endswith(image_extensions) and not self._is_file_hidden(filepath):
                        folder_contents.setdefault(dirpath, []).append(filepath)

        self.vertical_files.clear()
        self.horizontal_files.clear()

        # Não deixa a seleção carregar fotos de outras pastas quando nenhuma
        # pasta correspondente aos filtros existe na origem.
        if filter_keywords and not matching_filter_folders:
            filter_description = ", ".join(filter_keywords)
            self.file_status_label.config(
                text="Nenhuma foto carregada: pastas dos filtros não encontradas."
            )
            if hasattr(self, "banner_count_label"):
                self.banner_count_label.config(text="")
            messagebox.showwarning(
                "Pastas dos filtros não encontradas",
                "Não foi encontrada nenhuma pasta correspondente aos filtros selecionados:\n"
                f"{filter_description}\n\n"
                "As fotos não foram carregadas. Confira os nomes das pastas ou selecione "
                "'Todas as fotos (sem filtro de tamanho/pasta)'.",
                parent=self.root,
            )
            self._set_app_status("Pastas dos filtros não encontradas; nenhuma foto carregada.")
            self._update_text_preview()
            self._schedule_wireframe_update()
            return

        for folder, files in folder_contents.items():
            files.sort()
            folder_photo_count = len(files)
            for idx, filepath in enumerate(files, start=1):
                filename_no_ext = os.path.splitext(os.path.basename(filepath))[0]
                photo_info = {
                    "filepath": filepath,
                    "folder": folder,
                    "folder_photo_count": folder_photo_count,
                    "folder_photo_index": idx,
                    "filename_no_ext": filename_no_ext,
                }
                try:
                    with Image.open(filepath) as img:
                        w, h = img.size
                except (OSError, ValueError):
                    continue
                if w > h:
                    self.horizontal_files.append(photo_info)
                else:
                    self.vertical_files.append(photo_info)

        total_v = len(self.vertical_files)
        total_h = len(self.horizontal_files)
        total = total_v + total_h

        if total == 0 and filter_keywords:
            filter_description = ", ".join(filter_keywords)
            messagebox.showwarning(
                "Nenhuma foto encontrada",
                "Nenhuma foto foi encontrada com o filtro atual:\n"
                f"{filter_description}\n\n"
                "Confira os nomes das pastas ou selecione o preset 'Todas as fotos (sem filtro de tamanho/pasta)'.",
            )
        elif total == 0:
            messagebox.showwarning(
                "Nenhuma foto encontrada",
                "Não foram encontradas imagens válidas na pasta selecionada.\n"
                "Verifique se há arquivos JPG, PNG, BMP, GIF ou TIFF e se 'Incluir subpastas' está marcado.",
            )

        self.file_status_label.config(text=f"Carregadas: {total_v} Verticais, {total_h} Horizontais.")
        self._update_loaded_banner_summary()
        self._set_app_status("Fotos carregadas com sucesso." if total else "Nenhuma foto encontrada.")
        self._update_text_preview()
        self._schedule_wireframe_update()

    def _update_loaded_banner_summary(self):
        """Mostra a quantidade de fotos individuais carregadas em cada preset."""
        if not hasattr(self, "banner_count_label"):
            return

        selected_presets = self._get_export_presets()
        if not selected_presets:
            self.banner_count_label.config(text="")
            return

        lines = []
        for preset_name in selected_presets:
            try:
                preset = self._get_preset_config(preset_name)
                keywords = [
                    item.strip().lower()
                    for item in str(preset.get("folder_filter", "")).split(",")
                    if item.strip()
                ]

                def belongs_to_preset(photo):
                    if preset_name == "Todos" or not keywords:
                        return True
                    folder_name = os.path.basename(
                        os.path.normpath(photo.get("folder", ""))
                    ).strip().lower()
                    return any(
                        re.search(
                            r"(?<![a-z0-9])" + re.escape(keyword) + r"(?![a-z0-9])",
                            folder_name,
                        )
                        for keyword in keywords
                    )

                vertical_count = sum(
                    1 for photo in self.vertical_files if belongs_to_preset(photo)
                )
                horizontal_count = sum(
                    1 for photo in self.horizontal_files if belongs_to_preset(photo)
                )
                photo_count = vertical_count + horizontal_count
                lines.append(f"{preset_name}: {photo_count} Fotos")
            except (KeyError, TypeError, ValueError, tk.TclError):
                lines.append(f"{preset_name}: não foi possível calcular")

        self.banner_count_label.config(text="\n".join(lines))

    def save_preview(self):
        """Renderiza e salva a grade somente quando o usuário solicita o JPG."""
        if not self._wireframe_context:
            messagebox.showwarning("Sem Grade", "Gere ou selecione uma grade no wireframe primeiro.")
            return
        dest_folder = self.destination_folder_path.get()
        if not dest_folder:
            messagebox.showwarning("Sem Destino", "Por favor, selecione uma pasta de destino.")
            return

        file_path = filedialog.asksaveasfilename(
            initialdir=dest_folder, title="Salvar Grade", defaultextension=".jpeg",
            filetypes=[("JPEG files", "*.jpeg"), ("All files", "*.*")]
        )
        if not file_path:
            return

        try:
            scenario, photos, inputs, page_h = self._wireframe_context
            render_inputs = dict(inputs, page_h=page_h)
            if scenario.get("type") == "joined_vh":
                render_inputs["page_w"] = scenario.get("output_width_cm", render_inputs["page_w"])
            margin_px = int(render_inputs["margin_cm"] * self.CM_TO_INCH * render_inputs["dpi"])
            Image.MAX_IMAGE_PIXELS = None
            image = self._draw_grid_image(scenario, render_inputs, photos, margin_px)
            if image.mode in ("RGBA", "P"):
                image = image.convert("RGB")
            image.save(file_path, "JPEG", quality=95, dpi=(render_inputs["dpi"], render_inputs["dpi"]), optimize=True)
            self._set_app_status("Grade salva com os ajustes individuais do wireframe.")
            messagebox.showinfo("Sucesso", f"Grade salva em:\n{file_path}")
        except Exception as error:
            messagebox.showerror("Erro", f"Não foi possível salvar a grade.\nErro: {error}")
        finally:
            Image.MAX_IMAGE_PIXELS = self.ORIGINAL_MAX_IMAGE_PIXELS

    def select_destination_folder(self):
        initial_dir = self._last_destination_folder if self._last_destination_folder and os.path.isdir(self._last_destination_folder) else str(Path.home())
        folder_path = filedialog.askdirectory(parent=self.root, initialdir=initial_dir)
        if not folder_path: return
        self.destination_folder_path.set(folder_path)
        self._last_destination_folder = folder_path
        self._save_folder_history()
        self.destination_folder_button.configure(bootstyle="success")
        self.dest_folder_label.config(text=folder_path)
        self._set_app_status("Pasta de destino selecionada.")

    def _pdf_content_bottom_cm(self, scenario, photos, inputs):
        """Calcula o limite inferior realmente ocupado pela grade, incluindo ajustes manuais."""
        margin_cm = float(inputs.get("margin_cm", 0) or 0)
        items = self._collect_layout_items(scenario, photos, margin_cm)
        if not items:
            return float(inputs.get("page_h", 1.0))

        # Usa a mesma correção geométrica do PDF para não deixar frestas entre blocos.
        self._auto_close_nearby_photo_gaps(items)
        bottom = 0.0
        for item in items:
            edit = self._photo_edit_for(item["photo"])
            _, visual_h = self._rotated_slot_dimensions(item, edit["angle"])
            center_y = item["y_cm"] + item["slot_h_cm"] / 2.0 + edit["dy_cm"]
            bottom = max(bottom, center_y + visual_h / 2.0)

        # Reserva meia espessura do traço preto inferior para ele não ser cortado pelo limite da página.
        factor = self.CM_TO_INCH * float(inputs.get("dpi", 150) or 150)
        return max(0.1, bottom + (0.5 / max(factor, 1.0)))

    def _trim_pdf_page_item_bottom(self, page_item, inputs):
        """Recorta somente a sobra inferior da última grade exportada em PDF."""
        if len(page_item) == 3:
            page_scenario, page_photos, page_height = page_item
        else:
            page_scenario, page_photos = page_item
            page_height = inputs["page_h"]

        page_inputs = dict(inputs, page_h=float(page_height))
        required_height = self._required_page_height_cm(
            page_scenario, page_photos, page_inputs, float(page_height)
        )
        content_bottom = self._pdf_content_bottom_cm(
            page_scenario, page_photos, dict(page_inputs, page_h=required_height)
        )
        trimmed_height = min(float(required_height), float(content_bottom))
        return page_scenario, page_photos, max(0.1, trimmed_height)

    def _build_combined_pdf_page(self, pages, inputs):
        """Empilha verticalmente as grades de um mesmo tamanho em uma única página vetorial."""
        children = []
        total_height = 0.0
        output_width = float(inputs["page_w"])

        for page_index, page_item in enumerate(pages):
            if len(page_item) == 3:
                child_scenario, child_photos, child_height = page_item
            else:
                child_scenario, child_photos = page_item
                child_height = inputs["page_h"]

            child_width = float(child_scenario.get("output_width_cm", inputs["page_w"]))
            child_inputs = dict(inputs, page_w=child_width, page_h=float(child_height))
            child_height = self._required_page_height_cm(
                child_scenario, child_photos, child_inputs, float(child_height)
            )
            # O recorte inferior é aplicado somente à última grade deste tamanho.
            if page_index == len(pages) - 1:
                child_height = min(
                    float(child_height),
                    self._pdf_content_bottom_cm(
                        child_scenario, child_photos,
                        dict(child_inputs, page_h=float(child_height)),
                    ),
                )
            children.append({
                "scenario": child_scenario,
                "photos": child_photos,
                "inputs": dict(child_inputs, page_h=float(child_height)),
                "width_cm": child_width,
                "height_cm": float(child_height),
                "offset_y_cm": total_height,
            })
            total_height += float(child_height)
            output_width = max(output_width, child_width)

        return {
            "type": "stacked_pdf_grids",
            "output_width_cm": output_width,
            "children": children,
        }, total_height

    def save_all_grids_as_pdf(self, mode="combined", upload_to_drive=False):
        if not self.vertical_files and not self.horizontal_files:
            messagebox.showwarning("Sem Fotos", "Por favor, carregue as fotos primeiro.")
            return
        if upload_to_drive and not self._require_drive_folder_preset():
            return
        dest_folder = self.destination_folder_path.get().strip()
        if upload_to_drive and (not dest_folder or not os.path.isdir(dest_folder)):
            messagebox.showwarning(
                "Pasta de destino necessária",
                "Antes de enviar os PDFs ao Google Drive, selecione uma pasta de destino válida no computador.",
            )
            return
        if not dest_folder:
            messagebox.showwarning("Sem Destino", "Por favor, selecione uma pasta de destino.")
            return
        base_inputs = self._get_user_inputs()
        if not base_inputs:
            return

        selected_presets = self._get_export_presets()
        if not selected_presets:
            messagebox.showwarning("Nenhum Tamanho", "Selecione pelo menos um tamanho em Opções Rápidas.")
            return

        try:
            import reportlab  # noqa: F401
        except ImportError:
            messagebox.showerror("Biblioteca necessária", "Instale a biblioteca de PDF com:\npip install reportlab")
            return

        root_name = os.path.basename(os.path.normpath(self.source_folder_path)) if getattr(self, "source_folder_path", "") else "Grades"
        if not root_name:
            root_name = "Grades"
        total_banners = len(self.vertical_files) + len(self.horizontal_files)
        output_root = os.path.join(dest_folder, f"{root_name}-{total_banners} Banner")

        pdf_jobs = []
        pending_pdf_presets = []
        cross_v_entries = []
        cross_h_entries = []

        for preset_name in selected_presets:
            preset = self._get_preset_config(preset_name)
            keywords = {keyword.strip().lower() for keyword in preset["folder_filter"].split(",") if keyword.strip()}
            if preset_name == "Todos":
                vertical_files = list(self.vertical_files)
                horizontal_files = list(self.horizontal_files)
            else:
                vertical_files = [
                    photo for photo in self.vertical_files
                    if (not keywords or any(
                        keyword in os.path.basename(os.path.normpath(photo["folder"])).strip().lower()
                        for keyword in keywords
                    ))
                ]
                horizontal_files = [
                    photo for photo in self.horizontal_files
                    if (not keywords or any(
                        keyword in os.path.basename(os.path.normpath(photo["folder"])).strip().lower()
                        for keyword in keywords
                    ))
                ]
            if not vertical_files and not horizontal_files:
                continue

            inputs = dict(base_inputs)
            inputs.update({
                "page_w": preset["page_w"],
                "page_h": preset["page_h"],
                "dpi": preset["dpi"],
                "photo_w_v": preset["photo_w_v"],
                "photo_h_v": preset["photo_h_v"],
                "photo_w_h": preset["photo_w_h"],
                "photo_h_h": preset["photo_h_h"],
                "last_page_h_v": preset["last_page_h_v"],
                "last_page_h_h": preset["last_page_h_h"],
                "merge_v": preset["merge_v"],
                "merge_h": preset["merge_h"],
                "merge_vh": preset.get("merge_vh", False),
                "show_margin_lines": self.show_margin_lines_var.get(),
            })

            batches_v = self._plan_grid_batches(
                vertical_files, inputs["page_w"], inputs["page_h"],
                inputs["photo_w_v"], inputs["photo_h_v"],
                custom_last_h=inputs.get("last_page_h_v"),
                merge_enabled=inputs.get("merge_v", False),
            ) if vertical_files else []
            batches_h = self._plan_grid_batches(
                horizontal_files, inputs["page_w"], inputs["page_h"],
                inputs["photo_w_h"], inputs["photo_h_h"],
                custom_last_h=inputs.get("last_page_h_h"),
                merge_enabled=inputs.get("merge_h", False),
            ) if horizontal_files else []

            pending_pdf_presets.append({
                "name": preset_name,
                "inputs": inputs,
                "vertical_files": vertical_files,
                "horizontal_files": horizontal_files,
                "batches_v": batches_v,
                "batches_h": batches_h,
            })
            if batches_v:
                cross_v_entries.append((preset_name, inputs, batches_v[-1]))
            if batches_h:
                cross_h_entries.append((preset_name, inputs, batches_h[-1]))

        # A opção V+H tem prioridade: reúne as últimas grades verticais e
        # horizontais de pelo menos dois presets distintos em uma composição.
        if self.merge_presets_vh_var.get():
            cross_vh_entries = cross_v_entries + cross_h_entries
            contributing_presets = {entry[0] for entry in cross_vh_entries}
            if (cross_v_entries and cross_h_entries and len(contributing_presets) >= 2):
                combined = self._combine_last_batches_across_presets(
                    cross_vh_entries, "VH", base_inputs
                )
                if combined:
                    scenario, photos, combined_height = combined
                    for preset in pending_pdf_presets:
                        if preset["batches_v"]:
                            preset["batches_v"].pop()
                        if preset["batches_h"]:
                            preset["batches_h"].pop()
                    combined_inputs = dict(
                        base_inputs,
                        page_w=scenario["output_width_cm"],
                        page_h=combined_height,
                    )
                    pdf_jobs.append((
                        self._combined_preset_filename(scenario),
                        len(photos),
                        combined_inputs,
                        [(scenario, photos, combined_height)],
                    ))
        else:
            # Mantém as uniões independentes quando V+H não está marcado.
            if self.merge_presets_v_var.get() and len(cross_v_entries) >= 2:
                combined = self._combine_last_batches_across_presets(
                    cross_v_entries, "V", base_inputs
                )
                if combined:
                    scenario, photos, combined_height = combined
                    for preset in pending_pdf_presets:
                        if preset["batches_v"]:
                            preset["batches_v"].pop()
                    combined_inputs = dict(
                        base_inputs,
                        page_w=scenario["output_width_cm"],
                        page_h=combined_height,
                    )
                    pdf_jobs.append((
                        self._combined_preset_filename(scenario),
                        len(photos),
                        combined_inputs,
                        [(scenario, photos, combined_height)],
                    ))

            if self.merge_presets_h_var.get() and len(cross_h_entries) >= 2:
                combined = self._combine_last_batches_across_presets(
                    cross_h_entries, "H", base_inputs
                )
                if combined:
                    scenario, photos, combined_height = combined
                    for preset in pending_pdf_presets:
                        if preset["batches_h"]:
                            preset["batches_h"].pop()
                    combined_inputs = dict(
                        base_inputs,
                        page_w=scenario["output_width_cm"],
                        page_h=combined_height,
                    )
                    pdf_jobs.append((
                        self._combined_preset_filename(scenario),
                        len(photos),
                        combined_inputs,
                        [(scenario, photos, combined_height)],
                    ))

        for preset in pending_pdf_presets:
            pages = [(scen, chunk, eff_h) for scen, chunk, eff_h
                     in self._combine_last_vh_batches(
                         preset["batches_v"], preset["batches_h"], preset["inputs"]
                     )]
            if pages:
                preset_count = len(preset["vertical_files"]) + len(preset["horizontal_files"])
                pdf_jobs.append((preset["name"], preset_count, preset["inputs"], pages))

        if not pdf_jobs:
            messagebox.showinfo("Nenhuma Correspondência", "Nenhuma foto corresponde aos tamanhos selecionados.")
            return

        total_grids = sum(len(pages) for _, _, _, pages in pdf_jobs)
        if mode == "individual":
            confirm_text = (
                f"Serão criados {total_grids} arquivos PDF individuais, um para cada grade.\n"
                f"Cada tamanho ficará em sua própria pasta ({len(pdf_jobs)} pasta(s)).\n"
                f"Deseja continuar?"
            )
        else:
            confirm_text = (
                f"Será criado 1 PDF para cada preset/união selecionado ({len(pdf_jobs)} PDFs).\n"
                f"As uniões V, H ou V+H entre presets, quando marcadas, terão PDFs próprios.\n"
                f"Cada PDF ficará na pasta correspondente.\n"
                f"Total de grades: {total_grids}.\nDeseja continuar?"
            )
        if upload_to_drive and mode == "individual":
            confirm_text += (
                "\n\nTambém será criado um ZIP contendo esses PDFs individuais "
                "e ele será enviado ao Google Drive."
            )
        if not messagebox.askyesno("Confirmar Ação", confirm_text):
            return

        os.makedirs(output_root, exist_ok=True)
        original_limit = Image.MAX_IMAGE_PIXELS
        individual_pdf_paths = []
        pdf_zip_path = None
        try:
            Image.MAX_IMAGE_PIXELS = None
            if mode == "combined":
                files_created = 0
                self.progress_bar["maximum"] = len(pdf_jobs)
                self.progress_bar["value"] = 0
                self._set_app_status("Salvando PDFs separados por preset e união...")

                for preset_index, (preset_name, preset_count, inputs, pages) in enumerate(pdf_jobs, start=1):
                    # União entre presets vai direto para a pasta de destino;
                    # presets individuais continuam organizados em subpastas.
                    is_cross_preset = " Total- " in str(preset_name)
                    preset_folder = (
                        output_root if is_cross_preset
                        else os.path.join(output_root, f"{preset_name}-{preset_count} Banner")
                    )
                    os.makedirs(preset_folder, exist_ok=True)

                    composite_scenario, combined_height = self._build_combined_pdf_page(pages, inputs)
                    combined_inputs = dict(
                        inputs,
                        page_w=float(composite_scenario["output_width_cm"]),
                        page_h=float(combined_height),
                    )
                    safe_preset_name = re.sub(r"[^A-Za-z0-9._+-]+", "_", str(preset_name)).strip("._") or "Tamanho"
                    output_filename = (
                        f"{safe_preset_name}.pdf" if is_cross_preset
                        else f"{safe_preset_name}-{preset_count}-Banner - Grades reunidas.pdf"
                    )
                    file_path = os.path.join(preset_folder, output_filename)

                    with tempfile.NamedTemporaryFile(suffix=".pdf", dir=preset_folder, delete=False) as temporary:
                        temporary_path = temporary.name
                    try:
                        # Um PDF por tamanho, com uma composição vetorial contínua
                        # contendo exclusivamente as grades desse tamanho.
                        self._write_vector_pdf(
                            temporary_path,
                            None,
                            combined_inputs,
                            None,
                            pages=[(composite_scenario, [], combined_height)],
                        )
                        os.replace(temporary_path, file_path)
                    except Exception:
                        if os.path.exists(temporary_path):
                            os.unlink(temporary_path)
                        raise

                    files_created += 1
                    self.progress_bar["value"] = preset_index
                    self.summary_label.config(
                        text=f"PDF do tamanho {preset_index} de {len(pdf_jobs)} concluído."
                    )
                    self._process_export_ui_events()

                summary = (
                    f"{files_created} PDFs criados, um por tamanho. "
                    f"Cada arquivo contém apenas as grades do seu próprio tamanho.\n"
                    f"Pastas organizadas em:\n{output_root}"
                )
            else:
                files_created = 0
                total_files = total_grids
                self.progress_bar["maximum"] = total_files
                self.progress_bar["value"] = 0
                self._set_app_status("Salvando um PDF para cada grade...")
                for preset_name, preset_count, inputs, pages in pdf_jobs:
                    is_cross_preset = " Total- " in str(preset_name)
                    preset_folder = (
                        output_root if is_cross_preset
                        else os.path.join(output_root, f"{preset_name}-{preset_count} Banner")
                    )
                    os.makedirs(preset_folder, exist_ok=True)
                    safe_preset_name = re.sub(r"[^A-Za-z0-9._+-]+", "_", str(preset_name)).strip("._") or "Tamanho"
                    for grade_index, page_item in enumerate(pages, start=1):
                        pdf_page_item = page_item
                        if grade_index == len(pages):
                            pdf_page_item = self._trim_pdf_page_item_bottom(page_item, inputs)
                        output_filename = (
                            f"{safe_preset_name}.pdf"
                            if is_cross_preset and len(pages) == 1
                            else f"{safe_preset_name}-grade_{grade_index:03d}.pdf"
                        )
                        file_path = os.path.join(preset_folder, output_filename)
                        with tempfile.NamedTemporaryFile(suffix=".pdf", dir=preset_folder, delete=False) as temporary:
                            temporary_path = temporary.name
                        try:
                            self._write_vector_pdf(temporary_path, None, inputs, None, pages=[pdf_page_item])
                            os.replace(temporary_path, file_path)
                            individual_pdf_paths.append(file_path)
                        except Exception:
                            if os.path.exists(temporary_path):
                                os.unlink(temporary_path)
                            raise
                        files_created += 1
                        self.progress_bar["value"] = files_created
                        self.summary_label.config(text=f"PDF individual {files_created} de {total_files} concluído.")
                        self._process_export_ui_events()
                summary = (
                    f"{files_created} PDFs individuais salvos. Cada tamanho possui sua própria pasta:\n"
                    f"{output_root}"
                )
                if upload_to_drive:
                    # ZIP temporário com nome limpo; no PC ficam somente as pastas com PDFs.
                    zip_temp_dir = tempfile.mkdtemp(prefix="DrivePDF_")
                    pdf_zip_path = os.path.join(
                        zip_temp_dir, f"{root_name} {total_banners} Banner.zip"
                    )
                    try:
                        zip_started = time.perf_counter()
                        with zipfile.ZipFile(
                            pdf_zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=1
                        ) as archive:
                            for pdf_file in individual_pdf_paths:
                                archive.write(
                                    pdf_file,
                                    arcname=os.path.relpath(pdf_file, output_root),
                                )
                                self._process_export_ui_events()
                        self.gdrive_last_zip_elapsed = time.perf_counter() - zip_started
                        drive_link = self._upload_zip_to_google_drive(pdf_zip_path)
                        summary += (
                            "\n\nZIP enviado ao Google Drive: "
                            "(qualquer pessoa com o link pode visualizar):"
                            f"\n{drive_link}\n\nO link foi copiado para a área de transferência."
                            f"\n\nTempo de criação do ZIP: {self.gdrive_last_zip_elapsed:.1f} segundos."
                            f"\nTempo de upload ao Google Drive: {self.gdrive_last_upload_elapsed:.1f} segundos."
                            f"\n\nNo computador, os PDFs continuam organizados em pastas em:\n{output_root}"
                        )
                        self._set_app_status("ZIP enviado ao Google Drive; pastas PDF locais preservadas.")
                    except Exception as drive_error:
                        summary += (
                            "\n\nOs PDFs foram salvos normalmente no computador, mas o envio ao Google Drive falhou: "
                            + str(drive_error)
                            + f"\nArquivos locais: {output_root}"
                        )
                        self._set_app_status("PDFs salvos localmente; falha no envio ao Google Drive.")
                    finally:
                        shutil.rmtree(zip_temp_dir, ignore_errors=True)

            self.summary_label.config(text=summary)
            if not upload_to_drive:
                self._set_app_status("Exportação PDF concluída.")
            messagebox.showinfo("Sucesso", summary)
        except Exception as error:
            self.summary_label.config(text="")
            self._set_app_status("Falha ao salvar os PDFs.")
            messagebox.showerror("Erro ao salvar PDF", f"Não foi possível concluir os PDFs.\nErro: {error}")
        finally:
            Image.MAX_IMAGE_PIXELS = original_limit
            self.progress_bar["value"] = 0

    @staticmethod
    def _pdf_font_name(family):
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        import reportlab

        if family in _PDF_FONT_CACHE:
            return _PDF_FONT_CACHE[family]
        candidates = [f"{family.lower()}.ttf", f"{family}.ttf"]
        found_with_pillow = False
        for candidate in candidates:
            try:
                resolved = ImageFont.truetype(candidate, 12)
                path = getattr(resolved, "path", None)
                if path:
                    candidates.insert(0, path)
                    found_with_pillow = True
                    break
            except OSError:
                pass
        normalized = ''.join(c for c in family.casefold() if c.isalnum())
        roots = [Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts",
                 Path("/usr/share/fonts"), Path.home() / ".fonts",
                 Path("/Library/Fonts"), Path.home() / "Library/Fonts"]
        for root in ([] if found_with_pillow else roots):
            if root.is_dir():
                for path in root.rglob("*.ttf"):
                    if ''.join(c for c in path.stem.casefold() if c.isalnum()) == normalized:
                        candidates.insert(0, str(path))
                        break
        candidates.extend(["DejaVuSans.ttf", str(Path(reportlab.__file__).parent / "fonts/Vera.ttf")])
        for candidate in candidates:
            try:
                name = "GridFont_" + hashlib.sha256(str(candidate).encode()).hexdigest()[:16]
                if name not in pdfmetrics.getRegisteredFontNames():
                    pdfmetrics.registerFont(TTFont(name, candidate))
                _PDF_FONT_CACHE[family] = name
                return name
            except Exception:
                continue
        raise ValueError("Não foi possível incorporar uma fonte TrueType para o PDF.")

    def _pdf_slots(self, scenario, inputs, photos):
        """Gera slots do PDF vetorial usando limites geométricos compartilhados."""
        factor = self.CM_TO_INCH * inputs["dpi"]
        margin_cm = float(inputs.get("margin_cm", 0) or 0)
        items = self._collect_layout_items(scenario, photos, margin_cm)
        self._auto_close_nearby_photo_gaps(items)
        for item in items:
            photo = item["photo"]
            pw = max(1, int(round(item["photo_w_cm"] * factor)))
            ph = max(1, int(round(item["photo_h_cm"] * factor)))
            # Mantém largura/altura em ponto flutuante para que a borda direita
            # de uma célula seja exatamente a borda esquerda da próxima.
            sw = max(1.0, float(item["slot_w_cm"] * factor))
            sh = max(1.0, float(item["slot_h_cm"] * factor))
            edit = self._photo_edit_for(photo)
            yield (photo, float(item["x_cm"] * factor), float(item["y_cm"] * factor),
                   pw, ph, sw, sh, item["rotated"], float(margin_cm * factor),
                   float(edit["dx_cm"] * factor), float(edit["dy_cm"] * factor), edit["angle"])

    def _write_vector_pdf(self, file_path, scenario, inputs, photos, pages=None, progress=None):
        import math
        from reportlab.pdfgen import canvas
        from reportlab import rl_config
        rl_config.useA85 = 0
        scale = 72.0 / inputs['dpi']
        factor = self.CM_TO_INCH * inputs['dpi']
        # Arredonda para cima para não cortar a borda externa da grade no limite do PDF.
        default_size = (math.ceil(inputs['page_w'] * factor) * scale,
                        math.ceil(inputs['page_h'] * factor) * scale)
        pdf = canvas.Canvas(str(file_path), pagesize=default_size, pageCompression=1)
        pdf.setTitle("Grades de Fotos")
        document_pages = pages if pages is not None else [(scenario, photos, inputs['page_h'])]
        font_name = self._pdf_font_name(inputs['font_family']) if inputs.get('text_enabled') else None
        # Limita o paralelismo para evitar picos de RAM em exportações grandes.
        workers = max(1, min(2, (os.cpu_count() or 2)))
        with ThreadPoolExecutor(max_workers=workers) as executor:
            for index, page_item in enumerate(document_pages, 1):
                if len(page_item) == 3:
                    page_scenario, page_photos, page_h_cm = page_item
                else:
                    page_scenario, page_photos = page_item
                    page_h_cm = inputs['page_h']
                page_width_cm = page_scenario.get("output_width_cm", inputs["page_w"])
                page_inputs = dict(inputs, page_w=page_width_cm, page_h=page_h_cm)
                page_h_cm = self._required_page_height_cm(page_scenario, page_photos, page_inputs, page_h_cm)
                page_inputs["page_h"] = page_h_cm
                pdf.setPageSize((math.ceil(page_width_cm * factor) * scale,
                                 math.ceil(page_h_cm * factor) * scale))
                self._draw_vector_pdf_page(pdf, page_scenario, page_inputs, page_photos, font_name, executor)
                pdf.showPage()
                if progress:
                    progress(index, len(document_pages))
        pdf.save()

    def _draw_vector_pdf_page(self, pdf, scenario, inputs, photos, font_name=None, executor=None):
        from reportlab.lib.utils import ImageReader
        from reportlab.lib.colors import Color
        from reportlab.pdfbase import pdfmetrics
        from PIL import ImageColor

        scale = 72.0 / inputs['dpi']
        factor = self.CM_TO_INCH * inputs['dpi']
        page_w = int(inputs['page_w'] * factor) * scale
        page_h = int(inputs['page_h'] * factor) * scale
        if scenario.get("type") == "stacked_pdf_grids":
            points_per_cm = 72.0 / 2.54
            for child in scenario.get("children", []):
                child_scenario = child["scenario"]
                child_photos = child["photos"]
                child_width = float(child["width_cm"])
                child_height = float(child["height_cm"])
                offset_y = float(child["offset_y_cm"])
                child_inputs = dict(child.get("inputs", inputs), page_w=child_width, page_h=child_height)
                # Centraliza as grades por padrão; uniões entre presets podem
                # fornecer um deslocamento horizontal próprio.
                offset_x = float(child.get(
                    "offset_x_cm", (float(inputs["page_w"]) - child_width) / 2.0
                ))
                pdf.saveState()
                pdf.translate(
                    offset_x * points_per_cm,
                    (float(inputs["page_h"]) - (offset_y + child_height)) * points_per_cm,
                )
                self._draw_vector_pdf_page(
                    pdf, child_scenario, child_inputs, child_photos, font_name, executor
                )
                pdf.restoreState()
            return

        if scenario.get("type") == "joined_vh":
            config = scenario["config"]
            base_page_w = config["base_page_w_cm"]
            v_count = config["v_count"]
            children = (
                (config["v_scenario"], photos[:v_count], config["v_height_cm"], config["v_offset_cm"]),
                (config["h_scenario"], photos[v_count:], config["h_height_cm"], config["h_offset_cm"]),
            )
            points_per_cm = 72.0 / 2.54
            for child_scenario, child_photos, child_h_cm, offset_cm in children:
                child_inputs = dict(inputs, page_w=base_page_w, page_h=max(0.1, child_h_cm))
                pdf.saveState()
                pdf.translate(
                    offset_cm[0] * points_per_cm,
                    (inputs["page_h"] - (offset_cm[1] + child_h_cm)) * points_per_cm,
                )
                self._draw_vector_pdf_page(pdf, child_scenario, child_inputs, child_photos, font_name, executor)
                pdf.restoreState()
            return

        slots = list(self._pdf_slots(scenario, inputs, photos))
        # Consome os JPEGs sob demanda: não mantém todas as imagens da página
        # simultaneamente na memória, o que causava picos em grades grandes.
        if executor is not None:
            jpeg_results = executor.map(
                lambda s: self._pdf_photo_jpeg(s[0]['filepath'], s[3], s[4], s[7]),
                slots,
                buffersize=2,
            )
        else:
            jpeg_results = (
                self._pdf_photo_jpeg(s[0]['filepath'], s[3], s[4], s[7])
                for s in slots
            )
        for slot_index, ((photo, x, y, pw, ph, sw, sh, rotated, margin, dx, dy, extra_angle), jpeg) in enumerate(zip(slots, jpeg_results), start=1):
            if slot_index % 12 == 1:
                self._process_export_ui_events()
            pdf.saveState()
            center_x = (x + sw / 2 + dx) * scale
            center_y = page_h - (y + sh / 2 + dy) * scale
            pdf.translate(center_x, center_y)
            if extra_angle:
                pdf.rotate(extra_angle)
            pdf.translate(-sw / 2 * scale, -sh / 2 * scale)
            clip = pdf.beginPath()
            clip.rect(scale, scale, (sw - 2) * scale, (sh - 2) * scale)
            pdf.clipPath(clip, stroke=0, fill=0)
            px = 1 + (sw - 2 - pw) // 2
            py = 1 + (sh - 2 - ph) // 2
            pdf.drawImage(ImageReader(jpeg),
                          px * scale, (sh - py - ph) * scale,
                          width=pw * scale, height=ph * scale)
            if font_name:
                parts = []
                if inputs.get('show_path', True):
                    parts.append(' / '.join(os.path.normpath(photo['folder']).split(os.sep)[-inputs.get('path_depth', 3):]))
                if inputs.get('show_count', True):
                    parts.append(f"{photo['folder_photo_count']} fotos")
                if inputs.get('show_index', True):
                    parts.append(f"Foto-{photo['folder_photo_index']:02d}")
                if inputs.get('show_filename', True):
                    parts.append(photo['filename_no_ext'])
                text = ' / '.join(parts)
                on_photo = inputs.get('text_position') == 'Na Foto'
                tw, th = (pw, ph) if on_photo else (sw - 2, sh - 2)
                ox, oy = (px, sh - py - ph) if on_photo else (1, 1)
                pdf.saveState()
                pdf.translate(ox * scale, oy * scale)
                if rotated and inputs.get('rotate_text', True):
                    pdf.translate(tw * scale, 0)
                    pdf.rotate(90)
                    tw, th = th, tw
                inset_x = 0.03
                inset_y = 0.005
                size = inputs['font_size'] * scale
                width = pdfmetrics.stringWidth(text, font_name, size)
                available = tw * scale * (1 - 2 * inset_x)
                if width > available and width > 0:
                    size *= available / width
                pdf.setFont(font_name, size)
                r, g, b = ImageColor.getrgb(inputs.get('text_color', 'black'))[:3]
                pdf.setFillColor(Color(r / 255, g / 255, b / 255))
                top = th * scale * (1 - inset_y)
                baseline = top - pdfmetrics.getAscent(font_name) * size / 1000
                align = inputs.get('text_align', 'Esquerda')
                if align == 'Esquerda':
                    pdf.drawString(tw * scale * inset_x, baseline, text)
                elif align == 'Direita':
                    pdf.drawRightString(tw * scale * (1 - inset_x), baseline, text)
                else:
                    pdf.drawCentredString(tw * scale / 2, baseline, text)
                pdf.restoreState()
            pdf.restoreState()
            pdf.saveState()
            pdf.translate(center_x, center_y)
            if extra_angle:
                pdf.rotate(extra_angle)
            pdf.translate(-sw / 2 * scale, -sh / 2 * scale)
            pdf.setStrokeColorRGB(0, 0, 0)
            pdf.setLineWidth(scale)
            # A linha fica exatamente no limite geométrico da célula. Duas
            # células vizinhas reutilizam a mesma coordenada, formando um só traço.
            pdf.rect(0, 0, sw * scale, sh * scale, fill=0, stroke=1)
            # As linhas vermelhas de margem são guias exclusivas do wireframe.
            # Não as desenhamos no PDF final; a margem física continua sendo
            # respeitada no posicionamento e no espaço reservado às fotos.
            pdf.restoreState()

    @staticmethod
    def _pdf_photo_jpeg(filepath, pw, ph, rotated):
        target = (ph, pw) if rotated else (pw, ph)
        with Image.open(filepath) as source:
            try:
                source.draft('RGB', target)
            except Exception:
                pass
            image = source.convert('RGB').resize(target, Image.Resampling.LANCZOS)
        if rotated:
            image = image.rotate(90, expand=True)
        buffer = io.BytesIO()
        image.save(buffer, 'JPEG', quality=95)
        buffer.seek(0)
        return buffer

    def _check_memory_usage(self, page_w, page_h, dpi):
        return True

    def _get_user_inputs(self):
        try:
            inputs = {
                "page_w": float(self.page_width_var.get()),
                "page_h": float(self.page_height_var.get()),
                "dpi": int(self.dpi_var.get()),
                "margin_cm": float(self.margin_var.get()),
                "photo_w_v": float(self.photo_width_var.get()),
                "photo_h_v": float(self.photo_height_var.get()),
                "text_enabled": self.text_enabled_var.get(),
                "font_size": int(self.font_size_var.get()),
                "path_depth": int(self.path_depth_var.get()),
                "text_position": "Na Margem",
                "rotate_text": True,
                "text_align": self.text_align_var.get(),
                "show_path": self.show_path_var.get(),
                "show_count": self.show_count_var.get(),
                "show_index": self.show_index_var.get(),
                "show_filename": self.show_filename_var.get(),
                "text_color": self.text_color_var.get(),
                "font_family": self.font_family_var.get(),
            }
            if self.photo_width_h_var.get() and self.photo_height_h_var.get():
                inputs["photo_w_h"] = float(self.photo_width_h_var.get())
                inputs["photo_h_h"] = float(self.photo_height_h_var.get())
            else:
                inputs["photo_w_h"] = None
                inputs["photo_h_h"] = None

            size_key = self._get_active_size_key()
            inputs["last_page_h_v"] = self._get_saved_last_height(size_key, "V")
            inputs["last_page_h_h"] = self._get_saved_last_height(size_key, "H")
            inputs["merge_v"] = self._get_saved_merge_flag(size_key, "V")
            inputs["merge_h"] = self._get_saved_merge_flag(size_key, "H")
            inputs["merge_vh"] = self._get_saved_merge_vh_flag(size_key)
            return inputs
        except ValueError:
            messagebox.showerror("Erro de Input", "Por favor, verifique se todos os campos numéricos estão preenchidos corretamente.")
            return None

    def _update_remaining_info(self):
        """Calcula e exibe quantas fotos sobram para a última grade de V e H no tamanho selecionado."""
        ctx, v_files, h_files = self._get_preview_context()
        if not ctx:
            self.remaining_info_label.config(text="")
            return

        page_w, page_h = ctx["page_w"], ctx["page_h"]
        parts = []
        if v_files:
            batches_v = self._plan_grid_batches(
                v_files, page_w, page_h, ctx["photo_w_v"], ctx["photo_h_v"],
                custom_last_h=ctx.get("last_page_h_v"), merge_enabled=ctx.get("merge_v", False)
            )
            if batches_v:
                last_scen_v, last_chunk_v, _ = batches_v[-1]
                parts.append(f"V: {len(last_chunk_v)}/{last_scen_v['totalPhotos']} fotos na última ({len(batches_v)}g)")

        if h_files and ctx.get("photo_w_h") and ctx.get("photo_h_h"):
            batches_h = self._plan_grid_batches(
                h_files, page_w, page_h, ctx["photo_w_h"], ctx["photo_h_h"],
                custom_last_h=ctx.get("last_page_h_h"), merge_enabled=ctx.get("merge_h", False)
            )
            if batches_h:
                last_scen_h, last_chunk_h, _ = batches_h[-1]
                parts.append(f"H: {len(last_chunk_h)}/{last_scen_h['totalPhotos']} fotos na última ({len(batches_h)}g)")

        if ctx.get("merge_vh") and v_files and h_files:
            parts.append("V+H: últimas grades serão reunidas")
        size_tag = f"[{self.preview_size_var.get()}] " if self.preview_size_var.get() else ""
        self.remaining_info_label.config(text=(size_tag + "  |  ".join(parts)) if parts else "")

    def _get_target_grid_data(self, inputs, orientation, target):
        """Retorna (cenário, fotos, altura, índice, total, inputs) para o alvo escolhido."""
        ctx_inputs, v_files, h_files = self._get_preview_context(inputs)
        if ctx_inputs.get("merge_vh") and target == "last" and v_files and h_files and ctx_inputs.get("photo_w_h") and ctx_inputs.get("photo_h_h"):
            batches_v = self._plan_grid_batches(
                v_files, ctx_inputs["page_w"], ctx_inputs["page_h"],
                ctx_inputs["photo_w_v"], ctx_inputs["photo_h_v"],
                custom_last_h=ctx_inputs.get("last_page_h_v"), merge_enabled=ctx_inputs.get("merge_v", False)
            )
            batches_h = self._plan_grid_batches(
                h_files, ctx_inputs["page_w"], ctx_inputs["page_h"],
                ctx_inputs["photo_w_h"], ctx_inputs["photo_h_h"],
                custom_last_h=ctx_inputs.get("last_page_h_h"), merge_enabled=ctx_inputs.get("merge_h", False)
            )
            combined = self._combine_last_vh_batches(batches_v, batches_h, ctx_inputs)
            if combined and combined[-1][0].get("type") == "joined_vh":
                scenario, photo_slice, eff_h = combined[-1]
                return scenario, photo_slice, eff_h, len(combined), len(combined), ctx_inputs

        is_vert = (orientation == "V")

        if is_vert:
            files = v_files
            pw, ph = ctx_inputs["photo_w_v"], ctx_inputs["photo_h_v"]
            custom_last_h = ctx_inputs.get("last_page_h_v")
            merge_enabled = ctx_inputs.get("merge_v", False)
        else:
            files = h_files
            pw, ph = ctx_inputs["photo_w_h"], ctx_inputs["photo_h_h"]
            custom_last_h = ctx_inputs.get("last_page_h_h")
            merge_enabled = ctx_inputs.get("merge_h", False)

        batches = self._plan_grid_batches(
            files, ctx_inputs["page_w"], ctx_inputs["page_h"], pw, ph,
            custom_last_h=custom_last_h, merge_enabled=merge_enabled
        )
        if not batches:
            return None

        total_grids = len(batches)
        if target == "first" or total_grids == 1:
            scen, photo_slice, eff_h = batches[0]
            return scen, photo_slice, eff_h, 1, total_grids, ctx_inputs
        else:
            scen, photo_slice, eff_h = batches[-1]
            return scen, photo_slice, eff_h, total_grids, total_grids, ctx_inputs

    def generate_grid(self):
        """Ativa a grade escolhida no editor vetorial leve (sem renderizar fotografias)."""
        inputs = self._get_user_inputs()
        if not inputs:
            return
        if not self.vertical_files and not self.horizontal_files:
            messagebox.showwarning("Sem Fotos", "Por favor, selecione uma pasta com imagens primeiro.")
            return

        orientation = self.preview_orientation_var.get()
        target = self.preview_grade_target_var.get()
        data = self._get_target_grid_data(inputs, orientation, target)
        if not data:
            messagebox.showinfo("Resultado", "Nenhuma foto coube na página com as dimensões fornecidas.")
            return

        scenario, photo_slice, page_h, grade_idx, total_grids, ctx_inputs = data
        if scenario.get("totalPhotos", 0) <= 0 or not photo_slice:
            messagebox.showinfo("Resultado", "Não há fotos nesta grade.")
            return

        if scenario.get("type") == "joined_vh":
            page_w = scenario.get("output_width_cm", ctx_inputs["page_w"])
        else:
            page_w = ctx_inputs["page_w"]
        render_inputs = dict(ctx_inputs, page_w=page_w, page_h=page_h)
        self._wireframe_context = (scenario, list(photo_slice), render_inputs, page_h)
        self.final_image_high_res = None
        self.final_image_preview = None
        self.final_image_dpi = render_inputs.get("dpi", 150)
        self._set_preview_export_state(True)
        self._draw_wireframe_layout(scenario, photo_slice, render_inputs, page_w, page_h)

        size_filter = self.preview_size_var.get()
        size_prefix = f"[{size_filter}] " if size_filter and size_filter != "Todos" else ""
        orient_label = "Verticais + Horizontais" if scenario.get("type") == "joined_vh" else ("Verticais" if orientation == "V" else "Horizontais")
        grade_label = (f"Últimas grades unidas ({grade_idx}/{total_grids})" if scenario.get("type") == "joined_vh"
                       else ("1ª Grade" if target == "first" else f"Última Grade ({grade_idx}/{total_grids})"))
        self.preview_status_label.config(text=f"{size_prefix}{orient_label} • {grade_label} • Edição pelo wireframe")
        self.summary_label.config(
            text=f"Exibindo: {size_prefix}{grade_label} ({orient_label}) • Dimensão: {page_w:g} x {page_h:g} cm\n"
                 f"Fotos na grade: {len(photo_slice)} | Clique para selecionar, arraste para mover e use Girar foto 90°."
        )
        self._set_app_status("Wireframe pronto: clique, arraste e gire fotos individualmente.")

    def _calculate_best_layout(self, page_w, page_h, photo_w, photo_h):
        try:
            margin_cm = float(self.margin_var.get()) if self.margin_var.get() else 0
        except (ValueError, tk.TclError):
            margin_cm = 0
        
        v_photo_w_total = photo_w
        v_photo_h_total = photo_h + (2 * margin_cm)

        l_photo_w_total = photo_h + (2 * margin_cm)
        l_photo_h_total = photo_w

        scenarios = []
        p_cols, p_rows = int(page_w / v_photo_w_total), int(page_h / v_photo_h_total)
        scenarios.append({'type': 'grid', 'totalPhotos': p_cols * p_rows, 'label': 'Retrato Uniforme', 'description': f'{p_cols}x{p_rows} linhas', 'config': {'cols': p_cols, 'rows': p_rows, 'photoW': photo_w, 'photoH': photo_h, 'rotated': False}})
        l_cols, l_rows = int(page_w / l_photo_w_total), int(page_h / l_photo_h_total)
        scenarios.append({'type': 'grid', 'totalPhotos': l_cols * l_rows, 'label': 'Paisagem Uniforme', 'description': f'{l_cols}x{l_rows} linhas', 'config': {'cols': l_cols, 'rows': l_rows, 'photoW': photo_h, 'photoH': photo_w, 'rotated': True}})
        
        try:
            if self.photo_width_h_var.get() and self.photo_height_h_var.get():
                float(self.photo_width_h_var.get())
                float(self.photo_height_h_var.get()) 
        except (ValueError, tk.TclError):
            pass

        if page_w >= v_photo_w_total:
            v_rows = int(page_h / v_photo_h_total)
            rem_w = page_w - v_photo_w_total
            h_cols, h_rows = (int(rem_w / l_photo_w_total), int(page_h / l_photo_h_total)) if rem_w > 0 else (0, 0)
            scenarios.append({'type': 'mixed_vh', 'totalPhotos': v_rows + (h_cols * h_rows), 'label': 'Misto (V+H)', 'description': f'1 col V ({v_rows}) + grelha H ({h_cols}x{h_rows})', 'config': {'v_col_rows': v_rows, 'v_photoW': photo_w, 'v_photoH': photo_h, 'h_grid_cols': h_cols, 'h_grid_rows': h_rows, 'h_photoW': photo_h, 'h_photoH': photo_w}})
        
        return max(scenarios, key=lambda s: s['totalPhotos'])

    @staticmethod
    def _crop_grid_whitespace(grid_image, threshold=8, all_sides=False):
        """Remove sobras brancas; all_sides=True recorta os quatro lados."""
        if grid_image is None or grid_image.width <= 1 or grid_image.height <= 1:
            return grid_image

        rgb = grid_image.convert("RGB")
        diff = ImageChops.difference(rgb, Image.new("RGB", rgb.size, "white"))
        mask = diff.convert("L").point(lambda value: 255 if value > threshold else 0)
        bbox = mask.getbbox()
        if not bbox:
            return grid_image
        left, top, right, bottom = bbox
        if all_sides:
            return grid_image.crop((left, top, right, bottom))
        # Comportamento original preservado para todas as outras grades.
        bottom = max(1, min(grid_image.height, bottom))
        if bottom < grid_image.height:
            return grid_image.crop((0, 0, grid_image.width, bottom))
        return grid_image

    def _photo_edit_for(self, photo_info):
        """Retorna os ajustes persistidos da foto, sem modificar o dicionário original."""
        key = os.path.normcase(os.path.abspath(photo_info.get("filepath", "")))
        edit = self._photo_layout_edits.get(key, {})
        return {
            "dx_cm": float(edit.get("dx_cm", 0.0)),
            "dy_cm": float(edit.get("dy_cm", 0.0)),
            "angle": int(edit.get("angle", 0)) % 360,
        }

    def _set_photo_edit(self, photo_info, **changes):
        key = os.path.normcase(os.path.abspath(photo_info.get("filepath", "")))
        current = dict(self._photo_layout_edits.get(key, {}))
        current.update(changes)
        current["angle"] = int(current.get("angle", 0)) % 360
        self._photo_layout_edits[key] = current

    def _collect_layout_items(self, scenario, photo_files, margin_cm, base_x=0.0, base_y=0.0):
        """Converte qualquer cenário (simples, misto ou unido) em células individuais."""
        config = scenario.get("config", {})
        items = []

        def add_section(files, cols, rows, photo_w, photo_h, rotated, offset_x, offset_y):
            if cols <= 0 or rows <= 0 or not files:
                return
            slot_w = float(photo_w) + (2 * margin_cm if rotated else 0)
            slot_h = float(photo_h) + (0 if rotated else 2 * margin_cm)
            for idx, photo in enumerate(files[:cols * rows]):
                row, col = divmod(idx, cols)
                items.append({
                    "photo": photo,
                    "x_cm": base_x + offset_x + col * slot_w,
                    "y_cm": base_y + offset_y + row * slot_h,
                    "slot_w_cm": slot_w,
                    "slot_h_cm": slot_h,
                    "photo_w_cm": float(photo_w),
                    "photo_h_cm": float(photo_h),
                    "rotated": bool(rotated),
                    "margin_cm": margin_cm,
                })

        kind = scenario.get("type")
        if kind == "stacked_pdf_grids":
            total_height = float(scenario.get("output_height_cm", 0))
            page_width = float(scenario.get("output_width_cm", 0))
            for child in scenario.get("children", []):
                child_scenario = child["scenario"]
                child_photos = child["photos"]
                child_width = float(child["width_cm"])
                child_height = float(child["height_cm"])
                offset_y = float(child["offset_y_cm"])
                offset_x = float(child.get(
                    "offset_x_cm", (page_width - child_width) / 2.0
                ))
                # Em coordenadas do Canvas/Pillow, offset_y é medido do topo.
                child_top = offset_y
                items.extend(self._collect_layout_items(
                    child_scenario,
                    child_photos,
                    margin_cm,
                    base_x + offset_x,
                    base_y + child_top,
                ))
        elif kind == "joined_vh":
            v_count = int(config.get("v_count", 0))
            v_offset = config.get("v_offset_cm", (0, 0))
            h_offset = config.get("h_offset_cm", (0, 0))
            items.extend(self._collect_layout_items(
                config["v_scenario"], photo_files[:v_count], margin_cm,
                base_x + float(v_offset[0]), base_y + float(v_offset[1])
            ))
            items.extend(self._collect_layout_items(
                config["h_scenario"], photo_files[v_count:], margin_cm,
                base_x + float(h_offset[0]), base_y + float(h_offset[1])
            ))
        elif kind == "grid":
            add_section(photo_files, int(config.get("cols", 0)), int(config.get("rows", 0)),
                        config["photoW"], config["photoH"], config.get("rotated", False), 0, 0)
        elif kind == "mixed_vh":
            v_count = min(len(photo_files), int(config.get("v_col_rows", 0)))
            add_section(photo_files[:v_count], 1, int(config.get("v_col_rows", 0)),
                        config["v_photoW"], config["v_photoH"], False, 0, 0)
            add_section(photo_files[v_count:], int(config.get("h_grid_cols", 0)), int(config.get("h_grid_rows", 0)),
                        config["h_photoW"], config["h_photoH"], True, float(config["v_photoW"]), 0)
        elif kind == "mixed_hv":
            first_rows = int(config.get("h_grid_rows", config.get("h_col_rows", 0)))
            first_count = min(len(photo_files), first_rows)
            add_section(photo_files[:first_count], 1, first_rows,
                        config["h_photoW"], config["h_photoH"], True, 0, 0)
            add_section(photo_files[first_count:], int(config.get("v_grid_cols", 0)), int(config.get("v_col_rows", config.get("v_grid_rows", 0))),
                        config["v_photoW"], config["v_photoH"], False, float(config["h_photoW"]), 0)
        return items

    def _required_page_height_cm(self, scenario, photo_files, inputs, base_page_h):
        """Aumenta apenas a altura necessária para acomodar fotos movidas para baixo."""
        margin_cm = float(inputs.get("margin_cm", 0) or 0)
        required_bottom = float(base_page_h)
        for item in self._collect_layout_items(scenario, photo_files, margin_cm):
            edit = self._photo_edit_for(item["photo"])
            visual_w, visual_h = self._rotated_slot_dimensions(item, edit["angle"])
            center_y = item["y_cm"] + item["slot_h_cm"] / 2 + edit["dy_cm"]
            required_bottom = max(required_bottom, center_y + visual_h / 2)
        if required_bottom > float(base_page_h) + 0.0001:
            return required_bottom + 0.05  # pequena folga inferior para a borda da célula
        return float(base_page_h)

    @staticmethod
    def _rotated_slot_dimensions(item, angle):
        if int(angle) % 180:
            return item["slot_h_cm"], item["slot_w_cm"]
        return item["slot_w_cm"], item["slot_h_cm"]

    def _draw_wireframe_top_marker(self, canvas, x0, y0, x1, y1, total_rotation):
        """Marca com uma seta azul o lado correspondente ao topo original da foto."""
        width = max(1.0, x1 - x0)
        height = max(1.0, y1 - y0)
        size = max(3.0, min(7.0, min(width, height) * 0.18))
        rotation = int(total_rotation) % 360
        mid_x = (x0 + x1) / 2
        mid_y = (y0 + y1) / 2

        # A seta aponta para fora da célula, indicando a borda que corresponde
        # ao topo da imagem original depois das rotações aplicadas.
        if rotation == 0:       # topo
            points = (mid_x, y0 + 1, mid_x - size, y0 + 2 * size + 1,
                      mid_x + size, y0 + 2 * size + 1)
            label_pos = (mid_x, y0 + 2 * size + 7)
        elif rotation == 90:    # esquerda
            points = (x0 + 1, mid_y, x0 + 2 * size + 1, mid_y - size,
                      x0 + 2 * size + 1, mid_y + size)
            label_pos = (x0 + 2 * size + 7, mid_y)
        elif rotation == 180:  # fundo
            points = (mid_x, y1 - 1, mid_x - size, y1 - 2 * size - 1,
                      mid_x + size, y1 - 2 * size - 1)
            label_pos = (mid_x, y1 - 2 * size - 7)
        else:                   # direita
            points = (x1 - 1, mid_y, x1 - 2 * size - 1, mid_y - size,
                      x1 - 2 * size - 1, mid_y + size)
            label_pos = (x1 - 2 * size - 7, mid_y)

        marker_color = self.root.style.colors.get("info")
        canvas.create_polygon(
            *points, fill=marker_color, outline=marker_color, width=1
        )
        # Em células maiores, a letra T reforça o significado do marcador.
        if width >= 28 and height >= 28:
            canvas.create_text(
                *label_pos, text="T", fill=marker_color,
                font=("Segoe UI", 8, "bold")
            )

    @staticmethod
    def _draw_wireframe_edges_once(
        canvas, segments, selected_color, coord_tolerance=2.0, join_tolerance=2.0
    ):
        """Une arestas que se tocam e rasteriza cada borda compartilhada como um único traço."""
        for orientation in ("h", "v"):
            # Arredondar todos os pontos para pixels inteiros evita frestas subpixel
            # causadas por coordenadas fracionárias entre células vizinhas.
            axis_segments = [
                (seg[0], round(seg[1]), round(min(seg[2], seg[3])),
                 round(max(seg[2], seg[3])), seg[4])
                for seg in segments if seg[0] == orientation
            ]
            axis_segments.sort(key=lambda seg: seg[1])
            clusters = []

            for segment in axis_segments:
                _, fixed, start_px, end_px, color = segment
                if not clusters or abs(fixed - clusters[-1][0]) > coord_tolerance:
                    clusters.append([float(fixed), [segment]])
                else:
                    clusters[-1][1].append(segment)
                    # Mantém a coordenada inteira mais comum/central do conjunto.
                    values = [item[1] for item in clusters[-1][1]]
                    clusters[-1][0] = round(sum(values) / len(values))

            for fixed, cluster_segments in clusters:
                intervals = sorted(
                    (seg[2], seg[3], seg[4]) for seg in cluster_segments
                )
                if not intervals:
                    continue

                start, end, color = intervals[0]
                for next_start, next_end, next_color in intervals[1:]:
                    # Intervalos separados por até 2 px são tratados como uma
                    # única borda, eliminando o filete branco entre blocos.
                    if next_start <= end + join_tolerance:
                        end = max(end, next_end)
                        if next_color == selected_color:
                            color = next_color
                    else:
                        if orientation == "h":
                            canvas.create_line(start, fixed, end, fixed, fill=color, width=1)
                        else:
                            canvas.create_line(fixed, start, fixed, end, fill=color, width=1)
                        start, end, color = next_start, next_end, next_color

                if orientation == "h":
                    canvas.create_line(start, fixed, end, fixed, fill=color, width=1)
                else:
                    canvas.create_line(fixed, start, fixed, end, fill=color, width=1)

    def _auto_close_nearby_photo_gaps(self, items):
        """Fecha automaticamente pequenos vãos entre células vizinhas.

        A correção é gravada nos deslocamentos individuais, então o wireframe
        e a exportação permanecem com a mesma geometria. Fotos que estão longe
        umas das outras não são reposicionadas.
        """
        if len(items) < 2:
            return
        # Em grades grandes, o encaixe é feito diretamente durante o arraste.
        # Evita comparar centenas de milhares de pares em cada zoom/redesenho.
        if len(items) > 120:
            return

        selected_key = self._selected_photo_path

        def get_box(item):
            edit = self._photo_edit_for(item["photo"])
            width, height = self._rotated_slot_dimensions(item, edit["angle"])
            cx = item["x_cm"] + item["slot_w_cm"] / 2 + edit["dx_cm"]
            cy = item["y_cm"] + item["slot_h_cm"] / 2 + edit["dy_cm"]
            return {
                "x0": cx - width / 2, "y0": cy - height / 2,
                "x1": cx + width / 2, "y1": cy + height / 2,
                "w": width, "h": height,
            }

        def move(item, axis, amount):
            edit = self._photo_edit_for(item["photo"])
            if axis == "x":
                self._set_photo_edit(item["photo"], dx_cm=edit["dx_cm"] + amount)
            else:
                self._set_photo_edit(item["photo"], dy_cm=edit["dy_cm"] + amount)

        # Duas passagens resolvem primeiro os vãos horizontais e depois os
        # verticais. Repetir permite fechar pequenas diferenças acumuladas.
        for _pass in range(2):
            changed = True
            rounds = 0
            while changed and rounds < len(items):
                changed = False
                rounds += 1
                for i, first in enumerate(items):
                    for second in items[i + 1:]:
                        a, b = get_box(first), get_box(second)
                        first_key = os.path.normcase(os.path.abspath(first["photo"].get("filepath", "")))
                        second_key = os.path.normcase(os.path.abspath(second["photo"].get("filepath", "")))

                        # Vizinhos lado a lado: exige sobreposição vertical suficiente.
                        if a["x0"] <= b["x0"]:
                            left_item, right_item, left_box, right_box = first, second, a, b
                            left_key, right_key = first_key, second_key
                        else:
                            left_item, right_item, left_box, right_box = second, first, b, a
                            left_key, right_key = second_key, first_key
                        horizontal_gap = right_box["x0"] - left_box["x1"]
                        vertical_overlap = min(left_box["y1"], right_box["y1"]) - max(left_box["y0"], right_box["y0"])
                        min_height = min(left_box["h"], right_box["h"])
                        horizontal_tolerance = min(3.0, max(0.35, min(left_box["w"], right_box["w"]) * 0.05))
                        if (0.02 < horizontal_gap <= horizontal_tolerance and
                                vertical_overlap >= min_height * 0.40):
                            # Prioriza a foto selecionada; sem seleção, aproxima
                            # a foto que está à direita, mantendo o tamanho dela.
                            if left_key == selected_key:
                                move(left_item, "x", horizontal_gap)
                            else:
                                move(right_item, "x", -horizontal_gap)
                            changed = True
                            break

                        # Vizinhos um acima do outro: exige sobreposição horizontal.
                        if a["y0"] <= b["y0"]:
                            top_item, bottom_item, top_box, bottom_box = first, second, a, b
                            top_key, bottom_key = first_key, second_key
                        else:
                            top_item, bottom_item, top_box, bottom_box = second, first, b, a
                            top_key, bottom_key = second_key, first_key
                        vertical_gap = bottom_box["y0"] - top_box["y1"]
                        horizontal_overlap = min(top_box["x1"], bottom_box["x1"]) - max(top_box["x0"], bottom_box["x0"])
                        min_width = min(top_box["w"], bottom_box["w"])
                        vertical_tolerance = min(3.0, max(0.35, min(top_box["h"], bottom_box["h"]) * 0.05))
                        if (0.02 < vertical_gap <= vertical_tolerance and
                                horizontal_overlap >= min_width * 0.40):
                            if top_key == selected_key:
                                move(top_item, "y", vertical_gap)
                            else:
                                move(bottom_item, "y", -vertical_gap)
                            changed = True
                            break
                    if changed:
                        break

    def _draw_wireframe_layout(self, scenario, photo_files, inputs, page_w_cm, page_h_cm):
        """Desenha só o wireframe; as bordas coincidentes são unificadas em um único traço."""
        canvas = self.canvas
        canvas.delete("all")
        # Quando o Direct2D está disponível, ele desenha a cena inteira.
        # O Tk fica apenas com a área de interação e as barras de rolagem.
        use_direct2d = not self._d2d_disabled
        canvas_w, canvas_h = canvas.winfo_width(), canvas.winfo_height()
        if canvas_w <= 1 or canvas_h <= 1 or page_w_cm <= 0 or page_h_cm <= 0:
            return

        margin_cm = float(inputs.get("margin_cm", 0) or 0)
        items = self._collect_layout_items(scenario, photo_files, margin_cm)
        # Se duas fotos foram deixadas muito próximas, fecha o pequeno vão
        # gravando o encaixe no deslocamento individual antes de desenhar.
        self._auto_close_nearby_photo_gaps(items)
        required_h = self._required_page_height_cm(scenario, photo_files, inputs, page_h_cm)
        if required_h > page_h_cm + 0.0001:
            page_h_cm = required_h
            inputs = dict(inputs, page_h=page_h_cm)
            self._wireframe_context = (scenario, list(photo_files), inputs, page_h_cm)

        # Depois que a página cresce, conserva a escala e a origem originais. A
        # barra vertical permite visualizar a extensão sem encolher as fotos.
        view = self._wireframe_expanded_view
        if view is None and self._wireframe_drag_data:
            view = self._wireframe_drag_data
        if view and view.get("scale"):
            scale = max(0.01, float(view["scale"]))
            origin_x = float(view["origin_x"])
            origin_y = float(view["origin_y"])
        else:
            fit_scale = min((canvas_w - 28) / page_w_cm, (canvas_h - 50) / page_h_cm)
            scale = max(0.01, fit_scale * self._wireframe_zoom)
            page_w_px_for_center = page_w_cm * scale
            page_h_px_for_center = page_h_cm * scale
            origin_x = (canvas_w - page_w_px_for_center) / 2
            origin_y = (canvas_h - page_h_px_for_center) / 2 + 8

        page_w_px, page_h_px = page_w_cm * scale, page_h_cm * scale
        self._wireframe_scale = scale
        self._wireframe_origin = (origin_x, origin_y)
        self._wireframe_items = []
        wireframe_edges = [
            ("h", origin_y, origin_x, origin_x + page_w_px, "#000000"),
            ("h", origin_y + page_h_px, origin_x, origin_x + page_w_px, "#000000"),
            ("v", origin_x, origin_y, origin_y + page_h_px, "#000000"),
            ("v", origin_x + page_w_px, origin_y, origin_y + page_h_px, "#000000"),
        ]

        # Fundo branco da página sem contorno próprio: a borda externa também
        # passa pelo unificador, evitando duas molduras sobrepostas.
        title = "Últimas grades unidas: V + H" if scenario.get("type") == "joined_vh" else scenario.get("label", "Grade final")
        if not use_direct2d:
            canvas.create_rectangle(origin_x, origin_y, origin_x + page_w_px, origin_y + page_h_px,
                                    outline="", fill="#ffffff")
            canvas.create_text(
                canvas_w / 2, max(12, origin_y - 8), text=title,
                fill=self.root.style.colors.get("info"), font=("Segoe UI", 10, "bold")
            )

        active_keys = {os.path.normcase(os.path.abspath(it["photo"].get("filepath", ""))) for it in items}
        if self._selected_photo_path not in active_keys:
            self._selected_photo_path = None

        margin_texts = []
        show_margin_text = (
            bool(inputs.get("text_enabled"))
            and inputs.get("text_position") == "Na Margem"
            and margin_cm > 0
        )
        if show_margin_text:
            align = {"Esquerda": "left", "Centro": "center", "Direita": "right"}.get(
                inputs.get("text_align", "Esquerda"), "left"
            )
            text_color = str(inputs.get("text_color", "black") or "black")
            named_colors = {
                "black": "#000000", "white": "#ffffff", "red": "#ff0000",
                "blue": "#0000ff", "green": "#008000", "gray": "#808080",
                "grey": "#808080",
            }
            text_color = named_colors.get(text_color.lower(), text_color)
            dpi = max(1.0, float(inputs.get("dpi", 150) or 150))
            base_font_size = float(inputs.get("font_size", 25) or 25)
            font_family = str(inputs.get("font_family", "Arial") or "Arial")
        for number, item in enumerate(items, start=1):
            edit = self._photo_edit_for(item["photo"])
            angle = edit["angle"]
            visual_w, visual_h = self._rotated_slot_dimensions(item, angle)
            center_x = item["x_cm"] + item["slot_w_cm"] / 2 + edit["dx_cm"]
            center_y = item["y_cm"] + item["slot_h_cm"] / 2 + edit["dy_cm"]
            x0 = origin_x + (center_x - visual_w / 2) * scale
            y0 = origin_y + (center_y - visual_h / 2) * scale
            x1 = x0 + visual_w * scale
            y1 = y0 + visual_h * scale

            filepath = os.path.normcase(os.path.abspath(item["photo"].get("filepath", "")))
            selected = filepath == self._selected_photo_path
            color = "#000000"
            # Mantém o desenho recortado à página; o movimento já é limitado
            # horizontalmente e no topo antes de chegar aqui.
            # Limites das células alinhados à grade de pixels para não criar
            # frestas brancas entre blocos que matematicamente se encostam.
            page_left_px, page_top_px = round(origin_x), round(origin_y)
            page_right_px, page_bottom_px = round(origin_x + page_w_px), round(origin_y + page_h_px)
            cx0, cy0 = max(page_left_px, round(x0)), max(page_top_px, round(y0))
            cx1, cy1 = min(page_right_px, round(x1)), min(page_bottom_px, round(y1))
            if cx1 <= cx0 or cy1 <= cy0:
                continue
            rect_id = None
            if not use_direct2d:
                rect_id = canvas.create_rectangle(cx0, cy0, cx1, cy1, outline="",
                                                  fill="#fffdf7" if selected else "")
            # A foto ocupa somente a área útil; a margem física da célula fica branca.
            thumb_rect = None
            if self.wireframe_show_photos_var.get():
                photo_w_cm = float(item.get("photo_w_cm", item["slot_w_cm"]))
                photo_h_cm = float(item.get("photo_h_cm", item["slot_h_cm"]))
                if int(angle) % 180:
                    photo_w_cm, photo_h_cm = photo_h_cm, photo_w_cm
                photo_cx = (x0 + x1) / 2
                photo_cy = (y0 + y1) / 2
                px0 = max(cx0, round(photo_cx - photo_w_cm * scale / 2))
                py0 = max(cy0, round(photo_cy - photo_h_cm * scale / 2))
                px1 = min(cx1, round(photo_cx + photo_w_cm * scale / 2))
                py1 = min(cy1, round(photo_cy + photo_h_cm * scale / 2))
                if px1 > px0 and py1 > py0:
                    # Só decodifica fotos que estão visíveis (com pequena
                    # margem de segurança). Ao rolar, a área visível é refeita.
                    view_left = canvas.canvasx(0) - 96
                    view_top = canvas.canvasy(0) - 96
                    view_right = canvas.canvasx(canvas_w) + 96
                    view_bottom = canvas.canvasy(canvas_h) + 96
                    is_visible = (
                        px1 > view_left and px0 < view_right
                        and py1 > view_top and py0 < view_bottom
                    )
                    thumbnail = (
                        self._get_wireframe_thumbnail(
                            item, px1 - px0, py1 - py0, angle
                        )
                        if is_visible else None
                    )
                    if thumbnail is not None:
                        thumbnail_image, bgra_data, thumb_w, thumb_h, thumbnail_key = thumbnail
                        thumb_rect = (px0, py0, px1, py1)
                        item["thumbnail_bgra"] = bgra_data
                        item["thumbnail_width"] = thumb_w
                        item["thumbnail_height"] = thumb_h
                        item["thumbnail_rect"] = thumb_rect
                        item["thumbnail_key"] = thumbnail_key
                        # O Canvas só recebe imagens quando Direct2D está indisponível.
                        if thumbnail_image is not None:
                            canvas.create_image(
                                px0, py0, anchor=tk.NW, image=thumbnail_image,
                                tags=("wireframe-photo",),
                            )
                            self._wireframe_photo_refs.append(thumbnail_image)
            wireframe_edges.extend((
                ("h", cy0, cx0, cx1, color),
                ("h", cy1, cx0, cx1, color),
                ("v", cx0, cy0, cy1, color),
                ("v", cx1, cy0, cy1, color),
            ))

            if (not use_direct2d and self.show_margin_lines_var.get()
                    and margin_cm > 0):
                guide_vertical = bool(item["rotated"]) ^ bool(angle % 180)
                m = margin_cm * scale
                if guide_vertical:
                    for gx in (x0 + m, x1 - m):
                        if origin_x <= gx <= origin_x + page_w_px:
                            canvas.create_line(gx, cy0, gx, cy1, dash=(2, 2), fill=self.root.style.colors.get("danger"))
                else:
                    for gy in (y0 + m, y1 - m):
                        if origin_y <= gy <= origin_y + page_h_px:
                            canvas.create_line(cx0, gy, cx1, gy, dash=(2, 2), fill=self.root.style.colors.get("danger"))

            total_rotation = ((90 if item["rotated"] else 0) + int(angle)) % 360
            if not use_direct2d:
                self._draw_wireframe_top_marker(canvas, cx0, cy0, cx1, cy1, total_rotation)
                if cx0 <= (x0 + x1) / 2 <= cx1 and cy0 <= (y0 + y1) / 2 <= cy1:
                    canvas.create_text((x0 + x1) / 2, (y0 + y1) / 2, text=str(number),
                                       fill="#111827", font=("Segoe UI", 9, "bold"))
            if show_margin_text:
                photo_info = item.get("photo", {})
                text_parts = []
                if inputs.get("show_path", True):
                    path_depth = max(1, int(inputs.get("path_depth", 3) or 3))
                    path_parts = os.path.normpath(photo_info.get("folder", "")).split(os.sep)
                    text_parts.append(" / ".join(path_parts[-path_depth:]))
                if inputs.get("show_count", True):
                    text_parts.append(f"{photo_info.get('folder_photo_count', 0)} fotos")
                if inputs.get("show_index", True):
                    text_parts.append(f"Foto-{int(photo_info.get('folder_photo_index', number)):02d}")
                if inputs.get("show_filename", True):
                    text_parts.append(str(photo_info.get("filename_no_ext", "")))
                margin_text = " / ".join(part for part in text_parts if part)
                if margin_text:
                    effective_rotated = bool(item["rotated"]) ^ bool(int(angle) % 180)
                    available = max(1.0, (cy1 - cy0 - 4) if effective_rotated else (cx1 - cx0 - 4))
                    # A fonte da prévia representa os pixels da fonte final
                    # (Pillow) convertidos pela escala física da página. Não
                    # limitar por tamanho mínimo/máximo: isso quebrava o zoom.
                    preview_font_size = base_font_size * scale * 2.54 / dpi
                    if effective_rotated:
                        band_width = min(20.0, max(8.0, margin_cm * scale))
                        margin_texts.append({
                            "text": margin_text,
                            "rect": (0.0, 0.0, max(1.0, cy1 - cy0 - 4), max(6.0, band_width - 2)),
                            "slot_rect": (x0, y0, x1, y1),
                            "origin": (cx0 + band_width, cy0 + 2),
                            "rotation": 90,
                            "photo_rotated": bool(item["rotated"]),
                            "photo_angle": int(angle) % 360,
                            "color": text_color,
                            "size": preview_font_size,
                            "align": align,
                            "family": font_family,
                        })
                    else:
                        band_height = min(20.0, max(8.0, margin_cm * scale))
                        margin_texts.append({
                            "text": margin_text,
                            "rect": (cx0 + 2, cy0 + 1, cx1 - 2, cy0 + band_height),
                            "slot_rect": (x0, y0, x1, y1),
                            "rotation": 0,
                            "photo_rotated": bool(item["rotated"]),
                            "photo_angle": int(angle) % 360,
                            "color": text_color,
                            "size": preview_font_size,
                            "align": align,
                            "family": font_family,
                        })

            self._wireframe_items.append({
                **item, "filepath_key": filepath, "number": number,
                "raw_x0": x0, "raw_y0": y0, "raw_x1": x1, "raw_y1": y1,
                "x0": cx0, "y0": cy0, "x1": cx1, "y1": cy1,
                "canvas_rect": rect_id,
            })

        # O Canvas nativo também precisa desenhar os textos: o Direct2D está
        # desativado neste modo e, sem este trecho, a lista margin_texts ficava
        # apenas na cena Direct2D sem aparecer na prévia.
        if not use_direct2d:
            for margin_text_item in margin_texts:
                rx0, ry0, rx1, ry1 = margin_text_item["rect"]
                rotation = int(margin_text_item.get("rotation", 0))
                font_px = max(1, int(round(margin_text_item["size"])))
                # Tk usa pontos por padrão; tamanho negativo especifica pixels,
                # permitindo equivalência com ImageFont.truetype da exportação.
                preview_font = (margin_text_item["family"], -font_px)
                text_align = margin_text_item.get("align", "left")

                # Fotos rotacionadas: reproduz com Pillow a mesma sequência
                # usada na exportação (_process_single_photo + slot.rotate).
                # Isso evita tentar simular no Canvas a rotação de uma camada
                # cujo ponto de origem muda junto com a orientação da célula.
                photo_angle = int(margin_text_item.get("photo_angle", 0)) % 360
                photo_rotated = bool(margin_text_item.get("photo_rotated", False))
                if photo_rotated or photo_angle:
                    left, top, right, bottom = margin_text_item.get(
                        "slot_rect", (rx0, ry0, rx1, ry1)
                    )
                    final_w = max(1, int(round(right - left)))
                    final_h = max(1, int(round(bottom - top)))
                    if photo_angle % 180:
                        base_w, base_h = final_h, final_w
                    else:
                        base_w, base_h = final_w, final_h
                    text_layer = Image.new("RGBA", (base_w, base_h), (0, 0, 0, 0))
                    try:
                        preview_pil_font = ImageFont.truetype(
                            f"{margin_text_item['family'].lower()}.ttf", font_px
                        )
                    except Exception:
                        preview_pil_font = ImageFont.load_default()

                    if photo_rotated:
                        # Idêntico ao ramo rotated=True de _process_single_photo.
                        rotated_layer = Image.new("RGBA", (base_h, base_w), (0, 0, 0, 0))
                        rotated_draw = ImageDraw.Draw(rotated_layer)
                        if text_align == "center":
                            pil_anchor, text_pos = "mt", (base_h / 2, base_w * 0.005)
                        elif text_align == "right":
                            pil_anchor, text_pos = "rt", (base_h - (base_h * 0.03), base_w * 0.005)
                        else:
                            pil_anchor, text_pos = "lt", (base_h * 0.03, base_w * 0.005)
                        rotated_draw.text(
                            text_pos, margin_text_item["text"], font=preview_pil_font,
                            fill=margin_text_item["color"], anchor=pil_anchor,
                        )
                        rotated_layer = rotated_layer.rotate(90, expand=True)
                        text_layer.alpha_composite(rotated_layer, (0, max(0, base_h - rotated_layer.height)))
                    else:
                        pil_draw = ImageDraw.Draw(text_layer)
                        bbox = pil_draw.textbbox((0, 0), margin_text_item["text"], font=preview_pil_font)
                        text_width = bbox[2] - bbox[0]
                        if text_align == "center":
                            text_x = (base_w - text_width) / 2
                        elif text_align == "right":
                            text_x = base_w - text_width - (base_w * 0.03)
                        else:
                            text_x = base_w * 0.03
                        pil_draw.text(
                            (text_x, base_h * 0.005), margin_text_item["text"],
                            font=preview_pil_font, fill=margin_text_item["color"],
                        )

                    if photo_angle:
                        text_layer = text_layer.rotate(
                            photo_angle, expand=True, resample=Image.Resampling.BICUBIC
                        )
                    preview_text_image = ImageTk.PhotoImage(text_layer)
                    canvas.create_image(left, top, anchor=tk.NW, image=preview_text_image)
                    self._wireframe_photo_refs.append(preview_text_image)
                    continue

                if rotation % 180 == 0:
                    # Na exportação horizontal, o texto começa no topo da
                    # margem e é alinhado dentro da largura total da célula.
                    left, top, right, bottom = margin_text_item.get(
                        "slot_rect", (rx0, ry0, rx1, ry1)
                    )
                    if text_align == "center":
                        tx, anchor = (left + right) / 2, "n"
                    elif text_align == "right":
                        tx, anchor = right - max(1.0, (right - left) * 0.03), "ne"
                    else:
                        tx, anchor = left + max(1.0, (right - left) * 0.03), "nw"
                    ty = top + max(0.5, (bottom - top) * 0.005)
                    canvas.create_text(
                        tx, ty, text=margin_text_item["text"],
                        fill=margin_text_item["color"], font=preview_font,
                        anchor=anchor, justify=text_align,
                    )
                else:
                    ox, oy = margin_text_item.get("origin", (rx0, ry0))
                    text_width = max(1.0, rx1 - rx0)
                    text_height = max(1.0, ry1 - ry0)
                    if text_align == "left":
                        tx, anchor = ox, "nw"
                    elif text_align == "right":
                        tx, anchor = ox + text_width, "ne"
                    else:
                        tx, anchor = ox + text_width / 2, "n"
                    canvas.create_text(
                        tx, oy + text_height / 2, text=margin_text_item["text"],
                        fill=margin_text_item["color"], font=preview_font,
                        anchor=anchor, justify=text_align, angle=rotation,
                    )

        # No modo nativo, as bordas são desenhadas diretamente pelo Direct2D.
        if not use_direct2d:
            self._draw_wireframe_edges_once(
                canvas, wireframe_edges, "#000000"
            )
        scroll_left = min(0, round(origin_x - 16))
        scroll_top = min(0, round(origin_y - 16))
        scroll_right = max(canvas_w, round(origin_x + page_w_px + 16))
        scroll_bottom = max(canvas_h, round(origin_y + page_h_px + 24))
        canvas.configure(scrollregion=(scroll_left, scroll_top, scroll_right, scroll_bottom))
        self._wireframe_last_scroll_origin = (
            round(canvas.canvasx(0)), round(canvas.canvasy(0))
        )

        if hasattr(self, "rotate_joined_h_button"):
            self.rotate_joined_h_button.configure(state=("normal" if self._selected_photo_path else "disabled"))
        if hasattr(self, "selected_photo_label"):
            if self._selected_photo_path:
                self.selected_photo_label.config(text=f"Selecionada: {os.path.basename(self._selected_photo_path)}")
            else:
                self.selected_photo_label.config(text="Clique em uma foto para selecioná-la")
        # A prévia nativa recebe a mesma geometria usada pelo Canvas e mantém
        # o Canvas como camada de interação/fallback.
        self._d2d_scene = {
            "page": (origin_x, origin_y, page_w_px, page_h_px),
            "items": [
                {
                    **it,
                    "selected": it["filepath_key"] == self._selected_photo_path,
                    "thumbnail_bgra": it.get("thumbnail_bgra"),
                    "thumbnail_width": it.get("thumbnail_width", 0),
                    "thumbnail_height": it.get("thumbnail_height", 0),
                    "thumbnail_rect": it.get("thumbnail_rect"),
                    "thumbnail_key": it.get("thumbnail_key"),
                    "rotation": ((90 if it["rotated"] else 0)
                                 + int(self._photo_edit_for(it["photo"])["angle"])) % 360,
                    "guide_vertical": bool(it["rotated"]) ^ bool(
                        int(self._photo_edit_for(it["photo"])["angle"]) % 180
                    ),
                }
                for it in self._wireframe_items
            ],
            "texts": margin_texts,
            "background": "#121212",
            "accent": self.root.style.colors.get("info"),
            "title": title,
            "title_y": max(12, origin_y - 8),
            "show_margin": self.show_margin_lines_var.get(),
            "margin_px": margin_cm * scale,
        }
        self._schedule_direct2d_render()

    def _redraw_active_wireframe(self):
        if not self._wireframe_context:
            self._schedule_wireframe_update()
            return
        scenario, photos, inputs, page_h = self._wireframe_context
        page_w = scenario.get("output_width_cm", inputs.get("page_w")) if scenario.get("type") == "joined_vh" else inputs.get("page_w")
        self._draw_wireframe_layout(scenario, photos, inputs, page_w, page_h)

    def _wireframe_zoom_mousewheel(self, event, direction=None):
        """Aplica zoom ancorado no cursor ao usar Alt + roda do mouse."""
        if not self._wireframe_context:
            return "break"
        if direction is None:
            delta = getattr(event, "delta", 0)
            direction = 1 if delta > 0 else -1
        old_zoom = float(self._wireframe_zoom)
        new_zoom = min(4.0, max(0.25, old_zoom * (1.15 if direction > 0 else 1 / 1.15)))
        if abs(new_zoom - old_zoom) < 1e-6:
            return "break"

        # Quando há eventos consecutivos antes do redesenho, usa a geometria
        # pendente do evento anterior em vez da escala antiga já renderizada.
        pending_view = self._wireframe_expanded_view
        old_scale = max(
            float(pending_view["scale"]) if pending_view else float(self._wireframe_scale),
            0.0001,
        )
        old_origin_x = float(pending_view["origin_x"]) if pending_view else self._wireframe_origin[0]
        old_origin_y = float(pending_view["origin_y"]) if pending_view else self._wireframe_origin[1]
        pointer_x = self.canvas.canvasx(event.x)
        pointer_y = self.canvas.canvasy(event.y)
        # Ponto da página que está sob o cursor antes do zoom.
        page_x_cm = (pointer_x - old_origin_x) / old_scale
        page_y_cm = (pointer_y - old_origin_y) / old_scale
        new_scale = old_scale * (new_zoom / old_zoom)
        new_origin_x = pointer_x - page_x_cm * new_scale
        new_origin_y = pointer_y - page_y_cm * new_scale

        self._wireframe_zoom = new_zoom
        self._wireframe_expanded_view = {
            "scale": new_scale,
            "origin_x": new_origin_x,
            "origin_y": new_origin_y,
        }
        if self._wireframe_zoom_after_id is not None:
            try:
                self.root.after_cancel(self._wireframe_zoom_after_id)
            except tk.TclError:
                pass
        self._wireframe_zoom_after_id = self.root.after(
            45, self._flush_wireframe_zoom
        )
        return "break"

    def _flush_wireframe_zoom(self):
        self._wireframe_zoom_after_id = None
        self._redraw_active_wireframe()

    def _wireframe_canvas_mousewheel(self, event, direction=None):
        """Rola verticalmente; com Alt pressionado, delega para o zoom."""
        # Mod1 (Alt) no Windows/Linux. A binding específica <Alt-MouseWheel>
        # também chama diretamente o método de zoom.
        if getattr(event, "state", 0) & 0x0008:
            return self._wireframe_zoom_mousewheel(event, direction)
        first, last = self.canvas.yview()
        if (last - first) < 0.999:
            if direction is None:
                delta = getattr(event, "delta", 0)
                direction = -1 if delta > 0 else 1
            self.canvas.yview_scroll(int(direction), "units")
        return "break"

    def _wireframe_photo_press(self, event):
        self.canvas.focus_set()
        pointer_x = self.canvas.canvasx(event.x)
        pointer_y = self.canvas.canvasy(event.y)
        hit = None
        for item in reversed(self._wireframe_items):
            if item["x0"] <= pointer_x <= item["x1"] and item["y0"] <= pointer_y <= item["y1"]:
                hit = item
                break
        if hit is None:
            self._selected_photo_path = None
            self._wireframe_drag_data = None
            self._redraw_active_wireframe()
            return
        self._selected_photo_path = hit["filepath_key"]
        edit = self._photo_edit_for(hit["photo"])
        self._wireframe_drag_data = {
            "filepath": hit["filepath_key"], "start_x": pointer_x, "start_y": pointer_y,
            "dx_cm": edit["dx_cm"], "dy_cm": edit["dy_cm"],
            "scale": self._wireframe_scale,
            "origin_x": self._wireframe_origin[0],
            "origin_y": self._wireframe_origin[1],
            "item": dict(hit),
        }
        self.canvas.config(cursor="fleur")
        self._redraw_active_wireframe()

    def _wireframe_photo_drag(self, event):
        """Move a foto, encaixa nos vizinhos e mantém a célula dentro da página."""
        data = self._wireframe_drag_data
        if not data:
            return

        scale = max(float(data.get("scale", self._wireframe_scale)), 0.0001)
        origin_x = float(data.get("origin_x", self._wireframe_origin[0]))
        origin_y = float(data.get("origin_y", self._wireframe_origin[1]))
        pointer_x = self.canvas.canvasx(event.x)
        pointer_y = self.canvas.canvasy(event.y)
        key = data["filepath"]
        item = data["item"]
        current = dict(self._photo_layout_edits.get(key, {}))

        dx_cm = data["dx_cm"] + (pointer_x - data["start_x"]) / scale
        dy_cm = data["dy_cm"] + (pointer_y - data["start_y"]) / scale
        angle = int(current.get("angle", self._photo_edit_for(item["photo"])["angle"])) % 360
        visual_w_cm, visual_h_cm = self._rotated_slot_dimensions(item, angle)
        base_center_x = item["x_cm"] + item["slot_w_cm"] / 2
        base_center_y = item["y_cm"] + item["slot_h_cm"] / 2

        center_x_cm = base_center_x + dx_cm
        center_y_cm = base_center_y + dy_cm
        x0 = origin_x + (center_x_cm - visual_w_cm / 2) * scale
        y0 = origin_y + (center_y_cm - visual_h_cm / 2) * scale
        x1 = x0 + visual_w_cm * scale
        y1 = y0 + visual_h_cm * scale
        center_x = (x0 + x1) / 2
        center_y = (y0 + y1) / 2

        # Encaixe magnético nos vizinhos próximos.
        snap_tolerance = 32
        x_candidates = []
        y_candidates = []
        for neighbor in self._wireframe_items:
            if neighbor["filepath_key"] == key:
                continue
            nx0, ny0 = neighbor["raw_x0"], neighbor["raw_y0"]
            nx1, ny1 = neighbor["raw_x1"], neighbor["raw_y1"]
            ncenter_x = (nx0 + nx1) / 2
            ncenter_y = (ny0 + ny1) / 2
            vertical_gap = max(0, max(y0, ny0) - min(y1, ny1))
            if vertical_gap <= snap_tolerance:
                x_candidates.extend((nx1 - x0, nx0 - x1, nx0 - x0, nx1 - x1, ncenter_x - center_x))
            horizontal_gap = max(0, max(x0, nx0) - min(x1, nx1))
            if horizontal_gap <= snap_tolerance:
                y_candidates.extend((ny1 - y0, ny0 - y1, ny0 - y0, ny1 - y1, ncenter_y - center_y))

        if x_candidates:
            snap_x = min(x_candidates, key=abs)
            if abs(snap_x) <= snap_tolerance:
                dx_cm += snap_x / scale
        if y_candidates:
            snap_y = min(y_candidates, key=abs)
            if abs(snap_y) <= snap_tolerance:
                dy_cm += snap_y / scale

        # Limites horizontais e limite superior: a foto nunca pode sair pelas laterais
        # nem ultrapassar o topo. O limite inferior é tratado aumentando a página.
        scenario, photos, inputs, current_page_h = self._wireframe_context
        page_w_cm = float(scenario.get("output_width_cm", inputs.get("page_w", 0)) or 0)
        min_dx = visual_w_cm / 2 - base_center_x
        max_dx = page_w_cm - visual_w_cm / 2 - base_center_x
        if min_dx <= max_dx:
            dx_cm = min(max(dx_cm, min_dx), max_dx)
        else:
            dx_cm = (min_dx + max_dx) / 2
        min_dy = visual_h_cm / 2 - base_center_y
        dy_cm = max(dy_cm, min_dy)

        bottom_cm = base_center_y + dy_cm + visual_h_cm / 2
        if bottom_cm > current_page_h + 0.0001:
            new_page_h = bottom_cm + 0.05
            if self._wireframe_expanded_view is None:
                self._wireframe_expanded_view = {
                    "scale": scale, "origin_x": origin_x, "origin_y": origin_y
                }
            updated_inputs = dict(inputs, page_h=new_page_h)
            self._wireframe_context = (scenario, photos, updated_inputs, new_page_h)

        current["dx_cm"] = dx_cm
        current["dy_cm"] = dy_cm
        self._photo_layout_edits[key] = current
        self._redraw_active_wireframe()

    def _wireframe_photo_release(self, _event):
        self._wireframe_drag_data = None
        self.canvas.config(cursor="")
        self._redraw_active_wireframe()

    def _rotate_selected_photo(self):
        if not self._selected_photo_path or not self._wireframe_context:
            return
        current = dict(self._photo_layout_edits.get(self._selected_photo_path, {}))
        current["angle"] = (int(current.get("angle", 0)) + 90) % 360

        # A rotação também respeita as laterais/topo e pode estender a página embaixo.
        selected_item = next(
            (it for it in self._wireframe_items if it["filepath_key"] == self._selected_photo_path),
            None,
        )
        if selected_item:
            scenario, photos, inputs, page_h = self._wireframe_context
            visual_w, visual_h = self._rotated_slot_dimensions(selected_item, current["angle"])
            base_cx = selected_item["x_cm"] + selected_item["slot_w_cm"] / 2
            base_cy = selected_item["y_cm"] + selected_item["slot_h_cm"] / 2
            page_w = float(scenario.get("output_width_cm", inputs.get("page_w", 0)) or 0)
            min_dx = visual_w / 2 - base_cx
            max_dx = page_w - visual_w / 2 - base_cx
            if min_dx <= max_dx:
                current["dx_cm"] = min(max(float(current.get("dx_cm", 0)), min_dx), max_dx)
            else:
                current["dx_cm"] = (min_dx + max_dx) / 2
            current["dy_cm"] = max(
                float(current.get("dy_cm", 0)), visual_h / 2 - base_cy
            )
            bottom_cm = base_cy + current["dy_cm"] + visual_h / 2
            if bottom_cm > page_h + 0.0001:
                new_page_h = bottom_cm + 0.05
                if self._wireframe_expanded_view is None:
                    self._wireframe_expanded_view = {
                        "scale": self._wireframe_scale,
                        "origin_x": self._wireframe_origin[0],
                        "origin_y": self._wireframe_origin[1],
                    }
                self._wireframe_context = (
                    scenario, photos, dict(inputs, page_h=new_page_h), new_page_h
                )

        self._photo_layout_edits[self._selected_photo_path] = current
        self._redraw_active_wireframe()

    def _schedule_wireframe_update(self, *args):
        if hasattr(self, "_after_id_wireframe"):
            try:
                self.root.after_cancel(self._after_id_wireframe)
            except (tk.TclError, ValueError):
                pass
        self._after_id_wireframe = self.root.after(250, self._update_wireframe_preview)

    def _get_wireframe_inputs(self):
        """Monta contexto sem caixas de erro enquanto o usuário ainda está digitando."""
        ctx, v_files, h_files = self._get_preview_context()
        if not ctx:
            return None, [], []

        def safe_value(variable, caster, default):
            try:
                value = variable.get()
                return caster(value) if str(value).strip() else default
            except (ValueError, TypeError, tk.TclError):
                return default

        ctx.update({
            "dpi": safe_value(self.dpi_var, int, 150),
            "margin_cm": safe_value(self.margin_var, float, 0.0),
            "text_enabled": self.text_enabled_var.get(),
            "font_size": safe_value(self.font_size_var, int, 25),
            "path_depth": safe_value(self.path_depth_var, int, 3),
            "text_position": "Na Margem",
            "rotate_text": True,
            "text_align": self.text_align_var.get(),
            "show_path": self.show_path_var.get(),
            "show_count": self.show_count_var.get(),
            "show_index": self.show_index_var.get(),
            "show_filename": self.show_filename_var.get(),
            "text_color": self.text_color_var.get(),
            "font_family": self.font_family_var.get(),
        })
        return ctx, v_files, h_files

    def _update_wireframe_preview(self):
        self._wireframe_expanded_view = None
        self._d2d_scene = None
        self._wireframe_photo_refs = []
        self._wireframe_thumbnail_view_pixels = 0
        self._wireframe_thumbnail_view_count = 0
        self._update_remaining_info()
        canvas = self.canvas
        canvas.delete("all")
        self._wireframe_items = []
        ctx, v_files, h_files = self._get_wireframe_inputs()
        if not ctx:
            self._wireframe_context = None
            return

        orientation = self.preview_orientation_var.get()
        target = self.preview_grade_target_var.get()
        margin_cm = float(self.margin_var.get()) if self.margin_var.get() else 0.0

        try:
            if (ctx.get("merge_vh") and target == "last" and v_files and h_files
                    and ctx.get("photo_w_h") and ctx.get("photo_h_h")
                    and not (self.merge_presets_v_var.get() or
                             self.merge_presets_h_var.get() or
                             self.merge_presets_vh_var.get())):
                batches_v = self._plan_grid_batches(
                    v_files, ctx["page_w"], ctx["page_h"], ctx["photo_w_v"], ctx["photo_h_v"],
                    custom_last_h=ctx.get("last_page_h_v"), merge_enabled=ctx.get("merge_v", False)
                )
                batches_h = self._plan_grid_batches(
                    h_files, ctx["page_w"], ctx["page_h"], ctx["photo_w_h"], ctx["photo_h_h"],
                    custom_last_h=ctx.get("last_page_h_h"), merge_enabled=ctx.get("merge_h", False)
                )
                combined = self._combine_last_vh_batches(batches_v, batches_h, ctx)
                if combined and combined[-1][0].get("type") == "joined_vh":
                    scenario, photos, eff_h = combined[-1]
                    page_w = scenario.get("output_width_cm", ctx["page_w"])
                    page_h = max(float(eff_h), float(scenario.get("output_height_cm", eff_h)))
                    render_inputs = dict(ctx, page_w=page_w, page_h=page_h)
                    self._wireframe_context = (scenario, list(photos), render_inputs, page_h)
                    self._draw_wireframe_layout(scenario, photos, render_inputs, page_w, page_h)
                    return

            # Quando a união entre presets estiver ativa, o preview mostra a
            # composição real das últimas grades, antes de qualquer exportação.
            # Usa os mesmos lotes e o mesmo montador empregados no salvamento.
            cross_v_enabled = self.merge_presets_v_var.get()
            cross_h_enabled = self.merge_presets_h_var.get()
            cross_vh_enabled = self.merge_presets_vh_var.get()
            if cross_v_enabled or cross_h_enabled or cross_vh_enabled:
                preview_presets = self._get_export_presets()
                cross_v_entries = []
                cross_h_entries = []
                for preset_name in preview_presets:
                    if preset_name == "Todos":
                        preset = {
                            "page_w": ctx["page_w"], "page_h": ctx["page_h"],
                            "dpi": ctx.get("dpi", 150),
                            "photo_w_v": ctx["photo_w_v"], "photo_h_v": ctx["photo_h_v"],
                            "photo_w_h": ctx["photo_w_h"], "photo_h_h": ctx["photo_h_h"],
                            "last_page_h_v": ctx.get("last_page_h_v"),
                            "last_page_h_h": ctx.get("last_page_h_h"),
                            "merge_v": ctx.get("merge_v", False),
                            "merge_h": ctx.get("merge_h", False),
                        }
                        preset_v_files = list(self.vertical_files)
                        preset_h_files = list(self.horizontal_files)
                    else:
                        preset = self._get_preset_config(preset_name)
                        keywords = {
                            kw.strip().lower() for kw in preset["folder_filter"].split(",")
                            if kw.strip()
                        }
                        def _preview_matches(photo):
                            folder = os.path.basename(os.path.normpath(photo["folder"])).strip().lower()
                            return not keywords or any(kw in folder for kw in keywords)
                        preset_v_files = [photo for photo in self.vertical_files if _preview_matches(photo)]
                        preset_h_files = [photo for photo in self.horizontal_files if _preview_matches(photo)]

                    preset_inputs = dict(ctx)
                    preset_inputs.update({
                        "page_w": preset["page_w"], "page_h": preset["page_h"],
                        "photo_w_v": preset["photo_w_v"], "photo_h_v": preset["photo_h_v"],
                        "photo_w_h": preset["photo_w_h"], "photo_h_h": preset["photo_h_h"],
                        "last_page_h_v": preset.get("last_page_h_v"),
                        "last_page_h_h": preset.get("last_page_h_h"),
                        "merge_v": preset.get("merge_v", False),
                        "merge_h": preset.get("merge_h", False),
                    })
                    if preset_v_files:
                        preset_batches_v = self._plan_grid_batches(
                            preset_v_files, preset_inputs["page_w"], preset_inputs["page_h"],
                            preset_inputs["photo_w_v"], preset_inputs["photo_h_v"],
                            custom_last_h=preset_inputs.get("last_page_h_v"),
                            merge_enabled=preset_inputs.get("merge_v", False),
                        )
                        if preset_batches_v:
                            cross_v_entries.append((preset_name, preset_inputs, preset_batches_v[-1]))
                    if preset_h_files and preset_inputs.get("photo_w_h") and preset_inputs.get("photo_h_h"):
                        preset_batches_h = self._plan_grid_batches(
                            preset_h_files, preset_inputs["page_w"], preset_inputs["page_h"],
                            preset_inputs["photo_w_h"], preset_inputs["photo_h_h"],
                            custom_last_h=preset_inputs.get("last_page_h_h"),
                            merge_enabled=preset_inputs.get("merge_h", False),
                        )
                        if preset_batches_h:
                            cross_h_entries.append((preset_name, preset_inputs, preset_batches_h[-1]))

                combined_entries = []
                combined_orientation = None
                if cross_vh_enabled and cross_v_entries and cross_h_entries:
                    combined_entries = cross_v_entries + cross_h_entries
                    combined_orientation = "VH"
                elif cross_v_enabled and len(cross_v_entries) >= 2:
                    combined_entries = cross_v_entries
                    combined_orientation = "V"
                elif cross_h_enabled and len(cross_h_entries) >= 2:
                    combined_entries = cross_h_entries
                    combined_orientation = "H"

                if combined_entries:
                    combined = self._combine_last_batches_across_presets(
                        combined_entries, combined_orientation, ctx
                    )
                    if combined:
                        combined_scenario, combined_photos, combined_height = combined
                        combined_width = float(combined_scenario["output_width_cm"])
                        render_inputs = dict(
                            ctx, page_w=combined_width, page_h=combined_height
                        )
                        self._wireframe_context = (
                            combined_scenario, list(combined_photos),
                            render_inputs, combined_height
                        )
                        self._draw_wireframe_layout(
                            combined_scenario, combined_photos,
                            render_inputs, combined_width, combined_height
                        )
                        return

            if orientation == "V":
                photo_w, photo_h = ctx["photo_w_v"], ctx["photo_h_v"]
                files = v_files
                custom_last_h = ctx.get("last_page_h_v")
                merge_enabled = ctx.get("merge_v", False)
            else:
                if not ctx.get("photo_w_h") or not ctx.get("photo_h_h"):
                    canvas.create_text(canvas.winfo_width() / 2, canvas.winfo_height() / 2,
                                       text="Defina as dimensões da Foto Horizontal para ver o wireframe",
                                       fill="#d1d5db", font=("Segoe UI", 12))
                    self._wireframe_context = None
                    return
                photo_w, photo_h = ctx["photo_w_h"], ctx["photo_h_h"]
                files = h_files
                custom_last_h = ctx.get("last_page_h_h")
                merge_enabled = ctx.get("merge_h", False)

            batches = self._plan_grid_batches(
                files, ctx["page_w"], ctx["page_h"], photo_w, photo_h,
                custom_last_h=custom_last_h, merge_enabled=merge_enabled
            ) if files else []
            if not batches:
                # Sem fotos carregadas, ainda mostra o planejamento visual da
                # primeira grade, usando células fictícias (sem renderizar fotos).
                if target == "first":
                    scenario = self._calculate_best_layout(
                        ctx["page_w"], ctx["page_h"], photo_w, photo_h
                    )
                    capacity = max(0, int(scenario.get("totalPhotos", 0)))
                    if capacity > 0:
                        photos = [
                            {"filepath": f"__wireframe_preview_{self.preview_size_var.get()}_{orientation}_{i}__", "folder": ""}
                            for i in range(capacity)
                        ]
                        page_h = ctx["page_h"]
                    else:
                        canvas.create_text(
                            canvas.winfo_width() / 2, canvas.winfo_height() / 2,
                            text="As dimensões atuais não comportam fotos nesta página",
                            fill="#d1d5db", font=("Segoe UI", 12)
                        )
                        self._wireframe_context = None
                        return
                else:
                    canvas.create_text(canvas.winfo_width() / 2, canvas.winfo_height() / 2,
                                       text="Não há fotos para montar a última grade", fill="#d1d5db", font=("Segoe UI", 12))
                    self._wireframe_context = None
                    return
            else:
                scenario, photos, page_h = batches[0] if target == "first" else batches[-1]
            if scenario.get("type") == "joined_vh":
                page_w = scenario.get("output_width_cm", ctx["page_w"])
            else:
                page_w = ctx["page_w"]

            # Recorta visualmente a altura da última grade quando o programa faria esse recorte ao exportar.
            is_last = target == "last" and len(batches) > 1
            if is_last and not custom_last_h and not merge_enabled and scenario.get("type") == "grid":
                config = scenario["config"]
                cols = max(1, int(config.get("cols", 1)))
                rows_needed = (len(photos) + cols - 1) // cols
                slot_h = float(config["photoH"]) if config.get("rotated", False) else float(config["photoH"]) + 2 * margin_cm
                page_h = min(page_h, rows_needed * slot_h)

            render_inputs = dict(ctx, page_w=page_w, page_h=page_h)
            self._wireframe_context = (scenario, list(photos), render_inputs, page_h)
            self._draw_wireframe_layout(scenario, photos, render_inputs, page_w, page_h)
        except (KeyError, TypeError, ValueError, tk.TclError) as error:
            self._wireframe_context = None
            canvas.delete("all")
            print(f"Erro ao atualizar wireframe: {error}")

    @staticmethod
    def _draw_raster_edges_once(image, segments, tolerance=1):
        """Desenha uma única linha para arestas coincidentes ou quase coincidentes."""
        draw = ImageDraw.Draw(image)
        width, height = image.size
        for orientation in ("h", "v"):
            entries = []
            for orient, fixed, start, end in segments:
                if orient != orientation:
                    continue
                fixed_px = int(round(fixed))
                start_px = int(round(min(start, end)))
                end_px = int(round(max(start, end)))
                entries.append((fixed_px, start_px, end_px))
            entries.sort(key=lambda value: (value[0], value[1]))
            clusters = []
            for entry in entries:
                fixed, begin, finish = entry
                if not clusters or abs(fixed - clusters[-1][0]) > tolerance:
                    clusters.append([fixed, [(begin, finish)]])
                else:
                    cluster = clusters[-1]
                    cluster[1].append((begin, finish))
            for fixed, intervals in clusters:
                if orientation == "h":
                    if not 0 <= fixed < height:
                        continue
                    limit = width - 1
                else:
                    if not 0 <= fixed < width:
                        continue
                    limit = height - 1
                intervals = sorted((max(0, a), min(limit, b)) for a, b in intervals if b >= 0 and a <= limit)
                if not intervals:
                    continue
                begin, finish = intervals[0]
                for next_begin, next_finish in intervals[1:]:
                    if next_begin <= finish + 1:
                        finish = max(finish, next_finish)
                    else:
                        if orientation == "h":
                            draw.line((begin, fixed, finish, fixed), fill="black", width=1)
                        else:
                            draw.line((fixed, begin, fixed, finish), fill="black", width=1)
                        begin, finish = next_begin, next_finish
                if orientation == "h":
                    draw.line((begin, fixed, finish, fixed), fill="black", width=1)
                else:
                    draw.line((fixed, begin, fixed, finish), fill="black", width=1)

    def _draw_grid_image(self, scenario, inputs, photo_files, margin_px):
        """Renderiza a grade final com células encaixadas pixel a pixel e bordas únicas."""
        margin_cm = float(inputs.get("margin_cm", 0) or 0)
        items = self._collect_layout_items(scenario, photo_files, margin_cm)
        # Reaplica o mesmo encaixe magnético usado no wireframe antes da exportação.
        self._auto_close_nearby_photo_gaps(items)

        page_h = self._required_page_height_cm(scenario, photo_files, inputs, inputs["page_h"])
        page_w = float(scenario.get("output_width_cm", inputs["page_w"]) or inputs["page_w"])
        factor = self.CM_TO_INCH * inputs["dpi"]
        page_w_px = max(1, int(round(page_w * factor)))
        page_h_px = max(1, int(round(page_h * factor)))
        page_image = Image.new("RGB", (page_w_px, page_h_px), "white")
        try:
            font = ImageFont.truetype(f"{inputs['font_family'].lower()}.ttf", inputs["font_size"])
        except Exception:
            font = ImageFont.load_default()

        edge_segments = []
        for item in items:
            photo = item["photo"]
            target_w = max(1, int(item["photo_w_cm"] * factor))
            target_h = max(1, int(item["photo_h_cm"] * factor))
            slot = self._process_single_photo(
                photo, target_w, target_h, item["rotated"], margin_px, inputs, font
            )
            edit = self._photo_edit_for(photo)
            angle = int(edit["angle"]) % 360
            if angle:
                slot = slot.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC, fillcolor="white")

            visual_w_cm, visual_h_cm = self._rotated_slot_dimensions(item, angle)
            center_x_cm = item["x_cm"] + item["slot_w_cm"] / 2 + edit["dx_cm"]
            center_y_cm = item["y_cm"] + item["slot_h_cm"] / 2 + edit["dy_cm"]
            x0_cm = center_x_cm - visual_w_cm / 2
            x1_cm = center_x_cm + visual_w_cm / 2
            y0_cm = center_y_cm - visual_h_cm / 2
            y1_cm = center_y_cm + visual_h_cm / 2

            # Cada limite absoluto é arredondado uma única vez. Se duas células
            # compartilham a mesma coordenada em cm, também compartilham o mesmo pixel.
            left = int(round(x0_cm * factor))
            right = int(round(x1_cm * factor))
            top = int(round(y0_cm * factor))
            bottom = int(round(y1_cm * factor))
            exact_size = (max(1, right - left), max(1, bottom - top))
            if slot.size != exact_size:
                slot = slot.resize(exact_size, Image.Resampling.LANCZOS)

            # Recorta apenas nas bordas da página, sem permitir que o arredondamento
            # crie linhas brancas entre as células vizinhas.
            dst_left, dst_top = max(0, left), max(0, top)
            dst_right, dst_bottom = min(page_w_px, right), min(page_h_px, bottom)
            if dst_right > dst_left and dst_bottom > dst_top:
                crop = slot.crop((dst_left - left, dst_top - top,
                                  dst_right - left, dst_bottom - top))
                page_image.paste(crop, (dst_left, dst_top))

            # Linhas são desenhadas depois de todas as fotos, uma só vez por aresta.
            edge_segments.extend((
                ("h", top, left, right), ("h", bottom, left, right),
                ("v", left, top, bottom), ("v", right, top, bottom),
            ))

        self._draw_raster_edges_once(page_image, edge_segments, tolerance=1)
        return page_image

    def _process_single_photo(self, photo_info, target_w_px, target_h_px, rotated, margin_px, inputs, font):
        if rotated:
            final_slot_w = target_w_px + (2 * margin_px)
            final_slot_h = target_h_px
        else:
            final_slot_w = target_w_px
            final_slot_h = target_h_px + (2 * margin_px)
        
        try:
            with Image.open(photo_info["filepath"]) as img:
                text_parts = []
                if inputs.get("show_path", True):
                    path_parts = os.path.normpath(photo_info["folder"]).split(os.sep)
                    path_display = ' / '.join(path_parts[-inputs.get("path_depth", 3):])
                    text_parts.append(path_display)
                if inputs.get("show_count", True):
                    text_parts.append(f"{photo_info['folder_photo_count']} fotos")
                if inputs.get("show_index", True):
                    text_parts.append(f"Foto-{photo_info['folder_photo_index']:02d}")
                if inputs.get("show_filename", True):
                    text_parts.append(photo_info['filename_no_ext'])
                text = " / ".join(text_parts)
                text_color = inputs.get("text_color", "black")

                if rotated:
                    img = img.rotate(90, expand=True)

                orig_w, orig_h = img.size
                # Preenche completamente a area reservada a foto. Usar o tamanho
                # exato evita barras/margens brancas quando a proporcao original
                # difere da proporcao configurada da celula.
                resized_img = img.resize(
                    (max(1, int(target_w_px)), max(1, int(target_h_px))),
                    Image.Resampling.LANCZOS,
                )

                if inputs.get("text_enabled") and inputs.get("text_position") == "Na Foto":                    
                    if resized_img.mode != 'RGB': resized_img = resized_img.convert('RGB')
                    
                    if rotated and inputs.get("rotate_text", True):
                        w, h = resized_img.size
                        text_canvas = Image.new('RGBA', (h, w), (0,0,0,0))
                        draw_rotated = ImageDraw.Draw(text_canvas)
                        
                        if inputs.get("text_align") == "Esquerda": anchor, text_pos = "lt", (h * 0.005, w * 0.005)
                        elif inputs.get("text_align") == "Centro": anchor, text_pos = "mt", (h / 2, w * 0.005)
                        else: anchor, text_pos = "rt", (h - (h * 0.005), w * 0.005)
                        
                        draw_rotated.text(text_pos, text, font=font, fill=text_color, anchor=anchor)
                        text_canvas = text_canvas.rotate(90, expand=True)
                        resized_img.paste(text_canvas, (0, 0), text_canvas)
                    else:
                        draw = ImageDraw.Draw(resized_img)
                        w, h = resized_img.size
                        text_bbox = draw.textbbox((0, 0), text, font=font)
                        text_width = text_bbox[2] - text_bbox[0]
                        if inputs.get("text_align") == "Esquerda": text_pos_x = w * 0.03
                        elif inputs.get("text_align") == "Centro": text_pos_x = (w - text_width) / 2
                        else: text_pos_x = w - text_width - (w * 0.03)
                        text_pos_y = h * 0.03
                        draw.text((text_pos_x, text_pos_y), text, font=font, fill=text_color)

                # O slot não recebe uma moldura própria: a borda será desenhada
                # uma única vez depois que todas as fotos forem posicionadas.
                margin_canvas = Image.new('RGB', (final_slot_w, final_slot_h), 'white')

                paste_pos_x = (margin_canvas.width - resized_img.width) // 2
                paste_pos_y = (margin_canvas.height - resized_img.height) // 2
                margin_canvas.paste(resized_img, (paste_pos_x, paste_pos_y))

                if inputs.get("text_enabled") and inputs.get("text_position") == "Na Margem":
                    draw = ImageDraw.Draw(margin_canvas)
                    w, h = margin_canvas.size
                    
                    if rotated and inputs.get("rotate_text", True):
                        text_canvas = Image.new('RGBA', (h, w), (0,0,0,0))
                        draw_rotated = ImageDraw.Draw(text_canvas)
                        
                        if inputs.get("text_align") == "Esquerda": anchor, text_pos = "lt", (h * 0.03, w * 0.005)
                        elif inputs.get("text_align") == "Centro": anchor, text_pos = "mt", (h / 2, w * 0.005)
                        else: anchor, text_pos = "rt", (h - (h * 0.03), w * 0.005)
                        
                        draw_rotated.text(text_pos, text, font=font, fill=text_color, anchor=anchor)
                        text_canvas = text_canvas.rotate(90, expand=True)
                        margin_canvas.paste(text_canvas, (0, margin_canvas.height - text_canvas.height), text_canvas)

                    else:
                        text_bbox = draw.textbbox((0, 0), text, font=font)
                        text_width = text_bbox[2] - text_bbox[0]
                        
                        if inputs.get("text_align") == "Esquerda": text_pos_x = w * 0.03
                        elif inputs.get("text_align") == "Centro": text_pos_x = (w - text_width) / 2
                        else: text_pos_x = w - text_width - (w * 0.03)
                        
                        text_pos_y = h * 0.005
                        draw.text((text_pos_x, text_pos_y), text, font=font, fill=text_color)
                
                return margin_canvas

        except Exception as e:
            print(f"Erro ao processar imagem {photo_info['filepath']}: {e}")
            error_slot = Image.new('RGB', (final_slot_w, final_slot_h), 'red')
            draw = ImageDraw.Draw(error_slot)
            draw.text((10, 10), "Erro", fill="white")
            return error_slot

    def _draw_simple_grid_section(self, cols, rows, photo_w_px, photo_h_px, rotated, photo_files, margin_px, inputs):
        if cols <= 0 or rows <= 0: return None, 0
        
        if rotated:
            final_slot_w = photo_w_px + (2 * margin_px)
            final_slot_h = photo_h_px
        else:
            final_slot_w = photo_w_px
            final_slot_h = photo_h_px + (2 * margin_px)

        grid_w, grid_h = cols * final_slot_w, rows * final_slot_h
        grid_image = Image.new('RGB', (grid_w, grid_h), 'white')
        border = 1
        
        try:
            font = ImageFont.truetype(f"{inputs['font_family'].lower()}.ttf", inputs["font_size"])
        except IOError:
            font = ImageFont.load_default()

        idx = 0
        for r in range(rows):
            for c in range(cols):
                if idx >= len(photo_files): break
                photo_info = photo_files[idx]
                processed_photo = self._process_single_photo(photo_info, photo_w_px, photo_h_px, rotated, margin_px, inputs, font)
                grid_image.paste(processed_photo, (c * final_slot_w, r * final_slot_h))
                idx += 1
            if idx >= len(photo_files): break
        return grid_image, idx

    def _update_preview(self):
        # Mantém o canvas exclusivamente como wireframe leve.
        self._schedule_wireframe_update()

    def _show_photo_viewer(self, orientation):
        inputs = self._get_user_inputs()
        if not inputs: return

        if orientation == 'V':
            file_list = self.vertical_files
            title = "Pré-visualização de Fotos Verticais"
            photo_w_cm, photo_h_cm = inputs["photo_w_v"], inputs["photo_h_v"]
            rotated = False
        else:
            file_list = self.horizontal_files
            title = "Pré-visualização de Fotos Horizontais"
            if inputs["photo_w_h"] is None or inputs["photo_h_h"] is None:
                messagebox.showwarning("Faltam Dimensões", "Por favor, defina as dimensões para a foto horizontal.")
                return
            photo_w_cm, photo_h_cm = inputs["photo_w_h"], inputs["photo_h_h"]
            rotated = False

        if not file_list:
            messagebox.showinfo("Sem Fotos", f"Nenhuma foto {'vertical' if orientation == 'V' else 'horizontal'} foi carregada.")
            return

        dpi = inputs["dpi"]
        margin_px = int(inputs["margin_cm"] * self.CM_TO_INCH * dpi)
        photo_w_px = int(photo_w_cm * self.CM_TO_INCH * dpi)
        photo_h_px = int(photo_h_cm * self.CM_TO_INCH * dpi)
        
        try:
            font = ImageFont.truetype(f"{inputs['font_family'].lower()}.ttf", inputs["font_size"])
        except IOError:
            font = ImageFont.load_default()

        viewer_window = tk.Toplevel(self.root)
        viewer_window.title(title)
        viewer_window.geometry(f"{min(1200, self.root.winfo_screenwidth() - 100)}x{min(900, self.root.winfo_screenheight() - 150)}")
        
        canvas = tk.Canvas(viewer_window, bg='#1a1a1a', highlightthickness=0)
        canvas.pack(fill=BOTH, expand=True, padx=10, pady=10)

        def show_image():
            photo_info = file_list[0]
            processed_img = self._process_single_photo(photo_info, photo_w_px, photo_h_px, rotated, margin_px, inputs, font)

            text_y_offset = 0
            if inputs["text_enabled"] and inputs["text_position"] == "Na Margem":
                text_y_offset = margin_px + int((photo_h_px - 2 * margin_px) * 0.005)
            elif inputs["text_enabled"] and inputs["text_position"] == "Na Foto":
                text_y_offset = int(processed_img.height * 0.01)
            
            photo_image = ImageTk.PhotoImage(processed_img)
            
            canvas.delete("all")
            canvas.create_image(canvas.winfo_width()/2, canvas.winfo_height()/2, anchor=CENTER, image=photo_image, tags="image")
            canvas.image = photo_image

            scroll_fraction = text_y_offset / processed_img.height
            canvas.yview_moveto(scroll_fraction)
            viewer_window.title(f"{title} - {os.path.basename(photo_info['filepath'])}")

        def on_button_press(event):
            canvas.scan_mark(event.x, event.y)
            canvas.config(cursor="fleur")

        def on_move_press(event):
            canvas.scan_dragto(event.x, event.y, gain=1)

        def on_button_release(event):
            canvas.config(cursor="")

        canvas.bind("<ButtonPress-1>", on_button_press)
        canvas.bind("<B1-Motion>", on_move_press)
        canvas.bind("<ButtonRelease-1>", on_button_release)

        def on_mouse_wheel(event):
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        canvas.bind("<MouseWheel>", on_mouse_wheel)

        viewer_window.after(100, show_image)

    def export_all_grids_safe(self):
        """Executa a exportação JPG e apresenta também erros da etapa de preparação."""
        try:
            return self.save_all_grids(zip_output=False, upload_to_drive=False)
        except Exception as error:
            self._report_export_exception(error)

    def save_all_grids_zip(self):
        """Exporta as grades JPG e entrega somente um arquivo ZIP."""
        try:
            return self.save_all_grids(zip_output=True, upload_to_drive=False)
        except Exception as error:
            self._report_export_exception(error)

    def save_all_grids_to_google_drive(self):
        """Gera o ZIP e envia diretamente para o Google Drive autorizado."""
        try:
            return self.save_all_grids(zip_output=True, upload_to_drive=True)
        except Exception as error:
            self._report_export_exception(error)

    def _report_export_exception(self, error):
        """Registra e mostra exceções inesperadas, sem falhar silenciosamente."""
        import traceback
        self._app_data_dir.mkdir(parents=True, exist_ok=True)
        log_path = self._app_data_dir / "erro_exportacao.txt"
        details = traceback.format_exc()
        try:
            log_path.write_text(details, encoding="utf-8")
        except OSError:
            pass
        try:
            self._set_app_status("Falha na exportação. Consulte o aviso.")
            messagebox.showerror(
                "Não foi possível exportar",
                f"{error}\\n\\nDetalhes técnicos: {log_path}",
            )
        except tk.TclError:
            print(details)

    def _upload_zip_to_google_drive(self, zip_path):
        """Envia um ZIP ao Drive usando OAuth de aplicativo instalado (API oficial)."""
        diagnostic_started = time.perf_counter()
        if not self._require_drive_folder_preset():
            raise RuntimeError("Envio cancelado: selecione um preset de pasta do Google Drive.")
        try:
            from google.oauth2.credentials import Credentials
            from google.auth.transport.requests import Request
            from google_auth_oauthlib.flow import InstalledAppFlow
            from googleapiclient.discovery import build
            from googleapiclient.http import MediaFileUpload
        except ImportError as error:
            raise RuntimeError(
                "Faltam as bibliotecas do Google Drive. Execute:\n"
                "pip install google-api-python-client google-auth-httplib2 google-auth-oauthlib"
            ) from error

        scopes = ["https://www.googleapis.com/auth/drive.file"]
        self._app_data_dir.mkdir(parents=True, exist_ok=True)
        diagnostic_file = self._app_data_dir / "google_drive_upload_diagnostic.log"

        def diagnostic(message):
            elapsed = time.perf_counter() - diagnostic_started
            with diagnostic_file.open("a", encoding="utf-8") as log:
                log.write(f"[+{elapsed:.3f}s] {message}\n")

        zip_size = Path(zip_path).stat().st_size
        diagnostic("=" * 60)
        diagnostic(f"Início do diagnóstico | arquivo={Path(zip_path).name} | tamanho={zip_size} bytes ({zip_size / 1024 / 1024:.2f} MiB)")
        client_json = self._app_data_dir / "google_drive_client.json"
        bundled_client = Path(__file__).resolve().with_name("credentials.json")
        if not client_json.is_file() and bundled_client.is_file():
            shutil.copy2(bundled_client, client_json)
        if not client_json.is_file():
            selected = filedialog.askopenfilename(
                parent=self.root,
                title="Selecione o OAuth Client JSON do Google",
                filetypes=[("Credenciais Google", "*.json"), ("Todos os arquivos", "*.*")],
            )
            if not selected:
                raise RuntimeError(
                    "Envio cancelado. Selecione o OAuth Client JSON criado no Google Cloud."
                )
            shutil.copy2(selected, client_json)

        token_file = self._app_data_dir / "google_drive_token.json"
        credentials = None
        if token_file.is_file():
            try:
                credentials = Credentials.from_authorized_user_file(str(token_file), scopes)
            except Exception:
                credentials = None
        if credentials and credentials.expired and credentials.refresh_token:
            try:
                credentials.refresh(Request())
            except Exception:
                credentials = None
        if not credentials or not credentials.valid:
            flow = InstalledAppFlow.from_client_secrets_file(str(client_json), scopes)
            credentials = flow.run_local_server(
                host="localhost", port=0, access_type="offline", prompt="consent"
            )
        token_file.write_text(credentials.to_json(), encoding="utf-8")

        from google.auth.transport.requests import AuthorizedSession
        import requests

        body = {"name": Path(zip_path).name}
        # ID digitado manualmente tem prioridade; senão usa o preset salvo selecionado.
        folder_input = self.gdrive_folder_id_var.get().strip()
        folder_id = self._normalize_drive_folder_id(folder_input) if folder_input else self._selected_drive_folder_id
        if folder_input and not folder_id:
            raise ValueError("O ID ou link informado para a pasta do Google Drive é inválido.")
        if folder_id:
            body["parents"] = [folder_id]

        diagnostic("Método de envio: Google Drive API multipart (Google OAuth)")
        upload_events = queue.Queue()
        upload_result = {}
        upload_done = tk.BooleanVar(master=self.root, value=False)

        def run_upload():
            session = None
            try:
                service = build("drive", "v3", credentials=credentials, cache_discovery=False)
                transfer_started = time.perf_counter()
                diagnostic("Transporte HTTP: Google Drive API multipart com monitoramento de bytes")
                # Mantém o multipart rápido já validado. O monitor divide somente
                # a chamada send() grande em blocos de 64 KiB, sem trocar o transporte.
                import http.client
                original_http_send = http.client.HTTPConnection.send
                monitor = {
                    "active": False,
                    "thread_id": threading.get_ident(),
                    "sent": 0,
                    "last_percent": -1,
                }

                def monitored_http_send(connection, data):
                    if (
                        monitor["active"]
                        and threading.get_ident() == monitor["thread_id"]
                        and isinstance(data, (bytes, bytearray, memoryview))
                        and len(data) > 64 * 1024
                    ):
                        view = memoryview(data)
                        for offset in range(0, len(view), 64 * 1024):
                            chunk = view[offset:offset + 64 * 1024]
                            connection.sock.sendall(chunk)
                            monitor["sent"] += len(chunk)
                            percent = min(99, int(monitor["sent"] * 100 / (zip_size + 1024)))
                            if percent > monitor["last_percent"]:
                                monitor["last_percent"] = percent
                                upload_events.put(("progress", percent))
                        return
                    return original_http_send(connection, data)

                upload_started = time.perf_counter()
                media = MediaFileUpload(
                    str(zip_path),
                    mimetype="application/zip",
                    resumable=False,
                )
                http.client.HTTPConnection.send = monitored_http_send
                try:
                    monitor["active"] = True
                    uploaded = service.files().create(
                        body=body,
                        media_body=media,
                        fields="id,name,webViewLink",
                    ).execute()
                finally:
                    monitor["active"] = False
                    http.client.HTTPConnection.send = original_http_send
                upload_elapsed = time.perf_counter() - upload_started
                self.gdrive_last_upload_elapsed = upload_elapsed
                diagnostic(
                    f"Upload multipart concluído: {upload_elapsed:.3f}s | "
                    f"transferência_total={time.perf_counter() - transfer_started:.3f}s | "
                    f"média={zip_size / max(upload_elapsed, 0.001) / 1024 / 1024:.3f} MiB/s"
                )
                # Mantém o mesmo comportamento anterior: qualquer pessoa com o link pode visualizar.
                permission_started = time.perf_counter()
                service.permissions().create(
                    fileId=uploaded["id"],
                    body={"type": "anyone", "role": "reader"},
                    fields="id",
                ).execute()
                diagnostic(
                    f"Criação da permissão pública: {time.perf_counter() - permission_started:.3f}s"
                )
                link_result = uploaded.get("webViewLink") or (
                    "https://drive.google.com/file/d/" + uploaded["id"] + "/view"
                )
                upload_result["link"] = link_result
                diagnostic(
                    f"PROCESSO DE UPLOAD CONCLUÍDO: {time.perf_counter() - diagnostic_started:.3f}s"
                )
                upload_events.put(("done", None))
            except Exception as upload_error:
                details = str(upload_error)
                if isinstance(upload_error, requests.HTTPError) and upload_error.response is not None:
                    details += f" | HTTP {upload_error.response.status_code}: {upload_error.response.text[:1000]}"
                diagnostic(f"ERRO DURANTE O UPLOAD: {type(upload_error).__name__}: {details}")
                upload_result["error"] = RuntimeError(details)
                upload_events.put(("done", None))
            finally:
                if session is not None:
                    session.close()
        def process_upload_events():
            finished = False
            latest_progress = None
            while True:
                try:
                    event_type, value = upload_events.get_nowait()
                except queue.Empty:
                    break
                if event_type == "progress":
                    latest_progress = value
                elif event_type == "done":
                    finished = True
            if latest_progress is not None and not finished:
                self.progress_bar.stop()
                self.progress_bar.configure(mode="determinate", maximum=100, value=latest_progress)
                self.summary_label.config(
                    text=f"Enviando ZIP ao Google Drive: {latest_progress}%"
                )
            if finished:
                self.progress_bar.stop()
                self.progress_bar.configure(mode="determinate", maximum=100, value=0)
                upload_done.set(True)
            else:
                self.root.after(100, process_upload_events)

        self.progress_bar.configure(mode="indeterminate", maximum=100, value=0)
        self.progress_bar.start(12)
        self.summary_label.config(text="Enviando ZIP ao Google Drive...")
        self._set_app_status("Enviando ZIP ao Google Drive...")
        self.root.update_idletasks()
        threading.Thread(target=run_upload, name="GoogleDriveUpload", daemon=True).start()
        self.root.after(50, process_upload_events)
        # wait_variable mantém o loop de eventos ativo: janela, cursor e barra
        # continuam responsivos mesmo se o usuário minimizar e restaurar o app.
        self.root.wait_variable(upload_done)

        if "error" in upload_result:
            raise upload_result["error"]
        link = upload_result["link"]
        # 100% somente depois da confirmação do upload e da permissão no Drive.
        self.progress_bar.configure(value=100)
        self._set_app_status("Upload do ZIP ao Google Drive: 100%")
        self.summary_label.config(text="Upload do ZIP concluído: 100%")
        self.gdrive_last_link = link
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(link)
        except tk.TclError:
            pass
        return link

    def _process_export_ui_events(self):
        """Mantém a janela responsiva durante etapas demoradas de exportação local."""
        if getattr(self, "_export_ui_pumping", False):
            return
        self._export_ui_pumping = True
        try:
            self.root.update_idletasks()
            self.root.update()
        except tk.TclError:
            pass
        finally:
            self._export_ui_pumping = False

    def _create_zip_from_folder(self, folder, zip_path):
        """Cria um ZIP temporário e substitui o destino somente quando finalizado."""
        zip_path = Path(zip_path)
        zip_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_zip = zip_path.with_name(zip_path.stem + ".tmp.zip")
        try:
            with zipfile.ZipFile(
                temporary_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=1
            ) as archive:
                root_folder = Path(folder).parent
                for file_path in Path(folder).rglob("*"):
                    if file_path.is_file():
                        archive.write(
                            file_path,
                            arcname=str(file_path.relative_to(root_folder)),
                        )
                        self._process_export_ui_events()
            if not temporary_zip.is_file() or temporary_zip.stat().st_size == 0:
                raise OSError("O arquivo ZIP ficou vazio.")
            os.replace(temporary_zip, zip_path)
        finally:
            if temporary_zip.exists():
                temporary_zip.unlink(missing_ok=True)

    def save_all_grids(self, zip_output=False, upload_to_drive=False):
        dest_folder = self.destination_folder_path.get().strip()
        if not self.vertical_files and not self.horizontal_files:
            messagebox.showwarning("Sem Fotos", "Por favor, carregue as fotos primeiro.")
            return
        if upload_to_drive and not self._require_drive_folder_preset():
            return
        if upload_to_drive and (not dest_folder or not os.path.isdir(dest_folder)):
            messagebox.showwarning(
                "Pasta de destino necessária",
                "Antes de enviar os JPEGs ao Google Drive, selecione uma pasta de destino válida no computador.",
            )
            return

        inputs = self._get_user_inputs()
        if not inputs:
            return

        selected_presets = self._get_export_presets()
        if not selected_presets:
            messagebox.showwarning("Nenhum Tamanho", "Selecione pelo menos um tamanho em Opções Rápidas.")
            return

        root_name = os.path.basename(os.path.normpath(self.source_folder_path)) if self.source_folder_path else "Grades"
        if not root_name:
            root_name = "Grades"
        total_banners = len(self.vertical_files) + len(self.horizontal_files)
        output_folder_name = f"{root_name}-{total_banners} Banner"
        zip_path = None
        zip_work_dir = None
        if zip_output and not upload_to_drive:
            # Exportação ZIP local: o usuário escolhe onde gravar o arquivo compactado.
            suggested = f"{root_name} - {total_banners} Fotos.zip"
            zip_path = filedialog.asksaveasfilename(
                parent=self.root,
                title="Escolha onde salvar o ZIP",
                initialdir=dest_folder if dest_folder and os.path.isdir(dest_folder) else str(Path.home()),
                initialfile=suggested,
                defaultextension=".zip",
                filetypes=[("Arquivo ZIP", "*.zip")],
            )
            if not zip_path:
                return
            if not zip_path.lower().endswith(".zip"):
                zip_path += ".zip"
            dest_folder = str(Path(zip_path).resolve().parent)
            self.destination_folder_path.set(dest_folder)
            output_root = None
        else:
            # Ao enviar ao Drive, salva primeiro a estrutura normal de pastas no PC.
            if not dest_folder or not os.path.isdir(dest_folder):
                selected_folder = filedialog.askdirectory(
                    parent=self.root,
                    title="Selecione onde salvar as grades",
                    initialdir=dest_folder if dest_folder and os.path.isdir(dest_folder) else str(Path.home()),
                    mustexist=True,
                )
                if not selected_folder:
                    return
                dest_folder = selected_folder
                self.destination_folder_path.set(dest_folder)
            output_root = os.path.join(dest_folder, output_folder_name)

        jobs = []
        for preset_name in selected_presets:
            preset = self._get_preset_config(preset_name)
            keywords = {keyword.strip().lower() for keyword in preset["folder_filter"].split(",") if keyword.strip()}

            def matches_preset(folder_path):
                folder_base = os.path.basename(os.path.normpath(folder_path)).strip().lower()
                return not keywords or any(kw in folder_base for kw in keywords)

            if preset_name == "Todos":
                vertical_files = list(self.vertical_files)
                horizontal_files = list(self.horizontal_files)
            else:
                vertical_files = [photo for photo in self.vertical_files if matches_preset(photo["folder"])]
                horizontal_files = [photo for photo in self.horizontal_files if matches_preset(photo["folder"])]

            if not vertical_files and not horizontal_files:
                continue

            preset_inputs = dict(inputs)
            preset_inputs.update({
                "page_w": preset["page_w"],
                "page_h": preset["page_h"],
                "dpi": preset["dpi"],
                "photo_w_v": preset["photo_w_v"],
                "photo_h_v": preset["photo_h_v"],
                "photo_w_h": preset["photo_w_h"],
                "photo_h_h": preset["photo_h_h"],
                "last_page_h_v": preset["last_page_h_v"],
                "last_page_h_h": preset["last_page_h_h"],
                "merge_v": preset["merge_v"],
                "merge_h": preset["merge_h"],
                "merge_vh": preset.get("merge_vh", False),
            })
            jobs.append((preset_name, preset_inputs, vertical_files, horizontal_files))

        if not jobs:
            selected_filter_details = []
            for preset_name in selected_presets:
                preset_data = self._get_preset_config(preset_name)
                selected_filter_details.append(
                    f"{preset_name}: {preset_data.get('folder_filter', '') or 'sem filtro'}"
                )
            messagebox.showwarning(
                "Nenhuma foto corresponde aos presets",
                "As fotos foram carregadas, mas nenhuma pasta corresponde aos filtros dos tamanhos selecionados.\n\n"
                + "\n".join(selected_filter_details)
                + "\n\nConfira o nome das pastas ou selecione 'Todas as fotos'.",
            )
            self._set_app_status("Nenhuma foto corresponde aos filtros selecionados.")
            return

        planned_jobs = []
        pending_presets = []
        cross_v_entries = []
        cross_h_entries = []

        for preset_name, preset_inputs, vertical_files, horizontal_files in jobs:
            if not self._check_memory_usage(preset_inputs["page_w"], preset_inputs["page_h"], preset_inputs["dpi"]):
                return

            margin_px = int(preset_inputs["margin_cm"] * self.CM_TO_INCH * preset_inputs["dpi"])
            batches_v = self._plan_grid_batches(
                vertical_files, preset_inputs["page_w"], preset_inputs["page_h"],
                preset_inputs["photo_w_v"], preset_inputs["photo_h_v"],
                custom_last_h=preset_inputs.get("last_page_h_v"),
                merge_enabled=preset_inputs.get("merge_v", False),
            ) if vertical_files else []
            batches_h = self._plan_grid_batches(
                horizontal_files, preset_inputs["page_w"], preset_inputs["page_h"],
                preset_inputs["photo_w_h"], preset_inputs["photo_h_h"],
                custom_last_h=preset_inputs.get("last_page_h_h"),
                merge_enabled=preset_inputs.get("merge_h", False),
            ) if horizontal_files else []

            pending_presets.append({
                "name": preset_name,
                "inputs": preset_inputs,
                "margin_px": margin_px,
                "vertical_files": vertical_files,
                "horizontal_files": horizontal_files,
                "batches_v": batches_v,
                "batches_h": batches_h,
            })
            if batches_v:
                cross_v_entries.append((preset_name, preset_inputs, batches_v[-1]))
            if batches_h:
                cross_h_entries.append((preset_name, preset_inputs, batches_h[-1]))

        # V+H tem prioridade sobre as opções individuais: une as últimas
        # grades verticais e horizontais de pelo menos dois presets distintos.
        if self.merge_presets_vh_var.get():
            cross_vh_entries = cross_v_entries + cross_h_entries
            contributing_presets = {entry[0] for entry in cross_vh_entries}
            if (cross_v_entries and cross_h_entries and len(contributing_presets) >= 2):
                combined = self._combine_last_batches_across_presets(
                    cross_vh_entries, "VH", inputs
                )
                if combined:
                    scenario, photos, combined_height = combined
                    if not self._check_memory_usage(
                        scenario["output_width_cm"], combined_height, inputs["dpi"]
                    ):
                        return
                    for preset in pending_presets:
                        if preset["batches_v"]:
                            preset["batches_v"].pop()
                        if preset["batches_h"]:
                            preset["batches_h"].pop()
                    combined_inputs = dict(
                        inputs,
                        page_w=scenario["output_width_cm"],
                        page_h=combined_height,
                    )
                    combined_margin_px = int(
                        combined_inputs["margin_cm"] * self.CM_TO_INCH * combined_inputs["dpi"]
                    )
                    planned_jobs.append((
                        self._combined_preset_filename(scenario),
                        combined_inputs,
                        combined_margin_px,
                        photos,
                        [],
                        [(scenario, photos, combined_height)],
                    ))
        else:
            # Mantém o comportamento anterior quando V+H não está marcado.
            if self.merge_presets_v_var.get() and len(cross_v_entries) >= 2:
                combined = self._combine_last_batches_across_presets(
                    cross_v_entries, "V", inputs
                )
                if combined:
                    scenario, photos, combined_height = combined
                    if not self._check_memory_usage(
                        scenario["output_width_cm"], combined_height, inputs["dpi"]
                    ):
                        return
                    for preset in pending_presets:
                        if preset["batches_v"]:
                            preset["batches_v"].pop()
                    combined_inputs = dict(
                        inputs,
                        page_w=scenario["output_width_cm"],
                        page_h=combined_height,
                    )
                    combined_margin_px = int(
                        combined_inputs["margin_cm"] * self.CM_TO_INCH * combined_inputs["dpi"]
                    )
                    planned_jobs.append((
                        self._combined_preset_filename(scenario),
                        combined_inputs,
                        combined_margin_px,
                        photos,
                        [],
                        [(scenario, photos, combined_height)],
                    ))

            if self.merge_presets_h_var.get() and len(cross_h_entries) >= 2:
                combined = self._combine_last_batches_across_presets(
                    cross_h_entries, "H", inputs
                )
                if combined:
                    scenario, photos, combined_height = combined
                    if not self._check_memory_usage(
                        scenario["output_width_cm"], combined_height, inputs["dpi"]
                    ):
                        return
                    for preset in pending_presets:
                        if preset["batches_h"]:
                            preset["batches_h"].pop()
                    combined_inputs = dict(
                        inputs,
                        page_w=scenario["output_width_cm"],
                        page_h=combined_height,
                    )
                    combined_margin_px = int(
                        combined_inputs["margin_cm"] * self.CM_TO_INCH * combined_inputs["dpi"]
                    )
                    planned_jobs.append((
                        self._combined_preset_filename(scenario),
                        combined_inputs,
                        combined_margin_px,
                        [],
                        photos,
                        [(scenario, photos, combined_height)],
                    ))

        for preset in pending_presets:
            all_batches = self._combine_last_vh_batches(
                preset["batches_v"], preset["batches_h"], preset["inputs"]
            )
            if all_batches:
                planned_jobs.append((
                    preset["name"],
                    preset["inputs"],
                    preset["margin_px"],
                    preset["vertical_files"],
                    preset["horizontal_files"],
                    all_batches,
                ))

        total_grids = sum(len(job[5]) for job in planned_jobs)
        if total_grids == 0:
            messagebox.showinfo("Impossível Salvar", "Nenhuma foto coube nas páginas dos tamanhos selecionados.")
            return

        sizes_summary = ", ".join(preset_name for preset_name, *_ in planned_jobs)
        if not messagebox.askyesno(
            "Confirmar Ação",
            f"Serão geradas {total_grids} grades nos tamanhos:\n{sizes_summary}\n\nDeseja continuar?",
        ):
            return

        try:
            if zip_output and not upload_to_drive:
                zip_work_dir = tempfile.mkdtemp(prefix="CriadorDeGrade_", dir=dest_folder)
                output_root = os.path.join(zip_work_dir, output_folder_name)
            os.makedirs(output_root, exist_ok=True)
        except Exception as error:
            if zip_work_dir:
                shutil.rmtree(zip_work_dir, ignore_errors=True)
            messagebox.showerror(
                "Erro ao preparar exportação",
                f"Não foi possível criar a pasta temporária/destino.\\n{error}",
            )
            self._set_app_status("Falha ao preparar a exportação.")
            return
        self.progress_bar["maximum"] = total_grids
        self.progress_bar["value"] = 0
        saved_count = 0

        Image.MAX_IMAGE_PIXELS = None
        try:
            for job in planned_jobs:
                preset_name, preset_inputs, margin_px, vertical_files, horizontal_files, all_batches = job
                preset_banner_count = len(vertical_files) + len(horizontal_files)
                preset_folder = os.path.join(output_root, f"{preset_name}-{preset_banner_count} Banner")
                os.makedirs(preset_folder, exist_ok=True)
                grid_counter = 1

                for grid_idx, (current_scenario, photo_slice, eff_h) in enumerate(all_batches):
                    is_last_grid = (grid_idx == len(all_batches) - 1)
                    current_inputs = dict(preset_inputs, page_h=eff_h)
                    if current_scenario.get("type") in ("joined_vh", "stacked_pdf_grids"):
                        current_inputs["page_w"] = current_scenario["output_width_cm"]
                    self._process_export_ui_events()
                    grid_image = self._draw_grid_image(current_scenario, current_inputs, photo_slice, margin_px)
                    self._process_export_ui_events()
                    
                    if (is_last_grid
                            and current_scenario.get("type") not in ("joined_vh", "stacked_pdf_grids")
                            and not preset_inputs.get("last_page_h_v")
                            and not preset_inputs.get("merge_v")):
                        config = current_scenario['config']
                        cols = config.get('cols') or (config.get('h_grid_cols') if current_scenario['type'] == 'mixed_vh' else 1)
                        rows_needed = (len(photo_slice) + cols - 1) // cols
                        if current_scenario['type'] == 'grid':
                            rotated = config.get('rotated', False)
                            slot_h = config['photoH'] if rotated else config['photoH'] + (2 * preset_inputs["margin_cm"])
                            slot_h_px = int(slot_h * self.CM_TO_INCH * preset_inputs["dpi"])
                            target_height = rows_needed * slot_h_px
                            if target_height > 0 and target_height < grid_image.height:
                                grid_image = grid_image.crop((0, 0, grid_image.width, target_height))
                        else:
                            diff = ImageChops.difference(grid_image, Image.new(grid_image.mode, grid_image.size, "white"))
                            bbox = diff.getbbox()
                            if bbox:
                                left, upper, right, lower = bbox
                                margin_pad = int(margin_px * 0.5)
                                new_lower = min(grid_image.height, lower + margin_pad)
                                grid_image = grid_image.crop((0, 0, grid_image.width, new_lower))

                    # Recorta as áreas brancas sem foto em todas as grades, não só na última.
                    grid_image = self._crop_grid_whitespace(grid_image)

                    save_path = os.path.join(preset_folder, f"grade_{grid_counter:03d}.jpeg")
                    if grid_image.mode in ("RGBA", "P"):
                        grid_image = grid_image.convert("RGB")
                    grid_image.save(save_path, "JPEG", quality=95,
                                     dpi=(current_inputs["dpi"], current_inputs["dpi"]), optimize=True)
                    grid_counter += 1
                    saved_count += 1
                    self.progress_bar.step(1)
                    self.summary_label.config(text=f"Salvando grade {saved_count} de {total_grids}...")
                    self._process_export_ui_events()

            if zip_output and upload_to_drive:
                # ZIP temporário com nome limpo; no PC ficam somente as pastas JPEG.
                zip_temp_dir = tempfile.mkdtemp(prefix="DriveJPEG_")
                zip_path = os.path.join(
                    zip_temp_dir, f"{root_name} {total_banners} Banner.zip"
                )
                try:
                    zip_started = time.perf_counter()
                    self._create_zip_from_folder(output_root, zip_path)
                    self.gdrive_last_zip_elapsed = time.perf_counter() - zip_started
                    drive_link = self._upload_zip_to_google_drive(zip_path)
                    final_summary = (
                        f"{saved_count} grades JPEG salvas normalmente em pastas no computador:\n{output_root}"
                        "\n\nZIP enviado ao Google Drive com nome "
                        f"{root_name} {total_banners} Banner.zip "
                        "(qualquer pessoa com o link pode visualizar):"
                        f"\n{drive_link}\n\nO link foi copiado para a área de transferência."
                        f"\n\nTempo de criação do ZIP: {self.gdrive_last_zip_elapsed:.1f} segundos."
                        f"\nTempo de upload ao Google Drive: {self.gdrive_last_upload_elapsed:.1f} segundos."
                    )
                    self._set_app_status("Pastas JPEG preservadas; ZIP enviado ao Google Drive.")
                except Exception as drive_error:
                    final_summary = (
                        f"{saved_count} grades JPEG salvas normalmente em pastas no computador:\n{output_root}"
                        "\n\nO envio do ZIP ao Google Drive falhou: " + str(drive_error)
                    )
                    self._set_app_status("JPEGs salvos em pastas; falha no envio ao Google Drive.")
                finally:
                    shutil.rmtree(zip_temp_dir, ignore_errors=True)
            elif zip_output:
                self._create_zip_from_folder(output_root, zip_path)
                final_summary = (
                    f"{saved_count} grades compactadas em ZIP com sucesso:\n{zip_path}"
                )
                self._set_app_status("ZIP criado com sucesso.")
            else:
                final_summary = f"{saved_count} grades salvas com sucesso em:\n{output_root}"
            self.summary_label.config(text=final_summary)
            messagebox.showinfo("Sucesso", final_summary)
        except Exception as e:
            messagebox.showerror("Erro ao Salvar", f"Falha ao salvar as grades.\nErro: {e}")
        finally:
            Image.MAX_IMAGE_PIXELS = self.ORIGINAL_MAX_IMAGE_PIXELS
            self.progress_bar["value"] = 0
            if zip_work_dir:
                shutil.rmtree(zip_work_dir, ignore_errors=True)

if __name__ == "__main__":
    # Define a identidade antes de criar a janela (HWND), para a barra
    # de tarefas do Windows associar corretamente o ícone ao aplicativo.
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "CriadorDeGrade.Fotos.Desktop"
            )
        except (AttributeError, OSError) as error:
            print(f"Não foi possível definir a identidade do aplicativo: {error}")

    root = ttk.Window(themename="darkly")
    app = GridMakerApp(root)
    root.mainloop()