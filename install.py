# resolver-bridge: Send2Trash, so a deleted model goes to the Recycle Bin rather than being deleted outright; pyzipper,
# for models that come in password-locked zips (WinZip AES, which Python's own zipfile can't open).
import launch

if not launch.is_installed("send2trash"):
    launch.run_pip("install Send2Trash", "Send2Trash for resolver-bridge")
if not launch.is_installed("pyzipper"):
    launch.run_pip("install pyzipper", "pyzipper for resolver-bridge")
