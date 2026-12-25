import QtQuick 2.0
import Sailfish.Silica 1.0
import "../i18n.js" as I18n

Page {
    id: aboutPage
    allowedOrientations: Orientation.All

    property string currentLanguage: I18n.currentLang || "en"

    function t(key) {
        var dummy = aboutPage.currentLanguage
        return I18n.tr(key)
    }

    onStatusChanged: {
        if (status === PageStatus.Active) {
            aboutPage.currentLanguage = I18n.currentLang
        }
    }

    SilicaFlickable {
        anchors.fill: parent
        contentHeight: column.height

        Column {
            id: column
            width: parent.width
            spacing: Theme.paddingLarge

            PageHeader {
                title: aboutPage.t("about") + " CA Memo"
            }

            Column {
                width: parent.width
                spacing: Theme.paddingSmall

                Label {
                    x: Theme.horizontalPageMargin
                    width: parent.width - 2*x
                    text: "CA Memo"
                    color: Theme.highlightColor
                    font.pixelSize: Theme.fontSizeExtraLarge
                }

                Label {
                    x: Theme.horizontalPageMargin
                    width: parent.width - 2*x
                    text: aboutPage.t("version") + " 0.9.7-1"
                    color: Theme.secondaryHighlightColor
                    font.pixelSize: Theme.fontSizeSmall
                }
            }

            SectionHeader {
                text: aboutPage.t("description")
            }

            Label {
                x: Theme.horizontalPageMargin
                width: parent.width - 2*x
                wrapMode: Text.WordWrap
                color: Theme.primaryColor
                text: aboutPage.t("about_description")
            }

            SectionHeader {
                text: aboutPage.t("developer")
            }

            Label {
                x: Theme.horizontalPageMargin
                width: parent.width - 2*x
                color: Theme.primaryColor
                text: "nlrwegianfox"
            }

            SectionHeader {
                text: aboutPage.t("source_code")
            }

            Label {
                x: Theme.horizontalPageMargin
                width: parent.width - 2*x
                color: Theme.highlightColor
                font.pixelSize: Theme.fontSizeSmall
                text: "<a href='https://github.com/nlrwegianfox/camemo'>github.com/nlrwegianfox/camemo</a>"
                onLinkActivated: Qt.openUrlExternally(link)
            }

            SectionHeader {
                text: aboutPage.t("license")
            }

            Label {
                x: Theme.horizontalPageMargin
                width: parent.width - 2*x
                wrapMode: Text.WordWrap
                color: Theme.primaryColor
                text: aboutPage.t("license_text")
            }
        }

        VerticalScrollDecorator {}
    }
}
