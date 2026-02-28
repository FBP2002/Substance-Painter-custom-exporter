#Import 3rd party UI Lib
from PySide2.QtWidgets import QAction, QWidget, QHBoxLayout ,QVBoxLayout, QCheckBox, QLabel, QComboBox, QPushButton, QTableWidget, QTableWidgetItem, QDialog, QDialogButtonBox, QFileDialog
from PySide2 import QtCore, QtGui

#Import Substance Painter API
import substance_painter
import substance_painter_plugins

#Custom Exporter modules import
import module_export
import module_validation_name
import module_validation_resolution

#Defauly Utils imports
import importlib
import os

is_user_dev = True
if is_user_dev:
    importlib.reload(module_export)
    importlib.reload(module_validation_name)

custom_exporter = None

class CustomExporter:
    def __init__(self):
        self.initialization()
        
    def initialization(self):
        self.init_widget_window()
        self.connect_widget_events()
        self.connect_painter_events()
        self.show_ui_widget()

        is_debugging = False
        if is_debugging:
            import ptvsd
            port = 3000
            ptvsd.enable_attach(address= ("localhost", port))
            substance_painter.logging.log(substance_painter.logging.WARNING, "Custom Exporter", f"Waiting for the debugger to attach from VS Code in port {port}")
        
    def init_widget_window(self):
        self.asset_types = ["Props", "Weapons", "Characters"]
        self.shader_types = ["Basic", "Armament", "Morph"]
        self.textsets_with_overbudget_res = []

        self.widget = QWidget()
        self.widget.setWindowTitle("Custom Exporter")

        self.file_dir = os.path.dirname(__file__)

        #Icons
        self.icons_path = os.path.join(self.file_dir, "Icons")

        self.icon_main_window = QtGui.QIcon(os.path.join(self.icons_path, "main_window_icon.png"))
        self.icon_validation_ok = QtGui.QIcon(os.path.join(self.icons_path, "validation_ok.png"))
        self.icon_validation_fail = QtGui.QIcon(os.path.join(self.icons_path, "validation_fail.png"))
        self.pixmap_help = QtGui.QPixmap(os.path.join(self.icons_path, "help.png"))
        self.widget.setWindowIcon(self.icon_main_window)
        self.main_layout = QVBoxLayout(self.widget)

        #Help icon
        help_layout = QHBoxLayout()
        help_layout.setAlignment(QtCore.Qt.AlignRight)
        help_label = QLabel()
        scaled_pixmap = self.pixmap_help.scaled(32, 32)
        help_label.setPixmap(scaled_pixmap)
        help_label.setFixedSize(scaled_pixmap.size())
        help_label.mousePressEvent = self.show_help
        help_label.setToolTip("Click for help documentation. \nHotkey: Alt + F1")
        help_layout.addWidget(help_label)
        self.main_layout.addLayout(help_layout)

        #Help Action
        self.help_action = QAction("Show Help", self.widget)
        self.help_action.setShortcut(QtGui.QKeySequence(QtCore.Qt.ALT + QtCore.Qt.Key_F1))
        self.widget.addAction(self.help_action)
        
        #Personal export checkbox
        self.personal_export_cb = QCheckBox("Personal Export")
        self.personal_export_cb.setToolTip("Specify desired project root export path: Personal or Official")
        self.main_layout.addWidget(self.personal_export_cb)

        #Asset type label
        self.asset_type_lbl = QLabel("Asset Type: ")
        self.main_layout.addWidget(self.asset_type_lbl)
        

        #Combo Box
        self.asset_type_cmbx = QComboBox()
        self.asset_type_cmbx.setToolTip("Specify type of the asset. Will affect both export path generation, and Texture Set validation.")
        self.asset_type_cmbx.addItems(self.asset_types)
        self.main_layout.addWidget(self.asset_type_cmbx)

        #Refresh button
        self.refresh_table_btn = QPushButton('Refresh')
        self.refresh_table_btn.setToolTip("Refresh data in the table below. \nHotkey: Alt + R")
        self.refresh_table_btn.setShortcut(QtGui.QKeySequence(QtCore.Qt.ALT + QtCore.Qt.Key_R))
        self.main_layout.addWidget(self.refresh_table_btn)

        #Browse button
        self.browse_btn = QPushButton("Browse Root")
        self.browse_btn.setToolTip("Browse to select root folder to export selected Texture sets")
        self.main_layout.addWidget(self.browse_btn)
        self.root_export_path = ""
        self.root_selected = False

        #Texture Set Table
        self.textset_table = QTableWidget()
        self.textset_table.setMinimumSize(730,250)
        self.init_textset_table()
        self.main_layout.addWidget(self.textset_table)

        #Export button
        self.export_btn = QPushButton("Export")
        self.export_btn.setToolTip("Trigger export of selected Texture sets. \nHotkey: Alt + E")
        self.export_btn.setShortcut(QtGui.QKeySequence(QtCore.Qt.ALT + QtCore.Qt.Key_E))
        self.main_layout.addWidget(self.export_btn)

        

        if substance_painter.project.is_open():
            self.fill_textset_table()
            settings = QtCore.QSettings()
            settings.setValue("dialog_window_checkbox_state", QtCore.Qt.Unchecked)
        
    def show_ui_widget(self):
        plugin = substance_painter_plugins.plugins.get("Custom Exporter", None)
        if plugin:
            #Refresh the widget if it exists
            self.delete_widget()
            self.init_widget_window()

        substance_painter.ui.add_dock_widget(self.widget)
        self.widget.show()

    def show_help(self, event):
        help_doc_path = os.path.join(self.file_dir, "Custom_Exporter_Help.pdf")
        help_url = QtCore.QUrl.fromLocalFile(help_doc_path)
        QtGui.QDesktopServices.openUrl(help_url)

    def connect_widget_events(self):
        self.export_btn.clicked.connect(self.on_export_requested)
        self.personal_export_cb.stateChanged.connect(self.on_refresh_textset_table)
        self.asset_type_cmbx.currentIndexChanged.connect(self.on_refresh_textset_table)
        self.refresh_table_btn.clicked.connect(self.on_refresh_textset_table)
        self.browse_btn.clicked.connect(self.browse_for_folder)
        self.help_action.triggered.connect(self.show_help)

    def connect_painter_events(self):
        painter_connections={
            substance_painter.event.ProjectOpened : self.on_project_opened,
            substance_painter.event.ProjectCreated : self.on_project_created,
            substance_painter.event.ProjectAboutToClose : self.project_about_to_close,
        }

        for event, callback in painter_connections.items():
            substance_painter.event.DISPATCHER.connect(event, callback)

    def delete_widget(self):
            if self.widget:
                substance_painter.ui.delete_ui_element(self.widget)

    def init_textset_table(self):
        column_headers = ["Export", "Texture Set Name", "Shader Type", "Resolution", "Export Path", "Validation"]
        num_columns = len(column_headers)
        num_rows = 0

        self.textset_table.setRowCount(num_rows)
        self.textset_table.setColumnCount(num_columns)

        self.textset_table.setHorizontalHeaderLabels(column_headers)

        self.textset_table.verticalHeader().setVisible(False)

        self.textset_table.setColumnWidth(0,40)
        self.textset_table.setColumnWidth(3,70)
        self.textset_table.setColumnWidth(4,350)
        self.textset_table.setColumnWidth(5,60)

    def fill_textset_table(self):
        self.all_texture_sets = substance_painter.textureset.all_texture_sets()
        self.textset_table.setRowCount(len(self.all_texture_sets))

        for i, texture_set in enumerate(self.all_texture_sets):

            #Use QCheckbox for the Export column. 0 is for first column
            check_box = QCheckBox()
            check_box.setChecked(True)
            check_box.stateChanged.connect(self.gray_out_unchecked_rows)
            self.textset_table.setCellWidget(i, 0, check_box)
            

            #Texture set name column. 1 is for second column
            self.textset_table.setItem(i, 1, QTableWidgetItem(texture_set.name()))

            #Use QComboBox for Shader Type Column. 2 is for third column
            combo_box = QComboBox()
            combo_box.addItems(self.shader_types)
            combo_box.currentIndexChanged.connect(self.on_refresh_textset_table)
            combo_box.setToolTip("Specify type of the export preset to be used during export.")
            self.textset_table.setCellWidget(i, 2, combo_box)

            #Resolution column. 3 is for fourth column
            resolution = texture_set.get_resolution()
            height = resolution.height
            width = resolution.width

            self.textset_table.setItem(i, 3, QTableWidgetItem(f"{width} x {height}"))

        self.on_refresh_textset_table()

    def validate_texture_sets(self):
        asset_type = self.asset_type_cmbx.currentText()
        self.textsets_with_overbudget_res = []

        for i, texture_set in enumerate(self.all_texture_sets):
            res_is_valid, res_validation_details = module_validation_resolution.validate_res(asset_type, texture_set.get_resolution())
            validation_item = QTableWidgetItem()
            export_checkbox = self.textset_table.cellWidget(i,0)
            if res_is_valid:
                name_is_valid, name_validation_details = module_validation_name.validate_name(asset_type,texture_set.name())
                validation_item = QTableWidgetItem()
                export_checkbox = self.textset_table.cellWidget(i,0)
                
                if name_is_valid:
                    validation_item.setIcon(self.icon_validation_ok)
                    validation_item.setToolTip(f"Texture set validations OK for texture set #{i+1}\
                                            \n{texture_set.name()}\
                                            \nNicely done!")
                    export_checkbox.setToolTip(f"Specify if Texture Set #{i+1}: {texture_set.name()}\
                                               should be processed during export, or skipped.")
                else:
                    validation_item.setIcon(self.icon_validation_fail)
                    validation_item.setToolTip(f"Texture set name validation has FAILED for texture set #{i+1}\
                                            \n{texture_set.name()}\
                                            \nReason: {name_validation_details}\
                                            \nExport of this texture set is forcibly disabled until validation is OK.")
                    export_checkbox.setToolTip(f"Texture set name validation has FAILED for texture set #{i+1}\
                                            \n{texture_set.name()}\
                                            \nReason: {name_validation_details}\
                                            \nExport of this texture set is forcibly disabled until validation is OK.")
            else:

                validation_item.setIcon(self.icon_validation_fail)
                validation_item.setToolTip(f"Texture set resolution validation has FAILED for texture set #{i+1}\
                                        \n{texture_set.name()}\
                                        \nReason: {res_validation_details}\
                                        \nExport of this texture set is forcibly disabled until validation is OK.")
                export_checkbox.setToolTip(f"Texture set resolution validation has FAILED for texture set #{i+1}\
                                        \n{texture_set.name()}\
                                        \nReason: {res_validation_details}\
                                        \nExport of this texture set is forcibly disabled until validation is OK.")
                self.textsets_with_overbudget_res.append(texture_set)
            
            export_checkbox.setChecked(res_is_valid and name_is_valid)
            export_checkbox.setEnabled(res_is_valid and name_is_valid)
            self.textset_table.setItem(i, 5, validation_item)
        
        if len(self.textsets_with_overbudget_res) > 0:
            self.open_dialog_res_confirmation()

    def open_dialog_res_confirmation(self):
        settings = QtCore.QSettings()
        if settings.value("dialog_window_checkbox_state", QtCore.Qt.Unchecked) == QtCore.Qt.Unchecked:
            dialog = DialogWindow(self.icon_main_window)

            # If user clicks yes
            if dialog.exec_() == QDialog.Accepted:
                self.apply_required_res()
                self.on_refresh_textset_table()
            #If user clicks no
            else:
                substance_painter.logging.log(severity= substance_painter.logging.WARNING, channel= "Custom Exporter", message= "Remember to manually fix the resolution in the texture set settings.\
                                              Validation errors prevent export.")
        else:
            substance_painter.logging.log(severity= substance_painter.logging.INFO, channel= "Custom Exporter",
                                          message= "Dialog for resolution validation autofix was not triggered as per user settings.")
            
    def open_dialog_missing_root(self):
        dialog = RootDialogWindow()
        dialog.exec_()

    def apply_required_res(self):
        required_width, required_height = module_validation_resolution.get_required_res_from_asset_type(self.asset_type_cmbx.currentText())
        required_res = substance_painter.textureset.Resolution(required_width, required_height)
        for texture_set in self.textsets_with_overbudget_res:
            original_res = texture_set.get_resolution()
            texture_set.set_resolution(required_res)
            substance_painter.logging.log(severity= substance_painter.logging.INFO,
                                          channel= "Custom Exporter",
                                          message= f"Applied required resolution for texture set {texture_set.name()}\
                                            \nWas: {original_res}, Now: {required_res}")

    def gray_out_unchecked_rows(self):
        for i in range(self.textset_table.rowCount()):
            check_box_item = self.textset_table.cellWidget(i, 0)
            if check_box_item.isChecked():
                for j in range(1, self.textset_table.columnCount() - 1):
                    item = self.textset_table.item(i, j)
                    if item is not None:
                        item.setFlags(item.flags() | QtCore.Qt.ItemIsEnabled)
                    else:
                        cell_widget = self.textset_table.cellWidget(i, j)
                        if cell_widget is not None:
                            cell_widget.setEnabled(True)
            else:
                for j in range(1, self.textset_table.columnCount() -1 ):
                    item = self.textset_table.item(i, j)
                    if item is not None:
                        item.setFlags(item.flags() & ~QtCore.Qt.ItemIsEnabled)
                    else:
                        cell_widget = self.textset_table.cellWidget(i, j)
                        if cell_widget is not None:
                            cell_widget.setDisabled(True)

    def on_refresh_textset_table(self):

        if substance_painter.project.is_open(): 
            export_path_root = self.build_root_export_path()
            if self.all_texture_sets is not None:
                for i, texture_set in enumerate(self.all_texture_sets):
                    #Texture set name column. 1 is for second column
                    self.textset_table.setItem(i, 1, QTableWidgetItem(texture_set.name()))

                    #Resolution column. 3 is for fourth column
                    resolution = texture_set.get_resolution()
                    height = resolution.height
                    width = resolution.width
                    self.textset_table.setItem(i, 3, QTableWidgetItem(f"{width} x {height}"))

                    #Export Path Column
                    if self.root_selected:
                        self.textset_table.setItem(i, 4, QTableWidgetItem(f"{export_path_root}/{self.asset_type_cmbx.currentText()}/{texture_set.name()}_{self.textset_table.cellWidget(i, 2).currentText()}/"))
                    else:
                        self.textset_table.setItem(i, 4, QTableWidgetItem(f"{export_path_root}"))

                self.validate_texture_sets()
                self.gray_out_unchecked_rows()
                self.set_column_read_only(1) #Make Texture set name column read only
                self.set_column_read_only(3) #Make Resolution column read only
                self.set_column_read_only(4) #Make Export Path column read only
                self.set_column_read_only(5) #Make Validation icon column read only
            
    def set_column_read_only(self, column_index):
        for row in range(self.textset_table.rowCount()):
            #Fetch item
            item = self.textset_table.item(row, column_index)

            if item is not None:
                item.setFlags(item.flags() & ~QtCore.Qt.ItemIsEditable)

    def build_root_export_path(self):
        if self.root_selected == True:
            if self.personal_export_cb.isChecked():
                root = self.root_export_path + "/Personal"
            else:
                root = self.root_export_path + "/Assets/Textures"
        else:
            root = "Select Root Export Path by clicking 'Browse Root' "
        return root

    def browse_for_folder(self):

        directory_str = QFileDialog.getExistingDirectory()
        if directory_str:
            self.root_export_path = directory_str
            self.root_selected = True
        self.on_refresh_textset_table()

    def on_export_requested(self):
        if substance_painter.project.is_open():
            if self.root_selected == True:
                if self.all_texture_sets is not None:
                    for i in range(len(self.all_texture_sets)):
                        should_export = self.textset_table.cellWidget(i,0).isChecked()
                        if not should_export:
                            continue

                        textset_name = self.textset_table.item(i,1).text()
                        shader_type = self.textset_table.cellWidget(i,2).currentText()
                        export_path = self.textset_table.item(i,4).text()

                        module_export.export_textures(textset_name, shader_type, export_path)
            else:
                self.open_dialog_missing_root()

    def on_project_opened(self, e):
        substance_painter.logging.log(substance_painter.logging.INFO, "Custom Exporter", f"Project {substance_painter.project.name()} opened")
        self.fill_textset_table()

    def on_project_created(self, e):
        substance_painter.logging.log(substance_painter.logging.INFO, "Custom Exporter", "Project is created")
        self.fill_textset_table()
        
    def project_about_to_close(self, e):
        self.init_textset_table()

class DialogWindow(QDialog):
    def __init__(self,icon):
        super().__init__()
        self.setWindowTitle("Texture Set resolution is over budget")
        self.setWindowIcon(icon)
        self.setFixedSize(600, 160)

        layout = QVBoxLayout(self)

        text_label = QLabel("There has been a validation error during the resolution check step.\
                            \nThe tool can automatically adjust the resolutions of all texture sets that do not meet the requirements.\
                            \nWould you like to proceed?")
        layout.addWidget(text_label)

        buttons = QDialogButtonBox(QDialogButtonBox.Yes | QDialogButtonBox.No)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        buttons.button(QDialogButtonBox.Yes).setText("Yes. Apply the maximum available resolution to each texture set.")
        buttons.button(QDialogButtonBox.No).setText("No. I would like to adjust the resolutions manually.")
        layout.addWidget(buttons)

        checkbox = QCheckBox("Do not show this window again")
        checkbox.setChecked(False)
        checkbox.stateChanged.connect(self.save_checkbox_state)
        layout.addWidget(checkbox)

    def save_checkbox_state(self, state):
        settings = QtCore.QSettings()
        settings.setValue("dialog_window_checkbox_state", state)

class RootDialogWindow(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Export Path Root is empty")
        self.setFixedSize(310, 100)

        layout = QVBoxLayout(self)

        text_label = QLabel("The Root Export path for the texture sets is empty!\
                            \nPlease click the 'Browse Root' button and select a directory.")
        
        layout.addWidget(text_label)

def start_plugin():
    global custom_exporter
    custom_exporter = CustomExporter()

def close_plugin():
    global custom_exporter
    custom_exporter.delete_widget()

if __name__ == "__main__":
    start_plugin()