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

import os
import threading
import core as bmc

from kivy.app import App
from kivy.core.window import Window
from kivy.lang import Builder
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.gridlayout import GridLayout
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.clock import Clock

Window.size = (950, 700)

Builder.load_string("""
[FileListEntry@FloatLayout+TreeViewNode]:
    locked: False
    entries: []
    path: ctx.path
    is_selected: self.path in ctx.controller().selection
    orientation: 'horizontal'
    size_hint_y: None
    height: '48dp'
    is_leaf: not ctx.isdir or ctx.name.endswith('..' + ctx.sep) or self.locked
    on_touch_down: self.collide_point(*args[1].pos) and ctx.controller().entry_touched(self, args[1])
    on_touch_up: self.collide_point(*args[1].pos) and ctx.controller().entry_released(self, args[1])
    BoxLayout:
        pos: root.pos
        size_hint_x: None
        width: root.width - dp(10)
        Label:
            id: filename
            text_size: self.width, None
            halign: 'left'
            shorten: True
            text: ctx.name
            font_name: ctx.controller().font_name
            font_size: '18sp'
        Label:
            text_size: self.width, None
            size_hint_x: None
            halign: 'right'
            text: '{}'.format(ctx.get_nice_size())
            font_name: ctx.controller().font_name
            font_size: '18sp'
""")


class BMChecksumGUI(App):

    def build(self):
        """
        Builds the main application interface using Kivy.
        :return: The main layout of the application.
        """

        self.title = "BMChecksum version 0.4.0"
        self.icon = os.path.join(
            os.path.dirname(__file__), "assets", "images", "icon_256x256.png"
        )
        self.layout = GridLayout(cols=1, padding=10, spacing=10)

        # Output display section

        self.output_display = TextInput(
            readonly=True, size_hint=(1, 4), font_size="14sp"
        )
        self.scroll_container = ScrollView(size_hint=(1, 4))
        self.scroll_container.add_widget(self.output_display)
        self.layout.add_widget(self.scroll_container)

        # Interface controls section with a documentation label, a row with directory entry and a buttons panel

        # Set label to wrap as needed based on window size.

        # doc_display = Label(text="Welcome to BMChecksum. Please select the required directory and then the calculate, verify or upgrade buttons to start.", size_hint_y=None, height=40, text_size=(725, None), halign="center", valign="center")
        doc_display = Label(
            text="Welcome to BMChecksum. Please select the required directory and then the calculate, verify or upgrade buttons to start. Press Help for a quick guide.",
            size_hint_y=None,
            height=40,
            halign="center",
            valign="top",
            font_size="14sp",
        )
        doc_display.bind(
            width=lambda inst, val: setattr(inst, "text_size", (val, None))
        )
        doc_display.bind(texture_size=lambda inst, val: setattr(inst, "height", val[1]))
        self.layout.add_widget(doc_display)

        # Directory selection panel

        dir_layout = GridLayout(cols=2, height=50, size_hint_y=None)
        self.dir_input = TextInput(
            hint_text="Select directory", size_hint_x=9, font_size="14sp"
        )
        self.dir_input.bind(text=self.check_directory_validity)
        browse_button = Button(text="Browse", size_hint_x=1, font_size="14sp")
        browse_button.bind(on_release=self.open_dir_selector)
        # The directory cannot be changed while an operation is running
        self.directory_controls = [self.dir_input, browse_button]
        # Records whether an operation is running, so that the interface can be locked meanwhile
        self.operation_running = False
        Window.bind(on_request_close=self.handle_window_close)
        dir_layout.add_widget(self.dir_input)
        dir_layout.add_widget(browse_button)
        self.layout.add_widget(dir_layout)

        # Button panel

        # The button panel is given a larger share of the window than the default so that its
        # five rows of buttons are each tall enough to read and press comfortably
        self.button_layout = GridLayout(cols=1, size_hint_y=1.6)

        # Each button starts its operation through begin_operation, which runs on the interface thread
        # The order on screen groups related operations together
        buttons = [
            ("Calculate All Checksums", lambda _: self.begin_operation(0)),
            ("Calculate MD5 Checksums", lambda _: self.begin_operation(1)),
            ("Calculate SHA-1 Checksums", lambda _: self.begin_operation(2)),
            ("Verify Checksums", lambda _: self.begin_operation(3)),
            (
                "Verify Checksums In All Direct Subfolders",
                lambda _: self.begin_operation(4),
            ),
            ("Seek And Verify All Checksums", lambda _: self.begin_operation(6)),
            ("Seek And Verify Top Level Checksums", lambda _: self.begin_operation(7)),
            ("Upgrade Legacy Checksums", lambda _: self.begin_operation(5)),
        ]

        # The first button sits on a row of its own stretched across the full width, with every
        # other button following underneath in the standard two column arrangement. The size
        # hints keep every button row the same height as the two column rows below.
        self.action_buttons = []

        first_button_text, first_button_action = buttons[0]
        first_button = Button(text=first_button_text, font_size="14sp", size_hint_y=1)
        first_button.bind(on_release=first_button_action)
        self.action_buttons.append(first_button)
        self.button_layout.add_widget(first_button)

        remaining_button_layout = GridLayout(cols=2, size_hint_y=4)
        for text, action in buttons[1:]:
            action_button = Button(text=text, font_size="14sp")
            action_button.bind(on_release=action)
            self.action_buttons.append(action_button)
            remaining_button_layout.add_widget(action_button)
        # The help button takes the last place in the two column arrangement. It is not one of
        # the operation buttons, so it is available whether or not a valid directory is chosen.
        help_button = Button(text="Help", font_size="14sp")
        help_button.bind(on_release=lambda _: self.show_quick_guide())
        remaining_button_layout.add_widget(help_button)
        # The help cannot be shown while an operation is running
        self.directory_controls.append(help_button)
        self.button_layout.add_widget(remaining_button_layout)

        # Disable buttons initially
        for button in self.action_buttons:
            button.disabled = True

        self.layout.add_widget(self.button_layout)

        return self.layout

    def begin_operation(self, button_index):
        """
        Prepares the interface and starts the operation on a separate thread. This runs on the
        interface thread, so it is the only place the interface is changed before the operation.
        :button_index: The index number of the button that was pressed.
        """
        # Ignore any press that arrives while an operation is already running
        if self.operation_running == True:
            return

        # Read the directory now, on the interface thread, so the operation works on what was shown
        directory = self.dir_input.text

        # Clear the output display and lock the interface until the operation has finished
        self.operation_running = True
        self.output_display.text = ""
        for widget in self.action_buttons + self.directory_controls:
            widget.disabled = True

        threading.Thread(
            target=self.start_operation, args=(button_index, directory), daemon=True
        ).start()

    def start_operation(self, button_index, directory):
        """
        Runs the operation based on the button index. This runs on a separate thread, so it must
        never change the interface directly. Messages reach it through update_output_display.
        :button_index: The index number of the button that was pressed.
        :directory: The directory to run the operation on.
        """
        try:
            if button_index == 0:
                bmc.start_checksum_process(directory, 0, self.update_output_display)
            elif button_index == 1:
                bmc.start_checksum_process(directory, 1, self.update_output_display)
            elif button_index == 2:
                bmc.start_checksum_process(directory, 2, self.update_output_display)
            elif button_index == 3:
                bmc.start_verification_process(
                    directory, False, self.update_output_display
                )
            elif button_index == 4:
                bmc.verify_all_checksums_in_all_direct_subdirectories(
                    directory, self.update_output_display
                )
            elif button_index == 5:
                bmc.start_upgrade_process(directory, self.update_output_display)
            elif button_index == 6:
                bmc.verify_all_checksums_in_all_subdirectories(
                    directory, self.update_output_display
                )
            elif button_index == 7:
                bmc.verify_top_level_checksums_in_all_subdirectories(
                    directory, self.update_output_display
                )
        finally:
            # Always unlock the interface afterwards, on the interface thread. This is scheduled
            # after every message from the operation, so it runs once they are all displayed.
            Clock.schedule_once(lambda dt: self.finish_operation())

    def finish_operation(self):
        """
        Unlocks the interface once the operation has finished.
        """
        self.operation_running = False
        for widget in self.directory_controls:
            widget.disabled = False
        # Only enable the buttons if the directory is still a valid one
        self.check_directory_validity(self.dir_input)

    def show_quick_guide(self):
        """
        Shows the quick guide to every operation in the output display.
        """
        self.output_display.text = "\n".join(bmc.return_quick_guide()) + "\n"
        self.scroll_container.scroll_y = 1

    def handle_window_close(self, *args):
        """
        Asks the user to confirm before closing while an operation is still running, as closing
        the window stops that operation before it has finished.
        :return: True to keep the window open, False to let it close.
        """
        if self.operation_running == False:
            return False

        content = BoxLayout(orientation="vertical", spacing=10, padding=10)
        message = Label(
            text="An operation is still running. Closing BMChecksum now will stop it before it "
            "has finished, and its results will be incomplete.\n\nClose anyway?",
            halign="center",
            valign="middle",
            font_size="14sp",
        )
        message.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        content.add_widget(message)
        button_row = BoxLayout(size_hint_y=None, height=50, spacing=5)
        close_button = Button(text="Close anyway", font_size="14sp")
        keep_button = Button(text="Keep running", font_size="14sp")
        button_row.add_widget(close_button)
        button_row.add_widget(keep_button)
        content.add_widget(button_row)
        popup = Popup(
            title="Operation in progress",
            content=content,
            size_hint=(0.6, 0.4),
            auto_dismiss=False,
        )
        close_button.bind(on_release=lambda _: self.stop())
        keep_button.bind(on_release=popup.dismiss)
        popup.open()
        return True

    def update_output_display(self, text):
        """
        Designed to allow the core functionality thread to update the Kivy interface
        :text: The text to append to output_display.
        """
        # Call the function that actually provides the display update code
        Clock.schedule_once(lambda dt: self.immediately_update_display(text))

    def immediately_update_display(self, text):
        """
        Immediately updates the display.
        :text: The text to append.
        """
        self.output_display.text += text + "\n"
        # Scroll to the top of the output display
        self.scroll_container.scroll_y = 1

    def check_directory_validity(self, directory, *args):
        """
        Validates the selected directory and enables/disables buttons accordingly.
        :directory: The directory path to validate.
        :args: Additional unneeded arguments.
        :return: True if valid, False otherwise.
        """
        # Leave the buttons locked while an operation is running
        if self.operation_running == True:
            return
        # Check if the directory exists and is a directory
        if os.path.isdir(directory.text):
            # Enable buttons based on the selected directory
            for button in self.action_buttons:
                button.disabled = False
        else:
            # Disable buttons if the directory is invalid
            for button in self.action_buttons:
                button.disabled = True

    def open_dir_selector(self, _):
        """
        Opens a directory selection popup using Kivy's built-in file chooser.
        """
        content = BoxLayout(orientation="vertical", spacing=5)
        self.filechooser = FileChooserListView(
            dirselect=True,
            filters=[
                lambda folder, filename: os.path.isdir(os.path.join(folder, filename))
            ],
        )
        content.add_widget(self.filechooser)

        button_row = BoxLayout(size_hint_y=None, height=50, spacing=5)
        select_button = Button(text="Select", font_size="20sp")
        cancel_button = Button(text="Cancel", font_size="20sp")
        select_button.bind(on_release=self.process_dir_selection)
        button_row.add_widget(select_button)
        button_row.add_widget(cancel_button)
        content.add_widget(button_row)

        self.dir_popup = Popup(
            title="Select Directory", content=content, size_hint=(0.9, 0.9)
        )
        cancel_button.bind(on_release=self.dir_popup.dismiss)
        self.dir_popup.open()

    def process_dir_selection(self, instance):
        """
        Processes the directory selection from the Kivy file chooser popup.
        :instance: The button instance that triggered the event.
        """
        if self.filechooser.selection:
            # Setting the text also enables the buttons through check_directory_validity
            self.dir_input.text = self.filechooser.selection[0]
            self.dir_input.cursor = (0, 0)
        self.dir_popup.dismiss()


if __name__ == "__main__":
    """
    Starts the main class if this code is being run directly.
    """
    BMChecksumGUI().run()
