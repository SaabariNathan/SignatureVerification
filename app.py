from __future__ import annotations

import shutil
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

from database import (
    add_signature,
    create_user,
    get_user,
    init_db,
    list_users,
    list_user_signatures,
    list_user_signature_records,
    update_user,
    delete_user,
    update_signature,
    delete_signature,
)
from verifier import MATCH_THRESHOLD, verify_against_database, VerificationResult

BASE = Path(__file__).resolve().parent
CAPTURE_DIR = BASE / "data" / "captures"
CAPTURE_DIR.mkdir(parents=True, exist_ok=True)

IMAGE_TYPES = [("Image files", "*.png *.jpg *.jpeg *.bmp *.tif *.tiff"), ("All files", "*.*")]


class CameraDialog(tk.Toplevel):
    """Simple OpenCV webcam capture window."""

    def __init__(self, parent: "SignatureApp"):
        super().__init__(parent)
        self.parent = parent
        self.title("Camera - Capture Signature")
        self.geometry("760x620")
        self.protocol("WM_DELETE_WINDOW", self.close)

        self.preview = ttk.Label(self, text="Starting camera...")
        self.preview.pack(fill="both", expand=True, padx=15, pady=15)
        controls = ttk.Frame(self, padding=10)
        controls.pack(fill="x")
        ttk.Button(controls, text="Capture", command=self.capture).pack(side="left", padx=5)
        ttk.Button(controls, text="Close", command=self.close).pack(side="left", padx=5)

        self.cap = None
        self.photo = None
        self.last_frame = None
        self._start_camera()

    def _start_camera(self):
        try:
            import cv2
            self.cv2 = cv2
            self.cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
            if not self.cap.isOpened():
                self.cap.release()
                self.cap = cv2.VideoCapture(0)
            if not self.cap.isOpened():
                raise RuntimeError("Camera could not be opened. Check webcam permission and connection.")
            self.after(50, self._update)
        except Exception as exc:
            messagebox.showerror("Camera Error", str(exc), parent=self)
            self.destroy()

    def _update(self):
        if not self.winfo_exists() or self.cap is None:
            return
        ok, frame = self.cap.read()
        if ok:
            self.last_frame = frame.copy()
            frame_rgb = self.cv2.cvtColor(frame, self.cv2.COLOR_BGR2RGB)
            image = Image.fromarray(frame_rgb)
            # Keep the preview responsive without huge memory use.
            image.thumbnail((720, 500), Image.Resampling.LANCZOS)
            self.photo = ImageTk.PhotoImage(image)
            self.preview.configure(image=self.photo, text="")
        self.after(30, self._update)

    def capture(self):
        if self.last_frame is None:
            messagebox.showwarning("Capture", "Camera frame is not ready yet.", parent=self)
            return
        stamp = __import__("datetime").datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        path = CAPTURE_DIR / f"camera_{stamp}.png"
        if not self.cv2.imwrite(str(path), self.last_frame):
            messagebox.showerror("Capture", "Could not save captured image.", parent=self)
            return
        parent_mode = getattr(self.parent, "mode", "scan")
        if parent_mode == "register":
            self.parent.on_registration_image(str(path))
        elif parent_mode == "manage":
            self.parent.on_manage_signature_image(str(path), getattr(self.parent, "manage_camera_action", "add"))
        else:
            self.parent.on_image_selected(str(path))
        self.close()

    def close(self):
        if self.cap is not None:
            self.cap.release()
            self.cap = None
        self.destroy()


class SignatureApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Real-Time Signature Verification System")
        self.geometry("1050x720")
        self.minsize(900, 620)
        init_db()

        self.selected_image: str | None = None
        self.preview_photo = None
        self.current_result: VerificationResult | None = None
        self.registration_images: list[str] = []
        self.mode = "scan"
        self._build_scan_screen()

    def clear(self):
        for widget in self.winfo_children():
            widget.destroy()

    def header(self, parent, title: str, subtitle: str):
        top = ttk.Frame(parent)
        top.pack(fill="x", pady=(0, 15))
        ttk.Label(top, text=title, font=("Segoe UI", 22, "bold")).pack(anchor="w")
        ttk.Label(top, text=subtitle, foreground="#555").pack(anchor="w", pady=(3, 0))

    def _build_scan_screen(self):
        self.mode = "scan"
        self.clear()
        outer = ttk.Frame(self, padding=25)
        outer.pack(fill="both", expand=True)
        self.header(
            outer,
            "REAL-TIME SIGNATURE VERIFICATION",
            "Import a signature image or capture one from the camera. The system searches registered signatures automatically.",
        )

        toolbar = ttk.Frame(outer)
        toolbar.pack(fill="x", pady=(0, 15))
        ttk.Button(toolbar, text="Import Signature Image", command=self.choose_image).pack(side="left", padx=(0, 8))
        ttk.Button(toolbar, text="Take from Camera", command=self.open_camera).pack(side="left", padx=8)
        ttk.Button(toolbar, text="Register New Signature", command=self._build_register).pack(side="left", padx=8)
        ttk.Button(toolbar, text="Registered Users", command=self._show_users).pack(side="left", padx=8)

        body = ttk.Frame(outer)
        body.pack(fill="both", expand=True)

        left = ttk.LabelFrame(body, text="Signature to Scan", padding=15)
        left.pack(side="left", fill="both", expand=True, padx=(0, 10))
        self.image_label = ttk.Label(left, text="No image selected\n\nImport an image or use the camera", anchor="center", justify="center")
        self.image_label.pack(fill="both", expand=True)

        right = ttk.LabelFrame(body, text="Analysis", padding=20)
        right.pack(side="right", fill="both", expand=True, padx=(10, 0))
        self.status_var = tk.StringVar(value="READY - Waiting for signature")
        self.match_var = tk.StringVar(value="Matched signer: --")
        self.score_var = tk.StringVar(value="Similarity: --")
        self.detail_var = tk.StringVar(value="Registered references: --")
        self.explain_var = tk.StringVar(value="")

        ttk.Label(right, textvariable=self.status_var, font=("Segoe UI", 18, "bold"), wraplength=400).pack(anchor="w", pady=(10, 25))
        ttk.Label(right, textvariable=self.match_var, font=("Segoe UI", 14)).pack(anchor="w", pady=8)
        ttk.Label(right, textvariable=self.score_var, font=("Segoe UI", 14)).pack(anchor="w", pady=8)
        ttk.Label(right, textvariable=self.detail_var, wraplength=400).pack(anchor="w", pady=8)
        ttk.Label(
            right, textvariable=self.explain_var, wraplength=400, justify="left"
        ).pack(anchor="w", pady=(6, 8))
        ttk.Separator(right).pack(fill="x", pady=20)
        ttk.Label(
            right,
            text="How it works:\n1. Normalize the signature image.\n2. Compare its shape and stroke distribution with every registered reference.\n3. Return the strongest match.\n4. If no reference passes the threshold, ask whether to register it.",
            justify="left",
            wraplength=420,
        ).pack(anchor="w")

        ttk.Button(right, text="SCAN & ANALYSE", command=self.scan_selected).pack(fill="x", pady=(25, 8))
        ttk.Button(right, text="Register this scanned signature", command=self.register_selected).pack(fill="x", pady=8)

        ttk.Label(
            outer,
            text="College project / educational use. Signature verification should not be treated as legal identity proof.",
            foreground="#666",
        ).pack(anchor="w", pady=(12, 0))

        if self.selected_image:
            self._display_image(self.selected_image)

    def choose_image(self):
        path = filedialog.askopenfilename(title="Select Signature Image", filetypes=IMAGE_TYPES)
        if path:
            self.on_image_selected(path)

    def open_camera(self):
        CameraDialog(self)

    def on_image_selected(self, path: str):
        self.selected_image = path
        if self.mode != "scan":
            return
        self._display_image(path)
        self.status_var.set("IMAGE READY - Click SCAN & ANALYSE")
        self.match_var.set("Matched signer: --")
        self.score_var.set("Similarity: --")
        self.detail_var.set(f"Selected: {Path(path).name}")
        self.explain_var.set("")

    def _display_image(self, path: str):
        try:
            image = Image.open(path).convert("RGB")
            image.thumbnail((470, 470), Image.Resampling.LANCZOS)
            self.preview_photo = ImageTk.PhotoImage(image)
            if hasattr(self, "image_label"):
                self.image_label.configure(image=self.preview_photo, text="")
        except Exception as exc:
            messagebox.showerror("Image Error", str(exc), parent=self)

    def scan_selected(self):
        if not self.selected_image:
            messagebox.showwarning("Scan", "Please import a signature image or capture one from the camera.")
            return
        try:
            self.status_var.set("ANALYSING...")
            self.update_idletasks()
            result = verify_against_database(self.selected_image)
            self.current_result = result
            threshold_pct = MATCH_THRESHOLD * 100
            if result.matched:
                self.status_var.set("MATCH FOUND - SIGNATURE MATCHED")
                self.match_var.set(f"Matched signer: {result.user_name}")
                self.score_var.set(f"Similarity: {result.score * 100:.2f}%")
                self.detail_var.set(
                    f"Compared against {result.references_checked} registered reference image(s)."
                )
                reference_name = Path(result.best_reference).name if result.best_reference else "--"
                self.explain_var.set(
                    f"Best reference: {reference_name}\n"
                    f"Decision: {result.score * 100:.2f}% meets the {threshold_pct:.0f}% verification threshold."
                )
            else:
                self.status_var.set("NO MATCH FOUND")
                candidate = result.best_candidate_name or "None"
                self.match_var.set(f"Best candidate: {candidate}")
                self.score_var.set(f"Best similarity: {result.score * 100:.2f}%")
                self.detail_var.set(f"Compared against {result.references_checked} registered reference image(s).")
                if result.best_reference:
                    self.explain_var.set(
                        f"Best reference checked: {Path(result.best_reference).name}\n"
                        f"Decision: {result.score * 100:.2f}% is below the {threshold_pct:.0f}% verification threshold. "
                        "Therefore the system does not confirm a match and asks whether to register the signature."
                    )
                else:
                    self.explain_var.set(
                        "Decision: No registered reference signature was available for comparison."
                    )
                answer = messagebox.askyesno(
                    "Signature not registered",
                    "No registered signature matched this scan.\n\nWould you like to register this signature now?",
                    parent=self,
                )
                if answer:
                    self.register_selected()
        except Exception as exc:
            messagebox.showerror("Verification Error", str(exc), parent=self)
            self.status_var.set("ERROR - Verification failed")

    def register_selected(self):
        if not self.selected_image:
            messagebox.showwarning("Register", "Select or capture a signature first.")
            return
        self.registration_images = [self.selected_image]
        self._build_register(preselected=self.selected_image)

    def _build_register(self, preselected: str | None = None):
        self.mode = "register"
        self.clear()
        outer = ttk.Frame(self, padding=25)
        outer.pack(fill="both", expand=True)
        self.header(
            outer,
            "REGISTER A NEW SIGNATURE",
            "Register one or more genuine signature samples. Three samples are recommended for better real-time matching.",
        )

        form = ttk.Frame(outer)
        form.pack(fill="x", pady=10)
        ttk.Label(form, text="Person name / ID").grid(row=0, column=0, sticky="w", pady=8)
        self.reg_user = ttk.Entry(form, width=35)
        self.reg_user.grid(row=0, column=1, sticky="w", pady=8)
        ttk.Label(form, text="Password (optional)").grid(row=1, column=0, sticky="w", pady=8)
        self.reg_password = ttk.Entry(form, width=35, show="*")
        self.reg_password.grid(row=1, column=1, sticky="w", pady=8)

        list_frame = ttk.LabelFrame(outer, text="Reference signatures", padding=15)
        list_frame.pack(fill="both", expand=True, pady=15)
        self.reg_list = tk.Listbox(list_frame, height=10)
        self.reg_list.pack(side="left", fill="both", expand=True)
        actions = ttk.Frame(list_frame)
        actions.pack(side="right", fill="y", padx=(15, 0))
        ttk.Button(actions, text="Import Image", command=self.add_registration_image).pack(fill="x", pady=5)
        ttk.Button(actions, text="Camera Capture", command=self.add_registration_camera).pack(fill="x", pady=5)
        ttk.Button(actions, text="Remove Selected", command=self.remove_registration_image).pack(fill="x", pady=5)
        ttk.Button(actions, text="Clear", command=self.clear_registration_images).pack(fill="x", pady=5)

        buttons = ttk.Frame(outer)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="REGISTER", command=self.save_registration).pack(side="left", padx=(0, 10))
        ttk.Button(buttons, text="Back", command=self._build_scan_screen).pack(side="left")

        if preselected:
            self.registration_images = [preselected]
        self.refresh_registration_list()

    def refresh_registration_list(self):
        if not hasattr(self, "reg_list"):
            return
        self.reg_list.delete(0, tk.END)
        for p in self.registration_images:
            self.reg_list.insert(tk.END, p)

    def add_registration_image(self):
        path = filedialog.askopenfilename(title="Select Genuine Signature", filetypes=IMAGE_TYPES)
        if path:
            self.registration_images.append(path)
            self.refresh_registration_list()

    def add_registration_camera(self):
        CameraDialog(self)

    def on_registration_image(self, path: str):
        self.registration_images.append(path)
        if hasattr(self, "reg_list"):
            self.refresh_registration_list()

    def remove_registration_image(self):
        selection = self.reg_list.curselection()
        if selection:
            del self.registration_images[selection[0]]
            self.refresh_registration_list()

    def clear_registration_images(self):
        self.registration_images = []
        self.refresh_registration_list()

    def save_registration(self):
        username = self.reg_user.get().strip()
        if not username:
            messagebox.showwarning("Register", "Enter the person's name or ID.")
            return
        if not self.registration_images:
            messagebox.showwarning("Register", "Add at least one genuine signature image.")
            return
        if get_user(username):
            messagebox.showwarning("Register", "This person is already registered. Use another name/ID or add signatures to the existing person from the database module.")
            return
        try:
            user_id = create_user(username, self.reg_password.get())
            copied = 0
            user_dir = BASE / "data" / "signatures" / str(user_id)
            user_dir.mkdir(parents=True, exist_ok=True)
            for index, source in enumerate(self.registration_images, start=1):
                src = Path(source)
                destination = user_dir / f"reference_{index}{src.suffix.lower() or '.png'}"
                shutil.copy2(src, destination)
                add_signature(user_id, str(destination))
                copied += 1
            messagebox.showinfo(
                "Registration complete",
                f"Registered {username} with {copied} reference signature(s).\n\nYou can now return to scanning and test a new signature.",
                parent=self,
            )
            self.selected_image = self.registration_images[0]
            self._build_scan_screen()
        except Exception as exc:
            messagebox.showerror("Registration Error", str(exc), parent=self)

    def _show_users(self):
        win = tk.Toplevel(self)
        win.title("Registered Users - Manage Signatures")
        win.geometry("760x430")
        win.transient(self)
        win.grab_set()

        frame = ttk.Frame(win, padding=18)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="REGISTERED USERS", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(frame, text="Select a person to edit their details, add/replace/delete signatures, or delete the user.", foreground="#555").pack(anchor="w", pady=(3, 12))

        columns = ("id", "username", "count")
        tree = ttk.Treeview(frame, columns=columns, show="headings", height=12)
        tree.heading("id", text="ID")
        tree.heading("username", text="Person Name / ID")
        tree.heading("count", text="Signatures")
        tree.column("id", width=70, anchor="center")
        tree.column("username", width=420)
        tree.column("count", width=120, anchor="center")
        tree.pack(fill="both", expand=True)

        def refresh():
            for item in tree.get_children():
                tree.delete(item)
            for user in list_users():
                tree.insert("", "end", iid=str(user["id"]), values=(user["id"], user["username"], user["signature_count"]))

        def selected_user_id() -> int | None:
            selection = tree.selection()
            if not selection:
                messagebox.showwarning("Users", "Select a registered user first.", parent=win)
                return None
            return int(selection[0])

        def manage_selected():
            uid = selected_user_id()
            if uid is not None:
                self._open_user_editor(uid, win, refresh)

        def remove_selected():
            uid = selected_user_id()
            if uid is None:
                return
            user = next((u for u in list_users() if int(u["id"]) == uid), None)
            if not user:
                return
            answer = messagebox.askyesno(
                "Delete Registered User",
                f"Delete user '{user['username']}' and all {user['signature_count']} registered signature(s)?\n\nThis cannot be undone.",
                parent=win,
            )
            if not answer:
                return
            try:
                signature_dir = BASE / "data" / "signatures" / str(uid)
                delete_user(uid)
                if signature_dir.exists():
                    shutil.rmtree(signature_dir, ignore_errors=True)
                refresh()
                messagebox.showinfo("Deleted", "Registered user deleted successfully.", parent=win)
            except Exception as exc:
                messagebox.showerror("Delete Error", str(exc), parent=win)

        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", pady=(12, 0))
        ttk.Button(buttons, text="Edit / Manage Signatures", command=manage_selected).pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text="Delete User", command=remove_selected).pack(side="left", padx=8)
        ttk.Button(buttons, text="Refresh", command=refresh).pack(side="left", padx=8)
        ttk.Button(buttons, text="Close", command=win.destroy).pack(side="right")

        tree.bind("<Double-1>", lambda _event: manage_selected())
        refresh()

    def _open_user_editor(self, user_id: int, parent_win: tk.Toplevel, refresh_users):
        user = None
        for item in list_users():
            if int(item["id"]) == int(user_id):
                user = item
                break
        if not user:
            messagebox.showerror("User", "User not found.", parent=parent_win)
            return

        win = tk.Toplevel(self)
        win.title(f"Manage User - {user['username']}")
        win.geometry("900x600")
        win.transient(parent_win)
        win.grab_set()
        self.mode = "manage"
        self.manage_user_id = int(user_id)
        self.manage_parent_window = win
        self.manage_camera_action = "add"

        outer = ttk.Frame(win, padding=20)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="EDIT REGISTERED USER", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(outer, text="Change the person's name/ID, replace an existing reference, add more signatures, or delete a reference.", foreground="#555").pack(anchor="w", pady=(2, 14))

        form = ttk.Frame(outer)
        form.pack(fill="x")
        ttk.Label(form, text="Person name / ID").grid(row=0, column=0, sticky="w", pady=6)
        name_var = tk.StringVar(value=user["username"])
        name_entry = ttk.Entry(form, textvariable=name_var, width=35)
        name_entry.grid(row=0, column=1, sticky="w", pady=6)
        ttk.Label(form, text="New password (optional)").grid(row=1, column=0, sticky="w", pady=6)
        pwd_var = tk.StringVar()
        pwd_entry = ttk.Entry(form, textvariable=pwd_var, width=35, show="*")
        pwd_entry.grid(row=1, column=1, sticky="w", pady=6)

        list_frame = ttk.LabelFrame(outer, text="Registered signature references", padding=12)
        list_frame.pack(fill="both", expand=True, pady=15)
        sig_list = tk.Listbox(list_frame, height=12)
        sig_list.pack(side="left", fill="both", expand=True)
        side = ttk.Frame(list_frame)
        side.pack(side="right", fill="y", padx=(12, 0))

        def get_records():
            return list_user_signature_records(user_id)

        def refresh_sigs():
            sig_list.delete(0, tk.END)
            records = get_records()
            for index, record in enumerate(records, start=1):
                sig_list.insert(tk.END, f"{index}. {Path(record['image_path']).name}")
            return records

        def add_from_file():
            path = filedialog.askopenfilename(parent=win, title="Add Genuine Signature", filetypes=IMAGE_TYPES)
            if path:
                self._add_managed_signature(user_id, path, win)
                refresh_sigs()
                refresh_users()

        def replace_signature_with_file(path: str | None = None):
            selection = sig_list.curselection()
            if not selection:
                messagebox.showwarning("Replace Signature", "Select a registered signature first.", parent=win)
                return
            records = get_records()
            record = records[selection[0]]
            if not path:
                path = filedialog.askopenfilename(parent=win, title="Choose Replacement Signature", filetypes=IMAGE_TYPES)
            if not path:
                return
            try:
                old_path = Path(record["image_path"])
                suffix = Path(path).suffix.lower() or ".png"
                new_path = old_path.with_name(f"reference_{record['id']}{suffix}")
                shutil.copy2(path, new_path)
                update_signature(record["id"], str(new_path))
                if old_path != new_path and old_path.exists():
                    old_path.unlink()
                refresh_sigs()
                refresh_users()
                messagebox.showinfo("Signature Updated", "Selected registered signature replaced successfully.", parent=win)
            except Exception as exc:
                messagebox.showerror("Replace Error", str(exc), parent=win)

        def delete_selected():
            selection = sig_list.curselection()
            if not selection:
                messagebox.showwarning("Delete Signature", "Select a registered signature first.", parent=win)
                return
            records = get_records()
            record = records[selection[0]]
            if len(records) <= 1:
                messagebox.showwarning("Delete Signature", "A user must keep at least one registered signature. Delete the user instead if needed.", parent=win)
                return
            answer = messagebox.askyesno("Delete Signature", f"Delete '{Path(record['image_path']).name}'?\n\nThis cannot be undone.", parent=win)
            if not answer:
                return
            try:
                path = Path(record["image_path"])
                delete_signature(record["id"])
                if path.exists():
                    path.unlink()
                refresh_sigs()
                refresh_users()
                messagebox.showinfo("Deleted", "Registered signature deleted.", parent=win)
            except Exception as exc:
                messagebox.showerror("Delete Error", str(exc), parent=win)

        ttk.Button(side, text="Add Signature", command=add_from_file).pack(fill="x", pady=5)
        def camera_add():
            self.manage_camera_action = "add"
            CameraDialog(self)
        def camera_replace():
            if not sig_list.curselection():
                messagebox.showwarning("Replace Signature", "Select a registered signature first.", parent=win)
                return
            self.manage_camera_action = "replace"
            CameraDialog(self)
        ttk.Button(side, text="Camera Add", command=camera_add).pack(fill="x", pady=5)
        ttk.Button(side, text="Replace with Image", command=replace_signature_with_file).pack(fill="x", pady=5)
        ttk.Button(side, text="Camera Replace", command=camera_replace).pack(fill="x", pady=5)
        ttk.Button(side, text="Delete Selected", command=delete_selected).pack(fill="x", pady=5)

        bottom = ttk.Frame(outer)
        bottom.pack(fill="x")
        def save_user_changes():
            new_name = name_var.get().strip()
            if not new_name:
                messagebox.showwarning("Save", "Person name / ID is required.", parent=win)
                return
            existing = get_user(new_name)
            if existing and int(existing["id"]) != user_id:
                messagebox.showwarning("Save", "Another registered user already has this name / ID.", parent=win)
                return
            try:
                new_password = pwd_var.get()
                update_user(user_id, new_name, new_password if new_password else None)
                refresh_users()
                messagebox.showinfo("Saved", "User details updated successfully.", parent=win)
            except Exception as exc:
                messagebox.showerror("Save Error", str(exc), parent=win)

        ttk.Button(bottom, text="SAVE USER CHANGES", command=save_user_changes).pack(side="left", padx=(0, 8))
        ttk.Button(bottom, text="Close", command=lambda: self._close_user_editor(win)).pack(side="left")

        self.manage_sig_list = sig_list
        self.refresh_sigs_for_manage = refresh_sigs
        refresh_sigs()

    def _close_user_editor(self, win):
        try:
            win.grab_release()
        except tk.TclError:
            pass
        if win.winfo_exists():
            win.destroy()
        self.mode = "scan"
        self.manage_user_id = None

    def _add_managed_signature(self, user_id: int, source_path: str, parent_win: tk.Toplevel):
        try:
            records = list_user_signature_records(user_id)
            user_dir = BASE / "data" / "signatures" / str(user_id)
            user_dir.mkdir(parents=True, exist_ok=True)
            next_index = len(records) + 1
            src = Path(source_path)
            destination = user_dir / f"reference_{next_index}{src.suffix.lower() or '.png'}"
            shutil.copy2(src, destination)
            add_signature(user_id, str(destination))
            messagebox.showinfo("Signature Added", "Additional registered signature added successfully.", parent=parent_win)
        except Exception as exc:
            messagebox.showerror("Add Signature Error", str(exc), parent=parent_win)

    def on_manage_signature_image(self, path: str, action: str = "add"):
        user_id = getattr(self, "manage_user_id", None)
        win = getattr(self, "manage_parent_window", None)
        if not user_id or win is None or not win.winfo_exists():
            return
        if action == "replace":
            sig_list = getattr(self, "manage_sig_list", None)
            if sig_list is None or not sig_list.curselection():
                messagebox.showwarning("Replace Signature", "Select a registered signature first.", parent=win)
                return
            records = list_user_signature_records(user_id)
            record = records[sig_list.curselection()[0]]
            try:
                old_path = Path(record["image_path"])
                suffix = Path(path).suffix.lower() or ".png"
                new_path = old_path.with_name(f"reference_{record['id']}{suffix}")
                shutil.copy2(path, new_path)
                update_signature(record["id"], str(new_path))
                if old_path != new_path and old_path.exists():
                    old_path.unlink()
                messagebox.showinfo("Signature Updated", "Selected registered signature replaced successfully.", parent=win)
            except Exception as exc:
                messagebox.showerror("Replace Error", str(exc), parent=win)
        else:
            self._add_managed_signature(user_id, path, win)
        refresh = getattr(self, "refresh_sigs_for_manage", None)
        if refresh:
            refresh()



if __name__ == "__main__":
    app = SignatureApp()
    app.mainloop()
