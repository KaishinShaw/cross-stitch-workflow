// SPDX-License-Identifier: GPL-2.0-or-later
// Mimic edits through the original KXStitch document API, independent of the CLI.
#include "Document.h"
#include "DocumentFloss.h"
#include <KLocalizedString>
#include <QApplication>
#include <QFile>

int main(int argc, char **argv) {
    QApplication app(argc, argv);
    app.setApplicationName("kxstitch");
    KLocalizedString::setApplicationDomain("kxstitch");
    const auto args = app.arguments();
    if (args.size() < 5)
        return 2;
    QFile input(args[1]), output(args[2]);
    if (!input.open(QIODevice::ReadOnly))
        return 3;
    QDataStream in(&input);
    Document doc;
    doc.readKXStitch(in);
    if (args[3] == "metric" && args.size() == 6) {
        doc.setProperty("clothCountUnits", int(Configuration::EnumEditor_ClothCountUnits::Centimeters));
        doc.setProperty("horizontalClothCount", args[4].toDouble());
        doc.setProperty("verticalClothCount", args[5].toDouble());
    } else {
        return 4;
    }
    if (!output.open(QIODevice::WriteOnly))
        return 5;
    QDataStream out(&output);
    doc.write(out);
    return out.status() == QDataStream::Ok ? 0 : 6;
}
