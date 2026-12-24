import QtQuick 2.0
import Sailfish.Silica 1.0
import "../i18n.js" as I18n

Page {
    id: createFolderPage
    allowedOrientations: Orientation.All

    property var python: null
    property var onActionFinished: null
    property alias inputValue: textInput.text
    property bool isCreated: false
    property string currentLanguage: I18n.currentLang || "en"

    function createFolder() {
        if (createFolderPage.isCreated) return;
        var folderName = textInput.text.trim();

        if (folderName.length > 0) {
            createFolderPage.isCreated = true;
            if (python && python.ready) {
                python.call("nb_backend.create_folder", [folderName], function(result) {
                    var isError = !result || result === false || (typeof result === "string" && (result.indexOf("Feil:") === 0 || result.indexOf("Error:") === 0 || result.indexOf("nektet") !== -1));

                    if (isError) {
                        console.log("Feil ved oppretting av mappe: " + result);
                        createFolderPage.isCreated = false;

                        if (pageStack.currentPage !== createFolderPage) {
                            pageStack.replace(Qt.resolvedUrl("RestrictedPage.qml"))
                        } else {
                            pageStack.push(Qt.resolvedUrl("RestrictedPage.qml"))
                        }
                    } else {
                        createFolderPage.isCreated = true;
                        if (typeof createFolderPage.onActionFinished === "function") {
                            createFolderPage.onActionFinished(folderName);
                        }
                        pageStack.pop();
                    }
                })
            } else {
                createFolderPage.isCreated = false;
                console.log("Feil: Python er ikke klar.");
            }
        } else {
            pageStack.pop();
        }
    }

    onStatusChanged: {
        if (status === PageStatus.Active) {
            createFolderPage.currentLanguage = I18n.currentLang || "en"
            if (!createFolderPage.attachedPage) {
                pageStack.pushAttached(saveSwipeComponent);
            }
        }
    }

    SilicaFlickable {
        anchors.fill: parent
        contentHeight: column.height

        PullDownMenu {
            MenuItem {
                text: createFolderPage.currentLanguage ? I18n.tr("cancel") : "Avbryt"
                onClicked: pageStack.pop()
            }
            MenuItem {
                text: createFolderPage.currentLanguage ? I18n.tr("create") : "Lagre"
                enabled: textInput.text.trim().length > 0 && !createFolderPage.isCreated
                onClicked: createFolder()
            }
        }

        Column {
            id: column
            width: parent.width
            spacing: Theme.paddingLarge

            PageHeader {
                title: createFolderPage.currentLanguage ? I18n.tr("new_folder") : "Ny mappe"
            }

            TextField {
                id: textInput
                width: parent.width - (2 * Theme.horizontalPageMargin)
                anchors.horizontalCenter: parent.horizontalCenter
                label: createFolderPage.currentLanguage ? I18n.tr("folder_name") : "Mappenavn"
                placeholderText: createFolderPage.currentLanguage ? I18n.tr("enter_folder_name") : "Skriv mappenavn..."
                focus: true
            }
        }
    }

    // --- SVEIPESIDE: SVEIP TIL VENSTRE FOR Å OPPRETTE ---
    Component {
        id: saveSwipeComponent

        Page {
            allowedOrientations: Orientation.All

            Timer {
                id: saveDelayTimer
                interval: 1
                repeat: false
                onTriggered: createFolderPage.createFolder()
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
                        text: "📁"
                        font.pixelSize: 64
                    }

                    Label {
                        width: parent.width
                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.Wrap
                        color: Theme.highlightColor
                        font.pixelSize: Theme.fontSizeLarge
                        text: createFolderPage.currentLanguage ? I18n.tr("create") : "Oppretter..."
                    }
                }
            }
        }
    }
}
