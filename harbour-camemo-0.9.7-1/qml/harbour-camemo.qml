import QtQuick 2.6
import Sailfish.Silica 1.0
import io.thp.pyotherside 1.5
import "pages" // <-- Legg til denne linjen!

ApplicationWindow {
    id: appWindow
    initialPage: Component { FirstPage { } }
    cover: Qt.resolvedUrl("cover/CoverPage.qml")
    allowedOrientations: defaultAllowedOrientations

    // Funksjon som kalles fra coveret for å åpne CreateNoteDialog direkte
    function openCreateNoteDialog(defaultFolder) {
        console.log("DEBUG: openCreateNoteDialog fra appWindow, mappe=" + (defaultFolder || "quickNotes"))
        appWindow.activate()

        var props = {
            "python": py,
            "selectedFolder": defaultFolder || "quickNotes"
        }
        pageStack.push(Qt.resolvedUrl("pages/CreateNoteDialog.qml"), props)
    }

    Python {
        id: py
        property bool ready: false
        Component.onCompleted: {
            addImportPath(Qt.resolvedUrl('.').replace('file://', ''))

            importModule('nb_backend', function() {
                py.ready = true
                console.log('nb_backend.py ble lastet inn!')
            })
        }
    }
}
