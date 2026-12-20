"""
BMChecksum: A file hashing program to store and later verify the checksums of files
Copyright (C) 2025 Barrie Millar

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program.  If not, see <https://www.gnu.org/licenses/>.
"""

import core as bmc
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext
import os
import queue
import threading

# How often, in milliseconds, the interface collects messages from a running operation
MESSAGE_CHECK_INTERVAL = 50
# The most messages added to the output display in one go, so that the interface stays
# responsive even when an operation produces a great many messages quickly
MESSAGES_PER_CHECK = 500
# Placed on the message queue by a running operation once it has finished
OPERATION_FINISHED = object()


def browse_directory(directory_textbox):
    """
    Opens a file dialog to select a directory and updates the directory_textbox with the selected path.
    :param directory_textbox: The Entry widget to update with the selected directory path
    """

    checksum_directory = filedialog.askdirectory(title="Select Directory")
    if checksum_directory:
        if os.name == "nt":  # Check if the operating system is Windows
            checksum_directory = checksum_directory.replace(
                "/", "\\"
            )  # Ensure Windows standard paths
        directory_textbox.delete(0, tk.END)
        directory_textbox.insert(0, checksum_directory)


def validate_directory(directory_textbox, buttons):
    """
    Validates the directory path in the directory_textbox and enables/disables buttons accordingly.
    :param directory_textbox: The Entry widget containing the directory path
    :param buttons: A list of button widgets to enable/disable
    """
    directory = directory_textbox.get()
    if os.path.isdir(directory):  # Check if the path is a valid directory
        disable_interface_buttons(buttons, False)  # Enable buttons
    else:
        disable_interface_buttons(buttons, True)  # Disable buttons


def disable_interface_buttons(buttons, state):
    """
    Sets whether the passed buttons are disabled or not
    :param buttons: A list of button widgets to enable/disable
    :param state: True for disabled
    """
    for button in buttons:
        if state == True:
            button.config(state=tk.DISABLED)  # Set button state
        else:
            button.config(state=tk.NORMAL)


def run_operation(button_index, directory, message_queue):
    """
    Runs the operation matching the clicked button. This is run on a separate thread so that
    the interface stays responsive, and so it must never touch any Tkinter widget. Messages
    are instead placed on the message queue for the interface to collect.
    :param button_index: The index of the clicked button
    :param directory: A string containing the directory path
    :param message_queue: The queue that messages for the output display are placed on
    """

    try:
        if button_index == 0:
            # Calculate all checksums
            bmc.start_checksum_process(directory, 0, message_queue.put)
        elif button_index == 1:
            # Calculate MD5 checksums
            bmc.start_checksum_process(directory, 1, message_queue.put)
        elif button_index == 2:
            # Calculate SHA-1 checksums
            bmc.start_checksum_process(directory, 2, message_queue.put)
        elif button_index == 3:
            # Verify checksums
            bmc.start_verification_process(directory, False, message_queue.put)
        elif button_index == 4:
            # Verify checksums in all direct subfolders
            bmc.verify_all_checksums_in_all_direct_subdirectories(
                directory, message_queue.put
            )
        elif button_index == 5:
            # Upgrade legacy checksums
            bmc.start_upgrade_process(directory, message_queue.put)
        elif button_index == 6:
            # Seek out and verify checksums in every directory holding checksum data
            bmc.verify_all_checksums_in_all_subdirectories(
                directory, message_queue.put
            )
        elif button_index == 7:
            # Seek out and verify checksums in only the top level directories holding checksum data
            bmc.verify_top_level_checksums_in_all_subdirectories(
                directory, message_queue.put
            )
    finally:
        # Always tell the interface that the operation is over, so that it is never left locked
        message_queue.put(OPERATION_FINISHED)


def collect_messages(
    main_window, message_queue, output_display, finish_operation
):
    """
    Moves messages from a running operation onto the output display. This runs on the
    interface thread and reschedules itself until the operation has finished.
    :param main_window: The main application window
    :param message_queue: The queue that the running operation places messages on
    :param output_display: The scrolled text widget to display output
    :param finish_operation: The function to call once the operation has finished
    """

    for _ in range(MESSAGES_PER_CHECK):
        try:
            message = message_queue.get_nowait()
        except queue.Empty:
            break
        if message is OPERATION_FINISHED:
            finish_operation()
            return
        output_display.insert(tk.END, message + "\n")
    main_window.after(
        MESSAGE_CHECK_INTERVAL,
        collect_messages,
        main_window,
        message_queue,
        output_display,
        finish_operation,
    )


def handle_button_click(
    button_index,
    main_window,
    buttons,
    directory_controls,
    directory_textbox,
    output_display,
    operation_state,
):
    """
    Handles the button click event by starting the corresponding operation on a separate thread.
    :param button_index: The index of the clicked button
    :param main_window: The main application window
    :param buttons: A list of all buttons widgets
    :param directory_controls: The directory entry and browse button, locked during an operation
    :param directory_textbox: The Entry widget containing the directory path
    :param output_display: The passed text widget to display output
    :param operation_state: A dictionary recording whether an operation is running
    """

    # Ignore any click that arrives while an operation is already running
    if operation_state["running"] == True:
        return

    # Read the directory now, on the interface thread, so the operation works on what was shown
    directory = directory_textbox.get()

    # Clear the output display and lock the interface until the operation has finished
    operation_state["running"] = True
    output_display.delete(1.0, tk.END)
    disable_interface_buttons(buttons, True)
    disable_interface_buttons(directory_controls, True)

    def finish_operation():
        """
        Unlocks the interface once the operation has finished.
        """
        operation_state["running"] = False
        disable_interface_buttons(directory_controls, False)
        # Only enable the buttons if the directory is still a valid one
        validate_directory(directory_textbox, buttons)

    message_queue = queue.Queue()
    threading.Thread(
        target=run_operation,
        args=(button_index, directory, message_queue),
        daemon=True,
    ).start()
    collect_messages(main_window, message_queue, output_display, finish_operation)


def show_quick_guide(output_display):
    """
    Shows the quick guide to every operation in the output display.
    :param output_display: The scrolled text widget to display output
    """

    output_display.delete(1.0, tk.END)
    output_display.insert(tk.END, "\n".join(bmc.return_quick_guide()) + "\n")
    output_display.see(1.0)


def handle_window_close(main_window, operation_state):
    """
    Closes the application, first asking the user to confirm if an operation is still running,
    as closing the window stops that operation before it has finished.
    :param main_window: The main application window
    :param operation_state: A dictionary recording whether an operation is running
    """

    if operation_state["running"] == True:
        if not messagebox.askyesno(
            "Operation in progress",
            "An operation is still running. Closing BMChecksum now will stop it before it "
            "has finished, and its results will be incomplete.\n\nClose anyway?",
            icon=messagebox.WARNING,
            default=messagebox.NO,
        ):
            return
    main_window.destroy()


def main():
    """
    The first function run upon program start to create the main application window using Tkinter
    """

    # Create the main application window

    main_window = tk.Tk()
    main_window.title("BMChecksum version 0.4.0")
    main_window.geometry("725x575")

    # Add PNG image as an application icon

    try:
        icon_path = os.path.join(
            os.path.dirname(__file__),
            "assets" + os.sep + "images" + os.sep + "mainicon.png",
        )
        main_window.iconphoto(False, tk.PhotoImage(file=icon_path))
    except Exception as e:
        print(f"Error loading icon: {e}")

    # Setting main interface row and column weights to 1

    for row in range(4):
        main_window.grid_rowconfigure(row, weight=1)
    main_window.grid_columnconfigure(0, weight=1)

    # Output display section

    output_display = scrolledtext.ScrolledText(main_window, wrap=tk.WORD)
    output_display.grid(row=0, column=0, rowspan=4, padx=5, pady=5, sticky=tk.NSEW)

    # Interface controls section with a documentation label, a row with directory entry and a buttons panel

    # Set label to wrap as needed based on window size.
    doc_display = tk.Label(
        main_window,
        text="Welcome to BMChecksum. Please select the required directory and then the calculate, verify or upgrade buttons to start. Press Help for a quick guide.",
        wraplength=main_window.winfo_width() - 20,
        justify="center",
    )
    main_window.bind(
        "<Configure>", lambda event: doc_display.config(wraplength=event.width - 20)
    )
    doc_display.grid(row=4, column=0, padx=5, pady=5, sticky=tk.EW)

    # Directory selection panel

    directory_frame = tk.Frame(main_window)
    directory_frame.grid(row=5, column=0, padx=5, pady=5, sticky=tk.EW)
    tk.Label(directory_frame, text="Directory:").pack(side=tk.LEFT, padx=5, pady=5)
    directory_textbox = tk.Entry(directory_frame)
    browse_button = tk.Button(
        directory_frame,
        text="Browse",
        command=lambda: browse_directory(directory_textbox),
    )
    browse_button.pack(side=tk.RIGHT, padx=5, pady=5)
    directory_textbox.pack(padx=5, pady=5, fill=tk.X, expand=True)
    # The directory cannot be changed, nor the help shown, while an operation is running.
    # The help button is added to this list once it has been created.
    directory_controls = [directory_textbox, browse_button]

    # Records whether an operation is running, so that the interface can be locked meanwhile
    operation_state = {"running": False}
    main_window.protocol(
        "WM_DELETE_WINDOW", lambda: handle_window_close(main_window, operation_state)
    )

    # Button panel

    button_frame = tk.Frame(main_window)
    button_frame.grid(row=6, column=0, rowspan=4, padx=5, pady=5, sticky=tk.NSEW)
    for cell in range(5):
        button_frame.grid_rowconfigure(cell, weight=1)
        if cell < 2:
            button_frame.grid_columnconfigure(cell, weight=1)
    # The operation buttons in the order they appear, each with the index of the operation it
    # runs in run_operation. The order on screen groups related operations together.
    button_operations = [
        ("Calculate All Checksums", 0),
        ("Calculate MD5 Checksums", 1),
        ("Calculate SHA-1 Checksums", 2),
        ("Verify Checksums", 3),
        ("Verify Checksums In All Direct Subfolders", 4),
        ("Seek And Verify All Checksums", 6),
        ("Seek And Verify Top Level Checksums", 7),
        ("Upgrade Legacy Checksums", 5),
    ]
    # Button list for later access. Width set to 35 pixels minimum
    buttons = [
        tk.Button(button_frame, width=35, text=text) for text, _ in button_operations
    ]

    for index, button in enumerate(buttons):
        # The first button sits on a row of its own stretched across both columns, with every
        # other button following underneath in the standard two column arrangement
        if index == 0:
            buttons[index].grid(
                row=0, column=0, columnspan=2, padx=5, pady=5, sticky=tk.EW
            )
        else:
            buttons[index].grid(
                row=(index - 1) // 2 + 1,
                column=(index - 1) % 2,
                padx=5,
                pady=5,
                sticky=tk.EW,
            )
        buttons[index].config(
            command=lambda idx=button_operations[index][1]: handle_button_click(
                idx,
                main_window,
                buttons,
                directory_controls,
                directory_textbox,
                output_display,
                operation_state,
            )
        )

    # The help button takes the last place in the two column arrangement. It is not one of the
    # operation buttons, so it is available whether or not a valid directory has been chosen.
    help_button = tk.Button(
        button_frame,
        width=35,
        text="Help",
        command=lambda: show_quick_guide(output_display),
    )
    # It is placed exactly as the next operation button would be
    help_position = len(buttons)
    help_button.grid(
        row=(help_position - 1) // 2 + 1,
        column=(help_position - 1) % 2,
        padx=5,
        pady=5,
        sticky=tk.EW,
    )
    directory_controls.append(help_button)

    # Disable buttons initially
    disable_interface_buttons(buttons, True)

    directory_textbox_var = tk.StringVar()
    directory_textbox_var.trace_add(
        "write", lambda *args: validate_directory(directory_textbox, buttons)
    )
    directory_textbox.config(textvariable=directory_textbox_var)

    # Start the Tkinter event loop

    main_window.mainloop()


if __name__ == "__main__":

    """
    Runs the main function if this code is being run directly.
    """

    main()
