import QtQuick 2.0
import Sailfish.Silica 1.0
import "../i18n.js" as I18n

Page {
    id: page
    allowedOrientations: Orientation.All

    property string currentLanguage: I18n.currentLang || "en"

    SilicaFlickable {
        anchors.fill: parent

        Column {
            anchors.centerIn: parent
            width: parent.width - (2 * Theme.horizontalPageMargin)
            spacing: Theme.paddingLarge

            Label {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                text: "🔒"
                font.pixelSize: Theme.fontSizeHuge
            }

            Label {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.Wrap
                color: Theme.highlightColor
                font.pixelSize: Theme.fontSizeMedium
                text: page.currentLanguage ? I18n.tr("pc_notebook_restricted") : ""
            }
        }
    }
}
