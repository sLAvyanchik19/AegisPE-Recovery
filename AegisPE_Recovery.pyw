# -*- coding: utf-8 -*-
import os
import shutil
import subprocess
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import winreg


class AegisRescueSuite:
    def __init__(self, root):
        self.root = root
        self.root.title("AegisPE Recovery Suite v4.0 — Hybrid Pre-Boot & Live OS System")
        self.root.geometry("920x660")
        self.root.resizable(False, False)

        self.target_drive = tk.StringVar()
        self.os_info_var = tk.StringVar(value="Сканирование разделов...")
        self.detected_os_type = "UNKNOWN"
        self.is_live_mode = False
        self.found_drives = []
        self.startup_entries = []

        self.build_ui()
        self.refresh_drives()

    def build_ui(self):
        # Официальная шапка
        header = tk.Frame(self.root, bg="#141E28", height=54)
        header.pack(fill="x")

        tk.Label(
            header,
            text="AEGIS-PE SYSTEM RECOVERY & DIAGNOSTIC SUITE",
            fg="white",
            bg="#141E28",
            font=("Tahoma", 11, "bold"),
        ).pack(side="left", padx=15, pady=14)

        tk.Label(
            header,
            text="Hybrid Engine (Live Windows + WinPE Offline) | v4.0",
            fg="#90A4AE",
            bg="#141E28",
            font=("Tahoma", 8),
        ).pack(side="right", padx=15)

        # Панель выбора раздела
        drive_bar = tk.Frame(self.root, bd=1, relief=tk.GROOVE)
        drive_bar.pack(fill="x", padx=12, pady=(8, 4))

        tk.Label(
            drive_bar, text="Целевой раздел с ОС:", font=("Tahoma", 9, "bold")
        ).pack(side="left", padx=(10, 5), pady=7)

        self.drive_combo = ttk.Combobox(
            drive_bar,
            textvariable=self.target_drive,
            state="readonly",
            width=10,
        )
        self.drive_combo.pack(side="left", padx=5)
        self.drive_combo.bind("<<ComboboxSelected>>", self.on_drive_changed)

        self.lbl_os_info = tk.Label(
            drive_bar,
            textvariable=self.os_info_var,
            font=("Tahoma", 9, "bold"),
            fg="#0D47A1",
        )
        self.lbl_os_info.pack(side="left", padx=12)

        tk.Button(
            drive_bar,
            text="Обновить диски",
            font=("Tahoma", 8),
            command=self.refresh_drives,
        ).pack(side="right", padx=10, pady=4)

        # Вкладки
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="x", padx=12, pady=4)

        self.tab_boot = ttk.Frame(self.notebook)
        self.tab_offline_reg = ttk.Frame(self.notebook)
        self.tab_startup = ttk.Frame(self.notebook)
        self.tab_backup = ttk.Frame(self.notebook)
        self.tab_net_drv = ttk.Frame(self.notebook)
        self.tab_diag = ttk.Frame(self.notebook)

        self.notebook.add(self.tab_boot, text=" 1. Загрузчик и Диски ")
        self.notebook.add(self.tab_offline_reg, text=" 2. Реестр и Анти-Вирус ")
        self.notebook.add(self.tab_startup, text=" 3. Автозагрузка ")
        self.notebook.add(self.tab_backup, text=" 4. Эвакуация данных ")
        self.notebook.add(self.tab_net_drv, text=" 5. Сеть и Драйверы ")
        self.notebook.add(self.tab_diag, text=" 6. Ключи, Учетки и Железо ")

        self.setup_boot_tab()
        self.setup_offline_reg_tab()
        self.setup_startup_tab()
        self.setup_backup_tab()
        self.setup_net_drv_tab()
        self.setup_diag_tab()

        # Журнал с ползунком прокрутки (Scrollbar)
        log_frame = tk.LabelFrame(
            self.root,
            text=" Системный журнал выполнения (прокрутка ползунком справа) ",
            font=("Tahoma", 8, "bold"),
        )
        log_frame.pack(fill="both", expand=True, padx=12, pady=(2, 6))

        self.log_scroll = tk.Scrollbar(log_frame, width=18)
        self.log_scroll.pack(side="right", fill="y")

        self.log_box = tk.Text(
            log_frame,
            height=11,
            bg="#0D1117",
            fg="#3FB950",
            font=("Consolas", 9),
            yscrollcommand=self.log_scroll.set,
        )
        self.log_box.pack(side="left", fill="both", expand=True, padx=(4, 0), pady=4)
        self.log_scroll.config(command=self.log_box.yview)

        # Нижняя панель
        ctrl_bar = tk.Frame(self.root)
        ctrl_bar.pack(fill="x", padx=12, pady=(0, 8))

        tk.Button(
            ctrl_bar,
            text="Перезагрузить ПК",
            font=("Tahoma", 8, "bold"),
            fg="#B71C1C",
            width=18,
            command=self.reboot_pc,
        ).pack(side="left")

        tk.Button(
            ctrl_bar,
            text="Сохранить отчет (HTML)",
            font=("Tahoma", 8, "bold"),
            fg="#1B5E20",
            width=22,
            command=self.export_html_report,
        ).pack(side="left", padx=10)

        tk.Button(
            ctrl_bar,
            text="Очистить журнал",
            font=("Tahoma", 8),
            width=16,
            command=self.clear_log,
        ).pack(side="right")

    # ================= ГИБРИДНОЕ ОПРЕДЕЛЕНИЕ СИСТЕМЫ =================
    def is_live_drive(self, drive):
        sys_drive = os.environ.get("SystemDrive", "C:").upper()
        return drive.upper() == sys_drive

    def _find_hive_file(self, drive, hive_name):
        cfg_dir = os.path.join(drive, "\\Windows\\System32\\config")
        if not os.path.exists(cfg_dir):
            return None
        for fname in os.listdir(cfg_dir):
            if fname.upper() == hive_name.upper():
                return os.path.join(cfg_dir, fname)
        return None

    def detect_os_on_drive(self, drive):
        win_dir = os.path.join(drive, "\\Windows")
        if not os.path.exists(win_dir):
            return "UNKNOWN", False, "Windows не найдена"

        live = self.is_live_drive(drive)
        mode_tag = "[РЕЖИМ: ЖИВАЯ ОС]" if live else "[РЕЖИМ: OFFLINE / WINPE]"

        if os.path.exists(os.path.join(drive, "\\Documents and Settings")):
            return "XP", live, "Windows XP (NT 5.1)  " + mode_tag
        elif os.path.exists(os.path.join(drive, "\\Users")):
            return "MODERN", live, "Windows 7/8/10/11 (NT 6+)  " + mode_tag
        return "UNKNOWN", live, "Неизвестная версия Windows  " + mode_tag

    def refresh_drives(self):
        drives = []
        for letter in "CDEFGHIJKLMNOPQRSTUVWYZ":
            drive = letter + ":"
            if os.path.exists(os.path.join(drive, "\\Windows\\System32")) and letter != "X":
                drives.append(drive)

        self.found_drives = drives if drives else ["Не найдено"]
        self.drive_combo["values"] = self.found_drives
        self.target_drive.set(self.found_drives[0])
        self.on_drive_changed()

    def on_drive_changed(self, event=None):
        drive = self.target_drive.get()
        if not drive or drive == "Не найдено":
            self.detected_os_type = "UNKNOWN"
            self.is_live_mode = False
            self.os_info_var.set("Целевой диск с ОС не найден")
            return
        os_type, live, label = self.detect_os_on_drive(drive)
        self.detected_os_type = os_type
        self.is_live_mode = live
        self.os_info_var.set(label)
        self.lbl_os_info.config(fg="#1B5E20" if live else "#0D47A1")
        self.log("Выбран раздел {0} -> {1}".format(drive, label))

    def get_valid_drive(self):
        drive = self.target_drive.get()
        if not drive or drive == "Не найдено":
            messagebox.showwarning("Внимание", "Не выбран раздел с Windows!")
            return None
        return drive

    # ================= ВКЛАДКА 1: ЗАГРУЗЧИК И ДИСКИ =================
    def setup_boot_tab(self):
        btns = [
            (
                "1. Авто-лечение загрузчика (Boot)",
                "Проверяет и восстанавливает boot.ini (для XP) или BCD/MBR (для Win 7/8/10/11).",
                self.smart_fix_boot,
            ),
            (
                "2. Проверка и ремонт диска (CHKDSK)",
                "Сканирует раздел на ошибки файловой системы NTFS и сбойные сектора.",
                self.run_chkdsk,
            ),
            (
                "3. Проверка системных файлов (SFC)",
                "Проверяет целостность защищенных системных библиотек DLL и EXE целевой ОС.",
                self.run_smart_sfc,
            ),
            (
                "4. Откат реестра из RegBack",
                "Восстанавливает кусты SYSTEM и SOFTWARE из резервной копии config\\RegBack.",
                self.restore_regback,
            ),
        ]
        self._populate_list_buttons(self.tab_boot, btns)

    def smart_fix_boot(self):
        drive = self.get_valid_drive()
        if not drive:
            return
        if self.detected_os_type == "XP":
            boot_ini_path = os.path.join(drive, "\\boot.ini")
            self.log("Режим Windows XP: проверка конфигурационного файла {0}...".format(boot_ini_path))
            if not os.path.exists(boot_ini_path):
                default_boot_ini = (
                    "[boot loader]\r\n"
                    "timeout=5\r\n"
                    "default=multi(0)disk(0)rdisk(0)partition(1)\\WINDOWS\r\n"
                    "[operating systems]\r\n"
                    'multi(0)disk(0)rdisk(0)partition(1)\\WINDOWS="Microsoft Windows XP Professional" /noexecute=optin /fastdetect\r\n'
                )
                try:
                    with open(boot_ini_path, "w") as f:
                        f.write(default_boot_ini)
                    subprocess.call('attrib +s +h +r "{0}"'.format(boot_ini_path), shell=True)
                    self.log("[OK] Отсутствующий файл boot.ini успешно воссоздан с нуля!")
                except Exception as e:
                    self.log("Ошибка записи boot.ini: {0}".format(e))
            else:
                self.log("[OK] Файл boot.ini на месте. Чтение текущих записей загрузки:")
                try:
                    with open(boot_ini_path, "r") as f:
                        for line in f:
                            if line.strip():
                                self.log("   " + line.strip())
                except Exception:
                    pass
                self.run_command_async("bootcfg /query", "Проверка конфигурации bootcfg (XP)")
        else:
            cmd = "bcdboot {0}\\Windows /l ru-ru".format(drive)
            if not self.is_live_mode:
                cmd += " & bootrec /fixmbr & bootrec /fixboot"
            self.run_command_async(cmd, "Восстановление загрузчика BCD для {0}".format(drive))

    def run_chkdsk(self):
        drive = self.get_valid_drive()
        if not drive:
            return
        if self.is_live_mode:
            self.run_command_async(
                "chkdsk {0}".format(drive), "Проверка файловой системы {0} (Live-режим)".format(drive)
            )
        else:
            self.run_command_async(
                "chkdsk {0} /f /r".format(drive), "Полный ремонт диска {0} (Offline-режим)".format(drive)
            )

    def run_smart_sfc(self):
        drive = self.get_valid_drive()
        if not drive:
            return
        if self.is_live_mode:
            self.run_command_async("sfc /scannow", "Онлайн проверка файлов текущей Windows")
        else:
            cmd = "sfc /scannow /offbootdir={0}\\ /offwindir={0}\\Windows".format(drive)
            self.run_command_async(cmd, "Офлайн проверка файлов {0}".format(drive))

    def restore_regback(self):
        drive = self.get_valid_drive()
        if not drive:
            return
        if self.is_live_mode:
            self.log("Откат RegBack возможен только при загрузке с флешки (Offline-режим).")
            return
        regback = drive + "\\Windows\\System32\\config\\RegBack"
        config = drive + "\\Windows\\System32\\config"
        if os.path.exists(regback) and os.listdir(regback):
            cmd = 'xcopy "{0}\\*.*" "{1}\\" /Y /H'.format(regback, config)
            self.run_command_async(cmd, "Восстановление кустов реестра из RegBack")
        else:
            self.log("Папка RegBack пуста или отсутствует.")

    # ================= ВКЛАДКА 2: РЕЕСТР И АНТИ-ВИРУС =================
    def setup_offline_reg_tab(self):
        btns = [
            (
                "1. Разблокировать политики Windows",
                "Снимает вирусные запреты на Диспетчер задач, Regedit, CMD и Панель управления.",
                self.hybrid_unlock_policies,
            ),
            (
                "2. Лечить Winlogon (Shell / Userinit)",
                "Убирает вирусные баннеры при входе, возвращая стандартный explorer.exe.",
                self.hybrid_fix_winlogon,
            ),
            (
                "3. Восстановить SafeBoot (Режим F8)",
                "Восстанавливает полную ветку SafeBoot (Minimal и Network) в реестре.",
                self.hybrid_fix_safeboot,
            ),
            (
                "4. Очистить HOSTS, TEMP и Ассоциации .EXE",
                "Сбрасывает блокировку антивирусных сайтов, чистит Temp и лечит запуск .exe.",
                self.hybrid_clean_junk_and_assoc,
            ),
        ]
        self._populate_list_buttons(self.tab_offline_reg, btns)

    def _get_user_profiles_paths(self, drive):
        profiles = []
        base = (
            os.path.join(drive, "\\Documents and Settings")
            if self.detected_os_type == "XP"
            else os.path.join(drive, "\\Users")
        )
        if not os.path.exists(base):
            return profiles
        ignore = {"All Users", "Default", "Default User", "Public", "LocalService", "NetworkService"}
        for name in os.listdir(base):
            if name in ignore:
                continue
            ntuser = os.path.join(base, name, "NTUSER.DAT")
            if os.path.exists(ntuser):
                profiles.append((name, ntuser))
        return profiles

    def hybrid_unlock_policies(self):
        drive = self.get_valid_drive()
        if not drive:
            return

        policies_to_del = [
            (r"Software\Microsoft\Windows\CurrentVersion\Policies\System", "DisableTaskMgr"),
            (r"Software\Microsoft\Windows\CurrentVersion\Policies\System", "DisableRegistryTools"),
            (r"Software\Policies\Microsoft\Windows\System", "DisableCMD"),
            (r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer", "NoControlPanel"),
            (r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer", "NoRun"),
            (r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer", "NoFolderOptions"),
            (r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer", "NoViewContextMenu"),
            (r"Software\Microsoft\Windows\CurrentVersion\Policies\ActiveDesktop", "NoChangingWallPaper"),
        ]

        if self.is_live_mode:
            cleaned = 0
            for subkey, val_name in policies_to_del:
                try:
                    k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, subkey, 0, winreg.KEY_ALL_ACCESS)
                    winreg.DeleteValue(k, val_name)
                    winreg.CloseKey(k)
                    self.log("[LIVE] Удален запрет: {0}".format(val_name))
                    cleaned += 1
                except OSError:
                    pass
            self.log("Проверка политик текущей ОС завершена. Снято запретов: {0}".format(cleaned))
            return

        profiles = self._get_user_profiles_paths(drive)
        if not profiles:
            self.log("Профили пользователей с NTUSER.DAT не найдены.")
            return

        for username, ntuser_path in profiles:
            hive_name = "AEGIS_OFF_USER"
            self.log("Монтирование куста профиля: {0}...".format(username))
            res = subprocess.call('reg load HKLM\\{0} "{1}"'.format(hive_name, ntuser_path), shell=True)
            if res != 0:
                self.log("Пропуск {0} (файл занят).".format(username))
                continue
            try:
                for subkey, val_name in policies_to_del:
                    try:
                        k = winreg.OpenKey(
                            winreg.HKEY_LOCAL_MACHINE, hive_name + "\\" + subkey, 0, winreg.KEY_ALL_ACCESS
                        )
                        winreg.DeleteValue(k, val_name)
                        winreg.CloseKey(k)
                        self.log("  [OFFLINE] Удален запрет: {0}".format(val_name))
                    except OSError:
                        pass
            finally:
                time.sleep(0.2)
                subprocess.call("reg unload HKLM\\{0}".format(hive_name), shell=True)

    def hybrid_fix_winlogon(self):
        drive = self.get_valid_drive()
        if not drive:
            return

        if self.is_live_mode:
            try:
                wl = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon"
                k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, wl, 0, winreg.KEY_ALL_ACCESS)
                winreg.SetValueEx(k, "Shell", 0, winreg.REG_SZ, "explorer.exe")
                winreg.SetValueEx(k, "Userinit", 0, winreg.REG_SZ, "C:\\Windows\\system32\\userinit.exe,")
                winreg.CloseKey(k)
                self.log("[LIVE] Параметры Winlogon (Shell/Userinit) успешно проверены и восстановлены.")
            except Exception as e:
                self.log("Ошибка правки Winlogon: {0}".format(e))
            return

        soft_hive = self._find_hive_file(drive, "SOFTWARE")
        if not soft_hive:
            self.log("Файл куста SOFTWARE не найден на {0}".format(drive))
            return

        hive_name = "AEGIS_OFF_SOFT"
        if subprocess.call('reg load HKLM\\{0} "{1}"'.format(hive_name, soft_hive), shell=True) == 0:
            try:
                wl = hive_name + r"\Microsoft\Windows NT\CurrentVersion\Winlogon"
                k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, wl, 0, winreg.KEY_ALL_ACCESS)
                winreg.SetValueEx(k, "Shell", 0, winreg.REG_SZ, "explorer.exe")
                winreg.SetValueEx(k, "Userinit", 0, winreg.REG_SZ, "C:\\Windows\\system32\\userinit.exe,")
                winreg.CloseKey(k)
                self.log("[OFFLINE] Winlogon (Shell/Userinit) восстановлен для {0}!".format(drive))
            except Exception as e:
                self.log("Ошибка: {0}".format(e))
            finally:
                time.sleep(0.2)
                subprocess.call("reg unload HKLM\\{0}".format(hive_name), shell=True)

    def hybrid_fix_safeboot(self):
        drive = self.get_valid_drive()
        if not drive:
            return

        minimal_items = {
            "Base": "Driver Group",
            "Boot Bus Extender": "Driver Group",
            "Boot file system": "Driver Group",
            "File system": "Driver Group",
            "Filter": "Driver Group",
            "PCI Configuration": "Driver Group",
            "PNP Filter": "Driver Group",
            "Primary disk": "Driver Group",
            "SCSI Class": "Driver Group",
            "System Bus Extender": "Driver Group",
            "vga.sys": "Driver",
            "vgasave.sys": "Driver",
            "Eventlog": "Service",
            "PlugPlay": "Service",
            "RpcSs": "Service",
            "WinMgmt": "Service",
        }
        network_extra = {
            "NDIS": "Driver Group",
            "Network": "Driver Group",
            "TDI": "Driver Group",
            "afd.sys": "Driver",
            "netbt.sys": "Driver",
            "tcpip.sys": "Driver",
            "Dhcp": "Service",
            "Dnscache": "Service",
            "LanmanWorkstation": "Service",
            "Netman": "Service",
            "Tcpip": "Service",
        }

        if self.is_live_mode:
            try:
                for mode in ["Minimal", "Network"]:
                    items = dict(minimal_items)
                    if mode == "Network":
                        items.update(network_extra)
                    base = r"SYSTEM\CurrentControlSet\Control\SafeBoot\\" + mode
                    for sub, val in items.items():
                        k = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, base + "\\" + sub)
                        winreg.SetValueEx(k, "", 0, winreg.REG_SZ, val)
                        winreg.CloseKey(k)
                self.log("[LIVE] Ветки SafeBoot (Minimal & Network) полностью восстановлены!")
            except Exception as e:
                self.log("Ошибка восстановления SafeBoot: {0}".format(e))
            return

        sys_hive = self._find_hive_file(drive, "SYSTEM")
        if not sys_hive:
            self.log("Файл куста SYSTEM не найден на {0}".format(drive))
            return

        hive_name = "AEGIS_OFF_SYS"
        if subprocess.call('reg load HKLM\\{0} "{1}"'.format(hive_name, sys_hive), shell=True) == 0:
            try:
                for mode in ["Minimal", "Network"]:
                    items = dict(minimal_items)
                    if mode == "Network":
                        items.update(network_extra)
                    base = hive_name + r"\ControlSet001\Control\SafeBoot\\" + mode
                    for sub, val in items.items():
                        k = winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, base + "\\" + sub)
                        winreg.SetValueEx(k, "", 0, winreg.REG_SZ, val)
                        winreg.CloseKey(k)
                self.log("[OFFLINE] Ветки SafeBoot успешно восстановлены на диске {0}!".format(drive))
            except Exception as e:
                self.log("Ошибка офлайн-правки SafeBoot: {0}".format(e))
            finally:
                time.sleep(0.2)
                subprocess.call("reg unload HKLM\\{0}".format(hive_name), shell=True)

    def hybrid_clean_junk_and_assoc(self):
        drive = self.get_valid_drive()
        if not drive:
            return
        hosts = os.path.join(drive, "\\Windows\\System32\\drivers\\etc\\hosts")
        try:
            with open(hosts, "w") as f:
                f.write("# Восстановлено AegisPE Recovery\n127.0.0.1       localhost\n")
            self.log("[OK] Файл HOSTS очищен на диске {0}".format(drive))
        except Exception as e:
            self.log("Ошибка очистки HOSTS: {0}".format(e))

        if self.is_live_mode:
            subprocess.call("assoc .exe=exefile", shell=True)
            subprocess.call('ftype exefile="%1" %*', shell=True)
            self.log("[LIVE] Ассоциации запуска .EXE сброшены к стандартным.")

        win_temp = os.path.join(drive, "\\Windows\\Temp")
        if os.path.exists(win_temp):
            cnt = 0
            for item in os.listdir(win_temp):
                p = os.path.join(win_temp, item)
                try:
                    if os.path.isfile(p):
                        os.unlink(p)
                        cnt += 1
                except Exception:
                    pass
            self.log("[OK] Удалено файлов из {0}: {1}".format(win_temp, cnt))

    # ================= ВКЛАДКА 3: АУДИТ АВТОЗАГРУЗКИ =================
    def setup_startup_tab(self):
        top = tk.Frame(self.tab_startup)
        top.pack(fill="x", padx=12, pady=6)

        tk.Label(
            top,
            text="Элементы автозагрузки целевой ОС (HKLM / HKCU Run):",
            font=("Tahoma", 8, "bold"),
        ).pack(side="left")

        tk.Button(
            top,
            text="Удалить выбранное",
            font=("Tahoma", 8, "bold"),
            fg="#B71C1C",
            command=self.delete_selected_startup,
        ).pack(side="right", padx=(5, 0))

        tk.Button(
            top,
            text="Сканировать автозагрузку",
            font=("Tahoma", 8, "bold"),
            command=self.scan_hybrid_startup,
        ).pack(side="right")

        list_frame = tk.Frame(self.tab_startup)
        list_frame.pack(fill="x", padx=12, pady=(0, 8))

        sb = tk.Scrollbar(list_frame, width=16)
        sb.pack(side="right", fill="y")

        self.startup_list = tk.Listbox(
            list_frame, height=6, font=("Consolas", 8), yscrollcommand=sb.set
        )
        self.startup_list.pack(side="left", fill="x", expand=True)
        sb.config(command=self.startup_list.yview)

    def scan_hybrid_startup(self):
        drive = self.get_valid_drive()
        if not drive:
            return
        self.startup_list.delete(0, "end")
        self.startup_entries = []

        if self.is_live_mode:
            targets = [
                (winreg.HKEY_LOCAL_MACHINE, "HKLM", r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run"),
                (winreg.HKEY_CURRENT_USER, "HKCU", r"Software\Microsoft\Windows\CurrentVersion\Run"),
            ]
            for root_k, tag, path in targets:
                try:
                    k = winreg.OpenKey(root_k, path, 0, winreg.KEY_READ)
                    idx = 0
                    while True:
                        try:
                            name, val, _ = winreg.EnumValue(k, idx)
                            disp = "[{0}] {1}  -->  {2}".format(tag, name, val)
                            self.startup_entries.append((root_k, path, name, None))
                            self.startup_list.insert("end", disp)
                            idx += 1
                        except OSError:
                            break
                    winreg.CloseKey(k)
                except Exception:
                    pass
            self.log("Сканирование автозагрузки завершено. Найдено записей: {0}".format(len(self.startup_entries)))
            return

        soft_hive = self._find_hive_file(drive, "SOFTWARE")
        if soft_hive:
            hive_name = "AEGIS_OFF_RUN"
            if subprocess.call('reg load HKLM\\{0} "{1}"'.format(hive_name, soft_hive), shell=True) == 0:
                try:
                    run_path = hive_name + r"\Microsoft\Windows\CurrentVersion\Run"
                    k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, run_path, 0, winreg.KEY_READ)
                    idx = 0
                    while True:
                        try:
                            name, val, _ = winreg.EnumValue(k, idx)
                            disp = "[OFFLINE SOFTWARE\\Run] {0}  -->  {1}".format(name, val)
                            self.startup_entries.append((soft_hive, r"Microsoft\Windows\CurrentVersion\Run", name, "OFFLINE"))
                            self.startup_list.insert("end", disp)
                            idx += 1
                        except OSError:
                            break
                    winreg.CloseKey(k)
                except Exception as e:
                    self.log("Ошибка чтения SOFTWARE\\Run: {0}".format(e))
                finally:
                    time.sleep(0.2)
                    subprocess.call("reg unload HKLM\\{0}".format(hive_name), shell=True)

        # Также проверяем NTUSER.DAT каждого профиля
        for username, ntuser_path in self._get_user_profiles_paths(drive):
            hive_name = "AEGIS_OFF_URUN"
            if subprocess.call('reg load HKLM\\{0} "{1}"'.format(hive_name, ntuser_path), shell=True) == 0:
                try:
                    run_path = hive_name + r"\Software\Microsoft\Windows\CurrentVersion\Run"
                    k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, run_path, 0, winreg.KEY_READ)
                    idx = 0
                    while True:
                        try:
                            name, val, _ = winreg.EnumValue(k, idx)
                            disp = "[USER: {0}] {1}  -->  {2}".format(username, name, val)
                            self.startup_entries.append((ntuser_path, r"Software\Microsoft\Windows\CurrentVersion\Run", name, "OFFLINE"))
                            self.startup_list.insert("end", disp)
                            idx += 1
                        except OSError:
                            break
                    winreg.CloseKey(k)
                except Exception:
                    pass
                finally:
                    time.sleep(0.2)
                    subprocess.call("reg unload HKLM\\{0}".format(hive_name), shell=True)

        self.log("Офлайн-сканирование автозагрузки завершено. Найдено: {0}".format(len(self.startup_entries)))

    def delete_selected_startup(self):
        sel = self.startup_list.curselection()
        if not sel:
            messagebox.showwarning("Внимание", "Выделите строку в списке для удаления!")
            return
        idx = sel[0]
        root_or_hive, subkey, val_name, mode = self.startup_entries[idx]

        if mode != "OFFLINE":
            try:
                k = winreg.OpenKey(root_or_hive, subkey, 0, winreg.KEY_ALL_ACCESS)
                winreg.DeleteValue(k, val_name)
                winreg.CloseKey(k)
                self.log("[LIVE] Удалено из автозагрузки: {0}".format(val_name))
                self.scan_hybrid_startup()
            except Exception as e:
                self.log("Ошибка удаления: {0}".format(e))
        else:
            hive_name = "AEGIS_DEL_RUN"
            if subprocess.call('reg load HKLM\\{0} "{1}"'.format(hive_name, root_or_hive), shell=True) == 0:
                try:
                    k = winreg.OpenKey(
                        winreg.HKEY_LOCAL_MACHINE, hive_name + "\\" + subkey, 0, winreg.KEY_ALL_ACCESS
                    )
                    winreg.DeleteValue(k, val_name)
                    winreg.CloseKey(k)
                    self.log("[OFFLINE] Удалено из автозагрузки: {0}".format(val_name))
                except Exception as e:
                    self.log("Ошибка офлайн-удаления: {0}".format(e))
                finally:
                    time.sleep(0.2)
                    subprocess.call("reg unload HKLM\\{0}".format(hive_name), shell=True)
            self.scan_hybrid_startup()

    # ================= ВКЛАДКА 4: ЭВАКУАЦИЯ ДАННЫХ =================
    def setup_backup_tab(self):
        btns = [
            (
                "1. Авто-эвакуация личных папок",
                "Копирует Рабочий стол, Документы и Картинки всех пользователей на флешку.",
                self.evacuate_user_data,
            ),
            (
                "2. Аварийный файловый менеджер",
                "Открывает графический проводник для ручного переноса файлов и баз данных.",
                self.open_mini_explorer,
            ),
        ]
        self._populate_list_buttons(self.tab_backup, btns)

    def evacuate_user_data(self):
        drive = self.get_valid_drive()
        if not drive:
            return
        dest_root = filedialog.askdirectory(title="Выберите накопитель для сохранения спасенных файлов")
        if not dest_root:
            return

        profiles = self._get_user_profiles_paths(drive)
        if not profiles:
            self.log("Не найдено профилей пользователей.")
            return

        def copy_worker():
            backup_dir = os.path.join(dest_root, "Aegis_Backup_" + time.strftime("%Y%m%d_%H%M"))
            if not os.path.exists(backup_dir):
                os.makedirs(backup_dir)
            self.log("Начата эвакуация данных в: " + backup_dir)

            folders_to_save = (
                ["Рабочий стол", "Desktop", "Мои документы", "My Documents"]
                if self.detected_os_type == "XP"
                else ["Desktop", "Documents", "Pictures", "Downloads"]
            )

            for username, ntuser_path in profiles:
                user_folder = os.path.dirname(ntuser_path)
                for sub in folders_to_save:
                    src = os.path.join(user_folder, sub)
                    if os.path.exists(src):
                        dst = os.path.join(backup_dir, username, sub)
                        self.log("Копирование: {0} -> {1}".format(src, dst))
                        try:
                            shutil.copytree(src, dst)
                        except Exception:
                            self.log("Пропущены заблокированные файлы в {0}".format(sub))

            self.log("=== ЭВАКУАЦИЯ ДАННЫХ ЗАВЕРШЕНА ===")
            messagebox.showinfo("Готово", "Данные скопированы в:\n" + backup_dir)

        threading.Thread(target=copy_worker, daemon=True).start()

    def open_mini_explorer(self):
        filedialog.askopenfilename(title="Аварийный файловый менеджер (ПКМ -> Копировать/Вставить)")

    # ================= ВКЛАДКА 5: СЕТЬ И ДРАЙВЕРЫ =================
    def setup_net_drv_tab(self):
        btns = [
            (
                "1. Резервная копия драйверов (Backup)",
                "Экспортирует установленные драйверы целевой ОС на флешку перед переустановкой.",
                self.backup_drivers,
            ),
            (
                "2. Полный сброс сети и Winsock",
                "Лечит сетевой стек TCP/IP, сбрасывает прокси-вирусы и очищает кэш DNS.",
                self.reset_network_stack,
            ),
        ]
        self._populate_list_buttons(self.tab_net_drv, btns)

    def backup_drivers(self):
        drive = self.get_valid_drive()
        if not drive:
            return
        dest_root = filedialog.askdirectory(title="Выберите папку для сохранения драйверов")
        if not dest_root:
            return
        drv_dir = os.path.join(dest_root, "Drivers_Backup_" + time.strftime("%Y%m%d_%H%M"))
        if not os.path.exists(drv_dir):
            os.makedirs(drv_dir)

        if self.detected_os_type == "MODERN":
            if self.is_live_mode:
                cmd = 'dism /online /export-driver /destination:"{0}"'.format(drv_dir)
            else:
                cmd = 'dism /image:{0}\\ /export-driver /destination:"{1}"'.format(drive, drv_dir)
            self.run_command_async(cmd, "Экспорт драйверов через DISM в {0}".format(drv_dir))
        else:
            # Для Windows XP копируем папку Driver Cache и inf
            def xp_drv_worker():
                self.log("Копирование кэша драйверов Windows XP в {0}...".format(drv_dir))
                src_cache = os.path.join(drive, "\\Windows\\Driver Cache")
                if os.path.exists(src_cache):
                    try:
                        shutil.copytree(src_cache, os.path.join(drv_dir, "Driver Cache"))
                        self.log("[OK] Папка Driver Cache скопирована.")
                    except Exception as e:
                        self.log("Ошибка копирования Driver Cache: {0}".format(e))
                else:
                    self.log("Папка Driver Cache не найдена.")

            threading.Thread(target=xp_drv_worker, daemon=True).start()

    def reset_network_stack(self):
        cmd = "netsh winsock reset & netsh int ip reset & ipconfig /flushdns"
        self.run_command_async(cmd, "Сброс сетевого стека Winsock, TCP/IP и кэша DNS")

    # ================= ВКЛАДКА 6: КЛЮЧИ, УЧЕТКИ И ЖЕЛЕЗО =================
    def setup_diag_tab(self):
        btns = [
            (
                "1. Дешифратор ключа активации OS",
                "Извлекает и расшифровывает 25-значный лицензионный ключ Windows из реестра.",
                self.extract_windows_key,
            ),
            (
                "2. Здоровье накопителей (S.M.A.R.T.)",
                "Проверяет аппаратный статус жестких дисков и SSD через WMIC (OK / Pred Fail).",
                self.check_disk_smart,
            ),
            (
                "3. Включить учетку Администратора",
                "Активирует встроенного Администратора для аварийного входа в систему.",
                self.enable_admin_account,
            ),
            (
                "4. Сводка железа и Консоль (CMD)",
                "Выводит модель процессора/ОЗУ и открывает командную строку администратора.",
                self.show_hardware_and_cmd,
            ),
        ]
        self._populate_list_buttons(self.tab_diag, btns)

    def _decode_digital_product_id(self, digital_product_id):
        chars = "BCDFGHJKMPQRTVWXY2346789"
        key_offset = 52
        dpid = list(digital_product_id)
        is_win8 = (dpid[66] // 6) & 1
        dpid[66] = (dpid[66] & 0xF7) | ((is_win8 & 2) * 4)
        key = ""
        for i in range(24, -1, -1):
            cur = 0
            for j in range(14, -1, -1):
                cur = cur * 256
                cur = dpid[j + key_offset] + cur
                dpid[j + key_offset] = cur // 24
                cur = cur % 24
            key = chars[cur] + key
        if is_win8:
            last_idx = 0
            for i in range(len(chars)):
                if key[0] == chars[i]:
                    last_idx = i
                    break
            key = key[1 : last_idx + 1] + "N" + key[last_idx + 1 :]
        parts = [key[i : i + 5] for i in range(0, 25, 5)]
        return "-".join(parts)

    def extract_windows_key(self):
        drive = self.get_valid_drive()
        if not drive:
            return

        if self.is_live_mode:
            try:
                nt_path = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion"
                k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, nt_path, 0, winreg.KEY_READ)
                prod_name, _ = winreg.QueryValueEx(k, "ProductName")
                dpid, _ = winreg.QueryValueEx(k, "DigitalProductId")
                winreg.CloseKey(k)
                decoded_key = self._decode_digital_product_id(dpid)
                self.log("=== ЛИЦЕНЗИОННЫЙ КЛЮЧ ({0}) ===".format(drive))
                self.log("Система: {0}".format(prod_name))
                self.log("Product Key: {0}".format(decoded_key))
                messagebox.showinfo("Ключ Windows", "{0}\n\nКлюч: {1}".format(prod_name, decoded_key))
            except Exception as e:
                self.log("Ошибка чтения ключа текущей ОС: {0}".format(e))
            return

        soft_hive = self._find_hive_file(drive, "SOFTWARE")
        if not soft_hive:
            self.log("Файл куста SOFTWARE не найден на {0}".format(drive))
            return

        hive_name = "AEGIS_OFF_KEY"
        if subprocess.call('reg load HKLM\\{0} "{1}"'.format(hive_name, soft_hive), shell=True) == 0:
            try:
                nt_path = hive_name + r"\Microsoft\Windows NT\CurrentVersion"
                k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, nt_path, 0, winreg.KEY_READ)
                prod_name, _ = winreg.QueryValueEx(k, "ProductName")
                dpid, _ = winreg.QueryValueEx(k, "DigitalProductId")
                winreg.CloseKey(k)
                decoded_key = self._decode_digital_product_id(dpid)
                self.log("=== ЛИЦЕНЗИОННЫЙ КЛЮЧ ({0}) ===".format(drive))
                self.log("Система: {0}".format(prod_name))
                self.log("Product Key: {0}".format(decoded_key))
                messagebox.showinfo("Ключ Windows", "{0}\n\nКлюч: {1}".format(prod_name, decoded_key))
            except Exception as e:
                self.log("Ошибка дешифровки ключа: {0}".format(e))
            finally:
                time.sleep(0.2)
                subprocess.call("reg unload HKLM\\{0}".format(hive_name), shell=True)

    def check_disk_smart(self):
        self.run_command_async(
            "wmic diskdrive get model,status,size", "Проверка S.M.A.R.T. статуса накопителей"
        )

    def enable_admin_account(self):
        cmd = "net user Administrator /active:yes & net user Администратор /active:yes"
        self.run_command_async(cmd, "Активация встроенной учетной записи Администратора")

    def show_hardware_and_cmd(self):
        cmd = "wmic computersystem get manufacturer,model,totalphysicalmemory & wmic cpu get name"
        self.run_command_async(cmd, "Сбор информации об оборудовании")
        subprocess.Popen('start "" cmd.exe', shell=True)

    # ================= ЭКСПОРТ ОТЧЕТА И УТИЛИТЫ =================
    def export_html_report(self):
        save_path = filedialog.asksaveasfilename(
            defaultextension=".html",
            filetypes=[("HTML Report", "*.html")],
            initialfile="AegisPE_Report_" + time.strftime("%Y%m%d_%H%M") + ".html",
        )
        if not save_path:
            return
        log_content = self.log_box.get("1.0", "end").replace("\n", "<br>")
        html = (
            "<html><head><meta charset='utf-8'><title>Отчет AegisPE Recovery</title>"
            "<style>body{font-family:Tahoma,sans-serif;background:#f0f2f5;padding:20px;}"
            ".card{background:#fff;border:1px solid #d0d7de;padding:20px;border-radius:6px;max-width:850px;margin:auto;}"
            "h2{color:#141E28;border-bottom:2px solid #0D47A1;padding-bottom:8px;}"
            ".log{background:#0D1117;color:#3FB950;font-family:Consolas,monospace;padding:15px;font-size:12px;border-radius:4px;}"
            "</style></head><body><div class='card'>"
            "<h2>AegisPE Recovery Suite — Официальный отчет диагностики</h2>"
            "<p><b>Дата проверки:</b> " + time.strftime("%d.%m.%Y %H:%M:%S") + "</p>"
            "<p><b>Целевой раздел:</b> " + self.target_drive.get() + " — " + self.os_info_var.get() + "</p>"
            "<h3>Журнал выполненных операций:</h3><div class='log'>" + log_content + "</div>"
            "</div></body></html>"
        )
        with open(save_path, "w", encoding="utf-8") as f:
            f.write(html)
        self.log("HTML-отчет успешно сохранен: " + save_path)
        messagebox.showinfo("Отчет готов", "Отчет диагностики сохранен!")

    def _populate_list_buttons(self, parent, specs):
        for title, desc, cmd in specs:
            row = tk.Frame(parent, bd=1, relief=tk.GROOVE)
            row.pack(fill="x", padx=12, pady=3)

            tk.Button(
                row,
                text=title,
                font=("Tahoma", 8, "bold"),
                width=36,
                anchor="w",
                command=cmd,
            ).pack(side="left", padx=8, pady=4)

            tk.Label(
                row,
                text=desc,
                font=("Tahoma", 8),
                fg="#333333",
                wraplength=540,
                justify="left",
            ).pack(side="left", padx=8)

    def log(self, message):
        self.log_box.insert("end", "> " + str(message) + "\n")
        self.log_box.see("end")

    def clear_log(self):
        self.log_box.delete("1.0", "end")

    def run_command_async(self, command, description):
        def task():
            self.log("Запуск: " + description + "...")
            try:
                process = subprocess.Popen(
                    command,
                    shell=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                )
                for raw_line in process.stdout:
                    clean_line = raw_line.decode("cp866", errors="replace").strip()
                    if clean_line:
                        self.log(clean_line)
                process.wait()
                self.log("Завершено (код: {0})\n".format(process.returncode) + "-" * 55)
            except Exception as e:
                self.log("Ошибка: {0}".format(e))

        threading.Thread(target=task, daemon=True).start()

    def reboot_pc(self):
        if messagebox.askyesno("Перезагрузка", "Перезагрузить компьютер сейчас?"):
            if os.path.exists("X:\\Windows\\System32\\wpeutil.exe"):
                os.system("wpeutil reboot")
            else:
                os.system("shutdown /r /t 0")


if __name__ == "__main__":
    root = tk.Tk()
    app = AegisRescueSuite(root)
    root.mainloop()
