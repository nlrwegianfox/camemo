import QtQuick 2.0
import Sailfish.Silica 1.0
import "../i18n.js" as I18n

Page {
    id: createNotePage
    allowedOrientations: Orientation.All

    property var python: null
    property var folderList: ["/"]
    property string selectedFolder: "/"
    property alias noteContent: contentField.text
    property string currentLanguage: I18n.currentLang || "en"
    property var onActionFinished: null
    property bool isSaved: false

    function loadFolders() {
            if (python && python.ready) {
                // Hent alle skrivbare/mobile mapper uavhengig av om vi står på en PC-mappe
                python.call('nb_backend.get_folders', ["CREATE_NOTE"], function(result) {
                    if (result && Array.isArray(result)) {
                        var list = result.slice()
                        createNotePage.folderList = list
                        if (createNotePage.selectedFolder && createNotePage.selectedFolder !== "/") {
                            var idx = list.indexOf(createNotePage.selectedFolder)
                            if (idx >= 0) {
                                folderComboBox.currentIndex = idx
                            }
                        }
                    }
                })
            }
        }

    function saveNote() {
            if (createNotePage.isSaved) return;

            var targetFolder = "/"
            if (folderComboBox.currentItem) {
                targetFolder = folderComboBox.currentItem.text
            } else if (createNotePage.folderList.length > 0) {
                targetFolder = createNotePage.folderList[folderComboBox.currentIndex] || "/"
            }

            if (contentField.text.trim().length > 0) {
                createNotePage.isSaved = true;
                if (python && python.ready) {
                    python.call("nb_backend.create_note", [contentField.text, targetFolder], function(result) {
                        // Sjekk om resultatet er feil (falsy verdi eller streng med feil/nektet)
                        var isError = !result || (typeof result === "string" && (result.indexOf("Feil:") === 0 || result.indexOf("Error:") === 0 || result.indexOf("nektet") !== -1));

                        if (isError) {
                            console.log("Feil ved oppretting av notat: " + result);
                            createNotePage.isSaved = false;

                            if (pageStack.currentPage !== createNotePage) {
                                pageStack.replace(Qt.resolvedUrl("RestrictedPage.qml"))
                            } else {
                                pageStack.push(Qt.resolvedUrl("RestrictedPage.qml"))
                            }
                        } else {
                            createNotePage.isSaved = true;
                            if (typeof createNotePage.onActionFinished === "function") {
                                createNotePage.onActionFinished();
                            }
                            pageStack.pop();
                        }
                    })
                } else {
                    createNotePage.isSaved = true;
                    if (typeof createNotePage.onActionFinished === "function") {
                        createNotePage.onActionFinished();
                    }
                    pageStack.pop();
                }
            } else {
                pageStack.pop();
            }
        }

    onStatusChanged: {
        if (status === PageStatus.Active) {
            createNotePage.currentLanguage = I18n.currentLang || "en"
            loadFolders();

            if (!createNotePage.attachedPage) {
                pageStack.pushAttached(saveSwipeComponent);
            }
        }
    }

    SilicaFlickable {
        anchors.fill: parent
        contentHeight: column.height

        PullDownMenu {
            MenuItem {
                text: createNotePage.currentLanguage ? I18n.tr("cancel") : "Avbryt"
                onClicked: {
                    createNotePage.isSaved = true;
                    pageStack.pop();
                }
            }
            MenuItem {
                text: createNotePage.currentLanguage ? I18n.tr("create") : "Lagre"
                enabled: contentField.text.trim().length > 0
                onClicked: saveNote();
            }
        }

        Column {
            id: column
            width: parent.width
            spacing: Theme.paddingMedium

            PageHeader {
                title: createNotePage.currentLanguage ? I18n.tr("create_note") : "Nytt notat"
                titleColor: Theme.highlightColor
            }

            ComboBox {
                id: folderComboBox
                width: parent.width
                label: createNotePage.currentLanguage ? I18n.tr("folder") : "Mappe"
                currentIndex: 0

                menu: ContextMenu {
                    id: folderMenu
                    Repeater {
                        model: createNotePage.folderList
                        MenuItem {
                            text: modelData
                        }
                    }
                }
            }

            TextArea {
                id: contentField
                width: parent.width
                placeholderText: createNotePage.currentLanguage ? I18n.tr("write_here") : "Skriv her..."
                label: createNotePage.currentLanguage ? I18n.tr("content") : "Innhold"
                height: Math.max(200, implicitHeight)
            }
        }
    }

    // --- SVEIPESIDE: SVEIP TIL VENSTRE FOR Å LAGRE ---
    Component {
        id: saveSwipeComponent

        Page {
            allowedOrientations: Orientation.All

            Timer {
                id: saveDelayTimer
                interval: 1
                repeat: false
                onTriggered: createNotePage.saveNote()
            }

            onStatusChanged: {
                if (status === PageStatus.Active) {
                    saveDelayTimer.start()
                }
            }

            SilicaFlickable {
                anchors.fill: parent

                Column {
                    anchors.centerIn: parent
                    width: parent.width - (2 * Theme.horizontalPageMargin)
                    spacing: Theme.paddingLarge

                    Label {
                        width: parent.width
                        horizontalAlignment: Text.AlignHCenter
                        text: "💾"
                        font.pixelSize: 64
                    }

                    Label {
                        width: parent.width
                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.Wrap
                        color: Theme.highlightColor
                        font.pixelSize: Theme.fontSizeLarge
                        text: createNotePage.currentLanguage ? I18n.tr("create") : "Lagrer..."
                    }
                }
            }
        }
    }
}
