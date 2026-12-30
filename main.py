import tkinter as tk
from tkinter import messagebox, filedialog, simpledialog, ttk

from datetime import datetime, timezone, timedelta
from pathlib import Path

# SecureShare logo and application icon files
APP_DIRECTORY = Path(__file__).resolve().parent
LOGO_PATH = APP_DIRECTORY / "SecureShare_Logo_Transparent.webp"
APP_ICON_PATH = APP_DIRECTORY / "secureshare.ico"

from PIL import Image, ImageTk, ImageOps

from database import (
    create_database,
    register_user,
    verify_user,
    get_user_private_key,
    get_activity_history,
    get_account_information,
    get_user_by_secure_share_id,
    change_user_password
)

from file_manager import (
    upload_file,
    get_uploaded_files,
    share_file,
    get_received_files,
    download_shared_file,
    view_shared_file,
    get_my_shared_files,
    revoke_file_access
)


# Application colors
BG = "#EEF3F8"
WHITE = "#FFFFFF"
NAVY = "#17365D"
BLUE = "#245B91"
LIGHT_BLUE = "#E5EDF6"
TEXT = "#263445"
MUTED = "#667586"
BORDER = "#DCE4ED"


# Pakistan Standard Time (UTC+5)
PAKISTAN_TIME = timezone(
    timedelta(hours=5),
    name="PKT"
)


# Main window
root = tk.Tk()
root.title("SecureShare - Secure File Sharing System")
root.geometry("1000x650")
root.minsize(800, 550)
root.configure(bg=BG)


def load_secure_share_logo(size):

    if not LOGO_PATH.exists():
        print("SecureShare logo file was not found:", LOGO_PATH)
        return None

    try:

        logo = Image.open(LOGO_PATH).convert("RGBA")
        logo.thumbnail(
            (size, size),
            Image.Resampling.LANCZOS
        )

        return ImageTk.PhotoImage(logo)

    except (OSError, tk.TclError) as error:

        print("SecureShare logo loading error:", error)
        return None


def set_application_icon():

    global application_icon_image

    # Use the Windows ICO file when it is available.
    if APP_ICON_PATH.exists():

        try:
            root.iconbitmap(default=str(APP_ICON_PATH))
            return

        except tk.TclError as error:
            print("ICO application icon error:", error)

    # Use the transparent logo as a fallback on other systems.
    if LOGO_PATH.exists():

        try:

            icon_image = Image.open(LOGO_PATH).convert("RGBA")
            icon_image.thumbnail(
                (64, 64),
                Image.Resampling.LANCZOS
            )

            application_icon_image = ImageTk.PhotoImage(icon_image)
            root.iconphoto(True, application_icon_image)

        except (OSError, tk.TclError) as error:

            print("Application icon loading error:", error)


# Common table design
table_style = ttk.Style(root)

table_style.theme_use("clam")

table_style.configure(
    "SecureShare.Treeview",
    background=WHITE,
    foreground=TEXT,
    fieldbackground=WHITE,
    font=("Segoe UI", 10),
    rowheight=40,
    borderwidth=0,
    relief="flat"
)

table_style.configure(
    "SecureShare.Treeview.Heading",
    background=LIGHT_BLUE,
    foreground=NAVY,
    font=("Segoe UI", 10, "bold"),
    relief="flat",
    padding=(12, 10)
)

table_style.map(
    "SecureShare.Treeview",
    background=[("selected", "#D9E8F6")],
    foreground=[("selected", NAVY)]
)


# Screen variables
username_entry = None
password_entry = None
confirm_entry = None

dashboard_content = None
dashboard_canvas = None

nav_buttons = {}

current_username = ""
current_private_key = None

# Keep image references in memory so Tkinter continues displaying them
login_background_image = None
login_logo_image = None
dashboard_logo_image = None
application_icon_image = None


# Set the application icon before displaying the first screen.
set_application_icon()


# Button design
def make_button(parent, text, command, primary=True):

    if primary:
        bg_color = BLUE
        fg_color = WHITE
        active_color = "#1B4B78"
    else:
        bg_color = LIGHT_BLUE
        fg_color = NAVY
        active_color = "#D5E2F0"

    return tk.Button(
        parent,
        text=text,
        command=command,
        bg=bg_color,
        fg=fg_color,
        activebackground=active_color,
        activeforeground=fg_color,
        font=("Segoe UI", 10, "bold"),
        relief="flat",
        bd=0,
        padx=12,
        pady=10,
        cursor="hand2"
    )


# Entry field design
def make_entry(parent, show=None):

    entry = tk.Entry(
        parent,
        font=("Segoe UI", 11),
        bg="#F8FAFC",
        fg=TEXT,
        relief="flat",
        bd=0,
        highlightthickness=1,
        highlightbackground=BORDER,
        highlightcolor=BLUE,
        show=show
    )

    entry.pack(fill="x", ipady=9, pady=(5, 12))

    return entry


# Styled dropdown used in the Share Files section
def make_styled_dropdown(parent, variable, options, default_value, pady=(5, 18)):

    options = list(options)
    variable.set(default_value)

    # Outer frame gives the field a clear light border
    dropdown_border = tk.Frame(
        parent,
        bg="#C9D7E5",
        padx=1,
        pady=1
    )

    dropdown_border.pack(
        anchor="w",
        padx=22,
        fill="x",
        pady=pady
    )

    # Main field
    dropdown_field = tk.Frame(
        dropdown_border,
        bg="#F8FAFC",
        height=48
    )

    dropdown_field.pack(fill="x")
    dropdown_field.pack_propagate(False)

    popup_reference = {"window": None}

    def close_dropdown():

        popup = popup_reference["window"]
        popup_reference["window"] = None

        if popup is not None:

            try:
                popup.destroy()
            except tk.TclError:
                pass

    def choose_option(selected_option):

        variable.set(selected_option)
        close_dropdown()

    def open_dropdown():

        # Close the menu if it is already open
        if popup_reference["window"] is not None:
            close_dropdown()
            return

        if not options:
            return

        dropdown_border.update_idletasks()

        popup = tk.Toplevel(root)
        popup_reference["window"] = popup
        popup.overrideredirect(True)
        popup.configure(bg="#C9D7E5")
        popup.transient(root)

        # Add a thin border around the dropdown menu
        popup_border = tk.Frame(
            popup,
            bg="#C9D7E5",
            padx=1,
            pady=1
        )

        popup_border.pack(fill="both", expand=True)

        popup_content = tk.Frame(
            popup_border,
            bg=WHITE
        )

        popup_content.pack(fill="both", expand=True)

        row_height = 44
        max_visible_rows = 6
        visible_rows = min(len(options), max_visible_rows)

        # Use a scrollable area when there are many options
        if len(options) > max_visible_rows:

            options_area = tk.Frame(
                popup_content,
                bg=WHITE
            )

            options_area.pack(fill="both", expand=True)

            options_canvas = tk.Canvas(
                options_area,
                bg=WHITE,
                height=visible_rows * row_height,
                highlightthickness=0,
                bd=0
            )

            options_scrollbar = ttk.Scrollbar(
                options_area,
                orient="vertical",
                command=options_canvas.yview
            )

            options_canvas.configure(
                yscrollcommand=options_scrollbar.set
            )

            options_canvas.pack(
                side="left",
                fill="both",
                expand=True
            )

            options_scrollbar.pack(
                side="right",
                fill="y"
            )

            options_frame = tk.Frame(
                options_canvas,
                bg=WHITE
            )

            canvas_window = options_canvas.create_window(
                (0, 0),
                window=options_frame,
                anchor="nw"
            )

            def update_options_scroll_region(event=None):

                options_canvas.configure(
                    scrollregion=options_canvas.bbox("all")
                )

            def resize_options_frame(event):

                options_canvas.itemconfigure(
                    canvas_window,
                    width=event.width
                )

            options_frame.bind(
                "<Configure>",
                update_options_scroll_region
            )

            options_canvas.bind(
                "<Configure>",
                resize_options_frame
            )

            def scroll_options(event):

                if event.delta > 0:
                    options_canvas.yview_scroll(-1, "units")
                elif event.delta < 0:
                    options_canvas.yview_scroll(1, "units")

                return "break"

            options_canvas.bind(
                "<MouseWheel>",
                scroll_options
            )

        else:

            options_frame = tk.Frame(
                popup_content,
                bg=WHITE
            )

            options_frame.pack(fill="both", expand=True)

        # Create roomy option rows with a light divider between them
        for index, option in enumerate(options):

            option_button = tk.Button(
                options_frame,
                text=option,
                command=lambda selected=option: choose_option(selected),
                font=("Segoe UI", 10),
                bg=WHITE,
                fg=TEXT,
                activebackground="#EEF4FA",
                activeforeground=NAVY,
                relief="flat",
                bd=0,
                anchor="w",
                padx=14,
                pady=11,
                cursor="hand2"
            )

            option_button.pack(fill="x")

            # Light horizontal line separates this option from the next
            if index < len(options) - 1:

                separator = tk.Frame(
                    options_frame,
                    bg="#E4EAF1",
                    height=1
                )

                separator.pack(
                    fill="x",
                    padx=10
                )

            # Add a soft hover effect to make each row easier to follow
            option_button.bind(
                "<Enter>",
                lambda event, button=option_button: button.configure(
                    bg="#EEF4FA"
                )
            )

            option_button.bind(
                "<Leave>",
                lambda event, button=option_button: button.configure(
                    bg=WHITE
                )
            )

            if len(options) > max_visible_rows:
                option_button.bind(
                    "<MouseWheel>",
                    scroll_options
                )

        # Place the menu directly below the selected field
        popup_width = max(250, dropdown_border.winfo_width())
        popup_height = visible_rows * row_height + 2

        popup_x = dropdown_border.winfo_rootx()
        popup_y = (
            dropdown_border.winfo_rooty()
            + dropdown_border.winfo_height()
        )

        screen_width = popup.winfo_screenwidth()
        screen_height = popup.winfo_screenheight()

        if popup_x + popup_width > screen_width:
            popup_x = max(0, screen_width - popup_width - 5)

        # Open above the field if there is not enough room below it
        if popup_y + popup_height > screen_height:
            popup_y = dropdown_border.winfo_rooty() - popup_height

        if popup_y < 0:
            popup_y = max(0, screen_height - popup_height - 5)

        popup.geometry(
            f"{popup_width}x{popup_height}+{popup_x}+{popup_y}"
        )

        popup.lift()
        popup.focus_force()

        # Close the menu when the user clicks or moves focus elsewhere
        def close_if_focus_moved():

            current_popup = popup_reference["window"]

            if current_popup is None:
                return

            try:
                focused_widget = current_popup.focus_get()

                if (
                    focused_widget is None
                    or not str(focused_widget).startswith(current_popup._w)
                ):
                    close_dropdown()

            except tk.TclError:
                close_dropdown()

        popup.bind(
            "<FocusOut>",
            lambda event: popup.after(100, close_if_focus_moved)
        )

        popup.bind(
            "<Escape>",
            lambda event: close_dropdown()
        )

    # Selected value field
    dropdown_button = tk.Button(
        dropdown_field,
        textvariable=variable,
        command=open_dropdown,
        font=("Segoe UI", 11),
        bg="#F8FAFC",
        fg=TEXT,
        activebackground="#EDF3F9",
        activeforeground=NAVY,
        relief="flat",
        bd=0,
        anchor="w",
        padx=14,
        pady=10,
        cursor="hand2"
    )

    dropdown_button.pack(
        side="left",
        fill="both",
        expand=True
    )

    arrow_label = tk.Label(
        dropdown_field,
        text="▾",
        font=("Segoe UI", 12, "bold"),
        bg="#F8FAFC",
        fg=MUTED,
        padx=15,
        cursor="hand2"
    )

    arrow_label.pack(
        side="right",
        fill="y"
    )

    arrow_label.bind(
        "<Button-1>",
        lambda event: open_dropdown()
    )

    # Close an open menu if this field is removed during page navigation
    dropdown_border.bind(
        "<Destroy>",
        lambda event: close_dropdown()
        if event.widget == dropdown_border else None,
        add="+"
    )

    return dropdown_border


# Clear the current screen
def clear_screen():

    global dashboard_canvas

    # Remove dashboard mouse-wheel binding
    root.unbind_all("<MouseWheel>")
    root.unbind_all("<TouchpadScroll>")

    dashboard_canvas = None

    for widget in root.winfo_children():
        widget.destroy()


# Login screen
def show_login():

    global username_entry, password_entry
    global current_private_key, current_username
    global login_background_image, login_logo_image

    # Clear active user session
    current_private_key = None
    current_username = ""

    clear_screen()

    page = tk.Frame(root, bg=BG)
    page.pack(fill="both", expand=True)

    # Login background image
    background_path = (
        Path(__file__).resolve().parent
        / "secureshare_login_background_fit.png"
    )

    if background_path.exists():

        try:
            # Load the original image once
            original_background = Image.open(
                background_path
            ).convert("RGB")

            background_label = tk.Label(
                page,
                bd=0
            )

            background_label.place(
                x=0,
                y=0,
                relwidth=1,
                relheight=1
            )

            background_label.lower()

            # Remember the last size to avoid unnecessary resizing
            last_background_size = [0, 0]

            def resize_login_background(event=None):

                global login_background_image

                try:
                    width = page.winfo_width()
                    height = page.winfo_height()
                except tk.TclError:
                    return

                if width <= 1 or height <= 1:
                    return

                if last_background_size == [width, height]:
                    return

                last_background_size[0] = width
                last_background_size[1] = height

                # Resize and crop the image to fill the whole window
                fitted_background = ImageOps.fit(
                    original_background,
                    (width, height),
                    method=Image.Resampling.LANCZOS
                )

                login_background_image = ImageTk.PhotoImage(
                    fitted_background
                )

                background_label.configure(
                    image=login_background_image
                )

                # Keep a reference so Tkinter does not remove the image
                background_label.image = login_background_image

            # Resize the image whenever the login page changes size
            page.bind(
                "<Configure>",
                resize_login_background
            )

            # Set the first image after the page has been drawn
            page.after(
                100,
                resize_login_background
            )

        except (tk.TclError, OSError) as error:

            print("Login background error:", error)
            login_background_image = None

    card = tk.Frame(
        page,
        bg=WHITE,
        width=480,
        height=540,
        highlightbackground=BORDER,
        highlightthickness=1
    )

    card.pack_propagate(False)

    card.place(relx=0.5, rely=0.5, anchor="center")

    form = tk.Frame(card, bg=WHITE)
    form.pack(fill="both", expand=True, padx=40, pady=25)

    # Display the approved SecureShare logo above the application name.
    login_logo_image = load_secure_share_logo(88)

    if login_logo_image is not None:

        logo_label = tk.Label(
            form,
            image=login_logo_image,
            bg=WHITE,
            bd=0
        )

        logo_label.pack(pady=(0, 4))
        logo_label.image = login_logo_image

    tk.Label(
        form,
        text="SecureShare",
        font=("Segoe UI", 25, "bold"),
        fg=NAVY,
        bg=WHITE
    ).pack(pady=(0, 5))

    tk.Label(
        form,
        text="Secure File Sharing System",
        font=("Segoe UI", 10),
        fg=MUTED,
        bg=WHITE
    ).pack(pady=(0, 25))

    tk.Label(
        form,
        text="Username",
        font=("Segoe UI", 10, "bold"),
        fg=TEXT,
        bg=WHITE
    ).pack(anchor="w")

    username_entry = make_entry(form)

    tk.Label(
        form,
        text="Password",
        font=("Segoe UI", 10, "bold"),
        fg=TEXT,
        bg=WHITE
    ).pack(anchor="w")

    password_entry = make_entry(form, show="*")

    login_button = make_button(
        form,
        "Login",
        login
    )

    login_button.pack(
        fill="x",
        pady=(5, 12)
    )

    create_account_button = make_button(
        form,
        "Create New Account",
        show_register,
        primary=False
    )

    create_account_button.configure(
        width=40,
        pady=10
    )

    create_account_button.pack(
        fill="x",
        expand=True
    )

        # Group Members hover section
    group_members = [
        "1. Muhammad Huzaifa Aziz (72442)",
        "2. Gurdeep Kumar (73223)",
        "3. Abdul Haseeb (71470)",
        "4. Muhammad Anas (71864)"
    ]

    # Create the small Group Members information panel
    group_members_panel = tk.Frame(
        page,
        bg=WHITE,
        highlightbackground=BORDER,
        highlightthickness=1,
        bd=0
    )

    group_members_heading = tk.Label(
        group_members_panel,
        text="Group Members",
        font=("Segoe UI", 10, "bold"),
        fg=NAVY,
        bg=WHITE,
        anchor="w"
    )

    group_members_heading.pack(
        fill="x",
        padx=9,
        pady=(8, 5)
    )

    group_member_labels = []

    for member in group_members:

        member_label = tk.Label(
            group_members_panel,
            text=member,
            font=("Segoe UI", 8),
            fg=TEXT,
            bg=WHITE,
            anchor="w",
            justify="left"
        )

        member_label.pack(
            fill="x",
            padx=9,
            pady=2
        )

        group_member_labels.append(member_label)

    # Create the visible hover label
        group_members_label = tk.Label(
        page,
        text="Group Members",
        font=("Segoe UI", 9, "bold"),
        fg="#245B87",
        bg="#E8F1F8",
        padx=9,
        pady=5,
        cursor="hand2",
        highlightbackground="#B8D0E3",
        highlightthickness=1
    )

    # Keep the information panel hidden initially
    group_members_panel.place_forget()

    # Store the scheduled hide action
    group_members_hide_job = [None]

    def cancel_group_members_hide(event=None):

        if group_members_hide_job[0] is not None:

            try:
                page.after_cancel(
                    group_members_hide_job[0]
                )
            except tk.TclError:
                pass

            group_members_hide_job[0] = None

    def show_group_members(event=None):

        cancel_group_members_hide()

        group_members_panel.place(
            x=10,
            rely=1.0,
            y=-38,
            anchor="sw",
            width=group_members_width[0]
        )

        group_members_panel.lift()

    def hide_group_members(event=None):

        group_members_hide_job[0] = page.after(
            180,
            check_group_members_pointer
        )

    def check_group_members_pointer():

        group_members_hide_job[0] = None

        pointer_x = page.winfo_pointerx()
        pointer_y = page.winfo_pointery()

        widgets = [
            group_members_label,
            group_members_panel,
            group_members_heading
        ] + group_member_labels

        for widget in widgets:

            try:

                if not widget.winfo_ismapped():
                    continue

                left = widget.winfo_rootx()
                top = widget.winfo_rooty()
                right = left + widget.winfo_width()
                bottom = top + widget.winfo_height()

                if (
                    left <= pointer_x <= right
                    and top <= pointer_y <= bottom
                ):
                    return

            except tk.TclError:
                continue

        group_members_panel.place_forget()

    # Show the panel when the mouse enters the label
    group_members_label.bind(
        "<Enter>",
        show_group_members
    )

    group_members_label.bind(
        "<Leave>",
        hide_group_members
    )

    # Keep the panel visible while the mouse moves over its contents
    hover_widgets = [
        group_members_panel,
        group_members_heading
    ] + group_member_labels

    for widget in hover_widgets:

        widget.bind(
            "<Enter>",
            cancel_group_members_hide
        )

        widget.bind(
            "<Leave>",
            hide_group_members
        )

    # Keep the Group Members section in the free space
    # to the left of the login card.
    group_members_width = [140]

    def position_group_members(event=None):

        if event is not None and event.widget != page:
            return

        available_width = (
            page.winfo_width() - 480
        ) // 2 - 20

        group_members_width[0] = max(
            140,
            available_width
        )

        group_members_label.place(
            x=10,
            rely=1.0,
            y=-12,
            anchor="sw",
            width=group_members_width[0]
        )

        group_members_panel.configure(
            width=group_members_width[0]
        )

        for member_label in group_member_labels:

            member_label.configure(
                wraplength=max(
                    110,
                    group_members_width[0] - 20
                )
            )

    # Adjust the section when the application window is resized
    page.bind(
        "<Configure>",
        position_group_members,
        add="+"
    )

    page.after(
        150,
        position_group_members
    )


# Registration screen
def show_register():

    global username_entry, password_entry, confirm_entry

    global login_background_image

    clear_screen()
    page = tk.Frame(root, bg=BG)
    page.pack(fill="both", expand=True)

    # Create Account background image
    background_path = (
        Path(__file__).resolve().parent
        / "secureshare_login_background_fit.png"
    )

    if background_path.exists():

        try:
            # Load the original image
            original_background = Image.open(
                background_path
            ).convert("RGB")

            background_label = tk.Label(
                page,
                bd=0
            )

            background_label.place(
                x=0,
                y=0,
                relwidth=1,
                relheight=1
            )

            background_label.lower()

            # Remember the last size to avoid unnecessary resizing
            last_background_size = [0, 0]

            def resize_register_background(event=None):

                global login_background_image

                try:
                    width = page.winfo_width()
                    height = page.winfo_height()
                except tk.TclError:
                    return

                if width <= 1 or height <= 1:
                    return

                if last_background_size == [width, height]:
                    return

                last_background_size[0] = width
                last_background_size[1] = height

                # Resize and crop the image to fill the whole window
                fitted_background = ImageOps.fit(
                    original_background,
                    (width, height),
                    method=Image.Resampling.LANCZOS
                )

                login_background_image = ImageTk.PhotoImage(
                    fitted_background
                )

                background_label.configure(
                    image=login_background_image
                )

                # Keep a reference so Tkinter does not remove the image
                background_label.image = login_background_image

            # Resize the image whenever the page changes size
            page.bind(
                "<Configure>",
                resize_register_background
            )

            # Set the first image after the page has been drawn
            page.after(
                100,
                resize_register_background
            )

        except (tk.TclError, OSError) as error:
            print("Create Account background error:", error)
            login_background_image = None

    card = tk.Frame(
        page,
        bg=WHITE,
        width=480,
        height=540,
        highlightbackground=BORDER,
        highlightthickness=1
    )

    card.pack_propagate(False)

    card.place(relx=0.5, rely=0.5, anchor="center")

    form = tk.Frame(card, bg=WHITE)
    form.pack(fill="both", expand=True, padx=40, pady=25)

    tk.Label(
        form,
        text="Create Account",
        font=("Segoe UI", 24, "bold"),
        fg=NAVY,
        bg=WHITE
    ).pack(pady=(5, 20))

    tk.Label(
        form,
        text="Username",
        font=("Segoe UI", 10, "bold"),
        fg=TEXT,
        bg=WHITE
    ).pack(anchor="w")

    username_entry = make_entry(form)

    tk.Label(
        form,
        text="Password",
        font=("Segoe UI", 10, "bold"),
        fg=TEXT,
        bg=WHITE
    ).pack(anchor="w")

    password_entry = make_entry(form, show="*")

    tk.Label(
        form,
        text="Confirm Password",
        font=("Segoe UI", 10, "bold"),
        fg=TEXT,
        bg=WHITE
    ).pack(anchor="w")

    confirm_entry = make_entry(form, show="*")

    make_button(
        form,
        "Register",
        register
    ).pack(fill="x", pady=(5, 12))

    make_button(
        form,
        "Back to Login",
        show_login,
        primary=False
    ).pack(fill="x")


# Register button function
def register():

    username = username_entry.get().strip()
    password = password_entry.get()
    confirm_password = confirm_entry.get()

    if not username or not password or not confirm_password:

        messagebox.showwarning(
            "Missing Information",
            "Please fill in all fields."
        )
        return

    if len(password) < 8:

        messagebox.showwarning(
            "Weak Password",
            "Password must contain at least 8 characters."
        )
        return

    if password != confirm_password:

        messagebox.showerror(
            "Password Error",
            "Passwords do not match."
        )
        return

    success, message = register_user(username, password)

    if success:

        messagebox.showinfo("Success", message)
        show_login()

    else:

        messagebox.showerror("Registration Error", message)


# Login button function
def login():

    global current_private_key

    username = username_entry.get().strip()
    password = password_entry.get()

    if not username or not password:

        messagebox.showwarning(
            "Missing Information",
            "Please enter your username and password."
        )
        return

    # First verify the user's password
    if not verify_user(username, password):

        messagebox.showerror(
            "Login Failed",
            "Incorrect username or password."
        )
        return

    # Unlock the user's private key
    try:

        private_key = get_user_private_key(
            username,
            password
        )

    except Exception as error:

        print("Private key error:", error)

        messagebox.showerror(
            "Security Error",
            "An error occurred while unlocking your private key."
        )
        return

    if private_key is None:

        messagebox.showerror(
            "Security Error",
            "Your private key could not be unlocked."
        )
        return

    # Keep the private key available during the session
    current_private_key = private_key

    # Open dashboard
    show_dashboard(username)


# Logout function
def logout():

    global current_private_key, current_username

    current_private_key = None
    current_username = ""

    show_login()


# Create an information card
def make_info_card(parent, title, value, description):

    card = tk.Frame(
        parent,
        bg=WHITE,
        highlightbackground=BORDER,
        highlightthickness=1
    )

    card.pack(
        side="left",
        fill="both",
        expand=True,
        padx=(0, 12)
    )

    tk.Label(
        card,
        text=title,
        font=("Segoe UI", 10),
        fg=MUTED,
        bg=WHITE
    ).pack(anchor="w", padx=18, pady=(18, 8))

    tk.Label(
        card,
        text=value,
        font=("Segoe UI", 18, "bold"),
        fg=NAVY,
        bg=WHITE
    ).pack(anchor="w", padx=18)

    tk.Label(
        card,
        text=description,
        font=("Segoe UI", 9),
        fg=MUTED,
        bg=WHITE,
        wraplength=190,
        justify="left"
    ).pack(anchor="w", padx=18, pady=(5, 18))

    return card


# Format file size
def format_file_size(size):

    if size < 1024:
        return f"{size} B"

    size = size / 1024

    if size < 1024:
        return f"{size:.1f} KB"

    size = size / 1024

    if size < 1024:
        return f"{size:.1f} MB"

    size = size / 1024

    return f"{size:.1f} GB"


# Format upload date and time
def format_upload_time(utc_time):

    if not utc_time:
        return ""

    try:

        utc_datetime = datetime.strptime(
            utc_time,
            "%Y-%m-%d %H:%M:%S"
        )

        utc_datetime = utc_datetime.replace(
            tzinfo=timezone.utc
        )

        pakistan_datetime = utc_datetime.astimezone(
            PAKISTAN_TIME
        )

        return pakistan_datetime.strftime(
            "%d-%m-%Y %I:%M:%S %p"
        )

    except (TypeError, ValueError):

        return str(utc_time)


# Get file type from filename
def get_file_type(filename):

    if not filename or filename == "-":
        return "-"

    extension = Path(filename).suffix

    if not extension:
        return "OTHER"

    return extension[1:].upper()


# Add spacing around table cell values
def table_cell_values(*values):

    return tuple(
        f"  {value}  "
        for value in values
    )


# Apply common appearance to all tables
def configure_table_appearance(table, table_frame, scrollbar):

    table.configure(
        style="SecureShare.Treeview"
    )

    # Alternating row backgrounds
    table.tag_configure(
        "evenrow",
        background=WHITE
    )

    table.tag_configure(
        "oddrow",
        background="#F7FAFD"
    )

    separator_lines = []

    # Draw light horizontal lines between rows
    def draw_row_separators():

        try:

            # Remove previously drawn lines
            for line in separator_lines:

                try:
                    line.destroy()
                except tk.TclError:
                    pass

            separator_lines.clear()

            if not table.winfo_exists():
                return

            columns = table["columns"]

            if not columns:
                return

            # Draw a line below each visible row
            for item in table.get_children():

                row_box = table.bbox(
                    item,
                    columns[0]
                )

                if not row_box or row_box[3] <= 0:
                    continue

                x, y, width, height = row_box

                line = tk.Frame(
                    table_frame,
                    bg=BORDER,
                    height=1,
                    bd=0,
                    highlightthickness=0
                )

                line.place(
                    x=table.winfo_x() + 1,
                    y=table.winfo_y() + y + height - 1,
                    width=max(1, table.winfo_width() - 2),
                    height=1
                )

                line.lift()

                separator_lines.append(line)

        except tk.TclError:
            return

    # Update scrollbar and row separators while scrolling
    def update_table_scrollbar(first, last):

        scrollbar.set(first, last)

        table.after_idle(
            draw_row_separators
        )

    table.configure(
        yscrollcommand=update_table_scrollbar
    )

    # Refresh lines when the table changes
    def schedule_separator_update(event=None):

        try:
            table.after_idle(draw_row_separators)
        except tk.TclError:
            pass

    table.bind(
        "<Configure>",
        schedule_separator_update,
        add="+"
    )

    table.bind(
        "<MouseWheel>",
        schedule_separator_update,
        add="+"
    )

    table.bind(
        "<ButtonRelease-1>",
        schedule_separator_update,
        add="+"
    )

    table.bind(
        "<KeyRelease>",
        schedule_separator_update,
        add="+"
    )

    table.after_idle(
        draw_row_separators
    )


# Dashboard home page
def show_dashboard_home():

    tk.Label(
        dashboard_content,
        text="Dashboard",
        font=("Segoe UI", 23, "bold"),
        fg=NAVY,
        bg=BG
    ).pack(anchor="w")

    tk.Label(
        dashboard_content,
        text=f"Welcome back, {current_username}! Manage your workspace here.",
        font=("Segoe UI", 10),
        fg=MUTED,
        bg=BG
    ).pack(anchor="w", pady=(5, 25))

    cards_row = tk.Frame(dashboard_content, bg=BG)
    cards_row.pack(fill="x")

    make_info_card(
        cards_row,
        "Account",
        "Active",
        "Your SecureShare account is ready to use."
    )

    make_info_card(
        cards_row,
        "Password Security",
        "Protected",
        "Your password is protected using PBKDF2-HMAC-SHA256 with 600,000 iterations and a random salt."
    )

    make_info_card(
        cards_row,
        "File Upload",
        "Available",
        "Upload files securely using AES-256-GCM encryption."
    )

    # Getting started section
    section = tk.Frame(
        dashboard_content,
        bg=WHITE,
        highlightbackground=BORDER,
        highlightthickness=1
    )

    section.pack(fill="x", pady=25)

    tk.Label(
        section,
        text="Your Workspace",
        font=("Segoe UI", 15, "bold"),
        fg=NAVY,
        bg=WHITE
    ).pack(anchor="w", padx=22, pady=(20, 8))

    tk.Label(
        section,
        text=(
            "Your account is ready. You can upload files "
            "securely and share them with other registered "
            "SecureShare users."
        ),
        font=("Segoe UI", 10),
        fg=MUTED,
        bg=WHITE,
        wraplength=600,
        justify="left"
    ).pack(anchor="w", padx=22, pady=(0, 18))

    make_button(
        section,
        "Open Upload Files",
        lambda: show_dashboard_page("Upload Files")
    ).pack(anchor="w", padx=22, pady=(0, 10))

    make_button(
        section,
        "Open Share Files",
        lambda: show_dashboard_page("Share Files"),
        primary=False
    ).pack(anchor="w", padx=22, pady=(0, 10))

    make_button(
        section,
        "Open Received Files",
        lambda: show_dashboard_page("Received Files"),
        primary=False
    ).pack(anchor="w", padx=22, pady=(0, 20))


# Select and upload a file
def select_and_upload_file():

    file_path = filedialog.askopenfilename(
        title="Select a File to Upload",
        filetypes=[
            ("All Files", "*.*")
        ]
    )

    if not file_path:
        return

    try:

        uploaded_file = upload_file(
            file_path,
            current_username
        )

    except Exception as error:

        print("File upload error:", error)

        messagebox.showerror(
            "Upload Failed",
            f"Could not upload the selected file.\n\n{error}"
        )

        return

    messagebox.showinfo(
        "Upload Successful",
        (
            f"{uploaded_file['original_filename']} "
            "has been encrypted and uploaded successfully."
        )
    )

    show_dashboard_page("Upload Files")


# Upload Files page
def show_upload_files_page():

    tk.Label(
        dashboard_content,
        text="Upload Files",
        font=("Segoe UI", 23, "bold"),
        fg=NAVY,
        bg=BG
    ).pack(anchor="w")

    tk.Label(
        dashboard_content,
        text="Select and securely upload files from your computer.",
        font=("Segoe UI", 10),
        fg=MUTED,
        bg=BG
    ).pack(anchor="w", pady=(5, 20))

    # Upload section
    upload_card = tk.Frame(
        dashboard_content,
        bg=WHITE,
        highlightbackground=BORDER,
        highlightthickness=1
    )

    upload_card.pack(fill="x", pady=(0, 20))

    tk.Label(
        upload_card,
        text="Secure File Upload",
        font=("Segoe UI", 15, "bold"),
        fg=NAVY,
        bg=WHITE
    ).pack(anchor="w", padx=22, pady=(20, 8))

    tk.Label(
        upload_card,
        text=(
            "Choose a file from your computer. "
            "SecureShare will encrypt its contents before "
            "saving it in the encrypted storage folder."
        ),
        font=("Segoe UI", 10),
        fg=MUTED,
        bg=WHITE,
        wraplength=600,
        justify="left"
    ).pack(anchor="w", padx=22, pady=(0, 15))

    make_button(
        upload_card,
        "Choose File and Upload",
        select_and_upload_file
    ).pack(anchor="w", padx=22, pady=(0, 20))

    # Uploaded files heading
    files_header = tk.Frame(dashboard_content, bg=BG)
    files_header.pack(fill="x", pady=(0, 10))

    tk.Label(
        files_header,
        text="Your Uploaded Files",
        font=("Segoe UI", 15, "bold"),
        fg=NAVY,
        bg=BG
    ).pack(side="left")

    make_button(
        files_header,
        "Refresh",
        lambda: show_dashboard_page("Upload Files"),
        primary=False
    ).pack(side="right")

    # Get uploaded files
    try:

        files = get_uploaded_files(current_username)

    except Exception as error:

        print("File retrieval error:", error)

        messagebox.showerror(
            "Error",
            "Could not load your uploaded files."
        )

        return

           # Empty message
    if not files:

        empty_card = tk.Frame(
            dashboard_content,
            bg=WHITE,
            highlightbackground=BORDER,
            highlightthickness=1
        )

        empty_card.pack(fill="x")

        tk.Label(
            empty_card,
            text="No Files Uploaded Yet",
            font=("Segoe UI", 13, "bold"),
            fg=NAVY,
            bg=WHITE
        ).pack(pady=(25, 8))

        tk.Label(
            empty_card,
            text="Your uploaded files will appear here.",
            font=("Segoe UI", 10),
            fg=MUTED,
            bg=WHITE
        ).pack(pady=(0, 25))

    else:

        # Uploaded files table container
        table_card = tk.Frame(
            dashboard_content,
            bg=WHITE,
            highlightbackground=BORDER,
            highlightthickness=1
        )

        table_card.pack(fill="both", expand=True)

        table_frame = tk.Frame(table_card, bg=WHITE)
        table_frame.pack(fill="both", expand=True, padx=12, pady=12)

        # Table columns
        columns = (
            "id",
            "filename",
            "file_type",
            "size",
            "uploaded"
        )

        file_table = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            height=10,
            style="SecureShare.Treeview"
        )

        # Column headings
        file_table.heading("id", text="ID")
        file_table.heading("filename", text="File Name")
        file_table.heading("file_type", text="File Type")
        file_table.heading("size", text="Size")
        file_table.heading("uploaded", text="Upload Date & Time")

        # Column widths
        file_table.column(
            "id",
            width=40,
            minwidth=35,
            anchor="center",
            stretch=False
        )

        file_table.column(
            "filename",
            width=185,
            minwidth=140,
            anchor="w",
            stretch=True
        )

        file_table.column(
            "file_type",
            width=65,
            minwidth=55,
            anchor="center",
            stretch=False
        )

        file_table.column(
            "size",
            width=75,
            minwidth=65,
            anchor="center",
            stretch=False
        )

        file_table.column(
            "uploaded",
            width=190,
            minwidth=175,
            anchor="center",
            stretch=False
        )

        # Vertical scrollbar
        scrollbar = ttk.Scrollbar(
            table_frame,
            orient="vertical",
            command=file_table.yview
        )

        file_table.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        configure_table_appearance(
            file_table,
            table_frame,
            scrollbar
        )

        # Insert uploaded files
        for index, file in enumerate(files):

            file_table.insert(
                "",
                "end",
                values=table_cell_values(
                    file["id"],
                    file["original_filename"],
                    get_file_type(file["original_filename"]),
                    format_file_size(file["file_size"]),
                    format_upload_time(file["uploaded_at"])
                ),
                tags=(
                    "evenrow" if index % 2 == 0 else "oddrow",
                )
            )

    # Upload security note
    tk.Label(
        dashboard_content,
        text=(
            "Security Note: When you upload a file, it is "
            "automatically encrypted using AES-256-GCM "
            "before being saved in the encrypted storage folder."
        ),
        font=("Segoe UI", 9),
        fg=MUTED,
        bg=BG,
        wraplength=650,
        justify="left"
    ).pack(anchor="w", pady=(12, 5))


# Share Files page
def show_share_files_page():

    tk.Label(
        dashboard_content,
        text="Share Files",
        font=("Segoe UI", 23, "bold"),
        fg=NAVY,
        bg=BG
    ).pack(anchor="w")

    tk.Label(
        dashboard_content,
        text="Share your encrypted files with other registered users.",
        font=("Segoe UI", 10),
        fg=MUTED,
        bg=BG
    ).pack(anchor="w", pady=(5, 20))

    # Get uploaded files
    try:

        files = get_uploaded_files(current_username)

    except Exception as error:

        print("Sharing data error:", error)

        messagebox.showerror(
            "Error",
            f"Could not load sharing information.\n\n{error}"
        )

        return

    # Sharing form card
    share_card = tk.Frame(
        dashboard_content,
        bg=WHITE,
        highlightbackground=BORDER,
        highlightthickness=1
    )

    share_card.pack(fill="x")

    tk.Label(
        share_card,
        text="Share an Uploaded File",
        font=("Segoe UI", 15, "bold"),
        fg=NAVY,
        bg=WHITE
    ).pack(anchor="w", padx=22, pady=(20, 8))

    tk.Label(
        share_card,
        text=(
            "Select one of your uploaded files, find the recipient "
            "using their SecureShare ID, and choose an access permission."
        ),
        font=("Segoe UI", 10),
        fg=MUTED,
        bg=WHITE,
        wraplength=650,
        justify="left"
    ).pack(anchor="w", padx=22, pady=(0, 18))

    

        # Check uploaded files
    if not files:

        tk.Label(
            share_card,
            text="No uploaded files are available to share.",
            font=("Segoe UI", 10, "bold"),
            fg=MUTED,
            bg=WHITE
        ).pack(anchor="w", padx=22, pady=(0, 20))

        make_button(
            share_card,
            "Open Upload Files",
            lambda: show_dashboard_page("Upload Files"),
            primary=False
        ).pack(anchor="w", padx=22, pady=(0, 20))

        # Share security note
        tk.Label(
            dashboard_content,
            text=(
                "Security Note: When you share a file, its AES "
                "encryption key is protected using the recipient's "
                "RSA public key so that only their private key can unlock it."
            ),
            font=("Segoe UI", 9),
            fg=MUTED,
            bg=BG,
            wraplength=650,
            justify="left"
        ).pack(anchor="w", pady=(12, 5))

        return

    # File selection
    tk.Label(
        share_card,
        text="Select File",
        font=("Segoe UI", 10, "bold"),
        fg=TEXT,
        bg=WHITE
    ).pack(anchor="w", padx=22)

    file_options = {}

    for file in files:

        display_name = (
            f"ID {file['id']} - "
            f"{file['original_filename']} "
            f"({format_file_size(file['file_size'])})"
        )

        file_options[display_name] = file["id"]

    file_var = tk.StringVar()

    make_styled_dropdown(
        share_card,
        file_var,
        list(file_options.keys()),
        default_value=next(iter(file_options)),
        pady=(5, 18)
    )

    # Recipient SecureShare ID search
    tk.Label(
        share_card,
        text="Recipient SecureShare ID",
        font=("Segoe UI", 10, "bold"),
        fg=TEXT,
        bg=WHITE
    ).pack(anchor="w", padx=22)

    recipient_search_row = tk.Frame(share_card, bg=WHITE)
    recipient_search_row.pack(
        fill="x",
        padx=22,
        pady=(5, 12)
    )

    recipient_id_var = tk.StringVar()

    recipient_id_entry = tk.Entry(
        recipient_search_row,
        textvariable=recipient_id_var,
        font=("Segoe UI", 11),
        bg="#F8FAFC",
        fg=TEXT,
        relief="flat",
        bd=0,
        highlightthickness=1,
        highlightbackground=BORDER,
        highlightcolor=BLUE
    )

    recipient_id_entry.pack(
        side="left",
        fill="x",
        expand=True,
        ipady=10
    )

    # This frame appears only when a matching account is found
    recipient_result_frame = tk.Frame(
        share_card,
        bg="#F4F8FC",
        highlightbackground=BORDER,
        highlightthickness=1
    )

    recipient_result_label = tk.Label(
        recipient_result_frame,
        text="",
        font=("Segoe UI", 10),
        fg=TEXT,
        bg="#F4F8FC",
        justify="left"
    )

    recipient_result_label.pack(
        anchor="w",
        padx=14,
        pady=(12, 8)
    )

    found_recipient = {
        "username": None,
        "secure_share_id": None
    }

    selected_recipient = {
        "username": None,
        "secure_share_id": None
    }

    selected_recipient_label = tk.Label(
        share_card,
        text="No recipient selected yet.",
        font=("Segoe UI", 9),
        fg=MUTED,
        bg=WHITE
    )

    selected_recipient_label.pack(
        anchor="w",
        padx=22,
        pady=(0, 18)
    )

    # Clear the previous search result if the ID is changed
    def recipient_id_changed(*args):

        found_recipient["username"] = None
        found_recipient["secure_share_id"] = None

        selected_recipient["username"] = None
        selected_recipient["secure_share_id"] = None

        recipient_result_frame.pack_forget()

        selected_recipient_label.configure(
            text="No recipient selected yet.",
            fg=MUTED
        )

        select_recipient_button.configure(
            text="Select Recipient",
            state="normal"
        )

    # Select the account shown in the search result
    def select_found_recipient():

        if not found_recipient["username"]:
            return

        selected_recipient["username"] = found_recipient["username"]
        selected_recipient["secure_share_id"] = found_recipient["secure_share_id"]

        selected_recipient_label.configure(
            text=(
                "Selected Recipient: "
                f"{selected_recipient['username']} "
                f"(ID: {selected_recipient['secure_share_id']})"
            ),
            fg=BLUE
        )

        select_recipient_button.configure(
            text="Recipient Selected",
            state="disabled"
        )

    select_recipient_button = make_button(
        recipient_result_frame,
        "Select Recipient",
        select_found_recipient,
        primary=False
    )

    select_recipient_button.pack(
        anchor="w",
        padx=14,
        pady=(0, 12)
    )

    # Search for a registered account using its SecureShare ID
    def search_recipient():

        entered_id = recipient_id_var.get().strip()

        # Clear any previously selected recipient before a new search
        found_recipient["username"] = None
        found_recipient["secure_share_id"] = None
        selected_recipient["username"] = None
        selected_recipient["secure_share_id"] = None
        recipient_result_frame.pack_forget()

        selected_recipient_label.configure(
            text="No recipient selected yet.",
            fg=MUTED
        )

        select_recipient_button.configure(
            text="Select Recipient",
            state="normal"
        )

        if len(entered_id) != 8 or not entered_id.isascii() or not entered_id.isdigit():

            messagebox.showwarning(
                "Invalid SecureShare ID",
                "Please enter a valid 8-digit SecureShare ID."
            )

            recipient_id_entry.focus_set()
            return

        try:

            recipient = get_user_by_secure_share_id(entered_id)

        except Exception as error:

            print("Recipient search error:", error)

            messagebox.showerror(
                "Search Failed",
                f"Could not search for this account.\n\n{error}"
            )

            return

        if recipient is None:

            messagebox.showinfo(
                "Account Not Found",
                "No account was found with this SecureShare ID."
            )

            return

        if recipient["username"] == current_username:

            messagebox.showwarning(
                "Invalid Recipient",
                "You cannot share a file with your own account. "
                "Please enter another user's SecureShare ID."
            )

            return

        found_recipient["username"] = recipient["username"]
        found_recipient["secure_share_id"] = recipient["secure_share_id"]

        recipient_result_label.configure(
            text=(
                "Matching Account Found\n"
                f"Username: {recipient['username']}\n"
                f"SecureShare ID: {recipient['secure_share_id']}"
            )
        )

        recipient_result_frame.pack(
            fill="x",
            padx=22,
            pady=(0, 12),
            before=selected_recipient_label
        )

    recipient_id_var.trace_add("write", recipient_id_changed)

    search_button = make_button(
        recipient_search_row,
        "Search",
        search_recipient,
        primary=False
    )

    search_button.pack(
        side="left",
        padx=(10, 0)
    )

    recipient_id_entry.bind(
        "<Return>",
        lambda event: search_recipient()
    )

    # Permission selection
    tk.Label(
        share_card,
        text="Access Permission",
        font=("Segoe UI", 10, "bold"),
        fg=TEXT,
        bg=WHITE
    ).pack(anchor="w", padx=22)

    permission_options = {
        "Download": "download",
        "View Only (app-level)": "view_only"
    }

    permission_var = tk.StringVar(value="Download")

    make_styled_dropdown(
        share_card,
        permission_var,
        list(permission_options.keys()),
        default_value="Download",
        pady=(5, 10)
    )

    # Permission explanation
    tk.Label(
        share_card,
        text=(
            "Note: View Only is an application-level setting. "
            "It cannot prevent copying after a recipient "
            "has decrypted a file."
        ),
        font=("Segoe UI", 9),
        fg=MUTED,
        bg=WHITE,
        wraplength=650,
        justify="left"
    ).pack(anchor="w", padx=22, pady=(0, 18))

    # Share selected file
    def share_selected_file():

        selected_file = file_options.get(file_var.get())
        selected_recipient_username = selected_recipient["username"]

        selected_permission = permission_options.get(
            permission_var.get()
        )

        if selected_file is None:

            messagebox.showwarning(
                "Select File",
                "Please select a file to share."
            )
            return

        if not selected_recipient_username:

            messagebox.showwarning(
                "Select Recipient",
                "Please search for a SecureShare ID and select the matching recipient."
            )
            return

        if selected_permission is None:

            messagebox.showwarning(
                "Select Permission",
                "Please select an access permission."
            )
            return

        try:

            result = share_file(
                file_id=selected_file,
                sender_username=current_username,
                receiver_username=selected_recipient_username,
                sender_private_key=current_private_key,
                permission=selected_permission
            )

        except Exception as error:

            print("File sharing error:", error)

            messagebox.showerror(
                "Sharing Failed",
                str(error)
            )

            return

        messagebox.showinfo(
            "File Shared Successfully",
            (
                f"Your file has been shared successfully.\n\n"
                f"Recipient: {result['receiver_username']}\n"
                f"SecureShare ID: {selected_recipient['secure_share_id']}\n"
                f"Permission: {permission_var.get()}"
            )
        )

        show_dashboard_page("Share Files")

        # Share button
    make_button(
        share_card,
        "Share File",
        share_selected_file
    ).pack(anchor="w", padx=22, pady=(0, 22))

    # Share security note
    tk.Label(
        dashboard_content,
        text=(
            "Security Note: When you share a file, its AES "
            "encryption key is protected using the recipient's "
            "RSA public key so that only their private key can unlock it."
        ),
        font=("Segoe UI", 9),
        fg=MUTED,
        bg=BG,
        wraplength=650,
        justify="left"
    ).pack(anchor="w", pady=(12, 5))


# Show a text file preview inside the application
def show_text_preview(filename, file_content):

    preview_window = tk.Toplevel(root)
    preview_window.title(f"SecureShare - {filename}")
    preview_window.geometry("750x550")
    preview_window.minsize(500, 350)
    preview_window.configure(bg=BG)

    tk.Label(
        preview_window,
        text=filename,
        font=("Segoe UI", 16, "bold"),
        fg=NAVY,
        bg=BG
    ).pack(anchor="w", padx=20, pady=(18, 5))

    tk.Label(
        preview_window,
        text="File decrypted successfully. SHA-256 integrity check passed.",
        font=("Segoe UI", 9),
        fg=MUTED,
        bg=BG
    ).pack(anchor="w", padx=20, pady=(0, 12))

    preview_frame = tk.Frame(preview_window, bg=WHITE)

    preview_frame.pack(
        fill="both",
        expand=True,
        padx=20,
        pady=(0, 20)
    )

    text_area = tk.Text(
        preview_frame,
        wrap="word",
        font=("Consolas", 10),
        bg=WHITE,
        fg=TEXT,
        relief="flat",
        padx=12,
        pady=12
    )

    scrollbar = ttk.Scrollbar(
        preview_frame,
        orient="vertical",
        command=text_area.yview
    )

    text_area.configure(yscrollcommand=scrollbar.set)

    text_area.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    text_area.insert("1.0", file_content)
    text_area.configure(state="disabled")


# Received Files page
def show_received_files_page():

    tk.Label(
        dashboard_content,
        text="Received Files",
        font=("Segoe UI", 23, "bold"),
        fg=NAVY,
        bg=BG
    ).pack(anchor="w")

    tk.Label(
        dashboard_content,
        text="View and access files that other users have shared with you.",
        font=("Segoe UI", 10),
        fg=MUTED,
        bg=BG
    ).pack(anchor="w", pady=(5, 15))


    # Get received files
    try:

        files = get_received_files(current_username)

    except Exception as error:

        print("Received files error:", error)

        messagebox.showerror(
            "Error",
            f"Could not load received files.\n\n{error}"
        )

        return

    # Header row
    files_header = tk.Frame(dashboard_content, bg=BG)
    files_header.pack(fill="x", pady=(0, 10))

    tk.Label(
        files_header,
        text=f"Files Shared With You ({len(files)})",
        font=("Segoe UI", 14, "bold"),
        fg=NAVY,
        bg=BG
    ).pack(side="left")

    make_button(
        files_header,
        "Refresh",
        lambda: show_dashboard_page("Received Files"),
        primary=False
    ).pack(side="right")

    # Empty message
    if not files:

        empty_card = tk.Frame(
            dashboard_content,
            bg=WHITE,
            highlightbackground=BORDER,
            highlightthickness=1
        )

        empty_card.pack(fill="x", pady=(5, 0))

        tk.Label(
            empty_card,
            text="No Received Files Yet",
            font=("Segoe UI", 14, "bold"),
            fg=NAVY,
            bg=WHITE
        ).pack(pady=(25, 8))

        tk.Label(
            empty_card,
            text="Files shared with your account will appear here.",
            font=("Segoe UI", 10),
            fg=MUTED,
            bg=WHITE
        ).pack(pady=(0, 25))

        # Receiving security note
        tk.Label(
            dashboard_content,
            text=(
                "Security Note: When someone shares a file with you, "
                "its AES encryption key is protected using your RSA "
                "public key with RSA-OAEP and SHA-256."
            ),
            font=("Segoe UI", 9),
            fg=MUTED,
            bg=BG,
            wraplength=650,
            justify="left"
        ).pack(anchor="w", pady=(12, 8))

        # Viewing and downloading security note
        tk.Label(
            dashboard_content,
            text=(
                "Security Note: When you view or download a shared file, "
                "your RSA private key unlocks its AES encryption key. "
                "The file is then decrypted using AES-256-GCM, and its "
                "SHA-256 hash is checked to verify its integrity."
            ),
            font=("Segoe UI", 9),
            fg=MUTED,
            bg=BG,
            wraplength=650,
            justify="left"
        ).pack(anchor="w", pady=(0, 5))

        return

    # Table container
    table_card = tk.Frame(
        dashboard_content,
        bg=WHITE,
        highlightbackground=BORDER,
        highlightthickness=1
    )

    table_card.pack(fill="both", expand=True)

    table_frame = tk.Frame(table_card, bg=WHITE)
    table_frame.pack(fill="both", expand=True, padx=12, pady=12)

    # Table columns
    columns = (
        "filename",
        "file_type",
        "sender",
        "size",
        "permission",
        "shared"
    )

    file_table = ttk.Treeview(
        table_frame,
        columns=columns,
        show="headings",
        height=9,
        style="SecureShare.Treeview"
    )

    # Column headings
    file_table.heading("filename", text="File Name")
    file_table.heading("file_type", text="File Type")
    file_table.heading("sender", text="Shared By")
    file_table.heading("size", text="Size")
    file_table.heading("permission", text="Permission")
    file_table.heading("shared", text="Shared Date & Time")

    # Column widths
    file_table.column(
        "filename",
        width=145,
        minwidth=115,
        anchor="w",
        stretch=True
    )

    file_table.column(
        "file_type",
        width=65,
        minwidth=55,
        anchor="center",
        stretch=False
    )

    file_table.column(
        "sender",
        width=85,
        minwidth=70,
        anchor="center",
        stretch=False
    )

    file_table.column(
        "size",
        width=65,
        minwidth=55,
        anchor="center",
        stretch=False
    )

    file_table.column(
        "permission",
        width=90,
        minwidth=80,
        anchor="center",
        stretch=False
    )

    file_table.column(
        "shared",
        width=155,
        minwidth=140,
        anchor="center",
        stretch=False
    )

    # Vertical scrollbar
    scrollbar = ttk.Scrollbar(
        table_frame,
        orient="vertical",
        command=file_table.yview
    )

    file_table.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    configure_table_appearance(
        file_table,
        table_frame,
        scrollbar
    )

    # Keep file information linked to share ID
    received_files_by_id = {}

    # Insert received files
    for index, file in enumerate(files):

        share_id = str(file["share_id"])

        permission_label = (
            "Download"
            if file["permission"] == "download"
            else "View Only"
        )

        received_files_by_id[share_id] = file

        file_table.insert(
            "",
            "end",
            iid=share_id,
            values=table_cell_values(
                file["original_filename"],
                get_file_type(file["original_filename"]),
                file["sender_username"],
                format_file_size(file["file_size"]),
                permission_label,
                format_upload_time(file["shared_at"])
            ),
            tags=(
                "evenrow" if index % 2 == 0 else "oddrow",
            )
        )

    # Action buttons
    actions = tk.Frame(dashboard_content, bg=BG)
    actions.pack(fill="x", pady=(15, 0))

    # Download selected file
    def download_selected_file():

        selected_items = file_table.selection()

        if not selected_items:

            messagebox.showwarning(
                "Select File",
                "Please select a file from the table first."
            )

            return

        share_id = selected_items[0]
        selected_file = received_files_by_id.get(share_id)

        if selected_file is None:
            return

        if selected_file["permission"] != "download":

            messagebox.showwarning(
                "Download Not Allowed",
                "The sender has given you View Only permission for this file."
            )

            return

        # Ask where to save the decrypted file
        destination_path = filedialog.asksaveasfilename(
            title="Save Received File",
            initialfile=selected_file["original_filename"],
            filetypes=[
                ("All Files", "*.*")
            ]
        )

        if not destination_path:
            return

        try:

            result = download_shared_file(
                share_id=share_id,
                receiver_username=current_username,
                receiver_private_key=current_private_key,
                destination_path=destination_path
            )

        except Exception as error:

            print("File download error:", error)

            messagebox.showerror(
                "Download Failed",
                str(error)
            )

            return

        messagebox.showinfo(
            "Download Successful",
            (
                f"{result['original_filename']} has been downloaded successfully.\n\n"
                f"Saved Location:\n{result['saved_path']}\n\n"
                "SHA-256 Integrity Check: Passed"
            )
        )

    # View selected file
    def view_selected_file():

        selected_items = file_table.selection()

        if not selected_items:

            messagebox.showwarning(
                "Select File",
                "Please select a file from the table first."
            )

            return

        share_id = selected_items[0]
        selected_file = received_files_by_id.get(share_id)

        if selected_file is None:
            return

        if selected_file["permission"] != "view_only":

            messagebox.showinfo(
                "Download Permission",
                "This file has Download permission. Use the Download button instead."
            )

            return

        try:

            result = view_shared_file(
                share_id=share_id,
                receiver_username=current_username,
                receiver_private_key=current_private_key
            )

        except Exception as error:

            print("File viewing error:", error)

            messagebox.showerror(
                "Unable to View File",
                str(error)
            )

            return

        # The preview window supports UTF-8 text files
        try:

            file_content = result["file_data"].decode("utf-8")

        except UnicodeDecodeError:

            messagebox.showinfo(
                "Preview Not Available",
                (
                    "The file was decrypted and its SHA-256 integrity check passed, "
                    "but this preview currently supports UTF-8 text files only."
                )
            )

            return

        show_text_preview(
            result["original_filename"],
            file_content
        )

    make_button(
        actions,
        "Download Selected File",
        download_selected_file
    ).pack(side="left", padx=(0, 10))

    make_button(
        actions,
        "View Selected File",
        view_selected_file,
        primary=False
    ).pack(side="left")

    # Permission note
    tk.Label(
        dashboard_content,
        text=(
            "Note: View Only files can be previewed here when they are UTF-8 text files. "
            "This application-level permission cannot prevent someone from copying "
            "content they can already view."
        ),
        font=("Segoe UI", 9),
        fg=MUTED,
        bg=BG,
        wraplength=650,
        justify="left"
    ).pack(anchor="w", pady=(12, 0))

    tk.Label(
        dashboard_content,
        text=(
            "Security Note: When someone shares a file with you, "
            "its AES encryption key is protected using your RSA "
            "public key with RSA-OAEP and SHA-256."
        ),
        font=("Segoe UI", 9),
        fg=MUTED,
        bg=BG,
        wraplength=650,
        justify="left"
    ).pack(anchor="w", pady=(12, 8))

    tk.Label(
        dashboard_content,
        text=(
            "Security Note: When you view or download a shared file, "
            "your RSA private key unlocks its AES encryption key. "
            "The file is then decrypted using AES-256-GCM, and its "
            "SHA-256 hash is checked to verify its integrity."
        ),
        font=("Segoe UI", 9),
        fg=MUTED,
        bg=BG,
        wraplength=650,
        justify="left"
    ).pack(anchor="w", pady=(0, 5))


# My Shared Files page
def show_my_shared_files_page():

    tk.Label(
        dashboard_content,
        text="My Shared Files",
        font=("Segoe UI", 23, "bold"),
        fg=NAVY,
        bg=BG
    ).pack(anchor="w")

    tk.Label(
        dashboard_content,
        text="View and manage the files you have shared with other users.",
        font=("Segoe UI", 10),
        fg=MUTED,
        bg=BG
    ).pack(anchor="w", pady=(5, 15))

    # Get shared files
    try:

        shared_files = get_my_shared_files(current_username)

    except Exception as error:

        print("My shared files error:", error)

        messagebox.showerror(
            "Error",
            f"Could not load your shared files.\n\n{error}"
        )

        return

    # Header row
    files_header = tk.Frame(dashboard_content, bg=BG)
    files_header.pack(fill="x", pady=(0, 10))

    tk.Label(
        files_header,
        text=f"Files You Have Shared ({len(shared_files)})",
        font=("Segoe UI", 14, "bold"),
        fg=NAVY,
        bg=BG
    ).pack(side="left")

    make_button(
        files_header,
        "Refresh",
        lambda: show_dashboard_page("My Shared Files"),
        primary=False
    ).pack(side="right")

    # Empty message
    if not shared_files:

        empty_card = tk.Frame(
            dashboard_content,
            bg=WHITE,
            highlightbackground=BORDER,
            highlightthickness=1
        )

        empty_card.pack(fill="x", pady=(5, 0))

        tk.Label(
            empty_card,
            text="No Shared Files Yet",
            font=("Segoe UI", 14, "bold"),
            fg=NAVY,
            bg=WHITE
        ).pack(pady=(25, 8))

        tk.Label(
            empty_card,
            text="Files you share with other users will appear here.",
            font=("Segoe UI", 10),
            fg=MUTED,
            bg=WHITE
        ).pack(pady=(0, 25))

        return

    # Table container
    table_card = tk.Frame(
        dashboard_content,
        bg=WHITE,
        highlightbackground=BORDER,
        highlightthickness=1
    )

    table_card.pack(fill="both", expand=True)

    table_frame = tk.Frame(table_card, bg=WHITE)
    table_frame.pack(fill="both", expand=True, padx=12, pady=12)

    # Table columns
    columns = (
        "filename",
        "file_type",
        "recipient",
        "size",
        "permission",
        "shared",
        "status"
    )

    shared_table = ttk.Treeview(
        table_frame,
        columns=columns,
        show="headings",
        height=10,
        style="SecureShare.Treeview"
    )

    # Table headings
    shared_table.heading("filename", text="File Name")
    shared_table.heading("file_type", text="File Type")
    shared_table.heading("recipient", text="Shared With")
    shared_table.heading("size", text="Size")
    shared_table.heading("permission", text="Permission")
    shared_table.heading("shared", text="Shared Date & Time")
    shared_table.heading("status", text="Status")

    # Column widths
    shared_table.column(
        "filename",
        width=130,
        minwidth=105,
        anchor="w",
        stretch=True
    )

    shared_table.column(
        "file_type",
        width=65,
        minwidth=55,
        anchor="center",
        stretch=False
    )

    shared_table.column(
        "recipient",
        width=85,
        minwidth=70,
        anchor="center",
        stretch=False
    )

    shared_table.column(
        "size",
        width=65,
        minwidth=55,
        anchor="center",
        stretch=False
    )

    shared_table.column(
        "permission",
        width=85,
        minwidth=75,
        anchor="center",
        stretch=False
    )

    shared_table.column(
        "shared",
        width=145,
        minwidth=130,
        anchor="center",
        stretch=False
    )

    shared_table.column(
        "status",
        width=70,
        minwidth=60,
        anchor="center",
        stretch=False
    )

    # Vertical scrollbar
    scrollbar = ttk.Scrollbar(
        table_frame,
        orient="vertical",
        command=shared_table.yview
    )

    shared_table.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    configure_table_appearance(
        shared_table,
        table_frame,
        scrollbar
    )

    # Keep sharing information linked to share ID
    shared_files_by_id = {}

    # Insert shared files
    for index, file in enumerate(shared_files):

        share_id = str(file["share_id"])

        permission_label = (
            "Download"
            if file["permission"] == "download"
            else "View Only"
        )

        status_label = (
            "Active"
            if file["status"] == "active"
            else "Revoked"
        )

        shared_files_by_id[share_id] = file

        shared_table.insert(
            "",
            "end",
            iid=share_id,
            values=table_cell_values(
                file["original_filename"],
                get_file_type(file["original_filename"]),
                file["receiver_username"],
                format_file_size(file["file_size"]),
                permission_label,
                format_upload_time(file["shared_at"]),
                status_label
            ),
            tags=(
                "evenrow" if index % 2 == 0 else "oddrow",
            )
        )

    # Action buttons
    actions = tk.Frame(dashboard_content, bg=BG)
    actions.pack(fill="x", pady=(15, 0))

    # Revoke access to selected file
    def revoke_selected_access():

        selected_items = shared_table.selection()

        if not selected_items:

            messagebox.showwarning(
                "Select File",
                "Please select a shared file from the table first."
            )

            return

        share_id = selected_items[0]

        selected_file = shared_files_by_id.get(share_id)

        if selected_file is None:
            return

        # Check access status
        if selected_file["status"] == "revoked":

            messagebox.showinfo(
                "Access Already Revoked",
                "Access to this file has already been revoked."
            )

            return

        # Ask for confirmation
        confirm = messagebox.askyesno(
            "Confirm Access Revocation",
            (
                f"Are you sure you want to revoke access to this file?\n\n"
                f"File: {selected_file['original_filename']}\n"
                f"Recipient: {selected_file['receiver_username']}\n\n"
                "The recipient will no longer be able to access "
                "this file through SecureShare."
            )
        )

        if not confirm:
            return

        try:

            result = revoke_file_access(
                share_id=share_id,
                sender_username=current_username
            )

        except Exception as error:

            print("Access revocation error:", error)

            messagebox.showerror(
                "Revocation Failed",
                str(error)
            )

            return

        messagebox.showinfo(
            "Access Revoked Successfully",
            (
                f"Access has been revoked successfully.\n\n"
                f"File: {result['original_filename']}\n"
                f"Recipient: {result['receiver_username']}"
            )
        )

        show_dashboard_page("My Shared Files")

    # Revoke button
    make_button(
        actions,
        "Revoke Access",
        revoke_selected_access
    ).pack(side="left")

    # Information note
    tk.Label(
        dashboard_content,
        text=(
            "Note: Revoking access prevents the recipient from viewing or "
            "downloading the file through SecureShare. It cannot delete "
            "copies that the recipient downloaded before revocation."
        ),
        font=("Segoe UI", 9),
        fg=MUTED,
        bg=BG,
        wraplength=680,
        justify="left"
        ).pack(anchor="w", pady=(12, 0))

    # Access revocation security note
    tk.Label(
        dashboard_content,
        text=(
            "Security Note: When you revoke access to a shared file, "
            "the recipient can no longer view or download it through "
            "the application."
        ),
        font=("Segoe UI", 9),
        fg=MUTED,
        bg=BG,
        wraplength=680,
        justify="left"
    ).pack(anchor="w", pady=(12, 5))

    # Downloaded copy security note
    tk.Label(
        dashboard_content,
        text=(
            "Security Note: Revoking access cannot delete a copy "
            "that the recipient has already downloaded."
        ),
        font=("Segoe UI", 9),
        fg=MUTED,
        bg=BG,
        wraplength=680,
        justify="left"
    ).pack(anchor="w", pady=(0, 5))


# Activity History page
def show_activity_history_page():
    tk.Label(
        dashboard_content,
        text="Activity History",
        font=("Segoe UI", 23, "bold"),
        fg=NAVY,
        bg=BG
    ).pack(anchor="w")

    tk.Label(
        dashboard_content,
        text="View the activities performed using your SecureShare account.",
        font=("Segoe UI", 10),
        fg=MUTED,
        bg=BG
    ).pack(anchor="w", pady=(5, 15))

    # Get activity history
    try:

        activities = get_activity_history(current_username)

    except Exception as error:

        print("Activity history error:", error)

        messagebox.showerror(
            "Error",
            f"Could not load activity history.\n\n{error}"
        )

        return

    # Header row
    history_header = tk.Frame(dashboard_content, bg=BG)
    history_header.pack(fill="x", pady=(0, 10))

    tk.Label(
        history_header,
        text=f"Activity Records ({len(activities)})",
        font=("Segoe UI", 14, "bold"),
        fg=NAVY,
        bg=BG
    ).pack(side="left")

    make_button(
        history_header,
        "Refresh",
        lambda: show_dashboard_page("Activity History"),
        primary=False
    ).pack(side="right")

    # Empty message
    if not activities:

        empty_card = tk.Frame(
            dashboard_content,
            bg=WHITE,
            highlightbackground=BORDER,
            highlightthickness=1
        )

        empty_card.pack(fill="x", pady=(5, 0))

        tk.Label(
            empty_card,
            text="No Activity Recorded Yet",
            font=("Segoe UI", 14, "bold"),
            fg=NAVY,
            bg=WHITE
        ).pack(pady=(25, 8))

        tk.Label(
            empty_card,
            text="Your file-sharing activities will appear here.",
            font=("Segoe UI", 10),
            fg=MUTED,
            bg=WHITE
        ).pack(pady=(0, 25))

        return

    # Activity table container
    table_card = tk.Frame(
        dashboard_content,
        bg=WHITE,
        highlightbackground=BORDER,
        highlightthickness=1
    )

    table_card.pack(fill="both", expand=True)

    table_frame = tk.Frame(table_card, bg=WHITE)
    table_frame.pack(fill="both", expand=True, padx=12, pady=12)

    # Table columns
    columns = (
        "action",
        "filename",
        "file_type",
        "details",
        "created"
    )

    activity_table = ttk.Treeview(
        table_frame,
        columns=columns,
        show="headings",
        height=12,
        style="SecureShare.Treeview"
    )

    # Column headings
    activity_table.heading("action", text="Action")
    activity_table.heading("filename", text="File Name")
    activity_table.heading("file_type", text="File Type")
    activity_table.heading("details", text="Details")
    activity_table.heading("created", text="Date & Time")

    # Column widths
    activity_table.column(
        "action",
        width=95,
        minwidth=85,
        anchor="center",
        stretch=False
    )

    activity_table.column(
        "filename",
        width=125,
        minwidth=105,
        anchor="w",
        stretch=True
    )

    activity_table.column(
        "file_type",
        width=65,
        minwidth=55,
        anchor="center",
        stretch=False
    )

    activity_table.column(
        "details",
        width=190,
        minwidth=155,
        anchor="w",
        stretch=True
    )

    activity_table.column(
        "created",
        width=165,
        minwidth=155,
        anchor="center",
        stretch=False
    )

    # Vertical scrollbar
    scrollbar = ttk.Scrollbar(
        table_frame,
        orient="vertical",
        command=activity_table.yview
    )

    activity_table.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    configure_table_appearance(
        activity_table,
        table_frame,
        scrollbar
    )

    # Insert activity records
    for index, activity in enumerate(activities):

        filename = activity["file_name"] or "-"

        activity_table.insert(
            "",
            "end",
            values=table_cell_values(
                activity["action"],
                filename,
                get_file_type(filename),
                activity["details"] or "-",
                format_upload_time(activity["created_at"])
            ),
            tags=(
                "evenrow" if index % 2 == 0 else "oddrow",
            )
        )

    # Information note
    tk.Label(
        dashboard_content,
        text=(
            "Activity History displays the actions recorded for your account, "
            "including file uploads, sharing, receiving, downloading, viewing "
            "and access revocation."
        ),
        font=("Segoe UI", 9),
        fg=MUTED,
        bg=BG,
        wraplength=680,
        justify="left"
    ).pack(anchor="w", pady=(12, 0))


# Account Settings page
def show_account_settings_page():

    tk.Label(
        dashboard_content,
        text="Account Settings",
        font=("Segoe UI", 23, "bold"),
        fg=NAVY,
        bg=BG
    ).pack(anchor="w")

    tk.Label(
        dashboard_content,
        text="View your account information and manage your password.",
        font=("Segoe UI", 10),
        fg=MUTED,
        bg=BG
    ).pack(anchor="w", pady=(5, 18))

    # Get account information
    try:

        account = get_account_information(current_username)

    except Exception as error:

        print("Account information error:", error)

        messagebox.showerror(
            "Error",
            f"Could not load account information.\n\n{error}"
        )

        return

    if account is None:

        messagebox.showerror(
            "Account Error",
            "Your account information could not be found."
        )

        return

    # Format account creation date
    account_created = format_upload_time(
        account["created_at"]
    )

    # Account information card
    account_card = tk.Frame(
        dashboard_content,
        bg=WHITE,
        highlightbackground=BORDER,
        highlightthickness=1
    )

    account_card.pack(fill="x", pady=(0, 18))

    tk.Label(
        account_card,
        text="Account Information",
        font=("Segoe UI", 15, "bold"),
        fg=NAVY,
        bg=WHITE
    ).pack(anchor="w", padx=20, pady=(17, 12))

    details_frame = tk.Frame(account_card, bg=WHITE)
    details_frame.pack(fill="x", padx=20, pady=(0, 18))

    details_frame.columnconfigure(0, weight=1)
    details_frame.columnconfigure(1, weight=1)
    details_frame.columnconfigure(2, weight=1)

    # Username information
    tk.Label(
        details_frame,
        text="Username",
        font=("Segoe UI", 9, "bold"),
        fg=MUTED,
        bg=WHITE
    ).grid(
        row=0,
        column=0,
        sticky="w",
        pady=(0, 5)
    )

    tk.Label(
        details_frame,
        text=account["username"],
        font=("Segoe UI", 12, "bold"),
        fg=NAVY,
        bg=WHITE
    ).grid(
        row=1,
        column=0,
        sticky="w"
    )

    # SecureShare ID information
    tk.Label(
        details_frame,
        text="SecureShare ID",
        font=("Segoe UI", 9, "bold"),
        fg=MUTED,
        bg=WHITE
    ).grid(
        row=0,
        column=1,
        sticky="w",
        pady=(0, 5)
    )

    tk.Label(
        details_frame,
        text=account["secure_share_id"],
        font=("Segoe UI", 12, "bold"),
        fg=BLUE,
        bg=WHITE
    ).grid(
        row=1,
        column=1,
        sticky="w"
    )

    # Account creation date
    tk.Label(
        details_frame,
        text="Account Created",
        font=("Segoe UI", 9, "bold"),
        fg=MUTED,
        bg=WHITE
    ).grid(
        row=0,
        column=2,
        sticky="w",
        pady=(0, 5)
    )

    tk.Label(
        details_frame,
        text=account_created,
        font=("Segoe UI", 11, "bold"),
        fg=NAVY,
        bg=WHITE
    ).grid(
        row=1,
        column=2,
        sticky="w"
    )

    # Explain how the SecureShare ID is used
    tk.Label(
        details_frame,
        text="Share this ID with other users so they can find your account.",
        font=("Segoe UI", 9),
        fg=MUTED,
        bg=WHITE
    ).grid(
        row=2,
        column=0,
        columnspan=3,
        sticky="w",
        pady=(12, 0)
    )

    # Change password card
    password_card = tk.Frame(
        dashboard_content,
        bg=WHITE,
        highlightbackground=BORDER,
        highlightthickness=1
    )

    password_card.pack(fill="x")

    tk.Label(
        password_card,
        text="Change Password",
        font=("Segoe UI", 15, "bold"),
        fg=NAVY,
        bg=WHITE
    ).pack(anchor="w", padx=20, pady=(17, 5))

    tk.Label(
        password_card,
        text=(
            "Enter your current password and choose a new password "
            "to update your account security."
        ),
        font=("Segoe UI", 9),
        fg=MUTED,
        bg=WHITE,
        wraplength=650,
        justify="left"
    ).pack(anchor="w", padx=20, pady=(0, 12))

    password_form = tk.Frame(password_card, bg=WHITE)
    password_form.pack(fill="x", padx=20, pady=(0, 15))

    # Current password
    tk.Label(
        password_form,
        text="Current Password",
        font=("Segoe UI", 10, "bold"),
        fg=TEXT,
        bg=WHITE
    ).pack(anchor="w")

    current_password_entry = make_entry(
        password_form,
        show="*"
    )

    # New password
    tk.Label(
        password_form,
        text="New Password",
        font=("Segoe UI", 10, "bold"),
        fg=TEXT,
        bg=WHITE
    ).pack(anchor="w")

    new_password_entry = make_entry(
        password_form,
        show="*"
    )

    # Confirm new password
    tk.Label(
        password_form,
        text="Confirm New Password",
        font=("Segoe UI", 10, "bold"),
        fg=TEXT,
        bg=WHITE
    ).pack(anchor="w")

    confirm_password_entry = make_entry(
        password_form,
        show="*"
    )

    # Show or hide passwords
    show_password_var = tk.BooleanVar(value=False)

    def toggle_password_visibility():

        visibility = (
            ""
            if show_password_var.get()
            else "*"
        )

        current_password_entry.configure(show=visibility)
        new_password_entry.configure(show=visibility)
        confirm_password_entry.configure(show=visibility)

    tk.Checkbutton(
        password_form,
        text="Show Passwords",
        variable=show_password_var,
        command=toggle_password_visibility,
        font=("Segoe UI", 9),
        fg=MUTED,
        bg=WHITE,
        activebackground=WHITE,
        activeforeground=NAVY,
        selectcolor=WHITE,
        cursor="hand2"
    ).pack(anchor="w", pady=(0, 12))

    # Change password button function
    def update_password():

        current_password = current_password_entry.get()
        new_password = new_password_entry.get()
        confirm_password = confirm_password_entry.get()

        if not current_password or not new_password or not confirm_password:

            messagebox.showwarning(
                "Missing Information",
                "Please fill in all password fields."
            )

            return

        if len(new_password) < 8:

            messagebox.showwarning(
                "Weak Password",
                "New password must contain at least 8 characters."
            )

            return

        if current_password == new_password:

            messagebox.showwarning(
                "Password Error",
                "New password must be different from the current password."
            )

            return

        if new_password != confirm_password:

            messagebox.showerror(
                "Password Error",
                "New password and confirm password do not match."
            )

            return

        try:

            success, message = change_user_password(
                current_username,
                current_password,
                new_password
            )

        except Exception as error:

            print("Password change error:", error)

            messagebox.showerror(
                "Password Change Failed",
                f"An error occurred while changing your password.\n\n{error}"
            )

            return

        if success:

            messagebox.showinfo(
                "Password Updated",
                (
                    "Your password has been changed successfully.\n\n"
                    "Your existing files and sharing records remain available."
                )
            )

            show_dashboard_page("Account Settings")

        else:

            messagebox.showerror(
                "Password Change Failed",
                message
            )

    # Update password button
    make_button(
        password_form,
        "Change Password",
        update_password
    ).pack(anchor="w", pady=(0, 5))

        # Password hashing security note
    tk.Label(
        dashboard_content,
        text=(
            "Security Note: Your new password is protected using "
            "PBKDF2-HMAC-SHA256 with 600,000 iterations and a random salt."
        ),
        font=("Segoe UI", 9),
        fg=MUTED,
        bg=BG,
        wraplength=680,
        justify="left"
    ).pack(anchor="w", pady=(12, 5))

    # RSA private key protection security note
    tk.Label(
        dashboard_content,
        text=(
            "Security Note: Your current password is used to unlock "
            "your existing encrypted RSA private key before it is "
            "protected again using your new password."
        ),
        font=("Segoe UI", 9),
        fg=MUTED,
        bg=BG,
        wraplength=680,
        justify="left"
    ).pack(anchor="w", pady=(0, 5))

    # RSA key pair preservation security note
    tk.Label(
        dashboard_content,
        text=(
            "Security Note: When you change your password, your existing "
            "RSA key pair is preserved, so you can continue accessing "
            "your previously uploaded and shared files."
        ),
        font=("Segoe UI", 9),
        fg=MUTED,
        bg=BG,
        wraplength=680,
        justify="left"
    ).pack(anchor="w", pady=(0, 5))

    # Delete account card
    delete_card = tk.Frame(
        dashboard_content,
        bg=WHITE,
        highlightbackground="#F1C7C7",
        highlightthickness=1
    )

    delete_card.pack(fill="x", pady=(18, 0))

    tk.Label(
        delete_card,
        text="Delete Account",
        font=("Segoe UI", 15, "bold"),
        fg="#B42318",
        bg=WHITE
    ).pack(anchor="w", padx=20, pady=(17, 5))

    tk.Label(
        delete_card,
        text=(
            "Permanently delete your SecureShare account, uploaded files "
            "stored in the application, sharing records, and activity history. "
            "This action cannot be undone. Copies already downloaded by other "
            "users cannot be removed."
        ),
        font=("Segoe UI", 9),
        fg=MUTED,
        bg=WHITE,
        wraplength=680,
        justify="left"
    ).pack(anchor="w", padx=20, pady=(0, 12))

    # Delete account after password verification and confirmation
    def delete_account():

        global current_username, current_private_key

        password = simpledialog.askstring(
            "Verify Password",
            "Enter your current password to continue:",
            show="*",
            parent=root
        )

        # Stop if the user closes or cancels the password prompt
        if password is None:
            return

        if not password:

            messagebox.showwarning(
                "Password Required",
                "Please enter your current password."
            )
            return

        # Verify the current password before showing final confirmation
        try:
            password_is_correct = verify_user(
                current_username,
                password
            )

        except Exception as error:

            print("Account deletion password check error:", error)

            messagebox.showerror(
                "Verification Failed",
                "An error occurred while verifying your password. "
                "Your account has not been deleted."
            )
            return

        if not password_is_correct:

            messagebox.showerror(
                "Verification Failed",
                "Incorrect password. Your account has not been deleted."
            )
            return

        # Ask for final confirmation only after password verification
        confirm_deletion = messagebox.askyesno(
            "Confirm Account Deletion",
            (
                "Your password has been verified.\n\n"
                "Are you sure you want to permanently delete your "
                "SecureShare account?\n\n"
                "Your account, uploaded files stored in SecureShare, "
                "sharing records, and activity history will be deleted.\n\n"
                "Copies already downloaded by other users cannot be removed.\n\n"
                "This action cannot be undone."
            ),
            icon="warning",
            parent=root
        )

        if not confirm_deletion:
            return

        # Import the deletion function when it is needed
        try:
            from file_manager import delete_user_account

        except ImportError as error:

            print("Account deletion function is not available:", error)

            messagebox.showerror(
                "Feature Not Ready",
                (
                    "The account deletion backend has not been added yet.\n\n"
                    "Please update file_manager.py and database.py before "
                    "using this feature."
                )
            )
            return

        # Delete the account and its stored data
        try:
            delete_user_account(current_username)

        except Exception as error:

            print("Account deletion error:", error)

            messagebox.showerror(
                "Account Deletion Failed",
                (
                    "Your account could not be deleted.\n\n"
                    f"Details: {error}"
                )
            )
            return

        # Clear the active session and return to the login page
        current_private_key = None
        current_username = ""

        show_login()

        messagebox.showinfo(
            "Account Deleted",
            "Your SecureShare account has been permanently deleted."
        )

    # Styled delete account button
    tk.Button(
        delete_card,
        text="Delete Account",
        command=delete_account,
        bg="#FDECEC",
        fg="#B42318",
        activebackground="#F8D7DA",
        activeforeground="#912018",
        font=("Segoe UI", 10, "bold"),
        relief="solid",
        bd=1,
        padx=12,
        pady=10,
        cursor="hand2"
    ).pack(anchor="w", padx=20, pady=(0, 17))


# Other dashboard sections
def show_placeholder_page(page_name):

    descriptions = {
        "Upload Files": "Select and securely upload files from your computer.",
        "Share Files": "Find registered users by SecureShare ID and share files with them.",
        "Received Files": "View files that other users have shared with you.",
        "My Shared Files": "Manage the files you have shared with other users.",
        "Activity History": "View your file-sharing activity and account actions.",
        "Account Settings": "View and manage your account information."
    }

    tk.Label(
        dashboard_content,
        text=page_name,
        font=("Segoe UI", 23, "bold"),
        fg=NAVY,
        bg=BG
    ).pack(anchor="w")

    tk.Label(
        dashboard_content,
        text=descriptions.get(page_name, ""),
        font=("Segoe UI", 10),
        fg=MUTED,
        bg=BG,
        wraplength=650,
        justify="left"
    ).pack(anchor="w", pady=(5, 25))

    card = tk.Frame(
        dashboard_content,
        bg=WHITE,
        highlightbackground=BORDER,
        highlightthickness=1
    )

    card.pack(fill="x", pady=10)

    tk.Label(
        card,
        text="Feature Under Development",
        font=("Segoe UI", 15, "bold"),
        fg=NAVY,
        bg=WHITE
    ).pack(anchor="w", padx=25, pady=(25, 10))

    tk.Label(
        card,
        text=(
            "This section is part of the SecureShare project. "
            "We will implement its functionality in the upcoming steps."
        ),
        font=("Segoe UI", 10),
        fg=MUTED,
        bg=WHITE,
        wraplength=600,
        justify="left"
    ).pack(anchor="w", padx=25, pady=(0, 20))

    make_button(
        card,
        "Back to Dashboard",
        lambda: show_dashboard_page("Dashboard"),
        primary=False
    ).pack(anchor="w", padx=25, pady=(0, 25))


# Change dashboard section
def show_dashboard_page(page_name):

    for widget in dashboard_content.winfo_children():
        widget.destroy()

    # Start the selected page from the top
    if dashboard_canvas is not None:
        dashboard_canvas.yview_moveto(0)

    # Highlight selected navigation button
    for name, button in nav_buttons.items():

        if name == page_name:
            button.configure(bg="#2D5F94")
        else:
            button.configure(bg=NAVY)

    if page_name == "Dashboard":

        show_dashboard_home()

    elif page_name == "Upload Files":

        show_upload_files_page()

    elif page_name == "Share Files":

        show_share_files_page()

    elif page_name == "Received Files":

        show_received_files_page()

    elif page_name == "My Shared Files":

        show_my_shared_files_page()

    elif page_name == "Activity History":

        show_activity_history_page()

    elif page_name == "Account Settings":

        show_account_settings_page()

    else:

        show_placeholder_page(page_name)


# Main dashboard layout
def show_dashboard(username):

    global dashboard_content, dashboard_canvas
    global nav_buttons, current_username, dashboard_logo_image

    current_username = username

    clear_screen()

    # Top header
    header = tk.Frame(root, bg=WHITE, height=70)
    header.pack(fill="x")
    header.pack_propagate(False)

    # Brand area containing the logo and application name.
    header_brand = tk.Frame(header, bg=WHITE)
    header_brand.pack(side="left", padx=25)

    dashboard_logo_image = load_secure_share_logo(48)

    if dashboard_logo_image is not None:

        dashboard_logo_label = tk.Label(
            header_brand,
            image=dashboard_logo_image,
            bg=WHITE,
            bd=0
        )

        dashboard_logo_label.pack(
            side="left",
            padx=(0, 10),
            pady=8
        )

        dashboard_logo_label.image = dashboard_logo_image

    tk.Label(
        header_brand,
        text="SecureShare",
        font=("Segoe UI", 20, "bold"),
        fg=NAVY,
        bg=WHITE
    ).pack(side="left")

    right_header = tk.Frame(header, bg=WHITE)
    right_header.pack(side="right", padx=25)

    tk.Label(
        right_header,
        text=f"Welcome, {username}",
        font=("Segoe UI", 10, "bold"),
        fg=TEXT,
        bg=WHITE
    ).pack(side="left", padx=(0, 15))

    make_button(
        right_header,
        "Logout",
        logout,
        primary=False
    ).pack(side="left")

    # Main body
    body = tk.Frame(root, bg=BG)
    body.pack(fill="both", expand=True)

    # Left navigation sidebar
    sidebar = tk.Frame(body, bg=NAVY, width=220)
    sidebar.pack(side="left", fill="y")
    sidebar.pack_propagate(False)

    # Main menu heading
    tk.Label(
        sidebar,
        text="MAIN MENU",
        font=("Segoe UI", 9, "bold"),
        fg="#B9CBE0",
        bg=NAVY
    ).pack(anchor="w", padx=22, pady=(25, 8))

    # Horizontal separator below MAIN MENU
    tk.Frame(
        sidebar,
        bg="#49617A",
        height=1
    ).pack(fill="x", padx=22, pady=(0, 12))

    # Navigation buttons
    pages = [
        "Dashboard",
        "Upload Files",
        "Share Files",
        "Received Files",
        "My Shared Files",
        "Activity History",
        "Account Settings"
    ]

    nav_buttons = {}

    for page in pages:

        button = tk.Button(
            sidebar,
            text=page,
            font=("Segoe UI", 10),
            fg=WHITE,
            bg=NAVY,
            activebackground="#2D5F94",
            activeforeground=WHITE,
            relief="flat",
            bd=0,
            anchor="w",
            padx=22,
            pady=12,
            cursor="hand2",
            command=lambda selected=page: show_dashboard_page(selected)
        )

        button.pack(fill="x")
        nav_buttons[page] = button

    # Main content container
    content_area = tk.Frame(body, bg=BG)
    content_area.pack(
        side="left",
        fill="both",
        expand=True
    )

    # Scrollable canvas
    content_canvas = tk.Canvas(
        content_area,
        bg=BG,
        highlightthickness=0
    )

    dashboard_canvas = content_canvas

    # Vertical scrollbar
    content_scrollbar = ttk.Scrollbar(
        content_area,
        orient="vertical",
        command=content_canvas.yview
    )

    content_canvas.configure(
        yscrollcommand=content_scrollbar.set
    )

    content_scrollbar.pack(
        side="right",
        fill="y"
    )

    content_canvas.pack(
        side="left",
        fill="both",
        expand=True
    )

    # Frame inside the canvas
    scroll_frame = tk.Frame(
        content_canvas,
        bg=BG
    )

    canvas_window = content_canvas.create_window(
        (0, 0),
        window=scroll_frame,
        anchor="nw"
    )

    # Update scrollable area
    def update_scroll_region(event=None):

        content_canvas.configure(
            scrollregion=content_canvas.bbox("all")
        )

    scroll_frame.bind(
        "<Configure>",
        update_scroll_region
    )

    # Adjust content width
    def resize_scroll_frame(event):

        content_canvas.itemconfigure(
            canvas_window,
            width=event.width
        )

    content_canvas.bind(
        "<Configure>",
        resize_scroll_frame
    )

    # Dashboard content frame
    dashboard_content = tk.Frame(
        scroll_frame,
        bg=BG
    )

    dashboard_content.pack(
        fill="both",
        expand=True,
        padx=30,
        pady=30
    )

    # Mouse wheel scrolling
    def scroll_with_mousewheel(event):

        if event.delta > 0:
            content_canvas.yview_scroll(-1, "units")

        elif event.delta < 0:
            content_canvas.yview_scroll(1, "units")

        return "break"

    # Two-finger touchpad scrolling
    def scroll_with_touchpad(event):

        delta_x, delta_y = root.tk.splitlist(
            root.tk.call("tk::PreciseScrollDeltas", event.delta)
        )

        root.tk.call(
            "tk::ScrollByPixels",
            content_canvas,
            int(delta_x),
            int(delta_y)
        )

        return "break"

    root.bind_all("<MouseWheel>", scroll_with_mousewheel)
    root.bind_all("<TouchpadScroll>", scroll_with_touchpad)

    # Open dashboard home page
    show_dashboard_page("Dashboard")


# Start application
if __name__ == "__main__":

    create_database()

    show_login()

    root.mainloop()
