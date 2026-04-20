File
restore_new_folder_context_menu.reg

Purpose
Restore the File Explorer "New" menu and the "New Folder" entry.

How to use
1. Right-click restore_new_folder_context_menu.reg
2. Choose "Merge", or double-click the file
3. After the import succeeds, restart Windows Explorer or restart the PC

Restart Windows Explorer manually
1. Press Ctrl + Shift + Esc
2. Find "Windows Explorer" in Task Manager
3. Right-click it and choose "Restart"

If it still does not work
1. Run as Administrator:
   sfc /scannow
2. Then run:
   DISM /Online /Cleanup-Image /RestoreHealth
3. Uninstall recent shell extension, context-menu, or system-tuning tools
