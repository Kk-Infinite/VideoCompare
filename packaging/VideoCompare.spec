from pathlib import Path

root = Path(SPECPATH).parent

# Qt's generic plugin discovery also pulls in the DLL dependencies of each
# plugin. Keep the raster image plugins used to open comparison files.
unused_qt_dlls = {
    "opengl32sw.dll",
    "qt6pdf.dll",
    "qt6qml.dll",
    "qt6qmlmeta.dll",
    "qt6qmlmodels.dll",
    "qt6qmlworkerscript.dll",
    "qt6quick.dll",
    "qt6svg.dll",
    "qt6virtualkeyboard.dll",
}
unused_qt_plugins = {
    "generic/qtuiotouchplugin.dll",
    "iconengines/qsvgicon.dll",
    "imageformats/qicns.dll",
    "imageformats/qpdf.dll",
    "imageformats/qsvg.dll",
    "imageformats/qtga.dll",
    "imageformats/qwbmp.dll",
    "platforminputcontexts/qtvirtualkeyboardplugin.dll",
    "platforms/qdirect2d.dll",
    "platforms/qminimal.dll",
}


def keep_binary(entry):
    destination = entry[0].replace("\\", "/").lower()
    if not destination.startswith("pyside6/"):
        return True
    relative = destination.split("/", 1)[1]
    return relative not in unused_qt_dlls and relative.removeprefix("plugins/") not in unused_qt_plugins


a = Analysis(
    [str(root / "main.py")],
    pathex=[str(root)],
    datas=[(str(root / "app-icon.png"), "."), (str(root / "locales"), "locales")],
    excludes=["PySide6.QtMultimediaWidgets", "PySide6.QtPdf", "PySide6.QtQuick", "PySide6.QtQml"],
)
a.binaries = [entry for entry in a.binaries if keep_binary(entry)]
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [], exclude_binaries=True, name="VideoCompare",
    console=False, icon=str(Path(SPECPATH) / "VideoCompare.ico"), upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="VideoCompare", upx=False)
