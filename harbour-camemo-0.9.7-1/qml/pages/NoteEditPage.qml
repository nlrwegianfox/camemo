import QtQuick 2.0
import Sailfish.Silica 1.0
import "../i18n.js" as I18n

Page {
    id: editNotePage
    allowedOrientations: Orientation.All

    property var python: null
    property string noteId: ""
    property alias noteContent: contentField.text
    property string currentLanguage: I18n.currentLang || "en"

    // Sjekker om notatet er et PC-notat umiddelbart ved åpning
    function checkAndLoadContent() {
        if (python && noteId !== "") {
            python.call('nb_backend.is_pc_note', [noteId], function(isPc) {
                if (isPc) {
                    // Bytter ut redigeringssiden med advarselen med én gang
                    pageStack.replace(Qt.resolvedUrl("RestrictedPage.qml"))
                } else {
                    // Last inn innhold dersom det er et gyldig mobilnotat
                    python.call('nb_backend.get_note_content', [noteId], function(content) {
                        if (content !== null && content !== undefined) {
                            contentField.text = content
                        }
                    })

                    // Fest lagringssiden ved sveip til venstre
                    if (!editNotePage.attachedPage) {
                        pageStack.pushAttached(saveSwipeComponent)
                    }
                }
            })
        }
    }

    // Felles lagringsfunksjon
    function saveNote() {
        if (contentField.text.trim().length > 0) {
            if (python && noteId !== "") {
                python.call("nb_backend.save_note_content", [noteId, contentField.text], function(res) {
                    if (res && typeof res === "string" && (res.indexOf("Feil:") === 0 || res.indexOf("Error:") === 0 || res.indexOf("nektet") !== -1)) {
                        // Hvis brukeren står på sveipesiden, ERSTATT den for å unngå løkke ved sveip tilbake
                        if (pageStack.currentPage !== editNotePage) {
                            pageStack.replace(Qt.resolvedUrl("RestrictedPage.qml"))
                        } else {
                            pageStack.push(Qt.resolvedUrl("RestrictedPage.qml"))
                        }
                    } else {
                        pageStack.pop(pageStack.previousPage())
                    }
                })
            } else {
                pageStack.pop(pageStack.previousPage())
            }
        }
    }

    onStatusChanged: {
        if (status === PageStatus.Active) {
            editNotePage.currentLanguage = I18n.currentLang || "en"
            checkAndLoadContent()
        }
    }

    SilicaFlickable {
        anchors.fill: parent
        contentHeight: column.height

        PullDownMenu {
            MenuItem {
                text: editNotePage.currentLanguage ? I18n.tr("cancel") : "Avbryt"
                onClicked: pageStack.pop()
            }
            MenuItem {
                text: editNotePage.currentLanguage ? I18n.tr("save") : "Lagre"
                enabled: contentField.text.trim().length > 0
                onClicked: saveNote()
            }
        }

        Column {
            id: column
            width: parent.width
            spacing: Theme.paddingMedium

            PageHeader {
                title: editNotePage.currentLanguage ? I18n.tr("edit_note") : "Rediger notat"
                titleColor: Theme.highlightColor
            }

            TextArea {
                id: contentField
                width: parent.width
                placeholderText: editNotePage.currentLanguage ? I18n.tr("write_here") : "Skriv her..."
                label: editNotePage.currentLanguage ? I18n.tr("content") : "Innhold"
                height: Math.max(300, implicitHeight)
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
                onTriggered: editNotePage.saveNote()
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
                        text: editNotePage.currentLanguage ? I18n.tr("save") : "Lagrer..."
                    }
                }
            }
        }
    }
}
